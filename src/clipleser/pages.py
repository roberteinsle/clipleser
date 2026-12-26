"""The web interface behind Cloudflare Access: archive, connections and settings."""

import asyncio
import io
import json
import re
import shutil
import zipfile
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx2
from mcp.server import MCPServer
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)

from clipleser import history, projects, render
from clipleser.archive import Video, is_id
from clipleser.config import Settings
from clipleser.errors import VideoError
from clipleser.library import Library, parse_video_id
from clipleser.links import resolve_video_id
from clipleser.oauth import OAuthProvider
from clipleser.search import MAX_QUERY_CHARS, Result
from clipleser.tags import TOPICS
from clipleser.web import STATUS_PATH, is_same_origin

PAGE_SIZE = 50
MAX_TAGS = 10
BEST = "treffer"
SORTS = {"neueste": "Neueste", "aelteste": "Älteste", "thema": "Thema"}
NO_TOPIC = "Ohne Thema"
FRAME_PARTS = ("id", "mode", "name")
VERSION_FILE = Path("/app/VERSION_HASH")
# Personal content: browsers may keep it, Cloudflare may not.
PRIVATE = {"Cache-Control": "private, max-age=86400"}


@dataclass(frozen=True)
class Entry:
    """One line of the list: an archived video, or one that is waiting, running or failed."""

    id: str
    title: str
    time: float
    duration: float | None = None
    photos: int = 0
    state: str = "fertig"
    percent: int | None = None
    error: str | None = None
    topic: str = NO_TOPIC
    tags: list[str] = field(default_factory=list)
    archived: bool = False

    @property
    def is_busy(self) -> bool:
        return self.state in (history.WAITING, history.RUNNING)


def entries(library: Library) -> list[Entry]:
    found = {
        video.id: Entry(
            id=video.id,
            title=video.title,
            time=video.added,
            duration=video.duration,
            photos=video.photos,
            topic=video.topic or NO_TOPIC,
            tags=video.tags,
            archived=True,
        )
        for video in library.archive.all()
    }
    # Oldest first: with both modes in the history, the newer one counts.
    for video_id, job in reversed(library.history.latest()):
        tiktok_id, _ = parse_video_id(video_id)
        known = found.get(tiktok_id)
        if known and known.archived and job["state"] == history.FAILED:
            # A second attempt failed, but the first result is still there.
            continue
        found[tiktok_id] = Entry(
            id=tiktok_id,
            title=job.get("title") or (known.title if known else f"TikTok-Video {tiktok_id}"),
            time=known.time if known else job["time"],
            duration=job.get("duration") or (known.duration if known else None),
            photos=known.photos if known else 0,
            state=job["state"],
            percent=job.get("percent"),
            error=job.get("error"),
            topic=known.topic if known else NO_TOPIC,
            tags=known.tags if known else [],
            archived=bool(known and known.archived),
        )
    return list(found.values())


def sort(items: list[Entry], order: str) -> list[Entry]:
    items = sorted(items, key=lambda entry: entry.time, reverse=order != "aelteste")
    if order == "thema":
        items.sort(key=lambda entry: (entry.topic == NO_TOPIC, entry.topic.casefold()))
    return items


def count_tags(items: list[Entry]) -> list[tuple[str, int]]:
    """Topics and hashtags, the most frequent ones first."""
    counts = Counter(tag for entry in items for tag in entry.tags)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0].islower(), item[0]))


def full_text(video: Video, segments: list[dict]) -> str:
    """Everything worth taking along to another program, readable without further work."""
    facts = [
        ("Konto", f"@{video.uploader}" if video.uploader else None),
        ("Link", video.url),
        ("Veröffentlicht", render.date(video.published) if video.published else None),
        ("Fotos", str(video.photos))
        if video.photos
        else ("Dauer", render.duration(video.duration)),
        ("Tags", ", ".join(video.tags)),
    ]
    lines = [video.title, "", *(f"{name}: {value}" for name, value in facts if value)]
    if video.description:
        lines += ["", "Beschreibung:", video.description]
    if video.photos:
        return "\n".join(lines)
    spoken = [f"[{render.timestamp(s['second'])}] {s['text']}" for s in segments]
    lines += ["", "Gesprochener Text:", *(spoken or ["(kein gesprochener Text erkannt)"])]
    return "\n".join(lines)


def nearest_frame(frames: list[dict], second: float) -> int | None:
    """Index of the image that is on screen at this second. Repeated images were left out."""
    if not frames:
        return None
    return max((i for i, frame in enumerate(frames) if frame["second"] <= second), default=0)


def file_name(video: Video, suffix: str) -> str:
    words = " ".join(re.sub(r"[^\w\- ]+", " ", video.title).split())
    name = words[:60].strip() or "Video"
    return f"{name} ({video.id}).{suffix}"


def zip_photos(photos: list[Path]) -> bytes:
    """The originals in one file. Photos are compressed already, so they are only packed."""
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w", zipfile.ZIP_STORED) as archive:
        for photo in photos:
            archive.write(photo, photo.name)
    return content.getvalue()


def register_pages(
    server: MCPServer,
    library: Library,
    provider: OAuthProvider,
    client: httpx2.AsyncClient,
    settings: Settings,
) -> None:
    def show(template: str, status: int = 200, **values: object) -> Response:
        return render.page(template, status, connections=provider.connections(), **values)

    def not_found() -> Response:
        return show(
            "message.html",
            404,
            section="videos",
            title="Nicht gefunden",
            text="Dieses Video ist nicht im Archiv. Vielleicht hast du es gelöscht.",
        )

    def videos(
        request: Request,
        selected: str | None = None,
        status: int = 200,
        url: str = "",
        error: str | None = None,
    ) -> Response:
        query = request.query_params
        tag = query.get("tag", "")
        search = " ".join(query.get("suche", "").split())[:MAX_QUERY_CHARS]
        # A search shows its best results first, everything else the newest videos.
        sorts = {BEST: "Beste", **SORTS} if search else SORTS
        order = query.get("sortierung", "")
        order = order if order in sorts else next(iter(sorts))
        limit = query.get("anzahl", "")
        limit = int(limit) if re.fullmatch(r"[1-9]\d{0,5}", limit, re.ASCII) else PAGE_SIZE

        def link(path: str = STATUS_PATH, **changes: object) -> str:
            wanted = {
                "suche": search,
                "tag": tag,
                "sortierung": order,
                "anzahl": limit,
                **changes,
            }
            defaults = {
                "suche": "",
                "tag": "",
                "sortierung": BEST if wanted["suche"] else "neueste",
                "anzahl": PAGE_SIZE,
            }
            if wanted["sortierung"] == BEST:
                wanted["sortierung"] = defaults["sortierung"]
            values = {k: v for k, v in wanted.items() if v != defaults[k]}
            return f"{path}?{urlencode(values)}" if values else path

        def project_line(entry: Entry) -> str:
            video = library.archive.get(entry.id)
            return projects.summary(known_projects, video.marks) if video else ""

        known_projects = library.projects.all()
        everything = entries(library)
        result = library.archive.index.search(search) if search else Result()
        found = [e for e in everything if e.id in result.scores] if search else everything
        listed = sort([e for e in found if not tag or tag in e.tags], order)
        if order == BEST:
            listed.sort(key=lambda entry: -result.scores[entry.id])
        by_id = {entry.id: entry for entry in everything}
        if selected and selected not in by_id:
            return not_found()
        current = by_id[selected] if selected else (listed[0] if listed else None)
        detail = {}
        if current and current.archived:
            video = library.archive.get(current.id)
            segments = library.archive.segments(current.id)
            mode, frames = library.archive.frames(current.id)
            detail = {
                "video": video,
                "mode": mode,
                "frames": frames,
                "segments": [(s, nearest_frame(frames, s["second"])) for s in segments],
                "full_text": full_text(video, segments),
                "transcript": "\n".join(s["text"] for s in segments),
                "project_counts": projects.counts(known_projects, video.marks),
                "can_download": library.archive.file(current.id, "video.mp4") is not None,
            }

        def entry_tags(entry: Entry) -> list[str]:
            """Room is for three, so those that were searched for come first."""
            return sorted(
                entry.tags, key=lambda name: not any(hit for _, hit in result.mark(name))
            )[:3]

        tags = count_tags(found)
        shown = listed[:limit]
        return show(
            "videos.html",
            status,
            section="videos",
            entries=shown,
            search=search,
            max_query=MAX_QUERY_CHARS,
            complete=result.complete,
            mark=result.mark,
            entry_tags=entry_tags,
            projects=known_projects,
            project_states=projects.LABELS,
            project_line=project_line,
            snippets={e.id: library.archive.index.snippets(e.id, result) for e in shown}
            if search
            else {},
            total=len(listed),
            more=link(anzahl=limit + PAGE_SIZE) if len(listed) > limit else None,
            tags=tags[:MAX_TAGS],
            suggestions=sorted(
                {*TOPICS, *(name for entry in everything for name in entry.tags)}, key=str.casefold
            ),
            other_tags=sorted(tags[MAX_TAGS:], key=lambda item: item[0].casefold()),
            tag=tag,
            order=order,
            sorts=sorts,
            link=link,
            current=current,
            opened=selected is not None,
            busy=any(entry.is_busy for entry in everything),
            url=url,
            error=error,
            detail=detail,
        )

    def refused() -> Response:
        return show(
            "message.html",
            403,
            section="videos",
            title="Abgelehnt",
            text="Die Anfrage kam von einer anderen Seite.",
        )

    def route(
        path: str, method: str = "GET"
    ) -> Callable[[Callable[[Request], Awaitable[Response]]], None]:
        """Every form is checked for its origin, and every video ID before it is used."""

        def register(handler: Callable[[Request], Awaitable[Response]]) -> None:
            async def checked(request: Request) -> Response:
                if method == "POST" and not is_same_origin(request, settings.public_url):
                    return refused()
                if not is_id(request.path_params.get("id", "00000")):
                    return not_found()
                return await handler(request)

            server.custom_route(STATUS_PATH + path, methods=[method])(checked)

        return register

    @route("")
    async def overview(request: Request) -> Response:
        return videos(request)

    @route("", "POST")
    async def read_video(request: Request) -> Response:
        form = await request.form(max_files=0, max_fields=5)
        url = str(form.get("url", "")).strip()
        try:
            if not url:
                raise VideoError("Füg zuerst einen TikTok-Link ein.")
            tiktok_id = await resolve_video_id(url, client)
            library.start(tiktok_id, "sprache", None)
        except VideoError as error:
            return videos(request, status=400, url=url[:2000], error=str(error))
        return RedirectResponse(f"{STATUS_PATH}/{tiktok_id}", 303)

    @route("/zugaenge")
    async def connections(_request: Request) -> Response:
        return show("connections.html", section="zugaenge", mcp_url=settings.mcp_url)

    @route("/zugaenge", "POST")
    async def disconnect(request: Request) -> Response:
        form = await request.form(max_files=0, max_fields=5)
        provider.disconnect(str(form.get("zugang", "")))
        return RedirectResponse(f"{STATUS_PATH}/zugaenge", 303)

    def settings_page(status: int = 200, name: str = "", error: str | None = None) -> Response:
        stored = library.archive.all()
        return show(
            "settings.html",
            status,
            section="einstellungen",
            projects=library.projects.all(),
            max_name=projects.MAX_NAME_CHARS,
            name=name,
            error=error,
            count=len(stored),
            used=sum(video.size for video in stored),
            free=shutil.disk_usage(settings.data_dir).free,
            settings=settings,
            app_version=VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else "lokal",
        )

    @route("/einstellungen")
    async def overview_of_settings(_request: Request) -> Response:
        return settings_page()

    @route("/einstellungen/projekte", "POST")
    async def change_projects(request: Request) -> Response:
        """Without a project it adds one, with one it renames or deletes it."""
        form = await request.form(max_files=0, max_fields=5)
        project_id, name = str(form.get("projekt", "")), str(form.get("name", ""))
        try:
            if not project_id:
                library.projects.add(name)
            elif "loeschen" in form:
                library.projects.delete(project_id)
            else:
                library.projects.rename(project_id, name)
        except VideoError as error:
            return settings_page(400, "" if project_id else name[:200], str(error))
        return RedirectResponse(f"{STATUS_PATH}/einstellungen", 303)

    @route("/{id}")
    async def one_video(request: Request) -> Response:
        return videos(request, request.path_params["id"])

    @route("/{id}/loeschen", "POST")
    async def delete(request: Request) -> Response:
        try:
            library.delete(request.path_params["id"])
        except VideoError as error:
            return show(
                "message.html",
                409,
                section="videos",
                title="Noch nicht gelöscht",
                text=str(error),
            )
        return RedirectResponse(STATUS_PATH, 303)

    def back_to_video(request: Request) -> Response:
        """Keeps the filter of the list next to it."""
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(f"{STATUS_PATH}/{request.path_params['id']}{query}", 303)

    @route("/{id}/tags", "POST")
    async def change_tags(request: Request) -> Response:
        tiktok_id = request.path_params["id"]
        if library.archive.get(tiktok_id) is None:
            return not_found()
        form = await request.form(max_files=0, max_fields=5)
        try:
            if "entfernen" in form:
                library.archive.remove_tag(tiktok_id, str(form["entfernen"]))
            else:
                library.archive.add_tags(tiktok_id, str(form.get("tag", "")))
        except VideoError as error:
            return show(
                "message.html", 400, section="videos", title="Nicht gespeichert", text=str(error)
            )
        return back_to_video(request)

    @route("/{id}/projekt", "POST")
    async def mark_project(request: Request) -> Response:
        tiktok_id = request.path_params["id"]
        if library.archive.get(tiktok_id) is None:
            return not_found()
        form = await request.form(max_files=0, max_fields=5)
        try:
            project = library.projects.get(str(form.get("projekt", "")))
            library.archive.mark(tiktok_id, project.id, str(form.get("stand", "")))
        except VideoError as error:
            return show(
                "message.html", 400, section="videos", title="Nicht gespeichert", text=str(error)
            )
        return back_to_video(request)

    def send(path: Path | None, **options: object) -> Response:
        if path is None:
            return PlainTextResponse("Nicht gefunden", 404)
        return FileResponse(path, headers=PRIVATE, **options)

    @route("/{id}/vorschau")
    async def thumbnail(request: Request) -> Response:
        return send(library.archive.file(request.path_params["id"], "thumbnail.webp"))

    @route("/{id}/bild/{mode}/{name}")
    async def frame(request: Request) -> Response:
        return send(library.archive.frame_file(*(request.path_params[k] for k in FRAME_PARTS)))

    @route("/{id}/video")
    async def download(request: Request) -> Response:
        tiktok_id = request.path_params["id"]
        path = library.archive.file(tiktok_id, "video.mp4")
        name = file_name(library.archive.get(tiktok_id), "mp4") if path else None
        return send(path, filename=name, media_type="video/mp4")

    @route("/{id}/fotos")
    async def download_photos(request: Request) -> Response:
        tiktok_id = request.path_params["id"]
        photos = library.archive.photos(tiktok_id)
        if not photos:
            return PlainTextResponse("Nicht gefunden", 404)
        name = file_name(library.archive.get(tiktok_id), "zip")
        return Response(
            await asyncio.to_thread(zip_photos, photos),
            media_type="application/zip",
            headers={
                **PRIVATE,
                "Content-Disposition": f"attachment; filename*=utf-8''{quote(name)}",
            },
        )

    @route("/{id}/json")
    async def as_json(request: Request) -> Response:
        video = library.archive.get(request.path_params["id"])
        if video is None:
            return PlainTextResponse("Nicht gefunden", 404)
        _, frames = library.archive.frames(video.id)
        content = {
            "id": video.id,
            "titel": video.title,
            "konto": video.uploader,
            "link": video.url,
            "veroeffentlicht": render.date(video.published) if video.published else None,
            "dauer_sekunden": None if video.photos else round(video.duration, 1),
            "fotos": video.photos,
            "sprache": video.language,
            "themen": video.topics,
            "eigene_tags": video.own_tags,
            "hashtags": video.hashtags,
            "projekte": {
                project.name: projects.LABELS[video.marks.get(project.id, projects.OPEN)]
                for project in library.projects.all()
            },
            "beschreibung": video.description,
            "gesprochener_text": [
                {"sekunde": s["second"], "text": s["text"]}
                for s in library.archive.segments(video.id)
            ],
            "bilder_sekunden": [f["second"] for f in frames if "second" in f],
        }
        return Response(
            json.dumps(content, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="clipleser-{video.id}.json"',
                "Cache-Control": "no-store",
            },
        )
