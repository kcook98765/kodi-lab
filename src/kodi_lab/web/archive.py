"""Presentation for bounded archive operations."""

from fastapi.responses import JSONResponse

ARCHIVE_MESSAGES = {
    "archive_published": "Exported to the media archive.",
    "archive_disabled": "The media archive is disabled.",
    "archive_unavailable": "The archive destination is unavailable.",
    "archive_destination_changed": "The archive destination changed. Check the host.",
    "archive_disk_headroom": "The archive destination has insufficient free space.",
    "archive_authority_lost": "This session can no longer export the media.",
    "archive_destination_exists": "This export already has a destination file.",
    "archive_publication_unconfirmed": (
        "Publication could not be confirmed. Check the host directory before retrying."
    ),
    "archive_recording_unavailable": "The recording is unavailable to this session.",
    "archive_busy": "Another archive export is in progress.",
    "archive_walkthrough_failed": "Walkthrough export failed. Check the Toolkit job.",
    "archive_integrity": "The source media failed integrity checks.",
}


def archive_status(code: str) -> int:
    return {
        "archive_authority_lost": 403,
        "archive_recording_unavailable": 404,
        "archive_destination_exists": 409,
        "archive_busy": 409,
        "archive_disk_headroom": 507,
    }.get(code, 503)


def archive_response(code: str) -> JSONResponse:
    return JSONResponse(
        {"code": code, "message": ARCHIVE_MESSAGES.get(code, "Export is unavailable.")},
        status_code=archive_status(code),
        headers={"Cache-Control": "no-store"},
    )
