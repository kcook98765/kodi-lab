"""Administrator-only review and retirement of finalized broker recordings."""

from __future__ import annotations

import time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .protocol import Document, Refusal
from .recording import MAX_RECORDING_CAPACITY, Recordings, recording_selection
from .storage_maintenance import EXPIRES, StorageMaintenance

OPERATIONS = frozenset(
    {
        "storage_recordings",
        "storage_set_recording_capacity",
        "storage_set_recording_policy",
        "storage_review_recordings",
        "storage_delete_recordings",
    }
)
MAX_REVIEW_TOKEN = 8192
Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class RecordingReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    session: Fingerprint
    expires: int
    identities: Annotated[
        dict[Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")], Fingerprint],
        Field(min_length=1, max_length=MAX_RECORDING_CAPACITY),
    ]


def request(
    recordings: Recordings | None,
    maintenance: StorageMaintenance,
    name: str,
    args: object,
) -> Document:
    if recordings is None:
        raise Refusal("managed_recording_unavailable")
    if not isinstance(args, dict) or not all(
        isinstance(value, str) for value in args.values()
    ):
        raise Refusal("invalid_recording_selection")
    if name == "storage_recordings" and not args:
        return recordings.inventory()
    if name == "storage_set_recording_capacity" and set(args) == {"capacity"}:
        return recordings.set_capacity(args["capacity"])
    if name == "storage_set_recording_policy" and set(args) == {"hours", "at_capacity"}:
        return recordings.set_policy(args["hours"], args["at_capacity"])
    if name == "storage_review_recordings" and set(args) == {"recordings", "session"}:
        rows, identities = recordings.review_retirement(
            recording_selection(args["recordings"])
        )
        review = RecordingReview(
            session=args["session"],
            expires=int(time.time()) + EXPIRES,
            identities=identities,
        )
        return {
            "recordings": rows,
            "retained_bytes": sum(row["bytes"] for row in rows),
            "token": maintenance.token(review),
        }
    if name == "storage_delete_recordings" and set(args) == {"token", "session"}:
        try:
            if len(args["token"]) > MAX_REVIEW_TOKEN:
                raise ValueError
            review = RecordingReview.model_validate_json(
                maintenance.verified_payload(args["token"])
            )
            if review.session != args["session"] or time.time() >= review.expires:
                raise ValueError
        except (ValueError, Refusal):
            raise Refusal("storage_maintenance_preview_expired") from None
        return recordings.execute_retirement(review.identities)
    raise Refusal("invalid_recording_selection")
