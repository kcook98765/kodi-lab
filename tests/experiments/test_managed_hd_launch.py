"""The opt-in display uses a reviewed supervisor and preserves launch fencing."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from kodi_lab.managed import hd_launch
from kodi_lab.managed.protocol import Refusal, validate
from kodi_lab.managed.runtime import Runtime


def test_default_and_unreviewed_display_requests(tmp_path: Path) -> None:
    runtime = Runtime(tmp_path, generation="matrix")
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
