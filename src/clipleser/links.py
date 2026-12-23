"""Accepts TikTok links only, so nobody can make the app fetch other addresses."""

import re
from urllib.parse import urljoin, urlsplit

import httpx2

from clipleser.errors import VideoError

PAGE_HOSTS = {"www.tiktok.com", "tiktok.com", "m.tiktok.com"}
SHORT_HOSTS = {"vm.tiktok.com", "vt.tiktok.com"}
MAX_REDIRECTS = 5
MAX_URL_LENGTH = 2000

_VIDEO_PATH = re.compile(r"/(?:@[^/]*|share|v|embed)(?:/video)?/(\d{5,25})(?:\.html)?/?", re.ASCII)
_PHOTO_PATH = re.compile(r"/@[^/]*/photo/\d+/?", re.ASCII)
_SHORT_PATH = re.compile(r"/t/\w+/?", re.ASCII)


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
            if match := _VIDEO_PATH.fullmatch(path):
                return match.group(1)
            if _PHOTO_PATH.fullmatch(path):
                raise VideoError("Foto-Beiträge kann Clipleser nicht auswerten, nur Videos.")
            if not _SHORT_PATH.fullmatch(path):
                raise VideoError("Der Link führt nicht zu einem einzelnen TikTok-Video.")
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
