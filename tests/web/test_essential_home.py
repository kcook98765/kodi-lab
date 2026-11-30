"""Essential presentation cannot widen authority or mutate runtime state."""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kodi_lab.application.mcp_administration import FULL_LAB_CONTROL_PRESET_ID
from kodi_lab.host_bootstrap import WEB_PRESENTATION_MARKER
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import OperationReply
from kodi_lab.web.essential import (
    FIRST_RUN_COOKIE,
    HOME_VIEW_COOKIE,
    fresh_presentation,
    storage_status,
)
from tests.web.conftest import ORIGIN, login


def test_existing_browser_choice_and_checklist(client: TestClient) -> None:
    assert client.get("/kodi?view=essential", follow_redirects=False).status_code == 303
    csrf = login(client)
    assert "Overview" in client.get("/kodi").text
    data = {"mode": "essential", "csrf_token": csrf, "generation": "omega"}
    assert client.post("/kodi/presentation", data=data).status_code == 403
    assert (
        client.post(
            "/kodi/presentation", data=data | {"csrf_token": "wrong"}, headers=ORIGIN
        ).status_code
        == 403
    )
    result = client.post(
        "/kodi/presentation", data=data, headers=ORIGIN, follow_redirects=False
    )
    assert result.status_code == 303
    assert result.headers["cache-control"] == "no-store"
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=lax" in result.headers["set-cookie"]
    assert client.cookies.get(HOME_VIEW_COOKIE) == "essential"
    page = client.get("/kodi").text
    assert "Kodi Lab home" in page
    assert "Show checklist" in page
    for mode, expected in (("show", True), ("hide", False)):
        response = client.post(
            "/kodi/presentation", data=data | {"mode": mode}, headers=ORIGIN
        )
        assert response.status_code == 200
        assert client.cookies.get(FIRST_RUN_COOKIE) == mode
        assert ("Copy a starter prompt" in client.get("/kodi").text) == expected
    response = client.post(
        "/kodi/presentation", data=data | {"mode": "advanced"}, headers=ORIGIN
    )
    assert "Overview" in response.text
    assert "Kodi Lab home" not in client.get("/kodi").text
    assert client.get("/settings").status_code == 200
    assert client.get("/managed-kodi?generation=nexus").status_code == 200


def test_fresh_default_is_site_evidence(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf = login(client)
    monkeypatch.setattr("kodi_lab.web.app.fresh_presentation", lambda _root: True)
    assert "Hide checklist" in client.get("/kodi").text
    client.post(
        "/kodi/presentation",
        data={"mode": "hide", "csrf_token": csrf, "generation": "omega"},
        headers=ORIGIN,
    )
    assert "Copy a starter prompt" not in client.get("/kodi?setup=show").text
    assert "Overview" in client.get("/kodi?view=advanced").text
    client.cookies.delete(FIRST_RUN_COOKIE)
    assert "Hide checklist" in client.get("/kodi").text


def test_marker_malformed_or_symlink_uses_advanced(tmp_path: Path) -> None:
    marker = tmp_path / WEB_PRESENTATION_MARKER
    marker.parent.mkdir()
    assert not fresh_presentation(tmp_path)
    marker.write_bytes(b'{"version":2}\n')
    assert not fresh_presentation(tmp_path)
    marker.write_bytes(b'{"version":1}\n')
    assert fresh_presentation(tmp_path)
    other = marker.with_name("other")
    marker.rename(other)
    marker.symlink_to(other)
    assert not fresh_presentation(tmp_path)


def test_agent_activity_uses_current_credential_only(client: TestClient) -> None:
    login(client)
    assert isinstance(client.app, FastAPI)
    service = client.app.state.kodi_lab.mcp_administration
    agent = service.create_client(
        display_name="Configured agent",
        preset_id=FULL_LAB_CONTROL_PRESET_ID,
        trusted_managed_lab=True,
    )
    assert "Managed agent configured" in client.get("/kodi?view=essential").text
    credential = service.issue_credential(agent.id)
    page = client.get("/kodi?view=essential").text
    assert "Successful authentication has not been recorded" in page
    assert credential.token not in page
    response = client.post(
        "/mcp",
        headers={
            "Authorization": f"Bearer {credential.token}",
            "Accept": "application/json, text/event-stream",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            },
        },
    )
    assert response.status_code == 200
    page = client.get("/kodi?view=essential").text
    assert "Last verified authentication" in page
    assert "Current connection and task activity are unknown" in page
    service.revoke_credential(agent.id, credential.credential.id)
    page = client.get("/kodi?view=essential").text
    assert "Last verified authentication" not in page


def test_compact_status_retains_existing_authorization(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def request(
        _self: BrokerClient, actor: str, name: str, args: dict[str, str]
    ) -> OperationReply:
        assert actor == "admin"
        assert not args
        calls.append(name)
        return {"result": {"state": "stopped"}, "elapsed_seconds": 0}

    monkeypatch.setattr(BrokerClient, "request", request)
    endpoint = "/api/managed-kodi/omega?include_snapshots=false"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get(endpoint).json() == {"profile": {"state": "stopped"}}
    assert calls == ["managed_status"]
    assert client.get("/kodi?view=essential").status_code == 200
    assert calls == ["managed_status"]


def test_storage_freshness_does_not_invent_admission_threshold() -> None:
    observation: dict[str, Any] = {
        "filesystems": [
            {
                "scopes": ["Application data", "Repository data"],
                "state": "measured",
            },
            {
                "scopes": ["Managed state"],
                "state": "measured",
                "available": 32 * 1024**3,
                "stale": True,
                "age": 150,
            },
        ],
        "stale": True,
        "warning": False,
        "automatic_feed": {"enabled": True, "completed_at": 1760000000},
    }
    observation["managed_space"] = observation["filesystems"][1]
    result = storage_status(observation)
    assert result["state"] == "Unknown"
    assert result["available"] == "32.0 GiB"
    assert result["auto_enabled"] is None
    assert result["last_cleanup"] is not None
    assert storage_status(observation | {"warning": True})["state"] == "Low"
