"""Administrator-only protected entry for managed add-on credentials."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.templating import Jinja2Templates

from kodi_lab.application.mcp_administration import McpClientRead
from kodi_lab.auth.service import AuthenticatedWebSession, WebAuthenticationService
from kodi_lab.config import Settings
from kodi_lab.managed import RELEASES
from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.credential_vault import (
    ADMIN_DESTINATION_OPERATIONS,
    ADMIN_OPERATIONS,
    DESTINATION,
    DESTINATIONS,
)
from kodi_lab.managed.protocol import Document, Refusal

BODY_LIMIT = 4096


def protected_entry(request: Request, settings: Settings) -> bool:
    server = request.scope.get("server")
    if server is None or server[1] != settings.web_port:
        return False
    if settings.web_requires_https:
        return request.url.scheme == "https"
    if request.url.scheme != "http" or request.url.hostname != "127.0.0.1":
        return False
    return server[0] == "127.0.0.1" or settings.web_vault_loopback_published


async def form_fields(request: Request) -> dict[str, str]:
    if request.headers.get("content-type", "").split(";", 1)[0] != (
        "application/x-www-form-urlencoded"
    ):
        raise HTTPException(415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > BODY_LIMIT:
            raise HTTPException(413)
        body.extend(chunk)
    try:
        pairs = parse_qsl(
            body.decode("ascii"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=12,
            errors="strict",
        )
    except ValueError:
        raise HTTPException(400) from None
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise HTTPException(400)
    return fields


def vault_router(
    settings: Settings,
    broker: BrokerClient,
    templates: Jinja2Templates,
    auth: WebAuthenticationService,
    current_session: Callable[..., AuthenticatedWebSession],
    same_origin: Callable[[Request], None],
    clients: Callable[[], list[McpClientRead]],
) -> APIRouter:
    router = APIRouter()
    session = Depends(current_session)

    def render(
        request: Request,
        authenticated: AuthenticatedWebSession,
        *,
        error: str = "",
        review: Document | None = None,
    ) -> Response:
        protected = protected_entry(request, settings)
        vault = None
        choices = []
        if protected:
            try:
                vault = broker.request("admin", "vault_view", {})["result"]
            except Refusal:
                error = error or "credential_storage_unavailable"
            if vault is not None:
                choices = [
                    (
                        f"{client.id}/{credential.id}",
                        client.display_name,
                        str(credential.id),
                    )
                    for client in clients()
                    if client.enabled and client.managed_lab_role_version
                    for credential in client.credentials
                    if credential.status == "active"
                ]
        return templates.TemplateResponse(
            request,
            "credential-vault.html",
            {
                "csrf_token": authenticated.csrf_token,
                "protected": protected,
                "vault": vault,
                "error": error,
                "review": review,
                "clients": choices,
                "generations": RELEASES,
                "destinations": DESTINATIONS,
            },
            status_code=409 if error else 200,
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/credential-vault", response_class=HTMLResponse)
    def view(
        request: Request, authenticated: AuthenticatedWebSession = session
    ) -> Response:
        return render(request, authenticated)

    @router.post("/credential-vault", response_class=HTMLResponse)
    async def action(
        request: Request, authenticated: AuthenticatedWebSession = session
    ) -> Response:
        if not protected_entry(request, settings):
            raise HTTPException(403, "credential_entry_requires_protected_connection")
        same_origin(request)
        if request.url.query:
            raise HTTPException(400)
        fields = await form_fields(request)
        if not auth.csrf_matches(authenticated, fields.pop("csrf_token", None)):
            raise HTTPException(403)
        name = "vault_" + fields.pop("operation", "")
        if name in ADMIN_DESTINATION_OPERATIONS:
            fields.setdefault("setting", DESTINATION[1])
        if name in {"vault_grant", "vault_review"}:
            choice = fields.pop("consumer", "")
            client_id, separator, credential_id = choice.partition("/")
            candidates = (
                []
                if not separator
                else [
                    client
                    for client in await run_in_threadpool(clients)
                    if str(client.id) == client_id
                    and client.enabled
                    and client.managed_lab_role_version
                    and any(
                        str(key.id) == credential_id and key.status == "active"
                        for key in client.credentials
                    )
                ]
            )
            if len(candidates) != 1:
                raise HTTPException(400, "credential_client_unavailable")
            fields.update(
                client=client_id,
                credential=credential_id,
                authority=str(candidates[0].authority_revision),
            )
        if (
            name == "vault_view"
            or name not in ADMIN_OPERATIONS
            or set(fields) != set(ADMIN_OPERATIONS[name])
        ):
            raise HTTPException(400)
        try:
            reply = await run_in_threadpool(broker.request, "admin", name, fields)
        except Refusal as error:
            return await run_in_threadpool(
                render, request, authenticated, error=str(error)
            )
        if name == "vault_review" and isinstance(reply["result"], dict):
            return await run_in_threadpool(
                render, request, authenticated, review=reply["result"]
            )
        return RedirectResponse("/credential-vault", status_code=303)

    return router
