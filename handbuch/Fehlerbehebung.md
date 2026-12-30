# Fehlerbehebung

## Beim Lesen

`…` steht für TikTok, Facebook, Instagram oder YouTube.

| Meldung | Was hilft |
|---|---|
| „… hat den Download abgelehnt“ | Noch einmal versuchen. Hilft das nicht, den Container neu starten, das aktualisiert yt-dlp. |
| „… meldet: Video nicht verfügbar“ | Meist ist das Video gelöscht oder in deinem Land gesperrt. Prüf den Link im Browser ohne Anmeldung. |
| „… zeigt dieses Video nur angemeldeten Nutzern“ | Daran lässt sich nichts ändern, Clipleser meldet sich auf keiner Plattform an. |
| „… blockiert den Server für dieses Video“ | Andere Videos probieren. Sind alle betroffen, sperrt die Plattform die Adresse deines Servers. |
| „… hält den Server für einen Bot“ | Kommt vor allem bei YouTube vor. Später noch einmal versuchen. Bleibt es dabei, sperrt die Plattform die Adresse deines Servers. |
| „… verlangt für diesen Link eine Anmeldung“ | Das Video im Browser öffnen und die Adresse von dort kopieren. |
| „Erlaubt sind nur https-Links von …“ | Den Link aus der App über „Teilen → Link kopieren“ nehmen. |
| „Das Video ist länger als 15 Minuten oder läuft gerade live“ oder „größer als 300 MB“ | Das sind feste Grenzen. Livestreams gehen erst, wenn sie beendet sind. |
| „Es warten schon zu viele Videos“ | Warten, bis einige der 10 Plätze frei sind. |
| „Auf dem Server sind weniger als 5 GB frei“ | Videos im Archiv löschen oder auf dem Server Platz schaffen. |
| „Durch einen Neustart abgebrochen“ | Das Video noch einmal lesen. |
| „Dieses Video ist nicht im Archiv“ | Es wurde gelöscht. Nimm den ursprünglichen Link. |

## Bei Anmeldung und Verbindung

| Anzeichen | Was hilft |
|---|---|
| Die App startet nicht, im Log steht „Environment variable … is missing“ | Die genannte Variable in Coolify setzen, siehe [Installation](Installation.md). |
| „Nur über Cloudflare Access erreichbar“ | Die Access-Anwendung fehlt, enthält den Pfad nicht oder `CF_ACCESS_AUD` stimmt nicht. |
| Claude kann sich gar nicht verbinden | Prüfen, ob Access nur `/authorize` und `/status` schützt und nicht die ganze Domain. |
| „Anfrage abgelaufen“ beim Bestätigen | Nach 10 Minuten verfällt die Anfrage. Die Verbindung in Claude neu starten. |
| Claude hat den Zugang verloren | Die Verbindung in Claude trennen und neu anlegen. |
| „Zu viele Anfragen“ | Eine Minute warten. |

## Wenn das Ergebnis nicht gut ist

| Anzeichen | Was hilft |
|---|---|
| Claude hat etwas im Bild übersehen | „Schau dir alle Bilder an“ dazuschreiben. |
| Kleine Schrift ist unscharf | „Lies es im Modus bildschirm“ oder nach der Sekunde fragen. |
| Der gesprochene Text ist in der falschen Sprache | Claude die Sprache nennen, etwa „Lies es noch einmal, es ist auf Englisch“. |
| Viele Fachbegriffe sind falsch | `WHISPER_MODEL=medium` setzen. Das braucht mehr Zeit und RAM und gilt für neu gelesene Videos. |

## Alle Zugänge sofort sperren

`/data/oauth.json` löschen und den Container neu starten. Danach muss sich jedes Programm neu verbinden.

## Nichts davon passt?

Schau in Coolify in die Logs und öffne ein [Issue](https://github.com/roberteinsle/clipleser/issues). Bitte keine privaten Adressen oder Zugangsdaten hineinschreiben, Issues sind öffentlich.
