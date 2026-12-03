"""Archive publishing and Web authority use disposable local roots."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kodi_lab.auth.service import WebAuthenticationService
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import OperationReply, Refusal
from kodi_lab.media_archive import CATEGORIES, ArchiveError, MediaArchive, identity
from tests.web.conftest import ORIGIN, login
from tests.web.test_media_review import confirm, credential, make_png, submit


@pytest.fixture
def archive_root(tmp_path: Path) -> Path:
    root = tmp_path / "archive"
    root.mkdir(mode=0o700)
    for name in CATEGORIES:
        (root / name).mkdir(mode=0o700)
    return root


@pytest.fixture
def archive(
    archive_root: Path, data_root: Path, monkeypatch: pytest.MonkeyPatch
) -> MediaArchive:
    data_root.mkdir(mode=0o700, exist_ok=True)
    config = json.dumps(
        {
            "host_path": str(archive_root),
            "root": identity(archive_root.stat()),
            "directories": {
                key: identity((archive_root / key).stat()) for key in CATEGORIES
            },
            "automatic": ["screenshots"],
        }
    )
    archive = MediaArchive(config, archive_root)
    monkeypatch.setattr("kodi_lab.web.app.MediaArchive", lambda _: archive)
    return archive


def test_archive_skips_partial_and_changed_authority(archive: MediaArchive) -> None:
    data = b"this is a media fixture"
    digest = hashlib.sha256(data).hexdigest()
    folder = archive.mount / "recordings"
    identifier = "9" * 32
    with (
        pytest.raises(RuntimeError, match="interrupted"),
        archive.stage("recordings", identifier, len(data), digest) as staged,
    ):
        staged.write(data[:5])
        assert not list(folder.glob("*.mp4"))
        assert len(list(folder.glob(".kodi-lab-export-*.part"))) == 1
        raise RuntimeError("interrupted")
    with pytest.raises(ArchiveError, match="archive_authority_lost"):
        archive.publish_stream(
            "recordings", identifier, len(data), digest, io.BytesIO(data), lambda: False
        )
    assert not list(folder.iterdir())
    with pytest.raises(ArchiveError, match="archive_integrity"):
        archive.publish_stream(
            "recordings",
            identifier,
            len(data),
            "0" * 64,
            io.BytesIO(data),
            lambda: True,
        )
    assert not list(folder.iterdir())


def test_archive_disk_and_replacement_fail_closed(
    archive: MediaArchive, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    data = b"new"
    digest = hashlib.sha256(data).hexdigest()
    folder = archive.mount / "screenshots"
    older = folder / "user.png"
    older.write_bytes(b"user retained")
    with monkeypatch.context() as patch:
        patch.setattr(
            os,
            "fstatvfs",
            lambda _fd: SimpleNamespace(
                f_frsize=4096, f_bavail=1, f_files=9000, f_favail=9000, f_flag=0
            ),
        )
        with pytest.raises(ArchiveError, match="headroom"):
            archive.publish_stream(
                "screenshots",
                "a" * 32,
                len(data),
                digest,
                io.BytesIO(data),
                lambda: True,
            )
    folder.rename(archive.mount / "old")
    folder.mkdir()
    with pytest.raises(ArchiveError, match="destination_changed"):
        archive.publish_stream(
            "screenshots", "a" * 32, len(data), digest, io.BytesIO(data), lambda: True
        )
    assert (archive.mount / "old" / older.name).read_bytes() == b"user retained"
    assert not list(folder.iterdir())


@pytest.mark.parametrize("inode_count", [0, 10])
def test_archive_allows_unknown_but_not_exhausted_inode_count(
    archive: MediaArchive, monkeypatch: pytest.MonkeyPatch, inode_count: int
) -> None:
    import os

    folder = archive.mount / "recordings"
    folder.chmod(0o777)
    monkeypatch.setattr(
        os,
        "fstatvfs",
        lambda _fd: SimpleNamespace(
            f_frsize=4096, f_bavail=100000, f_files=inode_count, f_favail=0, f_flag=0
        ),
    )
    data = b"complete"
    with archive.directory("recordings"):
        if inode_count:
            with pytest.raises(ArchiveError, match="headroom"):
                archive.publish_stream(
                    "recordings",
                    "a" * 32,
                    len(data),
                    hashlib.sha256(data).hexdigest(),
                    io.BytesIO(data),
                    lambda: True,
                )
        else:
            name = archive.publish_stream(
                "recordings",
                "a" * 32,
                len(data),
                hashlib.sha256(data).hexdigest(),
                io.BytesIO(data),
                lambda: True,
            )
            assert (folder / name).read_bytes() == data
    assert not list(folder.glob("*.part"))


def test_review_archive_keeps_exact_payload_after_internal_deletion(
    archive: MediaArchive, client: TestClient
) -> None:
    data = make_png()
    agent = credential(client)
    screenshot = submit(client, data, agent, "Archive automatically")
    physical = archive.mount / "screenshots" / f"screenshot-{screenshot}.png"
    assert physical.read_bytes() == data
    url = f"/media-review/{screenshot}/export"
    assert client.post(url).status_code == 401
    csrf = login(client)
    assert client.post(url, data={"csrf_token": csrf}).status_code == 403
    duplicate = client.post(url, data={"csrf_token": csrf}, headers=ORIGIN)
    assert duplicate.status_code == 409
    assert physical.read_bytes() == data
    maintenance = client.get("/storage-maintenance").text
    assert "Host directory" in maintenance
    assert "Exported media is outside Kodi Lab's access controls" in maintenance
    physical.rename(physical.with_name("user-managed.png"))
    assert submit(client, data, agent, "Archive automatically") == screenshot
    assert not physical.exists()
    assert client.get(f"/api/media-review/{screenshot}/content").content == data
    assert (
        client.post(url, data={"csrf_token": csrf}, headers=ORIGIN).status_code == 200
    )
    token = confirm(client, csrf, screenshot)
    assert (
        client.post(
            "/media-review/actions/delete",
            data={"csrf_token": csrf, "token": token},
            headers=ORIGIN,
            follow_redirects=False,
        ).status_code
        == 303
    )
    assert physical.read_bytes() == data
    assert physical.with_name("user-managed.png").read_bytes() == data


def test_recording_export_uses_originating_web_session(
    archive: MediaArchive, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = b"sealed recording"
    recording = uuid4().hex
    key = ""
    expected = hashlib.sha256(original).hexdigest()
    status = {
        "state": "ready",
        "recording": recording,
        "sha256": expected,
        "bytes": len(original),
    }

    def request(
        _client: BrokerClient, actor: str, action: str, args: Mapping[str, str]
    ) -> OperationReply:
        assert actor == "admin" and action == "web_recording_status"
        assert args["recording"] == recording
        return {
            "result": {"own": status if args["credential"] == key else None},
            "elapsed_seconds": 0,
        }

    @asynccontextmanager
    async def transfer(
        _client: BrokerClient, actor: str, credential: str, requested: str, *, web: bool
    ) -> AsyncIterator[tuple[asyncio.StreamReader, int]]:
        assert actor == "admin" and web and credential == key and requested == recording
        reader = asyncio.StreamReader()
        reader.feed_data(original)
        reader.feed_eof()
        yield reader, len(original)

    monkeypatch.setattr(BrokerClient, "request", request)
    monkeypatch.setattr(BrokerClient, "download", transfer)
    endpoint = f"/api/managed-kodi/omega/recordings/{recording}/export"
    csrf = login(client)
    ((_, token),) = dict(client.cookies).items()
    key = WebAuthenticationService.token_digest(token)
    assert client.post(endpoint, headers=ORIGIN).status_code == 403
    assert (
        client.post(endpoint, headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf}).status_code
        == 200
    )
    destination = archive.mount / "recordings" / f"recording-{recording}.mp4"
    assert destination.read_bytes() == original
    client.cookies.clear()
    other_csrf = login(client)
    assert (
        client.post(
            endpoint, headers={**ORIGIN, "X-Kodi-Lab-CSRF": other_csrf}
        ).status_code
        == 404
    )
    assert destination.read_bytes() == original


def test_web_auto_export_releases_the_issuing_session_hold(
    archive: MediaArchive, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert archive.config is not None
    archive.config = archive.config.model_copy(
        update={"automatic": frozenset({"recordings"})}
    )
    identifier = uuid4().hex
    payload = b"auto export fixture"
    release = Event()
    finished = {
        "recording": identifier,
        "state": "ready",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
    }
    csrf = login(client)
    ((_, token),) = dict(client.cookies).items()
    issuer = WebAuthenticationService.token_digest(token)

    def broker(
        _client: BrokerClient, actor: str, operation: str, args: Mapping[str, str]
    ) -> OperationReply:
        assert actor == "admin" and args["credential"] == issuer
        result: dict[str, object]
        if operation == "web_recording_start":
            assert args["archive"] == "yes"
            result = {"recording": identifier}
        elif operation == "web_recording_renew":
            raise Refusal("managed_recording_not_active")
        elif operation == "web_recording_status":
            result = {"own": finished}
        else:
            assert operation == "web_recording_archive_done"
            assert args["recording"] == identifier
            release.set()
            result = {"state": "released"}
        return {"elapsed_seconds": 0, "result": result}

    @asynccontextmanager
    async def transfer(
        _client: BrokerClient, actor: str, key: str, recording: str, *, web: bool
    ) -> AsyncIterator[tuple[asyncio.StreamReader, int]]:
        assert actor == "admin" and key == issuer and recording == identifier and web
        reader = asyncio.StreamReader()
        reader.feed_data(payload)
        reader.feed_eof()
        yield reader, len(payload)

    monkeypatch.setattr(BrokerClient, "request", broker)
    monkeypatch.setattr(BrokerClient, "download", transfer)
    response = client.post(
        "/api/managed-kodi/omega/recording",
        headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf},
        json={"preset": "demonstration", "incarnation": "f" * 64},
    )
    assert response.status_code == 200
    assert release.wait(8)
    published = archive.mount / "recordings" / f"recording-{identifier}.mp4"
    assert published.read_bytes() == payload
