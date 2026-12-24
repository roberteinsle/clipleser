"""Remembers what happened to the last videos, for the status page only."""

import json
import logging
import threading
import time
from pathlib import Path

from clipleser.media import write_json

logger = logging.getLogger(__name__)

WAITING = "wartet"
RUNNING = "läuft"
DONE = "fertig"
FAILED = "fehlgeschlagen"
MAX_ENTRIES = 50


class History:
    """One entry per video and mode. Used by the event loop and the worker thread."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._entries: dict[str, dict] = {}
        try:
            self._entries = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            pass
        except ValueError:
            logger.error("The history is not readable and starts again")
        for entry in self._entries.values():
            if entry["state"] in (WAITING, RUNNING):
                entry["state"] = FAILED
                entry["error"] = "Durch einen Neustart abgebrochen. Bitte den Link erneut schicken."

    def record(self, video_id: str, state: str, **details: object) -> None:
        with self._lock:
            entry = self._entries.pop(video_id, {})
            if state == WAITING:
                entry = {}
            self._entries[video_id] = {**entry, **details, "state": state, "time": time.time()}
            while len(self._entries) > MAX_ENTRIES:
                del self._entries[next(iter(self._entries))]
            self._save()

    def is_done(self, video_id: str) -> bool:
        with self._lock:
            return self._entries.get(video_id, {}).get("state") == DONE

    def delete_before(self, limit: float) -> None:
        with self._lock:
            kept = {key: entry for key, entry in self._entries.items() if entry["time"] >= limit}
            if len(kept) < len(self._entries):
                self._entries = kept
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
