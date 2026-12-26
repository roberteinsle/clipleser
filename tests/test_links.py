import asyncio

import httpx2
import pytest

from clipleser.errors import VideoError
from clipleser.links import archive_video_id, resolve_video_id

VIDEO = "https://www.tiktok.com/@erika.muster/video/7106594312292453675"


def resolve(url, redirects=None):
    requested = []

    def handler(request):
        requested.append(str(request.url))
        target = (redirects or {}).get(str(request.url))
        return (
            httpx2.Response(301, headers={"location": target}) if target else httpx2.Response(200)
        )

    async def run():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            return await resolve_video_id(url, client)

    try:
        return asyncio.run(run()), requested
    except VideoError as error:
        return error, requested


@pytest.mark.parametrize(
    "url",
    [
        VIDEO,
        f"  {VIDEO}?_r=1&_t=abc ",
        "https://www.tiktok.com/@/video/7106594312292453675",
        "https://m.tiktok.com/v/7106594312292453675.html",
    ],
)
def test_reads_id_without_any_request(url):
    assert resolve(url) == ("7106594312292453675", [])


def test_follows_short_link():
    short = "https://vm.tiktok.com/ZGabc/"

    assert resolve(short, {short: VIDEO + "?_r=1"}) == ("7106594312292453675", [short])


@pytest.mark.parametrize(
    "url",
    [
        "http://www.tiktok.com/@a/video/7106594312292453675",
        "https://www.tiktok.com.example.com/@a/video/7106594312292453675",
        "https://example.com/@a/video/7106594312292453675",
        "https://www.tiktok.com@127.0.0.1/@a/video/7106594312292453675",
        "https://user@www.tiktok.com/@a/video/7106594312292453675",
        "https://www.tiktok.com:8443/@a/video/7106594312292453675",
        "https://www.tiktok.com:x/",
        "https://127.0.0.1/",
        "file:///etc/passwd",
        "--exec=id",
        "",
        "https://www.tiktok.com/@a",
        "https://www.tiktok.com/@a/video/7106594312292453675/../../x",
        "https://www.tiktok.com/" + "a" * 3000,
    ],
)
def test_rejects_everything_else_without_request(url):
    result, requested = resolve(url)

    assert isinstance(result, VideoError)
    assert requested == []


@pytest.mark.parametrize(
    "target", ["http://169.254.169.254/latest", "https://example.com/", "http://www.tiktok.com/"]
)
def test_does_not_follow_redirect_off_tiktok(target):
    short = "https://vm.tiktok.com/ZGabc/"
    result, requested = resolve(short, {short: target})

    assert isinstance(result, VideoError)
    assert requested == [short]


def test_stops_redirect_loop():
    short = "https://vm.tiktok.com/ZGabc/"
    result, requested = resolve(short, {short: short})

    assert "zu oft" in str(result)
    assert len(requested) == 6


def test_accepts_photo_posts():
    result, _ = resolve("https://www.tiktok.com/@a/photo/7106594312292453675")

    assert result == "7106594312292453675"


ARCHIVE = "https://clipleser.example.com"


@pytest.mark.parametrize("end", ["", "/", "?tag=KI&sortierung=thema", "#x"])
def test_reads_id_from_archive_link(end):
    link = f" {ARCHIVE}/status/7106594312292453675{end} "

    assert archive_video_id(link, ARCHIVE) == "7106594312292453675"


@pytest.mark.parametrize(
    "url",
    [
        VIDEO,
        "http://clipleser.example.com/status/7106594312292453675",
        "https://clipleser.example.com.example.org/status/7106594312292453675",
        "https://a@clipleser.example.com/status/7106594312292453675",
        "https://clipleser.example.com:8443/status/7106594312292453675",
        "https://[/status/7106594312292453675",
    ],
)
def test_other_hosts_are_no_archive_link(url):
    assert archive_video_id(url, ARCHIVE) is None


@pytest.mark.parametrize("path", ["", "/status", "/status/zugaenge", "/status/123456/../x"])
def test_archive_link_without_video(path):
    with pytest.raises(VideoError, match="einzelnen Video"):
        archive_video_id(ARCHIVE + path, ARCHIVE)
