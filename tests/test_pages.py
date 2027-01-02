import json
import os
import re
import shutil
import time

import pytest
from conftest import ACCESS, PUBLIC_URL, FakeTranscriber, FakeVerifier
from starlette.testclient import TestClient
from test_oauth import sign_in
from test_tools import ID, URL, call  # noqa: F401

from clipleser import history, media, render
from clipleser.app import create_app
from clipleser.history import History
from clipleser.library import Library
from clipleser.pages import Entry, page_numbers, paginate

TIKTOK_ID = "7106594312292453675"
DETAIL = f"/status/{TIKTOK_ID}"
FORM = {**ACCESS, "origin": PUBLIC_URL}


def page(web, path="/status", status=200):
    response = web.get(path, headers=ACCESS)
    assert response.status_code == status
    return response.text


def store(settings, tiktok_id, description="Ein Test", added=1.0, spoken="", folder="sprache"):
    """Put a finished video into the archive without processing one."""
    path = settings.videos_dir / tiktok_id
    (path / folder).mkdir(parents=True)
    info = {"id": tiktok_id, "url": URL, "uploader": "erika", "description": description}
    info |= {"timestamp": None, "duration": 48.0, "has_audio": True, "added": added}
    segments = [{"second": 0.0, "text": spoken}] if spoken else []
    (path / "info.json").write_text(json.dumps(info))
    (path / "transcript.json").write_text(json.dumps({"language": "de", "segments": segments}))
    (path / folder / media.FRAMES_FILE).write_text("[]")
    return path


@pytest.fixture
def open_web(settings):
    """Starts the app after the test has filled the archive."""
    clients = []

    def start():
        app = create_app(settings, Library(settings, FakeTranscriber()), FakeVerifier())
        client = TestClient(app, base_url=PUBLIC_URL, follow_redirects=False)
        clients.append(client)
        return client.__enter__()

    yield start
    for client in clients:
        client.__exit__(None, None, None)


@pytest.mark.parametrize("headers", [{}, {"cf-access-jwt-assertion": "forged"}])
@pytest.mark.parametrize(
    "path",
    ["/status", "/status/", "/status?a=/health", "/status/zugaenge", "/status/einstellungen"]
    + [DETAIL + end for end in ("", "/video", "/vorschau", "/json", "/bild/sprache/001.webp")],
)
def test_needs_cloudflare_access(web, call, path, headers):  # noqa: F811
    call("video_lesen", url=URL)
    response = web.get(path, headers=headers)

    assert response.status_code == 403
    assert response.text == "Nur über Cloudflare Access erreichbar"


@pytest.mark.parametrize("path", ["/status", "/status/zugaenge", DETAIL + "/loeschen"])
def test_forms_need_access_and_the_own_origin(web, call, path):  # noqa: F811
    call("video_lesen", url=URL)

    assert web.post(path, headers={"origin": PUBLIC_URL}).status_code == 403
    assert web.post(path, headers=ACCESS).status_code == 403
    foreign = {**ACCESS, "origin": "https://example.com"}
    assert web.post(path, headers=foreign).status_code == 403
    assert "Ein Test" in page(web)


def test_empty(web):
    assert "Noch keine Videos gelesen." in page(web)
    assert "MCP nicht verbunden" in page(web)


def test_finished_video(web, call):  # noqa: F811
    call("video_lesen", url=URL)
    text = page(web, DETAIL)

    assert "Offen" in text
    assert "0:06 · 2 Bilder · Transkript de · gerade" in text
    assert "Hallo Welt" in text
    assert "MCP verbunden · claude.ai" in text
    assert "data-busy>" not in text
    assert web.get(DETAIL + "/vorschau", headers=ACCESS).headers["content-type"] == "image/webp"
    image = web.get(DETAIL + "/bild/sprache/001.webp", headers=ACCESS)
    assert image.status_code == 200
    assert image.headers["cache-control"].startswith("private")


def test_original_video_can_be_downloaded(web, call, sample_video):  # noqa: F811
    call("video_lesen", url=URL)
    response = web.get(DETAIL + "/video", headers=ACCESS)

    assert response.content == sample_video.read_bytes()
    assert response.headers["content-type"] == "video/mp4"
    assert "attachment" in response.headers["content-disposition"]
    assert TIKTOK_ID in response.headers["content-disposition"]


def test_copy_text_has_everything(open_web, settings):
    store(settings, TIKTOK_ID, "Vögel füttern #vogelhaus", spoken="Das ist <b>Futter</b>")
    text = page(open_web(), DETAIL)
    copied = text.split('<pre id="full-text" hidden>')[1].split("</pre>")[0]

    assert copied.splitlines() == [
        "Vögel füttern",
        "",
        "Konto: @erika",
        f"Link: {URL}",
        "Dauer: 0:48",
        "Tags: Tiere, vogelhaus",
        "",
        "Beschreibung:",
        "Vögel füttern #vogelhaus",
        "",
        "Gesprochener Text:",
        "[00:00] Das ist &lt;b&gt;Futter&lt;/b&gt;",
    ]
    assert '<pre id="transcript" hidden>Das ist &lt;b&gt;Futter' in text


def test_json(web, call):  # noqa: F811
    call("video_lesen", url=URL)
    content = web.get(DETAIL + "/json", headers=ACCESS).json()

    assert content["titel"] == "Ein Test"
    assert content["gesprochener_text"] == [{"sekunde": 1.0, "text": "Hallo Welt"}]
    assert content["bilder_sekunden"] == [0, 4]


def test_videos_stay_for_good(open_web, settings):
    path = store(settings, TIKTOK_ID, added=0)
    os.utime(path / "info.json", (0, 0))
    web = open_web()
    time.sleep(0.2)

    assert "Ein Test" in page(web)
    assert path.exists()


def test_video_from_before_the_archive_is_completed(open_web, settings, sample_video):
    path = store(settings, TIKTOK_ID)
    shutil.copy(sample_video, path / "video.mp4")
    (path / "sprache" / media.FRAMES_FILE).rename(path / "sprache" / "images-1.json")
    info = json.loads((path / "info.json").read_text())
    del info["added"]
    (path / "info.json").write_text(json.dumps(info))
    leftover = settings.videos_dir / "11111"
    leftover.mkdir()
    old = {ID: {"state": "fertig", "time": 1.0}, "22222-sprache": {"state": "fertig", "time": 1.0}}
    settings.history_file.write_text(json.dumps(old))
    web = open_web()

    for _ in range(100):
        if "2 Bilder" in page(web, DETAIL):
            break
        time.sleep(0.1)
    assert "2 Bilder" in page(web, DETAIL)
    assert "gerade" in page(web, DETAIL)
    assert "22222" not in page(web)
    assert web.get(DETAIL + "/vorschau", headers=ACCESS).status_code == 200
    assert not leftover.exists()


def test_filter_and_sort(open_web, settings):
    store(settings, "11111", "Brot backen #rezept", added=1)
    store(settings, "22222", "Hund und Katze #dackel", added=2)
    store(settings, "33333", "Schönen Tag", added=3)
    web = open_web()

    def titles(query):
        text = page(web, f"/status?{query}").split('<ul class="entries">')[1]
        found = {title: text.find(f"<strong>{title}") for title in ("Brot", "Hund", "Schönen")}
        return [title for title in sorted(found, key=found.get) if found[title] >= 0]

    assert titles("") == ["Schönen", "Hund", "Brot"]
    assert titles("sortierung=aelteste") == ["Brot", "Hund", "Schönen"]
    assert titles("sortierung=thema") == ["Brot", "Hund", "Schönen"]
    assert titles("tag=Tiere") == ["Hund"]
    assert titles("tag=dackel") == ["Hund"]
    assert "Kein Video mit diesem Tag" in page(web, "/status?tag=<script>")
    assert "<script>" not in page(web, "/status?tag=<script>").replace("<script src", "")


def test_reading_from_the_page(web):
    response = web.post("/status", data={"url": f" {URL} "}, headers=FORM)
    assert response.status_code == 303
    assert response.headers["location"] == DETAIL

    for _ in range(100):
        if "Hallo Welt" in page(web, DETAIL):
            break
        time.sleep(0.1)
    assert "Hallo Welt" in page(web, DETAIL)


@pytest.mark.parametrize(
    ("url", "message"),
    [("", "Füg zuerst"), ("https://example.com/&quot;<b>", "nur https-Links von TikTok")],
)
def test_wrong_link_stays_in_the_field(web, url, message):
    response = web.post("/status", data={"url": url}, headers=FORM)

    assert response.status_code == 400
    assert message in response.text
    assert "<b>" not in response.text


def test_reading_again_keeps_the_date(web, call, settings):  # noqa: F811
    call("video_lesen", url=URL)
    path = settings.videos_dir / TIKTOK_ID / "info.json"
    before = path.read_text()
    call("video_lesen", url=URL, modus="bildschirm")

    assert path.read_text() == before


def test_failed_video_shows_the_reason(web, call, tmp_path):  # noqa: F811
    (tmp_path / "fail").write_text("ERROR: Your IP address is blocked from accessing this post")
    call("video_lesen", url=URL)
    assert "Fehler" in page(web)
    assert "TikTok blockiert den Server" in page(web, DETAIL)

    (tmp_path / "fail").unlink()
    call("video_lesen", url=URL)
    assert "Offen" in page(web)
    assert "blockiert" not in page(web, DETAIL)


def test_failed_second_attempt_keeps_the_result(open_web, settings):
    store(settings, TIKTOK_ID)
    History(settings.history_file).record(ID, history.FAILED, error="kaputt")
    text = page(open_web(), DETAIL)

    assert "Offen" in text
    assert "kaputt" not in text


def test_delete(web, call, settings):  # noqa: F811
    call("video_lesen", url=URL)
    response = web.post(DETAIL + "/loeschen", headers=FORM)

    assert response.headers["location"] == "/status"
    assert not (settings.videos_dir / TIKTOK_ID).exists()
    assert "Noch keine Videos" in page(web)
    page(web, DETAIL, 404)
    assert call("video_seite", video_id=ID)["isError"]


def test_running_video_cannot_be_deleted(web, transcriber, monkeypatch, settings):
    original = transcriber.transcribe

    def slow(folder, language, has_audio, progress):
        progress(0.5)
        time.sleep(1.5)
        original(folder, language, has_audio, progress)

    monkeypatch.setattr(transcriber, "transcribe", slow)
    web.post("/status", data={"url": URL}, headers=FORM)
    for _ in range(100):
        if "Läuft · 72 %" in page(web):
            break
        time.sleep(0.05)
    text = page(web, DETAIL)

    assert "Läuft · 72 %" in text
    assert "Ein Test" in text
    assert "data-busy>" in text
    assert web.post(DETAIL + "/loeschen", headers=FORM).status_code == 409
    assert (settings.videos_dir / TIKTOK_ID).exists()


@pytest.mark.parametrize(
    "path",
    ["/status/abc", "/status/123", "/status/99999", "/status/..%2F..%2Fetc"]
    + ["/status/99999/video", "/status/99999/vorschau", "/status/99999/json"]
    + [DETAIL + "/bild/sprache/..%2F..%2Finfo.json", DETAIL + "/bild/..%2F/001.webp"]
    + [DETAIL + "/bild/sprache/999.webp", DETAIL + "/info.json"],
)
def test_unknown_addresses(open_web, settings, path):
    store(settings, TIKTOK_ID)

    assert open_web().get(path, headers=ACCESS).status_code == 404


def test_foreign_text_is_escaped(open_web, settings):
    store(settings, TIKTOK_ID, "<script>alert(1)</script> #<b>", spoken="<img src=x>")
    text = page(open_web(), DETAIL)

    assert "&lt;script&gt;alert(1)" in text
    assert "<script>alert" not in text
    assert "<img src=x>" not in text


def test_damaged_video_does_not_stop_the_app(open_web, settings):
    store(settings, TIKTOK_ID)
    (store(settings, "11111") / "info.json").write_text("{")

    assert "Ein Test" in page(open_web())


def test_full_disk_stops_new_videos(web, settings, monkeypatch):
    object.__setattr__(settings, "min_free_gb", 10**6)
    web.post("/status", data={"url": URL}, headers=FORM)
    for _ in range(100):
        if "GB frei" in page(web, DETAIL):
            break
        time.sleep(0.05)

    assert "Lösch zuerst alte Videos" in page(web, DETAIL)


def test_disconnect(web):
    client_id, tokens = sign_in(web)
    assert "claude.ai trennen?" in page(web, "/status/zugaenge")
    assert client_id in page(web, "/status/zugaenge")

    web.post("/status/zugaenge", data={"zugang": client_id}, headers=FORM)
    assert "Noch kein Programm verbunden" in page(web, "/status/zugaenge")
    bearer = {"authorization": f"Bearer {tokens['access_token']}"}
    assert web.post("/mcp", json={}, headers=bearer).status_code == 401


def test_settings_page(web):
    text = page(web, "/status/einstellungen")

    assert "dauerhaft, bis du löschst" in text
    assert "15 Minuten" in text


def test_assets_are_local_and_colors_stay_in_the_style_sheet(web):
    for name in ("app.css", "app.js", "fonts.css", "fonts/inter-latin-400-normal.woff2"):
        assert web.get(f"/assets/{name}").status_code == 200
    assert web.get("/assets/../app.py").status_code == 404
    assert web.get("/assets/%2e%2e/app.py").status_code == 404
    style = web.get("/assets/app.css").text
    assert "http" not in style + web.get("/assets/fonts.css").text
    assert "color: var(--color-accent);" not in style.replace("border-color", "")
    assert "#" not in style.split("color-scheme: light")[1]


def test_icons_for_browser_tab_and_home_screen(web):
    text = page(web, "/status")
    links = dict(re.findall(r'<link rel="(apple-touch-icon|manifest)" href="([^"]+)"', text))
    icons = re.findall(r'<link rel="icon" href="([^"]+)"', text)
    assert len(icons) == 2
    # The phone may fetch these without the Cloudflare sign-in, so they must be public.
    for address in [*icons, *links.values()]:
        assert address.startswith("/assets/")
        assert web.get(address).status_code == 200

    touch_icon = web.get(links["apple-touch-icon"]).content
    assert touch_icon[16:24] == (180).to_bytes(4) * 2
    # Color type 2 has no alpha channel. iOS fills transparent areas on its own.
    assert touch_icon[25] == 2

    response = web.get(links["manifest"])
    assert response.headers["content-type"].startswith("application/manifest+json")
    assert "manifest-src 'self'" in response.headers["content-security-policy"]
    manifest = response.json()
    assert manifest["start_url"] == "/status"
    for icon in manifest["icons"]:
        assert web.get(f"/assets/{icon['src']}").status_code == 200


def test_wording_of_times_and_sizes():
    noon = 1_766_746_800  # 26.12.2025, 12:00 in Berlin
    for seconds, text in [
        (30, "gerade"),
        (240, "vor 4 Min."),
        (3700, "vor 1 Std."),
        (13 * 3600, "gestern"),
        (3 * 86400, "vor 3 Tagen"),
        (30 * 86400, "26.11.2025"),
    ]:
        assert render.ago(noon - seconds, noon) == text
    assert render.size(18.2 * 1024**2) == "18 MB"
    assert render.size(1.5 * 1024**2) == "1,5 MB"
    assert render.size(2.5 * 1024**3) == "2,5 GB"


def test_restart_ends_running_videos(tmp_path):
    path = tmp_path / "history.json"
    History(path).record(ID, history.RUNNING)

    [(_, entry)] = History(path).latest()
    assert entry["state"] == history.FAILED
    assert "Neustart" in entry["error"]


def test_history_stays_small_and_survives_damage(tmp_path):
    path = tmp_path / "history.json"
    entries = History(path)
    for number in range(history.MAX_ENTRIES + 5):
        entries.record(f"{number + 10000}-sprache", history.FAILED)
    assert len(json.loads(path.read_text())) == history.MAX_ENTRIES
    newest = f"{10000 + history.MAX_ENTRIES + 4}-sprache"
    assert entries.latest()[0][0] == newest

    entries.forget(newest, "unknown")
    assert newest not in dict(entries.latest())

    path.write_text("{")
    assert History(path).latest() == []


def change_tags(web, **data):
    return web.post(DETAIL + "?tag=Tiere", data=data, headers=FORM)


def tags_of(web):
    content = web.get(DETAIL + "/json", headers=ACCESS).json()
    return content["themen"], content["eigene_tags"], content["hashtags"]


def test_own_tags(open_web, settings):
    store(settings, TIKTOK_ID, "Vögel füttern #vogelhaus")
    store(settings, "11111", "Schönen Tag")
    web = open_web()

    response = change_tags(web, tag=" #Geschenkidee,  Für   Papa , geschenkidee, tiere, garten,")
    assert response.headers["location"] == DETAIL + "?tag=Tiere"
    # No tag twice, and known topics keep their spelling.
    expected = (["Tiere"], ["Geschenkidee", "Für Papa", "Garten"], ["vogelhaus"])
    assert tags_of(web) == expected
    assert "Vögel" in page(web, "/status?tag=Geschenkidee")
    assert "Schönen" not in page(web, "/status?tag=Geschenkidee").split("<ul")[1]

    # They survive a restart.
    assert tags_of(open_web()) == expected


def test_tags_can_be_removed_and_come_back(open_web, settings):
    store(settings, TIKTOK_ID, "Vögel füttern #vogelhaus")
    web = open_web()
    change_tags(web, tag="Papa")

    for tag in ("Tiere", "vogelhaus", "Papa", "unbekannt"):
        change_tags(web, entfernen=tag)
    assert tags_of(web) == ([], [], [])
    assert tags_of(open_web()) == ([], [], [])

    change_tags(web, tag="tiere")
    assert tags_of(web) == ([], ["Tiere"], [])


def test_tags_are_checked(open_web, settings):
    store(settings, TIKTOK_ID)
    web = open_web()

    assert "höchstens 40 Zeichen" in change_tags(web, tag="x" * 41).text
    assert "Mehr als 20" in change_tags(web, tag=",".join(map(str, range(21)))).text
    assert change_tags(web, tag=" # , ").status_code == 303
    assert tags_of(web) == ([], [], [])
    change_tags(web, tag="<script>")
    assert "&lt;script&gt;" in page(web, DETAIL)
    assert web.post("/status/99999", data={"tag": "x"}, headers=FORM).status_code == 404
    assert web.post(DETAIL, data={"tag": "x"}, headers=ACCESS).status_code == 403
    assert web.post(DETAIL, data={"tag": "x"}).status_code == 403


def test_wrong_tag_stays_in_the_field(open_web, settings):
    store(settings, TIKTOK_ID)
    web = open_web()

    response = change_tags(web, tag='"><b>' + "x" * 41)

    assert response.status_code == 400
    assert 'aria-describedby="tag-error"' in response.text
    assert 'id="tag-error" role="alert">Ein Tag darf höchstens 40 Zeichen' in response.text
    assert f'value="&#34;&gt;&lt;b&gt;{"x" * 41}"' in response.text
    # The video and the filter of the list are still there.
    assert "Ein Test" in response.text
    assert f'action="{DETAIL}?tag=Tiere#own-tag"' in response.text
    assert "tag-error" not in page(web, DETAIL)


def set_done(web, value, headers=FORM, path=DETAIL):
    data = {"erledigt": value}
    return web.post(f"{path}/erledigt?tag=Tiere", data=data, headers=headers)


def test_tick_off(open_web, settings):
    store(settings, TIKTOK_ID)
    store(settings, "11111", "Schönen Tag")
    web = open_web()
    assert "Abhaken" in page(web, DETAIL)
    assert "✓ Erledigt" not in page(web)

    assert set_done(web, "ja").headers["location"] == f"{DETAIL}?tag=Tiere"
    # It survives a restart, and only counts for this video.
    web = open_web()
    text = page(web, DETAIL)
    assert text.count('class="entry done"') == 1
    assert text.count('<span class="badge ok">✓ Erledigt</span>') == 1
    assert "Abhaken" not in text
    assert web.get(f"{DETAIL}/json", headers=ACCESS).json()["erledigt"] is True

    set_done(web, "nein")
    set_done(web, "nein")
    assert "✓ Erledigt" not in page(web, DETAIL)
    assert web.get(f"{DETAIL}/json", headers=ACCESS).json()["erledigt"] is False


def listed(web, query=""):
    text = page(web, f"/status{query}")
    return re.findall(r'class="entry[^"]*" href="/status/(\d+)', text), text


def test_pages_have_ten_finished_videos_and_every_open_one(open_web, settings):
    finished = [str(20000 + number) for number in range(25)]
    for age, post_id in enumerate(finished):
        path = store(settings, post_id, "Hund #dackel", added=1000 - age)
        (path / "done.json").write_text("{}")
    store(settings, "11111", "Alt und offen #dackel", added=1)
    store(settings, "11112", "Neu und offen #dackel", added=2000)
    web = open_web()

    first, text = listed(web)
    assert first == ["11112", *finished[:10], "11111"]
    assert 'href="/status?seite=2#videos"' in text
    assert 'href="/status#videos" aria-label="Seite 1" aria-current="page"' in text
    assert listed(web, "?seite=2")[0] == ["11112", *finished[10:20], "11111"]
    last, text = listed(web, "?seite=3")
    assert last == ["11112", *finished[20:], "11111"]
    # Opening a video keeps the page, another order or tag starts again.
    assert f'href="/status/{finished[20]}?seite=3"' in text
    assert 'href="/status?sortierung=thema"' in text
    assert 'href="/status?tag=dackel"' in text
    # Filter, search and order keep the same rule.
    for query in ("?tag=dackel", "?suche=dackel", "?sortierung=aelteste"):
        found, text = listed(web, query)
        assert len(found) == 12
        assert {"11111", "11112"} <= set(found)
        assert f"{query}&amp;seite=2#videos" in text

    assert listed(web, "?seite=99")[0] == last
    for wrong in ("0", "-1", "x", "²", "9999999"):
        assert listed(web, f"?seite={wrong}")[0] == first

    # Ticking off the old one moves it to its place among the finished ones.
    set_done(web, "ja", path="/status/11111")
    assert "11111" not in listed(web)[0]
    assert "11111" in listed(web, "?seite=3")[0]


def test_few_videos_need_no_pages(open_web, settings):
    for number in range(12):
        store(settings, str(20000 + number))
    found, text = listed(open_web())
    assert len(found) == 12
    assert 'class="pages"' not in text


def test_failed_videos_stay_in_sight():
    failed = Entry("11111", "Fehler", 1.0, state=history.FAILED, done=True)
    finished = [Entry(str(20000 + n), "Fertig", 2.0, done=True) for n in range(11)]
    assert paginate([*finished, failed], 2) == ([finished[10], failed], 2, 2)
    assert paginate([], 1) == ([], 1, 1)


@pytest.mark.parametrize(
    ("number", "count", "numbers"),
    [
        (1, 2, [1, 2]),
        (1, 9, [1, 2, None, 9]),
        (3, 5, [1, 2, 3, 4, 5]),
        (4, 9, [1, 2, 3, 4, 5, None, 9]),
        (5, 9, [1, None, 4, 5, 6, None, 9]),
        (9, 9, [1, None, 8, 9]),
    ],
)
def test_page_numbers(number, count, numbers):
    assert page_numbers(number, count) == numbers


def test_tick_off_is_protected(open_web, settings):
    store(settings, TIKTOK_ID)
    web = open_web()

    assert set_done(web, "ja", headers=ACCESS).status_code == 403
    assert set_done(web, "ja", headers={"origin": PUBLIC_URL}).status_code == 403
    assert set_done(web, "ja", path="/status/99999").status_code == 404
    assert "✓ Erledigt" not in page(web)


def test_buttons_say_what_is_running(open_web, settings):
    store(settings, TIKTOK_ID)
    web = open_web()
    sign_in(web)

    for path in ("/status", DETAIL, "/status/zugaenge"):
        submits = re.findall(r"<button(?![^>]*type=.button)[^>]*>", page(web, path))
        # The crosses at the tags only have room for a symbol, they are locked without words.
        silent = [b for b in submits if "data-busy-label" not in b and "entfernen" not in b]
        assert submits
        assert not silent
