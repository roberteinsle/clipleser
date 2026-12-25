import base64
import hashlib
import json
import re
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import ACCESS, PUBLIC_URL

from clipleser.app import create_app
from clipleser.oauth import CLAUDE_CALLBACK, is_allowed_redirect

VERIFIER = "v" * 60
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().strip("=")
FORM = {**ACCESS, "origin": PUBLIC_URL}


def register(web, redirect=CLAUDE_CALLBACK, method="none"):
    return web.post(
        "/register",
        json={
            "redirect_uris": [redirect],
            "client_name": "<b>Claude</b>",
            "token_endpoint_auth_method": method,
            "grant_types": ["authorization_code", "refresh_token"],
        },
    )


def authorize(web, client_id, redirect=CLAUDE_CALLBACK, headers=ACCESS, **changes):
    params = {
        "client_id": client_id,
        "redirect_uri": redirect,
        "response_type": "code",
        "code_challenge": CHALLENGE,
        "code_challenge_method": "S256",
        "state": "abc",
        "scope": "videos",
        "resource": f"{PUBLIC_URL}/mcp",
        **changes,
    }
    return web.get("/authorize", params=params, headers=headers)


def approve(web, location, answer="ja", headers=FORM):
    request_id = parse_qs(urlsplit(location).query)["request"][0]
    data = {"request": request_id, "antwort": answer}
    return web.post("/authorize/confirm", data=data, headers=headers)


def exchange(web, client_id, code, redirect=CLAUDE_CALLBACK, verifier=VERIFIER):
    return web.post(
        "/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "redirect_uri": redirect,
            "code_verifier": verifier,
        },
    )


def refresh(web, client_id, token):
    data = {"grant_type": "refresh_token", "client_id": client_id, "refresh_token": token}
    return web.post("/token", data=data)


def get_code(web, client_id, redirect=CLAUDE_CALLBACK):
    response = approve(web, authorize(web, client_id, redirect).headers["location"])
    assert response.status_code == 303
    query = parse_qs(urlsplit(response.headers["location"]).query)
    assert query["state"] == ["abc"]
    return query["code"][0]


def sign_in(web):
    client_id = register(web).json()["client_id"]
    return client_id, exchange(web, client_id, get_code(web, client_id)).json()


def list_tools(web, token=None):
    headers = {"accept": "application/json, text/event-stream"}
    if token:
        headers["authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    return web.post("/mcp", json=body, headers=headers)


def test_mcp_needs_a_token(web):
    response = list_tools(web)

    assert response.status_code == 401
    metadata = re.search(r'resource_metadata="([^"]+)"', response.headers["www-authenticate"])[1]
    resource = web.get(metadata).json()
    assert resource["resource"] == f"{PUBLIC_URL}/mcp"
    assert resource["authorization_servers"][0].rstrip("/") == PUBLIC_URL
    server = web.get("/.well-known/oauth-authorization-server").json()
    assert server["registration_endpoint"] == f"{PUBLIC_URL}/register"
    assert server["code_challenge_methods_supported"] == ["S256"]


@pytest.mark.parametrize("token", ["wrong", "", "' OR '1'='1", "x" * 5000])
def test_mcp_rejects_wrong_token(web, token):
    assert list_tools(web, token or " ").status_code == 401


def test_complete_sign_in(web):
    _, tokens = sign_in(web)

    response = list_tools(web, tokens["access_token"])

    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert names == {"video_lesen", "video_seite", "bild_gross"}
    assert list_tools(web, tokens["refresh_token"]).status_code == 401


@pytest.mark.parametrize("path", ["/authorize", "/authorize/confirm"])
@pytest.mark.parametrize("headers", [{}, {"cf-access-jwt-assertion": "forged"}])
def test_approval_needs_cloudflare_access(web, path, headers):
    assert web.get(path, headers=headers).status_code == 403
    assert web.post(path, headers={**headers, "origin": PUBLIC_URL}).status_code == 403


def test_approval_page_escapes_name_and_shows_target(web):
    location = authorize(web, register(web).json()["client_id"]).headers["location"]
    page = web.get(location, headers=ACCESS)

    assert "&lt;b&gt;Claude&lt;/b&gt;" in page.text
    assert "<b>" not in page.text
    assert "claude.ai</strong>" in page.text
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example.com"])
def test_approval_rejects_foreign_forms(web, origin):
    location = authorize(web, register(web).json()["client_id"]).headers["location"]
    headers = {**ACCESS, **({"origin": origin} if origin else {})}

    assert approve(web, location, headers=headers).status_code == 403
    assert approve(web, location).status_code == 303


def test_refusal_goes_back_to_claude(web):
    location = authorize(web, register(web).json()["client_id"]).headers["location"]
    target = approve(web, location, answer="nein").headers["location"]

    assert "error=access_denied" in target
    assert "code=" not in target


def test_approval_works_once(web):
    location = authorize(web, register(web).json()["client_id"]).headers["location"]

    assert approve(web, location).status_code == 303
    assert approve(web, location).status_code == 400


@pytest.mark.parametrize(
    ("uri", "allowed"),
    [
        (CLAUDE_CALLBACK, True),
        ("http://localhost:3118/callback", True),
        ("http://127.0.0.1/callback", True),
        ("https://evil.example.com/api/mcp/auth_callback", False),
        ("https://claude.ai/other", False),
        ("https://claude.ai.example.com/api/mcp/auth_callback", False),
        ("https://localhost/callback", False),
        ("http://localhost:3118/other", False),
        ("http://user@localhost/callback", False),
        ("http://localhost.example.com/callback", False),
    ],
)
def test_redirects(web, uri, allowed):
    assert is_allowed_redirect(uri) is allowed
    assert register(web, uri).status_code == (201 if allowed else 400)


def test_redirect_cannot_change_after_registration(web):
    client_id = register(web).json()["client_id"]

    for uri in ("https://evil.example.com/", "http://localhost:1/callback"):
        assert authorize(web, client_id, uri).status_code == 400


def test_claude_code_may_change_its_port(web):
    client_id = register(web, "http://localhost:3118/callback").json()["client_id"]
    redirect = "http://localhost:49152/callback"

    response = exchange(web, client_id, get_code(web, client_id, redirect), redirect)

    assert response.status_code == 200


def test_foreign_resource_is_refused(web):
    client_id = register(web).json()["client_id"]
    response = authorize(web, client_id, resource="https://other.example.com/mcp")

    assert "error=invalid_target" in response.headers["location"]


def test_code_needs_verifier_and_works_once(web):
    client_id = register(web).json()["client_id"]
    code = get_code(web, client_id)

    assert exchange(web, client_id, code, verifier="w" * 60).json()["error"] == "invalid_grant"
    assert exchange(web, client_id, code).status_code == 200
    assert exchange(web, client_id, code).json()["error"] == "invalid_grant"


def test_code_belongs_to_one_client(web):
    code = get_code(web, register(web).json()["client_id"])
    other = register(web).json()["client_id"]

    assert exchange(web, other, code).json()["error"] == "invalid_grant"


def test_refresh_rotates(web):
    client_id, first = sign_in(web)
    second = refresh(web, client_id, first["refresh_token"]).json()

    assert list_tools(web, second["access_token"]).status_code == 200
    assert refresh(web, client_id, first["refresh_token"]).json()["error"] == "invalid_grant"
    assert refresh(web, client_id, second["refresh_token"]).status_code == 200


def test_revocation_ends_the_whole_connection(web):
    client_id, tokens = sign_in(web)
    data = {"client_id": client_id, "token": tokens["refresh_token"]}

    assert web.post("/revoke", data=data).status_code == 200
    assert list_tools(web, tokens["access_token"]).status_code == 401


def test_expired_access_token(web, monkeypatch):
    _, tokens = sign_in(web)
    now = time.time()
    monkeypatch.setattr("clipleser.oauth.time.time", lambda: now + 3601)

    assert list_tools(web, tokens["access_token"]).status_code == 401


def test_tokens_survive_restart_and_are_hashed(web, settings, transcriber):
    from conftest import FakeVerifier
    from starlette.testclient import TestClient

    from clipleser.library import Library

    _, tokens = sign_in(web)
    stored = settings.oauth_file.read_text()
    assert tokens["access_token"] not in stored
    assert tokens["refresh_token"] not in stored
    assert len(json.loads(stored)["tokens"]) == 2
    assert settings.oauth_file.stat().st_mode & 0o077 == 0

    app = create_app(settings, Library(settings, transcriber), FakeVerifier())
    with TestClient(app, base_url=PUBLIC_URL) as restarted:
        assert list_tools(restarted, tokens["access_token"]).status_code == 200


def test_registration_is_rate_limited(web):
    codes = [register(web).status_code for _ in range(25)]

    assert codes[:20] == [201] * 20
    assert codes[20:] == [429] * 5


def test_health_and_unknown_paths(web):
    assert web.get("/health").json() == {"status": "ok"}
    assert web.get("/").headers["location"] == "/status"
    assert web.get("/unknown").status_code == 404
    assert web.get("/health").headers["x-frame-options"] == "DENY"


def test_browsers_send_the_origin_with_the_approval_form(web):
    # With "no-referrer" they send "Origin: null", and every approval would be refused.
    assert web.get("/health").headers["referrer-policy"] == "same-origin"


def test_many_visitors_do_not_lock_out_others(web, monkeypatch):
    monkeypatch.setattr("clipleser.web.RateLimit.MAX_VISITORS", 3)
    codes = [
        web.get("/authorize", headers={"cf-connecting-ip": f"192.0.2.{i}"}).status_code
        for i in range(10)
    ]

    assert codes == [403] * 10


def test_foreign_host_header_is_refused(web):
    _, tokens = sign_in(web)
    headers = {"authorization": f"Bearer {tokens['access_token']}", "host": "evil.example.com"}

    assert web.post("/mcp", json={}, headers=headers).status_code == 421
