# Geometrische Plausibilitätsprüfung für Maßzahlen

PlanCheck vergleicht den Abstand zwischen den Endmarken in physischen
PDF-Blattmillimetern mit tatsächlich gelesenen Zahlen. Jede Maßlinie
hat eine eigene Kalibrierung. Sie braucht mindestens drei sichere
Abschnitte mit mindestens zwei unterschiedlichen Längen. Der gerade
geprüfte Wert geht nicht in seinen eigenen Faktor ein. Widersprechende
Werte bleiben im Ergebnis der Prüfung offen. Eine Abmessung wird nicht
aus der Geometrie als vermeintlicher OCR-Wert zurückgeschrieben.

Einheiten explizit beschrifteter Werte werden in Millimeter
umgerechnet. Bei fehlender Einheit bleibt der Faktor in
Zahleneinheiten pro Blattmillimeter. Für unfragmentierte echte
PDF-Maßzahlen wird der Originaltext geprüft. Gezeichnete Maßzahlen
können optional mit einer lokalen Tesseract-Installation im PATH
gelesen werden. Zwei OCR-Modi liefern die Erstlesung und eine mögliche
Alternative. Es werden nur die freigestellten Ziffernausschnitte
lokal verarbeitet. Das aktuelle Windows-Paket liefert Tesseract
nicht mit.

Die Zuordnung berücksichtigt die Endmarken, die Lage der Beschriftung
und einen erkannten Hinweisstrich. Plausible Werte werden einer
eindeutigen Stelle zugeordnet. Gleich plausible Nachbarabschnitte,
mehrere passende Lesarten und konkurrierende Beschriftungen bleiben
offen. Die bestehenden Konturen und Markierungen der Klickauswahl
werden weiter verwendet. Der Tooltip nennt geometrisch passende
Alternativen und die Anzahl offener Prüfungen.

## Haus A, Seite 1, oberer linker Ausschnitt

Die Klickstellen stehen im [Maßketten-Pilot](massketten-pilot.md).
Die drei Maßlinien sind weiterhin getrennt. Die angegebenen Werte
wurden über den Pfad der tatsächlichen Klickauswahl geprüft.

| Stelle | OCR-Erstlesung | Zweite Lesung | Geometrische Prüfung |
| --- | --- | --- | --- |
| Untere Kette, zwei Abschnitte mit je ca. 1,143 mm auf dem Blatt | 0.115, 0.115 | 0.115, 0.115 | Beide bestätigt und den richtigen schmalen Abschnitten zugeordnet |
| Mittlere Kette, ca. 73,193 mm | 1.320 | 7.320 | 7.320 passt zum aus anderen Abschnitten geschätzten Faktor 0,099811 |
| Mittlere Kette, ca. 3,006 mm | .300 | 0.300 | Beide Schreibweisen ergeben denselben bestätigten Zahlenwert |
| Untere Kette, ca. 3,006 mm | 300 | 0.300 | Nur 0.300 passt |
| Obere Kette | 44.975 | 44.975 | Zu wenig unabhängige Abschnitte für die Kalibrierung |
| Zwei weitere mittlere Abschnitte | 4490 bzw. 2.130 | 4.490 bzw. 2.130 | Offen, da die gelesenen Werte am jeweiligen Abschnitt nicht passen |

Die Faktoren der mittleren und unteren Kette liegen bei ungefähr 0,1
Zahleneinheiten pro Blattmillimeter. Bei der Lesart in Metern entspricht
das ungefähr 1:100. Der Faktor wird nicht aus einem für dieses Blatt
hinterlegten Maßstab übernommen.

## Abschlussprüfung und Zeitmessung

Die zehn Blätter aus der ZIP wurden erneut mit dem Geometriepass
geprüft. Der neue Pfad lieferte 61 Kandidaten in Haus A. In den
neun übrigen Blättern lieferte er keine zusätzlichen gezeichneten
Maßketten für die Maßstabsprüfung. Diese Zahlen sind Kandidatenzahlen,
keine bestätigte Vollerkennung. Die zurückgehaltenen Exportketten
Distiller und Archicad/PDFTron erlauben daher noch keine positive Aussage
zur Übertragbarkeit. Synthetische Abschlussfälle prüfen zwei getrennte
Faktoren, explizite und fehlende Einheiten, widersprüchliche
Originalmaße, zu wenig Evidenz und gleich lange Nachbarn mit und ohne
Hinweislinie.

Im Linux-GUI-Einzellauf am Haus-A-Plan war die Vorschau nach 3,27 s
sichtbar und die Hintergrundaufbereitung nach 11,04 s abgeschlossen.
Der erste Klick einschließlich der lokalen OCR dauerte 0,61 s.
Zwei Folge-Klicks auf dieselbe Maßkette benötigten rund 0,45 und 0,39 s.
Die Zahlenprüfung wird pro Kette zwischengespeichert. In der früheren
Einzelmessung ohne Zahlenprüfung wurden 0,17 s für den ersten Klick
nach der Aufbereitung gemessen. Alle 211 automatisierten Tests
bestanden.

Die numerische Plausibilisierung ist für diesen Ausschnitt belegt.
Für den PDF-Vergleich bleiben Exportabdeckung und die vollständige
Zuweisung aller Maßlinienbestandteile nachzuweisen. Der Vergleich
und der Ergebnisexport wurden in dieser Etappe nicht geändert.
