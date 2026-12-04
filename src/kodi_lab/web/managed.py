"""Administrator routes to the same managed broker used by MCP."""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import time
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, suppress
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask
from starlette.templating import Jinja2Templates

from kodi_lab.auth.service import AuthenticatedWebSession, WebAuthenticationService
from kodi_lab.managed import RELEASES
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import VERSION_SCOPED, Refusal
from kodi_lab.managed.recording import RECORDING_ID
from kodi_lab.managed.snapshots import SNAPSHOT_ERRORS
from kodi_lab.media_archive import ArchiveError, MediaArchive

from .archive import archive_response
from .managed_view import stream_view

WEB_OPERATIONS = frozenset(
    {
        "managed_prepare",
        "managed_start",
        "managed_network_access",
        "managed_public_repository_select",
        "managed_public_catalog",
        "managed_public_install",
        "managed_stop",
        "managed_reset",
        "managed_take_control",
        "managed_release",
        "managed_recover",
        "managed_navigate",
        "snapshot_save",
        "snapshot_load",
        "snapshot_delete",
    }
)


class ManagedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(max_length=32)
    arguments: dict[str, str] = Field(default_factory=dict, max_length=4)


class SampleLibrarySetup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack: str = Field(max_length=24)
    profile: str = Field(pattern=r"^[0-9a-f]{32}$")


class StartRecording(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preset: str = Field(max_length=24)
    incarnation: str = Field(pattern=r"^[0-9a-f]{64}$")


def managed_router(
    broker: BrokerClient,
    templates: Jinja2Templates,
    current_session: Callable[..., AuthenticatedWebSession],
    mutation_session: Callable[..., AuthenticatedWebSession],
    *,
    resolve_session: Callable[[str | None], AuthenticatedWebSession | None],
    recheck_passive_session: Callable[[str | None], AuthenticatedWebSession | None],
    cookie_name: str,
    same_origin: Callable[[WebSocket], bool],
    require_https: bool,
    archive: MediaArchive | None = None,
) -> APIRouter:
    router = APIRouter()
    session = Depends(current_session)
    mutation = Depends(mutation_session)
    archive = archive or MediaArchive()

    @router.get("/managed-kodi", response_class=HTMLResponse, name="managed_kodi_page")
    def page(
        request: Request,
        generation: str = "omega",
        authenticated: AuthenticatedWebSession = session,
    ) -> Response:
        require_version(generation)
        versions = {
            key: f"{key.title()} {major}.{minor}"
            + (" RC2 (Preview)" if key == "piers" else "")
            for key, (major, minor) in RELEASES.items()
        }
        return templates.TemplateResponse(
            request,
            "managed-kodi.html",
            {
                "csrf_token": authenticated.csrf_token,
                "archive_recording": archive.config is not None,
                "archive_recording_auto": archive.automatic("recordings"),
                "generation": generation,
                "versions": versions,
            },
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/api/managed-kodi/{version}")
    def status(
        version: str,
        _admin: AuthenticatedWebSession = session,
        include_snapshots: Literal["true", "false"] = "true",
    ) -> Response:
        require_version(version)
        try:
            result = broker.request("admin", "managed_status", scope(version))["result"]
            if include_snapshots == "false" or (
                isinstance(result, dict)
                and result.get("state") in {"starting", "stopping"}
            ):
                return JSONResponse(
                    {"profile": result}, headers={"Cache-Control": "no-store"}
                )
        except Refusal as exc:
            return refused(exc)
        try:
            saved = broker.request(
                "admin", "snapshot_list", {"include_capacity": "true"}
            )["result"]
        except Refusal:
            saved = None
        return JSONResponse(
            {
                "profile": result,
                **(
                    saved if isinstance(saved, dict) else {"snapshot_unavailable": True}
                ),
            },
            headers={"Cache-Control": "no-store"},
        )

    @router.post("/api/managed-kodi/{version}/actions")
    def action(
        version: str,
        action: ManagedAction,
        _admin: AuthenticatedWebSession = mutation,
    ) -> Response:
        require_version(version)
        if "generation" in action.arguments:
            raise HTTPException(400, "Use the managed runtime in the route")
        if action.operation not in WEB_OPERATIONS:
            raise HTTPException(404, "Unknown managed action")
        try:
            result = broker.request(
                "admin",
                action.operation,
                {**action.arguments, **scope(version)}
                if action.operation in VERSION_SCOPED
                else action.arguments,
            )
        except Refusal as exc:
            return refused(exc)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.get("/api/managed-kodi/{version}/external-repositories")
    def external_repositories(
        version: str, _admin: AuthenticatedWebSession = session
    ) -> Response:
        require_version(version)
        try:
            result = broker.request(
                "admin", "managed_public_repository_status", scope(version)
            )["result"]
        except Refusal as exc:
            return refused(exc)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.get("/api/managed-kodi/{version}/sample-library")
    def check_sample_library(
        version: str, _admin: AuthenticatedWebSession = session
    ) -> Response:
        require_version(version)
        try:
            result = broker.request(
                "admin", "sample_media_check", {"generation": version}
            )
        except Refusal as exc:
            return refused(exc)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.post("/api/managed-kodi/{version}/sample-library")
    def setup_sample_library(
        version: str,
        choice: SampleLibrarySetup,
        _admin: AuthenticatedWebSession = mutation,
    ) -> Response:
        require_version(version)
        try:
            result = broker.request(
                "admin",
                "sample_media_setup",
                {"pack": choice.pack, "generation": version, "profile": choice.profile},
            )
        except Refusal as exc:
            return refused(exc)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.get("/api/managed-kodi/{version}/screen")
    def screen(
        version: str,
        _admin: AuthenticatedWebSession = session,
    ) -> Response:
        require_version(version)
        try:
            result = broker.request("admin", "managed_screen", scope(version))["result"]
            if not isinstance(result, dict) or not isinstance(result.get("png"), str):
                raise Refusal("managed_screenshot_unavailable")
            image = base64.b64decode(result["png"], validate=True)
        except (Refusal, binascii.Error) as exc:
            return refused(exc)
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(502, "Invalid managed screenshot")
        return Response(
            image, media_type="image/png", headers={"Cache-Control": "no-store"}
        )

    recording_tasks: set[asyncio.Task[None]] = set()

    def identity(request: Request) -> tuple[str, str]:
        token = request.cookies.get(cookie_name)
        if token is None:
            raise HTTPException(401)
        return token, WebAuthenticationService.token_digest(token)

    async def publish_recording(
        token: str, credential: str, version: str, recording: str, *, wait: bool = False
    ) -> str:
        if archive.config is None:
            raise ArchiveError("archive_disabled")
        try:
            async with asyncio.timeout(68):
                for _ in range(12 if wait else 1):
                    if await asyncio.to_thread(recheck_passive_session, token) is None:
                        raise ArchiveError("archive_authority_lost")
                    response = await asyncio.to_thread(
                        broker.request,
                        "admin",
                        "web_recording_status",
                        {
                            "generation": version,
                            "credential": credential,
                            "recording": recording,
                        },
                    )
                    result = response["result"]
                    if not isinstance(result, dict):
                        raise ArchiveError("archive_integrity")
                    own = result.get("own")
                    if isinstance(own, dict) and own.get("state") == "ready":
                        break
                    if (
                        not wait
                        or not isinstance(own, dict)
                        or own.get("state")
                        not in {"starting", "recording", "finalizing"}
                    ):
                        raise ArchiveError("archive_recording_unavailable")
                    await asyncio.sleep(1)
                else:
                    raise ArchiveError("archive_recording_unavailable")
                digest = own.get("sha256")
                if own.get("recording") != recording or not isinstance(digest, str):
                    raise ArchiveError("archive_integrity")
                async with broker.download(
                    "admin", credential, recording, web=True
                ) as (reader, size):
                    if own.get("bytes") != size:
                        raise ArchiveError("archive_integrity")
                    with archive.stage("recordings", recording, size, digest) as stage:
                        remaining = size
                        while remaining:
                            data = await reader.read(min(65536, remaining))
                            if not data:
                                break
                            stage.write(data)
                            remaining -= len(data)
                        return stage.publish(
                            lambda: recheck_passive_session(token) is not None
                        )
        except (Refusal, TimeoutError) as error:
            raise ArchiveError("archive_recording_unavailable") from error

    async def renew(token: str, credential: str, version: str, recording: str) -> None:
        try:
            while True:
                await asyncio.sleep(2)
                if await asyncio.to_thread(recheck_passive_session, token) is None:
                    return
                await asyncio.to_thread(
                    broker.request,
                    "admin",
                    "web_recording_renew",
                    {"credential": credential, "recording": recording},
                )
        except Refusal as error:
            if str(error) == "managed_recording_not_active" and archive.automatic(
                "recordings"
            ):
                try:
                    await publish_recording(
                        token, credential, version, recording, wait=True
                    )
                except ArchiveError as failure:
                    archive.result("recordings", str(failure))
                finally:
                    with suppress(Refusal):
                        await asyncio.to_thread(
                            broker.request,
                            "admin",
                            "web_recording_archive_done",
                            {"credential": credential, "recording": recording},
                        )
        except Exception:
            logging.getLogger(__name__).warning(
                "Web recording authority check unavailable"
            )

    @router.post("/api/managed-kodi/{version}/recordings/{recording}/export")
    async def export_recording(
        request: Request,
        version: str,
        recording: str,
        _admin: AuthenticatedWebSession = mutation,
    ) -> Response:
        require_version(version)
        require_recording(recording)
        token, credential = identity(request)
        try:
            filename = await publish_recording(token, credential, version, recording)
        except ArchiveError as error:
            archive.result("recordings", str(error))
            return archive_response(str(error))
        return JSONResponse(
            {"filename": filename}, headers={"Cache-Control": "no-store"}
        )

    @router.get("/api/managed-kodi/{version}/recording")
    def recording_status(
        request: Request,
        version: str,
        recording: str | None = None,
    ) -> Response:
        require_version(version)
        token, credential = identity(request)
        if recheck_passive_session(token) is None:
            raise HTTPException(401)
        arguments = {"generation": version, "credential": credential}
        if recording is not None:
            require_recording(recording)
            arguments["recording"] = recording
        try:
            result = broker.request(
                "admin",
                "web_recording_status",
                arguments,
            )["result"]
        except Refusal as error:
            return refused(error)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.post("/api/managed-kodi/{version}/recording")
    async def start_recording(
        request: Request,
        version: str,
        form: StartRecording,
        _admin: AuthenticatedWebSession = mutation,
    ) -> Response:
        require_version(version)
        token, credential = identity(request)
        try:
            reply = await asyncio.to_thread(
                broker.request,
                "admin",
                "web_recording_start",
                {
                    "generation": version,
                    "credential": credential,
                    "preset": form.preset,
                    "incarnation": form.incarnation,
                    **({"archive": "yes"} if archive.automatic("recordings") else {}),
                },
            )
            result = reply["result"]
            if not isinstance(result, dict) or not isinstance(
                result.get("recording"), str
            ):
                raise Refusal("operation_outcome_unconfirmed")
        except Refusal as error:
            return refused(error)
        task = asyncio.create_task(
            renew(token, credential, version, result["recording"])
        )
        recording_tasks.add(task)
        task.add_done_callback(recording_tasks.discard)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.post("/api/managed-recordings/{recording}/stop")
    def stop_recording(
        request: Request,
        recording: str,
        _admin: AuthenticatedWebSession = mutation,
    ) -> Response:
        require_recording(recording)
        _, credential = identity(request)
        try:
            result = broker.request(
                "admin",
                "web_recording_stop",
                {"credential": credential, "recording": recording},
            )["result"]
        except Refusal as error:
            return recording_refused(error)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @router.get("/api/managed-recordings/{recording}/download")
    async def download_recording(
        request: Request,
        recording: str,
        _admin: AuthenticatedWebSession = session,
    ) -> Response:
        require_recording(recording)
        token, credential = identity(request)
        upstream = AsyncExitStack()
        try:
            reader, size = await upstream.enter_async_context(
                broker.download("admin", credential, recording, web=True)
            )
        except Refusal as error:
            return recording_refused(error)

        async def chunks() -> AsyncIterator[bytes]:
            remaining = size
            recheck_at = time.monotonic() + 2
            async with upstream, asyncio.timeout(60):
                while remaining:
                    if time.monotonic() >= recheck_at:
                        if (
                            await asyncio.to_thread(recheck_passive_session, token)
                            is None
                        ):
                            return
                        recheck_at = time.monotonic() + 2
                    data = await reader.read(min(65536, remaining))
                    if not data:
                        return
                    remaining -= len(data)
                    yield data

        filename = f"kodi-recording-{recording}.mp4"
        return StreamingResponse(
            chunks(),
            media_type="video/mp4",
            headers={
                "Content-Length": str(size),
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
            background=BackgroundTask(upstream.aclose),
        )

    @router.websocket("/api/managed-kodi/{version}/view")
    async def viewer(websocket: WebSocket, version: str) -> None:
        if version not in RELEASES:
            await websocket.close(code=4404)
            return
        await stream_view(
            websocket,
            broker,
            resolve_session,
            cookie_name,
            same_origin,
            require_https,
            recheck_passive_session=recheck_passive_session,
            generation=version,
        )

    return router


def scope(version: str) -> dict[str, str]:
    return {"generation": version} if version != "omega" else {}


def require_version(version: str) -> None:
    if version not in RELEASES:
        raise HTTPException(404, "Managed runtime is unavailable")


def require_recording(recording: str) -> None:
    if not RECORDING_ID.fullmatch(recording):
        raise HTTPException(404)


def recording_refused(error: Refusal) -> JSONResponse:
    code = str(error)
    if code == "managed_recording_not_found":
        return JSONResponse(
            {"code": code}, status_code=404, headers={"Cache-Control": "no-store"}
        )
    if code == "managed_recording_download_busy":
        return JSONResponse(
            {"code": code}, status_code=429, headers={"Cache-Control": "no-store"}
        )
    return refused(error)


def refused(error: Exception) -> JSONResponse:
    code = (
        str(error) if isinstance(error, Refusal) else "managed_screenshot_unavailable"
    )
    status = 503 if code == "operation_outcome_unconfirmed" else 409
    return JSONResponse(
        {
            "code": code,
            **({"message": SNAPSHOT_ERRORS[code]} if code in SNAPSHOT_ERRORS else {}),
        },
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )
