"""Administrator-only sample library inventory and stopped-profile selection."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from .protocol import Document, Refusal
from .runtime import Runtime, require_unmounted_tree, sync_dir
from .sample_media import (
    DIGEST,
    Reference,
    SampleMedia,
    read_reference,
    validate_reference,
    write_reference,
)
from .source_provenance import MAX_SOURCE_METADATA

if TYPE_CHECKING:
    from .controller import Controller


def _pack_references(
    controller: Controller,
) -> tuple[dict[str, Reference], list[Reference]]:
    profiles = {}
    protected = []
    for generation, runtime in controller.runtimes.items():
        if runtime.pointer.exists():
            reference = read_reference(runtime.root, runtime.read_pointer())
            if reference is not None:
                profiles[generation] = reference
        directory = runtime.root / "sample-pack-references"
        if directory.is_symlink():
            raise Refusal("invalid_sample_pack_reference")
        for path in directory.glob("*.json"):
            reference = read_reference(runtime.root, path.stem)
            if reference is not None:
                protected.append(reference)
    directories = [controller.omega.root / "snapshots"]
    directories.extend(controller.agents.glob("*/snapshots"))
    for directory in directories:
        if directory.resolve() != directory or not directory.is_dir():
            raise Refusal("sample_pack_reference_inventory_unavailable")
        for path in directory.glob("*.tar.json"):
            if (
                path.is_symlink()
                or not path.is_file()
                or path.stat().st_size > MAX_SOURCE_METADATA + 1024
            ):
                raise Refusal("sample_pack_reference_inventory_unavailable")
            data = json.loads(path.read_bytes())
            if not isinstance(data, dict):
                raise Refusal("sample_pack_reference_inventory_unavailable")
            if "sample_pack" in data:
                protected.append(validate_reference(data["sample_pack"]))
    return profiles, protected


def _engine_has_mount(path: Path) -> bool:
    from .runtime import docker

    containers = docker("ps", "-aq", "--no-trunc").splitlines()
    broker = os.environ.get("HOSTNAME")
    for begin in range(0, len(containers), 64):
        rows = docker(
            "inspect",
            "--format",
            "{{json .Config.Hostname}} {{json .Mounts}}",
            *containers[begin : begin + 64],
        )
        for row in rows.splitlines():
            hostname, index = json.JSONDecoder().raw_decode(row)
            for mount in json.loads(row[index:].strip()) or []:
                source = Path(mount["Source"])
                if (
                    hostname == broker
                    and mount["Type"] == "volume"
                    and mount["Destination"] == "/var/lib/kodi-lab-managed"
                    and source == path.parents[1]
                ):
                    continue
                if source == path or path in source.parents or source in path.parents:
                    return True
    return False


def request(controller: Controller, operation: str, arguments: object) -> Document:
    if not isinstance(arguments, dict):
        raise Refusal("invalid_arguments")
    with controller.omega.exclusive():
        store = controller.sample_media
        if operation == "sample_media_inventory" and not arguments:
            profiles, protected = _pack_references(controller)
            inventory = store.inventory()
            for item in inventory:
                item["references"] = sum(ref.id == item["id"] for ref in protected)
            return {
                "packs": inventory,
                "selections": {
                    generation: ref.model_dump() for generation, ref in profiles.items()
                },
            }
        if (
            controller.owner() not in {None, "admin"}
            or controller.omega.public.session.exists()
        ):
            raise Refusal("sample_pack_managed_owner")
        last = controller.last_operation()
        if last and last["state"] == "pending":
            raise Refusal("managed_recovery_required")
        if operation == "sample_media_select" and set(arguments) == {
            "generation",
            "pack",
            "manifest_sha256",
        }:
            generation = arguments["generation"]
            if not isinstance(generation, str) or generation not in controller.runtimes:
                raise Refusal("managed_generation_unavailable")
            native = controller.runtimes[generation]
            native.require_not_retired()
            native.require_stopped()
            slot = native.read_pointer()
            native.require_volume(slot)
            selected = validate_reference(
                {
                    "id": arguments["pack"],
                    "manifest_sha256": arguments["manifest_sha256"],
                }
            )
            store.require(selected)
            active = read_reference(native.root, slot)
            if active is not None and active != selected:
                raise Refusal("sample_pack_profile_reset_required")
            write_reference(native.root, slot, selected)
            return {"generation": generation, "pack": selected.id, "state": "selected"}
        if operation == "sample_media_remove" and set(arguments) == {
            "pack",
            "manifest_sha256",
        }:
            selected = validate_reference(
                {
                    "id": arguments["pack"],
                    "manifest_sha256": arguments["manifest_sha256"],
                }
            )
            store.require(selected)
            _, protected = _pack_references(controller)
            path = store.root / selected.id
            if any(ref.id == selected.id for ref in protected) or _engine_has_mount(
                store.daemon_root / selected.id
            ):
                raise Refusal("sample_pack_referenced")
            require_unmounted_tree(path)
            retired = path.with_name(".retired-" + uuid4().hex)
            path.rename(retired)
            sync_dir(path.parent)
            shutil.rmtree(retired)
            sync_dir(path.parent)
            return {"pack": selected.id, "state": "removed"}
    raise Refusal("invalid_arguments")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import verified sample packs from stdin in the installed broker"
    )
    parser.add_argument("action", choices=("import",))
    parser.add_argument("sha256")
    args = parser.parse_args()
    try:
        if not re.fullmatch(DIGEST, args.sha256):
            raise Refusal("invalid_sample_pack_digest")
        root = Path("/var/lib/kodi-lab-managed")
        native = Runtime(root)
        with native.exclusive():
            reference = SampleMedia(root).import_pack(sys.stdin.buffer, args.sha256)
        print(reference.model_dump_json())
    except (Refusal, OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(
            1,
            (str(error) if isinstance(error, Refusal) else "sample_pack_import_failed")
            + "\n",
        )


if __name__ == "__main__":
    main()
