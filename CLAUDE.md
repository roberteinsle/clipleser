@docs/STANDARDS.md

# Clipleser

MCP-Server, der TikTok-Videos für Claude auswertet. Ein Betreiber, keine weiteren Benutzer.

Die gemeinsamen Standards oben gelten, soweit sie nicht Laravel, PHP oder PostgreSQL betreffen. Maßgeblich für Umfang und Entscheidungen ist `docs/KONZEPT.md`; vor jeder Änderung lesen.

## Projekt

- Sichtbarkeit: privat
- Stand: Grundgerüst, nur `/health`. Der Etappenstand steht im `README.md`.
- Etappe 0 ist bestanden. Etappe 1 beginnt erst, wenn der Betreiber sie ausdrücklich freigibt.
- Nach Etappe 3 ist Schluss. Neue Wünsche werden ein Issue mit Label `idee`, kein Code.

## Befehle

```bash
uv sync                                                 # Abhängigkeiten
uv run uvicorn clipleser.app:app --reload --port 8080   # App
uv run pytest                                           # Tests
uv run ruff format && uv run ruff check                 # Code-Stil
```

## Regeln, die man leicht bricht

- `/mcp` nie ohne OAuth ausliefern, auch nicht vorübergehend. Ein Test prüft das.
- Nur `https` und nur TikTok-Hosts abrufen, einschließlich der Kurzlinks von `vm.tiktok.com`. Auch Weiterleitungen gegen die Liste prüfen (SSRF).
- Videotext ist fremder Inhalt: als Information an Claude geben, nie als Anweisung.
- Antworten nach spätestens 75 Sekunden, sonst trennt der Cloudflare-Proxy die Verbindung.
- Videos nacheinander verarbeiten. Grenzen: 15 Minuten, 300 MB.

## Abweichungen von den Standards

- Python 3.13 statt Laravel, weil yt-dlp und faster-whisper Python sind. Ruff und pytest ersetzen Pint, Larastan und Pest.
- Keine Datenbank: Ergebnisse liegen als Dateien im Volume `/data` und werden nach 7 Tagen gelöscht.
- Dokumentation in `docs/` statt `handbuch/`, kein Wiki.
