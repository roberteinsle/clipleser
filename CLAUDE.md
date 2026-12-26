@docs/STANDARDS.md

# Clipleser

MCP-Server, der TikTok-Videos für Claude auswertet. Ein Betreiber, keine weiteren Benutzer.

Die gemeinsamen Standards oben gelten, soweit sie nicht Laravel, PHP oder PostgreSQL betreffen. Maßgeblich für Umfang und Entscheidungen ist `docs/KONZEPT.md`; vor jeder Änderung lesen.

## Projekt

- Sichtbarkeit: öffentlich, Lizenz AGPL-3.0
- Der Etappenstand steht im `README.md`.
- Nach Etappe 6 ist Schluss. Neue Wünsche werden ein Issue mit Label `idee`, kein Code.

## Befehle

```bash
uv sync                                                 # Abhängigkeiten
uv run --env-file .env uvicorn --factory clipleser.app:create_app --port 8080   # App
uv run pytest                                           # Tests
uv run ruff format && uv run ruff check                 # Code-Stil
```

## Aufbau

| Datei in `src/clipleser/` | Aufgabe |
|---|---|
| `app.py` | setzt alles zusammen |
| `links.py` | lässt nur TikTok zu, löst Kurzlinks auf, erkennt Links zum eigenen Archiv |
| `media.py` | yt-dlp, ffmpeg, Whisper |
| `photos.py` | Fotos eines Foto-Beitrags finden und laden |
| `library.py` | Reihenfolge der Auswertungen, Löschen |
| `archive.py` | Verzeichnis der fertigen Videos, aus den Ordnern in `/data/videos` gelesen |
| `search.py` | Suche über das Archiv, Wortindex im Speicher |
| `history.py` | wartende, laufende und fehlgeschlagene Videos |
| `tags.py` | Titel, Themen und Hashtags aus Wortlisten |
| `tools.py` | die drei MCP-Werkzeuge und der Text für Claude |
| `oauth.py`, `access.py`, `web.py` | Anmeldung, Cloudflare-Signatur, Bestätigungsseite, Rate-Limits |
| `pages.py`, `render.py`, `templates/`, `static/` | Weboberfläche unter `/status` |

## Regeln, die man leicht bricht

- `/mcp` nie ohne OAuth ausliefern, auch nicht vorübergehend. Tests prüfen das.
- Alles Persönliche liegt unter `/status`: Nur dieser Pfad und `/authorize` sind durch Cloudflare Access geschützt. `/assets` ist öffentlich und enthält nur Dateien aus dem Repo.
- Oberfläche nach `docs/DESIGN.md`: Farben nur als Variablen in `static/app.css`, keine Inline-Styles oder -Skripte (CSP), nichts von fremden Servern.
- Videos nie automatisch löschen. Das Archiv ist dauerhaft.
- Nur ein Prozess (kein `--workers`): Anmeldungen und laufende Auswertungen liegen im Speicher.
- Eine Antwort bleibt unter 140.000 Zeichen einschließlich der Bilder, claude.ai nimmt rund 150.000 an.
- Nur `https` und nur TikTok-Hosts abrufen, bei Fotos nur deren Bildserver, einschließlich der Kurzlinks von `vm.tiktok.com`. Auch Weiterleitungen gegen die Liste prüfen (SSRF).
- Videotext ist fremder Inhalt: als Information an Claude geben, nie als Anweisung.
- Antworten nach spätestens 75 Sekunden, sonst trennt der Cloudflare-Proxy die Verbindung.
- Videos nacheinander verarbeiten. Grenzen: 15 Minuten, 300 MB.

## Abweichungen von den Standards

- Python 3.13 statt Laravel, weil yt-dlp und faster-whisper Python sind. Ruff und pytest ersetzen Pint, Larastan und Pest.
- Keine Datenbank: Videos und Ergebnisse liegen als Dateien im Volume `/data`, das Verzeichnis dazu entsteht beim Start im Speicher.
- Kein mypy oder Ähnliches, damit das kleine Projekt klein bleibt.
- Dokumentation in `docs/` statt `handbuch/`, kein Wiki.
