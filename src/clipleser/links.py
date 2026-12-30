"""Accepts links of the known platforms only, so nobody can make the app fetch other addresses.

Links to the own archive are read, never fetched.
"""

import re
from urllib.parse import SplitResult, urljoin, urlsplit

import httpx2

from clipleser.errors import VideoError
from clipleser.sources import ID_PATTERN, NAMES, Source, source_for

MAX_REDIRECTS = 5
MAX_URL_LENGTH = 2000

_ARCHIVE_PATH = re.compile(rf"/status/({ID_PATTERN})/?", re.ASCII)
_LOGIN_PATH = re.compile(r"/(?:accounts/)?login\b", re.ASCII)


def archive_video_id(url: str, public_url: str) -> str | None:
    """Return the ID from a link to the own archive, None for any other link."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if f"{parts.scheme}://{parts.netloc.lower()}" != public_url.lower():
        return None
    if match := _ARCHIVE_PATH.fullmatch(parts.path):
        return match.group(1)
    raise VideoError(
        "Der Clipleser-Link führt nicht zu einem einzelnen Video. Klick das Video im Archiv an "
        "und kopiere dann die Adresse."
    )


def check_host(url: str) -> tuple[Source, SplitResult]:
    """Return the platform and the parts of an allowed URL, otherwise raise."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise VideoError("Das ist kein gültiger Link.") from None
    source = source_for((parts.hostname or "").lower())
    if parts.scheme != "https" or not source or port not in (None, 443) or "@" in parts.netloc:
        raise VideoError(f"Erlaubt sind nur https-Links von {NAMES}.")
    return source, parts


async def resolve_post_id(url: str, client: httpx2.AsyncClient) -> str:
    """Return the ID for the archive. Short links are followed hop by hop, each hop is checked."""
    url = url.strip()
    if len(url) > MAX_URL_LENGTH:
        raise VideoError("Der Link ist zu lang.")
    for _ in range(MAX_REDIRECTS + 1):
        source, parts = check_host(url)
        host = (parts.hostname or "").lower()
        if not source.is_short(host, parts.path):
            if post_id := source.find_id(parts.path, parts.query):
                return post_id
            if _LOGIN_PATH.match(parts.path):
                raise VideoError(
                    f"{source.name} verlangt für diesen Link eine Anmeldung. Öffne das Video im "
                    "Browser und kopiere dort die Adresse."
                )
            raise VideoError(f"Der Link führt nicht zu einem einzelnen {source.name}-Beitrag.")
        try:
            # Same request as yt-dlp uses for short links.
            response = await client.head(
                url, headers={"User-Agent": "facebookexternalhit/1.1"}, follow_redirects=False
            )
        except httpx2.HTTPError:
            raise VideoError(f"{source.name} hat auf den Kurzlink nicht geantwortet.") from None
        location = response.headers.get("location")
        if not response.is_redirect or not location:
            raise VideoError("Der Kurzlink führt zu keinem Video. Vielleicht wurde es gelöscht.")
        url = urljoin(url, location)
    raise VideoError("Der Kurzlink leitet zu oft weiter.")
