"""Closed helper execution, bounds and cancellation; Docker calls are doubles."""

from __future__ import annotations

import os
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from docker.errors import NotFound  # type: ignore[import-untyped]

from kodi_lab.config import Settings
from kodi_lab.runtime.ostree import STAGING_OWNER, OstreeAcquisitionError
from kodi_lab.runtime.ostree_worker import (
    STAGING_ROOT,
    HelperRunner,
    _helper_labels,
    _helper_receipt,
    _seal_helper,
    acquisition_helper_name,
    assemble_in_worker,
    retire_staging,
)
from kodi_lab.runtime.recipes import load_inactive_ostree_recipe
from kodi_lab.runtime.temporary_networks import _labels, _name


def helper(output: bytes = b"verified", code: int = 0) -> Any:
    calls: list[Any] = []

    def create(*args: Any, **kwargs: Any) -> dict[str, str]:
        calls.append((args, kwargs))
        return {"Id": "execution"}

    api = SimpleNamespace(
        exec_create=create,
        exec_start=lambda *args, **kwargs: iter([output]),
        exec_inspect=lambda *args: {"ExitCode": code},
    )
    return SimpleNamespace(
        client=SimpleNamespace(api=api),
        id="helper",
        kill=lambda: calls.append("kill"),
        calls=calls,
    )


def pull(stage: Path, index: int = 0) -> tuple[str, ...]:
    c = load_inactive_ostree_recipe().recipe.provider.components[index]
    return (
        "/usr/bin/ostree",
        f"--repo={stage / 'repo'}",
        "pull",
        "--depth=0",
        "--http-header=User-Agent=Kodi-Lab-reviewed-OSTree",
        "flathub-beta" if c.role == "app" else "flathub",
        f"{c.ref}@{c.commit}",
    )


@pytest.mark.parametrize("index", [0, 1, 2])
def test_helper_accepts_only_exact_pulls(
    index: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage = STAGING_ROOT / ("ostree-" + uuid4().hex)
    monkeypatch.setattr(
        "kodi_lab.runtime.ostree_worker._stage_quota", lambda path: None
    )
    h = helper()
    result = HelperRunner(h).run(pull(stage, index), stage=stage, timeout=1)
    assert result.returncode == 0 and result.output == b"verified"
    args, options = h.calls[0]
    assert args[0] == "helper"
    assert args[1][-7:] == list(pull(stage, index))
    assert options["workdir"] == str(stage)


@pytest.mark.parametrize("change", ["ref", "commit", "shell", "url", "repo", "path"])
def test_helper_rejects_changed_commands(change: str) -> None:
    stage = STAGING_ROOT / ("ostree-" + uuid4().hex)
    argv = list(pull(stage))
    if change == "ref":
        argv[-1] = argv[-1].replace("beta@", "stable@")
    if change == "commit":
        argv[-1] = argv[-1].split("@")[0] + "@" + "f" * 64
    if change == "shell":
        argv = ["/bin/sh", "-c", "evil"]
    if change == "url":
        argv[-2] = "https://attacker.invalid"
    if change == "repo":
        argv[1] = "--repo=/var/lib/kodi-lab"
    if change == "path":
        stage = Path("/tmp") / stage.name
    with pytest.raises(OstreeAcquisitionError):
        HelperRunner(helper()).execute(tuple(argv), stage=stage, timeout=1)


def test_helper_output_overflow_fails_and_kills(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stage = STAGING_ROOT / ("ostree-" + uuid4().hex)
    monkeypatch.setattr(
        "kodi_lab.runtime.ostree_worker._stage_quota", lambda path: None
    )
    h = helper(b"x" * (1024**2 + 1))
    with pytest.raises(OstreeAcquisitionError):
        HelperRunner(h).execute(pull(stage), stage=stage, timeout=1)
    assert "kill" in h.calls


def test_provider_cannot_run_from_arbitrary_native_worker_root(tmp_path: Path) -> None:
    with pytest.raises(OstreeAcquisitionError, match="contract"):
        assemble_in_worker(uuid4(), Settings(runtime_root=tmp_path), lambda: None)


@pytest.mark.parametrize("interrupted", [False, True])
def test_helper_timeout_or_interruption_reaps_execution(
    interrupted: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = Event()
    h = helper()

    def stream(*args: Any, **kwargs: Any) -> Any:
        stopped.wait(timeout=2)
        return iter([b"stopped"])

    h.client.api.exec_start = stream
    h.kill = lambda: stopped.set()

    def quota(stage: Path) -> None:
        if interrupted:
            raise KeyboardInterrupt

    monkeypatch.setattr("kodi_lab.runtime.ostree_worker._stage_quota", quota)
    stage = STAGING_ROOT / ("ostree-" + uuid4().hex)
    with pytest.raises(KeyboardInterrupt if interrupted else OstreeAcquisitionError):
        HelperRunner(h).execute(pull(stage), stage=stage, timeout=0.01)
    assert stopped.is_set()


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("pinned_support_unavailable", 71),
        ("support_artifact_mismatch", 72),
        ("support_download_bound", 73),
        ("private unexpected text", 1),
    ],
)
def test_support_helper_transfers_only_closed_failure_categories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: str,
    expected: int,
) -> None:
    """Actual helper entrypoint, including its finally, never emits raw HTTP errors."""
    import os
    import stat
    import sys
    from email.message import Message
    from urllib.error import HTTPError

    from kodi_lab.runtime import ostree_worker as worker
    from kodi_lab.runtime.ubuntu_support import SupportError

    operation = uuid4()
    root = tmp_path / "staging"
    stage = root / ("ostree-" + operation.hex)
    stage.mkdir(parents=True, mode=0o700)
    monkeypatch.setattr(worker, "STAGING_ROOT", root)
    monkeypatch.setattr(sys, "argv", ["worker", str(operation)])
    monkeypatch.setattr(
        worker,
        "os",
        SimpleNamespace(
            fstat=lambda fd: SimpleNamespace(st_uid=0, st_mode=stat.S_IFDIR | 0o700),
            mkdir=os.mkdir,
            close=os.close,
        ),
    )

    def unavailable(*, revision: int = 2) -> dict[str, bytes]:
        try:
            raise HTTPError(
                "https://private.invalid/token", 404, "secret body", Message(), None
            )
        except HTTPError as error:
            raise SupportError(code) from error

    monkeypatch.setattr(worker, "fetch_support_packages", unavailable)
    assert worker.main() == expected
    assert capsys.readouterr() == ("", "")
    assert list((stage / "support").iterdir()) == []


@pytest.mark.parametrize("status", [1, 71, 72, 73, 255])
def test_support_failure_cannot_become_ready_or_inject_durable_error(
    status: int,
) -> None:
    from kodi_lab.runtime.install import _installation_failure_code
    from kodi_lab.runtime.ostree import CommandResult
    from kodi_lab.runtime.ostree_worker import (
        SUPPORT_FAILURE_EXITS,
        require_support_success,
    )

    with pytest.raises(OstreeAcquisitionError) as failure:
        require_support_success(
            CommandResult(status, b"secret arbitrary error or fake success")
        )
    assert str(failure.value) == SUPPORT_FAILURE_EXITS.get(
        status, "support_acquisition_failed"
    )
    assert _installation_failure_code(failure.value) == (
        SUPPORT_FAILURE_EXITS.get(status, "installation_failed")
    )


def test_support_classification_requires_type_and_follows_explicit_cause() -> None:
    from kodi_lab.runtime.install import _installation_failure_code

    assert (
        _installation_failure_code(ValueError("pinned_support_unavailable"))
        == "installation_failed"
    )
    cause = OstreeAcquisitionError("pinned_support_unavailable")
    wrapped = RuntimeError("private wrapper")
    wrapped.__cause__ = cause
    assert _installation_failure_code(wrapped) == "pinned_support_unavailable"


def test_display_support_helper_variant_is_exact_and_not_a_package_selector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operation = uuid4()
    stage = STAGING_ROOT / ("ostree-" + operation.hex)
    monkeypatch.setattr("kodi_lab.runtime.ostree_worker._stage_quota", lambda _: None)
    command = (
        "/usr/local/bin/python",
        "-m",
        "kodi_lab.runtime.ostree_worker",
        str(operation),
        "3",
    )
    h = helper()
    assert (
        HelperRunner(h, support_revision=3)
        .execute(command, stage=stage, timeout=1)
        .returncode
        == 0
    )
    assert h.calls[0][0][1][-5:] == list(command)
    with pytest.raises(OstreeAcquisitionError, match="unreviewed_helper_command"):
        HelperRunner(h).execute(command, stage=stage, timeout=1)
    with pytest.raises(OstreeAcquisitionError, match="unreviewed_helper_command"):
        HelperRunner(h, support_revision=3).execute(
            (*command[:-1], "arbitrary-package"), stage=stage, timeout=1
        )
    with pytest.raises(OstreeAcquisitionError, match="unsupported_support_revision"):
        HelperRunner(h, support_revision=5)


@pytest.mark.parametrize(
    "state", ["owned", "owner-changed", "helper-present", "renamed-helper"]
)
def test_terminal_stage_retirement_is_exact_and_retryable(
    tmp_path: Path, state: str
) -> None:
    operation, launch = uuid4(), uuid4()
    root = tmp_path / STAGING_ROOT.name
    root.mkdir(mode=0o700)
    stage = root / ("ostree-" + operation.hex)
    stage.mkdir(mode=0o700)
    payload = stage / "partial-package"
    payload.write_bytes(b"interrupted package")
    os.setxattr(
        stage,
        STAGING_OWNER,
        launch.bytes if state != "owner-changed" else uuid4().bytes,
    )
    other = root / ("ostree-" + uuid4().hex)
    other.mkdir(mode=0o700)

    def get(name: str) -> object:
        assert name.endswith(operation.hex)
        if state == "helper-present":
            return object()
        raise NotFound("helper absent")

    def listing(**request: Any) -> list[object]:
        assert request == {
            "all": True,
            "limit": 2,
            "filters": {
                "label": [
                    "io.kodi-lab.resource=ostree-acquisition",
                    f"io.kodi-lab.operation-id={operation}",
                ]
            },
        }
        return [object()] if state == "renamed-helper" else []

    engine = SimpleNamespace(containers=SimpleNamespace(get=get, list=listing))
    if state == "owned":
        retire_staging(tmp_path, operation, launch, engine)
        retire_staging(tmp_path, operation, launch, engine)
        assert not stage.exists()
    else:
        with pytest.raises(OstreeAcquisitionError):
            retire_staging(tmp_path, operation, launch, engine)
        assert payload.read_bytes() == b"interrupted package"
    assert other.is_dir()


@pytest.mark.parametrize(
    "scenario",
    [
        "running",
        "created",
        "interrupted_remove",
        "wrong_image",
        "wrong_worker",
        "wrong_mount",
        "stage_busy",
        "unsealed",
        "missing_receipt",
    ],
)
def test_orphan_retirement_uses_exact_durable_helper_and_mount_ownership(
    tmp_path: Path, scenario: str
) -> None:
    operation, launch = uuid4(), uuid4()
    worker_id, helper_id, network_id = ("a" * 64, "b" * 64, "c" * 64)
    root = tmp_path / STAGING_ROOT.name
    root.mkdir(mode=0o700)
    stage = root / ("ostree-" + operation.hex)
    stage.mkdir(mode=0o700)
    if scenario != "unsealed":
        os.setxattr(stage, STAGING_OWNER, launch.bytes)
    receipt = _helper_receipt(root, operation, launch)
    if scenario != "missing_receipt":
        _seal_helper(receipt, helper_id, network_id)
    mount = {
        "Type": "volume",
        "Name": "test-volume",
        "Source": "/vol/test-volume",
        "Destination": "/run/kodi-lab",
        "RW": True,
    }
    worker = {"Id": worker_id, "Image": "worker-image", "Mounts": [mount]}
    network_name = _name(operation, "acquisition")
    network = {
        "Id": network_id,
        "Name": network_name,
        "Driver": "bridge",
        "Scope": "local",
        "Internal": False,
        "Attachable": False,
        "EnableIPv6": False,
        "Labels": _labels(operation, "acquisition"),
        "Containers": {},
    }
    state = {
        "Status": "created" if scenario == "created" else "running",
        "Running": scenario != "created",
        "Paused": False,
        "Restarting": False,
        "Dead": False,
    }
    attributes = {
        "Id": helper_id,
        "Name": "/" + acquisition_helper_name(operation),
        "Image": "foreign" if scenario == "wrong_image" else worker["Image"],
        "Config": {
            "User": "0:0",
            "Entrypoint": ["/usr/bin/sleep"],
            "Cmd": ["3600"],
            "Labels": _helper_labels(
                operation,
                launch,
                "foreign" if scenario == "wrong_worker" else worker_id,
            ),
        },
        "HostConfig": {
            "Privileged": False,
            "AutoRemove": False,
            "CapDrop": ["ALL"],
            "ReadonlyRootfs": True,
            "SecurityOpt": ["no-new-privileges:true"],
            "Binds": ["test-volume:/run/kodi-lab:rw"],
            "NetworkMode": network_name,
            "RestartPolicy": {"Name": "no"},
        },
        "State": state,
        "Mounts": [
            dict(mount, Source="/wrong") if scenario == "wrong_mount" else mount
        ],
        "NetworkSettings": {"Networks": {network_name: {"NetworkID": network_id}}},
    }
    calls: list[str] = []
    present = True

    def stop(*, timeout: int) -> None:
        assert timeout == 1
        calls.append("stop")
        state.update(Status="exited", Running=False)

    def remove(*, force: bool, v: bool) -> None:
        nonlocal present
        assert not force and not v
        assert state["Running"] is False
        if scenario == "interrupted_remove" and calls == ["stop"]:
            calls.append("interrupted")
            raise OSError("interrupted")
        present = False
        calls.append("remove")

    container = SimpleNamespace(
        id=helper_id,
        attrs=attributes,
        reload=lambda: None,
        stop=stop,
        remove=remove,
    )

    def get(selector: str) -> Any:
        assert selector in {helper_id, acquisition_helper_name(operation)}
        if not present:
            raise NotFound("absent")
        return container

    engine = SimpleNamespace(
        containers=SimpleNamespace(
            get=get, list=lambda **_: [container] if present else []
        ),
        api=SimpleNamespace(
            inspect_container=lambda _: {"Id": "broker", "Mounts": [mount]},
            containers=lambda **_: (
                [
                    {
                        "Id": "foreign",
                        "Mounts": [
                            dict(
                                mount,
                                Type="bind",
                                Name=None,
                                Source="/vol/test-volume/ostree-staging/" + stage.name,
                            )
                        ],
                    }
                ]
                if scenario == "stage_busy"
                else []
            ),
            inspect_network=lambda selector: network if selector == network_id else {},
            remove_network=lambda selector: calls.append("network:" + selector),
        ),
    )
    if scenario == "interrupted_remove":
        with pytest.raises(OSError, match="interrupted"):
            retire_staging(tmp_path, operation, launch, engine, worker=worker)
        assert receipt.is_file() and stage.is_dir()
    if scenario in {"created", "running", "interrupted_remove"}:
        retire_staging(tmp_path, operation, launch, engine, worker=worker)
        assert calls[-2:] == ["remove", "network:" + network_id]
        assert calls.count("stop") == (0 if scenario == "created" else 1)
        assert not present and not stage.exists() and not receipt.exists()
    else:
        with pytest.raises(OstreeAcquisitionError):
            retire_staging(tmp_path, operation, launch, engine, worker=worker)
        assert present and stage.is_dir() and not calls
