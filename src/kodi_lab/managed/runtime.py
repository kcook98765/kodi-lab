"""Reviewed Kodi runtime and its independent working profile."""

from __future__ import annotations

import base64
import errno
import fcntl
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any, cast
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID, uuid4
from xml.etree import ElementTree as ET

from kodi_lab.domain.external_targets import ExternalProtocolKind
from kodi_lab.kodi.bridge import (
    AuthenticatedBridgeScreenshotError,
    ExternalBridgeClient,
)
from kodi_lab.kodi.external import ValidatedExternalEndpoint
from kodi_lab.runtime.recipes import MATRIX_CANDIDATE_DIGEST, MATRIX_RECOVERY_DIGESTS

from . import RELEASES, feed_probe, hd_launch
from .prepare import PrepareResources
from .protocol import Checkpoint, Document
from .protocol import Refusal as Refusal
from .public_network import PublicNetwork
from .sample_media import (
    NATIVE_ROOT,
    SampleMedia,
    ensure_native_sources,
    read_reference,
    reference_file,
)

BRIDGE = "service.kodi_lab_bridge"
ESTUARY = "skin.estuary"
REPO = "repository.kodi-lab-v2"
LABEL = "io.kodi-lab.managed-v2"
AUDIO_LABEL = "io.kodi-lab.managed-audio"
AUDIO_OWNER_LABEL = "io.kodi-lab.managed-audio-owner"
ALLOCATION_LABEL = "io.kodi-lab.profile-allocation"
ALLOCATION_XATTR = "user.kodi_lab.allocation"
DOCKER = ["docker", "--host", "unix:///var/run/docker.sock"]
OPENER = build_opener(ProxyHandler({}))
FEED_ENTRYPOINT = "/usr/bin/python3"
FEED_COMMAND = ("-u", "-B", "-m", "http.server", "8090", "--directory", "/feed")
FEED_HEALTH_COMMAND = shlex.join(
    [FEED_ENTRYPOINT, "-I", "-B", "-c", Path(feed_probe.__file__).read_text()]
)
FEED_HEALTH_TEST = ["CMD-SHELL", FEED_HEALTH_COMMAND]


def atomic(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    temporary = path.with_name(".stage-" + uuid4().hex)
    try:
        with temporary.open("xb") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
        sync_dir(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def sync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class ProfileStage:
    slot: str
    inode: int
    allocation: str


def mark_allocation(path: Path) -> tuple[int, str]:
    # The attribute survives partial recursive removal and does not enter
    # snapshots. An inode alone can be recycled immediately after unlink.
    allocation = secrets.token_hex(16)
    os.setxattr(
        path,
        ALLOCATION_XATTR,
        allocation.encode(),
        os.XATTR_CREATE,
        follow_symlinks=False,
    )
    inode = path.lstat().st_ino
    sync_dir(path)
    sync_dir(path.parent)
    return inode, allocation


def has_allocation(path: Path, allocation: object) -> bool:
    if not isinstance(allocation, str) or not re.fullmatch(r"[0-9a-f]{32}", allocation):
        return False
    try:
        return (
            os.getxattr(path, ALLOCATION_XATTR, follow_symlinks=False)
            == allocation.encode()
        )
    except OSError as error:
        if error.errno == errno.ENODATA:
            return False
        raise


def require_unmounted_tree(path: Path) -> None:
    # Bind mounts within the same filesystem can share its device number.
    # Refuse recursive deletion across any mount below this exact path.
    mount = os.fsencode(path)
    for char, escape in (
        (b"\\", rb"\134"),
        (b" ", rb"\040"),
        (b"\t", rb"\011"),
        (b"\n", rb"\012"),
    ):
        mount = mount.replace(char, escape)
    for line in Path("/proc/self/mountinfo").read_bytes().splitlines():
        point = line.split()[4]
        if point == mount or point.startswith(mount + b"/"):
            raise Refusal("prepare_staging_mount")


def docker(*args: str) -> str:
    result = subprocess.run(
        [*DOCKER, *args], capture_output=True, text=True, timeout=35, check=True
    )
    return result.stdout.strip()


def wait_until[T](check: Callable[[], T], seconds: float, reason: str) -> T:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(0.15)
    raise Refusal(reason)


def descriptor() -> bytes:
    addon = ET.Element("addon", id=REPO, name="Kodi Lab Managed Feed", version="1.0.0")
    repo = ET.SubElement(
        addon, "extension", point="xbmc.addon.repository", name="Kodi Lab Managed Feed"
    )
    directory = ET.SubElement(repo, "dir", minversion="19.0.0")
    for key, params, tail in (
        ("info", {"compressed": "false"}, "/addons.xml"),
        ("checksum", {"verify": "sha256"}, "/addons.xml.sha256"),
        ("datadir", {"zip": "true"}, "/zips/"),
    ):
        ET.SubElement(directory, key, params).text = "http://feed:8090" + tail
    ET.SubElement(directory, "hashes").text = "sha256"
    ET.SubElement(addon, "extension", point="xbmc.addon.metadata")
    return cast(bytes, ET.tostring(addon, encoding="utf-8", xml_declaration=True))


class ManagedBridgeClient(ExternalBridgeClient):
    @staticmethod
    def _envelope(
        *,
        operation: str,
        target_id: UUID,
        bridge_id: UUID,
        request_id: UUID,
        nonce: str,
        requested_at: datetime,
        payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        if operation not in {
            "bridge_identity",
            "managed_v2_install",
            "managed_v2_setting",
            "managed_v2_public_catalog",
            "capture_screenshot",
        }:
            raise Refusal("invalid_managed_bridge_operation")
        envelope = ExternalBridgeClient._envelope(
            operation="bridge_identity",
            target_id=target_id,
            bridge_id=bridge_id,
            request_id=request_id,
            nonce=nonce,
            requested_at=requested_at,
            payload=payload,
        )
        envelope["operation"] = operation
        return envelope


class Runtime:
    def __init__(
        self,
        root: Path,
        checkpoint: Checkpoint | None = None,
        *,
        daemon_root: Path | None = None,
        reviewed_image: Path | None = None,
        generation: str = "omega",
        network_policy: Path | None = None,
        audio_image: str | None = None,
        sample_media: SampleMedia | None = None,
    ) -> None:
        self.generation = generation
        self.audio_image = audio_image
        self.sample_media = sample_media
        self.system = "/app/share/kodi" if generation == "piers" else "/usr/share/kodi"
        self.addons_system = self.system + "/addons"
        self.checkpoint = checkpoint or (lambda _event, **_data: None)
        self.root = root.resolve(strict=True)
        self.daemon_root = daemon_root if daemon_root is not None else self.root
        mode = self.root.stat()
        if mode.st_mode & 0o077 or mode.st_uid != os.getuid():
            raise Refusal("private_owner_root_required")
        self.pointer = self.root / "profile"
        self.network_policy = network_policy or self.root / "network-access"
        self.retirement_file = self.root / "retired-runtime.json"
        self.image_pin = self.root / "image"
        self.reviewed_image = reviewed_image
        self.material = self.root / "baseline"
        self.credentials = self.root / "live"
        self.private_feed = self.root / "feed"
        identity = self.root / "identity"
        with self.exclusive():
            if not identity.exists():
                if any(file.name != "controller.lock" for file in self.root.iterdir()):
                    raise Refusal("fresh_state_directory_required")
                atomic(identity, str(uuid4()).encode())
            self.target = UUID(identity.read_text())
            for name in (
                "live",
                "feed",
                "workspaces",
                "approved",
                "snapshots",
                "volumes",
            ):
                directory = self.root / name
                if directory.is_symlink():
                    raise Refusal("invalid_state_directory")
                directory.mkdir(mode=0o700, exist_ok=True)
        self.name = (
            "kodi-lab-managed-v2"
            if generation == "omega"
            else f"kodi-lab-managed-v2-{generation}"
        )
        prefix = "kodi-v2-" + self.target.hex[:16]
        self.feed_name = prefix + "-feed"
        self.audio_name = prefix + "-audio"
        self.network_name = prefix + "-net"
        self.volume_prefix = prefix + "-"
        self.public = PublicNetwork(self)
        self.public_slot = self.root / "public-slot"

    @property
    def feed(self) -> Path:
        return (
            self.public.feed_dir if self.public.session.exists() else self.private_feed
        )

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        with (self.root / "controller.lock").open("a") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise Refusal("managed_busy") from error
            yield

    def retired(self) -> bool:
        from .runtime_retirement import RuntimeRetirement

        try:
            marker = RuntimeRetirement.read(self)
        except (Refusal, OSError, ValueError):
            return True
        return marker is not None and marker.state != "enabled"

    def require_not_retired(self) -> None:
        if self.retired():
            raise Refusal("managed_runtime_retired")
        if self.retirement_file.exists():
            sync_dir(self.root)

    def capacity(self) -> str:
        if shutil.disk_usage(self.root).free < 8 * 1024**3 + 128 * 1024**2:
            raise Refusal("disk_headroom")
        return self.verified_image()

    def verified_image(self) -> str:
        image = self.image
        try:
            observed = docker("image", "inspect", "--format", "{{.Id}}", image)
        except subprocess.CalledProcessError as error:
            raise Refusal("reviewed_image_required") from error
        if observed != image:
            raise Refusal("reviewed_image_required")
        return image

    @property
    def image(self) -> str:
        path = self.image_pin if self.pointer.exists() else self.reviewed_image
        try:
            image = path.read_text().strip() if path is not None else ""
        except FileNotFoundError as error:
            raise Refusal("reviewed_image_required") from error
        if re.fullmatch(r"sha256:[0-9a-f]{64}", image) is None:
            raise Refusal("reviewed_image_required")
        return image

    def args(self, label: str = LABEL) -> list[str]:
        return [
            "--pull",
            "never",
            "--label",
            f"{label}={self.target}",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--restart",
            "no",
            "--log-driver",
            "json-file",
            "--log-opt",
            "max-size=2m",
            "--log-opt",
            "max-file=1",
        ]

    def inspect(self, name: str | None = None) -> Document | None:
        name = name or self.name
        ids = docker("ps", "-aq", "--filter", "name=^/" + name + "$").splitlines()
        if not ids:
            return None
        obj: Document = json.loads(docker("inspect", "--type", "container", ids[0]))[0]
        if (
            len(ids) != 1
            or obj["Name"] != "/" + name
            or obj["Image"] != self.image
            or obj["Config"]["Labels"].get(LABEL) != str(self.target)
        ):
            raise Refusal("container_identity")
        return obj

    def inspect_network(self, identifier: str) -> Document:
        data: Document = json.loads(docker("network", "inspect", identifier))[0]
        if (
            data["Id"] != identifier
            or data["Name"] != self.network_name
            or data["Driver"] != "bridge"
            or type(data["Internal"]) is not bool
            or data["Labels"].get(LABEL) != str(self.target)
        ):
            raise Refusal("network_identity")
        return data

    def network_access(self) -> bool:
        try:
            value = self.network_policy.read_bytes()
        except FileNotFoundError:
            return False
        if value not in {b"true\n", b"false\n"}:
            raise Refusal("managed_network_policy_invalid")
        return value == b"true\n"

    def network(self, *, allow_access: bool = False) -> str:
        matches = docker(
            "network",
            "ls",
            "-q",
            "--no-trunc",
            "--filter",
            f"name=^{self.network_name}$",
        ).splitlines()
        if len(matches) > 1:
            raise Refusal("network_identity")
        if matches:
            identifier = matches[0]
            data = self.inspect_network(identifier)
            if data["Internal"] is not allow_access:
                return identifier
            self.replace_network(identifier)
        return docker(
            "network",
            "create",
            "--driver",
            "bridge",
            *([] if allow_access else ["--internal"]),
            "--label",
            f"{LABEL}={self.target}",
            self.network_name,
        )

    def replace_network(self, identifier: str) -> None:
        from .runtime_retirement import OBSERVATION_ERRORS, observe_assets

        # Reuse the retirement checks for the exact stopped, broker-owned
        # feed and bridge, including dependencies from stopped containers.
        try:
            assets = observe_assets(self, None, for_network_change=True)
        except (Refusal, *OBSERVATION_ERRORS) as error:
            raise Refusal("managed_network_change_unavailable") from error
        if assets.network != identifier:
            raise Refusal("network_identity")
        if assets.feed:
            helper = self.inspect(self.feed_name)
            if not helper or helper["Id"] != assets.feed:
                raise Refusal("network_identity")
            if helper["State"]["Running"]:
                docker("stop", "-t", "6", assets.feed)
            docker("rm", assets.feed)
        docker("network", "rm", identifier)

    def effective_network(self, obj: Document) -> str:
        networks = obj["NetworkSettings"]["Networks"]
        if self.public.session.exists() and set(networks) == {self.public.name}:
            return "public_test"
        if set(networks) == {self.network_name}:
            try:
                network = self.inspect_network(networks[self.network_name]["NetworkID"])
            except (Refusal, subprocess.CalledProcessError, subprocess.TimeoutExpired):
                return "unknown"
            return "isolated" if network["Internal"] else "outbound"
        return "unknown"

    def read_pointer(self) -> str:
        value = self.pointer.read_text()
        if not re.fullmatch(r"[0-9a-f]{32}", value):
            raise Refusal("profile_identity")
        return value

    def profile(self, slot: str | None = None) -> Path:
        value = slot or self.read_pointer()
        if not re.fullmatch(r"[0-9a-f]{32}", value):
            raise Refusal("profile_identity")
        path = self.root / "volumes" / value
        if not path.is_dir() or path.is_symlink():
            raise Refusal("profile_missing")
        return path

    def volume(self, slot: str) -> str:
        return self.volume_prefix + slot[:12]

    def daemon_path(self, path: Path) -> Path:
        return self.daemon_root / path.relative_to(self.root)

    def stage(self, clean: bool, *, material: Path | None = None) -> ProfileStage:
        self.require_not_retired()
        self.capacity()
        slot = uuid4().hex
        self.checkpoint("profile_staging", slot=slot, slot_inode=None)
        path = self.root / "volumes" / slot
        try:
            path.mkdir(mode=0o700)
        except FileExistsError as error:
            self.checkpoint("profile_staging_collision", slot=None)
            raise Refusal("profile_staging_collision") from error
        inode, allocation = mark_allocation(path)
        self.checkpoint(
            "profile_allocated", slot_inode=inode, slot_allocation=allocation
        )
        if clean:
            shutil.copytree(
                (material or self.material) / "profile", path, dirs_exist_ok=True
            )
        docker(
            "volume",
            "create",
            "--label",
            f"{LABEL}={self.target}",
            "--label",
            f"{ALLOCATION_LABEL}={allocation}",
            "--opt",
            "type=none",
            "--opt",
            "o=bind",
            "--opt",
            f"device={self.daemon_path(path)}",
            self.volume(slot),
        )
        return ProfileStage(slot, inode, allocation)

    def require_volume(self, slot: str, *, allocation: str | None = None) -> Path:
        value = json.loads(docker("volume", "inspect", self.volume(slot)))[0]
        path = self.profile(slot)
        if value["Labels"].get(LABEL) != str(self.target) or value["Options"].get(
            "device"
        ) != str(self.daemon_path(path)):
            raise Refusal("volume_identity")
        if allocation is not None and (
            value["Labels"].get(ALLOCATION_LABEL) != allocation
            or not has_allocation(path, allocation)
        ):
            raise Refusal("profile_staging_identity")
        return path

    def retire(self, slot: str, *, allocation: str | None = None) -> None:
        if self.pointer.exists() and slot == self.read_pointer():
            raise Refusal("cannot_retire_active_profile")
        if not re.fullmatch(r"[0-9a-f]{32}", slot):
            raise Refusal("profile_identity")
        volume = self.volume(slot)
        found = docker("volume", "ls", "-q", "--filter", "name=^" + volume + "$")
        path = self.root / "volumes" / slot
        if found:
            self.require_volume(slot, allocation=allocation)
            docker("volume", "rm", volume)
        if path.exists() or path.is_symlink():
            shutil.rmtree(self.profile(slot))
        (self.root / "source-provenance" / (slot + ".json")).unlink(missing_ok=True)
        reference_file(self.root, slot).unlink(missing_ok=True)

    def retire_staged(self, slot: str, inode: object, allocation: object) -> None:
        if not isinstance(slot, str) or not re.fullmatch(r"[0-9a-f]{32}", slot):
            raise Refusal("profile_identity")
        path = self.root / "volumes" / slot
        if path.parent.is_symlink():
            raise Refusal("profile_staging_identity")
        if inode is None:
            # Includes legacy checkpoints without an allocation receipt.
            if path.exists() or path.is_symlink():
                logging.warning("Managed staged profile allocation unconfirmed")
            return
        if (
            type(inode) is not int
            or not 0 < inode < 2**64
            or not isinstance(allocation, str)
            or not re.fullmatch(r"[0-9a-f]{32}", allocation)
        ):
            raise Refusal("profile_staging_identity")
        try:
            observed = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if (
                not stat.S_ISDIR(observed.st_mode)
                or observed.st_uid != os.getuid()
                or observed.st_dev != self.root.stat().st_dev
                or observed.st_ino != inode
                or not has_allocation(path, allocation)
            ):
                raise Refusal("profile_staging_identity")
            require_unmounted_tree(path)
        self.retire(slot, allocation=allocation)
        sync_dir(path.parent)

    def require_staged_volume(
        self, slot: str, inode: object, allocation: object
    ) -> None:
        if not isinstance(allocation, str) or not re.fullmatch(
            r"[0-9a-f]{32}", allocation
        ):
            raise Refusal("profile_staging_identity")
        path = self.require_volume(slot, allocation=allocation)
        if type(inode) is not int or path.lstat().st_ino != inode:
            raise Refusal("profile_staging_identity")

    def exchange(self, staged: ProfileStage, *, replace_exited: bool = False) -> None:
        slot = staged.slot
        self.require_staged_volume(slot, staged.inode, staged.allocation)
        if replace_exited:
            self.remove_exited()
        self.require_stopped()
        old = self.read_pointer() if self.pointer.exists() else None
        self.checkpoint("profile_before_commit", prior_slot=old)
        if self.public.session.exists():
            atomic(self.public_slot, slot.encode())
        atomic(self.pointer, slot.encode())
        self.checkpoint("profile_committed")
        if old is not None:
            self.retire(old)

    def prepare(self, operation: str) -> Document:
        self.require_not_retired()
        if self.pointer.exists():
            self.profile()
            return {"state": "prepared", "profile": self.generation}
        image = self.capacity()
        resources = PrepareResources(
            self, operation, {"version": 1, "target": str(self.target), "image": image}
        )
        build = resources.allocate_scratch()
        image_seed = resources.create_inspection()
        docker(
            "cp",
            f"{image_seed}:{self.system}/system/addon-manifest.xml",
            str(build / "manifest.xml"),
        )
        xml = ET.parse(build / "manifest.xml")
        for addon in (BRIDGE, REPO):
            ET.SubElement(xml.getroot(), "addon").text = addon
        xml.write(build / "manifest.xml", encoding="utf-8")
        bridge = build / "bridge"
        from kodi_lab.kodi.rc1_bridge import packaged_stable_bridge_sources

        for name, data in packaged_stable_bridge_sources().items():
            destination = bridge / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        service = files("kodi_lab.managed").joinpath("resident_service.py")
        if not service.is_file():
            service = (
                Path(__file__).resolve().parents[3] / "bridge/managed_v2/service.py"
            )
        (bridge / "service.py").write_bytes(service.read_bytes())
        # The required system add-on uses fresh per-run credentials.
        repo = build / "repository"
        repo.mkdir()
        (repo / "addon.xml").write_bytes(descriptor())
        userdata = build / "profile/userdata"
        userdata.mkdir(parents=True)
        settings = ET.Element("settings", version="1")
        for key, value in {
            "services.webserver": "true",
            "services.webserverport": "8080",
            "services.webserverauthentication": "true",
            "services.webserverusername": "managed",
            "services.esenabled": "false",
            "general.addonupdates": "2",
            "addons.unknownsources": "false",
            "locale.language": "resource.language.en_gb",
            "lookandfeel.skin": "skin.estuary",
        }.items():
            ET.SubElement(settings, "setting", id=key).text = value
        ET.ElementTree(settings).write(userdata / "guisettings.xml", encoding="utf-8")
        # Native debug log enables fresh execution checks. Profiles remain private.
        (userdata / "advancedsettings.xml").write_text(
            '<advancedsettings><loglevel hide="true">1</loglevel></advancedsettings>'
        )
        resources.mark_baseline_ready(build)
        atomic(self.image_pin, image.encode())
        self.exchange(self.stage(clean=True, material=build))
        resources.publish_baseline()
        return {"state": "prepared", "profile": self.generation}

    def address(self) -> str:
        obj = self.inspect()
        if not obj or not obj["State"]["Running"]:
            raise Refusal("kodi_stopped")
        networks = obj["NetworkSettings"]["Networks"]
        public = self.public.session.exists()
        network = self.public.name if public else self.network_name
        if (
            set(networks) != {network}
            or obj["HostConfig"]["PortBindings"]
            or not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", networks[network]["IPAddress"])
        ):
            raise Refusal("runtime_network_identity")
        volumes = [
            mount["Name"] for mount in obj["Mounts"] if mount["Type"] == "volume"
        ]
        if volumes != [self.volume(self.read_pointer())]:
            raise Refusal("live_profile_identity")
        actual = cast(str, networks[network]["IPAddress"])
        return self.public.address(actual) if public else actual

    def rpc(self, method: str, **params: object) -> Any:
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode()
        password = (self.credentials / "rpc").read_text()
        auth = base64.b64encode(("managed:" + password).encode()).decode()
        request = Request(
            "http://" + self.address() + ":8080/jsonrpc",
            payload,
            {"Content-Type": "application/json", "Authorization": "Basic " + auth},
        )
        with OPENER.open(request, timeout=5) as response:
            data = json.load(response)
        if "error" in data:
            raise Refusal("native_" + method.replace(".", "_") + "_refused")
        return data["result"]

    def signed(
        self,
        operation: str,
        payload: dict[str, object] | None = None,
        credential: Document | None = None,
    ) -> Document:
        value = credential or json.loads((self.credentials / "state.json").read_text())
        endpoint = ValidatedExternalEndpoint(
            ExternalProtocolKind.JSONRPC_HTTP, self.address(), 8080
        )
        client = ManagedBridgeClient(response_timeout=65)
        result = client._authenticated_json(
            endpoint,
            bridge_port=8765,
            target_id=self.target,
            bridge_id=UUID(value["bridge_id"]),
            secret=base64.urlsafe_b64decode(value["secret"] + "="),
            operation=operation,
            payload=payload,
        )

        if not isinstance(result, dict):
            raise Refusal("native_bridge_response_invalid")
        return result

    def screen(self) -> Document:
        value = json.loads((self.credentials / "state.json").read_text())
        endpoint = ValidatedExternalEndpoint(
            ExternalProtocolKind.JSONRPC_HTTP, self.address(), 8080
        )
        try:
            image = ManagedBridgeClient().capture_screenshot(
                endpoint,
                bridge_port=8765,
                target_id=self.target,
                bridge_id=UUID(value["bridge_id"]),
                secret=base64.urlsafe_b64decode(value["secret"] + "="),
                request_id=uuid4(),
                nonce=secrets.token_urlsafe(32),
                requested_at=datetime.now(UTC),
            )
        except AuthenticatedBridgeScreenshotError as error:
            raise Refusal(error.code) from error
        if len(image.png) > 1_450_000:
            raise Refusal("managed_screenshot_limit")
        return {
            "png": base64.b64encode(image.png).decode(),
            "width": image.width,
            "height": image.height,
        }

    def logs(self) -> Document:
        path = self.profile() / "temp/kodi.log"
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            raise Refusal("managed_log_unavailable")
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 16_384))
            return {"text": stream.read(16_384).decode(errors="replace")}

    def expected_release(self) -> tuple[int, int]:
        if self.generation != "matrix":
            return RELEASES[self.generation]
        image = self.image
        identity = docker(
            "image",
            "inspect",
            "--format",
            '{{.Id}} {{index .Config.Labels "io.kodi-lab.recipe-digest"}}',
            image,
        )
        observed, _, digest = identity.partition(" ")
        if observed != image:
            raise Refusal("reviewed_image_required")
        if digest == MATRIX_CANDIDATE_DIGEST:
            return RELEASES["matrix"]
        # A retained or restored profile keeps its precise historical image.
        if digest in MATRIX_RECOVERY_DIGESTS:
            return (19, 4)
        raise Refusal("reviewed_image_required")

    def ready(self) -> Document | None:
        try:
            version = self.rpc(
                "Application.GetProperties", properties=["name", "version"]
            )
            bridge = self.signed("bridge_identity")
            actual = version["version"]
            if self.generation == "piers":
                from kodi_lab.runtime.ostree_validation import native_identity

                native_identity(version, "22.0-rc.2")
            expected = self.expected_release()
            if (
                version.get("name") != "Kodi"
                or (actual["major"], actual["minor"]) != expected
                or (self.generation == "matrix" and actual.get("tag") != "stable")
                or bridge["addon_id"] != BRIDGE
                or "managed_v2_install" not in bridge["capabilities"]
                or bridge["build_fingerprint"] != self.bridge_fingerprint()
            ):
                return None
            return {"state": "ready", "version": version, "bridge": bridge}
        except Exception:
            return None

    def bridge_fingerprint(self) -> str:
        data = (self.material / "bridge/service.py").read_bytes()
        return hashlib.sha256(data).hexdigest()

    def audio_directory(self) -> Path:
        directory = self.credentials / "audio"
        info = directory.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise Refusal("managed_audio_directory_identity")
        return directory

    def audio_owner(self, image: str) -> str:
        try:
            key = (self.root / "audio-worker-key").read_bytes()
        except FileNotFoundError as error:
            raise Refusal("managed_audio_container_identity") from error
        if len(key) != 32 or not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise Refusal("managed_audio_container_identity")
        return hmac.digest(key, image.encode(), "sha256").hex()

    def stop_audio(self) -> None:
        if self.audio_image is None:
            return
        ids = docker(
            "ps", "-aq", "--no-trunc", "--filter", f"name=^/{self.audio_name}$"
        )
        if ids:
            if not re.fullmatch(r"[0-9a-f]{64}", ids):
                raise Refusal("managed_audio_container_identity")
            child = json.loads(docker("inspect", "--type", "container", ids))[0]
            if (
                child["Id"] != ids
                or child["Name"] != "/" + self.audio_name
                or child["Config"]["Labels"].get(AUDIO_LABEL) != str(self.target)
                or child["Config"]["Labels"].get(AUDIO_OWNER_LABEL)
                != self.audio_owner(child["Image"])
            ):
                raise Refusal("managed_audio_container_identity")
            if child["State"]["Running"]:
                docker("stop", "-t", "3", ids)
            # Fence a previously dispatched Start of this exact container ID.
            docker("rm", "-f", ids)
        try:
            directory = self.audio_directory()
        except FileNotFoundError:
            pass
        else:
            (directory / "native").unlink(missing_ok=True)
            directory.rmdir()
        (self.credentials / "asound.conf").unlink(missing_ok=True)

    def start_audio(self) -> list[str]:
        if self.audio_image is None:
            return []
        self.stop_audio()
        # Only the worker can write this directory. Kodi connects through its
        # existing read-only live mount using same-UID Unix peer authentication.
        (self.credentials / "audio").mkdir(mode=0o700)
        directory = self.audio_directory()
        # Keep authority to remove workers from a previous broker image or
        # late Create, even when no container is visible during recovery.
        key = self.root / "audio-worker-key"
        if not key.exists():
            atomic(key, secrets.token_bytes(32))
        child = docker(
            "create",
            *self.args(AUDIO_LABEL),
            "--name",
            self.audio_name,
            "--label",
            f"{AUDIO_OWNER_LABEL}={self.audio_owner(self.audio_image)}",
            "--network",
            "none",
            "--read-only",
            "--no-healthcheck",
            "--user",
            "1000:1000",
            "--pids-limit",
            "24",
            "--memory",
            "64m",
            "--memory-swap",
            "64m",
            "--cpus",
            "0.25",
            "--tmpfs",
            "/run/pulse:rw,noexec,nosuid,nodev,uid=1000,gid=1000,mode=700,size=4m",
            "--env",
            "HOME=/run/pulse",
            "--env",
            "XDG_RUNTIME_DIR=/run/pulse",
            "--mount",
            f"type=bind,src={self.daemon_path(directory)},dst=/audio",
            "--entrypoint",
            "/usr/bin/pulseaudio",
            self.audio_image,
            "-n",
            "--daemonize=no",
            "--exit-idle-time=-1",
            "--disable-shm=yes",
            "--realtime=no",
            "--high-priority=no",
            "--disallow-exit=yes",
            "--disallow-module-loading=yes",
            "--log-level=warning",
            "-L",
            "module-null-sink sink_name=kodi_lab rate=48000",
            "-L",
            "module-native-protocol-unix socket=/audio/native auth-cookie-enabled=no",
        )
        if not re.fullmatch(r"[0-9a-f]{64}", child):
            raise Refusal("managed_audio_container_identity")
        docker("start", child)
        wait_until(
            (directory / "native").is_socket, 5, "managed_audio_socket_unavailable"
        )
        environment = [
            "--env",
            "PULSE_SERVER=unix:/managed-v2-credentials/audio/native",
        ]
        if self.generation == "piers":
            # The reviewed Piers launcher explicitly selects ALSA. Route its
            # existing Pulse plugin to the same clocked sink as the other versions.
            atomic(
                self.credentials / "asound.conf",
                b"pcm.!default {\n"
                b"    type pulse\n"
                b'    hint { show on description "Kodi Lab Silent Playback" }\n'
                b"}\n"
                b'pcm.Default "default"\n',
            )
            environment.extend(
                (
                    "--env",
                    "ALSA_CONFIG_PATH=/managed-v2-credentials/asound.conf",
                    "--env",
                    "ALSA_PLUGIN_DIR=/opt/fdo/lib/x86_64-linux-gnu/alsa-lib",
                )
            )
        return environment

    def display_arguments(self, display: str) -> tuple[list[str], list[str]]:
        if display == hd_launch.STANDARD:
            return [], []
        if display != hd_launch.HD:
            raise Refusal("managed_display_invalid")
        recipe = hd_launch.HD_RECIPES.get(self.generation)
        if recipe is None or self.public.session.exists():
            raise Refusal("managed_display_unsupported")
        observed = docker(
            "image",
            "inspect",
            "--format",
            '{{.Id}} {{index .Config.Labels "io.kodi-lab.recipe-digest"}}',
            self.image,
        )
        if observed != f"{self.image} {recipe}":
            raise Refusal("managed_display_unsupported")
        atomic(
            self.credentials / "hd-launch.py",
            Path(hd_launch.__file__).read_bytes(),
            mode=0o444,
        )
        return [
            "--label",
            f"{hd_launch.DISPLAY_LABEL}={display}",
            "--entrypoint",
            "/usr/bin/python3",
        ], ["-I", "-B", hd_launch.BOOTSTRAP]

    @staticmethod
    def container_display(obj: Document) -> str:
        labels = obj.get("Config", {}).get("Labels") or {}
        value = labels.get(hd_launch.DISPLAY_LABEL, hd_launch.STANDARD)
        if value not in {hd_launch.STANDARD, hd_launch.HD}:
            raise Refusal("managed_display_invalid")
        return str(value)

    def start(self, display: str | None = None) -> Document:
        self.require_not_retired()
        self.capacity()
        if display not in {None, hd_launch.STANDARD, hd_launch.HD}:
            raise Refusal("managed_display_invalid")
        if self.public.session.exists():
            self.public.require_unexpired()
        if existing := self.inspect():
            if display is not None and self.container_display(existing) != display:
                raise Refusal("managed_display_stop_required")
            result = self.ready()
            if result:
                return result
            raise Refusal("existing_runtime_not_ready")
        if docker(
            "ps",
            "-q",
            "--filter",
            "label=" + LABEL,
            "--filter",
            "name=^/kodi-lab-managed-v2(-matrix|-nexus|-piers)?$",
        ):
            raise Refusal("another_managed_runtime_running")
        try:
            slot = self.read_pointer()
        except FileNotFoundError:
            raise Refusal("managed_profile_not_prepared") from None
        self.require_stopped()
        self.require_volume(slot)
        launch, command = self.display_arguments(display or hd_launch.STANDARD)
        sample = self.sample_arguments(slot)
        public = self.public.session.exists()
        if (
            self.public_slot.exists()
            and self.public_slot.read_text() == slot
            and not public
        ):
            raise Refusal("public_profile_reset_required")
        if public and (
            not self.public_slot.exists() or self.public_slot.read_text() != slot
        ):
            raise Refusal("public_profile_required")
        network, proxy = (
            self.public.prepare()
            if public
            else (self.network(allow_access=self.network_access()), None)
        )
        if not public:
            self.reconcile_feed(expected_network=network)
        rpc_password = secrets.token_urlsafe(32)
        self.configure_rpc(rpc_password, proxy=proxy)
        atomic(self.credentials / "rpc", rpc_password.encode())
        key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
        seed = {
            "format": 2,
            "target_id": str(self.target),
            "bridge_id": str(uuid4()),
            "secret": key,
            "replay": [],
            "deployments": {},
            "rollback": None,
        }
        atomic(self.credentials / "state.json", json.dumps(seed).encode())
        self.start_feed(network, public=public)
        audio = self.start_audio()
        docker(
            "run",
            "-d",
            *self.args(),
            "--name",
            self.name,
            "--network",
            network,
            *(
                [
                    "--dns",
                    "127.0.0.1",
                    "--env",
                    "NO_PROXY=feed,127.0.0.1,localhost",
                    "--env",
                    "no_proxy=feed,127.0.0.1,localhost",
                ]
                if public
                else []
            ),
            "--memory",
            "2g",
            "--memory-swap",
            "2g",
            "--cpus",
            "1.25",
            "--pids-limit",
            "220",
            "--env",
            "LP_NUM_THREADS=2",
            "--env",
            "PYTHONDONTWRITEBYTECODE=1",
            *audio,
            *sample,
            "--tmpfs",
            "/run/kodi:rw,uid=1000,gid=1000,mode=700,size=32m",
            "--mount",
            f"type=volume,src={self.volume(slot)},dst=/home/kodi/.kodi,volume-nocopy",
            "--mount",
            f"type=bind,src={self.daemon_path(self.credentials)},dst=/managed-v2-credentials,readonly",
            "--mount",
            f"type=bind,src={self.daemon_path(self.material / 'manifest.xml')},"
            f"dst={self.system}/system/addon-manifest.xml,readonly",
            "--mount",
            f"type=bind,src={self.daemon_path(self.material / 'bridge')},"
            f"dst={self.addons_system}/{BRIDGE},readonly",
            "--mount",
            f"type=bind,src={self.daemon_path(self.material / 'repository')},"
            f"dst={self.addons_system}/{REPO},readonly",
            *launch,
            self.image,
            *command,
        )
        self.checkpoint("runtime_created")
        result = wait_until(self.ready, 35, "bridge_readiness_unconfirmed")
        assert result is not None
        if command:
            result["display"] = hd_launch.HD
        return result

    def create_feed(self, network: str, *, public: bool = False) -> None:
        docker(
            "run",
            "-d",
            *self.args(),
            "--name",
            self.public.feed if public else self.feed_name,
            "--network",
            network,
            "--network-alias",
            "feed",
            "--read-only",
            "--memory",
            "96m",
            "--pids-limit",
            "32",
            "--mount",
            f"type=bind,src={self.daemon_path(self.feed)},dst=/feed,readonly",
            "--health-cmd",
            FEED_HEALTH_COMMAND,
            "--health-interval",
            "60s",
            "--health-timeout",
            "4s",
            "--health-start-period",
            "12s",
            "--health-retries",
            "2",
            "--entrypoint",
            FEED_ENTRYPOINT,
            self.image,
            *FEED_COMMAND,
        )

    def start_feed(self, network: str, *, public: bool = False) -> None:
        helper = self.inspect(self.public.feed if public else self.feed_name)
        if helper is None:
            self.create_feed(network, public=public)
        elif not helper["State"]["Running"]:
            docker("start", helper["Id"])

    def private_feed_status(self) -> str:
        helper = self.inspect(
            self.public.feed if self.public.session.exists() else self.feed_name
        )
        if helper is None:
            return "not_created"
        if not helper["State"]["Running"]:
            return "stopped"
        if (helper["Config"].get("Healthcheck") or {}).get("Test") != FEED_HEALTH_TEST:
            return "probe_pending"
        health = helper["State"].get("Health") or {}
        if health.get("Status") == "unhealthy":
            return "listener_failed"
        if entries := health.get("Log"):
            status = entries[-1]["Output"].strip()
            if status in {"empty", "published", "invalid_catalog", "listener_failed"}:
                return str(status)
        return "checking"

    def reconcile_feed(self, *, expected_network: str | None = None) -> None:
        """Replace only the inherited probe on an idle, exactly owned private helper."""
        from .runtime_retirement import OBSERVATION_ERRORS, observe_assets

        try:
            if (
                self.retired()
                or self.public.session.exists()
                or self.public.session.is_symlink()
                or (helper := self.inspect(self.feed_name)) is None
                or self.inspect() is not None
                or (expected_network is None and not helper["State"]["Running"])
                or (helper["Config"].get("Healthcheck") or {}).get("Test")
                == FEED_HEALTH_TEST
            ):
                return
            directory = self.private_feed.lstat()
            if (
                not stat.S_ISDIR(directory.st_mode)
                or directory.st_uid != os.getuid()
                or directory.st_mode & 0o077
            ):
                return
            inherited = json.loads(docker("image", "inspect", self.image))[0]
            if inherited["Id"] != self.image or helper["Config"].get(
                "Healthcheck"
            ) != inherited["Config"].get("Healthcheck"):
                return
            assets = observe_assets(self, None, for_network_change=True)
            feed_id = assets.feed
            if (
                feed_id is None
                or feed_id != helper["Id"]
                or assets.network is None
                or (expected_network and assets.network != expected_network)
            ):
                return
            if helper["State"]["Running"]:
                docker("stop", "-t", "2", feed_id)
            if observe_assets(self, assets.engine, for_network_change=True) != assets:
                return
            current = self.private_feed.lstat()
            if (current.st_dev, current.st_ino, current.st_uid, current.st_mode) != (
                directory.st_dev,
                directory.st_ino,
                directory.st_uid,
                directory.st_mode,
            ):
                return
            docker("rm", feed_id)
            self.create_feed(assets.network)
        except (Refusal, *OBSERVATION_ERRORS, AttributeError):
            logging.warning(
                "Private feed health reconciliation deferred for %s", self.generation
            )

    def sample_arguments(self, slot: str) -> list[str]:
        reference = read_reference(self.root, slot)
        if reference is None:
            return []
        if self.sample_media is None or self.public.session.exists():
            raise Refusal("sample_pack_unavailable")
        self.sample_media.require(reference)
        source = self.sample_media.daemon_root / reference.id
        if "," in str(source):
            raise Refusal("invalid_sample_pack_mount")
        ensure_native_sources(self.profile(slot), reference.id)
        return [
            "--mount",
            f"type=bind,src={source},dst={NATIVE_ROOT}/{reference.id},readonly",
        ]

    def require_stopped(self, *, allow_exited: bool = False) -> None:
        obj = self.inspect()
        if obj is None:
            return
        state = obj["State"]
        if not allow_exited or state["Status"] != "exited" or state["Running"]:
            raise Refusal("clean_stop_required")
        self.check_live_profile(obj)

    def check_live_profile(self, obj: Document) -> None:
        slot = self.read_pointer()
        self.require_volume(slot)
        if [mount["Name"] for mount in obj["Mounts"] if mount["Type"] == "volume"] != [
            self.volume(slot)
        ]:
            raise Refusal("live_profile_identity")

    def remove_exited(self) -> None:
        # Called only after an explicit replacement has been staged.
        obj = self.inspect()
        if obj:
            self.check_live_profile(obj)
            if obj["State"]["Status"] != "exited" or obj["State"]["Running"]:
                raise Refusal("clean_stop_required")
            docker("rm", obj["Id"])
        self.stop_audio()
        for filename in ("state.json", "rpc"):
            (self.credentials / filename).unlink(missing_ok=True)

    @staticmethod
    def abnormal_exit(obj: Document) -> bool:
        state = obj["State"]
        exit_code = state.get("ExitCode")
        return (
            state.get("Running") is False
            and state.get("Status") == "exited"
            and type(exit_code) is int
            and (exit_code != 0 or state.get("OOMKilled") is True)
        )

    def exit_evidence(self, obj: Document) -> Document:
        if not self.abnormal_exit(obj):
            raise Refusal("verified_abnormal_exit_required")
        self.check_live_profile(obj)
        profile_mounts = [mount for mount in obj["Mounts"] if mount["Type"] == "volume"]
        if profile_mounts[0].get("Destination") != "/home/kodi/.kodi":
            raise Refusal("live_profile_identity")
        state = obj["State"]
        identifier = obj["Id"]
        if (
            re.fullmatch(r"[0-9a-f]{64}", identifier) is None
            or type(state["ExitCode"]) is not int
            or type(state.get("OOMKilled")) is not bool
            or not isinstance(state.get("FinishedAt"), str)
            or not state["FinishedAt"]
        ):
            raise Refusal("verified_abnormal_exit_required")
        slot = self.read_pointer()
        profile = self.profile(slot).stat()
        return {
            "container": identifier,
            "target": str(self.target),
            "image": self.image,
            "slot": slot,
            "profile_device": profile.st_dev,
            "profile_inode": profile.st_ino,
            "exit_code": state["ExitCode"],
            "oom_killed": state["OOMKilled"],
            "finished_at": state["FinishedAt"],
        }

    def recover_exit(self, evidence: Document) -> None:
        slot = self.read_pointer()
        profile = self.require_volume(slot).stat()
        if (
            evidence.get("slot") != slot
            or evidence.get("target") != str(self.target)
            or evidence.get("image") != self.image
            or evidence.get("profile_device") != profile.st_dev
            or evidence.get("profile_inode") != profile.st_ino
        ):
            raise Refusal("exit_recovery_identity")
        obj = self.inspect()
        if obj is not None:
            if self.exit_evidence(obj) != evidence:
                raise Refusal("exit_recovery_identity")
            docker("rm", obj["Id"])
            if self.inspect() is not None:
                raise Refusal("exit_recovery_identity")
        # The durable exit receipt also permits retry after exact removal.
        self.stop_audio()
        for filename in ("state.json", "rpc"):
            (self.credentials / filename).unlink(missing_ok=True)
        sync_dir(self.credentials)

    def stop(self) -> Document:
        obj = self.inspect()
        stopped = None
        if obj is not None:
            self.check_live_profile(obj)
            if obj["State"]["Running"]:
                self.checkpoint("runtime_quit_requested", stop_container=obj["Id"])
                self.rpc("Application.Quit")
                wait_until(
                    lambda: self._has_exited(),
                    20,
                    "native_exit_unconfirmed",
                )
            stopped = self.inspect()
        self.stop_audio()
        if obj is not None:
            if (
                stopped is None
                or stopped["Id"] != obj["Id"]
                or stopped["State"]["Status"] != "exited"
                or stopped["State"]["Running"]
                or stopped["State"]["ExitCode"]
                or stopped["State"]["OOMKilled"]
            ):
                raise Refusal("unclean_native_exit")
            docker("rm", obj["Id"])
            self.checkpoint("runtime_removed")
        (self.credentials / "state.json").unlink(missing_ok=True)
        (self.credentials / "rpc").unlink(missing_ok=True)
        if self.pointer.exists():
            self.configure_rpc(None)
        return {"state": "stopped"}

    def _has_exited(self) -> bool:
        observed = self.inspect()
        return observed is not None and observed["State"]["Running"] is False

    def active_skin(self) -> str:
        return cast(
            str, self.rpc("GUI.GetProperties", properties=["skin"])["skin"]["id"]
        )

    def skin_settings(self) -> tuple[Path, ET.ElementTree[ET.Element]]:
        self.require_stopped()
        file = self.profile() / "userdata/guisettings.xml"
        if (
            file.is_symlink()
            or file.parent.is_symlink()
            or file.stat().st_size > 1024 * 1024
        ):
            raise Refusal("skin_settings_path_invalid")
        parser = ET.XMLParser(
            target=ET.TreeBuilder(insert_comments=True, insert_pis=True)
        )
        tree = ET.parse(file, parser=parser)
        if tree.getroot().tag != "settings":
            raise Refusal("skin_settings_invalid")
        return file, tree

    def configure_rpc(self, password: str | None, *, proxy: str | None = None) -> None:
        file, tree = self.skin_settings()
        root = tree.getroot()
        values = {
            "services.webserver": "true",
            "services.webserverauthentication": "true",
            "services.webserverusername": "managed",
            "services.webserverpassword": password,
        }
        if self.public.session.exists():
            values.update(
                {
                    "network.usehttpproxy": "true" if proxy else None,
                    "network.httpproxytype": "0" if proxy else None,
                    "network.httpproxyserver": proxy,
                    "network.httpproxyport": "3128" if proxy else None,
                }
            )
        for key, value in values.items():
            for old in root.findall(f"setting[@id='{key}']"):
                root.remove(old)
            if value is not None:
                ET.SubElement(root, "setting", id=key).text = value
        atomic(file, ET.tostring(root, encoding="utf-8", xml_declaration=True))

    def write_skin(
        self, addon: str, saved: Sequence[str | bytes] | None = None
    ) -> None:
        if not re.fullmatch(r"skin\.[a-z0-9_.-]+", addon):
            raise Refusal("invalid_skin")
        file, tree = self.skin_settings()
        root = tree.getroot()
        if saved is not None:
            for entry in list(root):
                if entry.get("id", "").startswith("lookandfeel."):
                    root.remove(entry)
            root.extend(ET.fromstring(value) for value in saved)
        entries = root.findall("setting[@id='lookandfeel.skin']")
        if len(entries) > 1:
            raise Refusal("duplicate_skin_settings")
        setting = (
            entries[0]
            if entries
            else ET.SubElement(root, "setting", id="lookandfeel.skin")
        )
        setting.attrib.pop("default", None)
        setting.text = addon
        atomic(file, ET.tostring(root, encoding="utf-8", xml_declaration=True))

    def start_with_skin(self, addon: str) -> str:
        self.start()

        def activated() -> bool:
            gui = self.rpc("GUI.GetProperties", properties=["skin", "currentwindow"])
            if (
                gui.get("skin", {}).get("id") != addon
                or gui.get("currentwindow", {}).get("id") != 10000
            ):
                return False
            current = self.rpc("Settings.GetSettingValue", setting="lookandfeel.skin")
            if current.get("value") != addon:
                return False
            log = self.profile() / "temp/kodi.log"
            with log.open(errors="replace") as stream:
                return any(
                    "load skin from:" in line and "/" + addon + "/" in line
                    for line in stream
                )

        wait_until(activated, 8, "skin_boot_readback_unconfirmed")
        return addon

    def reset(self) -> Document:
        self.require_stopped(allow_exited=True)
        self.exchange(self.stage(clean=True), replace_exited=True)
        return {"state": "stopped", "profile": self.generation}

    def cleanup_trial(self) -> None:
        """Operator-only teardown for this isolated root, including failed trials."""
        with self.exclusive():
            for name in (self.name, self.feed_name):
                obj = self.inspect(name)
                if obj:
                    if obj["State"]["Running"]:
                        docker("stop", "-t", "6", obj["Id"])
                    docker("rm", obj["Id"])
            self.stop_audio()
            self.pointer.unlink(missing_ok=True)
            for directory in sorted((self.root / "volumes").iterdir()):
                self.retire(directory.name)
            network = docker(
                "network", "ls", "-q", "--filter", f"label={LABEL}={self.target}"
            )
            if network:
                docker("network", "rm", network)
            self.pointer.unlink(missing_ok=True)
            (self.credentials / "state.json").unlink(missing_ok=True)
            (self.credentials / "rpc").unlink(missing_ok=True)
