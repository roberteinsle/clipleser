# Design: Palette „Guardbase“

So sieht die Weboberfläche von Clipleser aus. Die Werte stehen als CSS-Variablen in `src/clipleser/static/app.css`.

## Grundprinzipien

1. **Schwarz-weiß trägt alles.** Blau ist der einzige Akzent und erscheint selten: Zeitstempel, Links, ausgewähltes Element, ein Wort im Titel.
2. **Werkzeug, kein Werbeprodukt.** Klare Linien, viel Weiß, keine Schatten, keine Verläufe, keine Illustrationen.
3. **Mono für Maschinendaten.** Zeitstempel, Dauer, IDs, Links, Status-Zeilen und Buttons stehen in JetBrains Mono, menschliche Inhalte (Titel, Beschreibung, gesprochener Text) in Inter.
4. **Keine Farben der Plattformen.** Kein Cyan, kein Pink-Rot, keine Logos von TikTok, Facebook, Instagram oder YouTube.

## Farben

| Token | Hex | Wofür |
|---|---|---|
| `bg` | `#FFFFFF` | Seiten- und Kartenhintergrund |
| `ink` | `#050505` | Text, Überschriften, Haupt-Button, Logo-Rahmen |
| `ink-soft` | `#3A3A3A` | Beschreibungstexte |
| `muted` | `#6E6E6E` | Nebentext, Labels, Meta-Zeilen, inaktive Navigation |
| `line` | `#DCDCDC` | Rahmen von Karten, Trennlinien |
| `line-soft` | `#EFEFEF` | Trennlinien im Transkript, Bild-Platzhalter |
| `control` | `#8A8A8A` | Rahmen von Eingabefeldern und Sekundär-Buttons |
| `accent` | `#548CFF` | nur Flächen und Linien: gewähltes Element, Strich im Logo, Fokus-Ring |
| `accent-text` | `#3A63BE` | Blau als Schrift |
| `accent-soft` | `#F4F7FF` | Hintergrund des gewählten Eintrags |
| `ok` / `ok-bg` | `#1D6B39` / `#E8F5EC` | Status „Erledigt“, Knopf beim abgehakten Video |
| `ok-soft` | `#F0F9F3` | Hintergrund abgehakter Einträge in der Liste |
| `run` / `run-bg` | `#2B54A8` / `#E6EEFF` | Status „Läuft“ und „Wartet“, `run-bg` auch hinter gefundenen Wörtern der Suche |
| `err` / `err-bg` | `#A8261B` / `#FDECEC` | Status „Fehler“, Löschen |
| `live` | `#1D9B4F` | Punkt „MCP verbunden“, nie als Text |

`#548CFF` nie als Schriftfarbe auf Weiß (nur 3,2:1).

## Schrift

Selbst gehostet aus den `@fontsource`-Paketen in `static/fonts/`, Lizenz OFL.

| Rolle | Schrift | Größe / Zeilenhöhe | Gewicht | Besonderheit |
|---|---|---|---|---|
| Startüberschrift | Inter Tight | 34 px / 1,1 | 500 | −0,035 em, ein Wort in `accent-text` |
| Videotitel | Inter Tight | 26 px / 1,2 | 600 | −0,02 em |
| Logo | Inter Tight | 20 px | 600 | – |
| Titel in Liste | Inter | 14 px | 600 | einzeilig mit Auslassungspunkten |
| Transkript | Inter | 15 px / 1,5 | 400 | – |
| Beschreibung | Inter | 14 px / 1,5 | 400 | `ink-soft` |
| Feld-Beschriftung | Inter | 14 px / 1,5 | 600 | steht sichtbar über dem Feld |
| Navigation | Inter | 14 px | 400, aktiv 600 | aktiv `ink`, sonst `muted` |
| Buttons | JetBrains Mono | 12 px | 600 | Versalien, +0,06 em |
| Abschnitts-Label | JetBrains Mono | 11 px | 400 | Versalien, +0,08 em, `muted` |
| Meta-Zeile, Zeitstempel | JetBrains Mono | 12 px | 400 | Zeitstempel in `accent-text` |
| Status-Badge | Inter | 11 px | 600 | Pille |

## Formen und Abstände

- Radius: Buttons und Felder 6 px, Karten 8 px, Badges als Pille. Rahmen immer 1 px.
- Raster 4 px, Seitenrand 28–36 px, 16 px zwischen Listeneinträgen, Kopfzeile 64 px.
- Beim Senden sind die Knöpfe des Formulars gesperrt und blasser, der gedrückte sagt, was läuft („Löscht …“). Dauert eine Suche länger als 150 ms, heißt der Knopf „Sucht …“ und die alte Liste wird blasser. Keine Platzhalter-Flächen und keine Ladeseite: Die Seiten kommen fertig vom Server.
- Keine Animation außer 150 ms für Hover und Fokus.
- Unter 900 px eine Spalte: erst Link-Eingabe und Liste, ein Tipp öffnet das Video als eigene Seite mit „← Zurück“. Buttons mindestens 44 px hoch.

## App-Icon und Favicon

Ein Play-Dreieck aus Textzeilen, weiß auf `ink`, die mittlere Zeile in `accent`: Video wird Text.

- `.github/app-icon.svg` ist die Vorlage für `static/apple-touch-icon.png` (180 px) und `static/icon-512.png`. Vollflächig ohne runde Ecken und ohne Transparenz, die Ecken rundet das Handy.
- `static/favicon.svg` hat nur drei Zeilen, damit es bei 16 px scharf bleibt. `static/favicon-32.png` ist dasselbe für Browser ohne SVG-Favicons.
- Nach einer Änderung an den SVG-Dateien die PNG-Dateien neu erzeugen, etwa mit einem Browser in genau dieser Größe.

## Projektseite

Der Hero in `website/` ist ein Kachelraster (Bento): links eine Fläche in `ink` mit der Überschrift in `bg`, dem Akzentwort in `accent` (auf Schwarz lesbar) und einem weißen Haupt-Button, rechts das Beispiel als Kacheln. 12 px Abstand, Radius 8 px. Eine gewählte Textzeile wechselt das Bild, ohne Skript und ohne Autoplay.

## Abnahme

- Alle Farben aus den Tokens. Ausnahmen, weil dort keine CSS-Variablen gehen: `theme-color`, `app.webmanifest`, `logo.svg` und die Icons.
- Keine Anfragen an fremde Server
- Höchstens ein schwarzer Haupt-Button pro Seite
- Status immer als Wort im Badge, nie nur Farbe
- Fokus-Ring per Tastatur überall sichtbar
- Geprüft bei 1440 px und 390 px Breite, Kontrastprüfung (Lighthouse) ohne Fehler
