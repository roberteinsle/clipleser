"""Middleware for every request, and the approval page."""

import html
import time
from collections import deque
from datetime import datetime
from typing import ClassVar
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from clipleser import access, history
from clipleser.access import AccessVerifier
from clipleser.library import Library, parse_video_id
from clipleser.oauth import CONFIRM_PATH, LOOPBACK_HOSTS, OAuthProvider

# form-action also applies to the redirect that follows the form, so Claude has to be listed.
CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; "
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


TIME_ZONE = ZoneInfo("Europe/Berlin")
STATUS_PATH = "/status"
# Everything below these paths needs a valid Cloudflare Access signature.
PROTECTED = ("/authorize", STATUS_PATH)
SYMBOLS = {history.WAITING: "…", history.RUNNING: "▶", history.DONE: "✓", history.FAILED: "✗"}
REFRESH = '<meta http-equiv="refresh" content="10">'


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

    LIMITS: ClassVar = {"/register": 20, "/token": 60, "/authorize": 60, "/revoke": 20, "/mcp": 120}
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
        if self._is_over_limit((prefix if prefix in self.LIMITS else "", visitor)):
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


PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{head}
<title>Clipleser</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font: 1.0625rem/1.5 system-ui, sans-serif; max-width: 30rem; margin: 0 auto;
  padding: 3rem 1.25rem; }}
h1 {{ font-size: 1.5rem; }}
form {{ display: flex; gap: .75rem; margin-top: 2rem; }}
button {{ font: inherit; padding: .75rem 1.25rem; border-radius: .5rem; border: 1px solid;
  cursor: pointer; }}
ul {{ list-style: none; padding: 0; }}
li {{ padding: 1rem 0; border-top: 1px solid color-mix(in srgb, currentColor 25%, transparent); }}
li p {{ margin: .25rem 0 0; overflow-wrap: anywhere; }}
li a {{ color: inherit; display: inline-block; padding: .6rem 0; }}
small {{ font-size: .9rem; }}
button[value=ja] {{ background: #1f5fbf; border-color: #1f5fbf; color: #fff; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def _page(body: str, status: int = 200, head: str = "") -> Response:
    content = PAGE.format(body=body, head=head)
    return HTMLResponse(content, status, {"Cache-Control": "no-store"})


def _expired() -> Response:
    return _page(
        "<h1>Anfrage abgelaufen</h1><p>Bitte starte die Verbindung in Claude noch einmal.</p>", 400
    )


async def confirm(request: Request, provider: OAuthProvider, public_url: str) -> Response:
    if request.method == "POST":
        if request.headers.get("origin") != public_url:
            return _page("<h1>Abgelehnt</h1><p>Die Anfrage kam von einer anderen Seite.</p>", 403)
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
    note = ""
    if host in LOOPBACK_HOSTS:
        note = (
            "<p>Das ist ein Programm auf dem Rechner, an dem du gerade sitzt. Bestätige nur, "
            "wenn du die Verbindung eben selbst in Claude Code gestartet hast.</p>"
        )
    return _page(
        "<h1>Clipleser verbinden?</h1>"
        f"<p><strong>{html.escape(client.client_name or 'Unbekanntes Programm')}</strong> möchte "
        "TikTok-Videos über Clipleser auswerten.</p>"
        f"<p>Die Antwort geht an <strong>{html.escape(host)}</strong>.</p>{note}"
        f'<form method="post" action="{CONFIRM_PATH}">'
        f'<input type="hidden" name="request" value="{html.escape(request_id)}">'
        '<button name="antwort" value="ja">Verbinden</button>'
        '<button name="antwort" value="nein">Ablehnen</button></form>'
    )


def _status_entry(video_id: str, entry: dict) -> str:
    tiktok_id, mode = parse_video_id(video_id)
    when = datetime.fromtimestamp(entry["time"], TIME_ZONE).strftime("%d.%m.%Y, %H:%M Uhr")
    facts = [when, f"Modus {mode}"]
    if "seconds" in entry:
        facts.append(f"Dauer der Auswertung: {entry['seconds']} s")
    lines = [f"<strong>{SYMBOLS[entry['state']]} {entry['state'].capitalize()}</strong>"]
    if entry.get("error"):
        lines.append(f"<p>{html.escape(entry['error'])}</p>")
    title = ": ".join(filter(None, [entry.get("uploader"), entry.get("description")]))
    if title:
        lines.append(f"<p>{html.escape(title)}</p>")
    lines.append(f"<p><small>{' · '.join(facts)}</small></p>")
    lines.append(
        f'<a href="https://www.tiktok.com/@_/video/{tiktok_id}" rel="noreferrer">'
        "Video bei TikTok öffnen</a>"
    )
    return f"<li>{''.join(lines)}</li>"


def status(library: Library, retention_days: int) -> Response:
    entries = library.history.latest()
    if not entries:
        return _page(
            "<h1>Clipleser</h1><p>Noch keine Videos. Schick Claude einen TikTok-Link, dann "
            "erscheint er hier.</p>"
        )
    busy = any(entry["state"] in (history.WAITING, history.RUNNING) for _, entry in entries)
    items = "".join(_status_entry(video_id, entry) for video_id, entry in entries)
    return _page(
        f"<h1>Letzte Videos</h1><p>Einträge verschwinden nach {retention_days} Tagen.</p>"
        f"<ul>{items}</ul>",
        head=REFRESH if busy else "",
    )
