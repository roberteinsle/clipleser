# Installation

Clipleser läuft als fertiges Docker-Image, ohne Datenbank. Diese Anleitung beschreibt den Weg mit Coolify und Cloudflare.

## Voraussetzungen

- ein Server mit [Coolify](https://coolify.io) und 3 GB freiem RAM
- Speicherplatz: Das Image braucht rund 1,5 GB, das Modell für die Spracherkennung rund 500 MB, kurze Videos meist unter 20 MB. Unter 5 GB freiem Platz nimmt Clipleser keine neuen Videos an.
- eine Domain bei Cloudflare mit eingerichtetem **Cloudflare Zero Trust**
- ein Konto bei Claude, in dem du eigene Connectors anlegen kannst, oder Claude Code

Cloudflare Access ist Pflicht: Es ist die Anmeldung für die Weboberfläche und für neue Verbindungen. Ohne die Angaben dazu startet Clipleser nicht.

## Vorab prüfen: Lassen die Plattformen deinen Server zu?

TikTok und YouTube sperren manche Rechenzentren. Dieser Befehl lädt auf dem Server ein öffentliches TikTok-Video zur Probe:

```bash
docker run --rm python:3.13-slim sh -c \
  "pip install -q 'yt-dlp[default,curl-cffi]' && yt-dlp -P /tmp 'https://www.tiktok.com/@tiktok/video/7106594312292453675'"
```

Erscheint kein `ERROR`, klappt es. Die Datei verschwindet mit dem Container.

## 1. Cloudflare Access einrichten

1. In Cloudflare Zero Trust eine Anwendung vom Typ **Self-hosted** anlegen.
2. Zwei Adressen eintragen: `clipleser.example.com/authorize` und `clipleser.example.com/status`.
3. Eine Policy anlegen, die nur dich zulässt, zum Beispiel über deine E-Mail-Adresse.
4. Den **Application Audience (AUD) Tag** der Anwendung kopieren, du brauchst ihn gleich.

> **Wichtig:** Schütze nur diese beiden Pfade, nicht die ganze Domain. Sonst kommt Claude nicht an `/mcp`. Beide Pfade gehören in dieselbe Anwendung, weil Clipleser nur ein AUD-Tag kennt.

## 2. In Coolify starten

1. Eine neue Ressource vom Typ **Docker Compose Empty** anlegen.
2. Den Inhalt von [docker-compose.coolify.yml](../deploy/docker-compose.coolify.yml) einfügen.
3. Die Umgebungsvariablen setzen (Tabelle unten).
4. Beim Service `app` die Domain `https://clipleser.example.com:8080` eintragen. 8080 ist der interne Port, von außen bleibt es bei `https://clipleser.example.com`.
5. **Deploy** drücken.

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `APP_IMAGE` | ja | `ghcr.io/roberteinsle/clipleser`, bei einem Fork dein eigenes Image |
| `PUBLIC_URL` | ja | öffentliche Adresse ohne Pfad, `https://clipleser.example.com` |
| `CF_ACCESS_TEAM_DOMAIN` | ja | Team-Domain von Cloudflare Zero Trust, `team.cloudflareaccess.com` |
| `CF_ACCESS_AUD` | ja | „Application Audience (AUD) Tag“ aus Schritt 1 |
| `WHISPER_MODEL` | nein | `small` (Standard) oder `medium`: genauer, aber langsamer und mit mehr RAM |
| `APP_TAG` | nein | leer für die neueste Version, für ein Rollback `sha-…` |

Der erste Start lädt das Modell für die Spracherkennung. Videos, die du bis dahin schickst, warten.

## 3. Prüfen

| Adresse | Erwartet |
|---|---|
| `https://clipleser.example.com/health` | `{"status":"ok"}` |
| `https://clipleser.example.com/status` | zuerst die Anmeldung von Cloudflare, danach das leere Archiv |
| `https://clipleser.example.com/mcp` | Fehler 401, denn ohne Anmeldung kommt hier niemand hinein |

Die Adresse ohne Pfad leitet zum Archiv unter `/status` weiter.

Weiter geht es mit [Mit Claude verbinden](Mit-Claude-verbinden.md).
