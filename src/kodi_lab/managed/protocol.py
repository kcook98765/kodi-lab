"""Closed broker requests shared with the unprivileged HTTP frontend."""

import re
from collections.abc import Callable, Mapping
from typing import Any, TypedDict
from uuid import UUID

from . import RELEASES

# Docker, Kodi JSON-RPC and the durable operation document are decoded at
# their respective boundaries. The closed request and outer reply are typed.
Document = dict[str, Any]
Checkpoint = Callable[..., None]


class OperationReply(TypedDict):
    result: object
    elapsed_seconds: float


RECORDING_TOOLS = {
    "managed_recording_delete",
    "managed_recording_start",
    "managed_recording_status",
    "managed_recording_stop",
}
RECORDING_PRESETS = {
    "development": "2",
    "demonstration": "5",
    "hd-demonstration": "5",
}
RECORDING_RATES = frozenset({"2", "5"})


def recording_rate(settings: Mapping[str, str]) -> str:
    preset = settings.get("preset")
    if preset is None:
        rate = settings.get("fps", RECORDING_PRESETS["development"])
        if rate in RECORDING_RATES:
            return rate
    elif "fps" not in settings and preset in RECORDING_PRESETS:
        return RECORDING_PRESETS[preset]
    raise Refusal("invalid_arguments")


READ = {
    "managed_credential_list",
    "managed_recording_status",
    "managed_status",
    "managed_public_repository_status",
    "snapshot_list",
    "addon_inventory",
    "managed_logs",
    "managed_screen",
    "managed_gui",
    "workspace_tree",
    "workspace_read",
}
PRIVATE = {
    "snapshot_list",
    "snapshot_delete",
    "workspace_open",
    "workspace_tree",
    "workspace_read",
    "workspace_edit",
    "workspace_package",
    "package_import",
}
ADMIN = {"managed_take_control", "managed_recover", "managed_network_access"}
FIELDS = {
    "managed_credential_list": (),
    "managed_credential_apply": ("alias", "addon", "setting"),
    "managed_prepare": (),
    "managed_public_repository_status": (),
    "managed_public_repository_select": ("repository",),
    "managed_public_catalog": (),
    "managed_public_install": ("addon", "version", "digest"),
    "managed_start": (),
    "managed_network_access": ("enabled",),
    "managed_stop": (),
    "managed_reset": (),
    "managed_status": (),
    "managed_acquire": (),
    "managed_release": (),
    "managed_take_control": (),
    "managed_logs": (),
    "managed_gui": (),
    "managed_screen": (),
    "managed_recording_start": (),
    "managed_recording_status": (),
    "managed_recording_stop": ("recording",),
    "managed_recording_delete": ("recording",),
    "managed_navigate": ("action",),
    "managed_recover": (),
    "snapshot_list": (),
    "snapshot_save": ("name",),
    "snapshot_load": ("name",),
    "snapshot_delete": ("name",),
    "workspace_open": ("digest",),
    "workspace_tree": ("addon",),
    "workspace_read": ("addon", "path"),
    "workspace_edit": ("addon", "path", "content", "expected_digest"),
    "workspace_package": ("addon",),
    "workspace_deploy": ("addon",),
    "addon_install": ("addon", "version", "digest"),
    "package_import": ("encoded", "digest"),
    "addon_launch": ("addon",),
    "addon_setting": ("addon", "key", "value"),
    "addon_inventory": (),
    "managed_skin": ("addon",),
}


VERSION_SCOPED = (
    FIELDS.keys()
    - PRIVATE
    - {
        "managed_acquire",
        "managed_release",
        "managed_take_control",
        "managed_network_access",
        "managed_recording_delete",
        "managed_recording_status",
        "managed_recording_stop",
    }
)
OPTIONAL = {
    "managed_start": ("display",),
    "snapshot_list": ("include_capacity",),
    "managed_gui": ("include_player", "expected_local_media_sha256"),
    "managed_recording_start": ("preset", "fps", "seconds"),
    "managed_recording_status": ("recording",),
    "addon_install": ("allow_services",),
    "managed_public_install": ("allow_services",),
    "managed_public_repository_select": ("approval_digest",),
    "workspace_open": ("replace",),
    "workspace_deploy": ("baseline", "review"),
}


class Refusal(Exception):
    pass


def actor_key(actor: object) -> str:
    if actor == "admin":
        return "admin"
    if isinstance(actor, str) and len(actor) == 36:
        try:
            if str(UUID(actor)) == actor:
                return actor
        except ValueError:
            pass
    raise Refusal("invalid_managed_actor")


def validate(name: object, args: object) -> tuple[str, dict[str, str]]:
    if (
        not isinstance(name, str)
        or name not in FIELDS
        or not isinstance(args, dict)
        or not (
            set(FIELDS[name]).issubset(args)
            and set(args).issubset(
                set(FIELDS[name])
                | ({"generation"} if name in VERSION_SCOPED else set())
                | set(OPTIONAL.get(name, ()))
            )
        )
        or any(
            not isinstance(value, str)
            or len(value) > ({"encoded": 740_000, "content": 24_000}.get(key, 1024))
            for key, value in args.items()
        )
    ):
        raise Refusal("invalid_arguments")
    if "generation" in args and args["generation"] not in RELEASES:
        raise Refusal("invalid_arguments")
    if any(
        field in args and args[field] not in {"true", "false"}
        for field in ("include_capacity", "include_player")
    ):
        raise Refusal("invalid_arguments")
    if "expected_local_media_sha256" in args and (
        args.get("include_player") != "true"
        or not re.fullmatch(r"[0-9a-f]{64}", args["expected_local_media_sha256"])
    ):
        raise Refusal("invalid_arguments")
    if "replace" in args and args["replace"] not in {"true", "false"}:
        raise Refusal("invalid_arguments")
    if "enabled" in args and args["enabled"] not in {"true", "false"}:
        raise Refusal("invalid_arguments")
    return name, args
