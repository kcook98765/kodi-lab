"""One leased display recorder and bounded private artifacts for managed Kodi."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from selectors import EVENT_READ, DefaultSelector
from threading import Event, Lock, Thread
from typing import BinaryIO
from uuid import uuid4

from kodi_lab.media_retention import RetentionPolicy

from . import hd_launch
from .protocol import Document, Refusal
from .runtime import DOCKER, atomic, sync_dir
from .x11_recording import LEASE_SECONDS, MAX_HD_SECONDS, SETTINGS

MAX_BYTES = 64 * 1024**2
DEFAULT_RECORDING_CAPACITY = 8
MAX_RECORDING_CAPACITY = 32
RETAIN_SECONDS = 24 * 60 * 60
FREE_RESERVE = 2 * 1024**3
AUTHORITY_SECONDS = 6
ARCHIVE_HOLD_SECONDS = 90
ENCODER_LABEL = "io.kodi-lab.recording-scope"
ENCODER_NAME = "kodi-lab-recording-"
CONTAINER_ID = re.compile(r"[0-9a-f]{64}")
RECORDING_ID = re.compile(r"[0-9a-f]{32}")
SAMPLE_SOURCE = Path(__file__).with_name("x11_recording.py")


@dataclass(frozen=True, slots=True)
class CaptureBinding:
    generation: str
    container: str
    started: str
    image: str
    profile: str
    current_profile: Callable[[], str]
    display: str = hd_launch.STANDARD

    @property
    def incarnation(self) -> str:
        return hashlib.sha256(
            json.dumps(
                [self.container, self.started, self.image, self.profile]
            ).encode()
        ).hexdigest()


@dataclass(slots=True)
class Capture:
    identity: tuple[str, str]
    binding: CaptureBinding
    data: Document
    authority_until: float
    stop: Event
    reason: str = "stopped"
    archive_requested: bool = False


class Recordings:
    def __init__(
        self,
        root: Path,
        *,
        daemon_root: Path | None = None,
        encoder_image: str | None = None,
    ) -> None:
        self.root = root
        self.daemon_root = daemon_root
        self.encoder_image = encoder_image
        self.encoder_scope = hashlib.sha256(
            os.fsencode(daemon_root or root)
        ).hexdigest()
        self.active: Capture | None = None
        self.latest: Capture | None = None
        self.worker: Thread | None = None
        self.lock = Lock()
        self.quota = self.root / "capacity"
        self.policy_file = self.root / "retention.json"
        self.retirement = self.root / ".retirement"
        self.transfers: set[str] = set()
        self.pending_exports: dict[str, float] = {}
        self.closed = False
        self.next_cleanup = 0.0
        self.root.mkdir(mode=0o700, exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_uid != os.getuid():
            raise Refusal("recording_storage_identity")
        self.root.chmod(0o700)
        self._retire_encoders()
        # A process restart invalidates all running leases. Recover only
        # artifacts with a committed receipt and their original checksum.
        self._resume_retirement()
        for entry in self.root.iterdir():
            if entry.name.startswith(".stage-") or (
                RECORDING_ID.fullmatch(entry.stem)
                and (
                    entry.suffix == ".part"
                    or (
                        entry.suffix == ".mp4"
                        and not entry.with_suffix(".json").is_file()
                    )
                )
            ):
                entry.unlink()
        self.cleanup()

    def _capacity(self) -> int:
        try:
            return recording_capacity(self.quota.read_text())
        except FileNotFoundError:
            return DEFAULT_RECORDING_CAPACITY
        except (OSError, ValueError, Refusal):
            raise Refusal("managed_recording_quota_unavailable") from None

    def set_capacity(self, value: str) -> Document:
        capacity = recording_capacity(value)
        with self.lock:
            atomic(self.quota, str(capacity).encode("ascii"))
        return {"capacity": capacity}

    def policy(self) -> RetentionPolicy:
        try:
            return RetentionPolicy.read(self.policy_file, RETAIN_SECONDS // 3600)
        except (OSError, ValueError):
            raise Refusal("managed_recording_policy_unavailable") from None

    def set_policy(self, hours: str, at_capacity: str) -> Document:
        try:
            policy = RetentionPolicy.form(hours, at_capacity)
        except ValueError:
            raise Refusal("invalid_recording_policy") from None
        with self.lock:
            atomic(self.policy_file, policy.model_dump_json().encode())
            self.next_cleanup = 0
        return {"hours": policy.hours, "at_capacity": policy.at_capacity}

    def _receipts(self) -> list[Path]:
        return [
            path
            for path in self.root.glob("*.json")
            if RECORDING_ID.fullmatch(path.stem)
        ]

    def cleanup(self) -> None:
        with self.lock:
            self._cleanup()

    def _cleanup(self) -> None:
        self._resume_retirement()
        live = time.monotonic()
        self.pending_exports = {
            key: expires
            for key, expires in self.pending_exports.items()
            if expires > live
        }
        now = time.time()
        if now < self.next_cleanup:
            return
        policy = self.policy()
        for receipt in self._receipts():
            if (
                receipt.stem not in self.transfers
                and not self._capturing(receipt.stem)
                and not self._export_pending(receipt.stem)
                and policy.expired(receipt.lstat().st_mtime, now)
            ):
                self._retire([receipt.stem])
        self.next_cleanup = now + 60

    def _capturing(self, recording: str) -> bool:
        return self.active is not None and self.active.data["recording"] == recording

    def _resume_retirement(self) -> None:
        # The single committed intent authorizes replay after an interruption.
        # Finish removing its files before clearing it or reusing their slots.
        try:
            recordings = recording_selection(self.retirement.read_text())
        except FileNotFoundError:
            return
        except (ValueError, Refusal):
            raise Refusal("managed_recording_retirement_unavailable") from None
        for recording in recordings:
            (self.root / (recording + ".json")).unlink(missing_ok=True)
            (self.root / (recording + ".mp4")).unlink(missing_ok=True)
        sync_dir(self.root)
        self.retirement.unlink()
        sync_dir(self.root)

    def _retire(self, recordings: list[str]) -> None:
        self._resume_retirement()
        atomic(self.retirement, ",".join(recordings).encode("ascii"))
        self._resume_retirement()

    def _blocked(self, used: int, capacity: int) -> str | None:
        if self.closed or self.active is not None:
            return "managed_recording_busy"
        if used >= capacity:
            return "managed_recording_artifact_limit"
        if shutil.disk_usage(self.root).free < FREE_RESERVE + MAX_BYTES:
            return "managed_recording_storage_limit"
        return None

    def _pressure_selection(self, receipts: list[Path], capacity: int) -> list[str]:
        required_slots = max(0, len(receipts) - capacity + 1)
        required_bytes = FREE_RESERVE + MAX_BYTES - shutil.disk_usage(self.root).free
        selected: list[str] = []
        for receipt in sorted(
            receipts, key=lambda item: (item.lstat().st_mtime_ns, item.name)
        ):
            try:
                self._retirement_identity(receipt.stem)
            except Refusal:
                continue
            video = receipt.with_suffix(".mp4").lstat()
            # Count only exclusive allocations. Always recheck the actual reserve.
            if video.st_nlink == 1:
                required_bytes -= video.st_blocks * 512
            selected.append(receipt.stem)
            if len(selected) >= required_slots and required_bytes <= 0:
                return selected
        return []

    def inventory(self) -> Document:
        with self.lock:
            receipts = sorted(
                self._receipts(),
                key=lambda receipt: receipt.lstat().st_mtime_ns,
                reverse=True,
            )
            capacity = self._capacity()
            policy = self.policy()
            rows = [self._row(receipt) for receipt in receipts]
            active = self.active
            blocked = self._blocked(len(rows), capacity)
            can_reclaim = (
                blocked
                in {
                    "managed_recording_artifact_limit",
                    "managed_recording_storage_limit",
                }
                and policy.at_capacity
                and bool(self._pressure_selection(receipts, capacity))
            )
            return {
                "recordings": rows,
                "active": (
                    {key: active.data[key] for key in ("state", "generation")}
                    if active is not None
                    else None
                ),
                "capacity": capacity,
                "retention_hours": policy.hours,
                "cleanup_at_capacity": policy.at_capacity,
                "used": len(rows),
                "available": max(0, capacity - len(rows) - int(active is not None)),
                "retained_bytes": sum(row["bytes"] for row in rows),
                "payload_limit": capacity * MAX_BYTES,
                "blocked": blocked,
                "can_reclaim": can_reclaim,
            }

    def _row(self, receipt: Path) -> Document:
        recording = receipt.stem
        created = receipt.lstat().st_mtime
        size = 0
        try:
            entry = receipt.with_suffix(".mp4").lstat()
            if stat.S_ISREG(entry.st_mode):
                size = entry.st_size
            _, result, _, _ = self._read_artifact(recording)
            generation = result["generation"]
            state = "transferring" if recording in self.transfers else "ready"
        except (Refusal, OSError, KeyError):
            generation = None
            state = (
                "expired"
                if self.policy().expired(created, time.time())
                else "unavailable"
            )
        if recording in self.transfers:
            state = "transferring"
        elif self._capturing(recording):
            state = "finalizing"
        elif self._export_pending(recording):
            state = "export pending"
        return {
            "recording": recording,
            "created_at": datetime.fromtimestamp(created, UTC).strftime(
                "%Y-%m-%d %H:%M:%S UTC"
            ),
            "age_minutes": max(0, int((time.time() - created) / 60)),
            "bytes": size,
            "state": state,
            "generation": generation,
        }

    def review_retirement(
        self, recordings: list[str]
    ) -> tuple[list[Document], dict[str, str]]:
        with self.lock:
            self._cleanup()
            rows = []
            identities = {}
            for recording in recordings:
                identities[recording] = self._retirement_identity(recording)
                rows.append(self._row(self.root / (recording + ".json")))
            return rows, identities

    def execute_retirement(self, identities: Mapping[str, str]) -> Document:
        with self.lock:
            self._cleanup()
            for recording, expected in identities.items():
                if self._retirement_identity(recording) != expected:
                    raise Refusal("managed_recording_not_found")
            self._retire(list(identities))
            return {"deleted": len(identities)}

    def _retirement_identity(self, recording: str) -> str:
        self._protect(recording)
        path, _, _, receipt = self._read_artifact(recording)
        entry = path.lstat()
        return hashlib.sha256(
            receipt + f":{entry.st_dev}:{entry.st_ino}:{entry.st_ctime_ns}".encode()
        ).hexdigest()

    def _export_pending(self, recording: str) -> bool:
        return self.pending_exports.get(recording, 0) > time.monotonic()

    def _protect(self, recording: str, *, for_transfer: bool = False) -> None:
        if (
            self._capturing(recording)
            or recording in self.transfers
            or (not for_transfer and self._export_pending(recording))
        ):
            raise Refusal("managed_recording_in_use")

    def viewer_status(
        self, identity: tuple[str, str], generation: str, recording: str | None
    ) -> Document:
        with self.lock:
            active = self.active is not None
            latest = self.latest
            current = latest is not None and (
                latest.identity == identity and latest.binding.generation == generation
            )
            if current and latest is not None and latest.data["state"] != "ready":
                own = dict(latest.data)
            else:
                target = (
                    latest.data["recording"]
                    if current and latest is not None
                    else recording
                )
                own = None
                if target is not None:
                    try:
                        _, artifact = self._artifact(identity, target)
                    except Refusal as error:
                        if str(error) != "managed_recording_not_found":
                            raise
                    else:
                        if artifact.get("generation") == generation:
                            own = artifact
            return {"active": active, "own": own}

    def start(
        self,
        identity: tuple[str, str],
        rate: int,
        seconds: int,
        bind: Callable[[], CaptureBinding],
        *,
        expected_display: str = hd_launch.STANDARD,
        archive_requested: bool = False,
    ) -> Document:
        with self.lock:
            if self.closed or self.active is not None:
                raise Refusal("managed_recording_busy")
            self._cleanup()
            receipts, capacity = self._receipts(), self._capacity()
            blocked = self._blocked(len(receipts), capacity)
            selected = (
                self._pressure_selection(receipts, capacity)
                if blocked and self.policy().at_capacity
                else []
            )
            if blocked and not selected:
                raise Refusal(blocked)
            if self.encoder_image is not None:
                self._retire_encoders()
            binding = bind()
            if binding.display != expected_display:
                raise Refusal("managed_recording_display_mismatch")
            if binding.display == hd_launch.HD and seconds > MAX_HD_SECONDS:
                raise Refusal("managed_recording_hd_duration_limit")
            if selected:
                self._retire(selected)
                blocked = self._blocked(len(self._receipts()), capacity)
                if blocked:
                    raise Refusal(blocked)
            capture = Capture(
                identity,
                binding,
                {
                    "recording": uuid4().hex,
                    "generation": binding.generation,
                    "incarnation": binding.incarnation,
                    "state": "starting",
                    "fps": rate,
                    "limit_seconds": seconds,
                },
                time.monotonic() + AUTHORITY_SECONDS,
                Event(),
                archive_requested=archive_requested,
            )
            self.active = capture
            self.latest = capture
            self.worker = Thread(
                target=self._run, args=(capture,), name="managed-recording", daemon=True
            )
            self.worker.start()
            return dict(capture.data)

    def request(
        self,
        identity: tuple[str, str],
        recording: str | None,
        operation: str,
    ) -> Document:
        with self.lock:
            if recording is None:
                if self.latest is None or self.latest.identity != identity:
                    raise Refusal("managed_recording_not_found")
                recording = self.latest.data["recording"]
            capture = self.active
            if operation == "renew":
                if (
                    capture is None
                    or capture.identity != identity
                    or capture.data["recording"] != recording
                    or capture.stop.is_set()
                    or capture.authority_until <= time.monotonic()
                ):
                    raise Refusal("managed_recording_not_active")
                capture.authority_until = time.monotonic() + AUTHORITY_SECONDS
                return {"state": "active"}
            if operation == "archive_done":
                self._artifact(identity, recording)
                self.pending_exports.pop(recording, None)
                return {"state": "released"}
            if operation == "delete":
                self._artifact(identity, recording)
                self._protect(recording)
                self._retire([recording])
                return {"state": "deleted"}
            latest = self.latest
            if (
                latest is not None
                and latest.identity == identity
                and latest.data["recording"] == recording
            ):
                if latest is capture and operation == "stop":
                    latest.stop.set()
                    latest.data["state"] = "finalizing"
                if latest.data["state"] != "ready":
                    return dict(latest.data)
            return self._artifact(identity, recording)[1]

    def _artifact(
        self, identity: tuple[str, str], recording: str
    ) -> tuple[Path, Document]:
        self._resume_retirement()
        path, result, owner, _ = self._read_artifact(recording)
        if owner != identity:
            raise Refusal("managed_recording_not_found")
        return path, result

    def _read_artifact(
        self, recording: str
    ) -> tuple[Path, Document, tuple[str, ...], bytes]:
        if not RECORDING_ID.fullmatch(recording):
            raise Refusal("invalid_arguments")
        receipt = self.root / (recording + ".json")
        try:
            entry = receipt.lstat()
            if not stat.S_ISREG(entry.st_mode) or self.policy().expired(
                entry.st_mtime, time.time()
            ):
                raise ValueError
            raw = receipt.read_bytes()
            data = json.loads(raw)
            owner = tuple(data["identity"])
            if len(owner) != 2 or not all(isinstance(value, str) for value in owner):
                raise ValueError
            result: Document = data["result"]
            path = receipt.with_suffix(".mp4")
            entry = path.lstat()
            if (
                not stat.S_ISREG(entry.st_mode)
                or not 0 < entry.st_size == result["bytes"] <= MAX_BYTES
                or result["state"] != "ready"
                or result["recording"] != recording
            ):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise Refusal("managed_recording_not_found") from error
        return path, result, owner, raw

    @contextmanager
    def open_artifact(
        self,
        identity: tuple[str, str],
        recording: str,
    ) -> Iterator[tuple[BinaryIO, Document]]:
        with self.lock:
            path, result = self._artifact(identity, recording)
            self._protect(recording, for_transfer=True)
            file = path.open("rb")
            self.transfers.add(recording)
        try:
            with file:
                yield file, result
        finally:
            with self.lock:
                self.transfers.remove(recording)

    def close(self) -> None:
        with self.lock:
            self.closed = True
            if self.active is not None:
                self.active.reason = "shutdown"
                self.active.stop.set()
            worker = self.worker
        if worker is not None:
            worker.join(12)

    def _run(self, capture: Capture) -> None:
        recording = capture.data["recording"]
        path = self.root / (recording + ".part")
        result: Document = {
            "state": "failed",
            "error": "managed_recording_encoder_failed",
        }
        try:
            result = self._encode(capture, path)
            if result["reason"] == "authority_lost":
                raise Refusal("managed_recording_authority_lost")
            with path.open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
                os.fsync(file.fileno())
            size = path.stat().st_size
            if not 0 < size <= MAX_BYTES:
                raise Refusal("managed_recording_storage_limit")
            result = {"state": "ready", **result, "sha256": digest, "bytes": size}
            path.replace(path.with_suffix(".mp4"))
            try:
                atomic(
                    path.with_suffix(".json"),
                    json.dumps(
                        {
                            "identity": capture.identity,
                            "result": {**capture.data, **result},
                        }
                    ).encode(),
                )
            except OSError:
                path.with_suffix(".mp4").unlink(missing_ok=True)
                raise
        except Refusal as error:
            result = {"state": "failed", "error": str(error)}
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            result = {"state": "failed", "error": "managed_recording_encoder_failed"}
        finally:
            with suppress(OSError):
                path.unlink(missing_ok=True)
            with self.lock:
                capture.data.update(result)
                if capture.archive_requested and result.get("state") == "ready":
                    self.pending_exports[recording] = (
                        time.monotonic() + ARCHIVE_HOLD_SECONDS
                    )
                self.active = None

    def _encode(self, capture: Capture, path: Path) -> Document:
        binding = capture.binding
        rate, seconds = capture.data["fps"], capture.data["limit_seconds"]
        (width, height), _ = SETTINGS[binding.display]
        if self.daemon_root is None or self.encoder_image is None:
            raise Refusal("managed_recording_unavailable")
        encoder_name = ENCODER_NAME + path.stem
        with path.open("xb"):
            pass
        path.chmod(0o600)
        sampler = subprocess.Popen(
            [
                *DOCKER,
                "exec",
                "-i",
                "--user",
                "1000:1000",
                binding.container,
                "/usr/bin/python3",
                "-I",
                "-B",
                "-c",
                SAMPLE_SOURCE.read_text(),
                str(rate),
                str(seconds),
                binding.display,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
        assert sampler.stdin is not None and sampler.stdout is not None
        encoder: subprocess.Popen[bytes] | None = None
        try:
            with DefaultSelector() as selector:
                selector.register(sampler.stdout, EVENT_READ)
                if not selector.select(timeout=3):
                    raise Refusal("managed_recording_display_unavailable")
            started = datetime.now(UTC).isoformat()
            start_time = time.monotonic()
            if not current(binding):
                raise Refusal("managed_recording_runtime_changed")
            encoder = subprocess.Popen(
                [
                    *DOCKER,
                    "run",
                    "--rm",
                    "-i",
                    "--pull",
                    "never",
                    "--name",
                    encoder_name,
                    "--label",
                    f"{ENCODER_LABEL}={self.encoder_scope}",
                    "--network",
                    "none",
                    "--read-only",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                    "--user",
                    "1000:1000",
                    "--pids-limit",
                    "24",
                    "--memory",
                    "192m",
                    "--memory-swap",
                    "192m",
                    "--cpus",
                    "0.5",
                    "--log-driver",
                    "none",
                    "--ulimit",
                    f"fsize={MAX_BYTES}:{MAX_BYTES}",
                    "--mount",
                    f"type=bind,src={self.daemon_root / path.name},dst=/recording.mp4",
                    "--entrypoint",
                    "/usr/local/bin/python",
                    self.encoder_image,
                    "-I",
                    "-B",
                    "-m",
                    "kodi_lab.managed.recording_encoder",
                    str(rate),
                    str(seconds),
                    str(MAX_BYTES - 1048576),
                    binding.display,
                ],
                stdin=sampler.stdout,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            sampler.stdout.close()
            os.set_blocking(sampler.stdin.fileno(), False)
            with self.lock:
                capture.data["started_at"] = started
                if not capture.stop.is_set():
                    capture.data["state"] = "recording"
            reason = self._monitor(capture, sampler, encoder, start_time)
            if reason == "authority_lost":
                return {"reason": reason}
            with suppress(BrokenPipeError):
                sampler.stdin.close()
            output = encoder_metadata(encoder)
            if not current(binding):
                reason = "runtime_stopped"
            video = json.loads(output)
            streams = video["streams"]
            duration = float(video["format"]["duration"])
            if (
                len(streams) != 1
                or any(
                    streams[0].get(key) != value
                    for key, value in {
                        "codec_type": "video",
                        "codec_name": "h264",
                        "width": width,
                        "height": height,
                        "avg_frame_rate": f"{rate}/1",
                    }.items()
                )
                or not 0 < duration <= seconds + 1 / rate
            ):
                raise Refusal("managed_recording_encoder_failed")
            if (
                reason in {"capture_ended", "encoder_ended"}
                and abs(duration - seconds) <= 1 / rate
            ):
                reason = "duration_limit"
            return {
                "started_at": started,
                "duration_seconds": duration,
                "reason": reason,
                "width": width,
                "height": height,
                **(
                    {"timing": video["timing"]}
                    if binding.display == hd_launch.HD
                    else {}
                ),
            }
        finally:
            sampler.stdin.close()
            sampler.stdout.close()
            if encoder is not None:
                if encoder.poll() is None:
                    encoder.kill()
                encoder.wait()
                if encoder.stdout is not None:
                    encoder.stdout.close()
            try:
                sampler.wait(LEASE_SECONDS + 1)
            except subprocess.TimeoutExpired:
                # The independent sampler watchdog also bounds a stalled X11
                # or Docker transport.
                sampler.kill()
                sampler.wait()
            if encoder is not None:
                self._retire_encoders(encoder_name)

    def _retire_encoders(self, target: str | None = None) -> None:
        if self.encoder_image is None:
            return
        try:
            rows = subprocess.check_output(
                [
                    *DOCKER,
                    "ps",
                    "-a",
                    "--no-trunc",
                    "--filter",
                    f"label={ENCODER_LABEL}={self.encoder_scope}",
                    "--format",
                    "{{.ID}} {{.Names}}",
                ],
                text=True,
                timeout=2,
                stderr=subprocess.DEVNULL,
            )
            for row in rows.splitlines():
                cid, name = row.split()
                if target is not None and name != target:
                    continue
                if not CONTAINER_ID.fullmatch(cid) or not (
                    name.startswith(ENCODER_NAME)
                    and RECORDING_ID.fullmatch(name.removeprefix(ENCODER_NAME))
                ):
                    raise Refusal("managed_recording_cleanup_unconfirmed")
                remove = subprocess.run(
                    [*DOCKER, "rm", "--force", cid],
                    capture_output=True,
                    timeout=5,
                )
                if remove.returncode and b"No such container" not in remove.stderr:
                    raise Refusal("managed_recording_cleanup_unconfirmed")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise Refusal("managed_recording_cleanup_unconfirmed") from error

    def _monitor(
        self,
        capture: Capture,
        sampler: subprocess.Popen[bytes],
        encoder: subprocess.Popen[bytes],
        started: float,
    ) -> str:
        assert sampler.stdin is not None
        check_at = started
        hd = capture.binding.display == hd_launch.HD
        # HD has its own monotonic deadline. Allow it to report the final
        # cadence slot before closing the transport, including a missed tail.
        deadline = started + capture.data["limit_seconds"] + (5 if hd else -0.1)
        while True:
            now = time.monotonic()
            if now >= capture.authority_until:
                return "authority_lost"
            if capture.stop.wait(0.2):
                return capture.reason
            if now >= deadline:
                return "duration_limit"
            if sampler.poll() is not None:
                return "capture_ended"
            if encoder.poll() is not None:
                return "encoder_ended"
            if now >= check_at:
                if shutil.disk_usage(self.root).free < FREE_RESERVE:
                    return "storage_limit"
                if not current(capture.binding):
                    return "runtime_stopped"
                with suppress(BlockingIOError, BrokenPipeError):
                    sampler.stdin.write(b"+")
                check_at = now + 2


def recording_capacity(raw: str) -> int:
    if re.fullmatch(r"[0-9]{1,2}", raw) and 1 <= int(raw) <= MAX_RECORDING_CAPACITY:
        return int(raw)
    raise Refusal("invalid_recording_capacity")


def recording_selection(raw: str) -> list[str]:
    recordings = raw.split(",")
    if (
        len(recordings) > MAX_RECORDING_CAPACITY
        or len(set(recordings)) != len(recordings)
        or any(not RECORDING_ID.fullmatch(recording) for recording in recordings)
    ):
        raise Refusal("invalid_recording_selection")
    return recordings


def encoder_metadata(encoder: subprocess.Popen[bytes]) -> bytes:
    assert encoder.stdout is not None
    deadline = time.monotonic() + 8
    output = bytearray()
    with DefaultSelector() as selector:
        selector.register(encoder.stdout, EVENT_READ)
        while len(output) <= 4096:
            remaining = max(0, deadline - time.monotonic())
            if not remaining or not selector.select(remaining):
                break
            if not (data := os.read(encoder.stdout.fileno(), 4097 - len(output))):
                if encoder.wait(remaining) == 0 and output:
                    return bytes(output)
                break
            output.extend(data)
    raise Refusal("managed_recording_encoder_failed")


def current(binding: CaptureBinding) -> bool:
    """Compare the exact container incarnation without taking the MCP lock."""
    try:
        if binding.current_profile() != binding.profile:
            return False
        result = subprocess.run(
            [
                *DOCKER,
                "inspect",
                "--type",
                "container",
                "--format",
                "{{.Id}} {{.Image}} {{.State.StartedAt}} {{.State.Running}}",
                binding.container,
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1,
        )
        return result.stdout.split() == [
            binding.container,
            binding.image,
            binding.started,
            "true",
        ]
    except (OSError, Refusal, subprocess.SubprocessError):
        return False
