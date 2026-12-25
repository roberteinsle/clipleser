"""Remembers videos that are waiting, running or failed. Finished ones are in the archive."""

import json
import logging
import threading
import time
from pathlib import Path

from clipleser.media import write_json

logger = logging.getLogger(__name__)

WAITING = "wartet"
RUNNING = "läuft"
FAILED = "fehlgeschlagen"
STATES = (WAITING, RUNNING, FAILED)
MAX_ENTRIES = 200


class History:
    """One entry per video and mode. Used by the event loop and the worker thread."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._entries: dict[str, dict] = {}
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
            # Files from before the archive also list finished videos.
            self._entries = {k: v for k, v in entries.items() if v["state"] in STATES}
        except FileNotFoundError:
            pass
        except ValueError:
            logger.error("The history is not readable and starts again")
        for entry in self._entries.values():
            if entry["state"] != FAILED:
                entry["state"] = FAILED
                entry["error"] = "Durch einen Neustart abgebrochen. Bitte lies das Video erneut."

    def record(self, video_id: str, state: str, **details: object) -> None:
        with self._lock:
            entry = self._entries.pop(video_id, {})
            if state == WAITING:
                entry = {}
            self._entries[video_id] = {**entry, **details, "state": state, "time": time.time()}
            while len(self._entries) > MAX_ENTRIES:
                del self._entries[next(iter(self._entries))]
            self._save()

    def update(self, video_id: str, **details: object) -> None:
        """Change details in memory only, for values that change every second."""
        with self._lock:
            if video_id in self._entries:
                self._entries[video_id].update(details)

    def forget(self, *video_ids: str) -> None:
        with self._lock:
            found = [self._entries.pop(video_id, None) for video_id in video_ids]
            if any(found):
                self._save()

    def latest(self) -> list[tuple[str, dict]]:
        with self._lock:
            entries = [(key, dict(entry)) for key, entry in self._entries.items()]
        return sorted(entries, key=lambda item: item[1]["time"], reverse=True)

    def _save(self) -> None:
        try:
            write_json(self._path, self._entries)
        except OSError:
            # The page is a convenience, a video must not fail because of it.
            logger.exception("Saving the history failed")
