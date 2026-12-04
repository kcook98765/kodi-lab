"""Keep the maintainer's separate repository outside Kodi Lab's contract."""

import subprocess
from pathlib import Path


def test_personal_repository_appears_only_in_root_readme_note() -> None:
    root = Path(__file__).resolve().parents[1]
    label = b"-".join((b"kcook", b"lab", b"repo"))
    identity = b".".join((b"repository", b"ai", b"kodi"))
    old_relay = b".".join((b"185", b"199", b"108", b"153"))
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).split(b"\0")
    violations = []
    for name in filter(None, files):
        path = root / name.decode()
        data = path.read_bytes().lower()
        if path == root / "README.md":
            note = b"the personal project `" + label + b"` is separate from kodi lab."
            assert data.count(note) == 1
            data = data.replace(note, b"")
        if any(value in data for value in (label, identity, old_relay)):
            violations.append(path.relative_to(root).as_posix())
    assert not violations, violations
