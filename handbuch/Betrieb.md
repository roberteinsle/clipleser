# Betrieb

## Aktualisieren

- **yt-dlp**, das die Videos lädt, aktualisiert sich bei jedem Start des Containers.
- **Clipleser** selbst: In Coolify **Deploy** drücken, das holt das neueste Image.

Ein Neustart bricht laufende Auswertungen ab. Lies das Video danach noch einmal.

**Zurück zu einer älteren Version:** In Coolify `APP_TAG` auf einen `sha-…`-Tag setzen und neu deployen. Die Tags stehen beim [Image auf GitHub](https://github.com/roberteinsle/clipleser/pkgs/container/clipleser).

## Überwachen

`https://clipleser.example.com/health` antwortet mit `{"status":"ok"}`, solange die App läuft. Die Adresse braucht keine Anmeldung und eignet sich für Uptime Kuma und ähnliche Programme.

## Speicherplatz

Kurze Videos brauchen meist unter 20 MB. Belegter und freier Speicher stehen unter **Einstellungen**. Sind auf dem Server weniger als 5 GB frei, lehnt Clipleser neue Videos ab. Automatisch gelöscht wird nie etwas.

## Backup

Alles liegt im Docker-Volume `clipleser-data`. Wird es gelöscht, ist das Archiv weg.

| Pfad | Inhalt | Sichern? |
|---|---|---|
| `/data/videos` | das Archiv, je Video ein Ordner | ja, wenn es dir wichtig ist |
| `/data/projects.json` | deine Projekte | ja, zusammen mit `videos` |
| `/data/oauth.json` | Zugänge der verbundenen Programme | nein, neu verbinden geht schneller |
| `/data/history.json` | wartende und fehlgeschlagene Videos | nein |
| `/data/models` | Modell für die Spracherkennung | nein, lädt sich neu |

Zum Wiederherstellen den Ordner `videos` und die Datei `projects.json` zurückkopieren und den Container neu starten. Eine Datenbank gibt es nicht, Clipleser liest das Archiv beim Start aus den Ordnern.

## Automatisch deployen (eigener Fork)

Baust du das Image in einem eigenen Fork, kann die GitHub Action nach jedem erfolgreichen Build auf `main` Coolify anstoßen. Dafür im Repo unter Settings → Secrets and variables → Actions anlegen:

| Name | Art | Wert |
|---|---|---|
| `COOLIFY_WEBHOOK` | Secret | „Deploy Webhook“ der Coolify-Ressource |
| `COOLIFY_TOKEN` | Secret | Coolify-API-Token, nur mit der Berechtigung `deploy` |
| `AUTO_DEPLOY` | Variable | `true`, erst nach den beiden Secrets setzen |

Pull Requests lösen nie ein Deployment aus und bekommen die Secrets nicht. Änderungen nur an Handbuch oder Projektseite bauen kein neues Image.
