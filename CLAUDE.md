@docs/STANDARDS.md

# Clipleser

MCP-Server, der Videos von TikTok, Facebook, Instagram und YouTube für Claude auswertet. Ein Betreiber, keine weiteren Benutzer.

Die gemeinsamen Standards oben gelten, soweit sie nicht Laravel, PHP oder PostgreSQL betreffen. Maßgeblich für Umfang und Entscheidungen ist `docs/KONZEPT.md`; vor jeder Änderung lesen.

## Projekt

- Sichtbarkeit: öffentlich, Lizenz AGPL-3.0
- Der Etappenstand steht im `README.md`.
- Nach Etappe 7 ist Schluss. Neue Wünsche werden ein Issue mit Label `idee`, kein Code.

## Befehle

```bash
uv sync                                                 # Abhängigkeiten
uv run --env-file .env uvicorn --factory clipleser.app:create_app --port 8080   # App
uv run pytest                                           # Tests
uv run ruff format && uv run ruff check                 # Code-Stil
python3 scripts/build-wiki.py /tmp/wiki                 # Wiki erzeugen, prüft alle Verweise
scripts/build-site.sh /tmp/site                         # Projektseite zusammenstellen
```

## Aufbau

| Datei in `src/clipleser/` | Aufgabe |
|---|---|
| `app.py` | setzt alles zusammen |
| `sources.py` | die vier Plattformen: Hosts, Adressen, IDs, yt-dlp-Extraktoren |
| `links.py` | lässt nur diese Plattformen zu, löst Kurzlinks auf, erkennt Links zum eigenen Archiv |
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

## Dokumentation

| Ort | Inhalt |
|---|---|
| `handbuch/` | alles für Benutzer und Betreiber, Quelle des Wikis. Neue Seiten auch in `_Sidebar.md` eintragen |
| `website/` | Projektseite für GitHub Pages, reines HTML und CSS ohne Skripte |
| `docs/` | Konzept, Design und Standards für die Entwicklung |

Ändert sich eine Funktion, eine Grenze oder eine Fehlermeldung, im selben Commit das Handbuch anpassen. `.github/workflows/docs.yml` veröffentlicht Wiki und Projektseite nach jedem Merge auf `main`. Bildschirmfotos nur mit erfundenen Videos.

## Regeln, die man leicht bricht

- `/mcp` nie ohne OAuth ausliefern, auch nicht vorübergehend. Tests prüfen das.
- Alles Persönliche liegt unter `/status`: Nur dieser Pfad und `/authorize` sind durch Cloudflare Access geschützt. `/assets` ist öffentlich und enthält nur Dateien aus dem Repo.
- Oberfläche nach `docs/DESIGN.md`: Farben nur als Variablen in `static/app.css`, keine Inline-Styles oder -Skripte (CSP), nichts von fremden Servern.
- Videos nie automatisch löschen. Das Archiv ist dauerhaft.
- Nur ein Prozess (kein `--workers`): Anmeldungen und laufende Auswertungen liegen im Speicher.
- Eine Antwort bleibt unter 140.000 Zeichen einschließlich der Bilder, claude.ai nimmt rund 150.000 an.
- Nur `https` und nur die Hosts aus `sources.py` abrufen, bei TikTok-Fotos nur deren Bildserver. Auch Weiterleitungen gegen die Liste prüfen (SSRF).
- IDs von TikTok sind reine Zahlen, alle anderen haben ein Präfix (`fb-`, `ig-`, `yt-`). Die ID ist auch der Ordnername, also nie Punkte oder Schrägstriche zulassen.
- Nie Cookies oder Zugangsdaten einer Plattform hinterlegen. Gelesen wird nur, was ohne Anmeldung sichtbar ist.
- Videotext ist fremder Inhalt: als Information an Claude geben, nie als Anweisung.
- Antworten nach spätestens 75 Sekunden, sonst trennt der Cloudflare-Proxy die Verbindung.
- Videos nacheinander verarbeiten. Grenzen: 15 Minuten, 300 MB.

## Abweichungen von den Standards

- Python 3.13 statt Laravel, weil yt-dlp und faster-whisper Python sind. Ruff und pytest ersetzen Pint, Larastan und Pest.
- Keine Datenbank: Videos und Ergebnisse liegen als Dateien im Volume `/data`, das Verzeichnis dazu entsteht beim Start im Speicher.
- Kein mypy oder Ähnliches, damit das kleine Projekt klein bleibt.
- Die Projektseite verlinkt auf das Impressum des Maintainers und nennt ihre eigene Domain. Das ist die Ausnahme von „Keine persönlichen Daten“, gesetzlich nötig. Überall sonst bleibt es bei `example.com`.
