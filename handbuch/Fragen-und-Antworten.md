# Fragen und Antworten

**Was kostet Clipleser?**
Nichts, es ist freie Software. Du brauchst einen eigenen Server, eine Domain und Zugang zu Claude.

**Kann ich deine Installation mitbenutzen?**
Nein. Jeder betreibt seine eigene.

**Welche Plattformen gehen?**
TikTok, Facebook, Instagram und YouTube, jeweils nur öffentliche Videos. Weitere sind nicht geplant, damit das Projekt klein bleibt.

**Brauche ich einen API-Schlüssel?**
Nein, auch nicht für YouTube oder Facebook. Deren offizielle Schnittstellen geben das Video selbst nicht heraus. Die Spracherkennung läuft auf deinem Server, und Claude nutzt du über dein vorhandenes Konto.

**Brauche ich eine Grafikkarte?**
Nein. Die Spracherkennung läuft auf dem Prozessor.

**Geht es ohne Cloudflare?**
Nein. Cloudflare Access ist die Anmeldung, ohne sie startet Clipleser nicht.

**Geht es ohne Coolify?**
Es ist ein gewöhnliches Docker-Image. Mit eigenem Docker Compose und einem Proxy davor sollte es laufen, beschrieben und erprobt ist nur Coolify.

**Funktioniert es mit anderen KI-Programmen?**
Vorgesehen sind claude.ai und Claude Code. Andere Dienste im Web lehnt Clipleser bei der Anmeldung ab.

**Wie lange dauert ein Video?**
Kurze Videos meist deutlich unter einer Minute. Das hängt vom Server und von der Länge ab.

**Werden Videos irgendwann gelöscht?**
Nur von dir.

**Welche Sprachen versteht es?**
Alle, die das Sprachmodell Whisper kennt, darunter Deutsch und Englisch. Welche gesprochen wird, erkennt es selbst.

**Kommen neue Funktionen dazu?**
Clipleser gilt als fertig. Fehler werden behoben, Wünsche als [Issue](https://github.com/roberteinsle/clipleser/issues) gesammelt.
