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
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

import numpy as np

from clipleser.config import Settings
from clipleser.errors import VideoError
from clipleser.photos import download_photos, find_post, stored_photos
from clipleser.sources import TIKTOK, Source, source_of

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


def _run(
    command: list[str], timeout: int, folder: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        cwd=folder,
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


def download(post_id: str, folder: Path, settings: Settings) -> None:
    """Create info.json in the folder, and video.mp4 or the photos of a photo post."""
    if (folder / "info.json").exists():
        return
    if shutil.disk_usage(settings.data_dir).free < settings.min_free_gb * 1024**3:
        raise VideoError(
            f"Auf dem Server sind weniger als {settings.min_free_gb} GB frei. "
            "Lösch zuerst alte Videos aus dem Archiv."
        )
    source = source_of(post_id)
    folder.mkdir(parents=True, exist_ok=True)
    limit = settings.max_filesize_mb
    command = [
        settings.ytdlp_bin,
        "--ignore-config",
        "--no-playlist",
        # An Instagram post can hold several videos. Only the first one is read.
        "--playlist-items",
        "1",
        "--no-write-playlist-metafiles",
        "--no-progress",
        "--no-cache-dir",
        "--force-overwrites",
        "--use-extractors",
        source.extractors,
        "--match-filters",
        f"duration<=?{settings.max_duration_seconds} & !is_live",
        "--max-filesize",
        f"{limit}M",
        "--format-sort",
        "res:1080",
        "--remux-video",
        "mp4",
        "--socket-timeout",
        "20",
        "--write-info-json",
        # The page tells whether this is a photo post. It is saved in the working directory.
        *(["--write-pages"] if source is TIKTOK else []),
        "--output",
        str(folder.resolve() / "raw.%(ext)s"),
        "--",
        source.url(post_id),
    ]
    try:
        result = _run(command, DOWNLOAD_TIMEOUT, folder)
    except subprocess.TimeoutExpired:
        raise VideoError("Der Download hat zu lange gedauert.") from None

    post = find_post(folder, post_id)
    for page in folder.glob("*.dump"):
        page.unlink()
    if post:
        # What yt-dlp makes of a photo post does not matter, at best it is the music.
        for leftover in folder.glob("raw.*"):
            leftover.unlink()
        download_photos(post, folder, limit * 1024 * 1024)
        write_json(
            folder / "info.json",
            {
                "id": post_id,
                "url": f"https://www.tiktok.com/@{post.uploader or '_'}/photo/{post_id}",
                "uploader": post.uploader,
                "description": post.description,
                "timestamp": post.timestamp,
                "photos": len(post.photos),
                "duration": 0,
                # Mostly just music, which the speech recognition would turn into invented words.
                "has_audio": False,
                "added": time.time(),
            },
        )
        return

    output = result.stdout + result.stderr
    if "does not pass filter" in output:
        minutes = settings.max_duration_seconds // 60
        raise VideoError(f"Das Video ist länger als {minutes} Minuten oder läuft gerade live.")
    if "larger than max-filesize" in output:
        raise VideoError(f"Das Video ist größer als {limit} MB.")
    video = folder / "raw.mp4"
    if result.returncode != 0 or not video.exists():
        logger.error("yt-dlp failed for %s: %s", post_id, output[-2000:])
        raise VideoError(_download_error(output, source))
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
            "id": post_id,
            "url": raw.get("webpage_url") if source is TIKTOK else source.url(post_id),
            "uploader": raw.get(source.account_field) or raw.get("uploader"),
            "description": _description(raw, source),
            "timestamp": _published(raw),
            "duration": duration,
            "has_audio": has_audio,
            "added": time.time(),
        },
    )


def _description(raw: dict, source: Source) -> str:
    title, description = ((raw.get(name) or "").strip() for name in ("title", "description"))
    if source.has_titles and title and not description.startswith(title):
        return f"{title}\n\n{description}".strip()
    return description or title


def _published(raw: dict) -> float | None:
    """YouTube often names only the day. Noon keeps it the same day in Germany."""
    if raw.get("timestamp") or not raw.get("upload_date"):
        return raw.get("timestamp")
    day = datetime.strptime(raw["upload_date"], "%Y%m%d")
    return day.replace(hour=12, tzinfo=UTC).timestamp()


def _download_error(output: str, source: Source) -> str:
    lowered = output.lower()
    if "not a bot" in lowered:
        return (
            f"{source.name} hält den Server für einen Bot und verlangt eine Anmeldung. "
            "Versuch es später erneut."
        )
    if "no video in this post" in lowered:
        return "Der Beitrag enthält kein Video, vermutlich sind es Fotos."
    if re.search(r"log in|login|logged[ -]in|sign in|private|registered users", lowered):
        return (
            f"{source.name} zeigt dieses Video nur angemeldeten Nutzern. "
            "Clipleser kommt nicht heran."
        )
    if "ip address is blocked" in lowered:
        return f"{source.name} blockiert den Server für dieses Video."
    # "Requested format is not available" is a yt-dlp problem, not a missing video.
    missing = "not available" in lowered or "unavailable" in lowered
    if missing and "requested format" not in lowered:
        code = re.search(r"status code (\d+)", lowered)
        reason = f" (TikTok-Code {code[1]})" if code and source is TIKTOK else ""
        return f"{source.name} meldet: Video nicht verfügbar{reason}. Vielleicht wurde es gelöscht."
    return (
        f"{source.name} hat den Download abgelehnt. Hilft ein zweiter Versuch nicht, "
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
    source = next(iter(stored_photos(folder)), folder / "video.mp4")
    _ffmpeg(
        ["-i", str(source), "-an", "-vf", "scale=160:-2,thumbnail=75"]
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
    if photos := stored_photos(folder):
        write_json(target / FRAMES_FILE, _shrink_photos(photos, target, options))
        return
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
        _choose(path, compact, options)
        kept.append(
            {"file": path.name, "second": round(index * interval, 1), "size": path.stat().st_size}
        )
    write_json(target / FRAMES_FILE, kept)


def _choose(path: Path, compact: Path, options: ModeOptions) -> None:
    """Keep the better image unless it is too big."""
    if path.stat().st_size > options.max_bytes:
        compact.replace(path)
    else:
        compact.unlink()


def _shrink_photos(photos: list[Path], target: Path, options: ModeOptions) -> list[dict]:
    """One entry per photo. All are kept, because each one was chosen by the author."""
    entries = []
    for number, photo in enumerate(photos, 1):
        path = target / f"{number:03d}.webp"
        compact = target / f"compact-{path.name}"
        arguments = ["-i", str(photo)]
        for quality, output in ((options.quality, path), (options.compact_quality, compact)):
            arguments += ["-frames:v", "1", "-vf", f"scale='min({options.width},iw)':-2"]
            arguments += ["-c:v", "libwebp", "-quality", str(quality), str(output)]
        _ffmpeg(arguments)
        _choose(path, compact, options)
        entries.append({"file": path.name, "photo": number, "size": path.stat().st_size})
    return entries


def extract_large_frame(folder: Path, second: float, max_bytes: int) -> bytes:
    """Return one frame in full resolution, compressed until it fits into one answer."""
    return _large_image(
        folder, ["-ss", f"{second:.3f}", "-i", str(folder / "video.mp4")], max_bytes
    )


def extract_large_photo(folder: Path, number: int, max_bytes: int) -> bytes:
    """The same for a photo, counted from 1."""
    return _large_image(folder, ["-i", str(stored_photos(folder)[number - 1])], max_bytes)


def _large_image(folder: Path, source: list[str], max_bytes: int) -> bytes:
    target = folder / f"large-{uuid4().hex}.jpg"
    try:
        for width, quality in ((1080, 3), (1080, 8), (1080, 15), (720, 8), (720, 20), (480, 20)):
            _ffmpeg(
                [*source, "-frames:v", "1"]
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
