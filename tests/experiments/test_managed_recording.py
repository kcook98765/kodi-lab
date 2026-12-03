from __future__ import annotations

import asyncio
import hashlib
import os
import time
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from uuid import uuid4

import pytest

from kodi_lab.managed.broker import Broker, BrokerClient
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.protocol import Document, Refusal
from kodi_lab.managed.recording import (
    FREE_RESERVE,
    RETAIN_SECONDS,
    Capture,
    CaptureBinding,
    Recordings,
)
from kodi_lab.managed.recording_encoder import fill_cadence
from kodi_lab.managed.x11_recording import END_OF_CAPTURE, FRAME_HEADER

ACTOR = str(uuid4())
CREDENTIAL = str(uuid4())
IDENTITY = (ACTOR, CREDENTIAL)
PAYLOAD = b"private recording fixture"


def test_hd_cadence_preserves_leading_internal_and_terminal_gaps() -> None:
    wire = (
        FRAME_HEADER.pack(1)
        + b"A"
        + FRAME_HEADER.pack(4)
        + b"B"
        + FRAME_HEADER.pack(END_OF_CAPTURE | 7)
    )
    output = BytesIO()
    assert fill_cadence(BytesIO(wire), output, 1, 10) == {
        "source_frames": 2,
        "repeated_frames": 5,
        "dropped_frames": 0,
    }
    assert output.getvalue() == b"AAAABBB"


@pytest.mark.parametrize("tail", [b"", b"\0", FRAME_HEADER.pack(END_OF_CAPTURE | 11)])
def test_hd_cadence_rejects_an_unproven_timeline(tail: bytes) -> None:
    wire = FRAME_HEADER.pack(0) + b"A" + tail
    with pytest.raises(ValueError, match="invalid HD capture timeline"):
        fill_cadence(BytesIO(wire), BytesIO(), 1, 10)


@pytest.fixture
def recordings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Recordings]:
    def encode(_self: Recordings, capture: Capture, path: Path) -> Document:
        with path.open("xb") as output:
            output.write(PAYLOAD)
        while not capture.stop.wait(0.01):
            if time.monotonic() > capture.authority_until:
                return {"reason": "authority_lost"}
        return {"reason": capture.reason, "duration_seconds": 1}

    monkeypatch.setattr(Recordings, "_encode", encode)
    store = Recordings(tmp_path / "video")
    try:
        yield store
    finally:
        store.close()


def binding() -> CaptureBinding:
    return CaptureBinding("omega", "id", "start", "image", "profile", lambda: "profile")


def create_recording(recordings: Recordings, *, archive_requested: bool = False) -> str:
    result = recordings.start(
        IDENTITY, 2, 10, binding, archive_requested=archive_requested
    )
    recording = str(result["recording"])
    recordings.request(IDENTITY, recording, "stop")
    assert recordings.worker is not None
    recordings.worker.join(5)
    assert recordings.request(IDENTITY, recording, "status")["state"] == "ready"
    return recording


def test_recording_exact_authority_and_private_storage(recordings: Recordings) -> None:
    recording = recordings.start(IDENTITY, 2, 10, binding)["recording"]
    wrong_credential = (ACTOR, str(uuid4()))
    for operation in ("status", "stop", "delete"):
        with pytest.raises(Refusal, match="managed_recording_not_found"):
            recordings.request(wrong_credential, recording, operation)
    with pytest.raises(Refusal, match="managed_recording_busy"):
        recordings.start(wrong_credential, 2, 10, binding)

    assert recordings.request(IDENTITY, recording, "renew") == {"state": "active"}
    assert recordings.request(IDENTITY, recording, "stop")["state"] == "finalizing"
    assert recordings.worker is not None
    recordings.worker.join(5)
    with (
        pytest.raises(Refusal, match="managed_recording_not_found"),
        recordings.open_artifact(wrong_credential, recording),
    ):
        pytest.fail("Different credential downloaded the recording")
    result = recordings.request(IDENTITY, recording, "status")
    assert result["state"] == "ready"
    assert result["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    reopened = Recordings(recordings.root)
    with reopened.open_artifact(IDENTITY, recording) as (stream, metadata):
        assert stream.read() == PAYLOAD
    assert metadata == result
    assert reopened.request(IDENTITY, recording, "delete") == {"state": "deleted"}
    assert not list(reopened.root.iterdir())


def test_retains_eight_recordings_and_refuses_a_ninth(recordings: Recordings) -> None:
    retained = [create_recording(recordings) for _ in range(8)]

    with pytest.raises(Refusal, match="managed_recording_artifact_limit"):
        recordings.start(IDENTITY, 2, 10, binding)

    reopened = Recordings(recordings.root)
    try:
        for recording in retained:
            with reopened.open_artifact(IDENTITY, recording) as (stream, metadata):
                assert stream.read() == PAYLOAD
            assert metadata["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    finally:
        reopened.close()


def test_expired_authority_stops_before_export(recordings: Recordings) -> None:
    recording = recordings.start(IDENTITY, 2, 10, binding)["recording"]
    assert recordings.active is not None and recordings.worker is not None
    recordings.active.authority_until = time.monotonic() - 1
    with pytest.raises(Refusal, match="managed_recording_not_active"):
        recordings.request(IDENTITY, recording, "renew")
    recordings.worker.join(5)
    result = recordings.request(IDENTITY, recording, "status")
    assert result["error"] == "managed_recording_authority_lost"
    assert not list(recordings.root.iterdir())


def test_broker_stream_is_bounded_and_requires_exact_credential(
    tmp_path: Path, recordings: Recordings
) -> None:
    recording = recordings.start(IDENTITY, 2, 10, binding)["recording"]
    recordings.request(IDENTITY, recording, "stop")
    assert recordings.worker is not None
    recordings.worker.join(5)
    root = tmp_path / "managed"
    root.mkdir(mode=0o700)
    socket = tmp_path / "recording.sock"
    with Broker(socket, Controller(root), os.getuid(), recordings) as broker:
        server = Thread(target=broker.serve_forever, daemon=True)
        server.start()

        async def download() -> None:
            client = BrokerClient(socket)
            with pytest.raises(Refusal, match="managed_recording_not_found"):
                async with client.download(ACTOR, str(uuid4()), recording):
                    pytest.fail("A different credential downloaded the recording")
            async with client.download(ACTOR, CREDENTIAL, recording) as (reader, size):
                assert await reader.readexactly(size) == PAYLOAD
                with pytest.raises(Refusal, match="managed_recording_in_use"):
                    recordings.review_retirement([recording])
                with pytest.raises(Refusal, match="managed_recording_in_use"):
                    recordings.request(IDENTITY, recording, "delete")

        try:
            asyncio.run(download())
        finally:
            broker.shutdown()
            server.join(5)


def test_capacity_lowering_preserves_active_and_retained_artifacts(
    recordings: Recordings, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = create_recording(recordings)
    active = recordings.start(IDENTITY, 2, 10, binding)["recording"]
    recordings.set_capacity("1")
    view = recordings.inventory()
    assert (view["used"], view["available"], view["active"]["generation"]) == (
        1,
        0,
        "omega",
    )
    assert view["blocked"] == "managed_recording_busy"
    with pytest.raises(Refusal, match="managed_recording_in_use"):
        recordings.review_retirement([active])
    recordings.request(IDENTITY, active, "stop")
    assert recordings.worker is not None
    recordings.worker.join(5)
    reopened = Recordings(recordings.root)
    view = reopened.inventory()
    assert (view["used"], view["available"], view["retained_bytes"]) == (
        2,
        0,
        2 * len(PAYLOAD),
    )
    assert view["blocked"] == "managed_recording_artifact_limit"
    assert [row["recording"] for row in view["recordings"]] == [active, first]
    for invalid in ["0", "33", "-1", "1.0", "\uff19", " 1 "]:
        with pytest.raises(Refusal, match="invalid_recording_capacity"):
            reopened.set_capacity(invalid)
    assert reopened.inventory()["capacity"] == 1
    _, identities = reopened.review_retirement([first, active])
    reopened.execute_retirement(identities)
    monkeypatch.setattr(
        "kodi_lab.managed.recording.shutil.disk_usage",
        lambda _path: SimpleNamespace(free=FREE_RESERVE),
    )
    assert reopened.inventory()["blocked"] == "managed_recording_storage_limit"
    with pytest.raises(Refusal, match="managed_recording_storage_limit"):
        reopened.start(IDENTITY, 2, 10, binding)


def test_stale_batch_cannot_delete_other_recordings(recordings: Recordings) -> None:
    first, second = [create_recording(recordings) for _ in range(2)]
    _, identities = recordings.review_retirement([first, second])
    recordings.request(IDENTITY, second, "delete")
    with pytest.raises(Refusal, match="managed_recording_not_found"):
        recordings.execute_retirement(identities)
    assert recordings.request(IDENTITY, first, "status")["state"] == "ready"


def test_retirement_recovers_after_first_receipt_is_removed(
    recordings: Recordings, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second, kept = [create_recording(recordings) for _ in range(3)]
    video = recordings.root / (first + ".mp4")
    _, identities = recordings.review_retirement([first, second])
    unlink = Path.unlink

    def interrupt(path: Path, missing_ok: bool = False) -> None:
        if path == video:
            raise OSError("interrupted retirement")
        unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as fault:
        fault.setattr(Path, "unlink", interrupt)
        with pytest.raises(OSError, match="interrupted retirement"):
            recordings.execute_retirement(identities)
    assert video.exists()
    assert not video.with_suffix(".json").exists()
    assert (recordings.root / (second + ".json")).exists()
    restarted = Recordings(recordings.root)
    assert not restarted.retirement.exists()
    assert not video.exists()
    assert not (recordings.root / (second + ".mp4")).exists()
    assert [row["recording"] for row in restarted.inventory()["recordings"]] == [kept]


def test_ttl_defers_physical_cleanup_during_transfer(recordings: Recordings) -> None:
    recording = create_recording(recordings)
    _, identities = recordings.review_retirement([recording])
    receipt = recordings.root / (recording + ".json")
    with recordings.open_artifact(IDENTITY, recording) as (stream, _):
        with pytest.raises(Refusal, match="managed_recording_in_use"):
            recordings.execute_retirement(identities)
        expired_at = time.time() - RETAIN_SECONDS - 1
        os.utime(receipt, (expired_at, expired_at))
        recordings.next_cleanup = 0
        recordings.cleanup()
        assert receipt.exists()
        assert stream.read() == PAYLOAD
        with pytest.raises(Refusal, match="managed_recording_not_found"):
            recordings.request(IDENTITY, recording, "status")
    recordings.next_cleanup = 0
    recordings.cleanup()
    assert not receipt.exists()


@pytest.mark.parametrize(
    ("arguments", "fps"),
    [
        ({}, "2"),
        ({"preset": "development"}, "2"),
        ({"preset": "demonstration"}, "5"),
        ({"fps": "5"}, "5"),
    ],
)
def test_supported_recording_presets(arguments: dict[str, str], fps: str) -> None:
    from kodi_lab.managed.protocol import recording_rate, validate

    _, settings = validate("managed_recording_start", arguments)
    assert recording_rate(settings) == fps


@pytest.mark.parametrize(
    "arguments",
    [{"preset": "publication"}, {"preset": "development", "fps": "2"}, {"fps": "10"}],
)
def test_refuse_unsupported_recording_presets(arguments: dict[str, str]) -> None:
    from kodi_lab.managed.protocol import recording_rate, validate

    _, settings = validate("managed_recording_start", arguments)
    with pytest.raises(Refusal, match="invalid_arguments"):
        recording_rate(settings)


def test_pressure_reclaims_oldest_eligible_and_inventory_is_read_only(
    recordings: Recordings,
) -> None:
    old, next_old, recent = [create_recording(recordings) for _ in range(3)]
    recordings.set_capacity("3")
    recordings.set_policy("0", "yes")
    with recordings.open_artifact(IDENTITY, old):
        assert recordings.inventory()["can_reclaim"] is True
        assert len(recordings.inventory()["recordings"]) == 3
        newest = create_recording(recordings)
        retained = {row["recording"] for row in recordings.inventory()["recordings"]}
        assert retained == {old, recent, newest}
        assert next_old not in retained


def test_failed_admission_leaves_existing_recordings(recordings: Recordings) -> None:
    old, new = [create_recording(recordings) for _ in range(2)]
    recordings.set_capacity("1")
    recordings.set_policy("0", "yes")
    with recordings.open_artifact(IDENTITY, old):
        assert recordings.inventory()["can_reclaim"] is False
        with pytest.raises(Refusal, match="managed_recording_artifact_limit"):
            recordings.start(IDENTITY, 2, 10, binding)
    assert (recordings.root / f"{new}.mp4").exists()


def test_configurable_recording_expiry_survives_restart(recordings: Recordings) -> None:
    recording = create_recording(recordings)
    receipt = recordings.root / f"{recording}.json"
    age = time.time() - RETAIN_SECONDS * 2
    os.utime(receipt, (age, age))
    recordings.set_policy("0", "no")
    with Recordings(recordings.root).open_artifact(IDENTITY, recording):
        assert receipt.exists()
    recordings.set_policy("1", "no")
    assert recordings.inventory()["recordings"][0]["state"] == "expired"
    assert receipt.exists()
    recordings.cleanup()
    assert not receipt.exists()


def test_pending_automatic_export_protects_finalized_recording(
    recordings: Recordings,
) -> None:
    recording = create_recording(recordings, archive_requested=True)
    recordings.set_capacity("1")
    recordings.set_policy("0", "yes")
    assert recordings.inventory()["recordings"][0]["state"] == "export pending"
    assert recordings.inventory()["can_reclaim"] is False
    with pytest.raises(Refusal, match="managed_recording_artifact_limit"):
        recordings.start(IDENTITY, 2, 10, binding)
    with pytest.raises(Refusal, match="managed_recording_in_use"):
        recordings.review_retirement([recording])
    with pytest.raises(Refusal, match="managed_recording_not_found"):
        recordings.request((ACTOR, str(uuid4())), recording, "archive_done")
    with recordings.open_artifact(IDENTITY, recording) as (stream, _):
        assert stream.read() == PAYLOAD
        assert recordings.request(IDENTITY, recording, "archive_done") == {
            "state": "released"
        }
        assert recordings.inventory()["can_reclaim"] is False
    assert recordings.inventory()["can_reclaim"] is True
    replacement = create_recording(recordings)
    assert recordings.inventory()["recordings"][0]["recording"] == replacement


def test_unclaimed_automatic_export_hold_expires(recordings: Recordings) -> None:
    recording = create_recording(recordings, archive_requested=True)
    recordings.pending_exports[recording] = time.monotonic() - 1
    recordings.cleanup()
    assert recording not in recordings.pending_exports
    assert recordings.inventory()["recordings"][0]["state"] == "ready"
