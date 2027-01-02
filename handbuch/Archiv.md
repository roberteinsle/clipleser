# Archiv

Unter `https://clipleser.example.com/status` liegen alle gelesenen Videos. Sie bleiben, bis du sie löschst.

![Suche im Archiv mit markierten Treffern](bilder/suche.png)

## Suchen

Die Suche findet Wörter in Titel, Tags, Konto, Beschreibung und gesprochenem Text. Treffer in Titel und Tags zählen am meisten.

- **Mehrere Wörter:** Alle müssen vorkommen. Gibt es kein solches Video, zeigt Clipleser die mit den meisten Wörtern und sagt das dazu.
- **Endungen und Umlaute:** `Beet` findet auch „Hochbeete“, aber der genaue Treffer steht weiter oben.
- **Tippfehler:** Kommt ein Wort nirgends vor, nimmt Clipleser das ähnlichste.
- **Genauer Wortlaut:** In Anführungszeichen setzen, etwa `"fünfzig Gramm Mehl"`.
- **Fundstellen:** Jeder Treffer zeigt bis zu zwei Stellen mit Zeitangabe. Ein Klick springt an die Stelle im Text.

Text, der nur im Bild zu sehen ist, findet die Suche nicht.

Steht unter dem Suchfeld „Die Suche antwortet nicht“, ist die Verbindung unterbrochen. Die Liste zeigt dann noch das vorige Ergebnis. Drück auf **Suchen** für einen neuen Versuch. Vielleicht ist auch die Cloudflare-Anmeldung abgelaufen, dann führt der Knopf zur Anmeldung.

## Tags

Clipleser vergibt höchstens zwei Themen wie „Garten“ oder „Programmieren“ und übernimmt bis zu fünf Hashtags. Füllwörter wie `#fyp` lässt es weg.

- **Filtern:** auf einen Tag klicken, noch einmal klicken hebt den Filter auf.
- **Eigene Tags:** beim Video unter „Eigener Tag“ eintragen, mehrere mit Komma getrennt. Möglich sind 20 je Video mit höchstens 40 Zeichen. Passt etwas nicht, steht der Grund unter dem Feld und deine Eingabe bleibt stehen.
- **Entfernen:** mit dem Kreuz am Tag. Das bleibt auch nach Updates so.

Die Liste lässt sich nach Datum oder nach Thema sortieren.

## Seiten

Offene Videos stehen auf jeder Seite, egal wie alt sie sind. Dazu zählen auch Videos, die gerade gelesen werden oder nicht geklappt haben. Von den erledigten zeigt Seite 1 die ersten 10 in der gewählten Sortierung, die übrigen erreichst du unter der Liste über **1, 2, 3 …**. Das gilt auch für Tags und Suche.

## Videos abhaken

Hast du ein Video verarbeitet, drück beim Video oben auf **✓ Abhaken**. In der Liste ist es dann leicht grün hinterlegt und heißt „Erledigt“, alle anderen gelesenen Videos heißen „Offen“. Ein Klick auf **✓ Erledigt** nimmt den Haken wieder weg. Ein älteres Video kann nach dem Abhaken auf eine [spätere Seite](#seiten) rutschen.

Steht unter den Knöpfen „Nicht gespeichert, bitte noch mal“, ist der Haken nicht angekommen. Hilft auch ein zweiter Versuch nicht, lade die Seite neu. Vielleicht ist die Cloudflare-Anmeldung abgelaufen.

## Ein Video

![Ein Video auf dem Handy](bilder/video-handy.png)

| Knopf | Was du bekommst |
|---|---|
| **✓ Abhaken** | markiert das Video als [erledigt](#videos-abhaken) |
| **Video laden** | das Originalvideo, bei Foto-Beiträgen alle Originalfotos als ZIP-Datei |
| **Text kopieren** | Beschreibung und gesprochenen Text |
| **Nur Transkript kopieren** | nur den gesprochenen Text |
| **Als JSON** | alle Angaben für andere Programme |
| **Löschen** | entfernt Video, Bilder und Text endgültig |

Ein Klick auf eine Zeitangabe zeigt das passende Bild.

## Ein gespeichertes Video an Claude geben

Kopiere die Adresse des Videos aus dem Browser und schick sie Claude. Es bekommt alles Gespeicherte samt deinen Tags, ohne neuen Download. Das klappt auch, wenn das Video auf der Plattform inzwischen gelöscht ist.

## Auf den Startbildschirm legen

So öffnest du das Archiv auf dem iPhone wie eine App:

1. `https://clipleser.example.com/status` in Safari öffnen und anmelden.
2. **Teilen** → **Zum Home-Bildschirm** → **Hinzufügen**.

Clipleser startet dann ohne Adressleiste mit der Videoliste. Nach Ablauf der Cloudflare-Anmeldung fragt es wieder danach.

## Einstellungen

Dort stehen Anzahl der Videos, belegter und freier Speicher und die Grenzen. Die Seite ist nur zum Ansehen, festgelegt wird alles auf dem Server.
