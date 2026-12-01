#!/usr/bin/env python3
"""Seal an existing synthetic sample directory for an administrator to import."""

import argparse
from pathlib import Path

from kodi_lab.managed.sample_media import seal_pack


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("pack_id")
    parser.add_argument("source_revision")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(
        seal_pack(
            args.root.resolve(strict=True),
            args.pack_id,
            args.source_revision,
            args.output,
        )
    )


if __name__ == "__main__":
    main()
