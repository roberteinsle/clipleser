# Clipleser

MCP-Server, der TikTok-Videos für Claude lesbar macht: Beschreibung, gesprochener Text und Bilder, jeweils mit Zeitangabe.

## Stand

Die App ist gebaut und getestet, aber noch nicht deployt.

| Etappe | Inhalt | Stand |
|---|---|---|
| 0 | Download-Test auf der Coolify-VM | bestanden am 23.12.2026, 5 von 5 Links geladen |
| 1 | OAuth, beide Modi, Deployment | gebaut, Deployment offen |
| 2 | Connector in claude.ai und Claude Code | offen |
| 3 | Statusseite | offen, danach ist Schluss |

Ziel, Technik, Sicherheit und Grenzen stehen in [docs/KONZEPT.md](docs/KONZEPT.md).

## Schnellstart

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und ffmpeg.

```bash
uv sync
cp .env.example .env   # CF_ACCESS_AUD ausfüllen, irgendein Wert genügt lokal
uv run --env-file .env uvicorn --factory clipleser.app:create_app --port 8080
curl http://localhost:8080/health
```

Prüfungen vor jedem Commit:

```bash
uv run ruff format --check && uv run ruff check && uv run pytest
```

## Betrieb

GitHub Actions prüft den Code, baut das Image und schiebt es nach GHCR. Coolify holt nur das fertige Image (`deploy/docker-compose.coolify.yml`). Einrichtung und Fehlersuche: [docs/BETRIEB.md](docs/BETRIEB.md).
