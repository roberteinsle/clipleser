"""The platforms videos may come from: their addresses, their IDs and how to call them.

TikTok IDs are plain numbers, as they were before other platforms came along. All others carry a
prefix, because a Facebook number could also be a TikTok number.
"""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs


@dataclass(frozen=True)
class Source:
    name: str
    # Start of the IDs in the archive, empty for TikTok.
    prefix: str
    # What follows the prefix.
    id_pattern: str
    page_hosts: frozenset[str]
    # Paths of a single post. The first group is the ID.
    paths: tuple[str, ...]
    # Address of a post, without the prefix.
    address: str
    # Names of the yt-dlp extractors that may be used, nothing else.
    extractors: str
    # Hosts and paths that only redirect to a post.
    short_hosts: frozenset[str] = frozenset()
    short_paths: tuple[str, ...] = ()
    # Paths that carry the ID in a parameter named v.
    query_paths: tuple[str, ...] = ()
    # Field with the account. A handle is written with @, a display name is not.
    account_field: str = "uploader"
    has_handles: bool = False
    # Only where the title says more than the beginning of the description.
    has_titles: bool = False

    def url(self, post_id: str) -> str:
        return self.address.format(post_id.removeprefix(self.prefix))

    def find_id(self, path: str, query: str) -> str | None:
        """Return the ID for the archive, None when the address is not a single post."""
        found = None
        for pattern in self.paths:
            if match := re.fullmatch(pattern, path, re.ASCII):
                found = match[1]
        if path.rstrip("/") in self.query_paths:
            found = parse_qs(query).get("v", [None])[0]
        if found is None or not re.fullmatch(self.id_pattern, found, re.ASCII):
            return None
        return self.prefix + found

    def is_short(self, host: str, path: str) -> bool:
        return host in self.short_hosts or any(
            re.fullmatch(pattern, path, re.ASCII) for pattern in self.short_paths
        )


TIKTOK = Source(
    name="TikTok",
    prefix="",
    id_pattern=r"\d{5,25}",
    page_hosts=frozenset({"www.tiktok.com", "tiktok.com", "m.tiktok.com"}),
    paths=(
        r"/(?:@[^/]*|share|v|embed)(?:/video)?/(\d+)(?:\.html)?/?",
        r"/@[^/]*/photo/(\d+)/?",
    ),
    address="https://www.tiktok.com/@_/video/{}",
    extractors="TikTok",
    short_hosts=frozenset({"vm.tiktok.com", "vt.tiktok.com"}),
    short_paths=(r"/t/\w+/?",),
    has_handles=True,
)
FACEBOOK = Source(
    name="Facebook",
    prefix="fb-",
    id_pattern=r"\d{5,25}",
    page_hosts=frozenset(
        {"www.facebook.com", "facebook.com", "m.facebook.com", "web.facebook.com"}
    ),
    paths=(r"/reel/(\d+)/?", r"/[^/]+/videos/(?:[^/]+/)?(\d+)/?"),
    # Works for every video, not only for reels.
    address="https://www.facebook.com/reel/{}",
    extractors="facebook,facebook:reel",
    short_hosts=frozenset({"fb.watch"}),
    short_paths=(r"/share/(?:[rv]/)?\w+/?",),
    query_paths=("/watch", "/watch/live", "/video.php"),
)
INSTAGRAM = Source(
    name="Instagram",
    prefix="ig-",
    id_pattern=r"[\w-]{5,40}",
    page_hosts=frozenset({"www.instagram.com", "instagram.com"}),
    paths=(r"(?:/(?!share/)[\w.]+)?/(?:p|tv|reels?)/([\w-]+)/?",),
    address="https://www.instagram.com/p/{}/",
    extractors="Instagram",
    short_paths=(r"/share/(?:(?:p|reel)/)?[\w-]+/?",),
    account_field="channel",
    has_handles=True,
)
YOUTUBE = Source(
    name="YouTube",
    prefix="yt-",
    id_pattern=r"[\w-]{11}",
    page_hosts=frozenset({"www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be"}),
    paths=(r"/(?:shorts|live|embed)/([\w-]+)/?", r"/([\w-]{11})/?"),
    address="https://www.youtube.com/watch?v={}",
    extractors="youtube",
    query_paths=("/watch",),
    has_titles=True,
)
SOURCES = (TIKTOK, FACEBOOK, INSTAGRAM, YOUTUBE)
NAMES = "TikTok, Facebook, Instagram und YouTube"

# For regular expressions around it. No dots or slashes, because the ID is also a folder name.
ID_PATTERN = "(?:" + "|".join(s.prefix + s.id_pattern for s in SOURCES) + ")"
_ID = re.compile(ID_PATTERN, re.ASCII)


def is_id(value: str) -> bool:
    return _ID.fullmatch(value) is not None


def source_of(post_id: str) -> Source:
    """The platform an ID of the archive belongs to."""
    return next((s for s in SOURCES if s.prefix and post_id.startswith(s.prefix)), TIKTOK)


def source_for(host: str) -> Source | None:
    return next((s for s in SOURCES if host in s.page_hosts | s.short_hosts), None)
