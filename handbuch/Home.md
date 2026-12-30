# Clipleser

Claude kann kein Video ansehen. Clipleser ist ein MCP-Server, der das übernimmt: Du schickst Claude einen Link von TikTok, Facebook, Instagram oder YouTube, Clipleser lädt das Video und gibt Claude die Beschreibung, den gesprochenen Text und Bilder daraus, jeweils mit Zeitangabe. Die Zusammenfassung schreibt Claude.

Jedes gelesene Video bleibt in deinem Archiv, das du im Browser durchsuchst. Alles läuft auf deinem eigenen Server, auch die Spracherkennung.

![Das Archiv im Browser: links die Liste der Videos, rechts Bilder und gesprochener Text](bilder/archiv.png)

## Wo anfangen?

| Du willst … | Seite |
|---|---|
| Clipleser auf deinem Server einrichten | [Installation](Installation.md) |
| Clipleser in claude.ai oder Claude Code nutzen | [Mit Claude verbinden](Mit-Claude-verbinden.md) |
| wissen, was du Claude schreiben kannst | [Videos lesen](Videos-lesen.md) |
| gespeicherte Videos finden, herunterladen, löschen | [Archiv](Archiv.md) |
| aktualisieren, sichern, überwachen | [Betrieb](Betrieb.md) |
| eine Fehlermeldung verstehen | [Fehlerbehebung](Fehlerbehebung.md) |
| wissen, wer was sehen kann | [Sicherheit und Datenschutz](Sicherheit-und-Datenschutz.md) |
| kurze Antworten | [Fragen und Antworten](Fragen-und-Antworten.md) |
| die MCP-Werkzeuge im Detail kennen | [Werkzeuge](Werkzeuge.md) |
| am Code mitarbeiten | [Entwicklung](Entwicklung.md) |

## Was Clipleser nicht ist

- **Kein Dienst zum Mitbenutzen.** Jeder betreibt seine eigene Installation, für genau eine Person. Eine Benutzerverwaltung gibt es nicht.
- **Nur für TikTok, Facebook, Instagram und YouTube.** Andere Plattformen werden nicht unterstützt.
- **Keine eigene KI-Zusammenfassung.** Clipleser liefert den Inhalt, das Zusammenfassen macht Claude.

In diesem Handbuch steht `clipleser.example.com` für die Adresse deiner eigenen Installation.
