#!/usr/bin/env python3
"""Seal an existing synthetic sample directory for an administrator to import."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from kodi_lab.managed.sample_media import MANIFEST, Manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("pack_id")
    parser.add_argument("source_revision")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    assets = []
    for section in ("Movies", "TV"):
        directory = root / section
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Expected local Movies and TV directories")
        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ValueError(
                    "Sample pack entries must be regular files or directories"
                )
            if path.is_dir():
                continue
            with path.open("rb") as stream:
                sha = hashlib.file_digest(stream, "sha256").hexdigest()
            assets.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "bytes": path.stat().st_size,
                    "sha256": sha,
                }
            )
    manifest = Manifest.model_validate(
        {
            "schema_version": 1,
            "id": args.pack_id,
            "source_revision": args.source_revision,
            "variant": "offline" if args.pack_id.endswith("-offline") else "online",
            "files": assets,
        }
    )
    if args.output.resolve().is_relative_to(root):
        raise ValueError("Write the package outside the original sample media tree")
    try:
        archive = ZipFile(args.output, "x", compression=ZIP_STORED)
    except FileExistsError:
        raise
    try:
        with archive:
            archive.writestr(
                MANIFEST, manifest.model_dump_json(), compress_type=ZIP_DEFLATED
            )
            for row in manifest.files:
                archive.write(root / row.path, row.path)
    except BaseException:
        args.output.unlink(missing_ok=True)
        raise
    with args.output.open("rb") as stream:
        print(hashlib.file_digest(stream, "sha256").hexdigest())


if __name__ == "__main__":
    main()
