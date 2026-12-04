from __future__ import annotations

import json
import runpy
import sqlite3
import sys
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from kodi_lab.managed.controller import Controller
from kodi_lab.managed.packages import Packages, read_zip, sha
from kodi_lab.managed.protocol import Refusal
from kodi_lab.managed.public_relay import approved_connect, approved_tls_hello
from kodi_lab.managed.public_repository import (
    APPROVALS,
    check_inputs,
    passive_repository,
    prerequisite_compatible,
    save,
    stored,
)
from kodi_lab.managed.runtime import Runtime

HOST = "addons.example.invalid"
BASE = f"https://{HOST}/"
FIRST = "repository.fixture.first"
SECOND = "repository.fixture.second"
ADDRESS = "1.1.1.1"  # Numeric test input only. These tests perform no network I/O.
ACTOR = "ddbbc150-bf53-11f1-8b3d-0800200c9a66"
TARGET = "script.fixture.overlap"


def archive(identity: str, manifest: str) -> bytes:
    data = BytesIO()
    with ZipFile(data, "w") as zipped:
        zipped.writestr(f"{identity}/addon.xml", manifest)
    return data.getvalue()


def repository(
    identity: str = FIRST,
    *,
    prefix: str = BASE,
    datadir: str | None = None,
    extra: str = "",
    more_directories: bool = False,
) -> bytes:
    catalog = f"{prefix}index/addons.xml"
    directory = (
        "<dir>"
        f"<info>{catalog}</info>"
        f'<checksum verify="sha256">{catalog}.sha256</checksum>'
        f"<datadir>{datadir or prefix + 'packages/'}</datadir>"
        "<hashes>sha256</hashes></dir>"
    )
    return archive(
        identity,
        (
            f'<addon id="{identity}" version="1.0.0" name="{identity}">'
            '<requires><import addon="xbmc.addon" version="19.0.0"/></requires>'
            '<extension point="xbmc.addon.repository">'
            + directory * (2 if more_directories else 1)
            + '</extension><extension point="xbmc.addon.metadata"/>'
            + extra
            + "</addon>"
        ),
    )


def target(version: str) -> str:
    return (
        f'<addon id="{TARGET}" version="{version}" name="Fixture">'
        '<extension point="xbmc.python.script" library="default.py"/>'
        "</addon>"
    )


def approved_inputs(identity: str = FIRST, version: str = "2.0.0") -> list[bytes]:
    manifest = target(version)
    return [
        repository(identity),
        archive(TARGET, manifest),
        f"<addons>{manifest}{target('9.9.9')}</addons>".encode(),
    ]


def approve(
    root: Path, identity: str = FIRST, version: str = "2.0.0"
) -> dict[str, str]:
    installer, addon, catalog = data = approved_inputs(identity, version)
    result = check_inputs(installer, addon, catalog, ADDRESS)
    save(root, result, data)
    return {**result.info(), "approval_digest": result.identity()}


def test_passive_repository_requires_separate_parser_and_pinned_endpoints() -> None:
    data = repository()
    with pytest.raises(Refusal, match="invalid_addon_id"):
        read_zip(data)
    package, host = passive_repository(data)
    assert (package.id, host) == (FIRST, HOST)
    for installer in (
        repository(datadir="https://example.invalid/packages/"),
        repository(datadir=BASE + "packages/?parameter=yes"),
        repository(prefix="https://example.invalid@other.invalid/"),
        repository(prefix="https://example.invalid:443/"),
        repository(prefix="https://127.0.0.1/"),
        repository(more_directories=True),
    ):
        with pytest.raises(Refusal, match="public_repository_origin"):
            passive_repository(installer)
    for identity in ("repository.xbmc.org", "repository.kodi-lab-v2"):
        with pytest.raises(Refusal, match="public_repository_identity"):
            passive_repository(repository(identity))
    with pytest.raises(Refusal, match="unsupported_extension"):
        passive_repository(repository(extra='<extension point="xbmc.service" />'))


def test_catalog_must_match_exact_version_and_single_entry() -> None:
    installer, addon, catalog = approved_inputs()
    assert check_inputs(installer, addon, catalog, ADDRESS).target.version == "2.0.0"
    for address in ("127.0.0.1", "192.168.1.1", "169.254.169.254", "224.0.0.1"):
        with pytest.raises(Refusal, match="public_repository_address"):
            check_inputs(installer, addon, catalog, address)
    for entries in (target("3.0.0"), target("2.0.0") * 2):
        with pytest.raises(Refusal, match="public_catalog_package_mismatch"):
            check_inputs(
                installer, addon, f"<addons>{entries}</addons>".encode(), ADDRESS
            )
    with pytest.raises(Refusal, match="public_catalog_invalid"):
        check_inputs(installer, addon, b"<!DOCTYPE addons><addons/>", ADDRESS)


def test_select_requires_approval_and_existing_managed_owner(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    with pytest.raises(Refusal, match="managed_acquire_required"):
        controller.perform(
            "managed_public_repository_select", {"repository": FIRST}, actor=ACTOR
        )
    controller.perform("managed_acquire", {}, actor=ACTOR)
    assert controller.public_status()["approvals"] == []
    with pytest.raises(Refusal, match="public_repository_not_approved"):
        controller.perform(
            "managed_public_repository_select", {"repository": FIRST}, actor=ACTOR
        )
    assert not controller.omega.public.session.exists()


def test_select_exact_approval_between_overlapping_repositories(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    one = approve(tmp_path)
    two = approve(tmp_path, SECOND, "3.0.0")
    assert controller.public_status()["approvals"] == [one, two]
    assert controller.public_status()["approval"] is None
    with pytest.raises(Refusal, match="public_approval_mismatch"):
        controller.select_public(SECOND, one["approval_digest"])
    with patch.object(controller.omega, "require_stopped"):
        controller.select_public(SECOND, two["approval_digest"])
    assert controller.public_status()["approval"] == two
    with patch.object(controller.omega, "ready", return_value=True):
        with pytest.raises(Refusal, match="public_package_not_approved"):
            controller.public_install(TARGET, one["version"], one["digest"])
        approve(tmp_path, SECOND, "4.0.0")
        with pytest.raises(Refusal, match="public_approval_mismatch"):
            controller.active_public()


def test_legacy_state_needs_explicit_reapproval_and_stop(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    legacy = tmp_path / "public-approval.json"
    legacy.write_text(json.dumps({"repository": FIRST}))
    saved_profile = controller.omega.pointer
    saved_profile.write_text("retained")
    assert controller.public_status()["legacy_approval_requires_reapproval"]
    assert controller.public_status()["approvals"] == []
    public = controller.omega.public
    public.session.write_text("9999999999.0")
    with (
        patch.object(public, "network") as network,
        pytest.raises(Refusal, match="legacy_public_selection_stop_required"),
    ):
        public.prepare()
    network.assert_not_called()
    assert saved_profile.read_text() == "retained"
    assert legacy.read_text() == json.dumps({"repository": FIRST})


def test_changed_reviewed_archive_fails_readback(tmp_path: Path) -> None:
    approved = tmp_path / "public-approved"
    approved.mkdir()
    data = repository()
    digest = sha(data)
    cached = approved / digest
    cached.write_bytes(data)
    assert stored(tmp_path, digest) == data
    cached.write_bytes(data + b"changed")
    with pytest.raises(Refusal, match="public_approval_mismatch"):
        stored(tmp_path, digest)


def test_bootstrap_refuses_an_installed_repository_identity(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    installer, addon, catalog = approved_inputs()
    approved = check_inputs(installer, addon, catalog, ADDRESS)
    with (
        patch.object(controller, "active_public", return_value=approved),
        patch.object(
            controller, "installed", return_value={"enabled": False}
        ) as lookup,
        patch.object(Packages, "publish") as publish,
        pytest.raises(Refusal, match="public_repository_already_installed"),
    ):
        controller.public_install(
            FIRST, approved.repository.version, approved.repository.digest
        )
    lookup.assert_called_once_with(FIRST)
    publish.assert_not_called()


def test_external_session_limits_agent_runtime_writes(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    controller.perform("managed_acquire", {}, actor=ACTOR)
    controller.omega.public.session.touch()
    data = archive(TARGET, target("2.0.0"))
    Packages(controller.actor_directory(ACTOR), controller.omega.feed).approve(data)
    with (
        patch.object(controller.omega, "rpc", return_value={"addons": []}) as rpc,
        patch.object(controller.omega, "ready", return_value=True),
        patch.object(controller, "install_on_estuary") as native,
    ):
        for action, args in (
            ("managed_navigate", {"action": "select"}),
            ("workspace_deploy", {"addon": TARGET}),
        ):
            with pytest.raises(Refusal, match="public_test_operator_action_required"):
                controller.perform(action, args, actor=ACTOR)
        rpc.assert_not_called()
        with pytest.raises(
            Refusal, match="public_private_package_not_operator_approved"
        ):
            controller.perform(
                "addon_install",
                {"addon": TARGET, "version": "2.0.0", "digest": sha(data)},
                actor=ACTOR,
            )
        native.assert_not_called()


def test_mismatched_repository_record_is_refused(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    record = approve(tmp_path)
    (tmp_path / APPROVALS / (SECOND + ".json")).write_text(json.dumps(record))
    with pytest.raises(Refusal, match="public_approval_mismatch"):
        controller.select_public(SECOND)


def test_failed_public_start_and_stop_revoke_egress(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    runtime = controller.omega
    runtime.public.session.touch()
    with (
        patch.object(runtime.public, "require_unexpired"),
        patch.object(runtime.public, "require_approval"),
        patch.object(runtime.public, "remove") as remove,
        patch.object(runtime, "start", side_effect=Refusal("startup_failed")),
        patch.object(runtime, "stop", side_effect=Refusal("stop_failed")),
    ):
        with pytest.raises(Refusal, match="startup_failed"):
            controller.start_runtime()
        remove.assert_called_once_with()
        remove.reset_mock()
        with pytest.raises(Refusal, match="stop_failed"):
            controller.stop_runtime()
        remove.assert_called_once_with()


def client_hello(host: str, *, extension: bytes = b"") -> bytes:
    def vector(data: bytes, size: int = 2) -> bytes:
        return len(data).to_bytes(size) + data

    name = vector(b"\0" + vector(host.encode()))
    extensions = vector(b"\0\0" + vector(name) + extension)
    data = (
        b"\x03\x03"
        + bytes(32)
        + vector(b"", 1)
        + vector(b"\x13\x01")
        + vector(b"\0", 1)
        + extensions
    )
    return b"\x01" + vector(data, 3)


def test_connect_and_tls_name_pinned() -> None:
    assert approved_connect(f"CONNECT {HOST}:443 HTTP/1.1\r\n\r\n".encode(), HOST)
    assert not approved_connect(b"CONNECT example.invalid:443 HTTP/1.1\r\n\r\n", HOST)
    assert not approved_connect(f"GET https://{HOST}/ HTTP/1.1\r\n\r\n".encode(), HOST)
    assert not approved_connect(f"CONNECT {HOST}:80 HTTP/1.1\r\n\r\n".encode(), HOST)
    assert approved_tls_hello(client_hello(HOST), HOST)
    assert not approved_tls_hello(client_hello("example.invalid"), HOST)
    assert not approved_tls_hello(client_hello(HOST)[:-1], HOST)
    assert not approved_tls_hello(client_hello(HOST, extension=b"\xfe\x0d\0\0"), HOST)


def test_expired_public_selection_cannot_prepare_network(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    public = controller.omega.public
    public.session.write_text(
        json.dumps(
            {
                "repository": FIRST,
                "digest": "a" * 64,
                "deadline": 1,
            }
        )
    )
    with (
        patch.object(public, "network") as network,
        pytest.raises(Refusal, match="public_test_expired"),
    ):
        public.prepare()
    network.assert_not_called()


def test_public_selection_refuses_site_with_other_working_profile(
    tmp_path: Path,
) -> None:
    controller = Controller(tmp_path)
    nexus = tmp_path / "nexus"
    nexus.mkdir(mode=0o700)
    controller.runtimes["nexus"] = Runtime(nexus, generation="nexus")
    controller.runtimes["nexus"].pointer.touch()
    approve(tmp_path)
    with (
        patch.object(controller.omega, "require_stopped"),
        pytest.raises(Refusal, match="public_test_requires_disposable_site"),
    ):
        controller.select_public(FIRST)
    assert not controller.omega.public.session.exists()


def test_interrupted_catalog_reconciles_without_replay(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    public = controller.omega.public
    public.session.touch()
    record = {
        "name": "managed_public_catalog",
        "event": "public_catalog_dispatch",
        "native_pending": True,
    }
    with (
        patch.object(controller, "stop_runtime") as stop,
        patch.object(controller.omega, "signed") as signed,
    ):
        stop.side_effect = public.session.unlink
        controller.reconcile(record)
        stop.assert_called_once_with()
        signed.assert_not_called()


def test_installed_identity_uses_native_inventory_not_display_prefix(
    tmp_path: Path,
) -> None:
    controller = Controller(tmp_path)
    identity = "fixture.neutral"
    data = archive(identity, target("2.0.0").replace(TARGET, identity))
    package = read_zip(data)
    profile = tmp_path / "native"
    installed = profile / "addons" / identity
    installed.mkdir(parents=True)
    with ZipFile(BytesIO(data)) as zipped:
        (installed / "addon.xml").write_bytes(zipped.read(f"{identity}/addon.xml"))
    row = {"addonid": identity, "enabled": True, "version": "2.0.0", "name": "Fixture"}
    with (
        patch.object(controller.runtime, "rpc", return_value={"addons": [row]}),
        patch.object(controller.runtime, "profile", return_value=profile),
        patch.object(controller, "verify_origin") as origin,
    ):
        assert controller.inventory() == []
        assert controller.verify(package, origin=FIRST, exact=True)["addon"] == identity
        origin.assert_called_once_with(identity, expected=FIRST)


def test_external_prerequisite_must_meet_kodi_minimum_and_abi(tmp_path: Path) -> None:
    controller = Controller(tmp_path)
    dependency = "script.fixture.dependency"
    dependency_xml = (
        target("1.5.0")
        .replace(TARGET, dependency)
        .replace("</addon>", '<backwards-compatibility abi="1.1.0"/></addon>')
    )
    installed = read_zip(archive(dependency, dependency_xml))
    root_xml = target("2.0.0").replace(
        "</addon>",
        f'<requires><import addon="{dependency}" version="1.2.0" '
        'minversion="2.0.0"/></requires></addon>',
    )
    package = read_zip(archive(TARGET, root_xml))
    requirement = package.node.find("requires/import")
    assert requirement is not None
    assert not prerequisite_compatible(requirement, installed)
    assert not prerequisite_compatible(
        ET.fromstring('<import version="1.0.0"/>'), installed
    )
    assert prerequisite_compatible(
        ET.fromstring('<import version="1.2.0"/>'), installed
    )
    controller.runtime.material.mkdir()
    (controller.runtime.material / "manifest.xml").write_text("<addons/>")
    with (
        patch.object(controller, "installed", return_value={"enabled": True}),
        patch.object(controller, "verify", return_value={"addon": dependency}),
        pytest.raises(Refusal, match="public_prerequisite_version_unconfirmed"),
    ):
        controller.dependencies(
            package, {dependency: installed}, external_catalog=frozenset({TARGET})
        )


def test_external_catalog_cannot_supply_an_update_to_a_system_prerequisite(
    tmp_path: Path,
) -> None:
    controller = Controller(tmp_path)
    dependency = "script.module.fixture"
    xml = target("2.0.0").replace(
        "</addon>",
        f'<requires><import addon="{dependency}" version="2.0.0"/></requires></addon>',
    )
    package = read_zip(archive(TARGET, xml))
    controller.runtime.material.mkdir()
    (controller.runtime.material / "manifest.xml").write_text(
        f"<addons><addon>{dependency}</addon></addons>"
    )
    with pytest.raises(Refusal, match="public_system_prerequisite_overlap"):
        controller.dependencies(package, {}, external_catalog=frozenset({dependency}))


def test_native_catalog_binds_origin_and_requires_fresh_checksum(
    tmp_path: Path,
) -> None:
    database = tmp_path / "userdata/Database/Addons33.db"
    database.parent.mkdir(parents=True)
    digest = "a" * 64
    with sqlite3.connect(database) as db:
        db.executescript("""
            CREATE TABLE repo (id, addonID, checksum);
            CREATE TABLE addons (id, addonID, version);
            CREATE TABLE addonlinkrepo (idRepo, idAddon);
        """)
        db.execute(
            "INSERT INTO repo VALUES (1, ?, ?), (2, ?, ?)",
            (FIRST, digest, SECOND, digest),
        )
        db.execute(
            "INSERT INTO addons VALUES (1, ?, '1.0.0'), (2, ?, '2.0.0')",
            (TARGET, TARGET),
        )
        db.execute("INSERT INTO addonlinkrepo VALUES (1, 1), (2, 2)")
    log = tmp_path / "temp/kodi.log"
    log.parent.mkdir()
    log.write_text(f"CRepositoryUpdateJob[{SECOND}] checksum not changed.\n")
    root = Path(__file__).resolve().parents[2]
    with patch.dict(
        sys.modules,
        {
            "xbmc": SimpleNamespace(),
            "xbmcaddon": SimpleNamespace(),
            "narrow_bridge": SimpleNamespace(Handler=object),
        },
    ):
        cls = runpy.run_path(str(root / "bridge/managed_v2/service.py"))["Native"]
    native = cls()
    with patch.dict(cls.catalog_rows.__globals__, {"PROFILE": tmp_path}):
        assert native.catalog_entry(SECOND, digest, TARGET, "2.0.0")
        assert not native.catalog_entry(FIRST, digest, TARGET, "2.0.0")
        refused = cls.catalog_rows.__globals__["Refusal"]

        def wait_once(check: Callable[[], bool], error: str, _seconds: int) -> None:
            if not check():
                raise refused(error)

        with patch.object(native, "wait", side_effect=wait_once):
            with (
                patch.object(native, "act"),
                pytest.raises(refused, match="public_catalog_not_confirmed"),
            ):
                native.external_catalog(SECOND, digest, TARGET, "2.0.0")
            with patch.object(
                native,
                "act",
                side_effect=lambda *_: log.write_text(
                    log.read_text()
                    + f"CRepositoryUpdateJob[{SECOND}] checksum not changed.\n"
                ),
            ):
                native.external_catalog(SECOND, digest, TARGET, "2.0.0")
