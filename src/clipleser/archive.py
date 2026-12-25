"""The permanent archive: one entry per video, read from its folder at startup.

The folders are the only source. This index just saves reading every file for every page.
"""

import json
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from clipleser import media, tags

logger = logging.getLogger(__name__)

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
    added: float
    language: str | None
    topics: list[str]
    hashtags: list[str]
    size: int

    @property
    def tags(self) -> list[str]:
        return self.topics + self.hashtags


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def is_id(value: str) -> bool:
    return _ID.fullmatch(value) is not None


class Archive:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._videos: dict[str, Video] = {}
        for path in folder.glob("*"):
            if is_id(path.name):
                self.add(path.name)

    def add(self, tiktok_id: str) -> None:
        """Take over a processed video, or read it again after a change."""
        folder = self._folder / tiktok_id
        try:
            info = _read(folder / "info.json")
            transcript = _read(folder / "transcript.json")
            video = Video(
                id=tiktok_id,
                title=tags.make_title(info["description"], info["uploader"]),
                uploader=info["uploader"],
                description=info["description"],
                url=info["url"] or f"https://www.tiktok.com/@_/video/{tiktok_id}",
                published=info.get("timestamp"),
                duration=info["duration"],
                # Videos from before the archive have no date of their own.
                added=info.get("added") or (folder / "info.json").stat().st_mtime,
                language=transcript["language"],
                topics=tags.find_topics(
                    info["description"], " ".join(s["text"] for s in transcript["segments"])
                ),
                hashtags=tags.find_hashtags(info["description"]),
                size=sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()),
            )
        except FileNotFoundError:
            return
        except (ValueError, KeyError, TypeError):
            logger.exception("%s is not readable and missing in the archive", tiktok_id)
            return
        self._videos[tiktok_id] = video

    def get(self, tiktok_id: str) -> Video | None:
        return self._videos.get(tiktok_id)

    def all(self) -> list[Video]:
        return list(self._videos.values())

    def delete(self, tiktok_id: str) -> None:
        self._videos.pop(tiktok_id, None)
        shutil.rmtree(self._folder / tiktok_id, ignore_errors=True)

    def segments(self, tiktok_id: str) -> list[dict]:
        return _read(self._folder / tiktok_id / "transcript.json")["segments"]

    def frames(self, tiktok_id: str) -> tuple[str, list[dict]]:
        """Return the mode with the sharper images and its frames."""
        for mode in ("bildschirm", "sprache"):
            path = self._folder / tiktok_id / mode / media.FRAMES_FILE
            if path.exists():
                return mode, _read(path)
        return "sprache", []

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
