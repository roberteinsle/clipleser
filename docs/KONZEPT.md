# Konzept: Clipleser

Stand: 30.12.2026, um Facebook, Instagram und YouTube erweitert

Private Adressen, Servernamen und Personennamen sind nach `docs/STANDARDS.md` („Keine persönlichen Daten“) durch Platzhalter ersetzt: `clipleser.example.com` steht für die echte Adresse, „Nur Betreiber“ für die Access-Policy.

## 1. Ziel

Claude kann kein Video ansehen. Die App lädt ein Video von TikTok, Facebook, Instagram oder YouTube und gibt Claude den Inhalt so, dass er ihn versteht: Beschreibung, gesprochener Text und Bilder, jeweils mit Zeitangabe.

**Erfolg:** Link in den Chat, ohne Nacharbeit kommt eine brauchbare Zusammenfassung von Bild und Ton zurück. Geprüft an 5 echten Videos.

**Dazu gekommen am 25.12.2026:** Jedes gelesene Video bleibt dauerhaft in einem Archiv, mit Vorschaubild, Tags, Text zum Kopieren und Originalvideo zum Herunterladen.

**Dazu gekommen am 26.12.2026:** Auch Foto-Beiträge lassen sich lesen. Claude nimmt außerdem Links zum eigenen Archiv an. Das Archiv bekommt eine Suche.

**Dazu gekommen am 30.12.2026:** Neben TikTok gehen auch öffentliche Videos von Facebook, Instagram und YouTube.

**Gehört nicht dazu:** Benutzerverwaltung, eigene KI-Zusammenfassungen (das macht Claude), Handy-App.

## 2. Ablauf

1. Du schickst Claude einen Link, in claude.ai oder Claude Code.
2. Claude ruft per MCP `video_lesen` auf.
3. Die App lädt das Video, zieht Bilder und transkribiert den Ton.
4. Claude bekommt den Text und Bilder aus dem ganzen Video. Weitere Bilder dazwischen holt es seitenweise nach.
5. Bei Code oder kleiner Schrift nutzt Claude den Modus `bildschirm` oder holt ein einzelnes Bild in groß.

## 3. MCP-Werkzeuge

| Werkzeug | Zweck |
|---|---|
| `video_lesen(url, sprache, modus)` | Video auswerten, liefert Text und Bilder aus dem ganzen Video |
| `video_seite(video_id, seite)` | weitere Bilder oder ein noch laufendes Ergebnis holen |
| `bild_gross(video_id, sekunde)` | ein Bild in hoher Auflösung |

**Zwei Modi**, weil beide Videoarten vorkommen:

| Modus | Für | Bilder |
|---|---|---|
| `sprache` (Standard) | gesprochene Tipps | 480 px breit, wenige Seiten |
| `bildschirm` | Aufnahmen mit Code oder Oberflächen | 720 px breit, mehr Seiten |

**Foto-Beiträge** gibt es nur von TikTok. Sie laufen in der App wie ein Video, bestehen aber aus einzelnen Fotos. Claude bekommt alle Fotos in ihrer Reihenfolge, mit Nummer statt Zeitangabe. Bei `bild_gross` steht `sekunde` dann für die Nummer des Fotos. Der Ton wird nicht ausgewertet: Meist ist es nur Musik, aus der die Spracherkennung falschen Text macht.

**Archiv-Links:** `video_lesen` nimmt auch die Adresse eines Videos im Archiv (`https://clipleser.example.com/status/…`). Claude bekommt dann das gespeicherte Video, ohne neuen Download, mit Text, Bildern, Titel, Quelle, Link und allen Tags. Die App ruft die Adresse nicht ab, sie liest nur die Nummer daraus. Ein gelöschtes Video wird darüber nicht neu geladen.

Claude wählt den Modus selbst und kann ein Video im anderen Modus erneut auswerten.

## 4. Technik

| Baustein | Wahl | Grund |
|---|---|---|
| Sprache | Python 3.13 | yt-dlp und Whisper sind Python, Laravel bräuchte hier einen zweiten Dienst |
| MCP | offizielles Python-SDK, Streamable HTTP | von claude.ai und Claude Code unterstützt |
| Download | yt-dlp, für YouTube mit Deno | auch in MeTube enthalten. Offizielle Schnittstellen liefern das Video nicht, siehe Abschnitt 11 |
| Fotos | Adressen aus der TikTok-Seite, die yt-dlp ohnehin lädt | yt-dlp selbst liefert bei Foto-Beiträgen nur die Musik |
| Bilder | ffmpeg | alle 2 Sekunden ein Bild, höchstens 40, fast gleiche fallen weg, detailreiche werden stärker komprimiert |
| Transkript | faster-whisper, Modell `small`, auf der CPU | lokal, kein API-Key |
| Ablage | Dateien im Docker-Volume | keine Datenbank nötig |
| Tags | Wortlisten in `tags.py` und Hashtags | ohne KI-Dienst, ohne Kosten, nachvollziehbar |
| Suche | eigener Wortindex im Arbeitsspeicher, `search.py` | kein Suchdienst, keine Kosten, deutsche Endungen und zusammengesetzte Wörter |
| Oberfläche | Jinja2-Vorlagen, eine CSS- und eine JS-Datei | kein Build-Schritt, siehe Abschnitt 6 |

Ein Container, keine Datenbank, keine Warteschlange als eigener Dienst. Videos werden nacheinander verarbeitet.

## 5. Betrieb

- **Ort:** die Coolify-VM für interne Apps
- **Adresse:** `clipleser.example.com`, eine Subdomain der vorhandenen Domain, keine neue Domain
- **Deployment nach Standard:** GitHub → Action baut das Image → GHCR → Coolify-Compose mit `image: ghcr.io/…:latest`
- **Bedarf:** im Test rund 850 MB RAM, 1,5 GB Image, dazu das Whisper-Modell. Limit 3 GB RAM
- **Aufbewahrung:** dauerhaft, bis du ein Video löschst. Das Volume gehört deshalb ins Backup
- **Speicherplatz:** Unter 5 GB freiem Platz nimmt Clipleser keine neuen Videos an
- **Überwachung:** `/health` in Uptime Kuma
- **Updates:** yt-dlp aktualisiert sich bei jedem Containerstart

## 6. Archiv

Die Weboberfläche liegt unter `/status` und damit hinter derselben Access-Anwendung wie bisher. Aussehen: `docs/DESIGN.md`.

- **Videos:** Link einfügen und lesen, Liste mit Vorschaubild, Titel, Tags und Status. Filtern nach Tag, sortieren nach Datum oder Thema. Jede Seite zeigt alle offenen und 10 erledigte Videos.
- **Ein Video:** Beschreibung, Bilder, gesprochener Text mit Zeitangabe. Originalvideo herunterladen, alles oder nur das Transkript kopieren, Daten als JSON, löschen.
- **Ein Foto-Beitrag:** wie ein Video, aber mit Fotos statt Bildern und ohne gesprochenen Text. Die Originalfotos gibt es als ZIP-Datei.
- **Zugänge:** verbundene Programme sehen und trennen.
- **Einstellungen:** Speicherplatz und Grenzen, nur zum Ansehen.

**Suche:** über Titel, Tags, Konto, Beschreibung und gesprochenen Text, in dieser Gewichtung.

- Alle Wörter müssen vorkommen. Gibt es kein solches Video, erscheinen die mit den meisten Wörtern, mit Hinweis.
- Endungen, Umlaute und Teile zusammengesetzter Wörter zählen als Treffer, aber weniger als das genaue Wort.
- Kommt ein Wort im ganzen Archiv nicht vor, gilt es als Tippfehler und das ähnlichste Wort zählt.
- Wörter in Anführungszeichen müssen genau so hintereinander stehen.
- Jeder Treffer zeigt bis zu zwei Fundstellen mit Zeitangabe, ein Klick führt an die Stelle im Text.
- Nicht auffindbar ist Text, der nur im Bild steht. Eine Suche nach Bedeutung gibt es nicht, dafür bräuchte es ein weiteres Sprachmodell.

**Titel:** Angezeigt wird der erste Satz der Beschreibung, bei YouTube der Titel des Videos.

**Tags:** höchstens zwei Themen aus einer festen Liste, dazu bis zu fünf Hashtags ohne Füllwörter wie `#fyp`. Ein Thema zählt ab einem passenden Wort in der Beschreibung oder zwei im gesprochenen Text. Diese Tags werden nicht gespeichert, sondern beim Start berechnet: Eine bessere Wortliste gilt sofort für das ganze Archiv.

**Abhaken:** Ein Knopf beim Video markiert es als erledigt, ein zweiter Klick nimmt das zurück. In der Liste stehen gelesene Videos als „Offen“ oder, leicht grün hinterlegt, als „Erledigt“. Der Haken gilt für das Video insgesamt, nicht je Projekt. Er liegt als `done.json` im Ordner des Videos.

**Eigene Tags:** Je Video lassen sich eigene Tags ergänzen und unpassende entfernen. Beides steht in `tags.json` im Ordner des Videos und bleibt bei Updates erhalten.

## 7. Sicherheit

- **Anmeldung:** Clipleser bringt OAuth selbst mit. Du trägst in claude.ai nur `https://clipleser.example.com/mcp` ein, wirst zur Anmeldung geleitet und bestätigst einmal. Danach erneuert Claude den Zugang selbst.
- **Kein eigenes Passwort:** Die Bestätigungsseite liegt hinter Cloudflare Access mit „Nur Betreiber“. Die App prüft zusätzlich die Signatur von Cloudflare, damit niemand die Seite am Schutz vorbei aufruft.
- **Was Access schützt:** nur `/authorize` und alles unter `/status`. `/mcp`, `/token`, `/register` und `/.well-known/` bleiben für Claude erreichbar und sind über OAuth abgesichert, sonst kommt Claude nicht durch.
- **Rücksprungadressen:** nur claude.ai und Claude Code auf dem eigenen Rechner.
- **Erlaubte Links:** nur https und nur TikTok, Facebook, Instagram und YouTube, damit niemand über die App interne Adressen abruft.
- **Fotos:** nur https und nur von TikToks Bildservern (`*.tiktokcdn.com`, auch mit Region wie `tiktokcdn-us.com`), ohne Weiterleitungen, höchstens 20 MB je Foto.
- **Grenzen:** 15 Minuten Länge, 300 MB je Video.
- **Fremde Inhalte:** Videotext geht als Information an Claude, ausdrücklich nicht als Anweisung.

## 8. Risiken

| Risiko | Umgang |
|---|---|
| TikTok blockiert die IP des Servers | Test am 23.12.2026 bestanden. Falls TikTok später blockiert: Betrieb im Homelab |
| Eine Plattform blockiert den Server oder verlangt eine Anmeldung | klare Meldung. Clipleser meldet sich nirgends an, die anderen Quellen laufen weiter |
| Eine Plattform ändert etwas, Download bricht | Container neu starten, das aktualisiert yt-dlp |
| Cloudflare-Proxy trennt lange Anfragen nach rund 100 Sekunden | App antwortet nach spätestens 75 Sekunden, Claude holt das Ergebnis nach. Im Prototyp stehen noch 150 |
| TikTok ändert die Seite, Foto-Beiträge liefern keine Fotos | `photos.py` anpassen, Videos sind davon nicht betroffen |
| Transkript mit Fehlern bei Fachbegriffen | größeres Modell `medium` per Variable |

## 9. Etappen

| Etappe | Inhalt | Fertig, wenn |
|---|---|---|
| 0 | Download-Test auf der Coolify-VM | 5 Links laden. Sonst Homelab oder Abbruch |
| 1 | Repo `clipleser`, OAuth, beide Modi, Deployment | `/health` antwortet, ohne Anmeldung kommt niemand an `/mcp` |
| 2 | Connector in claude.ai und Claude Code | 5 Videos brauchbar ausgewertet, beide Videoarten dabei |
| 3 | Statusseite | nur der Betreiber kommt hinein |
| 4 | Archiv und neue Oberfläche, am 25.12.2026 nachträglich beschlossen | Videos bleiben, sind nach Themen filterbar und herunterladbar |
| 5 | Foto-Beiträge, am 26.12.2026 nachträglich beschlossen | alle Fotos eines Beitrags kommen lesbar bei Claude an |
| 6 | Suche im Archiv, am 26.12.2026 nachträglich beschlossen | Wörter aus Beschreibung und gesprochenem Text führen zum Video |
| 7 | Facebook, Instagram und YouTube, am 30.12.2026 nachträglich beschlossen | je ein öffentliches Video kommt auf dem Server lesbar bei Claude an |

Nach Etappe 7 ist Schluss. Weitere Wünsche kommen als Issue mit Label `idee` ins Repo.

**Etappe 0, Befehl auf der VM.** Er lädt das Video wirklich herunter; `--simulate` prüft nur die Metadaten. Die Datei verschwindet mit dem Container.

```bash
docker run --rm python:3.13-slim sh -c \
  "pip install -q 'yt-dlp[default,curl-cffi]' && yt-dlp -P /tmp 'TIKTOK-LINK'"
```

Erscheint kein `ERROR`, kommt die VM an TikTok heran.

**Ergebnis 23.12.2026: bestanden.** 5 von 5 Links geladen, das größte Video mit 18 MB. Darunter war ein Kurzlink von `vm.tiktok.com`.

## 10. Kosten

Keine neuen Kosten, solange die vorhandene VM genug RAM frei hat. Eine größere VM nur für diese App lohnt sich nicht.

## 11. Entscheidungen

| Punkt | Entscheidung |
|---|---|
| Name | Clipleser |
| Quellen | TikTok, seit 30.12.2026 auch Facebook, Instagram und YouTube |
| Offizielle Schnittstellen | nicht genutzt. Die YouTube Data API ist kostenlos, liefert aber keine Videodatei, und Untertitel nur mit Bearbeitungsrecht am Video. Die oEmbed-Schnittstellen von Meta liefern nur Code zum Einbetten |
| Anmeldung | OAuth in Clipleser selbst, claude.ai meldet sich darüber an |
| Videoarten | gesprochene Tipps und Bildschirmaufnahmen |
| Projekte je Video abhaken | am 26.12.2026 gebaut und am selben Tag wieder entfernt, der Ablauf passte nicht. Stattdessen ein Haken je Video |

## 12. Geklärt

1. Lässt TikTok die Coolify-VM zu? Ja, am 23.12.2026 wurden 5 von 5 Links geladen. (Etappe 0)
2. Sind auf der VM rund 2 GB RAM frei? Ja, 8,5 GiB sind verfügbar.
