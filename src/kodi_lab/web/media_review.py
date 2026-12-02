"""Authenticated owner review of deliberately submitted media copies."""

from __future__ import annotations

import asyncio
import base64
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections.abc import AsyncIterator, Callable
from threading import BoundedSemaphore
from typing import Annotated, BinaryIO, Literal
from urllib.parse import parse_qs
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import (
    HTMLResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.requests import ClientDisconnect
from starlette.templating import Jinja2Templates
from starlette.types import Receive, Scope, Send

from kodi_lab.application.review_media import (
    BYTE_LIMIT,
    HEADER,
    IDENTIFIER,
    SLOT_LIMIT,
    Asset,
    ReviewStorageError,
    ReviewStore,
)
from kodi_lab.auth.service import AuthenticatedWebSession
from kodi_lab.media_archive import ArchiveError, Category, MediaArchive
from kodi_lab.web.archive import ARCHIVE_MESSAGES, archive_status
from kodi_lab.web.storage_inventory import byte_size

Filter = Literal["all", "screenshots", "videos"]
PAGE_SIZE = 12
ReviewPage = Annotated[int, Query(ge=1, le=(SLOT_LIMIT + PAGE_SIZE - 1) // PAGE_SIZE)]
CONFIRM_SECONDS = 300
ACTIVE_VIDEO_READS = 4
READ_SECONDS = 60
MAX_FORM_BYTES = 8192


class ReviewTransfer(StreamingResponse):
    def __init__(
        self,
        stream: AsyncIterator[bytes],
        file: BinaryIO,
        slots: BoundedSemaphore,
        *,
        status: int,
        mime: str,
        headers: dict[str, str],
    ):
        super().__init__(stream, status_code=status, media_type=mime, headers=headers)
        self.file = file
        self.slots = slots

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            async with asyncio.timeout(READ_SECONDS):
                await super().__call__(scope, receive, send)
        finally:
            self.file.close()
            self.slots.release()


def login_destination(value: str) -> str:
    return f"/media-review/{value}" if IDENTIFIER.fullmatch(value) else "/kodi"


def view_query(show: Filter, page: int) -> str:
    if show == "all" and page == 1:
        return ""
    return f"?show={show}&page={page}"


def usage(store: ReviewStore) -> dict[str, int | str | bool]:
    try:
        entries = store.list()
        policy = store.policy()
    except (ReviewStorageError, OSError):
        return {"available": False}
    size = sum(entry.size for entry in entries)
    return {
        "available": True,
        "retention_hours": policy.hours,
        "cleanup_at_capacity": policy.at_capacity,
        "count": len(entries),
        "size": byte_size(size),
        "limit": byte_size(BYTE_LIMIT),
        "slots": SLOT_LIMIT,
        "full": len(entries) >= SLOT_LIMIT or size >= BYTE_LIMIT,
    }


def media_range(value: str | None, size: int) -> tuple[int, int]:
    """Resolve exactly one byte range against the bounded payload."""
    if value is None:
        return 0, size - 1
    match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", value)
    if match is None or not (match[1] or match[2]):
        raise ValueError
    if not match[1]:
        suffix = int(match[2])
        if suffix == 0:
            raise ValueError
        return max(0, size - suffix), size - 1
    first = int(match[1])
    last = min(size - 1, int(match[2])) if match[2] else size - 1
    if last < first:
        raise ValueError
    return first, last


def owner_media_router(
    store: ReviewStore,
    templates: Jinja2Templates,
    authenticate: Callable[..., AuthenticatedWebSession],
    authorize_form: Callable[[Request, AuthenticatedWebSession, str], None],
    *,
    authorize_origin: Callable[[Request], None],
    resolve_session: Callable[[str | None], AuthenticatedWebSession | None],
    cookie_name: str,
    archive: MediaArchive | None = None,
) -> APIRouter:
    router = APIRouter()
    session = Depends(authenticate)
    archive = archive or MediaArchive()
    key = secrets.token_bytes(32)
    video_readers = BoundedSemaphore(ACTIVE_VIDEO_READS)
    image_readers = BoundedSemaphore(PAGE_SIZE)

    def render(
        request: Request,
        name: str,
        admin: AuthenticatedWebSession,
        *,
        status: int = 200,
        **values: object,
    ) -> Response:
        return templates.TemplateResponse(
            request,
            name,
            {"csrf_token": admin.csrf_token, "byte_size": byte_size, **values},
            status_code=status,
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/media-review", response_class=HTMLResponse)
    def index(
        request: Request,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        try:
            entries = store.list()
            error = False
        except (ReviewStorageError, OSError):
            entries = []
            error = True
        assets = [
            asset
            for asset in entries
            if show == "all" or (show == "screenshots") == (asset.kind == "screenshot")
        ]
        last_page = max(1, (len(assets) + PAGE_SIZE - 1) // PAGE_SIZE)
        if page > last_page and not error:
            return RedirectResponse(
                "/media-review" + view_query(show, last_page), status_code=303
            )
        offset = (page - 1) * PAGE_SIZE
        return render(
            request,
            "media-review.html",
            admin,
            assets=assets[offset : offset + PAGE_SIZE],
            show=show,
            page=page,
            view_query=view_query(show, page),
            has_more=offset + PAGE_SIZE < len(assets),
            error=error,
            full=len(entries) >= SLOT_LIMIT
            or sum(asset.size for asset in entries) >= BYTE_LIMIT,
        )

    @router.get(
        "/media-review/{identifier}",
        response_class=HTMLResponse,
        name="media_review_detail",
    )
    def detail(
        request: Request,
        identifier: UUID,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        try:
            with store.directory() as directory:
                asset, file = store.open(directory, identifier)
                file.close()
            pinned = identifier in store.pins()
        except FileNotFoundError:
            return render(
                request,
                "media-review-detail.html",
                admin,
                status=404,
                asset=None,
                view_query=view_query(show, page),
            )
        except (ReviewStorageError, OSError) as error:
            raise HTTPException(503) from error
        return render(
            request,
            "media-review-detail.html",
            admin,
            asset=asset,
            pinned=pinned,
            archive_enabled=archive.config is not None,
            view_query=view_query(show, page),
        )

    @router.api_route(
        "/api/media-review/{identifier}/content",
        methods=["GET", "HEAD"],
        name="owner_media_bytes",
    )
    def content(
        request: Request,
        identifier: UUID,
        _admin: AuthenticatedWebSession = session,
        download: bool = False,
    ) -> Response:
        try:
            with store.directory() as directory:
                asset, file = store.open(directory, identifier, lock=fcntl.LOCK_SH)
        except FileNotFoundError as error:
            raise HTTPException(404) from error
        except (ReviewStorageError, OSError) as error:
            raise HTTPException(503) from error
        value = request.headers.get("range")
        try:
            first, last = media_range(value, asset.size)
        except ValueError:
            file.close()
            return Response(
                status_code=416, headers={"Content-Range": f"bytes */{asset.size}"}
            )
        size = last - first + 1
        headers = {
            "Cache-Control": "no-store",
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
            "Accept-Ranges": "bytes",
            "Content-Length": str(size),
            "ETag": f'"{asset.sha256}"',
            "Content-Disposition": (
                f'{"attachment" if download else "inline"}; filename="{asset.filename}"'
            ),
        }
        if value is not None:
            headers["Content-Range"] = f"bytes {first}-{last}/{asset.size}"

        token = request.cookies.get(cookie_name)

        async def chunks() -> AsyncIterator[bytes]:
            file.seek(HEADER + first)
            remaining = size
            recheck_at = time.monotonic() + 2
            while remaining:
                if time.monotonic() >= recheck_at:
                    if await asyncio.to_thread(resolve_session, token) is None:
                        return
                    recheck_at = time.monotonic() + 2
                chunk = file.read(min(65536, remaining))
                if not chunk:
                    raise OSError("Truncated review copy")
                remaining -= len(chunk)
                yield chunk

        status = 206 if value is not None else 200
        mime = "image/png" if asset.kind == "screenshot" else "video/mp4"
        if request.method == "HEAD":
            file.close()
            return Response(status_code=status, headers=headers, media_type=mime)
        readers = image_readers if asset.kind == "screenshot" else video_readers
        if not readers.acquire(blocking=False):
            file.close()
            return Response(
                status_code=429,
                headers={"Cache-Control": "no-store", "Retry-After": "2"},
            )
        return ReviewTransfer(
            chunks(), file, readers, status=status, mime=mime, headers=headers
        )

    def signature(payload: str, admin: AuthenticatedWebSession) -> str:
        return hmac.new(
            key, f"{admin.csrf_token}:{payload}".encode(), hashlib.sha256
        ).hexdigest()

    async def read_form(
        request: Request, admin: AuthenticatedWebSession, fields: set[str]
    ) -> dict[str, list[str]]:
        authorize_origin(request)
        content_type = request.headers.get("content-type", "").split(";", 1)[0]
        if content_type.lower() != "application/x-www-form-urlencoded":
            raise HTTPException(415)
        body = bytearray()
        try:
            async with asyncio.timeout(5):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_FORM_BYTES:
                        raise HTTPException(413)
                    body.extend(chunk)
            data = parse_qs(
                body.decode("ascii"),
                max_num_fields=PAGE_SIZE + 2,
                strict_parsing=True,
                keep_blank_values=True,
                errors="strict",
            )
        except TimeoutError as error:
            raise HTTPException(408) from error
        except (ValueError, ClientDisconnect) as error:
            raise HTTPException(400) from error
        csrf = data.get("csrf_token", [])
        if len(csrf) != 1 or len(csrf[0]) > 256 or not csrf[0].isascii():
            raise HTTPException(403)
        current = await asyncio.to_thread(
            resolve_session, request.cookies.get(cookie_name)
        )
        if current is None or current.csrf_token != admin.csrf_token:
            raise HTTPException(401)
        authorize_form(request, current, csrf[0])
        if data.keys() - fields - {"csrf_token"}:
            raise HTTPException(400)
        return data

    @router.post("/media-review/{identifier}/protection")
    async def protect(
        request: Request,
        identifier: UUID,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        form = await read_form(request, admin, {"pinned"})
        selected = form.get("pinned")
        if selected not in (["yes"], ["no"]):
            raise HTTPException(400)
        try:
            await asyncio.to_thread(store.set_pinned, identifier, selected == ["yes"])
        except (OSError, ReviewStorageError) as error:
            raise HTTPException(
                409, "Review copy protection could not be updated"
            ) from error
        return RedirectResponse(
            f"/media-review/{identifier.hex}" + view_query(show, page), status_code=303
        )

    @router.post("/media-review/{identifier}/export", response_class=HTMLResponse)
    async def export(
        request: Request,
        identifier: UUID,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        await read_form(request, admin, set())
        token = request.cookies.get(cookie_name)

        def publish() -> str:
            with store.directory() as directory:
                asset, file = store.open(directory, identifier, lock=fcntl.LOCK_SH)
            with file:
                file.seek(HEADER)
                category: Category = (
                    "screenshots" if asset.kind == "screenshot" else "recordings"
                )
                try:
                    archive.publish_stream(
                        category,
                        asset.id.hex,
                        asset.size,
                        asset.sha256,
                        file,
                        lambda: resolve_session(token) is not None,
                    )
                except ArchiveError as error:
                    archive.result(category, str(error))
                    return str(error)
                return "archive_published"

        try:
            result = await asyncio.to_thread(publish)
        except FileNotFoundError:
            raise HTTPException(404) from None
        except (OSError, ReviewStorageError):
            result = "archive_unavailable"
        return render(
            request,
            "media-export-result.html",
            admin,
            status=200 if result == "archive_published" else archive_status(result),
            result=ARCHIVE_MESSAGES.get(result),
            identifier=identifier.hex,
            view_query=view_query(show, page),
        )

    @router.post("/media-review/actions/preview", response_class=HTMLResponse)
    async def preview(
        request: Request,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        form = await read_form(request, admin, {"one", "selected"})
        one = form.get("one", [])
        identifiers_text = one or form.get("selected", [])
        if len(one) > 1 or any(
            not IDENTIFIER.fullmatch(value) for value in identifiers_text
        ):
            raise HTTPException(400)
        identifiers = [UUID(hex=value) for value in dict.fromkeys(identifiers_text)]
        if not 1 <= len(identifiers) <= PAGE_SIZE:
            return render(
                request,
                "media-review-confirm.html",
                admin,
                error="Select one or more review copies before continuing.",
                view_query=view_query(show, page),
            )
        try:
            assets: list[Asset] = []
            identities = {}
            with store.directory() as directory:
                for identifier in identifiers:
                    asset, file = store.open(directory, identifier)
                    with file:
                        observed = os.fstat(file.fileno())
                        identities[identifier.hex] = [
                            asset.sha256,
                            observed.st_dev,
                            observed.st_ino,
                        ]
                    assets.append(asset)
        except (ReviewStorageError, OSError):
            return render(
                request,
                "media-review-confirm.html",
                admin,
                error="A review copy is unavailable. Return and select again.",
                view_query=view_query(show, page),
            )
        packed = base64.urlsafe_b64encode(
            json.dumps(
                [int(time.time()) + CONFIRM_SECONDS, identities], separators=(",", ":")
            ).encode()
        ).decode()
        return render(
            request,
            "media-review-confirm.html",
            admin,
            assets=assets,
            token=f"{packed}.{signature(packed, admin)}",
            view_query=view_query(show, page),
        )

    @router.post("/media-review/actions/delete", response_class=HTMLResponse)
    async def delete(
        request: Request,
        admin: AuthenticatedWebSession = session,
        show: Filter = "all",
        page: ReviewPage = 1,
    ) -> Response:
        form = await read_form(request, admin, {"token"})
        tokens = form.get("token", [])
        if len(tokens) != 1 or len(tokens[0]) > 4096:
            raise HTTPException(400)
        token = tokens[0]
        payload, sep, supplied = token.partition(".")
        if (
            not sep
            or not re.fullmatch(r"[0-9a-f]{64}", supplied)
            or not hmac.compare_digest(supplied, signature(payload, admin))
        ):
            raise HTTPException(409, "Review confirmation is unavailable")
        expiry, identities = json.loads(base64.urlsafe_b64decode(payload))
        if not time.time() < expiry:
            raise HTTPException(409, "Review confirmation expired")
        try:
            await asyncio.to_thread(
                store.remove,
                {
                    UUID(hex=item): tuple(identity)
                    for item, identity in identities.items()
                },
            )
        except (ReviewStorageError, OSError):
            return render(
                request,
                "media-review-confirm.html",
                admin,
                status=409,
                error="A copy changed, is in use or is protected. Review again.",
                view_query=view_query(show, page),
            )
        return RedirectResponse(
            "/media-review" + view_query(show, page), status_code=303
        )

    return router
