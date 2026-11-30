"""Presentation defaults and bounded display projections for the Lab home."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from starlette.requests import Request

from kodi_lab.host_bootstrap import WEB_PRESENTATION_MARKER
from kodi_lab.storage.inventory_snapshot import read_file
from kodi_lab.web.storage_inventory import byte_size

Presentation = Literal["essential", "advanced"]
HOME_VIEW_COOKIE = "kodi_lab_home_view"
FIRST_RUN_COOKIE = "kodi_lab_first_run"
PREFERENCE_AGE = 365 * 24 * 60 * 60

STARTER_PROMPTS = (
    (
        "Create an add-on",
        "Create a small Kodi Program add-on that opens a Hello, Kodi dialog. "
        "Use the selected managed Kodi version, test the dialog in Kodi, show "
        "the result, then stop Kodi and release your ownership.",
    ),
    (
        "Modify a skin",
        "Make the home menu in this skin restore its previous selection. Test "
        "the change on the authorized development profile and capture private "
        "before and after screenshots. Ask if an exact approval is required.",
    ),
    (
        "Test compatibility",
        "Check this add-on on the requested Kodi versions, one at a time. "
        "Use acquired, authorized runtimes and tell me if another runtime "
        "needs approval. Compare what actually ran and stop and release each test.",
    ),
    (
        "Collect visual evidence",
        "Show the changed screen and capture a private screenshot. If a short "
        "recording is useful, verify the private export and tell me its local "
        "path and expiry. Keep the evidence private.",
    ),
)


def fresh_presentation(root: Path) -> bool:
    try:
        return read_file(root / WEB_PRESENTATION_MARKER, 32) == b'{"version":1}\n'
    except (OSError, ValueError):
        return False


def presentation(request: Request, fresh_site: bool) -> Presentation:
    requested = request.query_params.get("view")
    saved = request.cookies.get(HOME_VIEW_COOKIE)
    for value in (requested, saved):
        if value == "essential":
            return "essential"
        if value == "advanced":
            return "advanced"
    return "essential" if fresh_site else "advanced"


def first_run_open(request: Request, fresh_site: bool) -> bool:
    value = request.cookies.get(FIRST_RUN_COOKIE)
    if value not in {"show", "hide"}:
        value = request.query_params.get("setup")
    if value == "show":
        return True
    if value == "hide":
        return False
    return fresh_site


def storage_status(inventory: dict[str, Any]) -> dict[str, Any]:
    managed = inventory.get("managed_space") or {}
    scopes = {
        scope
        for item in inventory["filesystems"]
        if item.get("state") == "measured" and not item.get("stale")
        for scope in item["scopes"]
    }
    unknown = (
        managed.get("stale", True)
        or not {"Managed state", "Application data", "Repository data"} <= scopes
    )
    state = "Low" if inventory["warning"] else "Unknown" if unknown else "Healthy"
    outcome = inventory.get("automatic_feed")
    completed = outcome.get("completed_at") if outcome else None
    staging = inventory.get("acquisition_staging", {})
    return {
        "state": state,
        "available": byte_size(managed.get("available")),
        "age": managed.get("age"),
        "stale": managed.get("stale", True),
        "incomplete": unknown,
        "auto_enabled": outcome.get("enabled")
        if outcome and not inventory["stale"]
        else None,
        "last_cleanup": (
            datetime.fromtimestamp(completed, UTC).strftime("%Y-%m-%d %H:%M UTC")
            if completed is not None
            else None
        ),
        "held_staging": (
            (staging.get("unsealed") or 0) + (staging.get("unknown") or 0)
            if not inventory["stale"]
            else 0
        ),
    }
