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
from clipleser.archive import Archive
from clipleser.config import Settings
from clipleser.errors import VideoError
from clipleser.history import History
from clipleser.media import MODES, Mode
from clipleser.projects import Projects
from clipleser.tags import make_title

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
        self.projects = Projects(settings.projects_file)
        self.archive = Archive(settings.videos_dir)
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
            if not self.is_ready(video_id):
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
        folder = self.folder(parse_video_id(video_id)[0])
        if count := info.get("photos"):
            if second not in range(1, count + 1):
                raise VideoError(f"Der Beitrag hat die Fotos 1 bis {count}.")
            return await asyncio.to_thread(
                media.extract_large_photo, folder, int(second), max_bytes
            )
        if not 0 <= second <= info["duration"]:
            raise VideoError(f"Das Video dauert nur {info['duration']:.0f} Sekunden.")
        # The very last instant has no frame of its own.
        second = min(second, max(0.0, info["duration"] - 0.2))
        return await asyncio.to_thread(media.extract_large_frame, folder, second, max_bytes)

    def delete(self, tiktok_id: str) -> None:
        """Remove a video for good, or the entry of a failed one."""
        video_ids = [make_video_id(tiktok_id, mode) for mode in MODES]
        if any(self.is_running(video_id) for video_id in video_ids):
            raise VideoError("Das Video wird gerade gelesen. Lösch es, sobald es fertig ist.")
        self.archive.delete(tiktok_id)
        self.history.forget(*video_ids)
        for video_id in video_ids:
            self._jobs.pop(video_id, None)

    def _process(self, tiktok_id: str, mode: Mode, language: str | None) -> None:
        folder = self.folder(tiktok_id)
        video_id = make_video_id(tiktok_id, mode)
        if not self.is_ready(video_id):
            self.history.record(video_id, history.RUNNING, percent=0)
        started = time.monotonic()

        def progress(percent: int) -> None:
            self.history.update(video_id, percent=percent)

        try:
            media.download(tiktok_id, folder, self._settings)
            info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
            title = make_title(info["description"], info["uploader"])
            self.history.update(video_id, title=title, duration=info["duration"], percent=30)
            media.extract_thumbnail(folder)
            media.extract_frames(folder, mode, info["duration"])
            progress(45)
            # The speech recognition takes most of the time and gets the rest of the scale.
            self._transcriber.transcribe(
                folder, language, info["has_audio"], lambda part: progress(45 + int(part * 54))
            )
            self.archive.add(tiktok_id)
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
        self.history.forget(video_id)
        logger.info("Processed %s (%s) in %.0f s", tiktok_id, mode, time.monotonic() - started)

    def _load_model(self) -> None:
        try:
            self._transcriber.load()
        except Exception:
            logger.exception("Loading the speech model failed, next video tries again")

    def _remove_leftovers(self) -> None:
        """Delete folders of downloads that a restart cut off."""
        for folder in self._settings.videos_dir.glob("*"):
            if not (folder / "info.json").exists():
                shutil.rmtree(folder, ignore_errors=True)

    def _complete(self, tiktok_id: str) -> None:
        """Add images that a video from an older version does not have yet."""
        folder = self.folder(tiktok_id)
        video = self.archive.get(tiktok_id)
        if video is None or not (video.photos or (folder / "video.mp4").exists()):
            return
        try:
            media.extract_thumbnail(folder)
            for mode in MODES:
                if (folder / mode).is_dir():
                    media.extract_frames(folder, mode, video.duration)
        except (VideoError, OSError):
            logger.exception("Completing %s failed", tiktok_id)

    async def run_maintenance(self) -> None:
        """Load the model ahead of the first video, then complete the archive in the background."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(self._executor, self._remove_leftovers)
        await loop.run_in_executor(self._executor, self._load_model)
        # One at a time, so that new videos get their turn in between.
        for video in self.archive.all():
            await loop.run_in_executor(self._executor, self._complete, video.id)
        while True:
            for video_id in [key for key, job in self._jobs.items() if job.done()]:
                # Failed jobs are forgotten here, finished ones are found on disk.
                del self._jobs[video_id]
            await asyncio.sleep(3600)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


__all__ = ["MODES", "Library", "Mode", "make_video_id", "parse_video_id"]
