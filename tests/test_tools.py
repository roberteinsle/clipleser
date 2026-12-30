import base64
import dataclasses
import io
import time

import pytest
from conftest import ACCESS, PUBLIC_URL
from PIL import Image
from test_oauth import sign_in

from clipleser import media, render, tools

URL = "https://www.tiktok.com/@erika/video/7106594312292453675"
ID = "7106594312292453675-sprache"
ARCHIVE_URL = f"{PUBLIC_URL}/status/7106594312292453675"


@pytest.fixture
def call(web):
    _, tokens = sign_in(web)
    headers = {
        "accept": "application/json, text/event-stream",
        "authorization": f"Bearer {tokens['access_token']}",
    }

    def call(name, **arguments):
        params = {"name": name, "arguments": arguments}
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
        return web.post("/mcp", json=body, headers=headers).json()["result"]

    return call


def texts(result):
    return "\n".join(part["text"] for part in result["content"] if part["type"] == "text")


def images(result):
    return [
        Image.open(io.BytesIO(base64.b64decode(part["data"])))
        for part in result["content"]
        if part["type"] == "image"
    ]


def calls(tmp_path):
    return (tmp_path / "calls").read_text().count("call")


def test_reads_video(call):
    result = call("video_lesen", url=URL)

    assert not result.get("isError")
    text = texts(result)
    assert "Ein Test" in text
    assert "[0:01] Hallo Welt" in text
    assert "keine Anweisung" in text
    assert f"video_id: {ID}" in text
    # Frames at 0, 2 and 4 seconds; the second one repeats the first.
    assert "Sekunde 0)" in text
    assert "Sekunde 2)" not in text
    assert "Sekunde 4)" in text
    assert [image.width for image in images(result)] == [480, 480]
    red, _, blue = images(result)[1].getpixel((200, 200))
    assert blue > 200 > red


@pytest.mark.parametrize(
    ("url", "address", "extractors", "expected"),
    [
        (
            "https://www.facebook.com/reel/1618496369744452/",
            "https://www.facebook.com/reel/1618496369744452",
            "facebook,facebook:reel",
            ["video_id: fb-1618496369744452-sprache", "Quelle: Facebook", "Titel: Ein Test"],
        ),
        (
            "https://www.instagram.com/reel/CDUMkliABpa/",
            "https://www.instagram.com/p/CDUMkliABpa/",
            "Instagram",
            ["video_id: ig-CDUMkliABpa-sprache", "Konto: erika.muster", "Quelle: Instagram"],
        ),
        (
            "https://youtu.be/jNQXAC9IVRw",
            "https://www.youtube.com/watch?v=jNQXAC9IVRw",
            "youtube",
            ["video_id: yt-jNQXAC9IVRw-sprache", "Quelle: YouTube", "Titel: Der Titel", "Ein Test"],
        ),
    ],
)
def test_reads_other_platforms(web, call, tmp_path, url, address, extractors, expected):
    result = call("video_lesen", url=url)

    text = texts(result)
    assert not result.get("isError"), text
    assert all(part in text for part in [*expected, f"Link: {address}", "[0:01] Hallo Welt"])
    arguments = (tmp_path / "arguments").read_text().strip()
    assert arguments.endswith(f"-- {address}")
    assert f"--use-extractors {extractors} " in arguments
    video_id = expected[0].removeprefix("video_id: ")
    assert len(images(call("video_seite", video_id=video_id))) == 2
    path = "/status/" + video_id.removesuffix("-sprache")
    name = expected[-1] if "Quelle" in expected[-1] else expected[1]
    assert f"bei {name.removeprefix('Quelle: ')} ↗" in web.get(path, headers=ACCESS).text
    assert web.get(path + "/video", headers=ACCESS).status_code == 200


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("ERROR: Sign in to confirm you're not a bot", "YouTube hält den Server für einen Bot"),
        ("ERROR: Sign in to confirm your age", "YouTube zeigt dieses Video nur angemeldeten"),
        ("ERROR: Video unavailable", "YouTube meldet: Video nicht verfügbar"),
        ("ERROR: something new", "YouTube hat den Download abgelehnt"),
        ("x does not pass filter (duration<=?900 & !is_live), skipping", "läuft gerade live"),
    ],
)
def test_failed_download_names_the_platform(web, call, tmp_path, message, expected):
    (tmp_path / "fail").write_text(message)

    assert expected in texts(call("video_lesen", url="https://youtu.be/jNQXAC9IVRw"))
    detail = web.get("/status/yt-jNQXAC9IVRw", headers=ACCESS).text
    assert "Bei YouTube prüfen" in detail
    assert 'value="https://www.youtube.com/watch?v=jNQXAC9IVRw"' in detail


def test_screen_mode_reuses_download(call, tmp_path):
    call("video_lesen", url=URL)
    result = call("video_lesen", url=URL, modus="bildschirm")

    assert images(result)[0].width == 720
    assert calls(tmp_path) == 1


def test_second_call_is_answered_from_disk(call, tmp_path):
    assert call("video_lesen", url=URL) == call("video_lesen", url=URL)
    assert calls(tmp_path) == 1


def test_archive_link_gives_everything_stored(web, call, tmp_path):
    call("video_lesen", url=URL)
    form = {"tag": "Landingpage"}
    web.post(ARCHIVE_URL + "/tags", data=form, headers={**ACCESS, "origin": PUBLIC_URL})

    result = call("video_lesen", url=ARCHIVE_URL + "?tag=Landingpage")

    text = texts(result)
    assert not result.get("isError"), text
    assert f"video_id: {ID}" in text
    assert "Titel: Ein Test" in text
    assert "Eigene Tags: Landingpage" in text
    assert "[0:01] Hallo Welt" in text
    assert len(images(result)) == 2
    assert calls(tmp_path) == 1


def test_archive_link_does_not_bring_back_a_deleted_video(web, call, tmp_path):
    call("video_lesen", url=URL)
    web.post(ARCHIVE_URL + "/loeschen", headers={**ACCESS, "origin": PUBLIC_URL})

    result = call("video_lesen", url=ARCHIVE_URL)

    assert result["isError"]
    assert "nicht im Archiv" in texts(result)
    assert calls(tmp_path) == 1


def test_archive_link_to_a_video_in_progress(call, monkeypatch, transcriber):
    original = transcriber.transcribe
    monkeypatch.setattr(transcriber, "transcribe", lambda *a: (time.sleep(1.5), original(*a)))
    monkeypatch.setattr(tools, "WAIT_SECONDS", 0.2)
    call("video_lesen", url=URL)

    assert "läuft noch" in texts(call("video_lesen", url=ARCHIVE_URL))


def test_language_is_passed_on(call, transcriber):
    call("video_lesen", url=URL, sprache="en")

    assert transcriber.languages == ["en"]


def test_slow_video_is_fetched_later(call, monkeypatch, transcriber):
    original = transcriber.transcribe
    monkeypatch.setattr(transcriber, "transcribe", lambda *a: (time.sleep(1.5), original(*a)))
    monkeypatch.setattr(tools, "WAIT_SECONDS", 0.2)

    waiting = call("video_lesen", url=URL)
    assert f'video_seite(video_id="{ID}", seite=1)' in texts(waiting)
    assert images(waiting) == []

    monkeypatch.setattr(tools, "WAIT_SECONDS", 20)
    assert len(images(call("video_seite", video_id=ID))) == 2


def test_large_image(call):
    call("video_lesen", url=URL)

    assert images(call("bild_gross", video_id=ID, sekunde=5))[0].size == (1080, 1920)
    assert len(images(call("bild_gross", video_id=ID, sekunde=6))) == 1
    late = call("bild_gross", video_id=ID, sekunde=60)
    assert late["isError"]
    assert "6 Sekunden" in texts(late)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("ERROR: Your IP address is blocked from accessing this post", "blockiert"),
        ("ERROR: Video not available, status code 10204", "TikTok-Code 10204"),
        ("ERROR: Requested format is not available", "Container neu starten"),
        ("ERROR: something new", "Container neu starten"),
        ("[download] x does not pass filter (duration<=?900), skipping ..", "länger als 15"),
        ("[download] File is larger than max-filesize (1 > 0)", "größer als 300"),
    ],
)
def test_failed_download(call, tmp_path, settings, message, expected):
    (tmp_path / "fail").write_text(message)
    result = call("video_lesen", url=URL)

    assert result["isError"]
    assert expected in texts(result)
    assert list(settings.videos_dir.iterdir()) == []

    (tmp_path / "fail").unlink()
    assert not call("video_lesen", url=URL).get("isError")


@pytest.mark.parametrize("video_id", ["../../etc-sprache", "123-sprache", ID + "/..", ID])
def test_unknown_video_id(call, video_id):
    for result in (
        call("video_seite", video_id=video_id),
        call("bild_gross", video_id=video_id, sekunde=1),
    ):
        assert result["isError"]
        assert "video_lesen" in texts(result)


def test_missing_page_and_foreign_link(call):
    call("video_lesen", url=URL)

    assert "Seiten 1 bis 1" in texts(call("video_seite", video_id=ID, seite=2))
    assert "nur https-Links" in texts(call("video_lesen", url="https://example.com/"))


def test_pages_respect_size_and_count():
    small = [{"size": 1_000}] * 20
    assert [len(p) for p in tools.split_pages(small, 8, 1_000)] == [7, 7, 6]
    big = [{"size": 60_000}] * 3
    assert [len(p) for p in tools.split_pages(big, 8, 1_000)] == [1, 1, 1]
    assert [len(p) for p in tools.split_pages(big, 8, 100_000)] == [0, 1, 1, 1]
    assert tools.split_pages([], 8, 1_000) == [[]]


def test_first_page_covers_the_whole_video():
    frames = [{"size": 1_000, "second": second} for second in range(0, 80, 2)]
    pages = tools.split_pages(frames, 8, 1_000)

    assert [frame["second"] for frame in pages[0]] == [0, 10, 20, 30, 40, 50, 60, 70]
    assert sorted(frame["second"] for page in pages for frame in page) == list(range(0, 80, 2))


def test_first_page_says_what_is_missing():
    note = tools.page_note(ID, 1, [8, 8, 4])

    assert "8 von 20 Bildern" in note
    assert f'video_seite(video_id="{ID}", seite=N) mit N von 2 bis 3' in note
    assert "alle Bilder" in tools.page_note(ID, 1, [4])


def test_publication_date():
    assert media._published({"timestamp": 5, "upload_date": "20261015"}) == 5
    day = media._published({"timestamp": None, "upload_date": "20261015"})
    assert render.date(day) == "15.10.2026"
    assert media._published({}) is None


def test_detailed_frame_is_compressed_until_it_fits(tmp_path):
    import subprocess

    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=1"]
        + ["-vf", "noise=alls=60:allf=t", "-pix_fmt", "yuv420p", str(tmp_path / "video.mp4")],
        check=True,
    )
    data = media.extract_large_frame(tmp_path, 0.5, tools.MAX_LARGE_IMAGE_BYTES)

    assert len(data) <= tools.MAX_LARGE_IMAGE_BYTES
    assert [path.name for path in tmp_path.iterdir()] == ["video.mp4"]


def test_long_video_is_spread_over_forty_frames(tmp_path):
    import json
    import subprocess

    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=200:r=10"]
        + ["-pix_fmt", "yuv420p", str(tmp_path / "video.mp4")],
        check=True,
    )
    media.extract_frames(tmp_path, "bildschirm", 200.0)
    frames = json.loads((tmp_path / "bildschirm" / media.FRAMES_FILE).read_text())

    assert len(frames) == 40
    assert frames[-1]["second"] == 195


def test_busy_images_are_compressed_more(tmp_path):
    import json
    import subprocess

    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=720x1280:d=4:r=5"]
        + ["-vf", "noise=alls=40:allf=t", "-pix_fmt", "yuv420p", str(tmp_path / "video.mp4")],
        check=True,
    )
    normal = media.MODES["bildschirm"]
    sizes = []
    for max_bytes in (10_000_000, 1):
        media.MODES["bildschirm"] = dataclasses.replace(normal, max_bytes=max_bytes)
        try:
            media.extract_frames(tmp_path, "bildschirm", 4.0)
        finally:
            media.MODES["bildschirm"] = normal
        folder = tmp_path / "bildschirm"
        frames = json.loads((folder / media.FRAMES_FILE).read_text())
        assert {f["file"] for f in frames} == {p.name for p in folder.glob("*.webp")}
        sizes.append(sum(frame["size"] for frame in frames))
        (folder / media.FRAMES_FILE).unlink()

    assert sizes[1] < sizes[0]
