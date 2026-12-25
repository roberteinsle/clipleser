"""OAuth server for a single operator.

Clients register themselves, the operator approves each one on a page behind Cloudflare Access.
Tokens are stored as SHA-256 hashes only.
"""

import hashlib
import json
import logging
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import InvalidRedirectUriError, OAuthClientInformationFull, OAuthToken
from pydantic import AnyUrl

logger = logging.getLogger(__name__)

SCOPE = "videos"
CONFIRM_PATH = "/authorize/confirm"
CLAUDE_CALLBACK = "https://claude.ai/api/mcp/auth_callback"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1"}

ACCESS_TOKEN_SECONDS = 3600
REFRESH_TOKEN_SECONDS = 90 * 86400
CODE_SECONDS = 300
PENDING_SECONDS = 600
UNAPPROVED_CLIENT_SECONDS = 86400
MAX_PENDING = 100
MAX_UNAPPROVED_CLIENTS = 200


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _loopback_key(uri: str) -> tuple[str, str] | None:
    """Host and path of a Claude Code redirect. The port changes on every sign-in."""
    parts = urlsplit(uri)
    plain = not (parts.query or parts.fragment or "@" in parts.netloc)
    if parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS and plain:
        return (parts.hostname, parts.path) if parts.path == "/callback" else None
    return None


def is_allowed_redirect(uri: str) -> bool:
    return uri == CLAUDE_CALLBACK or _loopback_key(uri) is not None


class Client(OAuthClientInformationFull):
    def validate_redirect_uri(self, redirect_uri: AnyUrl | None) -> AnyUrl:
        if redirect_uri is not None:
            wanted = _loopback_key(str(redirect_uri))
            if wanted and wanted in {_loopback_key(str(uri)) for uri in self.redirect_uris or []}:
                return redirect_uri
        checked = super().validate_redirect_uri(redirect_uri)
        if not is_allowed_redirect(str(checked)):
            raise InvalidRedirectUriError("Redirect URI is not allowed")
        return checked


@dataclass(frozen=True)
class Connection:
    client_id: str
    name: str
    connected: float
    # When the client last fetched new tokens, which it does at least once an hour while in use.
    last_used: float


class OAuthProvider(OAuthAuthorizationServerProvider[AuthorizationCode, RefreshToken, AccessToken]):
    """All methods run on the event loop without awaiting in between, so they need no locks."""

    def __init__(self, path: Path, public_url: str, resource: str) -> None:
        self._path = path
        self._public_url = public_url
        self._resource = resource
        self._pending: dict[str, tuple[float, OAuthClientInformationFull, AuthorizationParams]] = {}
        self._codes: dict[str, AuthorizationCode] = {}
        # client_id -> {"info": ..., "approved": bool, "created": seconds}
        self._clients: dict[str, dict] = {}
        # token hash -> {"kind", "grant", "client_id", "scopes", "expires_at"}
        self._tokens: dict[str, dict] = {}
        if path.exists():
            state = json.loads(path.read_text(encoding="utf-8"))
            self._clients = state["clients"]
            self._tokens = state["tokens"]

    def _save(self) -> None:
        now = time.time()
        self._tokens = {k: v for k, v in self._tokens.items() if v["expires_at"] > now}
        self._clients = {
            k: v
            for k, v in self._clients.items()
            if v["approved"] or v["created"] > now - UNAPPROVED_CLIENT_SECONDS
        }
        temporary = self._path.with_suffix(".tmp")
        temporary.touch(mode=0o600)
        temporary.write_text(
            json.dumps({"clients": self._clients, "tokens": self._tokens}), encoding="utf-8"
        )
        temporary.replace(self._path)

    # Clients

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        entry = self._clients.get(client_id)
        return Client.model_validate(entry["info"]) if entry else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        uris = [str(uri) for uri in client_info.redirect_uris or []]
        if not uris or not all(is_allowed_redirect(uri) for uri in uris):
            raise RegistrationError("invalid_redirect_uri", "Only Claude may connect")
        unapproved = [k for k, v in self._clients.items() if not v["approved"]]
        if len(unapproved) >= MAX_UNAPPROVED_CLIENTS:
            oldest = min(unapproved, key=lambda key: self._clients[key]["created"])
            del self._clients[oldest]
        self._clients[client_info.client_id] = {
            "info": client_info.model_dump(mode="json", exclude_none=True),
            "approved": False,
            "created": time.time(),
        }
        self._save()

    # Approval by the operator

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        if params.resource and params.resource.rstrip("/") != self._resource:
            raise AuthorizeError("invalid_target", "Unknown resource")
        now = time.time()
        self._pending = {k: v for k, v in self._pending.items() if v[0] > now}
        if len(self._pending) >= MAX_PENDING:
            raise AuthorizeError("temporarily_unavailable", "Too many open requests")
        request_id = secrets.token_urlsafe(32)
        self._pending[request_id] = (now + PENDING_SECONDS, client, params)
        return f"{self._public_url}{CONFIRM_PATH}?request={request_id}"

    def pending(
        self, request_id: str
    ) -> tuple[OAuthClientInformationFull, AuthorizationParams] | None:
        entry = self._pending.get(request_id)
        return entry[1:] if entry and entry[0] > time.time() else None

    def finish(self, request_id: str, approved: bool) -> str | None:
        """Use up the request and return where the browser goes next."""
        request = self.pending(request_id)
        if request is None:
            return None
        del self._pending[request_id]
        client, params = request
        redirect_uri = str(params.redirect_uri)
        if not approved:
            return construct_redirect_uri(redirect_uri, error="access_denied", state=params.state)
        entry = self._clients.get(client.client_id)
        if entry is None:
            return None
        entry["approved"] = True
        self._save()

        now = time.time()
        self._codes = {k: v for k, v in self._codes.items() if v.expires_at > now}
        code = secrets.token_urlsafe(32)
        self._codes[_hash(code)] = AuthorizationCode(
            code=code,
            scopes=params.scopes or [SCOPE],
            expires_at=now + CODE_SECONDS,
            client_id=client.client_id,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self._resource,
        )
        logger.info("Approved client %s", client.client_id)
        return construct_redirect_uri(redirect_uri, code=code, state=params.state)

    # Overview for the operator

    def connections(self) -> list[Connection]:
        """Programs that can use Clipleser right now, the last used one first."""
        now = time.time()
        found: dict[str, float] = {}
        for token in self._tokens.values():
            if token["kind"] == "refresh" and token["expires_at"] > now:
                issued = token["expires_at"] - REFRESH_TOKEN_SECONDS
                found[token["client_id"]] = max(issued, found.get(token["client_id"], 0))
        connections = []
        for client_id, last_used in found.items():
            if entry := self._clients.get(client_id):
                on_web = CLAUDE_CALLBACK in entry["info"]["redirect_uris"]
                connections.append(
                    Connection(
                        client_id=client_id,
                        name="claude.ai" if on_web else "Claude Code",
                        connected=entry["created"],
                        last_used=last_used,
                    )
                )
        return sorted(connections, key=lambda connection: connection.last_used, reverse=True)

    def disconnect(self, client_id: str) -> None:
        self._clients.pop(client_id, None)
        self._tokens = {k: v for k, v in self._tokens.items() if v["client_id"] != client_id}
        self._codes = {k: v for k, v in self._codes.items() if v.client_id != client_id}
        self._save()
        logger.info("Disconnected client %s", client_id)

    # Tokens

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        return self._codes.get(_hash(authorization_code))

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        if self._codes.pop(_hash(authorization_code.code), None) is None:
            raise TokenError("invalid_grant", "authorization code does not exist")
        return self._issue(client.client_id, authorization_code.scopes, secrets.token_hex(16))

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> RefreshToken | None:
        entry = self._find(refresh_token, "refresh")
        if entry is None or entry["client_id"] != client.client_id:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=entry["client_id"],
            scopes=entry["scopes"],
            expires_at=entry["expires_at"],
            resource=self._resource,
        )

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        entry = self._tokens.pop(_hash(refresh_token.token), None)
        if entry is None:
            raise TokenError("invalid_grant", "refresh token does not exist")
        return self._issue(client.client_id, scopes, entry["grant"])

    async def load_access_token(self, token: str) -> AccessToken | None:
        entry = self._find(token, "access")
        if entry is None:
            return None
        return AccessToken(
            token=token,
            client_id=entry["client_id"],
            scopes=entry["scopes"],
            expires_at=entry["expires_at"],
            resource=self._resource,
        )

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        entry = self._tokens.get(_hash(token.token))
        if entry:
            grant = entry["grant"]
            self._tokens = {k: v for k, v in self._tokens.items() if v["grant"] != grant}
            self._save()

    def _find(self, token: str, kind: str) -> dict | None:
        entry = self._tokens.get(_hash(token))
        if entry and entry["kind"] == kind and entry["expires_at"] > time.time():
            return entry
        return None

    def _issue(self, client_id: str, scopes: list[str], grant: str) -> OAuthToken:
        now = int(time.time())
        issued = {}
        for kind, seconds in (("access", ACCESS_TOKEN_SECONDS), ("refresh", REFRESH_TOKEN_SECONDS)):
            issued[kind] = secrets.token_urlsafe(32)
            self._tokens[_hash(issued[kind])] = {
                "kind": kind,
                "grant": grant,
                "client_id": client_id,
                "scopes": scopes,
                "expires_at": now + seconds,
            }
        self._save()
        return OAuthToken(
            access_token=issued["access"],
            refresh_token=issued["refresh"],
            expires_in=ACCESS_TOKEN_SECONDS,
            scope=" ".join(scopes),
        )
