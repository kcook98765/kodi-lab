"""Publish finalized media to the optional operator-provisioned archive."""

from __future__ import annotations

import errno
import hashlib
import os
import re
import stat
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import BinaryIO, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["recordings", "screenshots", "walkthroughs"]
CATEGORIES: tuple[Category, ...] = ("recordings", "screenshots", "walkthroughs")
SUFFIX: Mapping[Category, str] = {
    "recordings": ".mp4",
    "screenshots": ".png",
    "walkthroughs": ".zip",
}
LIMITS: Mapping[Category, int] = {
    "recordings": 64 * 1024**2,
    "screenshots": 8 * 1024**2,
    "walkthroughs": 160 * 1024**2,
}
RESERVE = 256 * 1024**2
MOUNT = Path("/srv/kodi-lab-media-archive")
STATUS_MOUNT = Path("/srv/kodi-lab-archive-status")
DIRSTAT = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
IDENTITY = tuple[int, int]


class Digest(Protocol):
    def update(self, data: bytes, /) -> None: ...
    def hexdigest(self) -> str: ...


class ArchiveError(RuntimeError):
    """A bounded status safe to show to the operator."""


class ArchiveConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    host_path: str = Field(min_length=1, max_length=4096)
    root: IDENTITY
    directories: dict[Category, IDENTITY]
    automatic: frozenset[Category] = frozenset()
    status: IDENTITY | None = None
    wsl_archive_owner_uid: int | None = Field(default=None, gt=0, strict=True)


@dataclass
class StagedExport:
    archive: MediaArchive
    category: Category
    directory: int
    pending: str
    stream: BinaryIO
    size: int
    digest: str
    filename: str
    copied: int = 0
    integrity: Digest = field(default_factory=hashlib.sha256)

    def write(self, data: bytes) -> None:
        if self.copied + len(data) > self.size:
            raise ArchiveError("archive_integrity")
        self.stream.write(data)
        self.integrity.update(data)
        self.copied += len(data)

    def publish(self, authorize: Callable[[], bool]) -> str:
        if self.copied != self.size or self.integrity.hexdigest() != self.digest:
            raise ArchiveError("archive_integrity")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        staged = os.fstat(self.stream.fileno())
        if staged.st_size != self.size:
            raise ArchiveError("archive_integrity")
        written = identity(staged)
        with self.archive.directory(self.category) as checked:
            if identity(os.fstat(self.directory)) != identity(os.fstat(checked)):
                raise ArchiveError("archive_destination_changed")
            self.archive.admit(checked, 0)
            if not authorize():
                raise ArchiveError("archive_authority_lost")
            if (
                identity(os.stat(self.pending, dir_fd=checked, follow_symlinks=False))
                != written
            ):
                raise ArchiveError("archive_destination_changed")
            try:
                os.link(
                    self.pending,
                    self.filename,
                    src_dir_fd=checked,
                    dst_dir_fd=checked,
                    follow_symlinks=False,
                )
            except FileExistsError as error:
                raise ArchiveError("archive_destination_exists") from error
            try:
                if (
                    identity(
                        os.stat(self.filename, dir_fd=checked, follow_symlinks=False)
                    )
                    != written
                ):
                    raise ArchiveError("archive_publication_unconfirmed")
                if self.archive.wsl_archive_owner_uid is not None:
                    # Until the exact output has been linked, staging stays private.
                    # The bound archive directories, not a process umask, define
                    # the set of readers on this explicitly configured WSL path.
                    os.fchmod(self.stream.fileno(), 0o644)
                    os.fsync(self.stream.fileno())
                os.fsync(checked)
            except OSError as error:
                raise ArchiveError("archive_publication_unconfirmed") from error
        self.archive.result(self.category, "archive_published")
        return self.filename


def identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


class MediaArchive:
    def __init__(self, raw: str = "", mount: Path = MOUNT) -> None:
        self.mount = mount
        self.status_mount = STATUS_MOUNT
        self.config: ArchiveConfig | None = None
        self.invalid = False
        if raw:
            try:
                config = ArchiveConfig.model_validate_json(raw)
                if set(config.directories) != set(CATEGORIES):
                    raise ValueError("Incomplete archive binding")
                self.config = config
            except ValueError:
                self.invalid = True
        self._slots = BoundedSemaphore(1)
        self._lock = Lock()
        self._results: dict[Category, str] = {}

    @property
    def wsl_archive_owner_uid(self) -> int | None:
        return self.config.wsl_archive_owner_uid if self.config else None

    def _wsl_directory(self, fd: int, info: os.stat_result, mode: int) -> None:
        owner_uid = self.wsl_archive_owner_uid
        if owner_uid is None:
            return
        if (
            info.st_uid != owner_uid
            or info.st_gid != 10001
            or stat.S_IMODE(info.st_mode) != mode
            or {"system.posix_acl_access", "system.posix_acl_default"}
            & set(os.listxattr(fd))
        ):
            raise ArchiveError("archive_unavailable")

    def automatic(self, category: Category) -> bool:
        return self.config is not None and category in self.config.automatic

    def result(self, category: Category, code: str) -> None:
        with self._lock:
            self._results[category] = code

    def _walkthrough_result(self) -> str | None:
        if self.config is None or self.config.status is None:
            return None
        try:
            directory = os.open(self.status_mount, DIRSTAT)
            try:
                if identity(os.fstat(directory)) != self.config.status:
                    return None
                fd = os.open(
                    "walkthrough.txt",
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=directory,
                )
                try:
                    if not stat.S_ISREG(os.fstat(fd).st_mode):
                        return None
                    code = os.read(fd, 80).decode("ascii").strip()
                finally:
                    os.close(fd)
            finally:
                os.close(directory)
        except (OSError, ValueError):
            return None
        if re.fullmatch(r"archive_[a-z_]{1,48}", code):
            return code
        return None

    def status(self) -> dict[str, object]:
        if self.config is None:
            return {"state": "invalid" if self.invalid else "disabled"}
        try:
            for category in CATEGORIES:
                with self.directory(category) as directory:
                    self.admit(directory, 0)
        except ArchiveError as error:
            state = str(error)
        except OSError:
            state = "archive_unavailable"
        else:
            state = "available"
        status = self._walkthrough_result()
        with self._lock:
            results = dict(self._results)
            if status is not None:
                results["walkthroughs"] = status
            return {
                "state": state,
                "path": self.config.host_path,
                "automatic": self.config.automatic,
                "results": results,
            }

    @contextmanager
    def directory(self, category: Category) -> Iterator[int]:
        config = self.config
        if config is None:
            raise ArchiveError("archive_disabled")
        try:
            root = os.open(self.mount, DIRSTAT)
            try:
                root_info = os.fstat(root)
                if identity(root_info) != config.root:
                    raise ArchiveError("archive_destination_changed")
                self._wsl_directory(root, root_info, 0o750)
                directory = os.open(category, DIRSTAT, dir_fd=root)
            finally:
                os.close(root)
        except OSError as error:
            raise ArchiveError("archive_unavailable") from error
        try:
            directory_info = os.fstat(directory)
            if identity(directory_info) != config.directories[category]:
                raise ArchiveError("archive_destination_changed")
            self._wsl_directory(
                directory,
                directory_info,
                0o750 if category == "walkthroughs" else 0o770,
            )
            yield directory
        finally:
            os.close(directory)

    @staticmethod
    def admit(directory: int, size: int) -> None:
        fs = os.fstatvfs(directory)
        if fs.f_frsize <= 0 or fs.f_flag & os.ST_RDONLY:
            raise ArchiveError("archive_unavailable")
        if (
            fs.f_files > 0 and fs.f_favail == 0
        ) or fs.f_bavail * fs.f_frsize < RESERVE + size:
            raise ArchiveError("archive_disk_headroom")

    @contextmanager
    def stage(
        self, category: Category, identifier: str, size: int, digest: str
    ) -> Iterator[StagedExport]:
        if (
            not re.fullmatch(r"[0-9a-f]{32,64}", identifier)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not 0 < size <= LIMITS[category]
        ):
            raise ArchiveError("archive_integrity")
        if not self._slots.acquire(blocking=False):
            raise ArchiveError("archive_busy")
        try:
            with self.directory(category) as directory:
                self.admit(directory, size)
                pending = f".kodi-lab-export-{uuid4().hex}.part"
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                stage_mode = 0o600 if self.wsl_archive_owner_uid is not None else 0o666
                fd = os.open(pending, flags, stage_mode, dir_fd=directory)
                written = identity(os.fstat(fd))
                try:
                    with os.fdopen(fd, "wb") as stream:
                        yield StagedExport(
                            self,
                            category,
                            directory,
                            pending,
                            stream,
                            size,
                            digest,
                            f"{category[:-1]}-{identifier}{SUFFIX[category]}",
                        )
                finally:
                    # Only this attempt's entry may be removed. Close the
                    # stream first so NFS need not retain an unlinked open file.
                    try:
                        info = os.stat(pending, dir_fd=directory, follow_symlinks=False)
                        if identity(info) == written:
                            os.unlink(pending, dir_fd=directory)
                    except OSError:
                        pass
        except OSError as error:
            code = (
                "archive_disk_headroom"
                if error.errno in {errno.ENOSPC, errno.EDQUOT}
                else "archive_unavailable"
            )
            self.result(category, code)
            raise ArchiveError(code) from error
        except ArchiveError as error:
            self.result(category, str(error))
            raise
        finally:
            self._slots.release()

    def publish_stream(
        self,
        category: Category,
        identifier: str,
        size: int,
        digest: str,
        source: BinaryIO,
        authorize: Callable[[], bool],
    ) -> str:
        with self.stage(category, identifier, size, digest) as staged:
            remaining = size
            while remaining:
                data = source.read(min(65536, remaining))
                if not data:
                    break
                staged.write(data)
                remaining -= len(data)
            return staged.publish(authorize)
