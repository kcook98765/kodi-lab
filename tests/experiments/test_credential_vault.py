from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest

from kodi_lab.managed.broker import Broker
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.credential_vault import (
    DESTINATION,
    TMDB_DESTINATION,
    Vault,
    native_setting,
)
from kodi_lab.managed.protocol import Document, Refusal

SENTINEL = "test-omdb-sentinel+1"
TMDB_SENTINEL = "test-tmdb-sentinel+2"
ALIAS = "ratings-test"
ADDON, SETTING = DESTINATION
TMDB_SETTING = TMDB_DESTINATION[1]


@pytest.fixture
def managed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Controller, str]:
    root = tmp_path / "managed"
    root.mkdir(mode=0o700)
    ctl = Controller(root)
    target = ctl.omega
    slot = uuid4().hex
    target.pointer.write_text(slot)
    target.image_pin.write_text("sha256:" + "a" * 64)
    profile = target.root / "volumes" / slot
    resources = profile / "addons" / ADDON / "resources"
    resources.mkdir(parents=True)
    (resources / "settings.xml").write_text(
        f'<settings><setting type="string" id="{SETTING}" />'
        f'<setting type="string" id="{TMDB_SETTING}" /></settings>'
    )
    (profile / "temp").mkdir()
    (profile / "temp/kodi.log").write_text(f"native observation {SENTINEL}")
    monkeypatch.setattr(
        ctl, "installed", lambda _addon: {"version": "2.0.2", "enabled": True}
    )
    monkeypatch.setattr(target, "ready", lambda: {"state": "ready"})

    def signed(operation: str, payload: dict[str, str]) -> Document:
        assert operation == "managed_v2_setting"
        assert (payload["addon"], payload["key"]) in {DESTINATION, TMDB_DESTINATION}
        path = target.profile() / "userdata" / "addon_data" / ADDON / "settings.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        settings = ET.parse(path).getroot() if path.exists() else ET.Element("settings")
        key = payload["key"]
        row = settings.find(f"setting[@id='{key}']")
        if row is None:
            row = ET.SubElement(settings, "setting", id=key)
        row.text = payload["value"]
        ET.ElementTree(settings).write(path)
        return {"state": "verified"}

    monkeypatch.setattr(target, "signed", signed)
    return ctl, str(uuid4())


def broker(ctl: Controller, actor: str, operation: str, **args: str) -> Document:
    with Broker(ctl.omega.root / "test.sock", ctl, os.getuid()) as service:
        reply = service.dispatch({"actor": actor, "name": operation, "args": args})
    (ctl.omega.root / "test.sock").unlink()
    response = reply["result"]
    assert isinstance(response, dict)
    assert SENTINEL not in json.dumps(response)
    assert TMDB_SENTINEL not in json.dumps(response)
    return response


def call(ctl: Controller, actor: str, operation: str, **args: str) -> Document:
    # Also release the exact fixture socket after a refused dispatch.
    try:
        return broker(ctl, actor, operation, **args)
    finally:
        (ctl.omega.root / "test.sock").unlink(missing_ok=True)


def add(ctl: Controller) -> None:
    call(ctl, "admin", "vault_add", alias=ALIAS, service="OMDb", secret=SENTINEL)


def approve(ctl: Controller, client: str, credential: str, mode: str = "once") -> None:
    scope = dict(
        alias=ALIAS,
        generation="omega",
        client=client,
        credential=credential,
        authority="1",
        mode=mode,
    )
    review = call(ctl, "admin", "vault_review", **scope)["review"]
    call(ctl, "admin", "vault_grant", **scope, review=review)
    with pytest.raises(Refusal, match="credential_review_stale"):
        call(ctl, "admin", "vault_grant", **scope, review=review)


def apply(ctl: Controller, actor: str, credential: str, **overrides: str) -> Document:
    args = dict(
        alias=ALIAS, credential=credential, authority="1", addon=ADDON, setting=SETTING
    )
    return call(ctl, actor, "managed_credential_apply", **(args | overrides))


def test_encrypted_storage_persists_and_protected_recovery(
    managed: tuple[Controller, str], tmp_path: Path
) -> None:
    ctl, actor = managed
    with pytest.raises(Refusal, match="credential_admin_required"):
        call(ctl, actor, "vault_view")
    assert call(ctl, "admin", "vault_view")["entries"] == []
    add(ctl)
    vault = Vault(ctl.omega.root)
    assert SENTINEL.encode() not in vault.data.read_bytes()
    assert (
        vault.data.stat().st_mode & 0o777 == vault.key.stat().st_mode & 0o777 == 0o600
    )
    assert (
        vault.data.parent.stat().st_mode & 0o777
        == vault.key.parent.stat().st_mode & 0o777
        == 0o700
    )
    assert call(Controller(ctl.omega.root), "admin", "vault_view")["entries"][0][
        "configured"
    ]
    backup = tmp_path / "recovery"
    backup.mkdir(mode=0o700)
    restored = Controller(backup)
    shutil.copytree(vault.data.parent, backup / vault.data.parent.name)
    with pytest.raises(Refusal, match="credential_storage_unavailable"):
        call(restored, "admin", "vault_view")
    shutil.copy2(vault.key, backup / vault.key.parent.name / vault.key.name)
    assert Vault(backup).load()["entries"][ALIAS]["secret"] == SENTINEL
    ciphertext = bytearray(vault.data.read_bytes())
    ciphertext[-1] ^= 1
    vault.data.write_bytes(ciphertext)
    with pytest.raises(Refusal, match="credential_storage_unavailable"):
        call(ctl, "admin", "vault_view")


def test_alias_application_is_exact_and_consumes_one_use(
    managed: tuple[Controller, str],
) -> None:
    ctl, actor = managed
    credential = str(uuid4())
    add(ctl)
    approve(ctl, actor, credential)
    assert (
        call(
            ctl, actor, "managed_credential_list", credential=credential, authority="1"
        )["credentials"][0]["alias"]
        == ALIAS
    )
    assert (
        call(
            ctl,
            actor,
            "managed_credential_list",
            credential=str(uuid4()),
            authority="1",
        )["credentials"]
        == []
    )
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, str(uuid4()), credential)
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, alias="missing")
    with pytest.raises(Refusal, match="credential_setting_unsupported"):
        apply(ctl, actor, credential, setting="fanarttv_api_key")
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, setting=TMDB_SETTING)
    with pytest.raises(Refusal, match="managed_generation_unavailable"):
        apply(ctl, actor, credential, generation="nexus")
    with pytest.raises(Refusal, match="managed_acquire_required"):
        apply(ctl, actor, credential)
    call(ctl, actor, "managed_acquire")
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, authority="2")
    assert apply(ctl, actor, credential)["state"] == "verified"
    assert not ctl.omega.network_access()
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential)
    with pytest.raises(Refusal, match="credential_setting_requires_vault_or_manual"):
        call(ctl, actor, "addon_setting", addon=ADDON, key=SETTING, value="ordinary")
    assert "withheld" in call(ctl, actor, "managed_logs")["text"]
    call(ctl, actor, "managed_release")
    assert (
        call(ctl, "admin", "vault_clear_native", generation="omega")["state"]
        == "verified"
    )
    assert "withheld" in call(ctl, "admin", "managed_logs")["text"]


def test_tmdb_grant_cannot_be_reused_for_omdb_and_clear_is_exact(
    managed: tuple[Controller, str],
) -> None:
    ctl, actor = managed
    credential = str(uuid4())
    call(ctl, "admin", "vault_add", alias=ALIAS, service="OMDb API", secret=SENTINEL)
    approve(ctl, actor, credential)
    call(
        ctl,
        "admin",
        "vault_add",
        alias="tmdb-dev",
        service="TMDb",
        secret=TMDB_SENTINEL,
    )
    scope = dict(
        alias="tmdb-dev",
        setting=TMDB_SETTING,
        generation="omega",
        client=actor,
        credential=credential,
        authority="1",
        mode="once",
    )
    with pytest.raises(Refusal, match="credential_provider_mismatch"):
        call(ctl, "admin", "vault_review", **(scope | {"alias": ALIAS}))
    review = call(ctl, "admin", "vault_review", **scope)["review"]
    with pytest.raises(Refusal, match="credential_review_stale"):
        call(
            ctl, "admin", "vault_grant", **(scope | {"setting": SETTING}), review=review
        )
    call(ctl, "admin", "vault_grant", **scope, review=review)
    listed = call(
        ctl, actor, "managed_credential_list", credential=credential, authority="1"
    )["credentials"]
    assert {(row["alias"], row["setting"]) for row in listed} == {
        (ALIAS, SETTING),
        ("tmdb-dev", TMDB_SETTING),
    }
    call(ctl, actor, "managed_acquire")
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, alias="tmdb-dev")
    assert apply(ctl, actor, credential)["state"] == "verified"
    assert (
        apply(ctl, actor, credential, alias="tmdb-dev", setting=TMDB_SETTING)["state"]
        == "verified"
    )
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, alias="tmdb-dev", setting=TMDB_SETTING)
    with pytest.raises(Refusal, match="credential_setting_requires_vault_or_manual"):
        call(
            ctl, actor, "addon_setting", addon=ADDON, key=TMDB_SETTING, value="ordinary"
        )
    assert not ctl.omega.network_access()
    profile = ctl.omega.profile()
    assert native_setting(profile, ADDON, TMDB_SETTING) == TMDB_SENTINEL
    call(ctl, actor, "managed_release")
    assert (
        call(
            ctl, "admin", "vault_clear_native", generation="omega", setting=TMDB_SETTING
        )["state"]
        == "verified"
    )
    assert native_setting(profile, ADDON, TMDB_SETTING) == ""
    assert native_setting(profile, ADDON, SETTING) == SENTINEL


def test_existing_omdb_destination_accepts_a_legacy_tmdb_service_label(
    managed: tuple[Controller, str],
) -> None:
    ctl, actor = managed
    credential = str(uuid4())
    call(ctl, "admin", "vault_add", alias=ALIAS, service="TMDb", secret=SENTINEL)
    approve(ctl, actor, credential)
    call(ctl, actor, "managed_acquire")
    assert apply(ctl, actor, credential)["state"] == "verified"
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential, setting=TMDB_SETTING)


def test_scope_changes_replacement_and_interruption(
    managed: tuple[Controller, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    ctl, actor = managed
    credential = str(uuid4())
    add(ctl)
    approve(ctl, actor, credential)
    call(ctl, actor, "managed_acquire")
    original = ctl.omega.profile()
    item = original / "addons" / ADDON / "changed.py"
    item.write_text("changed")
    with pytest.raises(Refusal, match="credential_grant_stale"):
        apply(ctl, actor, credential)
    item.unlink()
    other = uuid4().hex
    shutil.copytree(original, original.parent / other)
    ctl.omega.pointer.write_text(other)
    with pytest.raises(Refusal, match="credential_grant_stale"):
        apply(ctl, actor, credential)
    ctl.omega.pointer.write_text(original.name)

    signed = ctl.omega.signed

    def failed(operation: str, args: dict[str, str]) -> Document:
        signed(operation, dict(args))
        raise OSError(args["value"])

    monkeypatch.setattr(ctl.omega, "signed", failed)
    with pytest.raises(Refusal, match="credential_native_write_unconfirmed"):
        apply(ctl, actor, credential)
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential)
    approve(ctl, actor, credential, "reusable")
    call(ctl, "admin", "vault_replace", alias=ALIAS, secret="second-test-key")
    with pytest.raises(Refusal, match="credential_not_authorized"):
        apply(ctl, actor, credential)
    call(ctl, "admin", "vault_delete", alias=ALIAS)
    assert call(ctl, "admin", "vault_view")["entries"] == []
