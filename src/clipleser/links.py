"""Fetches TikTok links only, so nobody can make the app fetch other addresses.

Links to the own archive are read, never fetched.
"""

import re
from urllib.parse import urljoin, urlsplit

import httpx2

from clipleser.errors import VideoError

PAGE_HOSTS = {"www.tiktok.com", "tiktok.com", "m.tiktok.com"}
SHORT_HOSTS = {"vm.tiktok.com", "vt.tiktok.com"}
MAX_REDIRECTS = 5
MAX_URL_LENGTH = 2000

_VIDEO_PATH = re.compile(r"/(?:@[^/]*|share|v|embed)(?:/video)?/(\d{5,25})(?:\.html)?/?", re.ASCII)
_PHOTO_PATH = re.compile(r"/@[^/]*/photo/(\d{5,25})/?", re.ASCII)
_SHORT_PATH = re.compile(r"/t/\w+/?", re.ASCII)
_ARCHIVE_PATH = re.compile(r"/status/(\d{5,25})/?", re.ASCII)


def archive_video_id(url: str, public_url: str) -> str | None:
    """Return the TikTok ID from a link to the own archive, None for any other link."""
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


def check_host(url: str) -> tuple[str, str]:
    """Return host and path of an allowed URL, otherwise raise."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise VideoError("Das ist kein gültiger Link.") from None
    host = (parts.hostname or "").lower()
    allowed = host in PAGE_HOSTS | SHORT_HOSTS
    if parts.scheme != "https" or not allowed or port not in (None, 443) or "@" in parts.netloc:
        raise VideoError("Erlaubt sind nur https-Links von TikTok.")
    return host, parts.path


async def resolve_video_id(url: str, client: httpx2.AsyncClient) -> str:
    """Return the numeric TikTok ID. Short links are followed hop by hop, each hop is checked."""
    url = url.strip()
    if len(url) > MAX_URL_LENGTH:
        raise VideoError("Der Link ist zu lang.")
    for _ in range(MAX_REDIRECTS + 1):
        host, path = check_host(url)
        if host in PAGE_HOSTS:
            if match := _VIDEO_PATH.fullmatch(path) or _PHOTO_PATH.fullmatch(path):
                return match.group(1)
            if not _SHORT_PATH.fullmatch(path):
                raise VideoError("Der Link führt nicht zu einem einzelnen TikTok-Beitrag.")
        try:
            # Same request as yt-dlp uses for short links.
            response = await client.head(
                url, headers={"User-Agent": "facebookexternalhit/1.1"}, follow_redirects=False
            )
        except httpx2.HTTPError:
            raise VideoError("TikTok hat auf den Kurzlink nicht geantwortet.") from None
        location = response.headers.get("location")
        if not response.is_redirect or not location:
            raise VideoError("Der Kurzlink führt zu keinem Video. Vielleicht wurde es gelöscht.")
        url = urljoin(url, location)
    raise VideoError("Der Kurzlink leitet zu oft weiter.")
