"""Built-in optional sample recipes. Only factual catalog rows ship with Lab."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


@dataclass(frozen=True)
class Recipe:
    pack: str
    label: str
    movies: int
    shows: int
    episodes_per_show: int
    offline: bool = False

    @property
    def episodes(self) -> int:
        return self.shows * self.episodes_per_show


RECIPES = {
    recipe.pack: recipe
    for recipe in (
        Recipe("small-3", "Realistic Small", 20, 5, 6),
        Recipe("small-3-offline", "Offline test library", 20, 5, 6, offline=True),
        Recipe("medium-3", "Realistic Medium", 75, 7, 25),
        Recipe("large-3", "Realistic Large", 250, 15, 50),
    )
}
CATALOG = Path(__file__).with_name("sample_catalog.json")
PORTABLE_TITLE = str.maketrans("", "", '\\:,*?<>|"/')


def sidecar(path: Path, kind: str, **metadata: str) -> None:
    root = ET.Element(kind)
    for field, value in metadata.items():
        ET.SubElement(root, field).text = value
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def encode_clip(clip: Path, *, offline: bool) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000",
            "-af",
            "volume=0.04",
            "-t",
            "12" if offline else "8",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-crf",
            "27" if offline else "32",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "48k",
            "-map_metadata",
            "-1",
            "-fflags",
            "+bitexact",
            "-flags:v",
            "+bitexact",
            "-flags:a",
            "+bitexact",
            "-movflags",
            "+faststart",
            str(clip),
        ],
        check=True,
        timeout=35,
    )


def fictional_library(destination: Path, clip: Path) -> None:
    destination.mkdir()
    for number in range(1, 21):
        title = f"Field Notes from Meridian {number:02d}"
        stem = f"{title} (2024)"
        folder = destination / "Movies" / stem
        folder.mkdir(parents=True)
        os.link(clip, folder / f"{stem}.mp4")
        sidecar(
            folder / f"{stem}.nfo",
            "movie",
            title=title,
            year="2024",
            plot="A fictional entry for testing Kodi's video library.",
        )
    for number in range(1, 6):
        title = f"Meridian Observatory {number:02d}"
        folder = destination / "TV" / title
        season = folder / "Season 01"
        season.mkdir(parents=True)
        sidecar(folder / "tvshow.nfo", "tvshow", title=title)
        for episode in range(1, 7):
            stem = f"{title} S01E{episode:02d}"
            os.link(clip, season / f"{stem}.mp4")
            sidecar(
                season / f"{stem}.nfo",
                "episodedetails",
                title=f"Observation {episode:02d}",
                season="1",
                episode=str(episode),
            )


def realistic_library(destination: Path, clip: Path, recipe: Recipe) -> None:
    catalog = json.loads(CATALOG.read_bytes())
    destination.mkdir()
    for movie in catalog["movies"][: recipe.movies]:
        title = movie["title"].translate(PORTABLE_TITLE).strip().lstrip(".")
        label = f"{title} ({movie['year']}) {{tmdb={movie['tmdb']}}}"
        folder = destination / "Movies" / label
        folder.mkdir(parents=True)
        os.link(clip, folder / f"{label}.mp4")
    for show in catalog["shows"][: recipe.shows]:
        title = show["title"].translate(PORTABLE_TITLE).strip().lstrip(".")
        label = f"{title} ({show['year']}) {{tmdb={show['tmdb']}}}"
        # Interleave seasons so the Small pack also exercises season navigation.
        selected = [
            (season, episode)
            for episode in range(1, max(show["season_episodes"]) + 1)
            for season, episodes in enumerate(show["season_episodes"], 1)
            if episode <= episodes
        ][: recipe.episodes_per_show]
        for season, episode in selected:
            folder = destination / "TV" / label / f"Season {season:02d}"
            folder.mkdir(parents=True, exist_ok=True)
            os.link(clip, folder / f"{title} S{season:02d}E{episode:02d}.mp4")


def generate_library(destination: Path, recipe: Recipe) -> None:
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new media output directory")
    with TemporaryDirectory(dir=destination.parent) as temporary:
        clip = Path(temporary) / "test-pattern.mp4"
        encode_clip(clip, offline=recipe.offline)
        if recipe.offline:
            fictional_library(destination, clip)
        else:
            realistic_library(destination, clip, recipe)


def recipe_revision(recipe: Recipe) -> str:
    # Versioned recipe IDs are immutable. Bind the manifest to its generator and
    # its catalog inputs, independently of the installer or source checkout.
    data = b"kodi-lab-sample-recipe-v1\0" + recipe.pack.encode()
    if not recipe.offline:
        data += CATALOG.read_bytes()
    return hashlib.sha256(data).hexdigest()[:40]
