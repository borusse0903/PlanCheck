# Maßketten im Vergleich

## Soll vor der Implementierung

Die Exportfamilien bleiben wie im Maßketten-Pilot aufgeteilt. Haus A
und Allplan/PDF Library dienen der Entwicklung. Distiller und
Archicad/PDFTron bleiben für den abschließenden Lauf zurückgehalten.
RBK 4F A/B ist ein zusätzlicher Regressionstest.

| Prüfstelle | Erwartung bei einbezogenen Maßketten | Erwartung bei ausgeschlossenen Maßketten |
| --- | --- | --- |
| Haus A, Seite 1, oberer linker Ausschnitt aus dem Maßketten-Pilot | Drei getrennte Ketten, die versetzten 0,115 und beide 0,300 bleiben bei ihren Stationen. Keine numerische Lesart aus Pfaden. | Eindeutig zugeordnete Geometrie aus der Prüfung, übrige Segmente bleiben. |
| Synthetisch, Seite 1, einzeln stehende horizontale Kette | Parallelverschiebung und versetztes Textetikett ohne Markierung. | Keine Maßkettenmarkierung. |
| Synthetisch, Seite 1, rechte Endmarke verschoben | Nur das geometrische Längendelta farbig. | Keine Maßkettenmarkierung. |
| Synthetisch, Seite 1, echtes PDF-Textetikett geändert | Nur die betroffene Zahl markiert. | Keine Maßkettenmarkierung. |
| Synthetisch, Seite 1, innere Station eingefügt bzw. entfernt | Nur neue bzw. entfallene innere Maßbestandteile farbig. | Keine Maßkettenmarkierung. |
| Synthetisch, Seite 1, zwei benachbarte gleich lange Ketten | Mehrdeutige Zuordnung bleibt im bisherigen Vergleich. | Keine Maßkettenmarkierung. |
| Synthetisch, Seite 1, Bauteillinie kreuzt die Maßlinie | Echte Bauteiländerung erscheint. | Echte Bauteiländerung erscheint. |

## Ergebnis der synthetischen Prüfung

| Prüffall | Maßketten einbezogen | Maßketten ausgeschlossen |
| --- | --- | --- |
| Parallelverschiebung und versetzte Zahl | Kette unverändert | Kette übersprungen |
| Verlängerung | Nur das zusätzliche Ende rot | Kette übersprungen |
| Verkürzung | Nur das entfallene Ende gelb | Kette übersprungen |
| Änderung von echtem PDF-Zahlentext | Lokale Markierung an der Maßzahl | Kette übersprungen |
| Teilmaß eingefügt und entfernt | Lokale Markierungen an Endmarke und betroffenen Zahlen | Kette übersprungen |
| Benachbarte gleich lange Ketten | Mehrdeutiges Paar bleibt beim bestehenden Matcher | Erkannte Ketten übersprungen |
| Geänderte kreuzende Bauteilkante | Die Änderung erscheint in allen Varianten | Die Änderung erscheint in allen Varianten |
| PDF-Linienbemaßung mit `/IT /LineDimension` | Verschobene Annotation unverändert. Geänderter Inhalt ohne bekannten Ort der Beschriftung als unsicher erfasst. | Annotation übersprungen |

Die Farbprüfung rendert das erzeugte Ergebnis-PDF und prüft sowohl das
Änderungsende als auch einen schwarzen Teil der gemeinsamen Strecke.
Ein separater GUI-Test prüft, dass der Eintrag der Ergebnisansicht auf
die Grenzen des verlängerten Abschnitts fokussiert.

## Haus A, Seite 1

An den drei vorab festgelegten Klickachsen liegen im Versuch getrennte
Gruppen mit 1, 21 und 25 Abschnitten. Der mittlere `0,300` ist mit
Abschnitt 4 der mittleren Kette verknüpft. Die beiden versetzten
`0,115` und der zweite `0,300` sind mit den Abschnitten 3, 5 und 7
der unteren Kette verknüpft, jeweils ab eins gezählt. Die zugeordneten
Abschnitte messen geometrisch rund 1,143 bzw. 3,006 mm auf dem Blatt.
Die Beschriftungen sind als Striche zugeordnet. Ihre Zahlenwerte
bleiben ohne OCR unbekannt.

Ein Pfad kann auch Striche einer zweiten Kette oder andere Teile
enthalten. Für den Prüfungsfilter werden nur normalisierte Segmente
übernommen, deren Geometrie vollständig von zugeordneten Strichen
gedeckt ist. Andere Segmente des PDF-Objekts bleiben in der Prüfung.
Die Zuordnung sämtlicher Hilfs- und Endstriche ist für den ganzen Plan
noch offen.

## Versuch einschalten

Die reguläre Vergleichseinstellung bleibt bis zu einer belastbaren
Freigabe auf dem bisherigen Stand. In der GUI aktiviert
`PLANCHECK_EXPERIMENTAL_DIMENSIONS=1` beim Start den Versuch. Der
vorhandene Schalter für Maßketten bestimmt dann, ob die erkannten
Ketten geprüft werden. Auf der Kommandozeile aktiviert
`--experimental-dimensions` denselben Pfad. Ergänze
`--compare-dimensions`, um Maßketten einzubeziehen.

Tesseract bleibt optional für die Klickauswahl. Der Vergleich ruft
Tesseract weder auf noch benötigt er eine OCR-Installation.

## Abschlussprüfung und Freigabe

Die Zahlen sind Kandidaten aus Seite 1, keine Trefferquoten gegen
vollständig beschriftete Prüfdaten. Die beiden expliziten Annotationen
in Haus A wurden separat anhand ihrer PDF-Werte 1,34 m und 3,61 m geprüft.

| PDF | Bestehende geometrische Erkennung | Experimentell, einschließlich Annotationen |
| --- | ---: | ---: |
| Haus A | 0 | 61 gezeichnete Kandidaten und 2 Annotationen |
| 4570-HORN | 169 | 169 |
| GKZ | 0 | 0 |
| S003a | 62 | 62 |
| FNB2 / Distiller | 0 | 0 |
| FWG / Archicad | 35 | 35 |
| IGSB / Archicad | 121 | 121 |
| GST BA1 / Archicad | 18 | 18 |
| H2 / Archicad | 14 | 14 |
| RBK U2 / Archicad | 65 | 65 |

Im Revisionspaar RBK 4F A/B, Seite 1, ergaben bisheriger Vergleich und
Versuch bei einbezogenem Typ jeweils zwei unveränderte und vier neue
Ketten. Die vier neuen Achsen liegen in Blattkoordinaten bei
x = 166,79 und 1451,77 mm sowie y = 41,82 und 1404,31 mm. Am jeweiligen
Ort decken die alten Vektoren höchstens 0,3 % der Maßlinie ab, die neuen
decken sie vollständig ab. Ausgeklammert erscheinen keine
Maßkettenänderungen. Die Anzahl je Änderungsart für die übrige Geometrie
blieb in allen vier Läufen gleich.

Die synthetische Prüfung bestätigt abschnittsgenaue Markierungen auch für
gezeichnete Maßketten. Eine geänderte Ziffernform kann dabei als lokaler
Unterschied der Striche erscheinen. Der eingetragene Zahlenwert bleibt
unbekannt. Fehlklassifikationen in überlagerten oder angeschnittenen
Flächen sind auf den Realplänen nur stichprobenartig geprüft. Bei PDF-
Annotationen mit individuell gezeichneter Beschriftung fehlt weiterhin
eine sichere Position der Maßzahl. Die vier RBK-Zugänge und zwei
unveränderten Ketten belegen keine reine Verschiebung in einem
Realrevisionspaar. Die zurückgehaltenen Exportfamilien liefern zudem
keinen Nachweis einer breiteren Erkennung gezeichneter Ketten.
Die Vergleichsintegration bleibt deshalb ein zuschaltbarer Versuch.

## Visuelle Gegenprobe außerhalb von Haus A

Die folgenden Referenzstellen wurden zuerst im gerenderten Blatt
festgelegt und anschließend mit den normalisierten Maßketten des
Vergleichs abgeglichen. Die Koordinaten beziehen sich auf Seite 1
bei 1800 Pixel Bildbreite, gemessen von links oben. Die Stichprobe
bewertet sichtbare Maßlinien und die Ausgabe des Vergleichs.
Sie ist keine vollständige Prüfung des jeweiligen Blatts.

| PDF und Ausschnitt | Sichtbares Soll | Ergebnis |
| --- | --- | --- |
| FWG / Archicad, obere Außenbemaßung, x ≈ 131–1489, y ≈ 59, 70, 80, 91 und 102 | Fünf getrennte Reihen mit gemeinsamen Endlagen. | Die oberen zwei werden getrennt über die sichtbare Breite erkannt, mit 3 und 9 Maßwerten. Die drei darunterliegenden Reihen fehlen an dieser Stelle vollständig im Maßkettentyp. |
| FNB2 / Distiller, unterhalb der Fassade bei Achsen 3/A–3/C, x ≈ 240–540, y ≈ 515–529 | Zwei leicht geneigte Reihen mit sichtbaren Endmarken und Zahlen. | Beide fehlen. Der Vergleich liefert auf diesem Blatt überhaupt keine Maßkette. |
| H2 / Archicad, schräger oberer Fassadenabschnitt, x ≈ 170–670, y ≈ 140–290 | Geneigte Außenbemaßungen, darunter die Gesamtbemaßung mit 14,67. | Die Gesamtlinie und die darunterliegenden schrägen Reihen fehlen im Maßkettentyp. Die 14 erfassten Kandidaten liegen an anderen Stellen des Blatts. |

Die Fundzahlen des ersten Laufs unterschätzen damit die konkrete Lücke
der Erkennung. Die Teilstichprobe zeigt sowohl Treffer in einem anderen
Export als auch klare Ausfälle. Der native Erkenner sucht derzeit fast
waagerechte oder senkrechte Baselines mit unterstützten Endmarken und
passt eine vollständige Reihe PDF-Zahlen daran an. Der gezeichnete Pilot
deckt die geprüften geneigten Abschnitte dieser Exporte ebenfalls nicht ab.
Bei den drei waagerechten FWG-Reihen ist die konkrete Ursache des Ausfalls
noch offen.
