import asyncio
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from clipleser.access import AccessVerifier

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def is_valid(token):
    verifier = AccessVerifier("team.example.com", "aud")
    verifier._keys = SimpleNamespace(get_signing_key_from_jwt=lambda _token: KEY.public_key())
    return asyncio.run(verifier.is_valid(token))


def sign(key=KEY, **changes):
    now = int(time.time())
    claims = {"iss": "https://team.example.com", "aud": ["aud"], "iat": now, "exp": now + 60}
    return jwt.encode({**claims, **changes}, key, algorithm="RS256")


def test_accepts_signed_token():
    assert is_valid(sign())


@pytest.mark.parametrize(
    "token",
    [
        None,
        "",
        "garbage",
        sign(key=OTHER_KEY),
        sign(aud=["other"]),
        sign(iss="https://other.example.com"),
        sign(exp=int(time.time()) - 5),
        jwt.encode({"aud": "aud"}, None, algorithm="none"),
    ],
)
def test_rejects(token):
    assert not is_valid(token)
