"""Settings, read from environment variables only."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    public_url: str
    access_team_domain: str
    access_aud: str
    data_dir: Path = Path("/data")
    ytdlp_bin: str = "yt-dlp"
    whisper_model: str = "small"
    max_duration_seconds: int = 15 * 60
    max_filesize_mb: int = 300
    # The archive grows for good, so new videos stop before the disk of the server is full.
    min_free_gb: int = 5

    @property
    def host(self) -> str:
        return urlsplit(self.public_url).netloc

    @property
    def mcp_url(self) -> str:
        return f"{self.public_url}/mcp"

    @property
    def oauth_file(self) -> Path:
        return self.data_dir / "oauth.json"

    @property
    def history_file(self) -> Path:
        return self.data_dir / "history.json"

    @property
    def projects_file(self) -> Path:
        return self.data_dir / "projects.json"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        """Fail at startup when something is missing: without Access there must be no server."""

        def required(name: str) -> str:
            value = env.get(name, "").strip()
            if not value:
                raise ConfigError(f"Environment variable {name} is missing")
            return value

        public_url = required("PUBLIC_URL").rstrip("/")
        parts = urlsplit(public_url)
        if parts.scheme != "https" or not parts.netloc or parts.path or parts.query:
            raise ConfigError("PUBLIC_URL must look like https://clipleser.example.com")
        team_domain = required("CF_ACCESS_TEAM_DOMAIN").removeprefix("https://").rstrip("/")
        return cls(
            public_url=public_url,
            access_team_domain=team_domain,
            access_aud=required("CF_ACCESS_AUD"),
            data_dir=Path(env.get("DATA_DIR") or "/data"),
            ytdlp_bin=env.get("YTDLP_BIN") or "yt-dlp",
            whisper_model=env.get("WHISPER_MODEL") or "small",
        )
