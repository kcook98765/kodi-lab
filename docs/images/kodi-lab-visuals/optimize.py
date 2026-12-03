"""Encode the exported artwork from the intermediate Chromium PNGs."""

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).parent


def export(source, folder):
    for file in sorted((source / folder).glob("*.png")):
        with Image.open(file) as image:
            stem = file.stem
            dest = ROOT / folder / stem
            if folder == "architecture" or stem == "v01-project-banner":
                # Keep hard edges and preserve labels in the polished raster.
                image.convert("RGB").save(
                    dest.with_suffix(".webp"), quality=92, method=6
                )
            elif stem == "favicon":
                image.save(
                    dest.with_suffix(".ico"), sizes=[(16, 16), (32, 32), (48, 48)]
                )
            elif stem in {"v12-social-preview", "icon"}:
                image.save(dest.with_suffix(".png"), optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="intermediate PNG directory")
    parser.add_argument("folders", nargs="*", choices=["brand", "architecture"])
    options = parser.parse_args()
    for folder in options.folders or ["brand", "architecture"]:
        export(options.source, folder)


if __name__ == "__main__":
    main()
