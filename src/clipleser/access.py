"""Checks the signature Cloudflare Access adds to every request it lets through."""

import asyncio
import logging

import jwt

logger = logging.getLogger(__name__)

HEADER = "cf-access-jwt-assertion"


class AccessVerifier:
    def __init__(self, team_domain: str, audience: str) -> None:
        self._issuer = f"https://{team_domain}"
        self._audience = audience
        self._keys = jwt.PyJWKClient(f"{self._issuer}/cdn-cgi/access/certs", timeout=8)

    async def is_valid(self, token: str | None) -> bool:
        if not token:
            return False
        try:
            key = await asyncio.to_thread(self._keys.get_signing_key_from_jwt, token)
            jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iat", "aud", "iss"]},
            )
        except jwt.PyJWTError as error:
            logger.warning("Rejected Cloudflare Access token: %s", error)
            return False
        return True
