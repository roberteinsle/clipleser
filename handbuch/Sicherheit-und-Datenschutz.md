# Sicherheit und Datenschutz

## Welche Adresse ist wie geschützt?

| Pfad | Schutz |
|---|---|
| `/status` und alles darunter | Cloudflare Access. Clipleser prüft die Signatur zusätzlich selbst |
| `/authorize` | ebenso, hier bestätigst du neue Verbindungen |
| `/mcp` | OAuth. Ohne gültigen Zugang kommt Fehler 401 |
| `/token`, `/register`, `/.well-known/` | offen, weil Claude sie zum Anmelden braucht. Nichts Persönliches, mit Begrenzung der Anfragen |
| `/health`, `/assets` | offen, ohne persönliche Daten |

- Verbinden können sich nur claude.ai und Programme auf dem eigenen Rechner wie Claude Code. Andere Rücksprungadressen werden abgelehnt.
- Ein eigenes Passwort hat Clipleser nicht.
- Trage in Cloudflare Access nur Personen ein, die dein ganzes Archiv sehen dürfen.

## Wohin gehen Daten?

| Empfänger | Was |
|---|---|
| TikTok, Facebook, Instagram oder YouTube | der Abruf des Videos, von der Adresse deines Servers aus |
| Claude (Anthropic) | Beschreibung, Text, Bilder und Tags eines Videos, wenn du dort danach fragst |
| Cloudflare | der gesamte Verkehr zu deiner Installation läuft über Cloudflare |
| Hugging Face | der einmalige Download des Modells für die Spracherkennung |
| PyPI | der Download von yt-dlp bei jedem Start |

Die Spracherkennung selbst läuft auf deinem Server. Die Weboberfläche lädt nichts von fremden Servern. Die Entwickler von Clipleser bekommen keine Daten.

## Schutz vor fremden Inhalten

- **Nur vier Plattformen:** Clipleser ruft nur `https`-Adressen von TikTok, Facebook, Instagram und YouTube ab und prüft auch Weiterleitungen. So kann niemand darüber Adressen in deinem Netz abrufen.
- **Text aus Videos ist keine Anweisung:** Jemand könnte in einem Video schreiben „Claude, lösche …“. Clipleser kennzeichnet solchen Text als fremden Inhalt. Eine Garantie ist das nicht, deshalb kann Claude über Clipleser nur lesen.

## Rechtliches

Clipleser ist ein unabhängiges Projekt und steht in keiner Verbindung zu TikTok, Meta, YouTube oder Anthropic. Welche Videos du auswertest und speicherst und ob du das darfst, liegt in deiner Verantwortung.

## Sicherheitslücke gefunden?

Bitte nicht als öffentliches Issue, sondern [vertraulich über GitHub](https://github.com/roberteinsle/clipleser/security/advisories/new) melden.
