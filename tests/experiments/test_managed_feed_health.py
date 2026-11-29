from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

import pytest

from kodi_lab.managed import feed_probe, runtime
from kodi_lab.managed.broker import recover_resources
from kodi_lab.managed.controller import Controller
from kodi_lab.managed.protocol import Document, Refusal
from kodi_lab.managed.runtime_retirement import Assets


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def test_probe_distinguishes_listener_and_catalog(tmp_path: Path) -> None:
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(QuietHandler, directory=str(tmp_path))
    )
    worker = Thread(target=server.serve_forever)
    worker.start()
    try:
        assert feed_probe.probe(server.server_port, tmp_path) == "empty"
        catalog = tmp_path / "addons.xml"
        checksum = tmp_path / "addons.xml.sha256"
        index = (
            b"<addons><!-- package sha256 example -->"
            b'<addon id="script.example" version="1.0"/></addons>'
        )
        catalog.write_bytes(index)
        assert feed_probe.probe(server.server_port, tmp_path) == "invalid_catalog"
        checksum.write_text(hashlib.sha256(index).hexdigest() + "\n")
        assert feed_probe.probe(server.server_port, tmp_path) == "published"
        checksum.write_text("0" * 64 + "\n")
        assert feed_probe.probe(server.server_port, tmp_path) == "invalid_catalog"
        malformed = b"<addons><addon/></addons>"
        catalog.write_bytes(malformed)
        checksum.write_text(hashlib.sha256(malformed).hexdigest())
        assert feed_probe.probe(server.server_port, tmp_path) == "invalid_catalog"
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    assert feed_probe.probe(server.server_port, tmp_path) == "listener_failed"


def test_feed_command_runs_standalone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tmp_path.chmod(0o700)
    native = runtime.Runtime(tmp_path)
    native.image_pin.write_text("sha256:" + "a" * 64)
    native.pointer.write_text("1" * 32)
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        "kodi_lab.managed.runtime.docker", lambda *argv: calls.append(argv)
    )
    native.create_feed("net")
    (argv,) = calls
    assert argv[argv.index("--mount") + 1] == (
        f"type=bind,src={native.private_feed},dst=/feed,readonly"
    )
    assert argv[-7:] == runtime.FEED_COMMAND
    command = shlex.split(argv[argv.index("--health-cmd") + 1])
    assert command[:4] == ["/usr/bin/python3", "-I", "-B", "-c"]
    # Exercise the exact embedded body without relying on port 8090 being free.
    subprocess.run(
        [*command[:4], command[-1].replace('if __name__ == "__main__":', "if False:")],
        check=True,
        timeout=4,
    )


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        ("idle", ["stop", "rm", "create"]),
        ("active", []),
        ("foreign", []),
        ("custom_probe", []),
        ("other_network", []),
        ("foreign_directory", []),
        ("stopped", []),
        ("start_with_stopped_feed", ["rm", "create"]),
        ("changed_after_stop", ["stop"]),
        ("replaced_directory", ["stop"]),
        ("already_correct", []),
    ],
)
def test_reconciliation_only_replaces_exact_idle_legacy_helper(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    control: str,
    expected: list[str],
) -> None:
    tmp_path.chmod(0o700)
    native = runtime.Runtime(tmp_path)
    native.image_pin.write_text("sha256:" + "a" * 64)
    native.pointer.write_text("1" * 32)
    default = {"Test": ["CMD", "/native-health"]}
    probe = (
        {"Test": runtime.FEED_HEALTH_TEST}
        if control == "already_correct"
        else {"Test": ["CMD", "/custom"]}
        if control == "custom_probe"
        else default
    )
    helper: Document = {
        "Id": "b" * 64,
        "Config": {"Healthcheck": probe},
        "State": {"Running": control not in {"stopped", "start_with_stopped_feed"}},
    }
    acts: list[str] = []
    if control == "foreign_directory":
        native.private_feed.chmod(0o755)

    def inspect(name: str | None = None) -> Document | None:
        if name == native.feed_name:
            return helper
        return {"Id": "running"} if control == "active" else None

    def docker(*argv: str) -> str:
        if argv == ("image", "inspect", native.image):
            return json.dumps(
                [{"Id": native.image, "Config": {"Healthcheck": default}}]
            )
        assert argv[-1] == helper["Id"]
        acts.append(argv[0])
        if argv[0] == "stop" and control == "replaced_directory":
            native.private_feed.rename(tmp_path / "original-feed")
            native.private_feed.mkdir(mode=0o700)
        return ""

    def assets(_native: runtime.Runtime, engine: str | None, **_: bool) -> Assets:
        if control == "foreign" or (engine and control == "changed_after_stop"):
            raise Refusal("managed_retirement_assets_changed")
        return Assets(engine="engine", feed=helper["Id"], network="net")

    def create(network: str) -> None:
        assert network == "net"
        acts.append("create")

    monkeypatch.setattr(native, "inspect", inspect)
    monkeypatch.setattr(native, "create_feed", create)
    monkeypatch.setattr("kodi_lab.managed.runtime.docker", docker)
    monkeypatch.setattr("kodi_lab.managed.runtime_retirement.observe_assets", assets)
    native.reconcile_feed(
        expected_network=(
            "elsewhere"
            if control == "other_network"
            else "net"
            if control == "start_with_stopped_feed"
            else None
        )
    )
    assert acts == expected


def test_startup_reconciles_feed_after_prepare_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tmp_path.chmod(0o700)
    controller = Controller(tmp_path)
    stopped = Event()
    calls: list[str] = []

    def reconcile(event: Event) -> None:
        assert event is stopped
        calls.append("feed")

    monkeypatch.setattr(
        controller, "resume_interrupted_prepare", lambda: calls.append("prepare")
    )
    monkeypatch.setattr(controller, "reconcile_feed_health", reconcile)
    recover_resources(controller, stopped)
    assert calls == ["prepare", "feed"]
