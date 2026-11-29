"""Offline install worker with a socketless, operation-owned acquisition helper.

Only fixed OSTree pull commands and fixed Ubuntu support downloads use the
helper. Verification, leased handoff, sealed context and Docker authority remain
in the existing worker. The helper is removed before assembly can begin.
"""

from __future__ import annotations

import contextlib
import errno
import os
import re
import shutil
import socket
import stat
import sys
import threading
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import docker  # type: ignore[import-untyped]
from docker.errors import NotFound  # type: ignore[import-untyped]

from kodi_lab.config import Settings
from kodi_lab.managed.protocol import Refusal
from kodi_lab.runtime.ostree import (
    STAGING_OWNER,
    BoundedCommandRunner,
    CommandResult,
    OstreeAcquirer,
    OstreeAcquisitionError,
    OstreeVerificationEvidence,
    _directory,
    _read_file,
    _stage_quota,
    _write_file,
)
from kodi_lab.runtime.ostree_assembly import (
    OstreeAssemblyEvidence,
    assemble_ostree_image,
)
from kodi_lab.runtime.recipes import load_inactive_ostree_recipe
from kodi_lab.runtime.temporary_networks import (
    TemporaryNetwork,
    TemporaryNetworkError,
    create_temporary_network,
    remove_exact_temporary_network,
)
from kodi_lab.runtime.temporary_networks import (
    _name as temporary_network_name,
)
from kodi_lab.runtime.temporary_networks import (
    _require_identity as require_network_identity,
)
from kodi_lab.runtime.ubuntu_support import (
    SupportError,
    fetch_support_packages,
    load_support_closure,
    validate_support_entries,
)

STAGING_ROOT = Path("/run/kodi-lab/ostree-staging")
HELPER_RESOURCE = "io.kodi-lab.resource"
HELPER_KIND = "ostree-acquisition"
HELPER_OPERATION = "io.kodi-lab.operation-id"

# Only these fixed categories cross the socketless helper boundary. No stderr,
# URL, response body or caller-selected error text becomes durable/public state.
SUPPORT_FAILURE_EXITS = {
    71: "pinned_support_unavailable",
    72: "support_artifact_mismatch",
    73: "support_download_bound",
}


def require_support_success(result: CommandResult) -> None:
    if result.returncode:
        raise OstreeAcquisitionError(
            SUPPORT_FAILURE_EXITS.get(result.returncode, "support_acquisition_failed")
        )


class HelperRunner(BoundedCommandRunner):
    def __init__(self, helper: Any, *, support_revision: int = 2) -> None:
        if type(support_revision) is not int or support_revision not in (2, 3, 4):
            raise OstreeAcquisitionError("unsupported_support_revision")
        self.helper = helper
        self.support_revision = support_revision

    def run(
        self, argv: tuple[str, ...], *, stage: Path, timeout: float
    ) -> CommandResult:
        if argv[0] != "/usr/bin/ostree" or "pull" not in argv:
            return super().run(argv, stage=stage, timeout=timeout)
        # Arguments originate exclusively in OstreeAcquirer, never broker input.
        return self.execute(argv, stage=stage, timeout=timeout)

    def execute(
        self, argv: tuple[str, ...], *, stage: Path, timeout: float
    ) -> CommandResult:
        allowed: set[tuple[str, ...]] = {
            (
                "/usr/bin/ostree",
                f"--repo={stage / 'repo'}",
                "pull",
                "--depth=0",
                "--http-header=User-Agent=Kodi-Lab-reviewed-OSTree",
                "flathub-beta" if c.role == "app" else "flathub",
                f"{c.ref}@{c.commit}",
            )
            for c in load_inactive_ostree_recipe(
                "22.0-rc.2" if self.support_revision == 4 else "22.0-rc.1"
            ).recipe.provider.components
        }
        operation = stage.name.removeprefix("ostree-")
        allowed.add(
            (
                "/usr/local/bin/python",
                "-m",
                "kodi_lab.runtime.ostree_worker",
                str(UUID(operation)),
                *(
                    (str(self.support_revision),)
                    if self.support_revision in (3, 4)
                    else ()
                ),
            )
        )
        if argv not in allowed or stage.parent != STAGING_ROOT:
            raise OstreeAcquisitionError("unreviewed_helper_command")
        result: list[Any] = []
        error: list[BaseException] = []

        def run() -> None:
            try:
                api = self.helper.client.api
                execution = api.exec_create(
                    self.helper.id,
                    [
                        "/usr/bin/prlimit",
                        "--as=2147483648",
                        "--fsize=536870912",
                        "--nofile=256",
                        "--cpu=900",
                        "--",
                        *argv,
                    ],
                    workdir=str(stage),
                    environment={
                        "HOME": str(stage / "home"),
                        "GNUPGHOME": str(stage / "gnupg"),
                        "TMPDIR": str(stage / "tmp"),
                        "LANG": "C.UTF-8",
                    },
                )
                output = bytearray()
                for chunk in api.exec_start(execution["Id"], stream=True):
                    output.extend(chunk)
                    if len(output) > 1024**2:
                        raise OstreeAcquisitionError("helper_output_exceeded")
                code = api.exec_inspect(execution["Id"])["ExitCode"]
                result.append(CommandResult(code, bytes(output)))
            except BaseException as exc:
                error.append(exc)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        import time

        deadline = time.monotonic() + timeout
        try:
            while thread.is_alive():
                thread.join(timeout=min(1, max(0.01, deadline - time.monotonic())))
                _stage_quota(stage)
                if time.monotonic() > deadline:
                    raise OstreeAcquisitionError("helper_timeout")
            if error or not result or len(result[0].output) > 1024**2:
                raise OstreeAcquisitionError("helper_command_failed")
            return CommandResult(result[0].returncode, result[0].output)
        except BaseException:
            self.helper.kill()
            thread.join(timeout=10)
            raise


def acquisition_helper_name(operation_id: UUID) -> str:
    return f"kodi-lab-ostree-acquisition-{operation_id.hex}"


def _helper_receipt(root: Path, operation_id: UUID, launch: UUID) -> Path:
    return root / f"helper-{operation_id.hex}-{launch.hex}"


def _seal_helper(path: Path, helper_id: str, network_id: str) -> None:
    value = f"{helper_id}\n{network_id}".encode("ascii")
    if not re.fullmatch(rb"[0-9a-f]{64}\n[0-9a-f]{64}", value):
        raise OstreeAcquisitionError("acquisition_identity_invalid")
    parent = _directory(path.parent)
    try:
        with os.fdopen(
            os.open(
                path.name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o600,
                dir_fd=parent,
            ),
            "wb",
        ) as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(parent)
    finally:
        os.close(parent)


def _lock_mount(worker: dict[str, Any]) -> dict[str, Any]:
    mounts = [
        mount
        for mount in worker["Mounts"]
        if mount.get("Destination") == "/run/kodi-lab"
        and mount.get("Type") == "volume"
        and mount.get("RW") is True
    ]
    if len(mounts) != 1 or not all(
        isinstance(mounts[0].get(key), str) and mounts[0][key]
        for key in ("Name", "Source")
    ):
        raise OstreeAcquisitionError("worker_lock_volume_required")
    return cast(dict[str, Any], mounts[0])


def _helper_labels(operation: UUID, launch: UUID, worker_id: str) -> dict[str, str]:
    return {
        HELPER_RESOURCE: HELPER_KIND,
        HELPER_OPERATION: str(operation),
        "io.kodi-lab.acquisition-launch": str(launch),
        "io.kodi-lab.acquisition-worker": worker_id,
    }


def _helper_state(
    helper: Any, worker: dict[str, Any], launch: UUID, network: TemporaryNetwork
) -> str:
    helper.reload()
    attrs = helper.attrs
    config = attrs["Config"]
    host = attrs["HostConfig"]
    state = attrs["State"]
    status = state.get("Status")
    mounts = attrs["Mounts"]
    expected = _lock_mount(worker)
    endpoints = attrs["NetworkSettings"]["Networks"]
    if (
        attrs.get("Id") != helper.id
        or attrs.get("Name") != "/" + acquisition_helper_name(network.operation_id)
        or attrs.get("Image") != worker["Image"]
        or config.get("User") != "0:0"
        or config.get("Entrypoint") != ["/usr/bin/sleep"]
        or config.get("Cmd") != ["3600"]
        or any(
            (config.get("Labels") or {}).get(key) != value
            for key, value in _helper_labels(
                network.operation_id, launch, worker["Id"]
            ).items()
        )
        or host.get("Privileged") is not False
        or host.get("AutoRemove") is not False
        or host.get("Devices")
        or host.get("CapAdd")
        or host.get("CapDrop") != ["ALL"]
        or host.get("ReadonlyRootfs") is not True
        or host.get("SecurityOpt") != ["no-new-privileges:true"]
        or host.get("PortBindings")
        or host.get("VolumesFrom")
        or host.get("Mounts")
        or host.get("Binds") != [f"{expected['Name']}:/run/kodi-lab:rw"]
        or (host.get("RestartPolicy") or {}).get("Name") not in ("", "no")
        or host.get("NetworkMode") != network.name
        or set(endpoints) != {network.name}
        or endpoints[network.name].get("NetworkID")
        not in ({network.id} if status == "running" else {"", network.id})
        or len(mounts) != 1
        or any(
            mounts[0].get(field) != expected[field]
            for field in ("Type", "Name", "Source", "Destination", "RW")
        )
        or status not in {"created", "running", "exited"}
        or state.get("Running") is not (status == "running")
        or any(
            state.get(flag) is not False for flag in ("Paused", "Restarting", "Dead")
        )
    ):
        raise OstreeAcquisitionError("acquisition_helper_contract_differs")
    return cast(str, status)


def _find_helpers(client: Any, operation: UUID, *, exact_id: str | None) -> None:
    try:
        named = client.containers.get(acquisition_helper_name(operation))
    except NotFound:
        pass
    else:
        if exact_id is None or named.id != exact_id:
            raise OstreeAcquisitionError("staging_helper_unattributed")
    matches = client.containers.list(
        all=True,
        filters={
            "label": [
                f"{HELPER_RESOURCE}={HELPER_KIND}",
                f"{HELPER_OPERATION}={operation}",
            ]
        },
        limit=2,
    )
    if any(exact_id is None or item.id != exact_id for item in matches):
        raise OstreeAcquisitionError("staging_helper_unattributed")


def _require_unshared_stage(
    client: Any, worker: dict[str, Any], stage: Path, helper_id: str | None
) -> None:
    volume = _lock_mount(worker)
    source = Path(volume["Source"])
    if not source.is_absolute() or ".." in source.parts:
        raise OstreeAcquisitionError("staging_mount_unconfirmed")
    target = source / STAGING_ROOT.name / stage.name
    broker = client.api.inspect_container(socket.gethostname())
    if _lock_mount(broker)["Source"] != str(source):
        raise OstreeAcquisitionError("staging_mount_unconfirmed")
    inventory = client.api.containers(all=True)
    if not isinstance(inventory, list) or len(inventory) > 2048:
        raise OstreeAcquisitionError("staging_mount_inventory_unavailable")
    for container in inventory:
        if container["Id"] in {broker["Id"], worker["Id"], helper_id}:
            continue
        mounts = container["Mounts"]
        if not isinstance(mounts, list):
            raise OstreeAcquisitionError("staging_mount_inventory_unavailable")
        for mount in mounts:
            path = Path(mount["Source"])
            if mount.get("Name") == volume["Name"] or (
                path.is_absolute()
                and (path.is_relative_to(target) or target.is_relative_to(path))
            ):
                # The Web service's read-only socket mount can coexist.
                if (
                    mount.get("Name") == volume["Name"]
                    and mount.get("Type") == "volume"
                    and path == source
                    and mount.get("Destination") == "/run/kodi-lab"
                    and mount.get("RW") is False
                ):
                    continue
                raise OstreeAcquisitionError("staging_mount_in_use")


def retire_staging(
    runtime_root: Path,
    operation_id: UUID,
    launch: UUID,
    client: Any,
    *,
    worker: dict[str, Any] | None = None,
) -> None:
    """Retire a stopped worker's acquisition allocation under broker exclusion."""
    from kodi_lab.managed.runtime import require_unmounted_tree

    root = runtime_root / STAGING_ROOT.name
    stage = root / ("ostree-" + operation_id.hex)
    receipt = _helper_receipt(root, operation_id, launch)
    try:
        root_fd = _directory(root)
    except FileNotFoundError:
        return
    stage_fd = None
    try:
        root_info = os.fstat(root_fd)
        if root_info.st_uid != os.geteuid() or stat.S_IMODE(root_info.st_mode) != 0o700:
            raise OstreeAcquisitionError("unsafe_worker_staging_root")
        with contextlib.suppress(FileNotFoundError):
            stage_fd = _directory(stage)
        if stage_fd is not None:
            info = os.fstat(stage_fd)
            try:
                owner = os.getxattr(stage_fd, STAGING_OWNER)
            except OSError as error:
                if error.errno != errno.ENODATA:
                    raise
                raise OstreeAcquisitionError("staging_unsealed") from error
            if (
                info.st_uid != root_info.st_uid
                or stat.S_IMODE(info.st_mode) != 0o700
                or info.st_dev != root_info.st_dev
                or owner != launch.bytes
            ):
                raise OstreeAcquisitionError("staging_owner_mismatch")
        require_unmounted_tree(stage)
        try:
            raw = _read_file(receipt, maximum=129)
        except FileNotFoundError:
            _find_helpers(client, operation_id, exact_id=None)
        else:
            if worker is None or not re.fullmatch(rb"[0-9a-f]{64}\n[0-9a-f]{64}", raw):
                raise OstreeAcquisitionError("acquisition_receipt_unconfirmed")
            helper_id, network_id = raw.decode("ascii").splitlines()
            network = TemporaryNetwork(
                network_id,
                temporary_network_name(operation_id, "acquisition"),
                operation_id,
                "acquisition",
                None,
            )
            _find_helpers(client, operation_id, exact_id=helper_id)
            _require_unshared_stage(client, worker, stage, helper_id)
            try:
                helper = client.containers.get(helper_id)
            except NotFound:
                pass
            else:
                if helper.id != helper_id:
                    raise OstreeAcquisitionError("acquisition_helper_contract_differs")
                require_network_identity(
                    client.api.inspect_network(network.id), network
                )
                _stop_and_remove_helper(helper, worker, launch, network)
            _find_helpers(client, operation_id, exact_id=None)
            remove_exact_temporary_network(client, network)
        if stage_fd is not None:
            if worker is not None:
                _require_unshared_stage(client, worker, stage, None)
            require_unmounted_tree(stage)
            current = os.stat(stage.name, dir_fd=root_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (
                info.st_dev,
                info.st_ino,
            ) or os.getxattr(stage_fd, STAGING_OWNER) != launch.bytes:
                raise OstreeAcquisitionError("staging_identity_changed")
            shutil.rmtree(stage.name, dir_fd=root_fd)
        # Keep the lease through stage removal so a retry can resume either step.
        os.fsync(root_fd)
        with contextlib.suppress(FileNotFoundError):
            os.unlink(receipt.name, dir_fd=root_fd)
        os.fsync(root_fd)
    except (KeyError, TypeError) as error:
        raise OstreeAcquisitionError("acquisition_inspection_unavailable") from error
    except Refusal as error:
        raise OstreeAcquisitionError("staging_mount_unconfirmed") from error
    except TemporaryNetworkError as error:
        raise OstreeAcquisitionError(error.code) from error
    finally:
        if stage_fd is not None:
            os.close(stage_fd)
        os.close(root_fd)


def _stop_and_remove_helper(
    helper: Any, worker: dict[str, Any], launch: UUID, network: TemporaryNetwork
) -> None:
    if _helper_state(helper, worker, launch, network) == "running":
        helper.stop(timeout=1)
        if _helper_state(helper, worker, launch, network) != "exited":
            raise OstreeAcquisitionError("acquisition_helper_still_running")
    helper.remove(force=False, v=False)


def assemble_in_worker(
    operation_id: UUID,
    settings: Settings,
    on_acquired: Any,
    *,
    support_revision: int = 2,
) -> tuple[OstreeAssemblyEvidence, OstreeVerificationEvidence]:
    from kodi_lab.broker.reviewed_installations import LAUNCH_LABEL

    if type(support_revision) is not int or support_revision not in (2, 3, 4):
        raise OstreeAcquisitionError("unsupported_support_revision")
    if settings.runtime_root != Path("/run/kodi-lab") or os.geteuid() != 0:
        raise OstreeAcquisitionError("installed_worker_contract_required")
    root_fd = _directory(settings.runtime_root)
    try:
        with contextlib.suppress(FileExistsError):
            os.mkdir(STAGING_ROOT.name, 0o700, dir_fd=root_fd)
        os.fsync(root_fd)
    finally:
        os.close(root_fd)
    info = STAGING_ROOT.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != 0
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise OstreeAcquisitionError("unsafe_worker_staging_root")
    client = docker.from_env(timeout=600)
    network = helper = receipt = None
    try:
        own = client.api.inspect_container(socket.gethostname())
        image_id = own["Image"]
        if own.get("Config", {}).get("Entrypoint") != ["kodi-lab-runtime"]:
            raise OstreeAcquisitionError("installed_worker_identity_required")
        launch_label = (own["Config"].get("Labels") or {}).get(LAUNCH_LABEL)
        if not isinstance(launch_label, str) or not re.fullmatch(
            r"[0-9a-f-]{36}", launch_label
        ):
            raise OstreeAcquisitionError("installed_worker_launch_required")
        launch = UUID(launch_label)
        mount = _lock_mount(own)
        network = create_temporary_network(
            client, settings, operation_id=operation_id, purpose="acquisition"
        )
        helper = client.containers.create(
            image_id,
            name=acquisition_helper_name(operation_id),
            entrypoint=["/usr/bin/sleep"],
            command=["3600"],
            user="0:0",
            network=network.name,
            read_only=True,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            mem_limit="2g",
            pids_limit=64,
            volumes={mount["Name"]: {"bind": "/run/kodi-lab", "mode": "rw"}},
            labels=_helper_labels(operation_id, launch, own["Id"]),
        )
        if _helper_state(helper, own, launch, network) != "created":
            raise OstreeAcquisitionError("acquisition_helper_contract_differs")
        receipt = _helper_receipt(STAGING_ROOT, operation_id, launch)
        _seal_helper(receipt, helper.id, network.id)
        helper.start()
        runner = HelperRunner(helper, support_revision=support_revision)
        with OstreeAcquirer(
            STAGING_ROOT,
            runner=runner,
            release="22.0-rc.2" if support_revision == 4 else "22.0-rc.1",
        ).acquire(operation_id, launch=launch) as acquired:
            result = runner.execute(
                (
                    "/usr/local/bin/python",
                    "-m",
                    "kodi_lab.runtime.ostree_worker",
                    str(operation_id),
                    *((str(support_revision),) if support_revision in (3, 4) else ()),
                ),
                stage=acquired.stage,
                timeout=650,
            )
            require_support_success(result)
            entries = {
                "support/" + p.archive_name: _read_file(
                    acquired.stage / "support" / p.archive_name, maximum=p.size
                )
                for p in load_support_closure(revision=support_revision).packages
            }
            validate_support_entries(entries, revision=support_revision)
            # Reap all network helper processes before immutable capture. No
            # concurrent writer retains the mounted staging volume.
            _stop_and_remove_helper(helper, own, launch, network)
            helper = None
            remove_exact_temporary_network(client, network)
            network = None
            on_acquired()
            assembly = assemble_ostree_image(
                acquired,
                operation_id=operation_id,
                client=client,
                support_entries=entries,
                support_revision=support_revision,
            )
            return assembly, acquired.evidence
    finally:
        try:
            if helper is not None:
                assert network is not None
                _stop_and_remove_helper(helper, own, launch, network)
            if network is not None:
                remove_exact_temporary_network(client, network)
            if receipt is not None:
                receipt.unlink()
                root_fd = _directory(STAGING_ROOT)
                try:
                    os.fsync(root_fd)
                finally:
                    os.close(root_fd)
        finally:
            client.close()


def main() -> int:
    """Socketless support fetch; UUID chooses only this fixed private operation."""
    if len(sys.argv) not in (2, 3, 4) or (
        len(sys.argv) == 3 and sys.argv[2] not in ("3", "4")
    ):
        return 2
    operation = UUID(sys.argv[1])
    if sys.argv[1] != str(operation):
        return 2
    support_revision = int(sys.argv[2]) if len(sys.argv) == 3 else 2
    stage = STAGING_ROOT / ("ostree-" + operation.hex)
    fd = _directory(stage)
    try:
        info = os.fstat(fd)
        if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
            raise OstreeAcquisitionError("unsafe_support_stage")
        os.mkdir("support", 0o700, dir_fd=fd)
        try:
            entries = fetch_support_packages(revision=support_revision)
        except SupportError as error:
            return next(
                (
                    status
                    for status, code in SUPPORT_FAILURE_EXITS.items()
                    if str(error) == code
                ),
                1,
            )
        for name, payload in entries.items():
            _write_file(stage / name, payload)
    finally:
        os.close(fd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
