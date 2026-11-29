from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from kodi_lab.managed import sample_media_admin
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.protocol import Refusal
from kodi_lab.managed.sample_media import (
    MANIFEST,
    Manifest,
    Reference,
    SampleMedia,
    ensure_native_sources,
    read_reference,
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
