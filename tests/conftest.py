import json
import subprocess
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from clipleser.app import create_app
from clipleser.config import Settings
from clipleser.library import Library

PUBLIC_URL = "https://clipleser.example.com"
ACCESS = {"cf-access-jwt-assertion": "valid"}


class FakeVerifier:
    async def is_valid(self, token):
        return token == "valid"


class FakeTranscriber:
    def __init__(self):
        self.languages = []

    def load(self):
        pass

    def transcribe(self, folder, language, has_audio, progress):
        self.languages.append(language)
        segments = [{"second": 1.0, "text": "Hallo Welt"}] if has_audio else []
        (folder / "transcript.json").write_text(
            json.dumps({"language": language or "de", "segments": segments})
        )


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory) -> Path:
    """Six seconds: three seconds red, three seconds blue, with a tone."""
    path = tmp_path_factory.mktemp("sample") / "sample.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y"]
        + ["-f", "lavfi", "-i", "color=red:s=1080x1920:d=3:r=25"]
        + ["-f", "lavfi", "-i", "color=blue:s=1080x1920:d=3:r=25"]
        + ["-f", "lavfi", "-i", "sine=d=6"]
        + ["-filter_complex", "[0][1]concat=n=2[v]", "-map", "[v]", "-map", "2"]
        + ["-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


@pytest.fixture
def fake_ytdlp(tmp_path, sample_video):
    """Stands in for yt-dlp and counts its calls."""
    script = tmp_path / "yt-dlp"
    script.write_text(
        f"""#!/bin/sh
echo call >> {tmp_path}/calls
echo "$@" > {tmp_path}/arguments
if [ -f {tmp_path}/fail ]; then cat {tmp_path}/fail >&2; exit 1; fi
while [ "$1" != "--output" ]; do shift; done
folder=$(dirname "$2")
cp {sample_video} "$folder/raw.mp4"
echo '{{"description": "Ein Test", "uploader": "erika", "channel": "erika.muster",\
 "title": "Der Titel", "webpage_url": "https://x"}}' \
  > "$folder/raw.info.json"
"""
    )
    script.chmod(0o755)
    return script


@pytest.fixture
def settings(tmp_path, fake_ytdlp) -> Settings:
    return Settings(
        public_url=PUBLIC_URL,
        access_team_domain="team.example.com",
        access_aud="aud",
        data_dir=tmp_path / "data",
        ytdlp_bin=str(fake_ytdlp),
        min_free_gb=0,
    )


@pytest.fixture
def transcriber():
    return FakeTranscriber()


@pytest.fixture
def web(settings, transcriber):
    app = create_app(settings, Library(settings, transcriber), FakeVerifier())
    with TestClient(app, base_url=PUBLIC_URL, follow_redirects=False) as client:
        yield client
