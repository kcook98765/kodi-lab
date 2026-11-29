"""Ordinary setup presentation preserves recorded state and explicit authority."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

from kodi_lab.domain import ExternalObservationState
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import OperationReply
from kodi_lab.mcp.stdio_proxy import load_configuration
from kodi_lab.storage.metadata import Base
from kodi_lab.storage.models import ExternalKodiTargetRow
from kodi_lab.web.admin_views import ADMIN_VIEW_COOKIE
from tests.web.conftest import ORIGIN, login
from tests.web.test_kodi_views import household as household


def test_landing_empty_keeps_next_actions_and_advanced_controls(
    client: TestClient,
) -> None:
    assert client.get("/", follow_redirects=False).status_code == 303
    login(client)
    page = client.get("/kodi").text
    assert "No devices registered yet" in page
    assert 'href="/external-kodi"' in page
    assert 'href="/mcp-clients">Open Agents' in page
    assert "Fixture and reset" not in page
    assert '<section id="managed-details"' not in page
    managed = client.get("/managed-kodi").text
    assert 'data-managed-kodi="omega"' in managed
    assert 'id="managed-snapshots-heading"' in managed
    assert 'data-action="managed_prepare"' in managed


@pytest.mark.parametrize("unreachable", [False, True])
def test_home_household_is_recorded_and_network_free(
    client: TestClient,
    database: sessionmaker[Session],
    household: UUID,
    monkeypatch: pytest.MonkeyPatch,
    unreachable: bool,
) -> None:
    if unreachable:
        with database.begin() as session:
            row = session.get(ExternalKodiTargetRow, str(household))
            assert row is not None
            row.observation_state = ExternalObservationState.UNREACHABLE
    login(client)
    context = cast(FastAPI, client.app).state.kodi_lab

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Landing attempted live Kodi I/O or changed authority")

    monkeypatch.setattr(BrokerClient, "request", forbidden)
    for service, names in [
        (context.production_targets, ["probe", "set_enabled", "confirm"]),
        (
            context.external_bridges,
            ["reverify", "attempt_pairing", "capture_screenshot"],
        ),
    ]:
        for name in names:
            monkeypatch.setattr(service, name, forbidden)
    statements: list[str] = []

    def record(
        _conn: Any,
        _cursor: Any,
        statement: str,
        _params: Any,
        _context: Any,
        _executemany: Any,
    ) -> None:
        statements.append(statement)

    bind = database.kw["bind"]
    event.listen(bind, "before_cursor_execute", record)
    try:
        response = client.get("/kodi")
        assert client.get("/").status_code == 200
    finally:
        event.remove(bind, "before_cursor_execute", record)
    assert response.status_code == 200
    primary = response.text
    assert primary.count('class="kodi-card"') == 3
    assert primary.count('class="managed-slot"') == 0
    assert "app.js" not in primary and "managed-resources.js" not in primary
    assert "managed-slots.js" not in primary
    assert "Living room" not in primary
    assert str(household) not in primary
    assert "recorded information" in primary
    assert "Production devices: <strong>1</strong>" in primary
    assert (
        "0 connected, 1 disconnected" in primary
        if unreachable
        else "1 connected, 0 disconnected" in primary
    )
    assert not [
        statement
        for statement in statements
        if re.match(
            r"\s*(INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER)\b", statement, re.I
        )
    ]


def test_managed_status_surfaces_exact_pending_recovery_without_mutation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = {
        "id": "fixture-receipt",
        "generation": "nexus",
        "name": "managed_start",
        "event": "native_dispatch",
        "state": "pending",
    }

    def request(
        broker: BrokerClient, actor: str, operation: str, args: dict[str, str]
    ) -> OperationReply:
        assert actor == "admin"
        if operation == "snapshot_list":
            assert args == {"include_capacity": "true"}
            return {
                "result": {
                    "snapshots": [],
                    "snapshot_capacity": {"used": 0, "capacity": 8, "remaining": 8},
                },
                "elapsed_seconds": 0.0,
            }
        assert operation == "managed_status" and args == {"generation": "nexus"}
        return {
            "result": {"state": "unconfirmed", "operation": receipt},
            "elapsed_seconds": 0.0,
        }

    monkeypatch.setattr(BrokerClient, "request", request)
    assert client.get("/api/managed-kodi/nexus").status_code == 401
    login(client)
    response = client.get("/api/managed-kodi/nexus")
    assert response.status_code == 200
    assert response.json()["profile"]["operation"] == receipt
    assert response.json()["snapshots"] == []
    assert response.json()["snapshot_capacity"] == {
        "used": 0,
        "capacity": 8,
        "remaining": 8,
    }
    page = client.get("/managed-kodi?generation=nexus")
    assert 'data-action="managed_recover"' in page.text
    assert 'data-action="managed_release" hidden' in page.text


def test_agents_requires_deliberate_preset_and_supported_config(
    client: TestClient,
) -> None:
    assert client.get("/mcp-clients").status_code == 401
    csrf = login(client)
    presets = client.get("/api/mcp/presets").json()
    custom = client.post(
        "/api/mcp/presets",
        headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf},
        json={
            "display_name": "0065 Historical acceptance only",
            "template_preset_id": next(
                p["id"] for p in presets if p["display_name"] == "Read-only Inspection"
            ),
            "permissions": ["target.inspect"],
        },
    )
    assert custom.status_code == 201
    page = client.get("/mcp-clients").text
    assert "<h1>Agents</h1>" in page
    assert page.index("Connect a coding agent") < page.index("Create custom preset")
    assert '<option value="" selected>Choose agent access' in page
    recommended = re.search(
        r'<optgroup label="Read-only External Production Kodi inspection">'
        r"(.*?)</optgroup>",
        page,
        re.S,
    )
    assert recommended is not None
    assert re.findall(r'<option value="([^"]+)"', recommended.group(1)) == [
        p["id"] for p in presets if p["display_name"] == "Production Inspection"
    ]
    assert custom.json()["id"] not in recommended.group(1)
    assert "read-only health, add-on and UI-state inspection" in page
    assert "Allow screenshots" in page
    configuration = re.search(r'<pre id="agent-config"[^>]*>(.*?)</pre>', page, re.S)
    assert configuration is not None
    template = json.loads(configuration.group(1))
    assert template["command"] == "kodi-lab-mcp-stdio"
    assert template["args"] == []
    supported = load_configuration(template["env"])
    assert supported.endpoint == "http://127.0.0.1:8100/mcp"
    assert supported.token == "PASTE_NEW_TOKEN_HERE"
    port_help = re.search(r'<p id="agent-port-help">(.*?)</p>', page, re.S)
    assert port_help is not None
    assert "configured port is <strong>8100</strong>" in port_help.group(1)
    assert "<strong>18100</strong> for the Docker host publication" in port_help.group(
        1
    )
    assert "LAN Web address is not supported" in page


@pytest.mark.parametrize("view", ["standard", "development"])
def test_agents_explain_managed_policy_and_existing_local_http(
    client: TestClient, view: str
) -> None:
    login(client)
    client.cookies.set(ADMIN_VIEW_COOKIE, view)
    page = client.get("/mcp-clients").text
    assert "External Production Kodi only" in page
    assert "An unassigned Kodi policy denies access" in page
    assert "only <code>target.inspect</code>" in page
    assert page.index("OpenCode localhost HTTP example") < page.index(
        '<fieldset class="agent-transport">'
    )
    configuration = re.search(
        r'<pre id="agent-local-http-config"([^>]*)>(.*?)</pre>', page, re.S
    )
    assert configuration is not None
    assert 'tabindex="0"' in configuration.group(1)
    assert 'role="region"' in configuration.group(1)
    server = json.loads(configuration.group(2))["mcp"]["kodi-lab"]
    assert server == {
        "type": "remote",
        "url": "http://127.0.0.1:18100/mcp",
        "oauth": False,
        "headers": {"Authorization": "Bearer {env:KODI_LAB_MCP_TOKEN}"},
    }
    assert "another published Web port" in page
    assert "No stdio adapter or LAN listener setup is needed" in page


@pytest.mark.parametrize("view", ["standard", "development"])
def test_agent_configuration_is_a_named_keyboard_region(
    client: TestClient, view: str
) -> None:
    login(client)
    client.cookies.set(ADMIN_VIEW_COOKIE, view)
    page = client.get("/mcp-clients").text
    configuration = re.search(r'<pre id="agent-config"([^>]*)>', page)
    assert configuration is not None
    attributes = configuration.group(1)
    assert 'role="region"' in attributes
    assert 'tabindex="0"' in attributes
    assert 'aria-label="MCP server configuration template"' in attributes


def test_agents_get_preserves_authority_and_never_recovers_token(
    client: TestClient, database: sessionmaker[Session], household: UUID
) -> None:
    csrf = login(client)
    headers = {**ORIGIN, "X-Kodi-Lab-CSRF": csrf}
    presets = client.get("/api/mcp/presets").json()
    ordinary = client.post(
        "/api/mcp/clients",
        headers=headers,
        json={
            "display_name": "My agent",
            "preset_id": next(
                p["id"] for p in presets if p["display_name"] == "Production Inspection"
            ),
        },
    )
    assert ordinary.status_code == 201
    identity = ordinary.json()["id"]
    credential = client.post(
        f"/api/mcp/clients/{identity}/credentials",
        headers=headers,
        json={"expiration_seconds": 86400},
    )
    assert credential.status_code == 201

    def snapshot() -> dict[str, list[str]]:
        with database() as session:
            return {
                table.name: sorted(
                    repr(tuple(row)) for row in session.execute(select(table))
                )
                for table in Base.metadata.sorted_tables
                if table.name != "web_sessions"
            }

    before = snapshot()
    page = client.get("/mcp-clients").text
    assert snapshot() == before
    assert credential.json()["token"] not in page
    assert 'data-token-result tabindex="-1"' in page
    assert "<code data-token></code>" in page
    assert '<details class="agent-client-details">' in page
    assert (
        '<details id="agent-advanced" data-agent-advanced class="agent-advanced">'
        in page
    )
    assert 'Client name <input name="display_name" value="My agent"' in page
    assert 'aria-label="Policy for Living room"' in page
    assert f'data-target-id="{household}"' in page
    for action in [
        "issue",
        "rotate",
        "revoke",
        "grant",
        "remove-grant",
        "grant-production-scope",
    ]:
        assert f'data-action="{action}"' in page
    assert "Exact permissions to grant" in page
    assert "Advanced permissions and development access" in page


@pytest.mark.parametrize("view", ["standard", "development"])
@pytest.mark.parametrize("populated", [False, True])
def test_agents_prioritize_existing_clients(
    client: TestClient, view: str, populated: bool
) -> None:
    csrf = login(client)
    client.cookies.set(ADMIN_VIEW_COOKIE, view)
    if populated:
        preset = next(
            p
            for p in client.get("/api/mcp/presets").json()
            if p["display_name"] == "Production Inspection"
        )
        created = client.post(
            "/api/mcp/clients",
            headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf},
            json={"display_name": "My agent", "preset_id": preset["id"]},
        )
        assert created.status_code == 201
        issued = client.post(
            f"/api/mcp/clients/{created.json()['id']}/credentials",
            headers={**ORIGIN, "X-Kodi-Lab-CSRF": csrf},
            json={"expiration_seconds": 86400},
        )
        assert issued.status_code == 201
    page = client.get("/mcp-clients").text
    if populated:
        assert page.index('id="agent-clients-heading"') < page.index(
            "data-agent-onboarding"
        )
        assert "<details data-agent-onboarding>" in page
        assert "<summary>Connect another agent</summary>" in page
        assert "My agent" in page
    else:
        assert "<details data-agent-onboarding open>" in page
        assert "<summary>Connect your first agent</summary>" in page
    assert page.count('id="agent-clients-heading"') == 1
    assert page.count('data-token-result tabindex="-1"') == 1
    assert "Trusted LAN HTTP is unencrypted." in page
    if destination := os.getenv("KODI_ADMIN_VIEW_EVIDENCE"):
        root = Path(destination)
        root.mkdir(parents=True, exist_ok=True)
        (
            root / f"agents-{view}-{'populated' if populated else 'empty'}.html"
        ).write_text(page)
