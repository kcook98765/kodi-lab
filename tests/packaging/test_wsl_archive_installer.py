"""Native ext4 and private archive controls for a receipt-bound WSL site."""

import json
import os
import subprocess
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from typing import Never

import pytest

from scripts import install

ROOT_MOUNT = "25 1 8:80 / / rw,relatime - ext4 /dev/sdf rw\n"
WINDOWS_MOUNT = "90 25 0:90 / /mnt/c rw - 9p drvfs rw\n"
NESTED_EXT4 = "91 25 8:81 / /home/operator/archive/nested rw - ext4 /dev/sdg rw\n"


def test_wsl_mount_rejects_translated_and_nested_paths() -> None:
    mountinfo = ROOT_MOUNT + WINDOWS_MOUNT + NESTED_EXT4
    install.wsl_archive_mount([Path("/home/operator/archive")], mountinfo)
    for path in ("/mnt/c/archive", "/home/operator/archive/nested/recordings"):
        with pytest.raises(ValueError, match="not a nested mount"):
            install.wsl_archive_mount([Path(path)], mountinfo)


@pytest.mark.parametrize(
    "mutated",
    [
        ROOT_MOUNT.replace("ext4", "overlay"),
        ROOT_MOUNT.replace("rw,relatime", "ro,relatime"),
        ROOT_MOUNT.replace("/ / ", "/subvolume / "),
        ROOT_MOUNT + ROOT_MOUNT,
        "unparseable",
    ],
)
def test_wsl_mount_requires_one_writable_distro_root(mutated: str) -> None:
    with pytest.raises(ValueError):
        install.wsl_archive_mount([Path("/home/operator/archive")], mutated)


@pytest.mark.skipif(
    not hasattr(os, "listxattr"), reason="WSL host policy runs on Linux"
)
def test_wsl_receipt_archive_revalidates_mode_and_acl(
    snapshot_data_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The default pytest temp root can be under /dev/shm, which the
    # installer correctly rejects. Reuse the private disk scratch fixture.
    home = snapshot_data_root / "home"
    root = home / "site"
    target = home / "archive"
    root.mkdir(parents=True)
    paths = [target, *(target / category for category in install.ARCHIVE_CATEGORIES)]
    for path, mode in zip(paths, (0o750, 0o770, 0o770, 0o750), strict=True):
        path.mkdir()
        path.chmod(mode)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    original_read = Path.read_text
    monkeypatch.setattr(
        Path,
        "read_text",
        lambda p, *a, **kw: (
            ROOT_MOUNT
            if p == Path("/proc/self/mountinfo")
            else original_read(p, *a, **kw)
        ),
    )
    original_stat = Path.lstat

    def stat_in_wsl(path: Path) -> os.stat_result | SimpleNamespace:
        st = original_stat(path)
        if path not in paths:
            return st
        return SimpleNamespace(
            **{
                k: install.WSL_ARCHIVE_WEB_GID if k == "st_gid" else getattr(st, k)
                for k in ("st_mode", "st_uid", "st_gid", "st_ino", "st_dev")
            }
        )

    monkeypatch.setattr(Path, "lstat", stat_in_wsl)

    def unexpected_docker(*args: object, **kwargs: object) -> Never:
        raise AssertionError(
            "WSL archive path must not inspect daemon storage from WSL"
        )

    monkeypatch.setattr(subprocess, "check_output", unexpected_docker)
    monkeypatch.setattr(os, "listxattr", lambda *args, **kw: [])
    args = Namespace(
        action="archive-configure",
        archive_path=str(target),
        archive_auto=[],
        confirm_archive_audience=False,
    )
    with pytest.raises(ValueError, match="supported host installation"):
        install.configure_archive(root, "windows-wsl2", args, bundle=root / "bundle")
    install.configure_archive(root, "windows-wsl2", args)
    assert (
        install.archive_overlay(root, "windows-wsl2") == root / install.ARCHIVE_OVERLAY
    )
    keep = paths[1] / "published.mp4"
    keep.write_bytes(b"published content")
    paths[1].chmod(0o777)
    degraded = install.archive_overlay(root, "windows-wsl2")
    assert degraded and not json.loads(degraded.read_text())["services"]["web"].get(
        "volumes"
    )
    paths[1].chmod(0o770)
    monkeypatch.setattr(
        os, "listxattr", lambda *args, **kw: ["system.posix_acl_access"]
    )
    assert install.archive_overlay(root, "windows-wsl2") == degraded
    install.configure_archive(root, "windows-wsl2", Namespace(action="archive-disable"))
    assert install.archive_overlay(root, "windows-wsl2") is None
    assert keep.read_bytes() == b"published content"
