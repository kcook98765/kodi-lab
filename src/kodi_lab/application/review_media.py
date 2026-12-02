"""Private, immutable owner-review copies and their exact storage admission."""

from __future__ import annotations

import fcntl
import hashlib
import os
import re
import stat
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack, contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, BinaryIO
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from kodi_lab.managed.runtime import atomic
from kodi_lab.media_retention import RetentionPolicy

from .review_media_formats import Kind, validate

HEADER = 4096
SLOT_LIMIT = 32
BYTE_LIMIT = 256 * 1024**2
RESERVE = 2 * 1024**3
HEX = re.compile(r"[0-9a-f]{64}")
IDENTIFIER = re.compile(r"[0-9a-f]{32}")
PINS: TypeAdapter[frozenset[UUID]] = TypeAdapter(
    Annotated[frozenset[UUID], Field(max_length=SLOT_LIMIT)]
)
TITLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,79}")


class ReviewStorageError(RuntimeError):
    """Safe, bounded failure to read or change review storage."""


class Asset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    issuer: UUID
    submitted_at: datetime
    name: Annotated[str, Field(min_length=1, max_length=80)]
    kind: Kind
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    size: Annotated[int, Field(gt=0, le=64 * 1024**2)]
    width: Annotated[int, Field(gt=0, le=4096)]
    height: Annotated[int, Field(gt=0, le=2160)]
    seconds: Annotated[float, Field(gt=0, le=1800)] | None = None

    @property
    def filename(self) -> str:
        return self.name + (".png" if self.kind == "screenshot" else ".mp4")


class ReviewStore:
    def __init__(self, data_root: Path):
        self.root = data_root
        self.policy_file = data_root / "database" / "media-review-retention.json"
        self.pins_file = data_root / "database" / "media-review-pins.json"

    @contextmanager
    def directory(self, *, create: bool = False) -> Iterator[int]:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        try:
            root = os.open(self.root, flags)
            try:
                if create:
                    try:
                        os.mkdir("database", 0o700, dir_fd=root)
                        os.fsync(root)
                    except FileExistsError:
                        pass
                database = os.open("database", flags, dir_fd=root)
            finally:
                os.close(root)
            try:
                if create:
                    try:
                        os.mkdir("media-review", 0o700, dir_fd=database)
                        os.fsync(database)
                    except FileExistsError:
                        pass
                directory = os.open("media-review", flags, dir_fd=database)
            finally:
                os.close(database)
        except FileNotFoundError:
            raise
        except OSError as error:
            raise ReviewStorageError("review_storage_unavailable") from error
        try:
            observed = os.fstat(directory)
            if (
                observed.st_uid != os.getuid()
                or stat.S_IMODE(observed.st_mode) != 0o700
            ):
                raise ReviewStorageError("review_storage_unavailable")
            yield directory
        finally:
            os.close(directory)

    @contextmanager
    def locked(self, directory: int) -> Iterator[None]:
        try:
            fd = os.open(
                ".lock",
                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                0o600,
                dir_fd=directory,
            )
        except OSError as error:
            raise ReviewStorageError("review_storage_unavailable") from error
        try:
            self._private_file(os.fstat(fd))
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ReviewStorageError("review_store_busy") from error
            yield
        finally:
            os.close(fd)

    @staticmethod
    def _private_file(info: os.stat_result) -> None:
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise ReviewStorageError("review_storage_unavailable")

    def open(
        self, directory: int, identifier: UUID, *, lock: int | None = None
    ) -> tuple[Asset, BinaryIO]:
        try:
            fd = os.open(
                identifier.hex,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=directory,
            )
        except FileNotFoundError:
            raise
        except OSError as error:
            raise ReviewStorageError("review_storage_unavailable") from error
        file = os.fdopen(fd, "rb")
        try:
            if lock is not None:
                try:
                    fcntl.flock(fd, lock | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise ReviewStorageError("review_asset_in_use") from error
            observed = os.fstat(fd)
            self._private_file(observed)
            header = file.read(HEADER)
            asset = Asset.model_validate_json(header)
            if (
                len(header) != HEADER
                or asset.id != identifier
                or observed.st_size != HEADER + asset.size
                or not TITLE.fullmatch(asset.name)
            ):
                raise ReviewStorageError("review_storage_unavailable")
        except (ValidationError, OSError) as error:
            file.close()
            raise ReviewStorageError("review_storage_unavailable") from error
        except BaseException:
            file.close()
            raise
        return asset, file

    def entries(self, directory: int) -> list[Asset]:
        results = []
        with os.scandir(directory) as entries:
            for index, entry in enumerate(entries):
                if index > SLOT_LIMIT:
                    raise ReviewStorageError("review_storage_unavailable")
                if entry.name == ".lock":
                    continue
                if not IDENTIFIER.fullmatch(entry.name):
                    raise ReviewStorageError("review_storage_unavailable")
                try:
                    asset, file = self.open(directory, UUID(hex=entry.name))
                except FileNotFoundError:
                    continue
                with file:
                    results.append(asset)
        return sorted(results, key=lambda row: (row.submitted_at, row.id), reverse=True)

    def list(self) -> list[Asset]:
        try:
            with self.directory() as directory:
                return self.entries(directory)
        except FileNotFoundError:
            return []

    def policy(self) -> RetentionPolicy:
        try:
            return RetentionPolicy.read(self.policy_file, 0)
        except (OSError, ValueError) as error:
            raise ReviewStorageError("review_policy_unavailable") from error

    def set_policy(self, policy: RetentionPolicy) -> None:
        with self.directory(create=True) as directory, self.locked(directory):
            atomic(self.policy_file, policy.model_dump_json().encode())

    def pins(self) -> frozenset[UUID]:
        try:
            with self.pins_file.open("rb") as stream:
                return PINS.validate_json(stream.read(2049))
        except FileNotFoundError:
            return frozenset()
        except (OSError, ValueError) as error:
            raise ReviewStorageError("review_protection_unavailable") from error

    def set_pinned(self, identifier: UUID, pinned: bool) -> None:
        with self.directory() as directory, self.locked(directory):
            _, file = self.open(directory, identifier)
            file.close()
            pins = self.pins()
            pins = pins | {identifier} if pinned else pins - {identifier}
            atomic(self.pins_file, PINS.dump_json(pins))

    def expire(self) -> None:
        policy = self.policy()
        if not policy.hours:
            return
        with (
            suppress(FileNotFoundError),
            self.directory() as directory,
            self.locked(directory),
        ):
            policy = self.policy()
            now = time.time()
            expired = [
                asset
                for asset in self.entries(directory)
                if policy.expired(asset.submitted_at.timestamp(), now)
            ]
            with ExitStack() as leases:
                selected = self._eligible(directory, expired, leases)
                self._unlink(directory, [asset.id for asset in selected])

    def _eligible(
        self, directory: int, assets: Sequence[Asset], leases: ExitStack
    ) -> Iterator[Asset]:
        pins = self.pins()
        for asset in reversed(assets):
            if asset.id in pins:
                continue
            try:
                current, file = self.open(directory, asset.id, lock=fcntl.LOCK_EX)
            except ReviewStorageError as error:
                if str(error) != "review_asset_in_use":
                    raise
                continue
            leases.enter_context(file)
            if current != asset:
                raise ReviewStorageError("review_selection_changed")
            yield asset

    @staticmethod
    def _unlink(directory: int, selected: Sequence[UUID]) -> None:
        for identifier in selected:
            os.unlink(identifier.hex, dir_fd=directory)
        if selected:
            os.fsync(directory)

    def _admit_capacity(
        self,
        directory: int,
        existing: Sequence[Asset],
        size: int,
        check_authority: Callable[[], None],
    ) -> None:
        count = len(existing)
        total = sum(row.size for row in existing) + size
        if count < SLOT_LIMIT and total <= BYTE_LIMIT:
            return
        if self.policy().at_capacity:
            with ExitStack() as leases:
                selected = []
                for asset in self._eligible(directory, existing, leases):
                    selected.append(asset.id)
                    total -= asset.size
                    if count - len(selected) < SLOT_LIMIT and total <= BYTE_LIMIT:
                        check_authority()
                        self.admit_space(directory, 0)
                        self._unlink(directory, selected)
                        return
        raise ReviewStorageError("review_capacity")

    @staticmethod
    def admit_space(directory: int, count: int) -> None:
        usage = os.fstatvfs(directory)
        if usage.f_frsize <= 0:
            raise ReviewStorageError("review_storage_unavailable")
        if usage.f_bavail * usage.f_frsize < RESERVE + count:
            raise ReviewStorageError("review_disk_headroom")

    @contextmanager
    def stage(self, directory: int, size: int) -> Iterator[BinaryIO]:
        self.admit_space(directory, HEADER + size)
        try:
            fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=directory)
        except OSError as error:
            raise ReviewStorageError("review_storage_unavailable") from error
        with os.fdopen(fd, "w+b") as stream:
            stream.seek(HEADER)
            yield stream

    def commit(
        self,
        directory: int,
        stream: BinaryIO,
        *,
        issuer: UUID,
        digest: str,
        size: int,
        name: str,
        kind: Kind,
        check_authority: Callable[[], None],
        on_new: Callable[[Asset], None] | None = None,
    ) -> Asset:
        stream.flush()
        stream.seek(HEADER)
        integrity = hashlib.sha256()
        for chunk in iter(lambda: stream.read(65536), b""):
            integrity.update(chunk)
        observed = integrity.hexdigest()
        if observed != digest or os.fstat(stream.fileno()).st_size != HEADER + size:
            raise ReviewStorageError("review_digest_mismatch")
        existing = self.entries(directory)
        for asset in existing:
            if asset.issuer == issuer and asset.sha256 == digest and asset.kind == kind:
                check_authority()
                return asset
        self.admit_space(directory, 0)
        details = validate(stream, HEADER, size, kind)
        asset = Asset(
            id=uuid4(),
            issuer=issuer,
            submitted_at=datetime.now(UTC),
            name=name,
            kind=kind,
            sha256=digest,
            size=size,
            width=details.width,
            height=details.height,
            seconds=details.seconds,
        )
        stream.seek(0)
        stream.write(asset.model_dump_json().encode().ljust(HEADER))
        stream.flush()
        os.fsync(stream.fileno())
        check_authority()
        self._admit_capacity(directory, existing, size, check_authority)
        os.link(
            f"/proc/self/fd/{stream.fileno()}",
            asset.id.hex,
            dst_dir_fd=directory,
            follow_symlinks=True,
        )
        os.fsync(directory)
        if on_new is not None:
            on_new(asset)
        return asset

    def remove(self, expected: dict[UUID, tuple[str, int, int]]) -> None:
        with (
            self.directory() as directory,
            self.locked(directory),
            ExitStack() as leases,
        ):
            if self.pins().intersection(expected):
                raise ReviewStorageError("review_asset_protected")
            for identifier, identity in expected.items():
                asset, file = self.open(directory, identifier, lock=fcntl.LOCK_EX)
                leases.enter_context(file)
                info = os.fstat(file.fileno())
                if (asset.sha256, info.st_dev, info.st_ino) != identity:
                    raise ReviewStorageError("review_selection_changed")
            self._unlink(directory, list(expected))
