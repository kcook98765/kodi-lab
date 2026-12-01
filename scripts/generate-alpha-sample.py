#!/usr/bin/env python3
"""Generate a fictional offline or real-title online Kodi sample library."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kodi_lab.managed.sample_recipes import RECIPES, generate_library


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path, help="New media output directory")
    parser.add_argument("--recipe", choices=RECIPES, default="small-3-offline")
    args = parser.parse_args()
    if args.media.exists() or args.media.is_symlink():
        parser.error("Choose a new media output directory")
    generate_library(args.media, RECIPES[args.recipe])


if __name__ == "__main__":
    main()
