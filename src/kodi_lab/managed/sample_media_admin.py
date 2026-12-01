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
from urllib.parse import unquote
from uuid import uuid4

from .protocol import Document, Refusal
from .runtime import Runtime, require_unmounted_tree, sync_dir
from .sample_media import (
    DIGEST,
    GENERATED_ORIGIN,
    MAX_BYTES,
    NATIVE_ROOT,
    RESERVE,
    Reference,
    SampleMedia,
    read_reference,
    seal_pack,
    validate_reference,
    write_reference,
)
from .sample_recipes import RECIPES, Recipe, generate_library, recipe_revision
from .source_provenance import MAX_SOURCE_METADATA

if TYPE_CHECKING:
    from .controller import Controller


def _pack_references(
    controller: Controller,
) -> tuple[dict[str, Reference], list[Reference], dict[str, str]]:
    profiles = {}
    slots = {}
    protected = []
    for generation, runtime in controller.runtimes.items():
        if runtime.pointer.exists():
            slot = runtime.read_pointer()
            slots[generation] = slot
            reference = read_reference(runtime.root, slot)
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
    return profiles, protected, slots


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


def materialize(store: SampleMedia, recipe: Recipe) -> Reference:
    folder = store.root / recipe.pack
    if store.root.is_symlink():
        raise Refusal("invalid_sample_pack_inventory")
    workspace = store.root / ".recipe-staging"
    try:
        if workspace.exists() or workspace.is_symlink():
            require_unmounted_tree(workspace)
            shutil.rmtree(workspace)
        revision = recipe_revision(recipe)
        if folder.exists() or folder.is_symlink():
            manifest, reference = store.get(recipe.pack)
            origin = folder / GENERATED_ORIGIN
            if (
                manifest.source_revision != revision
                or origin.is_symlink()
                or not origin.is_file()
                or origin.stat().st_size != 64
                or origin.read_bytes() != reference.manifest_sha256.encode("ascii")
            ):
                raise Refusal("sample_pack_identity_mismatch")
            return reference
        store.root.mkdir(mode=0o700, exist_ok=True)
        if shutil.disk_usage(store.root).free < RESERVE + 3 * MAX_BYTES:
            raise Refusal("sample_pack_storage_limit")
        workspace.mkdir(mode=0o700)
        try:
            media = workspace / "media"
            archive = workspace / "library.zip"
            generate_library(media, recipe)
            digest = seal_pack(media, recipe.pack, revision, archive)
            with archive.open("rb") as source:
                return store.import_pack(
                    source, digest, generated=(recipe.pack, workspace)
                )
        finally:
            shutil.rmtree(workspace)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise Refusal("sample_pack_generation_failed") from error


def sample_progress(controller: Controller, native: Runtime) -> Document:
    old = controller.runtime
    try:
        controller.runtime = native
        status = controller.status()
    finally:
        controller.runtime = old
    library = status.get("sample_library")
    if not library:
        return {"mounted": False, "population": "none", "artwork": "not_checked"}
    mounted = library["state"] == "mounted" and status["state"] == "ready"
    if not mounted:
        return {
            "mounted": False,
            "population": "not_checked",
            "artwork": "not_checked",
        }
    prefix = f"{NATIVE_ROOT}/{library['pack']}/"
    manifest = controller.sample_media.get(library["pack"])[0]
    if native.rpc("XBMC.GetInfoBooleans", booleans=["Library.IsScanningVideo"]).get(
        "Library.IsScanningVideo"
    ):
        return {"mounted": True, "population": "scanning", "artwork": "not_checked"}
    movies = native.rpc(
        "VideoLibrary.GetMovies",
        properties=["file", "art", "uniqueid"],
        filter={"field": "path", "operator": "startswith", "value": prefix + "Movies/"},
    ).get("movies", [])
    episodes = native.rpc(
        "VideoLibrary.GetEpisodes",
        properties=["file", "art"],
        filter={"field": "path", "operator": "startswith", "value": prefix + "TV/"},
    ).get("episodes", [])
    expected = {
        prefix + item.path for item in manifest.files if item.path.endswith(".mp4")
    }
    observed = {
        item["file"] for item in (*movies, *episodes) if item["file"] in expected
    }
    population = "populated" if observed == expected else "incomplete"
    if population == "populated" and manifest.variant == "online":
        ids = provider_ids(
            movies, {path for path in expected if path.startswith(prefix + "Movies/")}
        )
        show_paths = {
            prefix + "/".join(item.path.split("/", 2)[:2]) + "/"
            for item in manifest.files
            if item.path.startswith("TV/") and item.path.endswith(".mp4")
        }
        if any("{tmdb=" in path for path in show_paths):
            shows = native.rpc(
                "VideoLibrary.GetTVShows",
                properties=["file", "uniqueid"],
                filter={
                    "field": "path",
                    "operator": "startswith",
                    "value": prefix + "TV/",
                },
            ).get("tvshows", [])
            ids &= provider_ids(shows, show_paths)
        if not ids:
            population = "mismatch"
    artwork = "not_checked"
    if population == "populated":
        artwork = (
            "optional"
            if manifest.variant == "offline"
            else representative_artwork(native, movies, episodes, observed)
        )
    return {
        "mounted": True,
        "population": population,
        "observed": len(observed),
        "expected": len(expected),
        "artwork": artwork,
    }


def provider_ids(rows: list[Document], paths: set[str]) -> bool:
    observed = {row["file"].rstrip("/"): row for row in rows}
    for path in paths:
        wanted = re.search(r"\{tmdb=(\d+)\}", path)
        if wanted is None:
            continue
        row = observed.get(path.rstrip("/"), {})
        if str(row.get("uniqueid", {}).get("tmdb", "")) != wanted[1]:
            return False
    return True


def representative_artwork(
    native: Runtime, movies: list[Document], episodes: list[Document], files: set[str]
) -> str:
    movie: Document = next(
        (row["art"] for row in movies if row["file"] in files and row.get("art")), {}
    )
    episode: Document = next(
        (row["art"] for row in episodes if row["file"] in files and row.get("art")), {}
    )
    for selected in (movie.get("poster"), movie.get("fanart"), episode.get("thumb")):
        if not isinstance(selected, str) or not selected:
            return "incomplete"
        url = (
            unquote(selected.removeprefix("image://").rstrip("/"))
            if selected.startswith("image://")
            else selected
        )
        try:
            result = native.rpc(
                "Textures.GetTextures",
                properties=["cachedurl"],
                filter={"field": "url", "operator": "is", "value": url},
            )
        except Refusal:
            return "unconfirmed"
        if not any(row.get("cachedurl") for row in result.get("textures", [])):
            return "not_cached"
    return "representative_cached"


def request(controller: Controller, operation: str, arguments: object) -> Document:
    if not isinstance(arguments, dict):
        raise Refusal("invalid_arguments")
    with controller.omega.exclusive():
        store = controller.sample_media
        if operation == "sample_media_inventory" and not arguments:
            profiles, protected, slots = _pack_references(controller)
            inventory = store.inventory()
            for item in inventory:
                item["references"] = sum(ref.id == item["id"] for ref in protected)
            return {
                "packs": inventory,
                "setup_profiles": slots,
                "selections": {
                    generation: ref.model_dump() for generation, ref in profiles.items()
                },
            }
        if operation == "sample_media_check" and set(arguments) == {"generation"}:
            return sample_progress(controller, runtime_for(controller, arguments))
        if (
            controller.owner() not in {None, "admin"}
            or controller.omega.public.session.exists()
        ):
            raise Refusal("sample_pack_managed_owner")
        last = controller.last_operation()
        if last and last["state"] == "pending":
            raise Refusal("managed_recovery_required")
        setup = operation == "sample_media_setup" and set(arguments) == {
            "generation",
            "pack",
            "profile",
        }
        select = operation == "sample_media_select" and set(arguments) == {
            "generation",
            "pack",
            "manifest_sha256",
            "profile",
        }
        if setup or select:
            native = runtime_for(controller, arguments)
            native.require_not_retired()
            native.require_stopped()
            slot = native.read_pointer()
            if arguments["profile"] != slot:
                raise Refusal("sample_pack_working_profile_changed")
            native.require_volume(slot)
            active = read_reference(native.root, slot)
            if setup:
                pack = arguments["pack"]
                if not isinstance(pack, str):
                    raise Refusal("invalid_arguments")
                if active is not None and active.id != pack:
                    raise Refusal("sample_pack_profile_reset_required")
                if pack == "none":
                    return {"generation": native.generation, "state": "none"}
                if pack not in RECIPES:
                    raise Refusal("invalid_sample_pack_id")
                selected = materialize(store, RECIPES[pack])
            else:
                selected = validate_reference(
                    {
                        "id": arguments["pack"],
                        "manifest_sha256": arguments["manifest_sha256"],
                    }
                )
            store.require(selected)
            if active is not None and active != selected:
                raise Refusal("sample_pack_profile_reset_required")
            write_reference(native.root, slot, selected)
            return {
                "generation": native.generation,
                "pack": selected.id,
                "state": "selected",
            }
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
            _, protected, _ = _pack_references(controller)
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


def runtime_for(controller: Controller, arguments: Document) -> Runtime:
    generation = arguments["generation"]
    if not isinstance(generation, str) or generation not in controller.runtimes:
        raise Refusal("managed_generation_unavailable")
    return controller.runtimes[generation]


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
