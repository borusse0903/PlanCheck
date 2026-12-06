# Maßketten-Pilot

## Soll vor der Umsetzung

Haus A, Seite 1, oberer linker Ausschnitt in der 4500 × 3183 Pixel
großen Referenzansicht. Die drei Maßlinien verlaufen bei y ≈ 90, 143
und 196. Ihre linke Endmarke liegt jeweils bei x ≈ 594. Der untere
Abschnitt zwischen x ≈ 996 und 1005 trägt die links versetzte Zahl
0,115. Der Abschnitt zwischen x ≈ 1096 und 1105 trägt die rechts
versetzte Zahl 0,115. Bei x ≈ 1206 und 1228 liegt in beiden unteren
Zeilen ein Abschnitt 0,300. Als Soll gelten drei Ketten, bei denen
die Maßhilfslinien an diesen Stationen mehrfach zugeordnet sein dürfen.
Bauteilkonturen außerhalb der Stationen bleiben getrennt. Die sichtbaren
Bemaßungsanmerkungen 3,61 m und 1,34 m sind zusätzliche Kontrollfälle.

Die zehn Beispielpläne werden nach Exportkette behandelt. Haus A
(PDFCreator) und Allplan/PDF Library dienen der Entwicklung. Distiller
und Archicad/PDFTron bleiben für den abschließenden Stichvergleich
zurückgehalten. Der bekannte RBK-Grundriss und D14195 sind
Regressionen außerhalb der Sammlung. Die Prüfdaten enthalten keine
Dokumentschlüssel in der Erkennung.

Die Freigabe für den PDF-Vergleich erfordert belastbare Segmentzuordnung
und den Nachweis der korrekten Farbmarkierung. Vorschaugruppen allein
reichen dafür nicht aus.

## Etappe 1 – Klickauswahl im Haus-A-Ausschnitt

Der neue Vorschaupfad erkennt eine Bemaßung aus Achse, zwei
Maßhilfslinien und wiederkehrenden Endmarken. Kurze Abschnitte können
aus zwei nach außen gezeichneten Teilstrichen bestehen. Benachbarte
Abschnitte werden an gemeinsamen Stationen verbunden.
Gezeichnete Beschriftungen werden als Vektorzüge in der Nähe des
Abschnitts zugeordnet. Bei dieser Exportdarstellung liefert die
Zeichenreihenfolge zusätzliche Hinweise. Die Aufbereitung läuft
im bestehenden Auswahlcache der Seite.

| Klickpunkt in der Referenzansicht | Ergebnis |
| --- | --- |
| (800, 90,12) | obere Maßkette |
| (800, 143,36) und (1228, 143,36) | dieselbe mittlere Maßkette |
| (800, 196,27) und (1228, 196,27) | dieselbe untere Maßkette |
| (951, 209,70), linke versetzte Zahl | untere Maßkette, zum Abschnitt x ≈ 996–1005 |
| (1108, 210,10), rechte versetzte Zahl | untere Maßkette, zum Abschnitt x ≈ 1096–1105 |

Links bei x ≈ 594 teilen sich jeweils benachbarte Ketten die
durchgehenden, abschnittsweise gespeicherten Hilfslinien. Bei x ≈ 1206
und 1228 bleiben die Beschriftungen der beiden 0,300-Abschnitte
jeweils bei ihrer eigenen Maßlinie. Die geometrisch verbundenen
Hilfslinien sind mehrfach zugeordnet. Ein eindeutiger Klick auf eine
Maßlinie zieht die andere Kette nicht mit. Die Markierung der unteren
Kette wurde aus dem Original-PDF über die normale Vorschau gerendert.

Die bisherige Normalisierung erkannte auf dieser PDF-Seite keine
Maßkette. Die vorhandene Behandlung echter PDF-Bemaßungsanmerkungen
bleibt aktiv. Der bekannte RBK-Grundriss liefert weiterhin die beiden
bereits unterstützten Maßketten mit echten PDF-Zahlen, mit 18 und 19
Maßwerten. Synthetische GUI-Prüfungen zeigen getrennte waagerechte
und um 27° gedrehte Reihen neben einer normalen Linie.

## Exportabdeckung und OCR

| Beispielplan | Neue Kandidaten für gezeichnete Maßketten |
| --- | ---: |
| Haus A | 61, davon drei im verbindlichen Ausschnitt stichprobenartig bestätigt |
| FWG, FNB2, 4570-HORN, IGSB, GKZ, GST, H2, RBK U2, S003a | jeweils 0 für den neuen Vorschaupfad |

Die Zeile mit null Kandidaten beschreibt die zusätzliche Erkennung
für zusammengesetzte Vektorpfade. Sie macht keine Aussage darüber,
wie viele Ketten die bestehende Texterkennung eines Plans erkennt.
Die Gruppenzahl für die gesamte Haus-A-Seite ist eine Kandidatenzahl.
Ein segmentgenaues Soll für alle Kandidaten und für jede Planfamilie
liegt noch nicht vor.

Der Versuch mit Tesseract auf freigestellten Vektorzügen liest beide
versetzten 0,115 korrekt. Ein OCR-Lauf auf dem gerenderten
Planbereich vermischte zuvor einzelne Ziffern mit Maßlinien und
Endmarken. Auch die freigestellten Ziffern bleiben fehleranfällig.
Im selben Ausschnitt wurden 7,320 als 1,320 und ein 0,300 als
`300` gelesen. Die OCR ist ein lokaler Versuch im Prüfskript und
kein Bestandteil des Windows-Builds.

Im Haus-A-GUI-Einzellauf war die Vorschau nach 4,12 s sichtbar und
die Hintergrundarbeit nach 12,34 s beendet. Danach dauerte die
erste Auswahl 0,17 s und zwei Folge-Klicks einschließlich GUI-Aufträgen
0,37 bzw. 0,39 s. Der zusätzliche Geometriepass dauerte in einem
separaten Lauf 0,13 s. Alle 208 automatisierten Tests bestanden.

## Etappe 2 – Freigabe offen

Die drei Zielketten sind in der Vorschau auswählbar. Die Erkennung
deckt die anderen Exportstrukturen der Sammlung noch nicht ab, und
Zahlenwerte aus OCR sind noch nicht zuverlässig. Die Freigabe für
den Vergleich steht daher aus. Die vorhandenen Filter, die
Vergleichslogik und der Export wurden in dieser Etappe nicht geändert.
Die Abnahmen für gemeinsame Zubehörsegmente, reine Darstellungsverschiebung
und abschnittsgenaue Ergebnismarkierung bleiben offen.

```bash
python qa/dimension_pilot.py /pfad/zur/Beispielsammlung/*.pdf
python qa/dimension_pilot.py --haus-ocr "/pfad/Haus A.pdf"
```

Die nachfolgende Etappe findet sich im
[Bericht zur Maßstabsprüfung](massketten-massstab.md).

Der darauf aufbauende Versuch für den PDF-Vergleich ist im
[Bericht zur Vergleichsintegration](massketten-vergleich.md) dokumentiert.
