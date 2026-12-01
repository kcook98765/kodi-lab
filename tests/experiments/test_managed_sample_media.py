from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from kodi_lab.managed import sample_media_admin, sample_recipes
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.protocol import Refusal
from kodi_lab.managed.sample_media import (
    GENERATED_ORIGIN,
    MANIFEST,
    Manifest,
    Reference,
    SampleMedia,
    ensure_native_sources,
    read_reference,
    seal_pack,
    write_reference,
)


def packed(name: str, *, changed: bool = False) -> bytes:
    files = {
        "Movies/Example (2000)/Example (2000).mp4": b"new" if changed else b"movie",
        "TV/Demo (2000)/Season 01/Demo S01E01.mp4": b"episode",
    }
    variant = "offline" if name.endswith("-offline") else "online"
    if variant == "offline":
        files.update(
            {
                "Movies/Example (2000)/Example (2000).nfo": b"<movie/>",
                "TV/Demo (2000)/Season 01/Demo S01E01.nfo": b"<episodedetails/>",
                "TV/Demo (2000)/tvshow.nfo": b"<tvshow/>",
            }
        )
    manifest = Manifest.model_validate(
        {
            "schema_version": 1,
            "id": name,
            "variant": variant,
            "source_revision": "a" * 40,
            "files": [
                {
                    "path": path,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                for path, data in files.items()
            ],
        }
    )
    archive = BytesIO()
    with ZipFile(archive, "w") as package:
        package.writestr(MANIFEST, manifest.model_dump_json())
        for path, data in files.items():
            package.writestr(path, data)
    return archive.getvalue()


def install(store: SampleMedia, name: str, *, changed: bool = False) -> Reference:
    data = packed(name, changed=changed)
    return store.import_pack(BytesIO(data), hashlib.sha256(data).hexdigest())


def test_managed_pack_requires_outer_and_member_identity(tmp_path: Path) -> None:
    store = SampleMedia(tmp_path)
    archive = packed("small-1")
    with pytest.raises(Refusal, match="sample_pack_digest_mismatch"):
        store.import_pack(BytesIO(archive), "0" * 64)
    with ZipFile(BytesIO(archive)) as original:
        changed = BytesIO()
        with ZipFile(changed, "w") as output:
            for name in original.namelist():
                data = original.read(name)
                output.writestr(name, b"other" if data == b"movie" else data)
    changed.seek(0)
    with pytest.raises(Refusal, match="sample_pack_member_digest_mismatch"):
        store.import_pack(changed, hashlib.sha256(changed.getvalue()).hexdigest())
    assert store.inventory() == []

    reference = install(store, "small-1")
    assert install(store, "small-1") == reference
    with pytest.raises(Refusal, match="sample_pack_identity_mismatch"):
        install(store, "small-1", changed=True)
    (movie,) = (store.root / "small-1").rglob("Movies/*/*.mp4")
    movie.chmod(0o644)
    movie.write_bytes(b"drift")
    with pytest.raises(Refusal, match="sample_pack_installed_media_changed"):
        install(store, "small-1")
    assert install(store, "small-1-offline").id == "small-1-offline"
    assert [(item["movies"], item["episodes"]) for item in store.inventory()] == [
        (1, 1),
        (1, 1),
    ]


def test_sources_keep_unrelated_library_entries_and_reuse_paths(tmp_path: Path) -> None:
    userdata = tmp_path / "userdata"
    userdata.mkdir()
    sources = userdata / "sources.xml"
    sources.write_text(
        "<sources><video><source><name>Personal</name><path>/personal/</path>"
        "</source></video><music><source><name>Music</name></source></music></sources>"
    )
    ensure_native_sources(tmp_path, "small-1-offline")
    root = ET.parse(sources).getroot()
    assert [value.text for value in root.findall("video/source/path")] == [
        "/personal/",
        "/kodi-lab-media/small-1-offline/Movies/",
        "/kodi-lab-media/small-1-offline/TV/",
    ]
    assert root.findtext("music/source/name") == "Music"
    expected = sources.read_bytes()
    ensure_native_sources(tmp_path, "small-1-offline")
    assert sources.read_bytes() == expected


def test_admin_removal_preserves_working_and_snapshot_references(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = Controller(tmp_path)
    store = controller.sample_media
    selected = install(store, "small-1")
    slot = "a" * 32
    controller.omega.pointer.write_text(slot)
    write_reference(controller.omega.root, slot, selected)
    assert read_reference(controller.omega.root, slot) == selected
    arguments = {"pack": selected.id, "manifest_sha256": selected.manifest_sha256}
    with pytest.raises(Refusal, match="sample_pack_referenced"):
        sample_media_admin.request(controller, "sample_media_remove", arguments)
    (tmp_path / "sample-pack-references" / (slot + ".json")).unlink()
    snapshot = tmp_path / "snapshots" / "Retained.tar.json"
    snapshot.write_text('{"sample_pack":' + selected.model_dump_json() + "}")
    with pytest.raises(Refusal, match="sample_pack_referenced"):
        sample_media_admin.request(controller, "sample_media_remove", arguments)
    snapshot.unlink()
    monkeypatch.setattr(sample_media_admin, "_engine_has_mount", lambda _: False)
    assert (
        sample_media_admin.request(controller, "sample_media_remove", arguments)[
            "state"
        ]
        == "removed"
    )
    assert store.inventory() == []


@pytest.mark.parametrize("name", tuple(sample_recipes.RECIPES))
def test_builtin_recipes_keep_counts_and_one_generated_clip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    recipe = sample_recipes.RECIPES[name]
    monkeypatch.setattr(
        sample_recipes, "encode_clip", lambda path, **_kw: path.write_bytes(b"clip")
    )
    target = tmp_path / name
    sample_recipes.generate_library(target, recipe)
    found = list(target.rglob("*.mp4"))
    assert (
        sum(path.is_relative_to(target / "Movies") for path in found) == recipe.movies
    )
    assert len(found) == recipe.movies + recipe.episodes
    assert len({path.stat().st_ino for path in found}) == 1
    assert bool(list(target.rglob("*.nfo"))) is recipe.offline
    if not recipe.offline:
        assert all("{tmdb=" in path.relative_to(target).parts[1] for path in found)
    archive = tmp_path / "sealed.zip"
    digest = seal_pack(target, name, sample_recipes.recipe_revision(recipe), archive)
    store = SampleMedia(tmp_path)
    with (
        archive.open("rb") as source,
        pytest.raises(Refusal, match="sample_pack_reserved_recipe"),
    ):
        store.import_pack(source, digest)
    installed = store.materialize(recipe)
    tree = store.root / name
    with ZipFile(archive) as package:
        assert (tree / MANIFEST).read_bytes() == package.read(MANIFEST)
    assert (tree / GENERATED_ORIGIN).read_text() == installed.manifest_sha256
    clips = [path.stat() for path in tree.rglob("*.mp4")]
    assert len(clips) == len(found)
    assert len({(info.st_dev, info.st_ino) for info in clips}) == 1
    assert all(info.st_mode & 0o777 == 0o444 for info in clips)
    assert not (store.root / ".recipe-staging").exists()


def test_builtin_selection_reuses_pack_and_preserves_existing_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = Controller(tmp_path)
    runtime = controller.omega
    slot = "a" * 32
    runtime.pointer.write_text(slot)
    monkeypatch.setattr(runtime, "require_stopped", lambda: None)
    monkeypatch.setattr(runtime, "require_volume", lambda _slot: None)
    creates = []

    def encode(path: Path, **_kw: bool) -> None:
        creates.append(path)
        path.write_bytes(b"clip")

    monkeypatch.setattr(sample_recipes, "encode_clip", encode)
    args = {"generation": "omega", "pack": "small-3", "profile": slot}
    with pytest.raises(Refusal, match="sample_pack_working_profile_changed"):
        sample_media_admin.request(
            controller, "sample_media_setup", args | {"profile": "b" * 32}
        )
    assert not creates
    result = sample_media_admin.request(controller, "sample_media_setup", args)
    assert result["pack"] == "small-3"
    assert sample_media_admin.request(controller, "sample_media_setup", args) == result
    assert len(creates) == 1
    for alternative in ("none", "small-3-offline"):
        with pytest.raises(Refusal, match="sample_pack_profile_reset_required"):
            sample_media_admin.request(
                controller, "sample_media_setup", args | {"pack": alternative}
            )
    assert (
        read_reference(runtime.root, slot) == controller.sample_media.get("small-3")[1]
    )
    reference = controller.sample_media.get("small-3")[1]
    select = args | {"manifest_sha256": reference.manifest_sha256}
    with pytest.raises(Refusal, match="sample_pack_working_profile_changed"):
        sample_media_admin.request(
            controller, "sample_media_select", select | {"profile": "b" * 32}
        )
    assert (
        sample_media_admin.request(controller, "sample_media_select", select) == result
    )
    origin = controller.sample_media.root / "small-3" / GENERATED_ORIGIN
    origin.unlink()
    with pytest.raises(Refusal, match="sample_pack_identity_mismatch"):
        sample_media_admin.request(controller, "sample_media_setup", args)


def test_interrupted_generation_leaves_no_registered_pack_or_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SampleMedia(tmp_path)
    recipe = sample_recipes.RECIPES["small-3"]
    staging = store.root / ".recipe-staging"
    staging.mkdir(parents=True)
    (staging / "library.zip").write_bytes(b"interrupted archive")

    def interrupted(path: Path, **_kw: bool) -> None:
        assert not (staging / "library.zip").exists()
        path.write_bytes(b"partial")
        raise OSError("test interruption")

    monkeypatch.setattr(sample_recipes, "encode_clip", interrupted)
    with pytest.raises(Refusal, match="sample_pack_generation_failed"):
        store.materialize(recipe)
    assert not list(store.root.iterdir())
