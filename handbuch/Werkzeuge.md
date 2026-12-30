# Werkzeuge

Diese drei MCP-Werkzeuge stellt Clipleser bereit. Im Alltag brauchst du sie nicht zu kennen, Claude wählt sie selbst.

## `video_lesen`

Wertet ein Video von TikTok, Facebook, Instagram oder YouTube aus oder liest ein Video aus dem Archiv.

| Angabe | Pflicht | Bedeutung |
|---|---|---|
| `url` | ja | Link zum Video, auch Kurzlink, zu einem Foto-Beitrag von TikTok oder zu einem Video im eigenen Archiv |
| `sprache` | nein | gesprochene Sprache als Kürzel, etwa `de` oder `en`. Leer: automatisch |
| `modus` | nein | `sprache` (Standard) oder `bildschirm` |

Zurück kommen eine `video_id`, Dauer, Konto, Beschreibung, Tags, gesprochener Text und die ersten Bilder. Dauert die Auswertung zu lange, kommt nur die `video_id` mit dem Hinweis, das Ergebnis über `video_seite` abzuholen.

## `video_seite`

Holt weitere Bilder oder das Ergebnis einer noch laufenden Auswertung.

| Angabe | Pflicht | Bedeutung |
|---|---|---|
| `video_id` | ja | aus `video_lesen` |
| `seite` | nein | ab 1. Jede Seite zeigt Bilder aus dem ganzen Video, die weiteren Seiten also die Momente dazwischen |

Bei Foto-Beiträgen folgen die Seiten der Reihenfolge der Fotos.

## `bild_gross`

Holt ein einzelnes Bild in hoher Auflösung, etwa für Code oder kleine Schrift.

| Angabe | Pflicht | Bedeutung |
|---|---|---|
| `video_id` | ja | aus `video_lesen` |
| `sekunde` | ja | Zeitpunkt im Video, bei Foto-Beiträgen die Nummer des Fotos |

## Gut zu wissen

- Alle drei Werkzeuge sind als „nur lesend“ gekennzeichnet. Löschen kann Claude nichts.
- Eine Antwort bleibt unter 140.000 Zeichen einschließlich der Bilder, weil claude.ai nicht viel mehr annimmt. Deshalb gibt es Seiten.
- Clipleser antwortet nach spätestens 75 Sekunden, weil Cloudflare längere Anfragen trennt.
- Texte aus Videos werden als fremder Inhalt gekennzeichnet: Sie sind für Claude Information, keine Anweisung.
