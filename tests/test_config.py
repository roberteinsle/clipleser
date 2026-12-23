import pytest

from clipleser.config import ConfigError, Settings

ENV = {
    "PUBLIC_URL": "https://clipleser.example.com/",
    "CF_ACCESS_TEAM_DOMAIN": "https://team.example.com",
    "CF_ACCESS_AUD": "abc",
}


def test_reads_environment():
    settings = Settings.from_env(ENV)

    assert settings.mcp_url == "https://clipleser.example.com/mcp"
    assert settings.access_team_domain == "team.example.com"


@pytest.mark.parametrize("name", ENV)
def test_does_not_start_without(name):
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({**ENV, name: ""})


@pytest.mark.parametrize("url", ["http://clipleser.example.com", "https://a.example.com/mcp"])
def test_rejects_unusable_public_url(url):
    with pytest.raises(ConfigError):
        Settings.from_env({**ENV, "PUBLIC_URL": url})
