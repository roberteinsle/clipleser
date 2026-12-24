"""Keeps the videos on disk and processes new ones, one after the other."""

import asyncio
import json
import logging
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from clipleser import history, media
from clipleser.config import Settings
from clipleser.errors import VideoError
from clipleser.history import History
from clipleser.media import MODES, Mode

logger = logging.getLogger(__name__)

MAX_WAITING = 10
UNEXPECTED = "Bei der Auswertung ist ein unerwarteter Fehler aufgetreten."
_VIDEO_ID = re.compile(r"(\d{5,25})-(sprache|bildschirm)", re.ASCII)


def make_video_id(tiktok_id: str, mode: Mode) -> str:
    return f"{tiktok_id}-{mode}"


def parse_video_id(video_id: str) -> tuple[str, Mode]:
    match = _VIDEO_ID.fullmatch(video_id.strip())
    if not match:
        raise VideoError("Unbekannte video_id. Bitte zuerst video_lesen aufrufen.")
    return match.group(1), match.group(2)  # type: ignore[return-value]


class Library:
    def __init__(self, settings: Settings, transcriber: media.Transcriber | None = None) -> None:
        self._settings = settings
        self._transcriber = transcriber or media.Transcriber(settings)
        self.history = History(settings.history_file)
        # One thread: videos are processed one after the other, and nothing else touches the files.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video")
        self._jobs: dict[str, asyncio.Future[None]] = {}

    def folder(self, tiktok_id: str) -> Path:
        return self._settings.videos_dir / tiktok_id

    def is_ready(self, video_id: str) -> bool:
        tiktok_id, mode = parse_video_id(video_id)
        folder = self.folder(tiktok_id)
        return all(
            (folder / name).exists()
            for name in ("info.json", "transcript.json", f"{mode}/{media.FRAMES_FILE}")
        )

    def read(self, video_id: str) -> tuple[dict, dict, list[dict]]:
        """Return info, transcript and frames of a finished video."""
        tiktok_id, mode = parse_video_id(video_id)
        folder = self.folder(tiktok_id)
        try:
            info, transcript, frames = (
                json.loads((folder / name).read_text(encoding="utf-8"))
                for name in ("info.json", "transcript.json", f"{mode}/{media.FRAMES_FILE}")
            )
        except FileNotFoundError:
            raise VideoError(
                "Das Video ist nicht mehr gespeichert. Bitte video_lesen erneut aufrufen."
            ) from None
        return info, transcript, frames

    def start(self, tiktok_id: str, mode: Mode, language: str | None) -> str:
        """Queue the video unless it is already being processed. Finished steps are skipped."""
        video_id = make_video_id(tiktok_id, mode)
        job = self._jobs.get(video_id)
        if job is None or job.done():
            if sum(not other.done() for other in self._jobs.values()) >= MAX_WAITING:
                raise VideoError("Es warten schon zu viele Videos. Bitte später erneut versuchen.")
            if not (self.is_ready(video_id) and self.history.is_done(video_id)):
                self.history.record(video_id, history.WAITING)
            loop = asyncio.get_running_loop()
            job = loop.run_in_executor(self._executor, self._process, tiktok_id, mode, language)
            # Without this, asyncio complains about errors nobody asked for.
            job.add_done_callback(lambda done: done.cancelled() or done.exception())
            self._jobs[video_id] = job
        return video_id

    async def wait(self, video_id: str, timeout: float) -> bool:
        """Return True once the video is finished and False when it still needs time."""
        parse_video_id(video_id)
        job = self._jobs.get(video_id)
        if job is None:
            return self.is_ready(video_id)
        done, _ = await asyncio.wait({job}, timeout=timeout)
        if not done:
            return False
        error = job.exception()
        if isinstance(error, VideoError):
            raise error
        if error is not None:
            raise VideoError(UNEXPECTED)
        return True

    def is_running(self, video_id: str) -> bool:
        job = self._jobs.get(video_id)
        return job is not None and not job.done()

    async def large_frame(self, video_id: str, second: float, max_bytes: int) -> bytes:
        info, _, _ = self.read(video_id)
        if not 0 <= second <= info["duration"]:
            raise VideoError(f"Das Video dauert nur {info['duration']:.0f} Sekunden.")
        # The very last instant has no frame of its own.
        second = min(second, max(0.0, info["duration"] - 0.2))
        folder = self.folder(parse_video_id(video_id)[0])
        return await asyncio.to_thread(media.extract_large_frame, folder, second, max_bytes)

    def _process(self, tiktok_id: str, mode: Mode, language: str | None) -> None:
        folder = self.folder(tiktok_id)
        video_id = make_video_id(tiktok_id, mode)
        repeated = self.is_ready(video_id) and self.history.is_done(video_id)
        if not repeated:
            self.history.record(video_id, history.RUNNING)
        started = time.monotonic()
        try:
            media.download(tiktok_id, folder, self._settings)
            info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
            media.extract_frames(folder, mode, info["duration"])
            self._transcriber.transcribe(folder, language, info["has_audio"])
        except VideoError as error:
            self.history.record(video_id, history.FAILED, error=str(error))
            raise
        except Exception:
            self.history.record(video_id, history.FAILED, error=UNEXPECTED)
            logger.exception("Processing %s failed", tiktok_id)
            raise
        finally:
            if folder.exists() and not (folder / "info.json").exists():
                shutil.rmtree(folder, ignore_errors=True)
        seconds = time.monotonic() - started
        if not repeated:
            self.history.record(
                video_id,
                history.DONE,
                uploader=info["uploader"],
                description=info["description"][:200],
                seconds=round(seconds),
            )
        logger.info("Processed %s (%s) in %.0f s", tiktok_id, mode, seconds)

    def _load_model(self) -> None:
        try:
            self._transcriber.load()
        except Exception:
            logger.exception("Loading the speech model failed, next video tries again")

    def _delete_old(self) -> None:
        limit = time.time() - self._settings.retention_days * 86400
        self.history.delete_before(limit)
        for folder in self._settings.videos_dir.glob("*"):
            info = folder / "info.json"
            if (info if info.exists() else folder).stat().st_mtime < limit:
                shutil.rmtree(folder, ignore_errors=True)
                logger.info("Deleted %s", folder.name)

    async def run_maintenance(self) -> None:
        """Load the model ahead of the first video, then delete old videos every hour."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(self._executor, self._load_model)
        while True:
            try:
                await loop.run_in_executor(self._executor, self._delete_old)
            except OSError:
                logger.exception("Deleting old videos failed")
            for video_id in [key for key, job in self._jobs.items() if job.done()]:
                # Failed jobs are forgotten here, finished ones are found on disk.
                del self._jobs[video_id]
            await asyncio.sleep(3600)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


__all__ = ["MODES", "Library", "Mode", "make_video_id", "parse_video_id"]
