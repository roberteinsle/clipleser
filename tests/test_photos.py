import io
import json
import zipfile

import httpx2
import pytest
from conftest import ACCESS, PUBLIC_URL
from PIL import Image
from test_tools import call, images, texts  # noqa: F401

from clipleser import photos, tools

POST_ID = "7106594312292453999"
URL = f"https://www.tiktok.com/@erika/photo/{POST_ID}"
VIDEO_ID = f"{POST_ID}-sprache"
DETAIL = f"/status/{POST_ID}"
CDN = "https://p16-common-sign.tiktokcdn-us.com"
COLORS = ["red", "red", "blue"]


def picture(color, kind="JPEG"):
    data = io.BytesIO()
    Image.new("RGB", (1200, 1500), color).save(data, kind)
    return data.getvalue()


def write_page(path, urls, **changes):
    item = {
        "id": POST_ID,
        "desc": "Mehr im Profil #webdesign",
        "createTime": "1794931052",
        "author": {"uniqueId": "erika"},
        "imagePost": {
            "title": "Drei Tipps für Farben!",
            "images": [{"imageURL": {"urlList": u}} for u in urls],
        },
    } | changes
    data = {"__DEFAULT_SCOPE__": {"webapp.video-detail": {"itemInfo": {"itemStruct": item}}}}
    path.write_text(
        '<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
        f"{json.dumps(data)}</script></html>"
    )


@pytest.fixture
def post(tmp_path, fake_ytdlp, monkeypatch):
    """A photo post as yt-dlp leaves it: the saved page and an error, because of no video."""
    fake_ytdlp.write_text(
        f"""#!/bin/sh
echo call >> {tmp_path}/calls
cp {tmp_path}/page.html ./post.dump
echo music > raw.m4a
echo "ERROR: Requested format is not available" >&2
exit 1
"""
    )
    write_page(tmp_path / "page.html", [[f"{CDN}/{n}"] for n in range(len(COLORS))])
    requested = []

    def handler(request):
        requested.append(str(request.url))
        if request.url.path == "/broken":
            return httpx2.Response(403)
        if request.url.path == "/moved":
            return httpx2.Response(302, headers={"location": "https://10.0.0.1/"})
        if request.url.path == "/html":
            return httpx2.Response(200, content=b"<html>")
        return httpx2.Response(200, content=picture(COLORS[int(request.url.path[1:])]))

    monkeypatch.setattr(
        photos, "make_client", lambda: httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    return requested


def test_reads_photo_post(call, post, settings):  # noqa: F811
    result = call("video_lesen", url=URL)

    text = texts(result)
    assert not result.get("isError"), text
    assert "Foto-Beitrag mit 3 Fotos" in text
    assert "Drei Tipps für Farben!\nMehr im Profil" in text
    assert "Dauer" not in text
    # The second photo looks like the first one and stays all the same.
    assert [f"Foto {n} von 3" in text for n in (1, 2, 3)] == [True] * 3
    assert [image.size for image in images(result)] == [(480, 600)] * 3
    red, _, blue = images(result)[2].getpixel((200, 200))
    assert blue > 200 > red
    folder = settings.videos_dir / POST_ID
    assert {path.name for path in folder.iterdir()} == {
        "info.json",
        "photos",
        "sprache",
        "thumbnail.webp",
        "transcript.json",
    }


def test_large_photo_and_screen_mode(call, post, tmp_path):  # noqa: F811
    call("video_lesen", url=URL)

    large = call("bild_gross", video_id=VIDEO_ID, sekunde=3)
    assert images(large)[0].size == (1080, 1350)
    assert "Foto 3." in texts(large)
    for wrong in (0, 1.5, 4):
        result = call("bild_gross", video_id=VIDEO_ID, sekunde=wrong)
        assert result["isError"]
        assert "Fotos 1 bis 3" in texts(result)
    assert images(call("video_lesen", url=URL, modus="bildschirm"))[0].width == 720
    assert (tmp_path / "calls").read_text().count("call") == 1


def test_second_server_is_tried(call, post, tmp_path):  # noqa: F811
    bad = [f"{CDN}/broken", f"{CDN}/moved", f"{CDN}/html"]
    write_page(tmp_path / "page.html", [[*bad, f"{CDN}/2"]])

    assert len(images(call("video_lesen", url=URL))) == 1
    assert post == [*bad, f"{CDN}/2"]


@pytest.mark.parametrize(
    "url",
    [
        "http://p16.tiktokcdn.com/0",
        "https://10.0.0.1/0",
        "https://p16.tiktokcdn.com.example.com/0",
        "https://example.com/tiktokcdn.com/0",
        "https://p16.tiktokcdn.com:8443/0",
        "https://a@p16.tiktokcdn.com/0",
        "https://[/0",
    ],
)
def test_foreign_image_addresses_are_not_fetched(call, post, tmp_path, settings, url):  # noqa: F811
    write_page(tmp_path / "page.html", [[url]])
    result = call("video_lesen", url=URL)

    assert result["isError"]
    assert "nicht geliefert" in texts(result)
    assert post == []
    assert list(settings.videos_dir.iterdir()) == []


def test_limits(call, post, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(photos, "MAX_PHOTO_BYTES", 100)
    assert "zu groß" in texts(call("video_lesen", url=URL))
    write_page(tmp_path / "page.html", [[f"{CDN}/0"]] * (photos.MAX_PHOTOS + 1))
    assert "mehr als 99" in texts(call("video_lesen", url=URL))
    write_page(tmp_path / "page.html", [])
    assert "keine Fotos" in texts(call("video_lesen", url=URL))


@pytest.mark.parametrize(
    "changes", [{"id": "1"}, {"imagePost": None}, {"imagePost": {"images": 1}}]
)
def test_other_pages_are_no_photo_post(tmp_path, changes):
    write_page(tmp_path / "a.dump", [[f"{CDN}/0"]], **changes)
    (tmp_path / "b.dump").write_text("<html>")

    assert photos.find_post(tmp_path, POST_ID) is None


def test_pages_keep_the_order_of_photos(call, post, tmp_path):  # noqa: F811
    entries = [{"size": 1_000, "photo": n} for n in range(1, 28)]
    pages = tools.split_pages(entries, 8, 1_000, in_order=True)
    assert [e["photo"] for page in pages for e in page] == list(range(1, 28))
    assert [len(page) for page in pages] == [7, 7, 7, 6]

    write_page(tmp_path / "page.html", [[f"{CDN}/0"]] * 10)
    first = texts(call("video_lesen", url=URL))
    assert "5 von 10 Fotos" in first
    assert "Foto 6 von 10" in texts(call("video_seite", video_id=VIDEO_ID, seite=2))


def test_archive(web, call, post):  # noqa: F811
    call("video_lesen", url=URL)

    text = web.get(DETAIL, headers=ACCESS).text
    assert "3 Fotos" in text
    assert "Fotos laden" in text
    assert "Video laden" not in text
    assert "Foto 3" in text
    assert "<h2>Gesprochener Text</h2>" not in text
    assert "Beitrag löschen?" in text
    assert f"/@erika/photo/{POST_ID}" in text
    assert web.get(DETAIL + "/vorschau", headers=ACCESS).status_code == 200

    download = web.get(DETAIL + "/fotos", headers=ACCESS)
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.namelist() == ["001.jpg", "002.jpg", "003.jpg"]
        assert archive.read("003.jpg") == picture("blue")
    assert ".zip" in download.headers["content-disposition"]

    content = web.get(DETAIL + "/json", headers=ACCESS).json()
    assert (content["fotos"], content["dauer_sekunden"]) == (3, None)

    again = call("video_lesen", url=PUBLIC_URL + DETAIL)
    assert len(images(again)) == 3
    assert "Hashtags: webdesign" in texts(again)


def test_photo_download_needs_access_and_photos(web, call, post):  # noqa: F811
    assert web.get(DETAIL + "/fotos").status_code == 403
    assert web.get(DETAIL + "/fotos", headers=ACCESS).status_code == 404
