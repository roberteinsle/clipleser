"""The permanent archive: one entry per video, read from its folder at startup.

The folders are the only source. This index just saves reading every file for every page.
"""

import json
import logging
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from clipleser import media, tags
from clipleser.errors import VideoError
from clipleser.photos import stored_photos
from clipleser.search import Index
from clipleser.sources import Source, is_id, source_of

logger = logging.getLogger(__name__)

TAGS_FILE = "tags.json"
# Exists once the operator has ticked the video off.
DONE_FILE = "done.json"

_FRAME = re.compile(r"\d{3}\.webp", re.ASCII)


@dataclass(frozen=True)
class Video:
    id: str
    title: str
    uploader: str | None
    description: str
    url: str
    published: float | None
    duration: float
    # Number of photos, 0 for a video.
    photos: int
    added: float
    language: str | None
    topics: list[str]
    hashtags: list[str]
    own_tags: list[str]
    done: bool
    size: int

    @property
    def source(self) -> Source:
        return source_of(self.id)

    @property
    def account(self) -> str | None:
        """The account as people write it."""
        return f"@{self.uploader}" if self.uploader and self.source.has_handles else self.uploader

    @property
    def tags(self) -> list[str]:
        return self.topics + self.own_tags + self.hashtags

    @property
    def topic(self) -> str | None:
        """What the video is sorted under."""
        return next(iter(self.topics + self.own_tags), None)


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class Archive:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._videos: dict[str, Video] = {}
        self.index = Index()
        for path in folder.glob("*"):
            if is_id(path.name):
                self.add(path.name)

    def add(self, post_id: str) -> None:
        """Take over a processed video, or read it again after a change."""
        folder = self._folder / post_id
        try:
            info = _read(folder / "info.json")
            transcript = _read(folder / "transcript.json")
            changes = self._tag_changes(post_id)
            removed = {tag.casefold() for tag in changes["removed"] + changes["added"]}
            topics = tags.find_topics(
                info["description"], " ".join(s["text"] for s in transcript["segments"])
            )
            hashtags = tags.find_hashtags(info["description"])
            video = Video(
                id=post_id,
                title=tags.make_title(info["description"], info["uploader"]),
                uploader=info["uploader"],
                description=info["description"],
                url=info["url"] or source_of(post_id).url(post_id),
                published=info.get("timestamp"),
                duration=info["duration"],
                photos=info.get("photos", 0),
                # Videos from before the archive have no date of their own.
                added=info.get("added") or (folder / "info.json").stat().st_mtime,
                language=transcript["language"],
                topics=[tag for tag in topics if tag.casefold() not in removed],
                hashtags=[tag for tag in hashtags if tag.casefold() not in removed],
                own_tags=changes["added"],
                done=(folder / DONE_FILE).exists(),
                size=sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()),
            )
        except FileNotFoundError:
            return
        except (ValueError, KeyError, TypeError):
            logger.exception("%s is not readable and missing in the archive", post_id)
            return
        self._videos[post_id] = video
        self.index.add(
            post_id,
            video.title,
            video.description,
            video.uploader or "",
            video.tags,
            transcript["segments"],
        )

    def get(self, post_id: str) -> Video | None:
        return self._videos.get(post_id)

    def all(self) -> list[Video]:
        return list(self._videos.values())

    def delete(self, post_id: str) -> None:
        self._videos.pop(post_id, None)
        self.index.remove(post_id)
        shutil.rmtree(self._folder / post_id, ignore_errors=True)

    def _tag_changes(self, post_id: str) -> dict[str, list[str]]:
        """What the operator changed: own tags, and derived ones that do not fit."""
        path = self._folder / post_id / TAGS_FILE
        return _read(path) if path.exists() else {"added": [], "removed": []}

    def add_tags(self, post_id: str, text: str) -> None:
        """Add tags separated by commas. A known tag keeps its spelling, so none exists twice."""
        video = self._videos[post_id]
        known = {tag.casefold(): tag for other in self._videos.values() for tag in other.tags}
        known |= {topic.casefold(): topic for topic in tags.TOPICS}
        present = {tag.casefold() for tag in video.tags}
        changes = self._tag_changes(post_id)
        for part in text.split(","):
            tag = tags.clean_tag(part)
            key = tag.casefold()
            if not tag or key in present:
                continue
            if len(tag) > tags.MAX_TAG_CHARS:
                raise VideoError(f"Ein Tag darf höchstens {tags.MAX_TAG_CHARS} Zeichen haben.")
            present.add(key)
            changes["added"].append(known.get(key, tag))
            changes["removed"] = [t for t in changes["removed"] if t.casefold() != key]
        if len(changes["added"]) > tags.MAX_OWN_TAGS:
            raise VideoError(f"Mehr als {tags.MAX_OWN_TAGS} eigene Tags je Video gehen nicht.")
        self._save_tags(post_id, changes)

    def remove_tag(self, post_id: str, tag: str) -> None:
        """Remove an own tag, or hide a derived one for good."""
        if tag not in self._videos[post_id].tags:
            return
        changes = self._tag_changes(post_id)
        changes["added"] = [own for own in changes["added"] if own != tag]
        changes["removed"].append(tag)
        self._save_tags(post_id, changes)

    def _save_tags(self, post_id: str, changes: dict[str, list[str]]) -> None:
        media.write_json(self._folder / post_id / TAGS_FILE, changes)
        self.add(post_id)

    def set_done(self, post_id: str, done: bool) -> None:
        """Tick the video off, or take that back."""
        path = self._folder / post_id / DONE_FILE
        if done:
            media.write_json(path, {"since": time.time()})
        else:
            path.unlink(missing_ok=True)
        self.add(post_id)

    def segments(self, post_id: str) -> list[dict]:
        return _read(self._folder / post_id / "transcript.json")["segments"]

    def frames(self, post_id: str) -> tuple[str, list[dict]]:
        """Return the mode with the sharper images and its frames."""
        for mode in ("bildschirm", "sprache"):
            path = self._folder / post_id / mode / media.FRAMES_FILE
            if path.exists():
                return mode, _read(path)
        return "sprache", []

    def photos(self, post_id: str) -> list[Path]:
        """The original photos of a photo post."""
        return stored_photos(self._folder / post_id) if post_id in self._videos else []

    def frame_file(self, post_id: str, mode: str, name: str) -> Path | None:
        if post_id not in self._videos or mode not in media.MODES or not _FRAME.fullmatch(name):
            return None
        return self._existing(self._folder / post_id / mode / name)

    def file(self, post_id: str, name: str) -> Path | None:
        """Only for fixed names, never for names from a request."""
        if post_id not in self._videos:
            return None
        return self._existing(self._folder / post_id / name)

    @staticmethod
    def _existing(path: Path) -> Path | None:
        return path if path.is_file() else None
