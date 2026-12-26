"""Photo posts. yt-dlp only offers their music, but the page it loads names the photos."""

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx2

from clipleser.errors import VideoError

logger = logging.getLogger(__name__)

PHOTOS_FOLDER = "photos"
# TikTok allows 35.
MAX_PHOTOS = 99
MAX_PHOTO_BYTES = 20 * 1024 * 1024

_DATA = re.compile(
    r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.DOTALL
)
_SCOPES = ("webapp.video-detail", "webapp.reflow.video.detail")
_IMAGE_HOST = re.compile(r"[a-z0-9.-]+\.tiktokcdn(?:-[a-z]+)?\.com", re.ASCII)
_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


@dataclass(frozen=True)
class PhotoPost:
    uploader: str | None
    description: str
    timestamp: int | None
    # One list per photo: the same image on several servers.
    photos: list[list[str]]


def find_post(folder: Path, tiktok_id: str) -> PhotoPost | None:
    """Read the pages yt-dlp saved. None for videos and for pages without usable data."""
    for page in sorted(folder.glob("*.dump")):
        match = _DATA.search(page.read_text(encoding="utf-8", errors="replace"))
        if not match:
            continue
        try:
            scopes = json.loads(match[1])["__DEFAULT_SCOPE__"]
            detail = next(scopes[name] for name in _SCOPES if name in scopes)
            item = detail["itemInfo"]["itemStruct"]
            if str(item["id"]) != tiktok_id or not item.get("imagePost"):
                continue
            post = item["imagePost"]
            title = (post.get("title") or "").strip()
            description = (item.get("desc") or "").strip()
            if title and title not in description:
                description = f"{title}\n{description}".strip()
            created = item.get("createTime")
            return PhotoPost(
                uploader=(item.get("author") or {}).get("uniqueId"),
                description=description,
                timestamp=int(created) if created else None,
                photos=[image["imageURL"]["urlList"] for image in post["images"]],
            )
        except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
            logger.warning("The page of %s has an unknown structure", tiktok_id)
    return None


def _is_allowed(url: str) -> bool:
    """The addresses come from a page, so they are checked like a link from outside."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and port in (None, 443)
        and "@" not in parts.netloc
        and _IMAGE_HOST.fullmatch(parts.hostname or "") is not None
    )


def _suffix(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def make_client() -> httpx2.Client:
    return httpx2.Client(timeout=20, follow_redirects=False, headers={"User-Agent": _USER_AGENT})


def _fetch(client: httpx2.Client, urls: list[str]) -> tuple[bytes, str]:
    """Return the photo and its file suffix, from the first server that delivers it."""
    for url in urls:
        host = urlsplit(url).netloc if _is_allowed(url) else None
        if host is None:
            logger.warning("Skipped a photo address outside of TikTok's image servers")
            continue
        try:
            with client.stream("GET", url) as response:
                if response.status_code != 200:
                    logger.warning("%s answered a photo with %s", host, response.status_code)
                    continue
                data = bytearray()
                for chunk in response.iter_bytes():
                    data += chunk
                    if len(data) > MAX_PHOTO_BYTES:
                        raise VideoError("Ein Foto des Beitrags ist zu groß.")
        except httpx2.HTTPError as error:
            logger.warning("%s did not deliver a photo: %r", host, error)
            continue
        if suffix := _suffix(data):
            return bytes(data), suffix
        logger.warning("%s sent an unknown image format", host)
    raise VideoError("TikTok hat ein Foto des Beitrags nicht geliefert. Versuch es später erneut.")


def download_photos(post: PhotoPost, folder: Path, max_bytes: int) -> None:
    """Save the originals as photos/001.jpg and so on. All or nothing."""
    if not post.photos:
        raise VideoError("Der Beitrag enthält keine Fotos.")
    if len(post.photos) > MAX_PHOTOS:
        raise VideoError(f"Der Beitrag hat mehr als {MAX_PHOTOS} Fotos.")
    target = folder / PHOTOS_FOLDER
    target.mkdir(exist_ok=True)
    total = 0
    with make_client() as client:
        for number, urls in enumerate(post.photos, 1):
            data, suffix = _fetch(client, urls)
            total += len(data)
            if total > max_bytes:
                raise VideoError(f"Die Fotos sind zusammen größer als {max_bytes // 1024**2} MB.")
            (target / f"{number:03d}.{suffix}").write_bytes(data)


def stored_photos(folder: Path) -> list[Path]:
    """The originals in their order. Empty for videos."""
    return sorted((folder / PHOTOS_FOLDER).glob("[0-9]*"))
