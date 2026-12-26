# Entwicklung

Python 3.13, offizielles MCP-Python-SDK, yt-dlp, ffmpeg und faster-whisper. Tests mit pytest, Code-Stil mit Ruff.

## Lokal starten

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und ffmpeg.

```bash
git clone https://github.com/roberteinsle/clipleser.git
cd clipleser
uv sync
cp .env.example .env   # CF_ACCESS_AUD ausfüllen, irgendein Wert genügt lokal
uv run --env-file .env uvicorn --factory clipleser.app:create_app --port 8080
curl http://localhost:8080/health
```

`/status` und `/authorize` bleiben lokal gesperrt, weil die Signatur von Cloudflare fehlt. Die Tests umgehen das mit einem Ersatz, siehe [tests/conftest.py](../tests/conftest.py).

## Vor jedem Commit

```bash
uv run ruff format --check && uv run ruff check && uv run pytest
```

## Wo steht was?

| Datei | Inhalt |
|---|---|
| [CLAUDE.md](../CLAUDE.md) | Aufbau des Codes und Regeln |
| [docs/KONZEPT.md](../docs/KONZEPT.md) | Ziel, Entscheidungen und Grenzen |
| [docs/DESIGN.md](../docs/DESIGN.md) | Farben, Schrift und Abstände der Oberfläche |
| [handbuch/](../handbuch/Home.md) | Quelle dieses Handbuchs |

## Handbuch und Projektseite ändern

- **Handbuch:** die Dateien in `handbuch/` ändern. Nach dem Merge auf `main` überträgt eine GitHub Action sie ins Wiki. Direkte Änderungen im Wiki werden dabei überschrieben.
- **Projektseite:** liegt in `website/`, ohne Build-Schritt. Nach dem Merge veröffentlicht eine GitHub Action sie über GitHub Pages. Ändern sich Umfang, Grenzen oder Handbuchseiten, auch `llms.txt` anpassen, bei neuen Seiten `sitemap.xml`.

Das Wiki lokal erzeugen und dabei alle Verweise prüfen:

```bash
python3 scripts/build-wiki.py /tmp/wiki
```

## Mitmachen

Fehler bitte als [Issue](https://github.com/roberteinsle/clipleser/issues) melden. Der Umfang ist bewusst begrenzt, frag bei neuen Funktionen vor dem Programmieren nach. Lizenz ist die [AGPL-3.0](../LICENSE).
