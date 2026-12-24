import json

import pytest
from conftest import ACCESS
from test_tools import ID, URL, call  # noqa: F401

from clipleser import history
from clipleser.history import History


def page(web):
    response = web.get("/status", headers=ACCESS)
    assert response.status_code == 200
    return response.text


@pytest.mark.parametrize("path", ["/status", "/status/", "/status?a=/health"])
@pytest.mark.parametrize("headers", [{}, {"cf-access-jwt-assertion": "forged"}])
def test_needs_cloudflare_access(web, path, headers):
    response = web.get(path, headers=headers)

    assert response.status_code == 403
    assert "Videos" not in response.text


def test_empty(web):
    assert "Noch keine Videos" in page(web)


def test_finished_video(web, call):  # noqa: F811
    call("video_lesen", url=URL)
    text = page(web)

    assert "✓ Fertig" in text
    assert "erika: Ein Test" in text
    assert "https://www.tiktok.com/@_/video/7106594312292453675" in text
    assert "refresh" not in text


def test_reading_again_keeps_the_entry(web, call):  # noqa: F811
    call("video_lesen", url=URL)
    before = page(web)
    call("video_lesen", url=URL)

    assert page(web) == before


def test_failed_video_shows_the_reason(web, call, tmp_path):  # noqa: F811
    (tmp_path / "fail").write_text("ERROR: Your IP address is blocked from accessing this post")
    call("video_lesen", url=URL)
    assert "✗ Fehlgeschlagen" in page(web)
    assert "TikTok blockiert den Server" in page(web)

    (tmp_path / "fail").unlink()
    call("video_lesen", url=URL)
    assert "✓ Fertig" in page(web)
    assert "blockiert" not in page(web)


def test_foreign_text_is_escaped(web, settings, monkeypatch):
    entry = {"state": history.DONE, "time": 1.0, "uploader": "<b>x", "description": "<script>"}
    monkeypatch.setattr(History, "latest", lambda self: [(ID, entry)])

    assert "&lt;b&gt;x: &lt;script&gt;" in page(web)
    assert "<script>" not in page(web)


def test_running_video_refreshes_the_page(web, monkeypatch):
    entry = {"state": history.RUNNING, "time": 1.0}
    monkeypatch.setattr(History, "latest", lambda self: [(ID, entry)])

    assert "▶ Läuft" in page(web)
    assert 'http-equiv="refresh"' in page(web)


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
        entries.record(f"{number + 10000}-sprache", history.DONE)
    assert len(json.loads(path.read_text())) == history.MAX_ENTRIES
    assert entries.latest()[0][0] == "10054-sprache"

    entries.delete_before(float("inf"))
    assert entries.latest() == []

    path.write_text("{")
    assert History(path).latest() == []
