from __future__ import annotations

import io
import json
import os
import tarfile
from hashlib import sha256
from pathlib import Path
from threading import Thread
from uuid import uuid4
from zipfile import ZipFile

import pytest

from kodi_lab.kodi.bridge import ExternalBridgeClient, b64url
from kodi_lab.kodi.external import ValidatedExternalEndpoint
from kodi_lab.managed import RELEASES
from kodi_lab.managed.broker import Broker, BrokerClient
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.packages import read_zip
from kodi_lab.managed.protocol import Document
from kodi_lab.managed.runtime import LABEL, ProfileStage, Refusal, Runtime
from kodi_lab.managed.runtime_retirement import Assets
from kodi_lab.managed.snapshots import Snapshots, archive_digest
from kodi_lab.mcp.transport import MANAGED_TOOLS
from tests.kodi.fake_external_bridge import FakeExternalBridge


def package(
    member: str = "script.v2fixture/default.py", *, extensions: str = ""
) -> bytes:
    root = (
        "<addon id='script.v2fixture' name='V2 Fixture' version='1.0.0'>"
        "<extension point='xbmc.python.script' library='default.py'/>"
        f"{extensions}</addon>"
    )
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("script.v2fixture/addon.xml", root)
        archive.writestr(member, "print('inert fixture')")
    return stream.getvalue()


def test_exact_approval(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    approved = controller.packages.approve(package())
    with pytest.raises(Refusal, match="package_identity_mismatch"):
        controller.install(approved.id, "9.0.0", approved.digest)
    (controller.packages.approved / (approved.digest + ".zip")).write_bytes(
        package("script.v2fixture/replacement.py")
    )
    with pytest.raises(Refusal, match="package_digest_mismatch"):
        controller.packages.get(approved.digest)


def test_zip_rejects_traversal() -> None:
    with pytest.raises(Refusal, match="unsafe_package_path"):
        read_zip(package("script.v2fixture/../default.py"))


def test_binary_admission_and_explicit_atomic_workspace_replace(tmp_path: Path) -> None:
    import os

    from kodi_lab.managed.broker import Broker

    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    actor = str(uuid4())
    data = package()
    digest = sha256(data).hexdigest()
    with Broker(tmp_path / "upload.sock", controller, os.getuid()) as broker:
        frame = {
            "actor": actor,
            "name": "package_upload",
            "args": {"size": len(data), "digest": digest},
        }
        with pytest.raises(Refusal, match="incomplete_package_upload"):
            broker.dispatch(frame, lambda _size: data[:-1])
        with pytest.raises(Refusal, match="invalid_broker_request"):
            broker.dispatch({**frame, "actor": "admin"}, lambda _size: data)
        with pytest.raises(Refusal, match="package_digest_mismatch"):
            broker.dispatch(frame, lambda _size: b"x" * len(data))
        assert broker.dispatch(frame, lambda _size: data)["result"] == {
            "addon": "script.v2fixture",
            "version": "1.0.0",
            "digest": digest,
        }
    with pytest.raises(Refusal, match="package_not_approved"):
        controller.perform("workspace_open", {"digest": digest}, actor=str(uuid4()))
    controller.perform("workspace_open", {"digest": digest}, actor=actor)
    current = (
        controller.actor_directory(actor) / "workspaces/script.v2fixture/default.py"
    )
    current.write_text("local change")
    with pytest.raises(Refusal, match="workspace_exists"):
        controller.perform("workspace_open", {"digest": digest}, actor=actor)
    assert current.read_text() == "local change"
    controller.perform(
        "workspace_open", {"digest": digest, "replace": "true"}, actor=actor
    )
    assert current.read_text() == "print('inert fixture')"


def test_malformed_zip_is_an_actionable_refusal() -> None:
    with pytest.raises(Refusal, match="invalid_package_zip"):
        read_zip(b"not a zip")


def test_managed_logging_does_not_inherit_daemon_local_compression(
    tmp_path: Path,
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    args = Runtime(root).args()
    assert args[args.index("--log-driver") + 1] == "json-file"
    assert "max-file=1" in args
    assert "max-size=2m" in args


@pytest.mark.parametrize("internal", [True, False])
def test_managed_network_requires_private_target_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, internal: bool
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    runtime = Runtime(root)
    commands: list[tuple[str, ...]] = []

    def docker(*args: str) -> str:
        commands.append(args)
        if args[1] == "ls":
            assert args[-1] == f"name=^{runtime.network_name}$"
            return "network-id"
        assert args == ("network", "inspect", "network-id")
        return json.dumps(
            [
                {
                    "Id": "network-id",
                    "Name": runtime.network_name,
                    "Driver": "bridge",
                    "Internal": internal,
                    "Labels": {LABEL: str(uuid4())},
                }
            ]
        )

    monkeypatch.setattr("kodi_lab.managed.runtime.docker", docker)
    with pytest.raises(Refusal, match="network_identity"):
        runtime.network()
    assert [command[1] for command in commands] == ["ls", "inspect"]


@pytest.mark.parametrize("generation", RELEASES)
@pytest.mark.parametrize("allow_access", [True, False])
def test_managed_network_creates_owned_bridge_in_selected_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, generation: str, allow_access: bool
) -> None:
    runtime = Runtime(tmp_path, generation=generation)
    calls: list[tuple[str, ...]] = []

    def docker(*args: str) -> str:
        calls.append(args)
        return "new-id" if args[1] == "create" else ""

    monkeypatch.setattr("kodi_lab.managed.runtime.docker", docker)
    assert runtime.network(allow_access=allow_access) == "new-id"
    assert calls[1] == (
        "network",
        "create",
        "--driver",
        "bridge",
        *(() if allow_access else ("--internal",)),
        "--label",
        f"{LABEL}={runtime.target}",
        runtime.network_name,
    )


@pytest.mark.parametrize("allow_access", [True, False])
def test_mode_change_replaces_only_verified_stopped_services(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allow_access: bool
) -> None:
    runtime = Runtime(tmp_path)
    calls: list[tuple[str, ...]] = []

    def docker(*args: str) -> str:
        calls.append(args)
        if args[:2] == ("network", "ls"):
            return "old-id"
        if args[:2] == ("network", "inspect"):
            return json.dumps(
                [
                    {
                        "Id": "old-id",
                        "Name": runtime.network_name,
                        "Driver": "bridge",
                        "Internal": allow_access,
                        "Labels": {LABEL: str(runtime.target)},
                    }
                ]
            )
        return "new-id" if args[:2] == ("network", "create") else ""

    monkeypatch.setattr("kodi_lab.managed.runtime.docker", docker)
    monkeypatch.setattr(
        Runtime, "inspect", lambda *_: {"Id": "feed-id", "State": {"Running": True}}
    )

    def occupied(*_args: object, **_kwargs: object) -> Assets:
        raise Refusal("managed_retirement_assets_changed")

    observed = "kodi_lab.managed.runtime_retirement.observe_assets"
    monkeypatch.setattr(observed, occupied)
    with pytest.raises(Refusal, match="managed_network_change_unavailable"):
        runtime.network(allow_access=allow_access)
    assert [command[:2] for command in calls] == [
        ("network", "ls"),
        ("network", "inspect"),
    ]

    calls.clear()
    monkeypatch.setattr(
        observed,
        lambda _runtime, _engine, *, for_network_change: (
            Assets(engine="verified", feed="feed-id", network="old-id")
            if for_network_change
            else pytest.fail("Wrong dependency inventory mode")
        ),
    )
    assert runtime.network(allow_access=allow_access) == "new-id"
    assert calls[2:5] == [
        ("stop", "-t", "6", "feed-id"),
        ("rm", "feed-id"),
        ("network", "rm", "old-id"),
    ]
    assert calls[5][:4] == ("network", "create", "--driver", "bridge")


def test_configured_network_policy_is_global_admin_only_and_persistent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = Controller(tmp_path, daemon_root=tmp_path, handoff_root=tmp_path)
    assert "managed_network_access" not in MANAGED_TOOLS
    monkeypatch.setattr(Runtime, "inspect", lambda *_: None)
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)
    for who, arguments, error in [
        (actor, {"enabled": "true"}, "managed_admin_required"),
        ("admin", {"enabled": "yes"}, "invalid_arguments"),
        ("admin", {"enabled": "true", "generation": "piers"}, "invalid_arguments"),
    ]:
        with pytest.raises(Refusal, match=error):
            controller.perform("managed_network_access", arguments, actor=who)
    assert not controller.omega.network_policy.exists()
    for generation in RELEASES:
        status = controller.perform(
            "managed_status", {"generation": generation}, actor="admin"
        )
        assert isinstance(status["result"], dict)
        assert status["result"]["network_access_configured"] is False
        assert status["result"]["network_access_effective"] == "stopped"
    assert controller.perform(
        "managed_network_access", {"enabled": "true"}, actor="admin"
    )["result"] == {"network_access_configured": True}
    assert controller.owner() == actor and not controller.record.exists()
    assert controller.omega.network_policy.stat().st_mode & 0o777 == 0o600

    controller = Controller(tmp_path, daemon_root=tmp_path, handoff_root=tmp_path)
    native = []

    def start(runtime: Runtime) -> Document:
        native.append((runtime.generation, runtime.network_access()))
        return {"state": "ready"}

    monkeypatch.setattr(Runtime, "start", start)
    for expected in (True, False):
        for generation in RELEASES:
            controller.perform("managed_start", {"generation": generation}, actor=actor)
            assert native[-1] == (generation, expected)
        controller.perform(
            "managed_network_access", {"enabled": "false"}, actor="admin"
        )


def test_network_policy_readback_distinguishes_pending_and_effective(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = Controller(tmp_path)
    active = {
        "State": {"Running": True},
        "NetworkSettings": {
            "Networks": {
                controller.runtime.network_name: {"NetworkID": "network-id"},
            }
        },
    }
    monkeypatch.setattr(Runtime, "inspect", lambda *_: active)
    monkeypatch.setattr(Runtime, "ready", lambda *_: {"state": "ready"})
    monkeypatch.setattr(Runtime, "inspect_network", lambda *_: {"Internal": True})
    controller.perform("managed_network_access", {"enabled": "true"}, actor="admin")
    status = controller.status()
    assert status["network_access_configured"] is True
    assert status["network_access_effective"] == "isolated"


def test_strict_writer_and_active_gate(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    with pytest.raises(Refusal, match="managed_acquire_required"):
        controller.perform("managed_start", {}, actor=str(uuid4()))
    with controller.runtime.exclusive(), pytest.raises(Refusal, match="managed_busy"):
        controller.perform("managed_reset", {}, actor="admin")


def test_workspace_package_preserves_files(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    original = controller.packages.approve(package())
    workspace = root / "workspaces" / original.id
    workspace.mkdir()
    with ZipFile(io.BytesIO(original.data)) as archive:
        for file in original.members:
            (workspace / file).write_bytes(archive.read(original.id + "/" + file))
    packaged = controller.packages.workspace_package(original.id)
    assert packaged.members == original.members
    checksum, selected = controller.packages.publish(packaged)
    assert selected[packaged.id].digest == packaged.digest
    assert (root / "feed/addons.xml.sha256").read_text().strip() == checksum


class Volumes:
    image = "sha256:" + "a" * 64

    def __init__(self, root: Path) -> None:
        self.root = root
        self.source = root / "current"
        self.source.mkdir()
        (root / "snapshots").mkdir()
        self.retired: list[str] = []
        self.current = "current"

    def require_stopped(self, *, allow_exited: bool = False) -> None:
        pass

    def capacity(self) -> str:
        return self.image

    def stage(self, clean: bool) -> ProfileStage:
        assert not clean
        (self.root / "staging").mkdir()
        return ProfileStage("staging", 1, "test-allocation")

    def profile(self, slot: str | None = None) -> Path:
        return self.root / (slot or self.current)

    def exchange(self, staged: ProfileStage, *, replace_exited: bool = False) -> None:
        self.current = staged.slot

    def read_pointer(self) -> str:
        return self.current

    def retire_staged(self, slot: str, inode: int, allocation: str) -> None:
        assert (inode, allocation) == (1, "test-allocation")
        self.retired.append(slot)


def test_snapshot_excludes_authority_and_round_trips(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    userdata = native.source / "userdata"
    bridge = userdata / "addon_data/service.kodi_lab_bridge"
    bridge.mkdir(parents=True)
    (bridge / "state.json").write_text(json.dumps({"authority": "old"}))
    (userdata / "guisettings.xml").write_bytes(b"<settings/>")
    snapshots = Snapshots(native)
    snapshots.save("Known state")
    assert snapshots.list()[0]["name"] == "Known state"
    snapshots.load("Known state")
    assert (
        native.profile() / "userdata/guisettings.xml"
    ).read_bytes() == b"<settings/>"
    assert not (native.profile() / bridge.relative_to(native.source)).exists()
    snapshots.delete("Known state")
    assert snapshots.list() == []


def test_snapshot_capacity_and_distinct_refusals(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    (native.source / "userdata").mkdir()
    (native.source / "userdata/guisettings.xml").write_bytes(b"<settings/>")
    snapshots = Snapshots(native)
    assert snapshots.listing() == []
    for index in range(9):
        snapshots.save(f"checkpoint-{index}", capacity=9)
    assert snapshots.listing("true", capacity=9) == {
        "snapshots": snapshots.list(),
        "snapshot_capacity": {"used": 9, "capacity": 9, "remaining": 0},
    }
    with pytest.raises(Refusal, match=r"^snapshot_name_exists$"):
        snapshots.save("checkpoint-0", capacity=9)
    with pytest.raises(Refusal, match=r"^snapshot_quota_exhausted$"):
        snapshots.save("new-checkpoint", capacity=9)
    snapshots.load("checkpoint-0")
    assert snapshots.listing("true", capacity=8) == {
        "snapshots": snapshots.list(),
        "snapshot_capacity": {"used": 9, "capacity": 8, "remaining": 0},
    }
    snapshots.delete("checkpoint-8")
    with pytest.raises(Refusal, match=r"^snapshot_quota_exhausted$"):
        snapshots.save("new-checkpoint", capacity=8)
    snapshots.delete("checkpoint-7")
    assert snapshots.save("new-checkpoint", capacity=8)["name"] == "new-checkpoint"


def test_invalid_snapshot_never_replaces_active_profile(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    snapshots = Snapshots(native)
    with tarfile.open(snapshots.path("Unsafe"), "w:gz") as tar:
        info = tarfile.TarInfo("addons/service.kodi_lab_bridge/service.py")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    path = snapshots.path("Unsafe")
    path.with_suffix(".json").write_text(
        json.dumps({"image": native.image, "sha256": archive_digest(path)})
    )
    with pytest.raises(Refusal, match="unsafe_snapshot_archive"):
        snapshots.load("Unsafe")
    assert native.current == "current" and native.retired == ["staging"]


def test_snapshot_digest_mismatch_keeps_active_profile(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    (native.source / "userdata").mkdir()
    (native.source / "userdata/guisettings.xml").write_bytes(b"<settings/>")
    snapshots = Snapshots(native)
    snapshots.save("Validated")
    with snapshots.path("Validated").open("ab") as archive:
        archive.write(b"corruption")
    with pytest.raises(Refusal, match="snapshot_identity_mismatch"):
        snapshots.load("Validated")
    assert native.current == "current"
    assert native.retired == []


def test_snapshot_requires_its_original_runtime_image(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    (native.source / "userdata").mkdir()
    (native.source / "userdata/guisettings.xml").write_bytes(b"<settings/>")
    snapshots = Snapshots(native)
    snapshots.save("Matrix recovery")
    path = snapshots.path("Matrix recovery")
    metadata_path = path.with_suffix(".json")
    original = metadata_path.read_bytes()
    native.image = "sha256:" + "b" * 64
    with pytest.raises(Refusal, match="snapshot_identity_mismatch"):
        snapshots.load("Matrix recovery")
    assert native.current == "current" and native.retired == []
    assert metadata_path.read_bytes() == original


def test_controller_refuses_nonempty_initial_state(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    (root / "preexisting").write_text("leave in place")
    with pytest.raises(Refusal, match="fresh_state_directory_required"):
        Controller(root)
    assert (root / "preexisting").read_text() == "leave in place"


def test_profile_keeps_reviewed_image_when_catalog_changes(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    catalog = tmp_path / "reviewed-image"
    runtime = Runtime(root, reviewed_image=catalog)
    with pytest.raises(Refusal, match="reviewed_image_required"):
        _ = runtime.image
    first = "sha256:" + "a" * 64
    catalog.write_text(first)
    assert runtime.image == first
    runtime.image_pin.write_text(first)
    runtime.pointer.write_text("a" * 32)
    catalog.write_text("sha256:" + "b" * 64)
    assert runtime.image == first
    catalog.unlink()
    assert runtime.image == first


def test_stopped_skin_rewrite_preserves_other_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from xml.etree import ElementTree as ET

    from kodi_lab.managed.runtime import Runtime

    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    native = Runtime(root)
    profile = root / "volumes" / ("a" * 32)
    userdata = profile / "userdata"
    userdata.mkdir(parents=True)
    native.pointer.write_text("a" * 32)
    file = userdata / "guisettings.xml"
    file.write_text(
        "<settings><setting id='lookandfeel.skin'>skin.fixture</setting>"
        "<setting id='lookandfeel.skinzoom'>7</setting>"
        "<setting id='general.addonupdates'>2</setting></settings>"
    )
    monkeypatch.setattr(native, "require_stopped", lambda: None)
    _, saved = native.skin_settings()
    entries = [
        ET.tostring(e)
        for e in saved.getroot()
        if e.get("id", "").startswith("lookandfeel.")
    ]
    native.write_skin("skin.estuary")
    active = ET.parse(file).getroot()
    selection = active.find("setting[@id='lookandfeel.skin']")
    zoom = active.find("setting[@id='lookandfeel.skinzoom']")
    assert selection is not None and selection.text == "skin.estuary"
    assert zoom is not None
    zoom.text = "0"
    ET.ElementTree(active).write(file)
    native.write_skin("skin.fixture", saved=entries)
    assert {e.attrib["id"]: e.text for e in ET.parse(file).getroot()} == {
        "general.addonupdates": "2",
        "lookandfeel.skin": "skin.fixture",
        "lookandfeel.skinzoom": "7",
    }


def test_broker_rechecks_scope_and_closed_arguments(tmp_path: Path) -> None:
    import os

    from kodi_lab.managed.broker import Broker

    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    actor = str(uuid4())
    prepare = {"actor": actor, "name": "managed_prepare", "args": {}}
    with Broker(tmp_path / "broker.sock", Controller(root), os.getuid()) as broker:
        with pytest.raises(Refusal, match="managed_acquire_required"):
            broker.dispatch(prepare)
        with pytest.raises(Refusal, match="invalid_broker_request"):
            broker.dispatch({**prepare, "write": True})
        with pytest.raises(Refusal, match="invalid_managed_actor"):
            broker.dispatch({**prepare, "actor": "../outside"})
        with pytest.raises(Refusal, match="invalid_arguments"):
            broker.dispatch({"actor": actor, "name": "docker", "args": {"cmd": "ps"}})


def test_verified_result_survives_interrupted_reply(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)

    def interrupt(event: str) -> None:
        if event == "reply":
            raise InterruptedError

    controller = Controller(root, interrupt=interrupt)
    controller.actions["managed_start"] = lambda: {"state": "ready"}
    with pytest.raises(InterruptedError):
        controller.perform("managed_start", {}, actor="admin")
    recorded = Controller(root).last_operation()
    assert recorded is not None and recorded["state"] == "complete"
    assert recorded["result"] == {"state": "ready"}


@pytest.mark.parametrize(
    ("behavior", "code"),
    [
        ("capture_error", "screenshot_capture_failed"),
        ("capture_error_invalid", "screenshot_invalid"),
        ("invalid_png", "screenshot_format_invalid"),
        ("capture_error_bad_signature", "operation_outcome_unconfirmed"),
        ("media_type", "operation_outcome_unconfirmed"),
        ("oversize", "operation_outcome_unconfirmed"),
        ("drop_screenshot_once", "operation_outcome_unconfirmed"),
        ("wrong_request_id", "operation_outcome_unconfirmed"),
    ],
)
def test_managed_screenshot_failure_preserves_receipt_and_navigation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, behavior: str, code: str
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    native = controller.runtime
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)
    socket = tmp_path / "broker.sock"
    monkeypatch.setattr(native, "address", lambda: "127.0.0.1")
    monkeypatch.setattr(native, "rpc", lambda method: method)
    controller.perform("managed_navigate", {"action": "down"}, actor=actor)
    previous = controller.last_operation()
    assert previous is not None and previous["state"] == "complete"

    with FakeExternalBridge(target_id=native.target, token=b"t" * 32) as fake:
        fake.secret = b"s" * 32
        fake.tamper = behavior
        (native.credentials / "state.json").write_text(
            json.dumps(
                {"bridge_id": str(fake.bridge_id), "secret": b64url(fake.secret)}
            )
        )
        url = ExternalBridgeClient._url

        def test_url(endpoint: ValidatedExternalEndpoint, port: int) -> str:
            assert port == 8765
            return url(endpoint, fake.port)

        monkeypatch.setattr(ExternalBridgeClient, "_url", staticmethod(test_url))
        with Broker(socket, controller, os.getuid()) as broker:
            thread = Thread(target=broker.serve_forever)
            thread.start()
            try:
                client = BrokerClient(socket)
                with pytest.raises(Refusal, match=f"^{code}$"):
                    client.request(actor, "managed_screen", {})
                assert controller.last_operation() == previous
                assert client.request(actor, "managed_navigate", {"action": "up"})[
                    "result"
                ] == {"state": "dispatched"}
            finally:
                broker.shutdown()
                thread.join(timeout=2)
        assert fake.capture_count == 1


def test_failed_skin_recovery_stays_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    native = controller.runtime
    native.pointer.write_text("a" * 32)
    monkeypatch.setattr(native, "stop", lambda: None)
    monkeypatch.setattr(native, "write_skin", lambda *_a, **_kw: None)

    def cannot_load(_addon: str) -> str:
        raise Refusal("skin_boot_readback_unconfirmed")

    monkeypatch.setattr(native, "start_with_skin", cannot_load)
    controller.record.write_text(
        json.dumps(
            {
                "id": "test",
                "name": "addon_install",
                "subject": {},
                "state": "pending",
                "event": "estuary_active",
                "skin": {
                    "slot": "a" * 32,
                    "addon": "skin.fixture",
                    "settings": [],
                },
            }
        )
    )
    with pytest.raises(Refusal, match="skin_boot_readback_unconfirmed"):
        controller.perform("managed_recover", {}, actor="admin")
    operation = controller.last_operation()
    assert operation is not None and operation["state"] == "pending"
    assert operation["recovery_error"] == "skin_boot_readback_unconfirmed"

    monkeypatch.setattr(native, "stop", lambda: {"state": "stopped"})
    assert controller.perform("managed_stop", {}, actor="admin")["result"] == {
        "state": "stopped"
    }
    stopped = controller.last_operation()
    assert stopped is not None and stopped["skin"]["addon"] == "skin.fixture"


@pytest.mark.parametrize("action", ["managed_reset", "snapshot_load"])
def test_agent_can_explicitly_replace_exited_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    native = controller.runtime
    old, new = "a" * 32, "b" * 32
    native.pointer.write_text(old)
    current = native.root / "volumes" / old
    (current / "userdata").mkdir(parents=True)
    (current / "userdata/guisettings.xml").write_text("<settings/>")
    monkeypatch.setattr(Runtime, "image", property(lambda _: Volumes.image))
    monkeypatch.setattr(native, "capacity", lambda: Volumes.image)
    monkeypatch.setattr(native, "require_volume", native.profile)
    monkeypatch.setattr(
        native, "require_staged_volume", lambda slot, *_: native.profile(slot)
    )
    # The starting profile has no container in the disposable runtime.
    monkeypatch.setattr(native, "inspect", lambda: None)
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)
    args = {"name": "Known working"} if action == "snapshot_load" else {}
    if args:
        controller.perform("snapshot_save", args, actor=actor)

    container: Document = {
        "Id": "retained-exit",
        "State": {"Status": "exited", "Running": False, "ExitCode": 1},
        "Mounts": [{"Type": "volume", "Name": native.volume(old)}],
    }
    removed: list[str] = []

    def docker(*argv: str) -> str:
        assert argv == ("rm", container["Id"])
        removed.append(argv[1])
        return ""

    def stage(clean: bool) -> ProfileStage:
        assert clean == (action == "managed_reset")
        (native.root / "volumes" / new).mkdir()
        return ProfileStage(new, 1, "test-allocation")

    monkeypatch.setattr(native, "inspect", lambda: None if removed else container)
    monkeypatch.setattr("kodi_lab.managed.runtime.docker", docker)
    monkeypatch.setattr(native, "stage", stage)
    retired: list[str] = []
    monkeypatch.setattr(native, "retire", retired.append)

    with pytest.raises(Refusal, match="unclean_native_exit"):
        controller.perform("managed_stop", {}, actor=actor)
    refused = controller.last_operation()
    assert refused is not None and refused["event"] == "refused"
    with pytest.raises(Refusal, match="snapshot_not_found"):
        controller.perform("snapshot_load", {"name": "Missing"}, actor=actor)
    assert not removed and native.read_pointer() == old

    container["State"].update(Status="running", Running=True)
    with pytest.raises(Refusal, match="clean_stop_required"):
        controller.perform(action, args, actor=actor)
    assert not removed and native.read_pointer() == old
    container["State"].update(Status="exited", Running=False)

    container["Mounts"][0]["Name"] = "different-profile"
    with pytest.raises(Refusal, match="live_profile_identity"):
        controller.perform(action, args, actor=actor)
    assert not removed and native.read_pointer() == old
    container["Mounts"][0]["Name"] = native.volume(old)

    reply = controller.perform(action, args, actor=actor)
    result = reply["result"]
    assert isinstance(result, dict)
    assert result["state"] == ("restored" if args else "stopped")
    assert removed == ["retained-exit"]
    assert native.read_pointer() == new and retired == [old]
    if args:
        assert (native.profile() / "userdata/guisettings.xml").read_text() == (
            "<settings/>"
        )


@pytest.mark.parametrize(
    ("pending", "interrupt_event"),
    [
        (False, None),
        (True, "abnormal_exit_recorded"),
        (True, "abnormal_exit_container_retired"),
    ],
)
@pytest.mark.parametrize("operation", ["managed_stop", "managed_skin"])
def test_recover_abnormal_exit_preserves_profile_and_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pending: bool,
    interrupt_event: str | None,
    operation: str,
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    native = controller.runtime
    slot = "a" * 32
    native.pointer.write_text(slot)
    profile = native.root / "volumes" / slot
    (profile / "userdata").mkdir(parents=True)
    settings = profile / "userdata/addon-settings.xml"
    settings.write_text("<settings/>")
    monkeypatch.setattr(Runtime, "image", property(lambda _: Volumes.image))
    monkeypatch.setattr(native, "require_volume", native.profile)
    monkeypatch.setattr(native, "ready", lambda: None)
    container: Document = {
        "Id": "b" * 64,
        "State": {
            "Status": "exited",
            "Running": False,
            "ExitCode": 137,
            "OOMKilled": False,
            "FinishedAt": "2026-11-29T10:00:00Z",
        },
        "Mounts": [
            {
                "Type": "volume",
                "Name": native.volume(slot),
                "Destination": "/home/kodi/.kodi",
            }
        ],
    }
    removed: list[str] = []

    def remove_container(*args: str) -> str:
        assert args == ("rm", container["Id"])
        assert len(list(root.glob("exit-recovery-*.json"))) == 1
        removed.append(args[1])
        return ""

    monkeypatch.setattr(native, "inspect", lambda: None if removed else container)
    monkeypatch.setattr("kodi_lab.managed.runtime.docker", remove_container)
    original: Document = {
        "id": "c" * 32,
        "name": operation,
        "generation": "omega",
        "state": "pending" if pending else "complete",
        "event": "runtime_quit_requested" if pending else "refused",
        "stop_container": container["Id"],
        "error": "unclean_native_exit",
    }
    if operation == "managed_skin" and pending:
        assert not controller.can_recover_exit({**original, "stop_container": None})
        assert not controller.can_recover_exit({**original, "skin": {}})
        controller.write_operation({**original, "stop_container": "d" * 64})
        with pytest.raises(Refusal, match="exit_recovery_identity"):
            controller.perform("managed_recover", {}, actor="admin")
        unmatched = controller.last_operation()
        assert unmatched is not None and unmatched["stop_container"] == "d" * 64
        assert not removed
    controller.write_operation(original)
    with pytest.raises(Refusal, match="managed_admin_required"):
        controller.perform("managed_recover", {}, actor=str(uuid4()))
    container["Mounts"][0]["Destination"] = "/incorrect"
    with pytest.raises(Refusal, match="live_profile_identity"):
        controller.perform("managed_recover", {}, actor="admin")
    assert controller.last_operation() == original
    assert not removed
    container["Mounts"][0]["Destination"] = "/home/kodi/.kodi"
    assert controller.status()["abnormal_exit_recovery"] is True

    if interrupt_event is not None:

        def interrupt(event: str) -> None:
            if event == interrupt_event:
                raise RuntimeError("broker interrupted")

        controller.interrupt = interrupt
        with pytest.raises(RuntimeError, match="broker interrupted"):
            controller.perform("managed_recover", {}, actor="admin")
        with pytest.raises(Refusal, match="managed_recovery_required"):
            controller.perform("managed_start", {}, actor="admin")
        controller.interrupt = lambda _: None

    result = controller.perform("managed_recover", {}, actor="admin")["result"]
    assert isinstance(result, dict)
    assert result["state"] == "profile_preserved"
    assert result["completion"] == "unconfirmed"
    assert result["native_exit_code"] == 137
    receipt = root / f"exit-recovery-{result['recovery_receipt']}.json"
    assert receipt.stat().st_mode & 0o777 == 0o600
    saved = json.loads(receipt.read_text())
    assert saved["previous_operation"] == original
    assert saved["native_exit"]["slot"] == slot
    assert saved["native_exit"]["image"] == Volumes.image
    assert removed == [container["Id"]]
    assert native.read_pointer() == slot and settings.read_text() == "<settings/>"
    assert controller.status()["state"] == "stopped"


def test_snapshot_strips_managed_rpc_password(tmp_path: Path) -> None:
    native = Volumes(tmp_path)
    userdata = native.source / "userdata"
    userdata.mkdir()
    (userdata / "guisettings.xml").write_text(
        "<settings><setting id='services.webserverpassword'>do-not-restore</setting>"
        "<setting id='lookandfeel.skin'>skin.fixture</setting></settings>"
    )
    orphan = ".stage-" + ("a" * 32)
    (userdata / orphan).write_text("credential from an interrupted atomic write")
    snapshots = Snapshots(native)
    snapshots.save("No authority")
    snapshots.load("No authority")
    content = (native.profile() / "userdata/guisettings.xml").read_text()
    assert "webserverpassword" not in content and "skin.fixture" in content
    assert not (native.profile() / "userdata" / orphan).exists()


def test_private_namespaces_and_take_control(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    first, second = str(uuid4()), str(uuid4())
    controller.perform("managed_acquire", {}, actor=first)
    for actor in (second, "admin"):
        with pytest.raises(Refusal, match="managed_owned"):
            controller.perform("managed_stop", {}, actor=actor)
    controller.perform("managed_take_control", {}, actor="admin")
    with pytest.raises(Refusal, match="managed_owned"):
        controller.perform("managed_stop", {}, actor=first)

    import base64

    data = package()
    from kodi_lab.managed.packages import sha

    digest = sha(data)
    controller.perform(
        "package_import",
        {
            "encoded": base64.b64encode(data).decode(),
            "digest": digest,
        },
        actor=first,
    )
    with pytest.raises(Refusal, match="package_not_approved"):
        controller.perform("workspace_open", {"digest": digest}, actor=second)
    controller.perform("workspace_open", {"digest": digest}, actor=first)
    with pytest.raises(Refusal, match="workspace_missing"):
        controller.perform(
            "workspace_tree", {"addon": "script.v2fixture"}, actor=second
        )
    assert controller.perform(
        "workspace_tree", {"addon": "script.v2fixture"}, actor=first
    )["result"] == ["addon.xml", "default.py"]


def test_mixed_archive_admission_and_service_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    artifact = controller.packages.approve(
        package(
            extensions=(
                "<extension point='xbmc.service' library='service.py'/>"
                "<extension point='xbmc.python.module' library='resources/lib'/>"
            )
        )
    )
    assert artifact.category == "xbmc.python.script"
    monkeypatch.setattr(controller.runtime, "ready", lambda: {"state": "ready"})
    monkeypatch.setattr(controller, "installed", lambda _addon: None)
    with pytest.raises(Refusal, match="service_activation_consent_required"):
        controller.install(artifact.id, artifact.version, artifact.digest)


def test_snapshot_repository_refusal_keeps_the_profile_and_allows_next_action(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    runtime = controller.runtime
    slot = "a" * 32
    runtime.pointer.write_text(slot)
    profile = runtime.root / "volumes" / slot
    (profile / "userdata").mkdir(parents=True)
    (profile / "userdata/guisettings.xml").write_bytes(b"<settings/>")
    monkeypatch.setattr(Runtime, "image", property(lambda _: Volumes.image))
    monkeypatch.setattr(runtime, "capacity", lambda: Volumes.image)
    monkeypatch.setattr(runtime, "inspect", lambda: None)
    monkeypatch.setattr(runtime, "require_volume", runtime.profile)
    controller.perform("snapshot_save", {"name": "Clean"}, actor="admin")
    clean = controller.snapshots.path("Clean")
    original = archive_digest(clean)
    descriptor = profile / "addons/repository.fixture/addon.xml"
    descriptor.parent.mkdir(parents=True)
    descriptor.write_bytes(b"<addon/>")

    with pytest.raises(Refusal, match=r"^unsafe_snapshot_source$"):
        controller.perform("snapshot_save", {"name": "With repository"}, actor="admin")

    receipt = controller.last_operation()
    assert receipt is not None
    assert (receipt["event"], receipt["state"], receipt.get("error")) == (
        "refused",
        "complete",
        "unsafe_snapshot_source",
    )
    assert "archive" not in receipt
    assert not list(controller.snapshots.root.glob(".stage-*"))
    assert not controller.snapshots.path("With repository").exists()
    assert runtime.read_pointer() == slot
    assert descriptor.read_bytes() == b"<addon/>"
    assert archive_digest(clean) == original
    with pytest.raises(Refusal, match=r"^snapshot_not_found$"):
        controller.perform("snapshot_load", {"name": "Missing"}, actor="admin")


def test_takeover_recovers_interrupted_snapshot_in_original_namespace(
    tmp_path: Path,
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)
    archived = controller.actor_snapshots(actor).root
    stage = ".stage-" + ("a" * 32)
    (controller.snapshots.root / stage).write_bytes(b"unrelated admin staging")
    (archived / stage).write_bytes(b"interrupted agent snapshot")

    def interrupted_save(*, name: str) -> None:
        controller.checkpoint("snapshot_staging", snapshot=name, archive=stage)
        raise InterruptedError

    controller.actions["snapshot_save"] = interrupted_save
    with pytest.raises(InterruptedError):
        controller.perform("snapshot_save", {"name": "Partial"}, actor=actor)
    restarted = Controller(root)
    restarted.perform("managed_take_control", {}, actor="admin")
    restarted.perform("managed_recover", {}, actor="admin")
    assert not (archived / stage).exists()
    assert (restarted.snapshots.root / stage).read_bytes() == b"unrelated admin staging"


def test_human_release_waits_for_rfb_helper_exit(tmp_path: Path) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root)
    attempt = uuid4()
    agent = str(uuid4())

    controller.perform("managed_acquire", {}, actor=agent)
    original_lease = controller.lease_path.read_bytes()
    with controller.runtime.exclusive():
        controller.begin_input(attempt)
    assert controller.owner() == "admin"
    assert controller.authorize_profile("managed_gui", agent, None) is None
    with pytest.raises(Refusal, match="managed_owned"):
        controller.authorize_profile("managed_gui", str(uuid4()), None)
    with pytest.raises(Refusal, match="managed_input_in_use"):
        controller.perform("managed_acquire", {}, actor=agent)

    release = controller.perform("managed_release", {}, actor="admin")
    assert release["result"] == {"owner": "admin", "release_pending": True}
    controller.finish_input(attempt, False)
    with pytest.raises(Refusal, match="managed_input_in_use"):
        controller.perform("managed_acquire", {}, actor=agent)

    controller.finish_input(attempt, True)
    assert controller.owner() == agent
    assert controller.lease_path.read_bytes() == original_lease
    assert controller.authorize_profile("managed_navigate", agent, None) is None


def test_generation_scope_preserves_one_owner_and_separate_profiles(
    tmp_path: Path,
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    handoff = tmp_path / "handoff"
    handoff.mkdir()
    controller = Controller(root, handoff_root=handoff, daemon_root=root)
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)
    with pytest.raises(Refusal, match="managed_owned"):
        controller.perform("managed_start", {"generation": "nexus"}, actor=str(uuid4()))
    with pytest.raises(Refusal, match="invalid_arguments"):
        controller.perform("managed_status", {"generation": "../other"}, actor=actor)
    assert controller.runtimes["matrix"].pointer != controller.runtimes["nexus"].pointer
    assert len({runtime.target for runtime in controller.runtimes.values()}) == 4
    assert controller.runtime is controller.omega


def test_start_blocks_other_running_managed_version_before_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kodi_lab.managed import runtime as module

    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    runtime = Runtime(root, generation="nexus")
    monkeypatch.setattr(runtime, "capacity", lambda: "approved")
    monkeypatch.setattr(runtime, "inspect", lambda: None)

    def other_running(*args: str) -> str:
        assert args[:3] == ("ps", "-q", "--filter")
        assert "label=io.kodi-lab.managed-v2" in args
        return "running-matrix"

    monkeypatch.setattr(module, "docker", other_running)
    with pytest.raises(Refusal, match="another_managed_runtime_running"):
        runtime.start()
    assert not list(runtime.credentials.iterdir())


@pytest.mark.parametrize(
    ("operation", "transition"),
    [("managed_start", "starting"), ("managed_stop", "stopping")],
)
def test_admin_can_observe_active_lifecycle_without_taking_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, operation: str, transition: str
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    actor = str(uuid4())
    nexus = {"generation": "nexus"}
    observed = []

    def observe(event: str) -> None:
        if event != "begin":
            return
        observed.append(
            controller.perform("managed_status", nexus, actor="admin")["result"]
        )
        with pytest.raises(Refusal, match="managed_busy"):
            controller.perform("managed_status", {}, actor="admin")
        with pytest.raises(Refusal, match="managed_busy"):
            controller.perform("managed_status", nexus, actor=actor)
        with pytest.raises(Refusal, match="managed_busy"):
            controller.perform("managed_release", {}, actor=actor)

    controller = Controller(
        root, daemon_root=root, handoff_root=tmp_path, interrupt=observe
    )
    native = controller.runtimes["nexus"]
    native.pointer.touch()
    monkeypatch.setattr(native, "inspect", lambda: None)
    monkeypatch.setitem(controller.actions, operation, lambda: {"state": "done"})
    controller.perform("managed_acquire", {}, actor=actor)
    assert controller.perform(operation, nexus, actor=actor)["result"] == {
        "state": "done"
    }
    assert observed == [
        {
            "state": transition,
            "owner": actor,
            "generation": "nexus",
            "view_control": False,
            "view_target": str(native.target),
        }
    ]
    result = controller.perform("managed_status", nexus, actor="admin")["result"]
    assert isinstance(result, dict)
    assert result["state"] == "stopped"
    assert result["operation"]["state"] == "complete"
    with controller.omega.exclusive(), pytest.raises(Refusal, match="managed_busy"):
        controller.perform("managed_status", nexus, actor="admin")


def test_unprepared_start_finishes_with_a_refusal_before_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root, daemon_root=root, handoff_root=tmp_path)
    native = controller.runtime
    monkeypatch.setattr(native, "capacity", lambda: "approved")
    monkeypatch.setattr(native, "inspect", lambda: None)

    def stopped_docker(*args: str) -> str:
        assert args[:3] == ("ps", "-q", "--filter")
        return ""

    monkeypatch.setattr("kodi_lab.managed.runtime.docker", stopped_docker)
    actor = str(uuid4())
    controller.perform("managed_acquire", {}, actor=actor)

    with pytest.raises(Refusal, match="managed_profile_not_prepared"):
        controller.perform("managed_start", {}, actor=actor)

    receipt = controller.last_operation()
    assert receipt is not None
    assert receipt["name"] == "managed_start"
    assert receipt["state"] == "complete"
    assert receipt["event"] == "refused"
    assert receipt["error"] == "managed_profile_not_prepared"
    assert not native.pointer.exists()
    assert not list(native.credentials.iterdir())


def test_interrupted_operation_can_only_recover_its_original_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "trial"
    root.mkdir(mode=0o700)
    controller = Controller(root, daemon_root=root, handoff_root=tmp_path)
    pending = {
        "id": uuid4().hex,
        "name": "managed_start",
        "generation": "piers",
        "subject": {},
        "state": "pending",
    }
    controller.record.write_text(json.dumps(pending))
    with pytest.raises(Refusal, match="managed_recovery_generation_mismatch"):
        controller.perform("managed_recover", {"generation": "nexus"}, actor="admin")
    assert controller.last_operation() == pending

    observed = []

    def reconcile(_record: dict[str, object]) -> None:
        observed.append(controller.runtime.generation)

    monkeypatch.setattr(controller, "reconcile", reconcile)
    result = controller.perform(
        "managed_recover", {"generation": "piers"}, actor="admin"
    )
    assert result["result"] == {
        "state": "recovered",
        "interrupted": "managed_start",
        "completion": "unconfirmed",
        "native_verification_required": False,
    }
    assert observed == ["piers"]
    assert controller.runtime is controller.omega
