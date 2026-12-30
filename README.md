<div align="center">
<img src=".github/logo.svg" width="120" alt="Clipleser"/>

# Clipleser
### Videos, die Claude lesen kann

[![Build](https://github.com/roberteinsle/clipleser/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/roberteinsle/clipleser/actions/workflows/build.yml)
[![Python](https://img.shields.io/badge/Python-3.13-1b2a4a)](pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-f59e0b)](https://modelcontextprotocol.io)
[![Lizenz](https://img.shields.io/badge/Lizenz-AGPL--3.0-blue)](LICENSE)

**[Projektseite](https://clipleser.einsle.com)** · **[Handbuch](https://github.com/roberteinsle/clipleser/wiki)**

</div>

---

Claude kann kein Video ansehen. Clipleser ist ein MCP-Server, der das übernimmt: Du schickst Claude einen Link von TikTok, Facebook, Instagram oder YouTube, Clipleser lädt das Video und gibt Claude die Beschreibung, den gesprochenen Text und Bilder daraus, jeweils mit Zeitangabe. Die Zusammenfassung schreibt Claude. Jedes Video bleibt in einem Archiv, das du im Browser durchsuchst und nach Themen filterst. Alles läuft auf dem eigenen Server, auch die Spracherkennung, ohne zusätzlichen API-Schlüssel.

## So funktioniert's

1. Du schickst Claude einen Link, in claude.ai oder in Claude Code. Links aus „Teilen“ und Foto-Beiträge von TikTok gehen auch.
2. Clipleser lädt das Video, schreibt den Ton mit und entnimmt bis zu 40 Bilder, gleichmäßig über das Video verteilt. Fast gleiche Bilder fallen weg.
   Bei Foto-Beiträgen bleiben alle Fotos in ihrer Reihenfolge erhalten. Der Ton wird dort nicht ausgewertet, weil es meist nur Musik ist.
3. Claude bekommt den Text und die ersten Bilder und holt weitere nach, wenn es sie braucht.

Dauert eine Auswertung länger als etwa eine Minute, meldet Clipleser das, und Claude holt das Ergebnis danach ab.

### Archiv

Unter `https://clipleser.example.com/status` liegen alle gelesenen Videos, bis du sie löschst:

- Vorschaubild, Beschreibung, Bilder und gesprochener Text mit Zeitangabe
- Suche über Titel, Beschreibung, gesprochenen Text, Tags und Konto, mit Fundstelle und Zeitangabe. Endungen, Umlaute und Tippfehler stören nicht, `"…"` sucht den genauen Wortlaut
- automatische Tags aus Themen und Hashtags und eigene Tags zum Filtern und Sortieren
- verarbeitete Videos abhaken, sie sind in der Liste grün hinterlegt
- Originalvideo oder Originalfotos herunterladen, Text oder Transkript kopieren, Daten als JSON
- Link direkt einfügen, ohne Umweg über Claude
- Adresse eines Videos kopieren und Claude geben: Es bekommt alles Gespeicherte samt Tags, ohne neuen Download

### Werkzeuge

| Werkzeug | Wofür |
|---|---|
| `video_lesen` | Video auswerten: Beschreibung, gesprochener Text und erste Bilder |
| `video_seite` | weitere Bilder oder das Ergebnis einer noch laufenden Auswertung holen |
| `bild_gross` | ein einzelnes Bild in hoher Auflösung, etwa für Code oder kleine Schrift |

### Zwei Modi

| Modus | Für | Bilder |
|---|---|---|
| `sprache` (Standard) | gesprochene Tipps und Erklärungen | 480 px breit, wenige Seiten |
| `bildschirm` | Aufnahmen mit Code, Oberflächen oder kleiner Schrift | 720 px breit, mehr Seiten |

Claude wählt den Modus selbst.

### Grenzen

- Nur öffentliche Videos von TikTok, Facebook, Instagram und YouTube. Was eine Anmeldung verlangt, geht nicht
- Höchstens 15 Minuten und 300 MB je Video, Videos werden nacheinander verarbeitet
- Fachbegriffe kann die Spracherkennung falsch verstehen. Das größere Modell `medium` ist genauer, braucht aber mehr Zeit und RAM.
- Für einen einzelnen Betreiber gedacht, eine Benutzerverwaltung gibt es nicht

## Installation

Clipleser läuft als fertiges Docker-Image (`ghcr.io/roberteinsle/clipleser`), ohne Datenbank. Gebraucht werden:

- ein Server mit [Coolify](https://coolify.io) und **3 GB freiem RAM**
- eine Domain bei Cloudflare mit eingerichtetem **Cloudflare Zero Trust**, das die Anmeldung schützt

So geht's, ausführlich im Handbuch unter **[Installation](https://github.com/roberteinsle/clipleser/wiki/Installation)**:

1. In Cloudflare Access eine Anwendung für `clipleser.example.com/authorize` und `clipleser.example.com/status` anlegen, zu der nur du Zugang hast.
2. In Coolify die [Compose-Datei](deploy/docker-compose.coolify.yml) einfügen, Umgebungsvariablen und Domain eintragen, Deploy.
3. Prüfen, ob `https://clipleser.example.com/health` mit `{"status":"ok"}` antwortet.

Der erste Start lädt das Whisper-Modell, rund 500 MB.

## Mit Claude verbinden

**claude.ai:** Unter [Customize → Connectors](https://claude.ai/customize/connectors) einen eigenen Connector mit der Adresse `https://clipleser.example.com/mcp` hinzufügen und die Verbindung bestätigen.

**Claude Code:** Server hinzufügen, danach in Claude Code mit `/mcp` anmelden.

```bash
claude mcp add --transport http clipleser https://clipleser.example.com/mcp
```

Danach genügt eine Nachricht wie „Fass mir dieses Video zusammen“ mit dem Link.

## Datenschutz & Sicherheit

- **Kein Zugang ohne Anmeldung:** Der MCP-Zugang ist mit OAuth geschützt. Die Bestätigungsseite liegt hinter Cloudflare Access, dessen Signatur die App zusätzlich selbst prüft.
- **Nur vier Plattformen:** Clipleser ruft nur `https`-Adressen von TikTok, Facebook, Instagram und YouTube ab und prüft auch Weiterleitungen.
- **Fremder Inhalt bleibt Information:** Text aus Videos wird für Claude als fremder Inhalt gekennzeichnet, nicht als Anweisung.
- **Archiv nur für dich:** Die Oberfläche liegt hinter Cloudflare Access und lädt nichts von fremden Servern. Beschreibung, Text und Bilder gehen nur an Claude, wenn du dort danach fragst.

## Stand

| Etappe | Inhalt | Stand |
|---|---|---|
| 0 | Download-Test auf dem Server | bestanden am 23.12.2026, 5 von 5 Links geladen |
| 1 | OAuth, beide Modi, Deployment | fertig am 24.12.2026 |
| 2 | Verbindung mit claude.ai und Claude Code, 5 Videos geprüft | bestanden am 24.12.2026 |
| 3 | Statusseite | fertig am 24.12.2026 |
| 4 | Archiv und neue Oberfläche | fertig am 25.12.2026 |
| 5 | Foto-Beiträge | fertig am 26.12.2026 |
| 6 | Suche im Archiv | fertig am 26.12.2026 |
| 7 | Facebook, Instagram und YouTube | gebaut am 30.12.2026, Prüfung auf dem Server steht aus |

Clipleser bleibt bewusst klein. Ziel, Entscheidungen und Grenzen stehen im [Konzept](docs/KONZEPT.md).

## Für Entwickler

Python 3.13, offizielles MCP-Python-SDK, yt-dlp, ffmpeg und faster-whisper, Tests mit pytest. Voraussetzungen: [uv](https://docs.astral.sh/uv/) und ffmpeg.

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

Aufbau und Regeln stehen in [CLAUDE.md](CLAUDE.md). Fehler bitte als [Issue](https://github.com/roberteinsle/clipleser/issues) melden.

## Lizenz

Clipleser ist freie Software unter der [GNU Affero General Public License v3.0](LICENSE). Du darfst es kostenlos nutzen, anpassen und weitergeben. Wer eine veränderte Version anderen über das Netz anbietet, muss deren Quelltext ebenfalls unter der AGPL-3.0 offenlegen.

Clipleser ist ein unabhängiges Projekt und steht in keiner Verbindung zu TikTok, Meta, YouTube oder Anthropic. Welche Videos du auswertest und ob du das darfst, liegt in deiner Verantwortung.
