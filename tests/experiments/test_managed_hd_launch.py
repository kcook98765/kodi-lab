"""The opt-in display uses a reviewed supervisor and preserves launch fencing."""

import hashlib
from pathlib import Path
from unittest.mock import Mock

import pytest

from kodi_lab.managed import hd_launch
from kodi_lab.managed.protocol import Refusal, validate
from kodi_lab.managed.runtime import Runtime
from kodi_lab.runtime.flathub_omega import OMEGA_FLATHUB_DIGEST
from kodi_lab.runtime.ostree_assembly import load_assembly_assets
from kodi_lab.runtime.recipes import load_inactive_ostree_recipe


def test_default_and_unreviewed_display_requests(tmp_path: Path) -> None:
    runtime = Runtime(tmp_path, generation="piers")
    assert runtime.display_arguments(hd_launch.STANDARD) == ([], [])
    with pytest.raises(Refusal, match="managed_display_unsupported"):
        runtime.display_arguments(hd_launch.HD)
    with pytest.raises(Refusal, match="managed_display_invalid"):
        runtime.display_arguments("1920x1080")
    assert not (runtime.credentials / "hd-launch.py").exists()
    assert (
        validate("managed_start", {"display": hd_launch.HD})[1]["display"]
        == hd_launch.HD
    )


def test_explicit_display_change_does_not_touch_running_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = Runtime(tmp_path)
    monkeypatch.setattr(runtime, "capacity", Mock())
    monkeypatch.setattr(
        runtime, "inspect", Mock(return_value={"Config": {"Labels": {}}})
    )
    ready = Mock(return_value={"state": "ready"})
    monkeypatch.setattr(runtime, "ready", ready)
    with pytest.raises(Refusal, match="managed_display_stop_required"):
        runtime.start(hd_launch.HD)
    ready.assert_not_called()
    assert runtime.start() == {"state": "ready"}


def test_flathub_hd_is_limited_to_exact_installed_omega_recipe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pin = tmp_path / "runtime-pin"
    pin.write_text(f"sha256:{'b' * 64}")
    (tmp_path / "runtime").mkdir(mode=0o700)
    runtime = Runtime(
        tmp_path / "runtime", reviewed_image=pin, omega_flathub_pilot=True
    )
    image_label = load_inactive_ostree_recipe("21.3").digest
    inspect_image = Mock(return_value=f"{runtime.image} {image_label}")
    monkeypatch.setattr("kodi_lab.managed.runtime.docker", inspect_image)
    flags, command = runtime.display_arguments(hd_launch.HD)
    assert flags[-1] == "/usr/bin/python3"
    assert command == ["-I", "-B", hd_launch.BOOTSTRAP, "flathub-omega"]
    assert runtime.display_arguments(hd_launch.STANDARD) == ([], [])
    inspect_image.return_value = f"{runtime.image} {OMEGA_FLATHUB_DIGEST}"
    with pytest.raises(Refusal, match="managed_display_unsupported"):
        runtime.display_arguments(hd_launch.HD)
    inspect_image.return_value = f"sha256:{'a' * 64} {image_label}"
    with pytest.raises(Refusal, match="managed_display_unsupported"):
        runtime.display_arguments(hd_launch.HD)


def test_flathub_hd_reuses_the_reviewed_supervisor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upstream = load_assembly_assets(revision=5)["supervisor.py"]
    assert hashlib.sha256(upstream).hexdigest() == hd_launch.FLATHUB_SUPERVISOR_SHA256
    supervisor = tmp_path / "supervisor.py"
    monkeypatch.setattr(hd_launch, "FLATHUB_SUPERVISOR", supervisor)
    supervisor.write_bytes(upstream + b"# Modified supervisor")
    with pytest.raises(RuntimeError, match="unexpected Flathub managed supervisor"):
        hd_launch.launch_flathub()

    # Observe the startup arguments before any local import or process starts.
    captured = Mock(return_value=compile("def main(): return 37", "test", "exec"))
    monkeypatch.setattr(hd_launch, "compile", captured, raising=False)
    supervisor.write_bytes(upstream)
    assert hd_launch.launch_flathub() == 37
    expected = upstream.replace(b'"640x360x24"', b'"1280x720x24"')
    captured.assert_called_once_with(expected, str(supervisor), "exec")
    assert supervisor.read_bytes() == upstream
