from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from kodi_lab.broker.storage_inventory import automatic_feed_inventory
from kodi_lab.managed import controller as managed
from kodi_lab.managed import feed_retirement
from kodi_lab.managed import packages as managed_packages
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.feed_retirement import FeedCapacity, FeedRetirement
from kodi_lab.managed.packages import FEED_METADATA_ALLOWANCE, Package
from kodi_lab.managed.protocol import Refusal
from kodi_lab.managed.runtime import LABEL, Runtime, atomic

ADDON = "script.retirementfixture"


class Interrupted(BaseException):
    pass


def archive(version: str, *, payload: str = "original") -> bytes:
    stream = io.BytesIO()
    with ZipFile(stream, "w") as bundle:
        bundle.writestr(
            f"{ADDON}/addon.xml",
            f'<addon id="{ADDON}" name="Fixture" version="{version}">'
            '<extension point="xbmc.python.script" library="default.py"/></addon>',
        )
        bundle.writestr(f"{ADDON}/default.py", f"print({payload!r})")
    return stream.getvalue()


@pytest.fixture
def site(tmp_path: Path) -> Controller:
    root = tmp_path / "site"
    root.mkdir(mode=0o700)
    return Controller(root)


def book(site: Controller) -> FeedRetirement:
    return FeedRetirement(
        site.omega.root, site.omega.root, site.omega.target, "fixture-engine"
    )


def path_for(site: Controller, package: Package) -> Path:
    return (
        site.omega.private_feed
        / "zips"
        / package.id
        / f"{package.id}-{package.version}.zip"
    )


def publish(site: Controller, version: str, *, payload: str = "original") -> Package:
    pkg = site.packages.approve(archive(version, payload=payload))
    site.packages.publish(pkg, retirement=book(site))
    return pkg


def test_publishes_only_manifest_artwork_and_replaces_it(site: Controller) -> None:
    feed = site.omega.private_feed

    def candidate(icon: bytes, include_fanart: bool) -> Package:
        data = io.BytesIO()
        fanart = "<fanart>resources/background.jpg</fanart>" if include_fanart else ""
        with ZipFile(data, "w") as archive:
            archive.writestr(
                f"{ADDON}/addon.xml",
                f'<addon id="{ADDON}" name="Fixture" version="1.0.0">'
                '<extension point="xbmc.python.script" library="default.py"/>'
                '<extension point="xbmc.addon.metadata"><assets>'
                f"<icon>resources/icon.png</icon>{fanart}"
                "<screenshot>resources/missing.png</screenshot>"
                "<banner>resources/not-art.txt</banner>"
                "</assets></extension></addon>",
            )
            for name, content in {
                "default.py": b"pass",
                "resources/icon.png": icon,
                "resources/background.jpg": b"fixture background",
                "resources/unreferenced.png": b"unreferenced",
                "resources/not-art.txt": b"text",
            }.items():
                archive.writestr(f"{ADDON}/{name}", content)
        return site.packages.approve(data.getvalue())

    def published(package: Package) -> dict[str, Path]:
        checksum, _ = site.packages.publish(package, retirement=book(site))
        catalog = (feed / "addons.xml").read_bytes()
        assert checksum == managed_packages.sha(catalog)
        assert path_for(site, package).read_bytes() == package.data
        result = {}
        for asset in ET.fromstring(catalog).findall("addon/extension/assets/*"):
            assert asset.text is not None
            result[asset.tag] = feed / "zips" / ADDON / asset.text
        return result

    first = published(candidate(b"first image", True))
    assert set(first) == {"icon", "fanart"}
    assert first["icon"].read_bytes() == b"first image"
    assert first["fanart"].read_bytes() == b"fixture background"
    replacement = candidate(b"second image", False)
    second = published(replacement)
    assert set(second) == {"icon"}
    assert second["icon"] != first["icon"]
    assert second["icon"].read_bytes() == b"second image"
    assert not any(path.exists() for path in first.values())
    assert len(list(second["icon"].parent.iterdir())) == 1
    assert replacement.node.findtext("extension/assets/icon") == "resources/icon.png"


def eligible(site: Controller) -> bool:
    tracker = book(site)
    state = tracker.read()
    if not state.pending:
        return False
    return tracker.prove(state, state.pending[0]) is not None


def idle_engine(monkeypatch: pytest.MonkeyPatch, *, observed: str = "") -> None:
    def idle(native: Runtime, engine: str | None) -> bool:
        assert native.generation == "omega"
        assert engine == "fixture-engine"
        return observed == ""

    monkeypatch.setattr(managed, "runtime_idle", idle)


def test_keeps_canonical_bytes_current_copy_and_unknown_legacy(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = publish(site, "1.0.0")
    legacy = path_for(site, first).parent / f"{ADDON}-0.1.0.zip"
    legacy.write_bytes(b"unknown history")
    second = publish(site, "2.0.0")
    assert path_for(site, first).read_bytes() == first.data
    assert eligible(site)
    idle_engine(monkeypatch)
    site.resume_feed_cleanup()
    assert not path_for(site, first).exists()
    assert not path_for(site, first).with_suffix(".zip.sha256").exists()
    assert path_for(site, second).read_bytes() == second.data
    assert site.packages.get(first.digest).data == first.data
    assert legacy.read_bytes() == b"unknown history"


def test_only_completed_automatic_retirement_is_reported(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    obsolete = publish(site, "1.0.0")
    current = publish(site, "2.0.0")
    idle_engine(monkeypatch)
    paused = site.storage_maintenance.policy_file
    paused.touch()
    site.resume_feed_cleanup()
    assert automatic_feed_inventory(site.omega.root) == {
        "enabled": False,
        "completed_at": None,
    }
    assert path_for(site, obsolete).exists()
    paused.unlink()
    site._feed_generation_cursor = 0
    site.resume_feed_cleanup()
    observed = automatic_feed_inventory(site.omega.root)
    assert observed is not None and observed["enabled"] is True
    assert type(observed["completed_at"]) is int
    assert not path_for(site, obsolete).exists()
    assert path_for(site, current).read_bytes() == current.data
    assert site.packages.get(obsolete.digest).data == obsolete.data


def test_same_version_uses_current_path_and_retains_both_approved_archives(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = publish(site, "1.0.0")
    second = publish(site, "1.0.0", payload="changed")
    idle_engine(monkeypatch)
    site.resume_feed_cleanup()
    assert not book(site).read().pending
    assert path_for(site, first).read_bytes() == second.data
    assert site.packages.get(first.digest).data == first.data


@pytest.mark.parametrize(
    "protection", ["catalog", "canonical_changed", "copy_changed", "public", "hold"]
)
def test_declines_retirement_on_protection_or_identity_drift(
    site: Controller, monkeypatch: pytest.MonkeyPatch, protection: str
) -> None:
    first = publish(site, "1.0.0")
    publish(site, "2.0.0")
    original = site.omega.root / "approved" / (first.digest + ".zip")
    if protection == "catalog":
        (site.omega.root / "catalog.json").write_text(json.dumps([first.digest]))
    elif protection == "canonical_changed":
        original.write_bytes(b"changed canonical")
    elif protection == "copy_changed":
        path_for(site, first).write_bytes(b"changed copy")
    elif protection == "public":
        site.omega.public.session.write_text("pending test")
    else:
        book(site).hold.write_text("protect recovery")
    idle_engine(monkeypatch)
    site.resume_feed_cleanup()
    assert path_for(site, first).exists()
    assert book(site).read().pending


@pytest.mark.parametrize("protect", ["active", "native_pending"])
def test_native_work_blocks_feed_removal(
    site: Controller, monkeypatch: pytest.MonkeyPatch, protect: str
) -> None:
    first = publish(site, "1.0.0")
    publish(site, "2.0.0")
    if protect == "active":
        idle_engine(monkeypatch, observed="container")
    else:
        idle_engine(monkeypatch)
        site.write_operation(
            {"name": "addon_install", "state": "pending", "native_pending": True}
        )
    site.resume_feed_cleanup()
    assert path_for(site, first).exists()


@pytest.mark.parametrize("committed", [False, True])
def test_interrupted_publication_reconciles_only_verified_index(
    site: Controller, monkeypatch: pytest.MonkeyPatch, committed: bool
) -> None:
    first = publish(site, "1.0.0")
    second = site.packages.approve(archive("2.0.0"))

    def interrupt(_book: FeedRetirement) -> None:
        raise Interrupted

    def fail_before_checksum(path: Path, data: bytes) -> None:
        if path.name == "addons.xml.sha256":
            raise Interrupted
        atomic(path, data)

    with monkeypatch.context() as faults:
        if committed:
            faults.setattr(FeedRetirement, "confirm_publication", interrupt)
        else:
            faults.setattr(managed_packages, "atomic", fail_before_checksum)
        with pytest.raises(Interrupted):
            site.packages.publish(second, retirement=book(site))
    assert path_for(site, first).exists()
    assert book(site).read().planned
    idle_engine(monkeypatch)
    recreated = Controller(site.omega.root)
    recreated.resume_feed_cleanup()
    assert path_for(site, first).exists()
    recreated.resume_feed_cleanup()
    assert path_for(site, first).exists() is not committed
    assert path_for(site, second).exists()
    assert site.packages.get(first.digest).data == first.data


def test_durable_deletion_phase_retries_partial_retirement(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = publish(site, "1.0.0")
    publish(site, "2.0.0")
    target = path_for(site, first)
    sidecar = target.with_suffix(".zip.sha256")
    idle_engine(monkeypatch)
    unlink = Path.unlink

    def fail_checksum(path: Path, *args: object, **kwargs: object) -> None:
        if path == sidecar:
            raise OSError("injected checksum unlink failure")
        unlink(path, missing_ok=bool(kwargs.get("missing_ok", False)))

    with monkeypatch.context() as faults:
        faults.setattr(Path, "unlink", fail_checksum)
        site.resume_feed_cleanup()
    assert not target.exists()
    assert sidecar.exists()
    assert book(site).read().pending[0].phase == "removing"
    site.resume_feed_cleanup()
    assert not sidecar.exists()
    assert not book(site).read().pending


def test_changed_file_after_proof_is_preserved(site: Controller) -> None:
    first = publish(site, "1.0.0")
    publish(site, "2.0.0")
    tracker = book(site)
    state = tracker.read()
    pending = state.pending[0]
    proof = tracker.prove(state, pending)
    assert proof is not None
    path_for(site, first).write_bytes(b"replacement")
    assert not tracker.retire(state, pending, proof)
    assert path_for(site, first).read_bytes() == b"replacement"


def test_inconsistent_ledger_cannot_retire_a_current_path(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = publish(site, "1.0.0")
    second = publish(site, "2.0.0")
    tracker = book(site)
    state = tracker.read()
    assert state.current is not None
    published = state.current.copies[0]
    tracker.write(
        state.model_copy(
            update={
                "current": state.current.model_copy(update={"copies": ()}),
                "pending": (feed_retirement.PendingCopy(artifact=published),),
            }
        )
    )
    idle_engine(monkeypatch)
    site.resume_feed_cleanup()
    assert path_for(site, first).exists()
    assert path_for(site, second).read_bytes() == second.data


def test_capacity_refuses_only_a_new_obligation_without_touching_feed(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(site, "1.0.0")
    second = publish(site, "2.0.0")
    monkeypatch.setattr(feed_retirement, "PENDING_LIMIT", 1)
    with pytest.raises(FeedCapacity, match="feed_retirement_capacity"):
        publish(site, "3.0.0")
    assert len(book(site).read().pending) == 1
    assert path_for(site, second).read_bytes() == second.data
    assert not (path_for(site, second).parent / f"{ADDON}-3.0.0.zip").exists()
    replacement = publish(site, "2.0.0", payload="same-path")
    assert path_for(site, replacement).read_bytes() == replacement.data


def test_renamed_labelled_runtime_blocks_cleanup(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    native = site.omega

    def command(*args: str, deadline: float) -> str:
        assert deadline > 0
        if args[0] == "info":
            return "fixture-engine"
        if args[:2] == ("ps", "-aq"):
            return ""
        assert f"label={LABEL}={native.target}" in args
        return "b" * 64 + " renamed-kodi"

    monkeypatch.setattr(feed_retirement, "docker_read", command)
    assert not feed_retirement.runtime_idle(native, "fixture-engine")


def test_recovery_hold_appearing_during_intent_commit_blocks_unlink(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = publish(site, "1.0.0")
    publish(site, "2.0.0")
    tracker = book(site)
    state = tracker.read()
    pending = state.pending[0]
    proof = tracker.prove(state, pending)
    assert proof is not None
    write = tracker.write

    def hold(commit: feed_retirement.FeedState) -> None:
        write(commit)
        tracker.hold.write_text("protect recovery")

    with monkeypatch.context() as fault:
        fault.setattr(tracker, "write", hold)
        assert not tracker.retire(state, pending, proof)
    assert path_for(site, first).read_bytes() == first.data
    assert tracker.read().pending[0].phase == "removing"


def test_publication_headroom_refuses_before_the_journal_or_feed_changes(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    previous = publish(site, "1.0.0")
    pending = site.packages.approve(archive("2.0.0"))
    tracker = book(site)
    receipt = tracker.record.read_bytes()
    index = (tracker.feed / "addons.xml").read_bytes()
    fragment = 4096
    reserve = FEED_METADATA_ALLOWANCE // fragment
    staged_receipts = 2 * feed_retirement.RECEIPT_LIMIT // fragment
    # New ZIP, its checksum, index, and index checksum each need one fragment.
    budget = reserve + staged_receipts + 3
    monkeypatch.setattr(
        managed_packages,
        "os",
        SimpleNamespace(
            statvfs=lambda path: SimpleNamespace(f_frsize=fragment, f_bavail=budget)
        ),
    )
    with pytest.raises(Refusal, match="disk_headroom"):
        site.packages.publish(pending, retirement=tracker)
    assert tracker.record.read_bytes() == receipt
    assert (tracker.feed / "addons.xml").read_bytes() == index
    assert path_for(site, previous).read_bytes() == previous.data
    assert not path_for(site, pending).exists()
    assert site.packages.get(pending.digest).data == pending.data
    budget += 1
    site.packages.publish(pending, retirement=tracker)
    assert path_for(site, pending).read_bytes() == pending.data


def test_publication_refuses_when_space_cannot_be_observed(
    site: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = site.packages.approve(archive("1.0.0"))

    def unavailable(path: Path) -> None:
        raise OSError("test filesystem unavailable")

    monkeypatch.setattr(managed_packages, "os", SimpleNamespace(statvfs=unavailable))
    with pytest.raises(Refusal, match="disk_headroom_unavailable"):
        site.packages.publish(package)
    assert not path_for(site, package).exists()


def test_repeated_workspace_packaging_reuses_exact_approval(site: Controller) -> None:
    original = site.packages.approve(archive("1.0.0"))
    site.packages.open_workspace(original.digest)
    source = site.packages.workspaces / original.id / "default.py"
    first = site.packages.workspace_package(original.id)
    canonical = site.packages.approved / (first.digest + ".zip")
    identity = canonical.stat().st_ino
    os.utime(source, (1700000000, 1700000000))
    second = site.packages.workspace_package(original.id)
    assert second.digest == first.digest
    assert canonical.stat().st_ino == identity
    source.write_text("print('second revision')")
    changed = site.packages.workspace_package(original.id)
    assert changed.version == first.version and changed.digest != first.digest
    assert site.packages.get(first.digest).data == first.data
    assert site.packages.get(original.digest).data == original.data


def test_interrupted_approval_leaves_no_named_tmpfile(site: Controller) -> None:
    if not hasattr(os, "O_TMPFILE"):
        pytest.skip("Linux O_TMPFILE is required")
    try:
        probe = os.open(site.packages.approved, os.O_TMPFILE | os.O_WRONLY, 0o600)
    except OSError:
        pytest.skip("test filesystem lacks O_TMPFILE")
    else:
        os.close(probe)
    source = site.omega.root / "source.zip"
    source.write_bytes(archive("1.0.0"))
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os,sys; from pathlib import Path; "
            "from kodi_lab.managed.packages import Packages; "
            "os.link = lambda *args, **kw: os._exit(73); "
            "Packages(Path(sys.argv[1]), Path(sys.argv[1])).approve("
            "Path(sys.argv[2]).read_bytes())",
            str(site.omega.root),
            str(source),
        ],
        check=False,
        timeout=10,
    )
    assert result.returncode == 73
    assert not list(site.packages.approved.iterdir())
    approved = site.packages.approve(source.read_bytes())
    assert site.packages.get(approved.digest).data == source.read_bytes()
