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

## Tags

Clipleser vergibt höchstens zwei Themen wie „Garten“ oder „Programmieren“ und übernimmt bis zu fünf Hashtags. Füllwörter wie `#fyp` lässt es weg.

- **Filtern:** auf einen Tag klicken, noch einmal klicken hebt den Filter auf.
- **Eigene Tags:** beim Video unter „Eigener Tag“ eintragen, mehrere mit Komma getrennt. Möglich sind 20 je Video.
- **Entfernen:** mit dem Kreuz am Tag. Das bleibt auch nach Updates so.

Die Liste lässt sich nach Datum oder nach Thema sortieren.

## Projekte

Leg deine Projekte unter **Einstellungen** an. Danach hat jedes Video im Archiv je Projekt einen Stand:

| Stand | Bedeutung |
|---|---|
| **Offen** | noch nicht entschieden, gilt am Anfang für jedes Video |
| **Todo** | du willst das Video in diesem Projekt umsetzen |
| **Umgesetzt** | du hast das Video in diesem Projekt umgesetzt |
| **Nicht nötig** | das Video bringt diesem Projekt nichts |

Beim Video klappst du die Projekte mit dem kleinen Pfeil auf und zu. Der Browser merkt sich das für alle Videos. Auch zugeklappt steht daneben, wie viele Projekte offen, Todo, umgesetzt oder nicht nötig sind.

Ein Klick auf einen Stand speichert sofort. In der Liste steht unter jedem Video, wo du es noch umsetzen willst und wie viele Projekte offen sind. Ohne Todo stehen dort die offenen Projekte, und ist nichts mehr zu tun, wo du es umgesetzt hast.

Möglich sind 20 Projekte mit Namen bis 40 Zeichen. Beim Umbenennen bleibt der Stand erhalten, beim Löschen eines Projekts geht er bei allen Videos verloren.

## Ein Video

![Ein Video auf dem Handy](bilder/video-handy.png)

| Knopf | Was du bekommst |
|---|---|
| **Video laden** | das Originalvideo, bei Foto-Beiträgen alle Originalfotos als ZIP-Datei |
| **Text kopieren** | Beschreibung und gesprochenen Text |
| **Nur Transkript kopieren** | nur den gesprochenen Text |
| **Als JSON** | alle Angaben für andere Programme |
| **Löschen** | entfernt Video, Bilder und Text endgültig |

Ein Klick auf eine Zeitangabe zeigt das passende Bild.

## Ein gespeichertes Video an Claude geben

Kopiere die Adresse des Videos aus dem Browser und schick sie Claude. Es bekommt alles Gespeicherte samt deinen Tags, ohne neuen Download. Nur den Stand deiner Projekte sieht es nicht. Das klappt auch, wenn das Video bei TikTok inzwischen gelöscht ist.

## Einstellungen

Dort verwaltest du deine [Projekte](#projekte). Anzahl der Videos, Speicher und Grenzen sind nur zum Ansehen, festgelegt werden sie auf dem Server.
