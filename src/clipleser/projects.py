"""The operator's projects. What was done with a video is stored in the folder of the video."""

import json
import logging
import secrets
from dataclasses import dataclass
from pathlib import Path

from clipleser.errors import VideoError
from clipleser.media import write_json

logger = logging.getLogger(__name__)

OPEN = "offen"
TODO = "todo"
DONE = "umgesetzt"
NOT_NEEDED = "unnoetig"
LABELS = {OPEN: "Offen", TODO: "Todo", DONE: "Umgesetzt", NOT_NEEDED: "Nicht nötig"}
MAX_PROJECTS = 20
MAX_NAME_CHARS = 40


@dataclass(frozen=True)
class Project:
    # Never used twice, so a new project does not inherit the marks of a deleted one.
    id: str
    name: str


class Projects:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._projects: dict[str, Project] = {}
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            self._projects = {p["id"]: Project(p["id"], p["name"]) for p in stored}
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError):
            # Keep the file: without the IDs in it, all marks on the videos would be lost.
            logger.exception("The projects are not readable, see %s.damaged", path)
            path.replace(path.with_name(path.name + ".damaged"))

    def all(self) -> list[Project]:
        return sorted(self._projects.values(), key=lambda project: project.name.casefold())

    def get(self, project_id: str) -> Project:
        try:
            return self._projects[project_id]
        except KeyError:
            raise VideoError("Dieses Projekt gibt es nicht mehr.") from None

    def add(self, name: str) -> None:
        if len(self._projects) >= MAX_PROJECTS:
            raise VideoError(f"Mehr als {MAX_PROJECTS} Projekte gehen nicht.")
        self._store(Project(secrets.token_hex(4), self._checked(name)))

    def rename(self, project_id: str, name: str) -> None:
        self.get(project_id)
        self._store(Project(project_id, self._checked(name, project_id)))

    def delete(self, project_id: str) -> None:
        if self._projects.pop(project_id, None):
            self._save()

    def _checked(self, name: str, project_id: str | None = None) -> str:
        name = " ".join(name.split())
        if not name:
            raise VideoError("Gib dem Projekt einen Namen.")
        if len(name) > MAX_NAME_CHARS:
            raise VideoError(f"Ein Projektname darf höchstens {MAX_NAME_CHARS} Zeichen haben.")
        others = (p for p in self._projects.values() if p.id != project_id)
        if name.casefold() in (other.name.casefold() for other in others):
            raise VideoError(f"Das Projekt „{name}“ gibt es schon.")
        return name

    def _store(self, project: Project) -> None:
        self._projects[project.id] = project
        self._save()

    def _save(self) -> None:
        write_json(self._path, [{"id": p.id, "name": p.name} for p in self._projects.values()])


def counts(projects: list[Project], marks: dict[str, str]) -> str:
    """How often each state occurs, for the folded list of one video."""
    found = [marks.get(project.id, OPEN) for project in projects]
    return " · ".join(
        f"{found.count(state)} {label if state == TODO else label.lower()}"
        for state, label in LABELS.items()
        if state in found
    )


def summary(projects: list[Project], marks: dict[str, str]) -> str:
    """One line for the list: what is left to do or to decide, otherwise where it was used."""
    names = {
        state: [p.name for p in projects if marks.get(p.id, OPEN) == state] for state in LABELS
    }
    if names[TODO]:
        undecided = f"{len(names[OPEN])} offen · " if names[OPEN] else ""
        return f"{undecided}Todo: {', '.join(names[TODO])}"
    if names[OPEN]:
        return f"{len(names[OPEN])} offen: {', '.join(names[OPEN])}"
    if names[DONE]:
        return f"Umgesetzt: {', '.join(names[DONE])}"
    return "Für kein Projekt nötig" if projects else ""
