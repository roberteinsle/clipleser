# Betrieb

## Umgebungsvariablen

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `APP_IMAGE` | ja | `ghcr.io/<github-account>/clipleser` |
| `PUBLIC_URL` | ja | öffentliche Adresse ohne Pfad, `https://clipleser.example.com` |
| `CF_ACCESS_TEAM_DOMAIN` | ja | Team-Domain von Cloudflare Zero Trust, `team.cloudflareaccess.com` |
| `CF_ACCESS_AUD` | ja | „Application Audience (AUD) Tag“ der Access-Anwendung |
| `WHISPER_MODEL` | nein | `small` (Standard) oder `medium` |
| `APP_TAG` | nein | leer = `latest`, für ein Rollback `sha-…` |

Fehlt eine Pflichtangabe, startet die App nicht.

## Einrichtung

1. **Cloudflare Access:** Eine Self-hosted-Anwendung mit den beiden Adressen `clipleser.example.com/authorize` und `clipleser.example.com/status` und der Policy „Nur Betreiber“. Nur diese Pfade, sonst kommt Claude nicht durch. Beide gehören in dieselbe Anwendung, weil die App nur ein AUD-Tag kennt.
2. **Coolify:** Docker Compose Empty, Inhalt von `deploy/docker-compose.coolify.yml` einfügen, Variablen setzen, beim Service `app` die Domain `https://clipleser.example.com:8080` eintragen (8080 ist der interne Port), Deploy.
3. **Prüfen:** `/health` antwortet mit `{"status":"ok"}`, `/mcp` mit 401, `/authorize` und `/status` zeigen die Cloudflare-Anmeldung.
4. **Uptime Kuma:** `/health` überwachen.
5. **Claude:** Connector mit der Adresse `https://clipleser.example.com/mcp` hinzufügen und bestätigen.

## Auto-Deploy

Nach jedem erfolgreichen Build auf `main` stößt die GitHub Action Coolify an. Dafür braucht das Repo unter Settings → Secrets and variables → Actions:

| Name | Art | Wert |
|---|---|---|
| `COOLIFY_WEBHOOK` | Secret | „Deploy Webhook“ der Coolify-Ressource (Webhooks) |
| `COOLIFY_TOKEN` | Secret | Coolify-API-Token, nur mit der Berechtigung `deploy` |
| `AUTO_DEPLOY` | Variable | `true`, erst nach den beiden Secrets setzen |

Pull Requests lösen nie ein Deployment aus und bekommen die Secrets nicht. Ein Deployment startet den Container neu und bricht laufende Auswertungen ab.

## Archiv

`https://clipleser.example.com/status` zeigt alle gelesenen Videos. Sie bleiben, bis du sie dort löschst.

- **Ablage:** je Video ein Ordner in `/data/videos` mit Originalvideo oder Originalfotos, Vorschaubild, Bildern und Text. Eine Datenbank gibt es nicht.
- **Platz:** Kurze Videos brauchen meist unter 20 MB. Belegter und freier Speicher stehen unter „Einstellungen“. Sind auf dem Server weniger als 5 GB frei, lehnt Clipleser neue Videos ab.
- **Backup:** Das Volume `clipleser-data` sichern, wenn dir das Archiv wichtig ist. Nötig ist nur `/data/videos`; `/data/models` lädt sich neu, und `/data/oauth.json` enthält die Zugänge. Wird das Volume gelöscht, ist das Archiv weg.
- **Ältere Videos:** Nach einem Update ergänzt Clipleser fehlende Vorschaubilder im Hintergrund.

## Erster Start

Der erste Start lädt das Whisper-Modell (rund 500 MB) in das Volume. Videos, die bis dahin geschickt werden, warten.

## Wenn etwas hakt

| Anzeichen | Lösung |
|---|---|
| TikTok lehnt Downloads ab | Container neu starten, das aktualisiert yt-dlp |
| `/authorize` oder `/status` meldet „Nur über Cloudflare Access erreichbar“ | Access-Anwendung fehlt oder `CF_ACCESS_AUD` stimmt nicht |
| Claude muss neu verbunden werden | Verbindung in Claude trennen und neu anlegen |
| Einen Zugang sperren | in der Oberfläche unter „Zugänge“ trennen |
| Clipleser meldet zu wenig freien Speicher | Videos im Archiv löschen oder auf dem Server Platz schaffen |
| Alle Zugänge sofort sperren | `/data/oauth.json` löschen und den Container neu starten |

Eine Verbindung läuft nach 90 Tagen ohne Nutzung ab.
