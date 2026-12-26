import pytest
from conftest import ACCESS, PUBLIC_URL
from test_pages import DETAIL, FORM, TIKTOK_ID, open_web, page, store  # noqa: F401

from clipleser import projects
from clipleser.projects import Projects

SETTINGS = "/status/einstellungen"


def change(web, **data):
    return web.post(f"{SETTINGS}/projekte", data=data, headers=FORM)


def ids(settings):
    return {project.name: project.id for project in Projects(settings.projects_file).all()}


def mark(web, project_id, state, headers=FORM, path=DETAIL):
    data = {"projekt": project_id, "stand": state}
    return web.post(f"{path}/projekt?tag=Tiere", data=data, headers=headers)


def states(web):
    return web.get(f"{DETAIL}/json", headers=ACCESS).json()["projekte"]


def test_mark_a_video_per_project(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID)
    web = open_web()
    assert "<h2>Projekte</h2>" not in page(web, DETAIL)
    for name in ("Werkstatt", " Garten  am Haus ", "Blog"):
        assert change(web, name=name).headers["location"] == SETTINGS
    known = ids(settings)
    assert list(known) == ["Blog", "Garten am Haus", "Werkstatt"]
    assert "3 offen: Blog, Garten am Haus, Werkstatt" in page(web)

    response = mark(web, known["Blog"], "umgesetzt")
    assert response.headers["location"] == f"{DETAIL}?tag=Tiere"
    mark(web, known["Werkstatt"], "unnoetig")
    expected = {"Blog": "Umgesetzt", "Garten am Haus": "Offen", "Werkstatt": "Nicht nötig"}
    assert states(web) == expected
    assert "1 offen: Garten am Haus" in page(web)
    assert "1 offen · 1 umgesetzt · 1 nicht nötig" in page(web, DETAIL)
    pressed = f'id="umgesetzt-{known["Blog"]}" class="umgesetzt" name="stand" value="umgesetzt"'
    assert f'{pressed} aria-pressed="true"' in page(web, DETAIL)
    assert page(web, DETAIL).count('aria-pressed="true"') == 3

    # It survives a restart, and can be taken back.
    web = open_web()
    assert states(web) == expected
    mark(web, known["Garten am Haus"], "unnoetig")
    assert "Umgesetzt: Blog" in page(web)
    mark(web, known["Blog"], "offen")
    assert states(web)["Blog"] == "Offen"


def test_todo_comes_first_in_the_list(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID)
    web = open_web()
    change(web, name="Blog")
    change(web, name="Werkstatt")
    known = ids(settings)

    mark(web, known["Werkstatt"], "todo")
    assert states(web) == {"Blog": "Offen", "Werkstatt": "Todo"}
    assert "1 offen · Todo: Werkstatt" in page(web)
    assert "1 offen · 1 Todo" in page(web, DETAIL)
    mark(web, known["Blog"], "umgesetzt")
    assert '<span class="meta">Todo: Werkstatt</span>' in page(web)


def test_renaming_keeps_the_marks_and_deleting_drops_them(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID)
    web = open_web()
    change(web, name="Blog")
    project_id = ids(settings)["Blog"]
    mark(web, project_id, "umgesetzt")

    change(web, projekt=project_id, name="blog")
    assert states(web) == {"blog": "Umgesetzt"}
    change(web, projekt=project_id, loeschen="1")
    assert states(web) == {}
    change(web, name="blog")
    assert states(web) == {"blog": "Offen"}


def test_project_names_are_checked(web, settings):
    change(web, name="Blog")
    change(web, name="Garten")

    for name, message in [
        (" ", "Gib dem Projekt einen Namen"),
        ("x" * 41, "höchstens 40 Zeichen"),
        ("bLOG", "gibt es schon"),
    ]:
        response = change(web, name=name)
        assert response.status_code == 400
        assert message in response.text
    assert "gibt es schon" in change(web, projekt=ids(settings)["Garten"], name="Blog").text
    assert "gibt es nicht mehr" in change(web, projekt="unbekannt", name="Neu").text
    assert list(ids(settings)) == ["Blog", "Garten"]

    change(web, name="<script>")
    assert "&lt;script&gt;" in page(web, SETTINGS)
    for number in range(projects.MAX_PROJECTS):
        response = change(web, name=str(number))
    assert "Mehr als 20" in response.text


def test_only_known_projects_states_and_videos(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID)
    web = open_web()
    change(web, name="Blog")
    project_id = ids(settings)["Blog"]

    assert mark(web, "unbekannt", "umgesetzt").status_code == 400
    assert mark(web, project_id, "fertig").status_code == 400
    assert mark(web, project_id, "umgesetzt", path="/status/99999").status_code == 404
    assert states(web) == {"Blog": "Offen"}


@pytest.mark.parametrize("path", [f"{SETTINGS}/projekte", f"{DETAIL}/projekt"])
@pytest.mark.parametrize("headers", [{"origin": PUBLIC_URL}, ACCESS])
def test_needs_access_and_the_own_origin(web, settings, path, headers):
    assert web.post(path, data={"name": "Blog"}, headers=headers).status_code == 403
    assert ids(settings) == {}


def test_damaged_file_is_kept(tmp_path):
    path = tmp_path / "projects.json"
    path.write_text("[{")

    assert Projects(path).all() == []
    assert (tmp_path / "projects.json.damaged").read_text() == "[{"
