"""Offline install worker with a socketless, operation-owned acquisition helper.

Only fixed OSTree pull commands and fixed Ubuntu support downloads use the
helper. Verification, leased handoff, sealed context and Docker authority remain
in the existing worker. The helper is removed before assembly can begin.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import socket
import stat
import sys
import threading
from pathlib import Path
from typing import Any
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
    create_temporary_network,
    remove_exact_temporary_network,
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


def retire_staging(
    runtime_root: Path, operation_id: UUID, launch: UUID, client: Any
) -> None:
    """Collect one sealed stage while broker installation exclusion is held."""
    from kodi_lab.managed.runtime import require_unmounted_tree

    root = runtime_root / STAGING_ROOT.name
    name = "ostree-" + operation_id.hex
    stage = root / name
    try:
        root_fd = _directory(root)
    except FileNotFoundError:
        return
    try:
        try:
            stage_fd = _directory(stage)
        except FileNotFoundError:
            # A crash after rmtree still needs to make that unlinked name durable.
            os.fsync(root_fd)
            return
        try:
            root_info = os.fstat(root_fd)
            info = os.fstat(stage_fd)
            if (
                root_info.st_uid != os.geteuid()
                or stat.S_IMODE(root_info.st_mode) != 0o700
                or info.st_uid != root_info.st_uid
                or stat.S_IMODE(info.st_mode) != 0o700
                or info.st_dev != root_info.st_dev
                or os.getxattr(stage_fd, STAGING_OWNER) != launch.bytes
            ):
                raise OstreeAcquisitionError("staging_owner_mismatch")
            try:
                client.containers.get(acquisition_helper_name(operation_id))
            except NotFound:
                pass
            else:
                raise OstreeAcquisitionError("staging_helper_still_present")
            if client.containers.list(
                all=True,
                filters={
                    "label": [
                        f"{HELPER_RESOURCE}={HELPER_KIND}",
                        f"{HELPER_OPERATION}={operation_id}",
                    ]
                },
                limit=1,
            ):
                raise OstreeAcquisitionError("staging_helper_still_present")
            require_unmounted_tree(stage)
            current = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
                raise OstreeAcquisitionError("staging_identity_changed")
            shutil.rmtree(name, dir_fd=root_fd)
            os.fsync(root_fd)
        finally:
            os.close(stage_fd)
    except Refusal as error:
        raise OstreeAcquisitionError("staging_mount_unconfirmed") from error
    finally:
        os.close(root_fd)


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
    network = helper = None
    try:
        own = client.api.inspect_container(socket.gethostname())
        image_id = own["Image"]
        if own.get("Config", {}).get("Entrypoint") != ["kodi-lab-runtime"]:
            raise OstreeAcquisitionError("installed_worker_identity_required")
        launch_label = (own["Config"].get("Labels") or {}).get(LAUNCH_LABEL)
        launch = UUID(launch_label) if launch_label else None
        mounts = [
            m
            for m in own["Mounts"]
            if m["Destination"] == "/run/kodi-lab" and m["Type"] == "volume"
        ]
        if len(mounts) != 1:
            raise OstreeAcquisitionError("worker_lock_volume_required")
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
            volumes={mounts[0]["Name"]: {"bind": "/run/kodi-lab", "mode": "rw"}},
            labels={
                HELPER_RESOURCE: HELPER_KIND,
                HELPER_OPERATION: str(operation_id),
            },
        )
        helper.reload()
        attrs = helper.attrs
        host = attrs.get("HostConfig", {})
        actual_mounts = attrs.get("Mounts", [])
        if (
            attrs.get("Image") != image_id
            or attrs.get("Config", {}).get("User") != "0:0"
            or host.get("Privileged")
            or host.get("Devices")
            or host.get("CapAdd")
            or host.get("CapDrop") != ["ALL"]
            or not host.get("ReadonlyRootfs")
            or host.get("SecurityOpt") != ["no-new-privileges:true"]
            or host.get("PortBindings")
            or len(actual_mounts) != 1
            or actual_mounts[0].get("Type") != "volume"
            or actual_mounts[0].get("Name") != mounts[0]["Name"]
            or actual_mounts[0].get("Destination") != "/run/kodi-lab"
            or actual_mounts[0].get("RW") is not True
            or set(attrs.get("NetworkSettings", {}).get("Networks", {}))
            != {network.name}
        ):
            raise OstreeAcquisitionError("acquisition_helper_contract_differs")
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
            helper.stop(timeout=5)
            helper.remove(force=False)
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
                helper.remove(force=True)
        finally:
            try:
                if network is not None:
                    remove_exact_temporary_network(client, network)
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
