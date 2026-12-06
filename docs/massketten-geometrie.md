# Geometrische Maßkettenerkennung

## Sollgruppen vor der Änderung

Alle Stellen liegen auf Seite 1. Bildkoordinaten beziehen sich auf die
Referenzrenderings mit 1800 Pixel Breite. Die Endmarken und Abschnittszahlen
gehören jeweils zur eigenen Reihe. Quer durch mehrere Reihen laufende
Hilfslinien verbinden die Reihen nicht. Achsblasen, Bauteilkonturen und
freie Beschriftungen bleiben separat.

| Rolle | Blatt | Soll |
| --- | --- | --- |
| Entwicklung | FWG | Fünf obere Reihen von x ≈ 131 bis 1489 bei y ≈ 59, 70, 80, 91, 102. |
| Entwicklung | FNB2 | Zwei leicht geneigte Reihen unter der Fassade an 3/A–3/C, x ≈ 240–540, y ≈ 515–529. Die gestrichelte Diagonale bleibt separat. |
| Entwicklung | H2 | Obere schräge Gesamtbemaßung 14,67 sowie die darunterliegenden parallelen Maßlinien im Ausschnitt x ≈ 170–670, y ≈ 140–290. Die gestrichelte Achse und die Höhenkoten bleiben separat. |
| Regression | Haus A | Drei obere Reihen mit gemeinsamen Hilfslinien und vier räumlich zugeordneten gezeichneten Zahlen, wie im früheren Pilot festgelegt. |
| Abschlussprüfung | RBK U2, S003a | Ganze Blätter zurückgehalten. Sichtbare Sollstellen werden aus dem Rendering vor dem ersten Lauf der neuen Erkennung bestimmt. RBK und S003a stammen aus unterschiedlichen Exportfamilien. |

Bereits festgestellter Ausgangsstand aus der visuellen Gegenprobe:
FWG 2 von 5 Reihen, FNB2 0 von 2, H2 keine der schrägen Reihen.

Die Abschlussstellen wurden im Bild vor der Auswertung präzisiert.
RBK U2 oben bei x ≈ 181–1244, y ≈ 76 und 96. Getrennte waagerechte
Reihen, vertikale Gebäude- und Rasterlinien bleiben separat. S003a oberhalb
des linken Bauteils bei x ≈ 330–875 und y ≈ 379, 399, 417. Soll sind drei
Reihen mit 1, 3 und mehreren Teilmaßen. Die darunterliegenden
Unterzug-Beschriftungslinien bei y ≈ 436 und 455 sind Gegenfälle.

Die Ausgangsprüfung der PDF-Objekte zeigte bei FWG durchgehende Träger
mit kurzen diagonalen Endmarken und senkrechten Stützen. Die Texte
enthalten einzelne hochgestellte Ziffern, Zwischenwerte und in der
untersten Reihe zusätzliche Öffnungsangaben. Die alte Zuordnung
verlangt eine vollständige Zahlenreihe mit exakt einer Zahl je Abschnitt.
In FNB2 liegt ein Teil der Maßlinie in getrennten Objekten, die Endmarken
liegen teilweise in zwei Hälften vor, die Zahlen teilweise ziffernweise.
In H2 verläuft die Gesamtlinie von (151,253) bis (763,115) mit schrägen
Endmarken. Die Nachbarreihe enthält segmentierte Maßlinie und geteilte
Zahlenglyphen. In beiden Plänen scheitert der alte Erkenner bereits an
seiner Achsenprüfung.

Nach der ersten visuellen Gegenprobe in RBK U2 und S003a dienen diese
Blätter als Regression für Fremdstriche der Schraffur und fehlende
Teilketten. Für die strengere Endmarkenprüfung wurden vor der Auswertung
zwei weitere Blätter als räumliche Prüffälle festgelegt. In 4570-HORN
liegen die Sollketten an der oberen Wand bei x ≈ 430–1512 und y ≈ 115,
129 und 142. Die Achsblasen darüber bleiben separat. In IGSB liegen
die Sollketten oberhalb des linken oberen Gebäudeflügels bei
x ≈ 640–1000 und y ≈ 63, 70, 77 und 83. Das Fassadenraster rechts
bleibt separat. Beide kompletten Blätter waren von der Anpassung
ausgenommen. Sie stammen aus Allplan beziehungsweise Archicad.

## Ergebnis an den Entwicklungs- und Regressionsstellen

Die Einträge unterscheiden eine durchgehende erkannte Maßlinie von einer
vollständig zugeordneten Kette einschließlich Beschriftung. Die
Klickauswahl verwendet für neue Gruppen dieselben Segmentzuordnungen
wie der experimentelle Vergleich.

| Stelle | Vorher | Mit Erweiterung |
| --- | --- | --- |
| FWG, Reihen bei y ≈ 59 und 70 | Zwei getrennte Gruppen | Beide bleiben getrennt. |
| FWG, Reihe y ≈ 80 | Übersehen | Maßlinie und Endmarken über die Breite erkannt. Einige hochgestellte und versetzte Zahlen bleiben offen. |
| FWG, Reihe y ≈ 91 | Übersehen | Maßlinie über die Breite erkannt. Nur wenige Zahlen sicher zugeordnet. |
| FWG, Reihe y ≈ 102 | Übersehen | Maßlinie über die Breite erkannt. Zusätzliche Öffnungsangaben wie die Klammertexte bleiben separat. |
| FNB2, obere Reihe | Übersehen | Teiltreffer. Der Mittelteil mit 7,50 / 7,50 / 3,75 wird bei Klicks auf verschiedene PDF-Segmente als eine Kette gewählt. Die kurzen Außenstücke fehlen. |
| FNB2, untere Reihe | Übersehen | Die Gesamtlinie mit 20,075 und ihren Endmarken wird erkannt. Die gestrichelte Diagonale bleibt separat. |
| H2, schräge Gesamtbemaßung | Übersehen | 14,67 mit Maßlinie und Endmarken erkannt. Höhenkoten und gestrichelte Leitung bleiben separat. |
| H2, erste schräge Nachbarreihe | Übersehen | Maßlinie erfasst, die Zahl 11,445 fehlt. |
| H2, zweite schräge Nachbarreihe | Übersehen | Teiltreffer. Der Abschnitt bis 4,535 ist erfasst, die Fortsetzung fehlt. |
| Haus A | Drei getrennte gezeichnete Ketten | Weiterhin drei getrennte Ketten. Die Zuordnung gezeichneter Beschriftungen bleibt beim bisherigen Pfad. |

Der synthetische Integrationsfall enthält eine gedrehte, in zwei
PDF-Objekte geteilte Kette, eine fehlende Abschnittszahl, eine längere
kreuzende Diagonale und einen Fremdstrich im selben PDF-Objekt wie ein
Maßliniensegment. Zwei Klicks auf getrennte Maßliniensegmente wählen
dieselbe Gruppe. Der experimentelle Vergleich behandelt eine reine
Parallelverschiebung als unverändert. Bei ausgeschalteter Maßkettenprüfung
bleibt die fremde Diagonale im Vergleich. Die bestehenden Tests für
abschnittsgenaue Markierungen und die PDF-Ausgabe bleiben aktiv.

## Fremdstriche und Regressionsstellen

Im RBK-U2-Ausschnitt bleibt die obere Kette im bestehenden Erkennungspfad.
In der unteren Reihe erkennt der neue Pfad nur den mittleren Abschnitt
von x ≈ 465 bis 1126. Die erste Vorschau markierte dort schräge
Schraffurstriche an Wandquerungen mit. Nach der Prüfung auf die typische
Größe und Richtung der Endmarken blieben die Schraffuren in den
nachgeprüften Wanddurchgängen schwarz. Längere Querstriche dürfen als
Beleg für eine Station dienen. Sie werden bei unklarer Zugehörigkeit
im normalen Vergleich belassen.

In S003a bleiben die ersten zwei geprüften Reihen erfasst. Die dritte
bleibt eine Einzellinie. Die Unterzug-Beschriftungslinien wurden in der
Stichprobe keiner Maßkette zugeschlagen. Der Ausschnitt zeigt eine
verbleibende Lücke bei eng gestaffelten waagerechten Ketten.

Die übrigen Blätter wurden zur Bestandsaufnahme über ihren
Seiteninhalt ausgewertet. Für Fundzahlen ohne visuell festgelegte
Sollgruppen wird keine Erkennungsquote angegeben.

## Abschlussprüfung und Freigabe

In 4570-HORN fehlen alle drei vorab festgelegten Reihen im alten
und im neuen Stand. Die zusätzlichen Kandidaten auf dem Blatt
liegen an anderen Stellen. In IGSB wurden die vier Stellen anhand
der Rasterlinien auf y ≈ 62, 68, 75 und 81 präzisiert. Bei y ≈ 75
kommt eine über die sichtbare Breite erkannte Maßlinie hinzu,
mit mindestens einer offenen Zahl. Bei y ≈ 81 bleibt die zuvor
erkannte Reihe erhalten. Die beiden anderen Reihen fehlen weiterhin.
An diesen Abschlussstellen wurde die erkannte Geometrie mit dem
Rendering abgeglichen. Die Stichprobe ist keine vollständige
Einzelobjektprüfung dieser beiden Blätter.

Der experimentelle Vergleich bleibt standardmäßig deaktiviert.
Die geneigten Entwicklungsfälle zeigen einen Fortschritt. Die
Abschlussstellen und die unvollständige Zuordnung der Beschriftung
reichen für eine allgemeine Freigabe noch nicht aus.

225 automatisierte Tests bestanden. Es wurden weder neue Daten
noch ein KI-Modell zum Programm hinzugefügt. Die neue Erkennung
benötigt kein Tesseract.
