"""The permanent archive: one entry per video, read from its folder at startup.

The folders are the only source. This index just saves reading every file for every page.
"""

import json
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from clipleser import media, projects, tags
from clipleser.errors import VideoError
from clipleser.photos import stored_photos
from clipleser.search import Index

logger = logging.getLogger(__name__)

TAGS_FILE = "tags.json"
MARKS_FILE = "projects.json"

_ID = re.compile(r"\d{5,25}", re.ASCII)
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
    # Project ID to its state, see projects.py. A project that is missing here is still open.
    marks: dict[str, str]
    size: int

    @property
    def tags(self) -> list[str]:
        return self.topics + self.own_tags + self.hashtags

    @property
    def topic(self) -> str | None:
        """What the video is sorted under."""
        return next(iter(self.topics + self.own_tags), None)


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def is_id(value: str) -> bool:
    return _ID.fullmatch(value) is not None


class Archive:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._videos: dict[str, Video] = {}
        self.index = Index()
        for path in folder.glob("*"):
            if is_id(path.name):
                self.add(path.name)

    def add(self, tiktok_id: str) -> None:
        """Take over a processed video, or read it again after a change."""
        folder = self._folder / tiktok_id
        try:
            info = _read(folder / "info.json")
            transcript = _read(folder / "transcript.json")
            changes = self._tag_changes(tiktok_id)
            removed = {tag.casefold() for tag in changes["removed"] + changes["added"]}
            topics = tags.find_topics(
                info["description"], " ".join(s["text"] for s in transcript["segments"])
            )
            hashtags = tags.find_hashtags(info["description"])
            video = Video(
                id=tiktok_id,
                title=tags.make_title(info["description"], info["uploader"]),
                uploader=info["uploader"],
                description=info["description"],
                url=info["url"] or f"https://www.tiktok.com/@_/video/{tiktok_id}",
                published=info.get("timestamp"),
                duration=info["duration"],
                photos=info.get("photos", 0),
                # Videos from before the archive have no date of their own.
                added=info.get("added") or (folder / "info.json").stat().st_mtime,
                language=transcript["language"],
                topics=[tag for tag in topics if tag.casefold() not in removed],
                hashtags=[tag for tag in hashtags if tag.casefold() not in removed],
                own_tags=changes["added"],
                marks=self._marks(tiktok_id),
                size=sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()),
            )
        except FileNotFoundError:
            return
        except (ValueError, KeyError, TypeError):
            logger.exception("%s is not readable and missing in the archive", tiktok_id)
            return
        self._videos[tiktok_id] = video
        self.index.add(
            tiktok_id,
            video.title,
            video.description,
            video.uploader or "",
            video.tags,
            transcript["segments"],
        )

    def get(self, tiktok_id: str) -> Video | None:
        return self._videos.get(tiktok_id)

    def all(self) -> list[Video]:
        return list(self._videos.values())

    def delete(self, tiktok_id: str) -> None:
        self._videos.pop(tiktok_id, None)
        self.index.remove(tiktok_id)
        shutil.rmtree(self._folder / tiktok_id, ignore_errors=True)

    def _tag_changes(self, tiktok_id: str) -> dict[str, list[str]]:
        """What the operator changed: own tags, and derived ones that do not fit."""
        path = self._folder / tiktok_id / TAGS_FILE
        return _read(path) if path.exists() else {"added": [], "removed": []}

    def add_tags(self, tiktok_id: str, text: str) -> None:
        """Add tags separated by commas. A known tag keeps its spelling, so none exists twice."""
        video = self._videos[tiktok_id]
        known = {tag.casefold(): tag for other in self._videos.values() for tag in other.tags}
        known |= {topic.casefold(): topic for topic in tags.TOPICS}
        present = {tag.casefold() for tag in video.tags}
        changes = self._tag_changes(tiktok_id)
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
        self._save_tags(tiktok_id, changes)

    def remove_tag(self, tiktok_id: str, tag: str) -> None:
        """Remove an own tag, or hide a derived one for good."""
        if tag not in self._videos[tiktok_id].tags:
            return
        changes = self._tag_changes(tiktok_id)
        changes["added"] = [own for own in changes["added"] if own != tag]
        changes["removed"].append(tag)
        self._save_tags(tiktok_id, changes)

    def _save_tags(self, tiktok_id: str, changes: dict[str, list[str]]) -> None:
        media.write_json(self._folder / tiktok_id / TAGS_FILE, changes)
        self.add(tiktok_id)

    def _marks(self, tiktok_id: str) -> dict[str, str]:
        path = self._folder / tiktok_id / MARKS_FILE
        return _read(path) if path.exists() else {}

    def mark(self, tiktok_id: str, project_id: str, state: str) -> None:
        """Note what was done with the video in one project."""
        if state not in projects.LABELS:
            raise VideoError("Diesen Stand gibt es nicht.")
        marks = {key: old for key, old in self._marks(tiktok_id).items() if key != project_id}
        if state != projects.OPEN:
            marks[project_id] = state
        media.write_json(self._folder / tiktok_id / MARKS_FILE, marks)
        self.add(tiktok_id)

    def segments(self, tiktok_id: str) -> list[dict]:
        return _read(self._folder / tiktok_id / "transcript.json")["segments"]

    def frames(self, tiktok_id: str) -> tuple[str, list[dict]]:
        """Return the mode with the sharper images and its frames."""
        for mode in ("bildschirm", "sprache"):
            path = self._folder / tiktok_id / mode / media.FRAMES_FILE
            if path.exists():
                return mode, _read(path)
        return "sprache", []

    def photos(self, tiktok_id: str) -> list[Path]:
        """The original photos of a photo post."""
        return stored_photos(self._folder / tiktok_id) if tiktok_id in self._videos else []

    def frame_file(self, tiktok_id: str, mode: str, name: str) -> Path | None:
        if tiktok_id not in self._videos or mode not in media.MODES or not _FRAME.fullmatch(name):
            return None
        return self._existing(self._folder / tiktok_id / mode / name)

    def file(self, tiktok_id: str, name: str) -> Path | None:
        """Only for fixed names, never for names from a request."""
        if tiktok_id not in self._videos:
            return None
        return self._existing(self._folder / tiktok_id / name)

    @staticmethod
    def _existing(path: Path) -> Path | None:
        return path if path.is_file() else None
