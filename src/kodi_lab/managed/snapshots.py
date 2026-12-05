"""Named stopped-profile archives using one file per snapshot."""

from __future__ import annotations

import builtins
import hashlib
import io
import json
import os
import re
import sqlite3
import tarfile
from pathlib import Path, PurePosixPath
from typing import Annotated, Protocol
from uuid import uuid4
from xml.etree import ElementTree as ET

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kodi_lab.storage.inventory_snapshot import read_file

from .protocol import Checkpoint, Document
from .runtime import BRIDGE, ProfileStage, Refusal, atomic, sync_dir
from .sample_media import (
    Reference,
    SampleMedia,
    read_reference,
    validate_reference,
    write_reference,
)
from .source_provenance import (
    MAX_SOURCE_METADATA,
    ProfileSources,
    read_sources,
    validate_sources,
    write_sources,
)

MAX_PROFILE = 256 * 1024**2
MAX_FILES = 18000
DEFAULT_SNAPSHOT_CAPACITY = 32
MAX_SNAPSHOT_CAPACITY = 64
SNAPSHOT_ERRORS = {
    "unsafe_snapshot_source": (
        "This profile contains content that cannot be saved in a snapshot, "
        "such as an installed repository add-on. Use a compatible clean "
        "checkpoint or a clean profile for your next snapshot."
    ),
    "snapshot_name_exists": "Choose a different snapshot name.",
    "snapshot_quota_exhausted": (
        "Your snapshot scope is full. Review your snapshots and explicitly delete "
        "one you no longer need before saving."
    ),
}


class SnapshotQuotas(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    administrator: Annotated[int, Field(ge=1, le=MAX_SNAPSHOT_CAPACITY)]
    agent_default: Annotated[int, Field(ge=1, le=MAX_SNAPSHOT_CAPACITY)]

    @classmethod
    def read(cls, path: Path) -> SnapshotQuotas:
        try:
            return cls.model_validate_json(read_file(path, 128))
        except FileNotFoundError:
            return cls(
                administrator=DEFAULT_SNAPSHOT_CAPACITY,
                agent_default=DEFAULT_SNAPSHOT_CAPACITY,
            )
        except (OSError, ValueError):
            raise Refusal("snapshot_quotas_unavailable") from None

    @classmethod
    def from_arguments(cls, administrator: str, agent_default: str) -> SnapshotQuotas:
        if all(
            re.fullmatch(r"[0-9]{1,2}", value)
            for value in (administrator, agent_default)
        ):
            try:
                return cls(
                    administrator=int(administrator), agent_default=int(agent_default)
                )
            except ValidationError:
                pass
        raise Refusal("invalid_snapshot_quotas")


def snapshot_capacity(used: int, capacity: int) -> Document:
    return {"used": used, "capacity": capacity, "remaining": max(0, capacity - used)}


def name_ok(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9 _.-]{0,63}", value
    ):
        raise Refusal("invalid_snapshot_name")
    return value


def excluded(name: PurePosixPath) -> bool:
    parts = name.parts
    return (
        parts[:1] == ("temp",)
        or parts[:3] == ("userdata", "addon_data", BRIDGE)
        or (
            len(parts) == 2
            and parts[0] == "userdata"
            and re.fullmatch(r"\.stage-[0-9a-f]{32}", parts[1]) is not None
        )
    )


def protected(name: PurePosixPath) -> bool:
    parts = name.parts
    return (
        len(parts) > 1
        and parts[0] == "addons"
        and (parts[1] == BRIDGE or parts[1].startswith("repository."))
    )


def archive_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_profile(path: Path) -> None:
    for folder in path.glob("userdata/**/Database"):
        for file in folder.glob("*.db"):
            if not file.is_file() or file.is_symlink():
                raise Refusal("unsafe_database")
            with sqlite3.connect(file.as_uri() + "?mode=ro", uri=True) as db:
                if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise Refusal("snapshot_database_integrity")


class ProfileVolumes(Protocol):
    root: Path

    @property
    def image(self) -> str: ...

    def require_stopped(self, *, allow_exited: bool = False) -> None: ...
    def capacity(self) -> str: ...
    def stage(self, clean: bool) -> ProfileStage: ...
    def profile(self, slot: str | None = None) -> Path: ...
    def exchange(
        self, staged: ProfileStage, *, replace_exited: bool = False
    ) -> None: ...
    def read_pointer(self) -> str: ...
    def retire_staged(self, slot: str, inode: int, allocation: str) -> None: ...


class Snapshots:
    def __init__(
        self,
        runtime: ProfileVolumes,
        checkpoint: Checkpoint | None = None,
        *,
        directory: Path | None = None,
        sample_media: SampleMedia | None = None,
    ) -> None:
        self.runtime = runtime
        self.sample_media = sample_media
        self.checkpoint = checkpoint or (lambda _event, **_data: None)
        self.root = directory if directory is not None else runtime.root / "snapshots"

    def path(self, name: str) -> Path:
        return self.root / (name_ok(name) + ".tar.gz")

    def list(self) -> list[Document]:
        return [
            {"name": path.name.removesuffix(".tar.gz"), "bytes": path.stat().st_size}
            for path in sorted(self.root.glob("*.tar.gz"))
            if path.is_file()
            and not path.is_symlink()
            and path.with_suffix(".json").is_file()
        ]

    def listing(
        self,
        include_capacity: str = "false",
        *,
        capacity: int = DEFAULT_SNAPSHOT_CAPACITY,
    ) -> builtins.list[Document] | Document:
        snapshots = self.list()
        if include_capacity == "false":
            return snapshots
        return {
            "snapshots": snapshots,
            "snapshot_capacity": snapshot_capacity(len(snapshots), capacity),
        }

    def save(self, name: str, *, capacity: int = DEFAULT_SNAPSHOT_CAPACITY) -> Document:
        self.runtime.require_stopped()
        path = self.path(name)
        if path.exists() or path.is_symlink():
            raise Refusal("snapshot_name_exists")
        if len(self.list()) >= capacity:
            raise Refusal("snapshot_quota_exhausted")
        self.runtime.capacity()
        source = self.runtime.profile()
        addons = source / "addons"
        # Refuse protected add-ons before opening an archive or recording a
        # staging operation. The archive walk still validates every entry.
        if (
            addons.is_dir()
            and not addons.is_symlink()
            and any(
                protected(PurePosixPath("addons", entry.name))
                for entry in addons.iterdir()
            )
        ):
            raise Refusal("unsafe_snapshot_source")
        slot = self.runtime.read_pointer()
        sources = read_sources(self.runtime.root, slot)
        sample = read_reference(self.runtime.root, slot)
        if sample is not None:
            self.require_sample(sample)
        staging = self.root / (".stage-" + uuid4().hex)
        self.checkpoint("snapshot_staging", snapshot=name, archive=staging.name)
        total = count = 0
        try:
            with tarfile.open(staging, "x:gz", compresslevel=3) as tar:
                staging.chmod(0o600)
                for file in sorted(source.rglob("*")):
                    rel = file.relative_to(source)
                    if excluded(PurePosixPath(rel.as_posix())):
                        continue
                    if (
                        file.is_symlink()
                        or protected(PurePosixPath(rel.as_posix()))
                        or not (file.is_dir() or file.is_file())
                    ):
                        raise Refusal("unsafe_snapshot_source")
                    info = tar.gettarinfo(file, arcname=rel.as_posix())
                    count += 1
                    total += info.size
                    if (
                        count > MAX_FILES
                        or total > MAX_PROFILE
                        or not (info.isdir() or info.isreg())
                    ):
                        raise Refusal("snapshot_limit_or_links")
                    if info.isreg():
                        with file.open("rb") as stream:
                            if rel.as_posix() == "userdata/guisettings.xml":
                                if info.size > 1024 * 1024:
                                    raise Refusal("skin_settings_path_invalid")
                                clean = stream.read()
                                parser = ET.XMLParser(
                                    target=ET.TreeBuilder(
                                        insert_comments=True, insert_pis=True
                                    )
                                )
                                settings = ET.fromstring(clean, parser=parser)
                                credentials = settings.findall(
                                    "setting[@id='services.webserverpassword']"
                                )
                                for entry in credentials:
                                    settings.remove(entry)
                                if credentials:
                                    clean = ET.tostring(settings, encoding="utf-8")
                                info.size = len(clean)
                                tar.addfile(info, io.BytesIO(clean))
                            else:
                                tar.addfile(info, stream)
                    else:
                        tar.addfile(info)
            digest = archive_digest(staging)
            with staging.open("rb") as stream:
                os.fsync(stream.fileno())
            self.checkpoint("snapshot_before_publish")
            staging.replace(path)
            sync_dir(path.parent)
            atomic(
                path.with_suffix(".json"),
                json.dumps(
                    {
                        "image": self.runtime.image,
                        "sha256": digest,
                        **({"sources": sources} if sources else {}),
                        **({"sample_pack": sample.model_dump()} if sample else {}),
                    },
                    separators=(",", ":"),
                ).encode(),
            )
        finally:
            staging.unlink(missing_ok=True)
        return {
            "name": name,
            "bytes": path.stat().st_size,
            "entries": count,
            "sha256": digest,
        }

    def load(self, name: str) -> Document:
        self.runtime.require_stopped(allow_exited=True)
        path = self.path(name)
        if path.is_symlink() or not path.is_file():
            raise Refusal("snapshot_not_found")
        sources, sample = self.read_metadata(path)
        if sample is not None:
            self.require_sample(sample)
        staged = self.runtime.stage(clean=False)
        slot = staged.slot
        stage = self.runtime.profile(slot)
        seen: set[PurePosixPath] = set()
        size = 0
        try:
            with tarfile.open(path, "r|gz") as tar:
                for item in tar:
                    posix = PurePosixPath(item.name)
                    size += item.size
                    if (
                        posix.is_absolute()
                        or str(posix) != item.name
                        or ".." in posix.parts
                        or not posix.parts
                        or len(item.name) > 240
                        or posix in seen
                        or not (item.isdir() or item.isreg())
                        or excluded(posix)
                        or protected(posix)
                        or size > MAX_PROFILE
                        or len(seen) >= MAX_FILES
                    ):
                        raise Refusal("unsafe_snapshot_archive")
                    seen.add(posix)
                    tar.extract(item, stage, filter="data")
            if not (stage / "userdata/guisettings.xml").is_file():
                raise Refusal("snapshot_missing_profile")
            settings = ET.parse(stage / "userdata/guisettings.xml")
            if settings.getroot().tag != "settings" or settings.findall(
                "setting[@id='services.webserverpassword']"
            ):
                raise Refusal("snapshot_profile_settings_invalid")
            validate_profile(stage)
            write_sources(self.runtime.root, slot, sources)
            if sample is not None:
                write_reference(self.runtime.root, slot, sample)
            self.runtime.exchange(staged, replace_exited=True)
        except Exception:
            if self.runtime.read_pointer() != slot:
                self.runtime.retire_staged(slot, staged.inode, staged.allocation)
            raise
        return {"name": name, "state": "restored", "entries": len(seen)}

    def discard_incomplete(self, record: Document) -> None:
        path = self.path(record["snapshot"])
        stage = record["archive"]
        if not re.fullmatch(r"\.stage-[0-9a-f]{32}", stage):
            raise Refusal("snapshot_stage_identity")
        (self.root / stage).unlink(missing_ok=True)
        meta = path.with_suffix(".json")
        if not meta.exists():
            path.unlink(missing_ok=True)
        else:
            self.read_metadata(path)
        sync_dir(self.root)

    def require_sample(self, reference: Reference) -> None:
        if self.sample_media is None:
            raise Refusal("sample_pack_unavailable")
        self.sample_media.require(reference)

    def read_metadata(self, path: Path) -> tuple[ProfileSources, Reference | None]:
        meta = path.with_suffix(".json")
        if (
            not meta.is_file()
            or meta.is_symlink()
            or meta.stat().st_size > MAX_SOURCE_METADATA + 1024
        ):
            raise Refusal("snapshot_metadata_invalid")
        try:
            value = json.loads(meta.read_bytes())
        except (ValueError, UnicodeError) as error:
            raise Refusal("snapshot_metadata_invalid") from error
        if (
            not isinstance(value, dict)
            or set(value) - {"image", "sha256", "sources", "sample_pack"}
            or value.get("image") != self.runtime.image
            or value.get("sha256") != archive_digest(path)
        ):
            raise Refusal("snapshot_identity_mismatch")
        pack = (
            validate_reference(value["sample_pack"]) if "sample_pack" in value else None
        )
        return validate_sources(value.get("sources", {})), pack

    def delete(self, name: str) -> Document:
        path = self.path(name)
        if not path.is_file() or path.is_symlink():
            raise Refusal("snapshot_not_found")
        path.unlink()
        path.with_suffix(".json").unlink(missing_ok=True)
        return {"name": name, "state": "deleted"}
