#!/usr/bin/env python3
"""Generate an offline Kodi library with fictional entries and synthetic media."""

import argparse
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


def sidecar(path: Path, kind: str, **metadata: str) -> None:
    root = ET.Element(kind)
    for field, value in metadata.items():
        ET.SubElement(root, field).text = value
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path, help="New media output directory")
    destination = parser.parse_args().media
    if destination.exists() or destination.is_symlink():
        parser.error("Choose a new media output directory")
    with TemporaryDirectory(dir=destination.parent) as temporary:
        clip = Path(temporary) / "test-pattern.mp4"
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
                "12",
                "-c:v",
                "libx264",
                "-threads",
                "1",
                "-crf",
                "27",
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
        )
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


if __name__ == "__main__":
    main()
