# Clipleser

MCP-Server, der TikTok-Videos für Claude lesbar macht: Beschreibung, gesprochener Text und Bilder, jeweils mit Zeitangabe.

## Stand

Grundgerüst. Die App beantwortet bisher nur `/health`. Download, Transkript, MCP-Werkzeuge, OAuth und Statusseite fehlen noch.

| Etappe | Inhalt | Stand |
|---|---|---|
| 0 | Download-Test auf der Coolify-VM | läuft, 1 von 5 Links geladen (23.12.2026) |
| 1 | OAuth, beide Modi, Deployment | offen, erst nach bestandener Etappe 0 |
| 2 | Connector in claude.ai und Claude Code | offen |
| 3 | Statusseite | offen, danach ist Schluss |

Ziel, Technik, Sicherheit und Grenzen stehen in [docs/KONZEPT.md](docs/KONZEPT.md).

## Schnellstart

Voraussetzung: [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn clipleser.app:app --reload --port 8080
curl http://localhost:8080/health
```

Prüfungen vor jedem Commit:

```bash
uv run ruff format --check && uv run ruff check && uv run pytest
```

## Betrieb

GitHub Actions prüft den Code, baut das Image und schiebt es nach GHCR. Coolify holt nur das fertige Image (`deploy/docker-compose.coolify.yml`). Noch ist nichts deployt, und `AUTO_DEPLOY` ist nicht gesetzt.
