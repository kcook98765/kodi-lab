"""Launch a reviewed runtime supervisor with the optional native 720p display.

This file is also the fixed broker-owned bootstrap mounted into the runtime.
It uses the original image supervisor, Xvfb guard, Kodi and shutdown behavior.
"""

import hashlib
import importlib.util
import sys
from pathlib import Path
from typing import Any

DISPLAY_LABEL = "io.kodi-lab.managed-display"
STANDARD = "640x360"
HD = "1280x720"
HD_RECIPES = {
    "matrix": "sha256:4c1c59022d790b390dce7f9c7a6e9f778874c8d31b8fc24a6cbb1deac46f502b",
    "nexus": "sha256:b6f49665b0960a2b6c7969b627dd552d4b470ed062d2aab2f293c5baeaf31d22",
    "omega": "sha256:ddef9a2402eb1aeea483c16087e08cd6ed6af62d9a42e89f1584aa63bf81e5bf",
}
SUPERVISOR = Path("/usr/local/lib/kodi-lab-supervisor.py")
SUPERVISOR_SHA256 = "409c5ea8cc29b5c8a117a05a9e54bc5a9f840427101daa95f3e5f23980206302"
FLATHUB_SUPERVISOR = Path("/usr/local/lib/kodi-lab/supervisor.py")
FLATHUB_SUPERVISOR_SHA256 = (
    "173c8aac9b8e8f207abfa89c6b839914119986c67d39105d46f3b452ab7960f1"
)
BOOTSTRAP = "/managed-v2-credentials/hd-launch.py"


def main() -> int:
    if sys.argv[1:] == ["flathub-omega"]:
        return launch_flathub()
    if sys.argv[1:]:
        raise RuntimeError("unexpected managed supervisor selection")
    return launch_apt()


def launch_flathub() -> int:
    # The shipped supervisor has its Xvfb geometry inline. Change that single
    # literal after verifying the complete installed source against its recipe.
    source = FLATHUB_SUPERVISOR.read_bytes()
    standard_geometry = b'"640x360x24"'
    if (
        hashlib.sha256(source).hexdigest() != FLATHUB_SUPERVISOR_SHA256
        or source.count(standard_geometry) != 1
    ):
        raise RuntimeError("unexpected Flathub managed supervisor")
    hd_geometry = f'"{HD}x24"'.encode("ascii")
    runtime_path = str(FLATHUB_SUPERVISOR)
    namespace: dict[str, Any] = {
        "__file__": runtime_path,
        "__name__": "reviewed_supervisor",
    }
    # Isolated Python ignores the script directory. Resolve the supervisor's
    # sibling modules at the same trusted location used by the native launch.
    sys.path.insert(0, str(FLATHUB_SUPERVISOR.parent))
    try:
        exec(
            compile(
                source.replace(standard_geometry, hd_geometry), runtime_path, "exec"
            ),
            namespace,
        )
        return int(namespace["main"]())
    finally:
        del sys.path[0]


def launch_apt() -> int:
    if hashlib.sha256(SUPERVISOR.read_bytes()).hexdigest() != SUPERVISOR_SHA256:
        raise RuntimeError("unexpected managed supervisor")
    spec = importlib.util.spec_from_file_location("reviewed_supervisor", SUPERVISOR)
    if spec is None or spec.loader is None:
        raise RuntimeError("managed supervisor unavailable")
    supervisor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(supervisor)
    namespace = vars(supervisor)
    command = namespace["DISPLAY_COMMAND"]
    if command.count("640x360x24") != 1:
        raise RuntimeError("unexpected managed display contract")
    namespace["DISPLAY_COMMAND"] = tuple(
        HD + "x24" if item == "640x360x24" else item for item in command
    )
    return int(namespace["main"]())


if __name__ == "__main__":
    raise SystemExit(main())
