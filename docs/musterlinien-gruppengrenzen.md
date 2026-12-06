# Klickunabhängige Gruppierung von Musterlinien

Diese Etappe betrifft die Vorschau. Die bisherige Normalisierung für
PDF-Vergleich und Ergebnisexport bleibt bestehen. Bemaßungsanmerkungen,
Texte, Planrahmen und vorhandene Schraffurgruppen werden in der Auswahl
weiterhin vor dem neuen Linienindex berücksichtigt.

## Verfahren

Der Linienindex gehört zur bereits zwischengespeicherten PDF-Seite. Den
räumlichen Index für einen Strichstil baut PlanCheck erst bei Bedarf auf.
In einem zusammenhängenden Abschnitt kompatibler Striche wertet es
mehrere Achsen aus. Richtungen längerer Striche und Verbindungen ihrer
Mittelpunkte begrenzen die Wirkung gerundeter Kurzstriche. Auf der Achse
bestimmt PlanCheck die periodischen Abfolgen und prüft, ob kürzere
Randstriche zur jeweiligen Phase passen.

Eine eindeutige Gruppe wird für jeden ihrer ursprünglichen Teilpfade
gespeichert. Endpunkte und PDF-Objektreferenzen bleiben erhalten. Dadurch
können einzelne Sammelpfade mehrere verschiedene Auswahlziele enthalten.
Beanspruchen mehrere konkurrierende Gruppen denselben Strich, bietet der
Index für diesen Strich die Einzelauswahl an. Bei Geometrien außerhalb des
Piloten kann die bisherige Auswahl weiterhin greifen.

Kreuzende Striche und nahe Beschriftungen beenden den Lauf nicht, wenn
die sichtbare Strichfolge beiderseits ihren Rhythmus behält. Größere Lücken
ohne belegte Wiederholung werden nicht durch gedachte Striche gefüllt.
Die Auswahl eines exakt überlagerten Strichs bleibt von der Trefferprüfung
abhängig. Der Pilot ergänzt keine verborgene Geometrie und übernimmt
keine allgemeine Erkennung von Maßketten. Neu zu gruppierende
PDF-Clippingpfade und sehr große Kandidatenkomponenten liegen außerhalb
dieser Stufe. Die Komponentengröße ist auf 512 Striche begrenzt.

## Unabhängige synthetische Abschlussprüfung

Für diese Etappe lagen keine frischen Realpläne vor. Die folgenden
synthetischen Fälle wurden vor den Änderungen festgelegt und zunächst
auf dem bisherigen Stand gemessen. Alle liegen auf Seite 1 im PDF-Format
250 × 250 pt. Das Prüfskript erzeugt die PDFs und bewertet nach Klicks die
tatsächlichen Segmentmengen. Der zweite Durchlauf kehrt die Reihenfolge
der Klicks um.

| Prüfstelle | Soll | Bisher je Klick | Neuer Stand je Klick |
| --- | ---: | --- | --- |
| Um 27° gedrehte Linie in einem Sammelpfad | 20 | 19, 19, 19, 19, 1 | 20, 20, 20, 20, 20 |
| Erste Linie auf gemeinsamer Achse, −53° | 20 | 19, 19, 19, 19, 1 | 20, 20, 20, 20, 20 |
| Zweite, getrennte Linie auf derselben Achse, −53° | 20 | 1, 18, 18, 18, 1 | 20, 20, 20, 20, 20 |
| Kreuzende Striche und lange Endstriche | je 1 | 4 von 4 einzeln | 4 von 4 einzeln |
| Regelmäßige, abwechselnd lange Maßmarken | je 1 | 10 von 10 einzeln | 10 von 10 einzeln |

Die drei positiven Sollgruppen beginnen jeweils mit einem gekürzten
Strich und enden mit einem verkürzten Strich. Dazwischen wechseln lange
Striche, Punkte und kurze Striche. Beide Durchläufe erfassten bei allen
15 Klicks exakt die erwartete Gruppe. Es gab keine mitmarkierten
Fremdsegmente. Ein ergänzender Regressionstest zeigt, dass eine nahe
PDF-Textbeschriftung und eine Kreuzung separat anwählbar bleiben.

```bash
QT_QPA_PLATFORM=offscreen python qa/pattern_boundaries.py --large /pfad/zu/Haus-A.pdf
QT_QPA_PLATFORM=offscreen python qa/pattern_boundaries.py --reverse
```

## Realplan-Regression und Klickzeit

| Plan, Seite 1 | Klickpunkte | Beobachtung |
| --- | --- | --- |
| Haus A, gestrichelte Balkonlinie | `(768, 437.46)` und `(857, 437.46)` im Bezugssystem 4500 × 3183 | Beide Klicks wählen weiterhin dieselben zehn Striche. |
| Haus A, Schnitt A–A | Acht exakte Mittelpunkte der periodischen Teilpfade des PDF-Objekts 3506 bei `x=0.498456` auf der Seite | Die acht Klicks auf Striche und Punkte wählten denselben Lauf mit 15 Segmenten. Der überlange Anfangsstrich blieb bei `(2243.05, 566)` im Bezugssystem 4500 × 3183 separat. |
| Haus A, überlagerter Bereich | `(2243.05, 734)` im selben Bezugssystem | In beiden Ständen greift an der benachbarten Klickposition eine alternative bestehende Auswahl mit 21 Segmenten. |
| FNB2, schräge Achse | Die beiden Fenster aus dem [Bericht zur PDF-Sammlung](musterlinien-pdf-sammlung.md) | Fünf Klicks markieren nach der Änderung dieselbe Folge mit 175 Segmenten über beide Fenster. Vorher wechselte die Gruppengröße zwischen 33 und 112 Segmenten. Ein überlagerter Klick trifft eine separate Textgruppe. Die längeren PDF-Objekte 41292 und 41468 an den beiden Enden bleiben separat auswählbar. |

Die FNB2-Fenster legen nur einen kleinen Ausschnitt des langen Zugs
als Soll fest. Die Übereinstimmung der Auswahl zwischen den Fenstern
liefert eine Realplan-Regression für die Konsistenz. Die vollständige
Zugehörigkeit aller Segmente über das Fenster hinaus ist nicht durch
diese Sollfenster abgesichert.

Der Linux-Test am Haus-A-Plan ergab folgende Einzelmessung. Die erste
Messung enthält die bestehende Normalisierung der Seite und den Aufbau
des benötigten Stilindexes. Die Folgewerte stammen aus denselben vier
Klickpunkten und verwenden den Seitencache.

| Zeit bis zur Auswahl | Bisher | Neuer Stand |
| --- | ---: | ---: |
| Erster Klick | 8,64 s | 8,96 s |
| Folge-Klicks | 0,12–0,28 s | 0,14–0,30 s |

Die synthetische Abschlussprüfung zeigt stabilere Gruppengrenzen und keine
Fremdmarkierungen in den geprüften Fällen. Eine unabhängige Bestätigung
auf bisher ungesehenen Realplänen steht aus. Alle 200 automatisierten
Tests bestanden.
