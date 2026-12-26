"""Middleware for every request, and the approval page for new connections."""

import time
from collections import deque
from typing import ClassVar
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import PlainTextResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from clipleser import access, render
from clipleser.access import AccessVerifier
from clipleser.oauth import CONFIRM_PATH, LOOPBACK_HOSTS, OAuthProvider

# form-action also applies to the redirect that follows the form, so Claude has to be listed.
CSP = (
    "default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self'; "
    "connect-src 'self'; manifest-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
    "form-action 'self' https://claude.ai http://localhost:* http://127.0.0.1:*"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "Strict-Transport-Security": "max-age=31536000",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    # Not "no-referrer": browsers would then send "Origin: null" with the approval form.
    "Referrer-Policy": "same-origin",
}

STATUS_PATH = "/status"
# Everything below these paths needs a valid Cloudflare Access signature.
PROTECTED = ("/authorize", STATUS_PATH)


class SecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(SECURITY_HEADERS)
            await send(message)

        await self.app(scope, receive, send_with_headers if scope["type"] == "http" else send)


class RateLimit:
    """Requests per minute and visitor, separately for each path prefix."""

    LIMITS: ClassVar = {
        "/register": 20,
        "/token": 60,
        "/authorize": 60,
        "/revoke": 20,
        "/mcp": 120,
        # One page of the archive loads up to 90 images.
        "/status": 900,
        "POST /status": 60,
        "/assets": 300,
    }
    DEFAULT = 120
    MAX_VISITORS = 5000

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._hits: dict[tuple[str, str], deque[float]] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)
        prefix = "/" + scope["path"].split("/")[1]
        client = scope.get("client")
        visitor = Headers(scope=scope).get("cf-connecting-ip") or (client[0] if client else "")
        group = f"{scope['method']} {prefix}"
        group = group if group in self.LIMITS else prefix if prefix in self.LIMITS else ""
        if self._is_over_limit((group, visitor)):
            response = PlainTextResponse("Zu viele Anfragen", 429, {"Retry-After": "60"})
            return await response(scope, receive, send)
        await self.app(scope, receive, send)

    def _is_over_limit(self, key: tuple[str, str]) -> bool:
        now = time.monotonic()
        # Reinserting keeps the dict sorted by last visit. The longest absent visitor is dropped
        # when it is full, so a flood of addresses cannot lock everybody else out.
        hits = self._hits.pop(key, None) or deque()
        if len(self._hits) >= self.MAX_VISITORS:
            del self._hits[next(iter(self._hits))]
        self._hits[key] = hits
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= self.LIMITS.get(key[0], self.DEFAULT):
            return True
        hits.append(now)
        return False


class RequireAccess:
    """Lets nobody reach the protected paths without going through Cloudflare Access."""

    def __init__(self, app: ASGIApp, verifier: AccessVerifier) -> None:
        self.app = app
        self._verifier = verifier

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith(PROTECTED):
            token = Headers(scope=scope).get(access.HEADER)
            if not await self._verifier.is_valid(token):
                response = PlainTextResponse("Nur über Cloudflare Access erreichbar", 403)
                return await response(scope, receive, send)
        await self.app(scope, receive, send)


def is_same_origin(request: Request, public_url: str) -> bool:
    """Forms are only accepted from our own pages, never from another site."""
    return request.headers.get("origin") == public_url


def _message(title: str, text: str, status: int) -> Response:
    return render.page("confirm.html", status, title=title, text=text, request_id=None)


def _expired() -> Response:
    return _message("Anfrage abgelaufen", "Bitte starte die Verbindung in Claude noch einmal.", 400)


async def confirm(request: Request, provider: OAuthProvider, public_url: str) -> Response:
    if request.method == "POST":
        if not is_same_origin(request, public_url):
            return _message("Abgelehnt", "Die Anfrage kam von einer anderen Seite.", 403)
        form = await request.form(max_files=0, max_fields=5)
        target = provider.finish(str(form.get("request", "")), form.get("antwort") == "ja")
        return (
            RedirectResponse(target, 303, {"Cache-Control": "no-store"}) if target else _expired()
        )

    request_id = request.query_params.get("request", "")
    pending = provider.pending(request_id)
    if pending is None:
        return _expired()
    client, params = pending
    host = urlsplit(str(params.redirect_uri)).hostname or ""
    return render.page(
        "confirm.html",
        title="Clipleser verbinden?",
        client_name=client.client_name or "Unbekanntes Programm",
        host=host,
        is_local=host in LOOPBACK_HOSTS,
        request_id=request_id,
        action=CONFIRM_PATH,
    )
