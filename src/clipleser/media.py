"""Download, frames and transcript of one video. Everything here blocks and runs in the worker."""

import json
import logging
import re
import shutil
import subprocess
import time
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

import numpy as np

from clipleser.config import Settings
from clipleser.errors import VideoError

logger = logging.getLogger(__name__)

Mode = Literal["sprache", "bildschirm"]

FRAME_INTERVAL = 2.0
MAX_FRAMES = 40
THUMBNAIL_SIDE = 96
THUMBNAIL_FILE = "thumbnail.webp"
# Raise the number when the image settings change, then stored videos get new images.
FRAMES_FILE = "images-2.json"
DOWNLOAD_TIMEOUT = 300
FFMPEG_TIMEOUT = 300


@dataclass(frozen=True)
class ModeOptions:
    width: int
    # Mean grey difference (0 to 255) below which a frame counts as a repeat of the last one.
    # Typing on a screen changes few pixels, so that mode is far more sensitive.
    min_difference: float
    images_per_page: int
    # WebP quality. Images above max_bytes are taken in compact_quality instead, otherwise a few
    # busy ones (grass, crowds) would leave room for a single image per answer. On screens the
    # limit is high enough for a page full of code, which has to stay readable.
    quality: int
    max_bytes: int
    compact_quality: int


MODES: dict[Mode, ModeOptions] = {
    "sprache": ModeOptions(
        width=480,
        min_difference=3.0,
        images_per_page=8,
        quality=25,
        max_bytes=16_000,
        compact_quality=5,
    ),
    "bildschirm": ModeOptions(
        width=720,
        min_difference=0.5,
        images_per_page=6,
        quality=40,
        max_bytes=45_000,
        compact_quality=15,
    ),
}


def _run(command: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def _ffmpeg(arguments: list[str]) -> None:
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file"]
    try:
        result = _run(command + arguments, FFMPEG_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise VideoError("Das Zerlegen des Videos hat zu lange gedauert.") from None
    if result.returncode != 0:
        logger.error("ffmpeg failed: %s", result.stderr[-2000:])
        raise VideoError("Das Video ließ sich nicht zerlegen.")


def write_json(path: Path, data: object) -> None:
    """Write atomically, so an existing file is always complete."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def download(tiktok_id: str, folder: Path, settings: Settings) -> None:
    """Create video.mp4 and info.json in the folder."""
    if (folder / "info.json").exists():
        return
    if shutil.disk_usage(settings.data_dir).free < settings.min_free_gb * 1024**3:
        raise VideoError(
            f"Auf dem Server sind weniger als {settings.min_free_gb} GB frei. "
            "Lösch zuerst alte Videos aus dem Archiv."
        )
    folder.mkdir(parents=True, exist_ok=True)
    limit = settings.max_filesize_mb
    command = [
        settings.ytdlp_bin,
        "--ignore-config",
        "--no-playlist",
        "--no-progress",
        "--no-cache-dir",
        "--force-overwrites",
        "--use-extractors",
        "TikTok",
        "--match-filters",
        f"duration<=?{settings.max_duration_seconds}",
        "--max-filesize",
        f"{limit}M",
        "--format-sort",
        "res:1080",
        "--remux-video",
        "mp4",
        "--socket-timeout",
        "20",
        "--write-info-json",
        "--output",
        str(folder / "raw.%(ext)s"),
        "--",
        f"https://www.tiktok.com/@_/video/{tiktok_id}",
    ]
    try:
        result = _run(command, DOWNLOAD_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise VideoError("Der Download hat zu lange gedauert.") from None

    output = result.stdout + result.stderr
    if "does not pass filter" in output:
        minutes = settings.max_duration_seconds // 60
        raise VideoError(f"Das Video ist länger als {minutes} Minuten.")
    if "larger than max-filesize" in output:
        raise VideoError(f"Das Video ist größer als {limit} MB.")
    video = folder / "raw.mp4"
    if result.returncode != 0 or not video.exists():
        logger.error("yt-dlp failed for %s: %s", tiktok_id, output[-2000:])
        raise VideoError(_download_error(output))
    if video.stat().st_size > limit * 1024 * 1024:
        raise VideoError(f"Das Video ist größer als {limit} MB.")

    raw = json.loads((folder / "raw.info.json").read_text(encoding="utf-8"))
    duration, has_audio = probe(video)
    if duration > settings.max_duration_seconds + 1:
        raise VideoError(f"Das Video ist länger als {settings.max_duration_seconds // 60} Minuten.")
    video.replace(folder / "video.mp4")
    (folder / "raw.info.json").unlink()
    write_json(
        folder / "info.json",
        {
            "id": tiktok_id,
            "url": raw.get("webpage_url"),
            "uploader": raw.get("uploader"),
            "description": raw.get("description") or raw.get("title") or "",
            "timestamp": raw.get("timestamp"),
            "duration": duration,
            "has_audio": has_audio,
            "added": time.time(),
        },
    )


def _download_error(output: str) -> str:
    lowered = output.lower()
    if "log in" in lowered or "login" in lowered or "private" in lowered:
        return "TikTok zeigt dieses Video nur angemeldeten Nutzern. Clipleser kommt nicht heran."
    if "ip address is blocked" in lowered:
        return "TikTok blockiert den Server für dieses Video."
    # "Requested format is not available" is a yt-dlp problem, not a missing video.
    missing = "not available" in lowered or "unavailable" in lowered
    if missing and "requested format" not in lowered:
        code = re.search(r"status code (\d+)", lowered)
        reason = f" (TikTok-Code {code[1]})" if code else ""
        return f"TikTok meldet: Video nicht verfügbar{reason}. Vielleicht wurde es gelöscht."
    return (
        "TikTok hat den Download abgelehnt. Hilft ein zweiter Versuch nicht, "
        "den Container neu starten: Das aktualisiert yt-dlp."
    )


def probe(video: Path) -> tuple[float, bool]:
    """Return duration in seconds and whether there is an audio track."""
    result = _run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file"]
        + ["-show_entries", "format=duration:stream=codec_type", "-of", "json", str(video)],
        60,
    )
    try:
        data = json.loads(result.stdout)
        kinds = [stream["codec_type"] for stream in data["streams"]]
        duration = float(data["format"]["duration"])
    except (ValueError, KeyError):
        raise VideoError("Die geladene Datei ist kein lesbares Video.") from None
    if "video" not in kinds:
        raise VideoError("Der Beitrag enthält kein Video, vermutlich sind es Fotos.")
    return duration, "audio" in kinds


def extract_thumbnail(folder: Path) -> None:
    """Create the small preview image, from a typical frame instead of a black first one."""
    target = folder / THUMBNAIL_FILE
    if target.exists():
        return
    # Scaled first, because the filter keeps all its frames in memory.
    temporary = folder / "thumbnail-new.webp"
    _ffmpeg(
        ["-i", str(folder / "video.mp4"), "-an", "-vf", "scale=160:-2,thumbnail=75"]
        + ["-frames:v", "1", "-c:v", "libwebp", "-quality", "70", str(temporary)]
    )
    temporary.replace(target)


def extract_frames(folder: Path, mode: Mode, duration: float) -> None:
    """Create FRAMES_FILE in the folder of the mode, with one entry per kept frame."""
    target = folder / mode
    if (target / FRAMES_FILE).exists():
        return
    target.mkdir(exist_ok=True)
    for leftover in target.iterdir():
        leftover.unlink()
    options = MODES[mode]
    interval = max(FRAME_INTERVAL, duration / MAX_FRAMES)
    thumbnails = target / "thumbnails.raw"
    filters = (
        f"[0:v]select='gte(t,selected_n*{interval:.3f})',split[a][b];"
        f"[a]scale='min({options.width},iw)':-2,split[image][compact];"
        f"[b]scale={THUMBNAIL_SIDE}:{THUMBNAIL_SIDE},format=gray[thumbnail]"
    )
    limit = ["-fps_mode", "vfr", "-frames:v", str(MAX_FRAMES)]
    try:
        _ffmpeg(
            ["-i", str(folder / "video.mp4"), "-an", "-filter_complex", filters]
            + ["-map", "[image]", *limit, "-c:v", "libwebp"]
            + ["-quality", str(options.quality), str(target / "%03d.webp")]
            + ["-map", "[compact]", *limit, "-c:v", "libwebp"]
            + ["-quality", str(options.compact_quality), str(target / "compact-%03d.webp")]
            + ["-map", "[thumbnail]", *limit, "-f", "rawvideo", str(thumbnails)]
        )
        grey = np.fromfile(thumbnails, dtype=np.uint8).reshape(-1, THUMBNAIL_SIDE**2)
    finally:
        thumbnails.unlink(missing_ok=True)

    kept = []
    previous: np.ndarray | None = None
    images = sorted(target.glob("[0-9]*.webp"))
    for index, (path, thumbnail) in enumerate(zip(images, grey.astype(np.int16), strict=True)):
        compact = target / f"compact-{path.name}"
        if previous is not None:
            difference = np.abs(thumbnail - previous).mean()
            if difference < options.min_difference:
                path.unlink()
                compact.unlink()
                continue
        previous = thumbnail
        if path.stat().st_size > options.max_bytes:
            compact.replace(path)
        else:
            compact.unlink()
        kept.append(
            {"file": path.name, "second": round(index * interval, 1), "size": path.stat().st_size}
        )
    write_json(target / FRAMES_FILE, kept)


def extract_large_frame(folder: Path, second: float, max_bytes: int) -> bytes:
    """Return one frame in full resolution, compressed until it fits into one answer."""
    target = folder / f"large-{uuid4().hex}.jpg"
    try:
        for width, quality in ((1080, 3), (1080, 8), (1080, 15), (720, 8), (720, 20), (480, 20)):
            _ffmpeg(
                ["-ss", f"{second:.3f}", "-i", str(folder / "video.mp4"), "-frames:v", "1"]
                + ["-vf", f"scale='min({width},iw)':-2", "-q:v", str(quality), str(target)]
            )
            if not target.exists():
                raise VideoError("An dieser Stelle gibt es kein Bild.")
            if target.stat().st_size <= max_bytes:
                return target.read_bytes()
        raise VideoError("Das Bild ist zu groß.")
    finally:
        target.unlink(missing_ok=True)


def read_samples(path: Path) -> np.ndarray:
    """Read 16-bit mono. faster-whisper's own file reader breaks with current PyAV versions."""
    with wave.open(str(path)) as audio:
        frames = audio.readframes(audio.getnframes())
    return np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0


class Transcriber:
    """Whisper on the CPU. The model is loaded once and stays in memory."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model = None

    def load(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self._settings.whisper_model,
                device="cpu",
                compute_type="int8",
                download_root=str(self._settings.models_dir),
            )
        return self._model

    def transcribe(
        self,
        folder: Path,
        language: str | None,
        has_audio: bool,
        progress: Callable[[float], None],
    ) -> None:
        """Create transcript.json. An existing one is reused unless another language is wanted.

        Reports the finished part of the audio, from 0 to 1.
        """
        target = folder / "transcript.json"
        if target.exists():
            existing = json.loads(target.read_text(encoding="utf-8"))
            if language is None or existing["language"] in (language, None):
                return
        if not has_audio:
            write_json(target, {"language": None, "segments": []})
            return
        audio = folder / "audio.wav"
        try:
            _ffmpeg(
                ["-i", str(folder / "video.mp4"), "-vn", "-ac", "1", "-ar", "16000"]
                + ["-c:a", "pcm_s16le", str(audio)]
            )
            samples = read_samples(audio)
        finally:
            audio.unlink(missing_ok=True)
        segments, info = self.load().transcribe(
            samples, language=language, vad_filter=True, condition_on_previous_text=False
        )
        texts = []
        for segment in segments:
            texts.append({"second": round(segment.start, 1), "text": segment.text.strip()})
            progress(min(1.0, segment.end / info.duration))
        write_json(target, {"language": info.language, "segments": [t for t in texts if t["text"]]})
