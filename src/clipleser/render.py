"""Templates, assets and German wording for times and sizes."""

import hashlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, PackageLoader, StrictUndefined
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, PlainTextResponse, Response

TIME_ZONE = ZoneInfo("Europe/Berlin")
STATIC = Path(__file__).parent / "static"
ASSETS = {str(p.relative_to(STATIC)): p for p in STATIC.rglob("*") if p.is_file()}
# Part of the asset addresses, so that browsers fetch changed files at once.
VERSION = hashlib.sha256(
    b"".join(ASSETS[name].read_bytes() for name in sorted(ASSETS))
).hexdigest()[:12]


def duration(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def timestamp(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


def date(when: float) -> str:
    return datetime.fromtimestamp(when, TIME_ZONE).strftime("%d.%m.%Y")


def ago(when: float, now: float | None = None) -> str:
    end = datetime.now(TIME_ZONE) if now is None else datetime.fromtimestamp(now, TIME_ZONE)
    start = datetime.fromtimestamp(when, TIME_ZONE)
    minutes = int((end - start).total_seconds() // 60)
    days = (end.date() - start.date()).days
    if minutes < 1:
        return "gerade"
    if minutes < 60:
        return f"vor {minutes} Min."
    if days == 0:
        return f"vor {minutes // 60} Std."
    if days == 1:
        return "gestern"
    return f"vor {days} Tagen" if days < 7 else date(when)


def size(count: float) -> str:
    megabytes = count / 1024**2
    if megabytes >= 1024:
        return f"{megabytes / 1024:.1f} GB".replace(".", ",")
    return f"{megabytes:.0f} MB" if megabytes >= 10 else f"{megabytes:.1f} MB".replace(".", ",")


_environment = Environment(
    loader=PackageLoader("clipleser"),
    autoescape=True,
    trim_blocks=True,
    lstrip_blocks=True,
    undefined=StrictUndefined,
)
_environment.filters |= {
    "duration": duration,
    "timestamp": timestamp,
    "date": date,
    "ago": ago,
    "size": size,
}
_environment.globals["version"] = VERSION


def page(template: str, status: int = 200, **values: object) -> Response:
    content = _environment.get_template(template).render(**values)
    return HTMLResponse(content, status, {"Cache-Control": "no-store"})


async def asset(request: Request) -> Response:
    """Style, script, icons and fonts. They are public in the repository and need no sign-in."""
    path = ASSETS.get(request.path_params["path"])
    if path is None:
        return PlainTextResponse("Nicht gefunden", 404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=2592000"})
