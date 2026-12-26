"""Puts everything together. Start with: uvicorn --factory clipleser.app:create_app"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

import httpx2
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp

from clipleser import render
from clipleser.access import AccessVerifier
from clipleser.config import Settings
from clipleser.library import Library
from clipleser.oauth import CONFIRM_PATH, SCOPE, OAuthProvider
from clipleser.pages import register_pages
from clipleser.tools import INSTRUCTIONS, register_tools
from clipleser.web import (
    STATUS_PATH,
    RateLimit,
    RequireAccess,
    SecurityHeaders,
    confirm,
)


def create_app(
    settings: Settings | None = None,
    library: Library | None = None,
    verifier: AccessVerifier | None = None,
) -> ASGIApp:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    # Would log every request to TikTok, including the links.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    settings = settings or Settings.from_env()
    settings.videos_dir.mkdir(parents=True, exist_ok=True)
    library = library or Library(settings)
    verifier = verifier or AccessVerifier(settings.access_team_domain, settings.access_aud)
    provider = OAuthProvider(settings.oauth_file, settings.public_url, settings.mcp_url)
    client = httpx2.AsyncClient(timeout=10)

    server = MCPServer(
        "Clipleser",
        instructions=INSTRUCTIONS,
        auth_server_provider=provider,
        auth=AuthSettings(
            issuer_url=settings.public_url,
            resource_server_url=settings.mcp_url,
            required_scopes=[SCOPE],
            validate_token_resource=True,
            client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]
            ),
            revocation_options=RevocationOptions(enabled=True),
        ),
    )
    register_tools(server, library, client, settings.public_url)

    @server.custom_route("/health", methods=["GET"])
    async def health(_request: Request) -> Response:
        return JSONResponse({"status": "ok"})

    @server.custom_route(CONFIRM_PATH, methods=["GET", "POST"])
    async def confirm_page(request: Request) -> Response:
        return await confirm(request, provider, settings.public_url)

    @server.custom_route("/", methods=["GET"])
    async def start(_request: Request) -> Response:
        return RedirectResponse(STATUS_PATH, 303)

    server.custom_route("/assets/{path:path}", methods=["GET"])(render.asset)
    register_pages(server, library, provider, client, settings)

    app = server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[settings.host], allowed_origins=["https://claude.ai"]
        ),
    )
    _run_alongside(app, library, client)
    return SecurityHeaders(RateLimit(RequireAccess(app, verifier)))


def _run_alongside(app: Starlette, library: Library, client: httpx2.AsyncClient) -> None:
    """Extend the SDK's lifespan, which has to keep running for /mcp to work."""
    original = app.router.lifespan_context

    @contextlib.asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[object]:
        async with original(app) as state, client:
            maintenance = asyncio.create_task(library.run_maintenance())
            try:
                yield state
            finally:
                maintenance.cancel()
                library.close()

    app.router.lifespan_context = lifespan
