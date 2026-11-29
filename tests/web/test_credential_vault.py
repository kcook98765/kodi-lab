from __future__ import annotations

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from kodi_lab.config import Settings
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import OperationReply, Refusal
from kodi_lab.web.credential_vault import protected_entry
from tests.web.conftest import login

URL = "https://127.0.0.1:8100/credential-vault"
ORIGIN = {"Origin": "https://127.0.0.1:8100"}
SENTINEL = "private-vault-test-sentinel"


def test_protected_vault_masks_entry_and_rejects_bad_requests(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def request(
        _self: BrokerClient,
        actor: str,
        operation: str,
        args: dict[str, str],
    ) -> OperationReply:
        assert actor == "admin"
        if operation == "vault_view":
            return {
                "result": {"entries": [], "grants": [], "audit": []},
                "elapsed_seconds": 0,
            }
        assert operation == "vault_add"
        calls.append(args)
        if args["alias"] == "duplicate":
            raise Refusal("credential_alias_exists")
        return {"result": {"state": "complete"}, "elapsed_seconds": 0}

    monkeypatch.setattr(BrokerClient, "request", request)
    assert client.get(URL).status_code == 401
    csrf = login(client)
    page = client.get(URL)
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert 'type="password"' in page.text
    data = {
        "csrf_token": csrf,
        "operation": "add",
        "alias": "lab-key",
        "service": "OMDb",
        "secret": SENTINEL,
    }
    assert client.post(URL, data=data).status_code == 403
    assert (
        client.post(
            URL, data=data | {"csrf_token": "wrong"}, headers=ORIGIN
        ).status_code
        == 403
    )
    assert client.post(URL, json=data, headers=ORIGIN).status_code == 415
    over_limit = client.post(
        URL, data=data | {"secret": SENTINEL * 200}, headers=ORIGIN
    )
    assert over_limit.status_code == 413 and SENTINEL not in over_limit.text
    assert calls == []
    accepted = client.post(URL, data=data, headers=ORIGIN, follow_redirects=False)
    assert accepted.status_code == 303 and SENTINEL not in str(accepted.headers)
    duplicate = client.post(URL, data=data | {"alias": "duplicate"}, headers=ORIGIN)
    assert duplicate.status_code == 409 and SENTINEL not in duplicate.text
    assert len(calls) == 2


def web_request(port: int, host: str, scheme: str, bind: str = "0.0.0.0") -> Request:
    return Request(
        {
            "type": "http",
            "scheme": scheme,
            "server": (bind, port),
            "path": "/credential-vault",
            "headers": [(b"host", host.encode()), (b"x-forwarded-proto", b"https")],
        }
    )


def test_lan_listener_and_forwarded_header_cannot_select_protected_entry() -> None:
    deployed = Settings(web_access_mode="lan-http", web_vault_loopback_published=True)
    assert protected_entry(web_request(8100, "127.0.0.1:18100", "http"), deployed)
    assert not protected_entry(web_request(8101, "127.0.0.1:18100", "http"), deployed)
    assert not protected_entry(web_request(8101, "127.0.0.1:18100", "https"), deployed)
    assert not protected_entry(
        web_request(8100, "claw.home.arpa:18100", "http"), deployed
    )
    source = Settings(web_access_mode="local-http")
    assert not protected_entry(web_request(8100, "127.0.0.1", "http"), source)
    assert protected_entry(web_request(8100, "127.0.0.1", "http", "127.0.0.1"), source)
    assert not protected_entry(web_request(8100, "lab.home.arpa", "http"), Settings())
    assert protected_entry(web_request(8100, "lab.home.arpa", "https"), Settings())
