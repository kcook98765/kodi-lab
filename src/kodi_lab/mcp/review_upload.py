"""Explicit owner-review copy submission over the authenticated MCP transfer lane."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Literal
from uuid import UUID

from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse, Response

from kodi_lab.application.review_media import (
    HEADER,
    HEX,
    TITLE,
    Asset,
    ReviewStorageError,
    ReviewStore,
)
from kodi_lab.application.review_media_formats import (
    PNG_LIMIT,
    VIDEO_LIMIT,
    InvalidReviewMedia,
)
from kodi_lab.media_archive import ArchiveError, MediaArchive

CONTENT_TYPE = "application/vnd.kodi-lab.media-review"


def upload_handler(
    store: ReviewStore,
    authority: Callable[[], tuple[UUID, Callable[[], None]]],
    *,
    archive: MediaArchive | None = None,
) -> Callable[[Request], Awaitable[Response]]:
    async def upload(request: Request) -> Response:
        try:
            issuer, recheck = authority()
        except PermissionError:
            return failure("permission_denied", 403)
        headers = request.headers
        length = headers.get("content-length")
        digest = headers.get("x-kodi-lab-media-sha256", "")
        name = headers.get("x-kodi-lab-media-name", "")
        selected = headers.get("x-kodi-lab-media-kind", "")
        if length is None:
            return failure("review_length_required", 411)
        if (
            not re.fullmatch(r"[1-9][0-9]{0,8}", length)
            or not HEX.fullmatch(digest)
            or not TITLE.fullmatch(name)
            or selected not in {"screenshot", "video"}
        ):
            return failure("review_invalid_headers", 400)
        kind: Literal["screenshot", "video"] = (
            "screenshot" if selected == "screenshot" else "video"
        )
        size = int(length)
        if size > (PNG_LIMIT if kind == "screenshot" else VIDEO_LIMIT):
            return failure("review_file_limit", 413)
        export_status = None
        try:
            with (
                store.directory(create=True) as directory,
                store.locked(directory),
                store.stage(directory, size) as file,
            ):
                received = 0
                async with asyncio.timeout(45):
                    async for chunk in request.stream():
                        received += len(chunk)
                        if received > size:
                            return failure("review_incomplete_transfer", 400)
                        await run_in_threadpool(file.write, chunk)
                if received != size:
                    return failure("review_incomplete_transfer", 400)

                def active() -> bool:
                    try:
                        recheck()
                    except PermissionError:
                        return False
                    return True

                def export_new(asset: Asset) -> None:
                    nonlocal export_status
                    if (
                        archive is None
                        or kind != "screenshot"
                        or not archive.automatic("screenshots")
                    ):
                        return
                    try:
                        file.seek(HEADER)
                        archive.publish_stream(
                            "screenshots",
                            asset.id.hex,
                            asset.size,
                            asset.sha256,
                            file,
                            active,
                        )
                        export_status = "archive_published"
                    except ArchiveError as error:
                        export_status = str(error)
                        archive.result("screenshots", export_status)
                    except OSError:
                        export_status = "archive_unavailable"
                        archive.result("screenshots", export_status)

                asset = await run_in_threadpool(
                    partial(
                        store.commit,
                        directory,
                        file,
                        issuer=issuer,
                        digest=digest,
                        size=size,
                        name=name,
                        kind=kind,
                        check_authority=recheck,
                        on_new=export_new,
                    )
                )
        except TimeoutError:
            return failure("review_transfer_timeout", 408)
        except ClientDisconnect:
            return failure("review_incomplete_transfer", 400)
        except PermissionError:
            return failure("permission_denied", 403)
        except InvalidReviewMedia:
            return failure("review_invalid_media", 422)
        except ReviewStorageError as error:
            code = str(error)
            status = {
                "review_store_busy": 429,
                "review_disk_headroom": 507,
                "review_capacity": 409,
                "review_digest_mismatch": 422,
            }.get(code, 503)
            return failure(code, status)
        except (OSError, ImportError):
            return failure("review_storage_unavailable", 503)
        return JSONResponse(
            {
                "result": {
                    "id": asset.id.hex,
                    "path": f"/media-review/{asset.id.hex}",
                    "size": asset.size,
                    "sha256": asset.sha256,
                    **({"archive": export_status} if export_status else {}),
                }
            },
            headers={"Cache-Control": "no-store"},
        )

    return upload


def failure(code: str, status: int) -> JSONResponse:
    return JSONResponse(
        {"code": code}, status_code=status, headers={"Cache-Control": "no-store"}
    )
