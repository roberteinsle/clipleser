# Mit Claude verbinden

Du brauchst nur die Adresse deiner Installation mit `/mcp` am Ende. In der Oberfläche steht sie unter **Zugänge** zum Kopieren.

## claude.ai

1. [Customize → Connectors](https://claude.ai/customize/connectors) öffnen.
2. Einen eigenen Connector mit der Adresse `https://clipleser.example.com/mcp` hinzufügen.
3. Bei Cloudflare anmelden.
4. Auf der Seite von Clipleser **Verbinden** drücken.

Der Connector gilt für dein Konto, also auch in den Apps von Claude auf Handy und Computer.

## Claude Code

```bash
claude mcp add --transport http clipleser https://clipleser.example.com/mcp
```

Danach in Claude Code `/mcp` eingeben, `clipleser` auswählen und anmelden. Der Browser öffnet dieselbe Bestätigungsseite.

## Ausprobieren

Schick Claude einen Link und schreib dazu:

> Fass mir dieses Video zusammen: https://vm.tiktok.com/…

Fragt Claude beim ersten Mal, ob es das Werkzeug benutzen darf, stimmst du zu.

## Verbindung verwalten

Unter **Zugänge** siehst du alle verbundenen Programme, seit wann sie verbunden sind und wann sie zuletzt aktiv waren. **Trennen** sperrt ein Programm sofort. Das Archiv bleibt dabei erhalten.

Claude erneuert den Zugang selbst. Nach 90 Tagen ohne Nutzung läuft er ab, dann verbindest du neu.
