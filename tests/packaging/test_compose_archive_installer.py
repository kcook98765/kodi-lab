"""Configure archive overlays for a verified existing Compose deployment."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts import install
from tests.packaging.test_linux_v1_bundle import bundle as bundle_fixture

bundle = bundle_fixture
PROJECT = "receiptless-test"
PREFIX = "com.docker.compose."
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Ubuntu archive policy")


@dataclass
class ComposeArchive:
    bundle: Path
    destination: Path
    records: list[tuple[dict[str, str], str]]
    commands: list[list[str]]


@pytest.fixture
def local_archive() -> Iterator[Path]:
    # The release gate can place pytest's base temp under the protected /dev tree.
    with TemporaryDirectory(
        prefix="kodi-lab-compose-archive.", dir="/tmp"
    ) as directory:
        yield Path(directory)


@pytest.fixture
def site(
    bundle: Path,
    local_archive: Path,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> ComposeArchive:
    manifest = (bundle / "BUNDLE.json").read_bytes()
    images = json.loads(manifest)["application"]["images"]
    bundle_identity = hashlib.sha256(manifest).hexdigest()
    (bundle / ".env").write_text(
        f"KODI_LAB_REMOTE_IMAGE={images['web']['config_image_id']}\n"
        f"KODI_LAB_BROKER_IMAGE={images['broker']['config_image_id']}\n"
        "KODI_LAB_PUBLISHED_PORT=18100\n"
        "KODI_LAB_REPOSITORY_BIND=10.18.53.7\n"
        "KODI_LAB_REPOSITORY_PORT=18120\n"
        "KODI_LAB_REPOSITORY_BASE_URL=http://10.18.53.7:18120\n"
        f"KODI_LAB_REPOSITORY_BUNDLE_SHA256={bundle_identity}\n"
    )
    destination = local_archive
    docker_root = tmp_path_factory.mktemp("compose-docker")
    for path, mode in zip(
        (
            destination,
            *(destination / name for name in install.ARCHIVE_CATEGORIES),
        ),
        (0o755, 0o777, 0o700, 0o750),
        strict=True,
    ):
        path.mkdir(exist_ok=True)
        path.chmod(mode)
    monkeypatch.setattr(install, "host_kind", lambda: "ubuntu")
    monkeypatch.setattr(install, "engine", lambda *_: "engine-one")
    records = []
    for service in ("web", "broker", "repository"):
        pin = images["broker" if service == "broker" else "web"]
        records.append(
            (
                {
                    PREFIX + "project": PROJECT,
                    PREFIX + "oneoff": "False",
                    PREFIX + "service": service,
                    PREFIX + "project.working_dir": str(bundle),
                    PREFIX + "project.config_files": (
                        f"{bundle}/compose.release.yaml,{bundle}/ingress.yaml"
                    ),
                },
                pin["config_image_id"],
            )
        )

    commands: list[list[str]] = []
    original_run = install.run

    def run(command: list[str], cwd: Path, *, capture: bool = False) -> str:
        commands.append(command)
        if command[:2] == ["docker", "ps"]:
            assert f"label={PREFIX}project={PROJECT}" in command
            assert f"label={PREFIX}oneoff=False" in command
            return "\n".join(f"{index:064x}" for index in range(len(records)))
        if command[:2] == ["docker", "inspect"]:
            return "\n".join(
                f"{json.dumps(labels)} {image}" for labels, image in records
            )
        return original_run(command, cwd, capture=capture)

    def check_output(*args: object, **_kwargs: object) -> str:
        command = args[0]
        assert isinstance(command, list)
        assert command[:2] == ["docker", "info"]
        return str(docker_root) + "\n"

    monkeypatch.setattr(install, "run", run)
    monkeypatch.setattr(subprocess, "check_output", check_output)
    return ComposeArchive(bundle, destination, records, commands)


def action(
    site: ComposeArchive, command: str, monkeypatch: pytest.MonkeyPatch, *args: str
) -> int:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "install.py",
            command,
            "--directory",
            str(site.bundle),
            "--compose-project",
            PROJECT,
            *args,
        ],
    )
    return install.main()


def test_compose_creates_only_the_archive_configuration(
    site: ComposeArchive,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = {
        path: path.read_bytes() for path in site.bundle.rglob("*") if path.is_file()
    }
    state = install.compose_archive_state(site.bundle, PROJECT, create=False)
    overlay = state / install.ARCHIVE_OVERLAY
    assert (
        action(
            site,
            "archive-configure",
            monkeypatch,
            "--archive-path",
            str(site.destination),
        )
        == 0
    )
    document = json.loads(overlay.read_bytes())
    assert document["services"].keys() == {"web"}
    web = document["services"]["web"]
    assert all(mount["bind"] == {"create_host_path": False} for mount in web["volumes"])
    assert web["volumes"][1]["read_only"] is True
    assert json.loads(web["environment"]["KODI_LAB_MEDIA_ARCHIVE"])["automatic"] == []
    assert not (site.bundle / "INSTALLATION.json").exists()
    assert not (site.bundle / "SITE.json").exists()
    assert all(path.read_bytes() == previous for path, previous in before.items())
    assert {path for path in site.bundle.rglob("*") if path.is_file()} == before.keys()
    assert all(
        command[:2] in (["docker", "ps"], ["docker", "inspect"])
        for command in site.commands
        if command[0] == "docker"
    )
    notice = capsys.readouterr().out
    assert "Exported media is outside Kodi Lab's access controls" in notice
    assert "backups, retention and cleanup" in notice
    assert action(site, "archive-compose-file", monkeypatch) == 0
    assert capsys.readouterr().out.strip() == str(overlay)

    (site.destination / "recordings").rename(site.destination / "moved")
    marker = site.destination / "moved" / "owner.mp4"
    marker.write_bytes(b"owner managed")
    capsys.readouterr()
    assert action(site, "archive-compose-file", monkeypatch) == 0
    output = capsys.readouterr()
    assert "unavailable" in output.err
    degraded = json.loads(Path(output.out.strip()).read_bytes())
    assert "volumes" not in degraded["services"]["web"]
    assert action(site, "archive-disable", monkeypatch) == 0
    assert not overlay.exists()
    assert marker.read_bytes() == b"owner managed"
    capsys.readouterr()
    assert action(site, "archive-compose-file", monkeypatch) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "mismatch",
    [
        "wrong_image",
        "wrong_project",
        "wrong_root",
        "wrong_base",
        "duplicate_web",
        "missing_repository",
        "receipt",
        "tampered",
    ],
)
def test_compose_refuses_an_unverified_site_before_creating_files(
    site: ComposeArchive, mismatch: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    labels, image = site.records[0]
    if mismatch == "wrong_image":
        site.records[0] = labels, "sha256:" + "0" * 64
    elif mismatch == "wrong_project":
        labels[PREFIX + "project"] = "other-site"
    elif mismatch == "wrong_root":
        labels[PREFIX + "project.working_dir"] = str(site.bundle.parent)
    elif mismatch == "wrong_base":
        labels[PREFIX + "project.config_files"] = f"{site.bundle}/other.yaml"
    elif mismatch == "duplicate_web":
        site.records.append((labels.copy(), image))
    elif mismatch == "missing_repository":
        site.records.pop()
    elif mismatch == "receipt":
        (site.bundle / "INSTALLATION.json").write_text("{}")
    else:
        (site.bundle / "compose.release.yaml").write_text("services: {}")
    assert (
        action(
            site,
            "archive-configure",
            monkeypatch,
            "--archive-path",
            str(site.destination),
        )
        == 1
    )
    assert not (site.bundle / install.ARCHIVE_OVERLAY).exists()
    assert not (site.bundle / install.ARCHIVE_STATUS).exists()
    assert not install.compose_archive_state(
        site.bundle, PROJECT, create=False
    ).exists()


def test_compose_refuses_a_redirected_archive_configuration_directory(
    site: ComposeArchive, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = install.compose_archive_state(site.bundle, PROJECT, create=False)
    state.symlink_to(site.destination, target_is_directory=True)

    assert (
        action(
            site,
            "archive-configure",
            monkeypatch,
            "--archive-path",
            str(site.destination),
        )
        == 1
    )
    assert not (site.destination / install.ARCHIVE_OVERLAY).exists()
    assert not (site.destination / install.ARCHIVE_STATUS).exists()


def test_compose_checks_the_verifier_identity_before_executing_it(
    site: ComposeArchive,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    marker = site.destination / "executed"
    (site.bundle / "linux-v1-bundle").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
    )
    assert action(site, "archive-compose-file", monkeypatch) == 1
    assert "verifier identity differs" in capsys.readouterr().err
    assert not marker.exists()
