# Videos lesen

## Über Claude

Ein Link genügt, er muss mit `https://` beginnen. Clipleser versteht:

| Plattform | Links |
|---|---|
| TikTok | `www.tiktok.com/@konto/video/…`, Kurzlinks `vm.tiktok.com/…`, Foto-Beiträge |
| Facebook | `www.facebook.com/reel/…`, `/watch/?v=…`, `/konto/videos/…`, Links aus „Teilen“ (`/share/…`, `fb.watch/…`) |
| Instagram | `www.instagram.com/reel/…`, `/p/…`, Links aus „Teilen“ (`/share/…`) |
| YouTube | `www.youtube.com/watch?v=…`, `/shorts/…`, `youtu.be/…` |

Dazu kommen Links zu einem Video in deinem [Archiv](Archiv.md).

Je genauer du fragst, desto besser wird die Antwort:

| Du schreibst | Claude macht |
|---|---|
| „Fass das Video zusammen.“ | liest Text und erste Bilder |
| „Schreib mir das Rezept mit Mengen heraus.“ | gleicht gesprochenen Text und Einblendungen ab |
| „Schau dir alle Bilder an, es wird kaum gesprochen.“ | holt auch die übrigen Bilder |
| „Das ist eine Bildschirmaufnahme, schreib den Code ab.“ | nimmt den Modus für kleine Schrift |
| „Was steht bei Sekunde 42 auf dem Schild?“ | holt dieses eine Bild in groß |

## Im Browser

Unter `/status` fügst du den Link oben ein und drückst **Lesen**. Das Video landet im Archiv, ohne Umweg über Claude. Die Seite zeigt, wie weit die Auswertung ist.

## Was dabei passiert

1. Clipleser lädt das Video von der Plattform.
2. Es entnimmt höchstens 40 Bilder, gleichmäßig verteilt und frühestens alle zwei Sekunden eins. Fast gleiche Bilder fallen weg.
3. Es schreibt den gesprochenen Text mit, mit Zeitangabe. Die Sprache erkennt es selbst.
4. Claude bekommt den ganzen Text und die ersten Bilder und holt weitere nach, wenn es sie braucht.

Dauert das länger als etwa eine Minute, meldet Clipleser das, und Claude holt das Ergebnis danach ab. Tut Claude das nicht von selbst, schreib einfach „Hol das Ergebnis jetzt ab“.

## Zwei Modi

| Modus | Für | Bilder |
|---|---|---|
| `sprache` (Standard) | gesprochene Tipps und Erklärungen | 480 px breit |
| `bildschirm` | Code, Oberflächen, kleine Schrift | 720 px breit, auch kleine Änderungen zählen als neues Bild |

Claude wählt den Modus selbst. Du kannst ihn auch nennen: „Lies es im Modus bildschirm.“

## Foto-Beiträge

Das geht nur bei TikTok. Claude bekommt alle Fotos in ihrer Reihenfolge, nummeriert statt mit Zeitangabe. Der Ton wird nicht ausgewertet. Meist ist es nur Musik, aus der die Spracherkennung falschen Text machen würde.

## Grenzen

- höchstens 15 Minuten und 300 MB je Video
- höchstens 99 Fotos je Beitrag, 20 MB je Foto
- Videos werden nacheinander verarbeitet, höchstens 10 warten gleichzeitig
- Videos, die eine Plattform nur angemeldeten Nutzern zeigt, gehen nicht. Bei Facebook und Instagram kommt das öfter vor
- laufende Livestreams gehen nicht
- enthält ein Instagram-Beitrag mehrere Videos, liest Clipleser nur das erste
- Fachbegriffe und Namen versteht die Spracherkennung manchmal falsch. Prüf Zahlen und Namen, wenn es darauf ankommt.
