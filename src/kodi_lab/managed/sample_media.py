"""Local, versioned sample media verified before it enters a managed asset store."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Annotated, BinaryIO, Literal
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .protocol import Document, Refusal
from .sample_recipes import RECIPES, Recipe, generate_library, recipe_revision

MANIFEST = "sample-pack.json"
GENERATED_ORIGIN = ".built-in-recipe"
STORE_NAME = "sample-media"
NATIVE_ROOT = "/kodi-lab-media"
MAX_BYTES = 512 * 1024**2
RESERVE = 2 * 1024**3
MAX_FILES = 2500
MAX_PACKS = 16
MANIFEST_BYTES = 1024**2
PACK_ID = r"(?:small|medium|large)-[1-9][0-9]{0,3}(?:-offline)?"
DIGEST = r"[0-9a-f]{64}"
OPERATIONS = {
    "sample_media_inventory",
    "sample_media_select",
    "sample_media_remove",
    "sample_media_setup",
    "sample_media_check",
}


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    id: Annotated[str, Field(pattern=f"^{PACK_ID}$")]
    manifest_sha256: Annotated[str, Field(pattern=f"^{DIGEST}$")]


class Asset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    path: Annotated[str, Field(max_length=235)]
    bytes: Annotated[int, Field(ge=1, le=32 * 1024**2)]
    sha256: Annotated[str, Field(pattern=f"^{DIGEST}$")]

    @model_validator(mode="after")
    def valid_path(self) -> Asset:
        path = PurePosixPath(self.path)
        parts = path.parts
        if (
            not parts
            or path.as_posix() != self.path
            or any(
                not part
                or part.startswith((".", " "))
                or part.endswith(" ")
                or any(
                    ord(char) < 32 or ord(char) == 127 or char in '\\:,*?<>|"'
                    for char in part
                )
                for part in parts
            )
        ):
            raise ValueError("unsupported sample asset path")
        if not (
            (parts[0] == "Movies" and len(parts) == 3)
            or (parts[0] == "TV" and len(parts) in {3, 4})
        ):
            raise ValueError("expected a movie or television sample path")
        if path.suffix not in {".mp4", ".nfo"} or (
            parts[0] == "TV" and len(parts) == 3 and parts[-1] != "tvshow.nfo"
        ):
            raise ValueError("unsupported sample asset type")
        if path.suffix == ".nfo" and self.bytes > 64 * 1024:
            raise ValueError("sample NFO exceeds size limit")
        return self


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]
    id: Annotated[str, Field(pattern=f"^{PACK_ID}$")]
    variant: Literal["online", "offline"]
    source_revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    files: Annotated[list[Asset], Field(min_length=2, max_length=MAX_FILES)]

    @model_validator(mode="after")
    def complete_inventory(self) -> Manifest:
        names = {item.path for item in self.files}
        if len(names) != len(self.files) or len(
            {name.casefold() for name in names}
        ) != len(names):
            raise ValueError("duplicate sample asset path")
        movies = {
            name
            for name in names
            if name.startswith("Movies/") and name.endswith(".mp4")
        }
        shows = {
            name for name in names if name.startswith("TV/") and name.endswith(".mp4")
        }
        nfos = {name for name in names if name.endswith(".nfo")}
        if (
            not movies
            or not shows
            or sum(item.bytes for item in self.files) > MAX_BYTES
        ):
            raise ValueError(
                "sample asset inventory outside its size or content bounds"
            )
        if self.variant == "offline":
            expected = {name.removesuffix(".mp4") + ".nfo" for name in movies | shows}
            expected.update(
                "/".join(name.split("/")[:2]) + "/tvshow.nfo" for name in shows
            )
            if not self.id.endswith("-offline") or nfos != expected:
                raise ValueError("offline pack sidecars differ from media inventory")
        elif nfos or self.id.endswith("-offline"):
            raise ValueError("online pack cannot contain offline metadata")
        return self

    def reference(self, data: bytes) -> Reference:
        return Reference(id=self.id, manifest_sha256=hashlib.sha256(data).hexdigest())


def parse_manifest(data: bytes) -> Manifest:
    try:
        if len(data) <= MANIFEST_BYTES:
            return Manifest.model_validate_json(data)
    except ValidationError:
        pass
    raise Refusal("invalid_sample_pack_manifest")


def _local_manifest(
    root: Path, pack: str, revision: str, *, built_in: bool = False
) -> Manifest:
    assets = []
    digests: dict[tuple[int, int], str] = {}
    for section in ("Movies", "TV"):
        directory = root / section
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Expected local Movies and TV directories")
        for path in sorted(directory.rglob("*")):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError(
                    "Sample pack entries must be regular files or directories"
                )
            if path.is_dir():
                continue
            with path.open("rb") as stream:
                info = os.fstat(stream.fileno())
                identity = (info.st_dev, info.st_ino)
                sha = digests.get(identity)
                if sha is None:
                    sha = hashlib.file_digest(stream, "sha256").hexdigest()
                    if built_in:
                        # The private generator links every video to one clip.
                        os.fchmod(stream.fileno(), 0o444)
                        os.fsync(stream.fileno())
                        digests[identity] = sha
                if built_in and path.suffix == ".nfo":
                    _check_nfo(path)
            assets.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "bytes": info.st_size,
                    "sha256": sha,
                }
            )
    return Manifest.model_validate(
        {
            "schema_version": 1,
            "id": pack,
            "source_revision": revision,
            "variant": "offline" if pack.endswith("-offline") else "online",
            "files": assets,
        }
    )


def _check_nfo(path: Path) -> None:
    data = path.read_bytes().replace(b"\x00", b"")
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", data, re.I):
        raise Refusal("invalid_sample_pack_nfo")


def seal_pack(root: Path, pack: str, revision: str, output: Path) -> str:
    """Seal a local media layout using the same manifest accepted by import."""
    manifest = _local_manifest(root, pack, revision)
    if output.resolve().is_relative_to(root):
        raise ValueError("Write the package outside the original sample media tree")
    archive = ZipFile(output, "x", compression=ZIP_STORED)
    try:
        with archive:
            archive.writestr(
                MANIFEST, manifest.model_dump_json(), compress_type=ZIP_DEFLATED
            )
            for row in manifest.files:
                archive.write(root / row.path, row.path)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    with output.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read_document(path: Path, limit: int) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise Refusal("invalid_sample_pack_inventory")
    return path.read_bytes()


class SampleMedia:
    def __init__(self, root: Path, daemon_root: Path | None = None) -> None:
        self.root = root / STORE_NAME
        self.daemon_root = (daemon_root or root) / STORE_NAME

    def get(self, name: str) -> tuple[Manifest, Reference]:
        if not re.fullmatch(PACK_ID, name):
            raise Refusal("invalid_sample_pack_id")
        folder = self.root / name
        if self.root.is_symlink() or folder.is_symlink() or not folder.is_dir():
            raise Refusal("sample_pack_unavailable")
        data = _read_document(folder / MANIFEST, MANIFEST_BYTES)
        manifest = parse_manifest(data)
        if manifest.id != name:
            raise Refusal("sample_pack_identity_mismatch")
        return manifest, manifest.reference(data)

    def require(self, reference: Reference) -> Manifest:
        manifest, current = self.get(reference.id)
        if current != reference:
            raise Refusal("sample_pack_identity_mismatch")
        return manifest

    def inventory(self) -> list[Document]:
        if not self.root.exists() and not self.root.is_symlink():
            return []
        if self.root.is_symlink() or not self.root.is_dir():
            raise Refusal("invalid_sample_pack_inventory")
        folders = sorted(
            path for path in self.root.iterdir() if re.fullmatch(PACK_ID, path.name)
        )
        if len(folders) > MAX_PACKS:
            raise Refusal("sample_pack_capacity")
        result = []
        for folder in folders:
            manifest, reference = self.get(folder.name)
            result.append(
                {
                    **reference.model_dump(),
                    "variant": manifest.variant,
                    "source_revision": manifest.source_revision,
                    "movies": sum(
                        row.path.startswith("Movies/") and row.path.endswith(".mp4")
                        for row in manifest.files
                    ),
                    "episodes": sum(
                        row.path.startswith("TV/") and row.path.endswith(".mp4")
                        for row in manifest.files
                    ),
                    "bytes": sum(row.bytes for row in manifest.files),
                    "native_path": f"{NATIVE_ROOT}/{manifest.id}",
                }
            )
        return result

    def materialize(self, recipe: Recipe) -> Reference:
        """Atomically publish a locally generated built-in pack."""
        from .runtime import require_unmounted_tree, sync_dir

        if self.root.is_symlink():
            raise Refusal("invalid_sample_pack_inventory")
        workspace = self.root / ".recipe-staging"
        destination = self.root / recipe.pack
        try:
            if workspace.exists() or workspace.is_symlink():
                require_unmounted_tree(workspace)
                shutil.rmtree(workspace)
            revision = recipe_revision(recipe)
            if destination.exists() or destination.is_symlink():
                manifest, reference = self.get(recipe.pack)
                origin = destination / GENERATED_ORIGIN
                if (
                    manifest.source_revision != revision
                    or origin.is_symlink()
                    or not origin.is_file()
                    or origin.stat().st_size != 64
                    or origin.read_bytes() != reference.manifest_sha256.encode("ascii")
                ):
                    raise Refusal("sample_pack_identity_mismatch")
                return reference

            self.root.mkdir(mode=0o700, exist_ok=True)
            if len(self.inventory()) >= MAX_PACKS:
                raise Refusal("sample_pack_capacity")
            if shutil.disk_usage(self.root).free < RESERVE + MAX_BYTES:
                raise Refusal("sample_pack_storage_limit")

            workspace.mkdir(mode=0o700)
            try:
                tree = workspace / "media"
                generate_library(tree, recipe)
                manifest = _local_manifest(tree, recipe.pack, revision, built_in=True)
                data = manifest.model_dump_json().encode()
                if len(data) > MANIFEST_BYTES:
                    raise Refusal("invalid_sample_pack_manifest")
                reference = manifest.reference(data)
                for name, payload in (
                    (MANIFEST, data),
                    (GENERATED_ORIGIN, reference.manifest_sha256.encode("ascii")),
                ):
                    with (tree / name).open("xb") as output:
                        output.write(payload)
                        output.flush()
                        os.fchmod(output.fileno(), 0o444)
                        os.fsync(output.fileno())
                for directory in sorted(
                    (p for p in tree.rglob("*") if p.is_dir()), reverse=True
                ):
                    directory.chmod(0o755)
                    sync_dir(directory)
                tree.chmod(0o755)
                sync_dir(tree)
                tree.rename(destination)
                sync_dir(self.root)
                return reference
            finally:
                shutil.rmtree(workspace)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise Refusal("sample_pack_generation_failed") from error

    def import_pack(
        self,
        archive: BinaryIO,
        expected_sha256: str,
    ) -> Reference:
        from .runtime import sync_dir

        if not re.fullmatch(DIGEST, expected_sha256):
            raise Refusal("invalid_sample_pack_digest")
        if self.root.is_symlink():
            raise Refusal("invalid_sample_pack_inventory")
        self.root.mkdir(mode=0o700, exist_ok=True)
        if shutil.disk_usage(self.root).free < RESERVE + 2 * MAX_BYTES:
            raise Refusal("sample_pack_storage_limit")
        with tempfile.TemporaryFile(dir=self.root) as staged:
            sha = hashlib.sha256()
            count = 0
            for block in iter(lambda: archive.read(1024 * 1024), b""):
                count += len(block)
                if count > MAX_BYTES + 4 * MANIFEST_BYTES:
                    raise Refusal("sample_pack_archive_limit")
                sha.update(block)
                staged.write(block)
            if sha.hexdigest() != expected_sha256:
                raise Refusal("sample_pack_digest_mismatch")
            staged.seek(0)
            try:
                with ZipFile(staged) as package:
                    members = package.infolist()
                    files = {item.filename: item for item in members}
                    if (
                        len(files) != len(members)
                        or not 2 <= len(files) <= MAX_FILES + 1
                        or MANIFEST not in files
                        or files[MANIFEST].file_size > MANIFEST_BYTES
                    ):
                        raise Refusal("invalid_sample_pack_archive")
                    data = package.read(files[MANIFEST])
                    manifest = parse_manifest(data)
                    if manifest.id in RECIPES:
                        raise Refusal("sample_pack_reserved_recipe")
                    if set(files) != {MANIFEST, *(row.path for row in manifest.files)}:
                        raise Refusal("sample_pack_archive_inventory_mismatch")
                    reference = manifest.reference(data)
                    destination = self.root / manifest.id
                    if destination.exists() or destination.is_symlink():
                        self.require(reference)
                        for row in manifest.files:
                            path = destination / row.path
                            if (
                                path.resolve() != path
                                or not path.is_file()
                                or path.stat().st_size != row.bytes
                            ):
                                raise Refusal("sample_pack_installed_media_changed")
                            with path.open("rb") as stream:
                                if (
                                    hashlib.file_digest(stream, "sha256").hexdigest()
                                    != row.sha256
                                ):
                                    raise Refusal("sample_pack_installed_media_changed")
                        return reference
                    if len(self.inventory()) >= MAX_PACKS:
                        raise Refusal("sample_pack_capacity")
                    with tempfile.TemporaryDirectory(
                        prefix=".stage-", dir=self.root
                    ) as scratch:
                        tree = Path(scratch) / "media"
                        tree.mkdir(mode=0o755)
                        self._extract(package, manifest, files, tree)
                        manifest_path = tree / MANIFEST
                        with manifest_path.open("xb") as output:
                            output.write(data)
                            output.flush()
                            os.fsync(output.fileno())
                        manifest_path.chmod(0o444)
                        for directory in sorted(
                            (p for p in tree.rglob("*") if p.is_dir()), reverse=True
                        ):
                            sync_dir(directory)
                        sync_dir(tree)
                        tree.rename(destination)
                        sync_dir(self.root)
                    return reference
            except (
                BadZipFile,
                KeyError,
                NotImplementedError,
                RuntimeError,
                ValueError,
            ) as error:
                raise Refusal("invalid_sample_pack_archive") from error

    @staticmethod
    def _extract(
        package: ZipFile, manifest: Manifest, files: dict[str, ZipInfo], tree: Path
    ) -> None:
        for row in manifest.files:
            item = files[row.path]
            kind = stat.S_IFMT(item.external_attr >> 16)
            if (
                item.file_size != row.bytes
                or item.is_dir()
                or kind not in {0, stat.S_IFREG}
                or item.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
                or item.flag_bits & 1
            ):
                raise Refusal("invalid_sample_pack_member")
            path = tree / row.path
            path.parent.mkdir(parents=True, mode=0o755, exist_ok=True)
            sha = hashlib.sha256()
            count = 0
            with package.open(item) as source, path.open("xb") as output:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    count += len(block)
                    if count > row.bytes:
                        raise Refusal("sample_pack_member_digest_mismatch")
                    sha.update(block)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
            path.chmod(0o444)
            if count != row.bytes or sha.hexdigest() != row.sha256:
                raise Refusal("sample_pack_member_digest_mismatch")
            if path.suffix == ".nfo":
                _check_nfo(path)


def reference_file(root: Path, slot: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", slot):
        raise Refusal("profile_identity")
    return root / "sample-pack-references" / (slot + ".json")


def validate_reference(value: object) -> Reference:
    try:
        return Reference.model_validate(value)
    except ValidationError as error:
        raise Refusal("invalid_sample_pack_reference") from error


def read_reference(root: Path, slot: str) -> Reference | None:
    directory = root / "sample-pack-references"
    if not directory.exists() and not directory.is_symlink():
        return None
    path = reference_file(root, slot)
    if not path.exists() and not path.is_symlink():
        return None
    if path.parent.is_symlink():
        raise Refusal("invalid_sample_pack_reference")
    return validate_reference(json.loads(_read_document(path, 512)))


def write_reference(root: Path, slot: str, reference: Reference) -> None:
    from .runtime import atomic

    path = reference_file(root, slot)
    if path.parent.is_symlink():
        raise Refusal("invalid_sample_pack_reference")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    atomic(path, reference.model_dump_json().encode())


def ensure_native_sources(profile: Path, name: str) -> None:
    from .runtime import atomic

    userdata = profile / "userdata"
    path = userdata / "sources.xml"
    if userdata.is_symlink() or not userdata.is_dir():
        raise Refusal("sample_pack_sources_unavailable")
    if path.exists() or path.is_symlink():
        data = _read_document(path, MANIFEST_BYTES)
        if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", data.replace(b"\x00", b""), re.I):
            raise Refusal("sample_pack_sources_invalid")
        try:
            root = ET.fromstring(
                data,
                parser=ET.XMLParser(
                    target=ET.TreeBuilder(insert_comments=True, insert_pis=True)
                ),
            )
        except ET.ParseError as error:
            raise Refusal("sample_pack_sources_invalid") from error
        if root.tag != "sources" or len(root.findall("video")) > 1:
            raise Refusal("sample_pack_sources_invalid")
    else:
        root = ET.Element("sources")
    video = root.find("video")
    if video is None:
        video = ET.SubElement(root, "video")
    changed = False
    for category in ("Movies", "TV"):
        native = f"{NATIVE_ROOT}/{name}/{category}/"
        label = f"Kodi Lab {name} {category}"
        sources = [
            node
            for node in video.findall("source")
            if node.findtext("name") == label
            or any(
                (value.text or "").rstrip("/") == native.rstrip("/")
                for value in node.findall("path")
            )
        ]
        if sources:
            if len(sources) != 1 or [
                (node.text or "").rstrip("/") for node in sources[0].findall("path")
            ] != [native.rstrip("/")]:
                raise Refusal("sample_pack_source_conflict")
            continue
        source = ET.SubElement(video, "source")
        ET.SubElement(source, "name").text = label
        ET.SubElement(source, "path", pathversion="1").text = native
        ET.SubElement(source, "allowsharing").text = "false"
        changed = True
    if changed:
        # Kodi and broker share the managed profile UID in the packaged runtime.
        atomic(
            path, ET.tostring(root, encoding="utf-8", xml_declaration=True), mode=0o644
        )
