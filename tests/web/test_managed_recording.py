"""Private recording transfer uses the same MCP wire authentication."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response

from kodi_lab.application.mcp_administration import FULL_LAB_CONTROL_PRESET_ID
from kodi_lab.managed import recording_maintenance
from kodi_lab.managed.broker import Broker, BrokerClient
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.protocol import OperationReply, Refusal
from kodi_lab.managed.recording import Recordings
from tests.web.conftest import ORIGIN, login


def test_recording_transfer_keeps_credential_private_and_checks_current_authority(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert isinstance(client.app, FastAPI)
    administration = client.app.state.kodi_lab.mcp_administration
    owner = administration.create_client(
        display_name="Recording owner",
        preset_id=FULL_LAB_CONTROL_PRESET_ID,
        trusted_managed_lab=True,
    )
    observer = administration.create_client(
        display_name="Recording observer", preset_id=FULL_LAB_CONTROL_PRESET_ID
    )
    credential = administration.issue_credential(owner.id)
    other = administration.issue_credential(observer.id)
    recording = uuid4().hex
    calls: list[tuple[str, str, str]] = []
    expected = b"sealed MP4 fixture"

    @asynccontextmanager
    async def download(
        _client: BrokerClient, actor: str, key: str, requested: str
    ) -> AsyncIterator[tuple[asyncio.StreamReader, int]]:
        calls.append((actor, key, requested))
        reader = asyncio.StreamReader()
        reader.feed_data(expected)
        reader.feed_eof()
        yield reader, len(expected)

    monkeypatch.setattr(BrokerClient, "download", download)
    headers = {
        "Content-Type": "application/vnd.kodi-lab.recording",
        "X-Kodi-Lab-Recording": recording,
        "Content-Length": "0",
    }
    assert client.post("/mcp", headers=headers).status_code == 401
    assert (
        client.post(
            "/mcp", headers={**headers, "Authorization": f"Bearer {other.token}"}
        ).status_code
        == 403
    )
    assert not calls
    response = client.post(
        "/mcp", headers={**headers, "Authorization": f"Bearer {credential.token}"}
    )
    assert response.status_code == 200
    assert response.content == expected
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"] == "video/mp4"
    assert calls == [(str(owner.id), str(credential.credential.id), recording)]
    administration.revoke_credential(owner.id, credential.credential.id)
    assert (
        client.post(
            "/mcp", headers={**headers, "Authorization": f"Bearer {credential.token}"}
        ).status_code
        == 401
    )
    assert len(calls) == 1


def test_recording_administration_requires_session_and_exact_confirmation(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "managed"
    root.mkdir(mode=0o700)
    store = Recordings(tmp_path / "recordings")
    actor, credential = str(uuid4()), str(uuid4())
    kept, removed = uuid4().hex, uuid4().hex
    for recording in (kept, removed):
        (store.root / (recording + ".mp4")).write_bytes(b"video")
        (store.root / (recording + ".json")).write_text(
            json.dumps(
                {
                    "identity": [actor, credential],
                    "result": {
                        "recording": recording,
                        "state": "ready",
                        "bytes": 5,
                        "generation": "omega",
                    },
                }
            )
        )
    base = "/storage-maintenance/recordings"
    with Broker(tmp_path / "rec.sock", Controller(root), os.getuid(), store) as broker:

        def use_broker(
            _client: BrokerClient, actor: str, name: str, args: Mapping[str, str]
        ) -> OperationReply:
            return broker.dispatch({"actor": actor, "name": name, "args": dict(args)})

        monkeypatch.setattr(BrokerClient, "request", use_broker)
        for name in recording_maintenance.OPERATIONS:
            with pytest.raises(Refusal, match="storage_maintenance_admin_required"):
                use_broker(BrokerClient(Path()), actor, name, {})
        with pytest.raises(Refusal, match="permission_denied"):
            use_broker(
                BrokerClient(Path()),
                "admin",
                "managed_recording_status",
                {"credential": credential},
            )

        assert client.get("/storage-maintenance").status_code == 401
        assert (
            client.post(
                f"{base}/review", data={"recording": kept, "csrf_token": "missing"}
            ).status_code
            == 401
        )
        csrf = login(client)
        page = client.get("/storage-maintenance")
        assert "2 of 8 slots used" in page.text
        assert actor not in page.text and credential not in page.text
        assert "Omega" in page.text and kept in page.text and removed in page.text

        def post(
            operation: str,
            data: Mapping[str, str | list[str]],
            *,
            origin: str = ORIGIN["Origin"],
        ) -> Response:
            return client.post(
                f"{base}/{operation}",
                headers={"Origin": origin},
                data={"csrf_token": csrf, **data},
                follow_redirects=False,
            )

        assert (
            post(
                "capacity", {"capacity": "1"}, origin="http://invalid.test"
            ).status_code
            == 403
        )
        assert (
            post("capacity", {"capacity": "1", "csrf_token": "wrong"}).status_code
            == 403
        )
        assert post("capacity", {"capacity": "33"}).status_code == 422
        assert post("capacity", {"capacity": "1"}).status_code == 303
        assert "2 of 1 slots used" in client.get("/storage-maintenance").text
        assert post("review", {"recording": "../protected"}).status_code == 422
        assert post("review", {"recording": [kept, kept]}).status_code == 422

        response = post("review", {"recording": [kept, removed]})
        assert response.status_code == 200
        assert "Delete 2 broker copies" in response.text
        assert 'href="/storage-maintenance#recording-storage">Cancel' in response.text
        token = response.text.split('name="token" value="', 1)[1].split('"', 1)[0]
        assert post("delete", {"token": token}).status_code == 422
        assert (
            post("delete", {"token": token + "0", "confirmed": "yes"}).status_code
            == 409
        )
        assert store.request((actor, credential), kept, "status")["state"] == "ready"
        store.request((actor, credential), removed, "delete")
        assert post("delete", {"token": token, "confirmed": "yes"}).status_code == 409
        assert store.request((actor, credential), kept, "status")["state"] == "ready"

        response = post("review", {"recording": kept})
        token = response.text.split('name="token" value="', 1)[1].split('"', 1)[0]
        assert post("delete", {"token": token, "confirmed": "yes"}).status_code == 303
        assert "No retained recordings." in client.get("/storage-maintenance").text
        assert post("delete", {"token": token, "confirmed": "yes"}).status_code == 409


def test_web_recording_requires_authenticated_issuing_session(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    recording = uuid4().hex
    issuer = ""
    calls: list[str] = []
    data = b"private web recording"
    base = f"/api/managed-recordings/{recording}"

    @asynccontextmanager
    async def transfer(
        _client: BrokerClient, actor: str, key: str, requested: str, *, web: bool
    ) -> AsyncIterator[tuple[asyncio.StreamReader, int]]:
        assert actor == "admin" and web and requested == recording and len(key) == 64
        calls.append(key)
        if key != issuer:
            raise Refusal("managed_recording_not_found")
        reader = asyncio.StreamReader()
        reader.feed_data(data)
        reader.feed_eof()
        yield reader, len(data)

    def request(
        _client: BrokerClient, actor: str, action: str, args: Mapping[str, str]
    ) -> OperationReply:
        assert actor == "admin"
        assert action == "web_recording_stop"
        if args["credential"] != issuer:
            raise Refusal("managed_recording_not_found")
        return {"result": {"state": "finalizing"}, "elapsed_seconds": 0}

    monkeypatch.setattr(BrokerClient, "download", transfer)
    monkeypatch.setattr(BrokerClient, "request", request)
    assert client.get(base + "/download").status_code == 401
    assert not calls
    login(client)
    issuing = dict(client.cookies)
    ((_, value),) = issuing.items()
    from kodi_lab.auth.service import WebAuthenticationService

    issuer = WebAuthenticationService.token_digest(value)
    response = client.get(base + "/download")
    assert response.status_code == 200 and response.content == data
    assert response.headers["Cache-Control"] == "no-store"
    assert (client.post(base + "/stop", headers=ORIGIN).status_code) == 403
    client.cookies.clear()
    csrf = login(client)
    assert client.get(base + "/download").status_code == 404
    assert (
        client.post(
            base + "/stop", headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf}
        ).status_code
        == 404
    )


def test_managed_viewer_explains_recording_retrieval(client: TestClient) -> None:
    login(client)
    page = client.get("/managed-kodi")
    assert page.status_code == 200
    assert (
        "Download your recording from this login session before it expires."
        in page.text
    )
    assert "A new login cannot retrieve it." in page.text
