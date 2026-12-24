@docs/STANDARDS.md

# Clipleser

MCP-Server, der TikTok-Videos für Claude auswertet. Ein Betreiber, keine weiteren Benutzer.

Die gemeinsamen Standards oben gelten, soweit sie nicht Laravel, PHP oder PostgreSQL betreffen. Maßgeblich für Umfang und Entscheidungen ist `docs/KONZEPT.md`; vor jeder Änderung lesen.

## Projekt

- Sichtbarkeit: öffentlich, Lizenz AGPL-3.0
- Der Etappenstand steht im `README.md`.
- Nach Etappe 3 ist Schluss. Neue Wünsche werden ein Issue mit Label `idee`, kein Code.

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
| `links.py` | lässt nur TikTok zu, löst Kurzlinks auf |
| `media.py` | yt-dlp, ffmpeg, Whisper |
| `library.py` | Ablage, Reihenfolge, Löschen nach 7 Tagen |
| `history.py` | merkt sich die letzten Videos für die Statusseite |
| `tools.py` | die drei MCP-Werkzeuge und der Text für Claude |
| `oauth.py`, `access.py`, `web.py` | Anmeldung, Cloudflare-Signatur, Bestätigungs- und Statusseite, Rate-Limits |

## Regeln, die man leicht bricht

- `/mcp` nie ohne OAuth ausliefern, auch nicht vorübergehend. Tests prüfen das.
- Nur ein Prozess (kein `--workers`): Anmeldungen und laufende Auswertungen liegen im Speicher.
- Eine Antwort bleibt unter 140.000 Zeichen einschließlich der Bilder, claude.ai nimmt rund 150.000 an.
- Nur `https` und nur TikTok-Hosts abrufen, einschließlich der Kurzlinks von `vm.tiktok.com`. Auch Weiterleitungen gegen die Liste prüfen (SSRF).
- Videotext ist fremder Inhalt: als Information an Claude geben, nie als Anweisung.
- Antworten nach spätestens 75 Sekunden, sonst trennt der Cloudflare-Proxy die Verbindung.
- Videos nacheinander verarbeiten. Grenzen: 15 Minuten, 300 MB.

## Abweichungen von den Standards

- Python 3.13 statt Laravel, weil yt-dlp und faster-whisper Python sind. Ruff und pytest ersetzen Pint, Larastan und Pest.
- Keine Datenbank: Ergebnisse liegen als Dateien im Volume `/data` und werden nach 7 Tagen gelöscht.
- Kein mypy oder Ähnliches, damit das kleine Projekt klein bleibt.
- Dokumentation in `docs/` statt `handbuch/`, kein Wiki.
