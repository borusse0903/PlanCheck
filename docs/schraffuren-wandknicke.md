# Schraffurgrenzen an Wandknicken

Die Sollentscheidung wurde vor der Änderung anhand der PDF-Vektoren und
der gerenderten IGSB-Vorschau festgelegt. Alle genannten Stellen liegen
auf Seite 1. Koordinaten in der IGSB-Tabelle sind physische
PlanCheck-Blattkoordinaten in Millimetern.

| IGSB-Stelle | PDF-Referenz des Stichklicks | Sollabgrenzung |
| --- | --- | --- |
| Vertikaler Streifen oberhalb des Übergangs | 54138 | Bisherige Innengruppe erhalten. |
| Vertikaler Abschnitt direkt vor dem Knick | 217100 | Keinen Anschluss an die Innengruppe allein aus gleicher Strichlage ableiten. Die PDF-Zuordnung wechselt am waagerechten Übergang bei y ≈ 690,074. |
| Schräger Abschnitt hinter dem Knick | 48091 und 48087 | Zum vertikalen Außenabschnitt nur verbinden, wenn ein weiterer geometrischer Beleg eine gemeinsame Fläche zeigt. Die beiden ausgewerteten Clipflächen treffen sich zunächst nur in einem Punkt. |
| Benachbarte linke Schale | 54042 | Eigenständige Auswahl. |

Als Realregressionen bleiben die bekannten Haus-A-Wand- und Linienklicks,
die 4570-HORN-Wand, die RBK-Stütze und Mauerwerkswand sowie die getrennten
Legendensymbole beider D14195-Stände festgelegt. Die übrigen schon
untersuchten PDFs der Sammlung bleiben Vergleichsmaterial und die
synthetischen Grenzfälle messen exakte Segmentmengen. Der Fall mit
durchgehendem Knick verwendet zwei Clipflächen ohne sichtbare Fuge. Die
Gegenfälle haben eine gezeichnete Fuge, eine Öffnung oder einen Wechsel
des Strichstils an derselben Stelle.

## Welche Grenze der IGSB-Plan enthält

Die genauere Vektorprüfung fand zwei weitere schmale dreieckige Clips
zwischen dem aufrechten und dem schrägen Außenabschnitt. Die vier
Außenflächen bilden in dieser Reihenfolge einen kantenzusammenhängenden
Zug. Die sichtbaren gemeinsamen Kanten der Clips sind nicht als
durchgehende Trennlinien gezeichnet. Der Rhythmus der Diagonalen lässt
sich über die vier Teilflächen prüfen. Damit gibt es dort einen Beleg für
die Fortsetzung, der über Strichähnlichkeit und reine Punktberührung
hinausgeht. Die parallel verlaufende linke Schale und der obere
Innenwandstreifen liegen außerhalb dieser Clipkette.

PlanCheck prüft jetzt bei geeigneten Clips die gemeinsame Kante, sucht
nach einer gezeichneten Fuge und bewertet anschließend den Rhythmus
erneut über die vereinigte Fläche. Jede beteiligte Teilfläche muss
mehrere passende Striche beitragen. Bei einer Lücke, einer bloßen
Punktberührung oder bei widersprüchlichem Rhythmus bleiben die Teilflächen
getrennt. Gleich aussehende, unterschiedlich zugeordnete Striche werden
für diese Ergänzung konservativ getrennt gehalten. Die Prüfung umfasst
höchstens acht Clipflächen. Sie betrifft nur die Klickauswahl.

## Exakte synthetische Prüfung

Alle Fälle liegen auf Seite 1 einer 120 × 110 pt großen PDF. Die linke
Teilfläche liegt bei x = 20–35 pt, die rechte schließt bei x = 35 pt an,
sofern die jeweilige Variante keine Lücke oder Punktberührung vorsieht.
Die Stichklicks liegen auf den Mittelpunkten des ersten, mittleren und
letzten Strichs jeder Teilfläche.

| Fall | Bisher | Neue Auswahl |
| --- | --- | --- |
| Durchgehender Knick aus zwei Clips | 14 bzw. 6 der 20 Segmente | Alle 20 bei 6 von 6 Klicks |
| Durchgehender Knick aus drei Clips | Teilgruppen | Alle 21 bei 9 von 9 Klicks |
| Gezeichnete Trennfuge | 14 bzw. 6 Segmente | Dieselben getrennten Sollgruppen |
| Öffnung zwischen den Flächen | 14 bzw. 6 Segmente | Dieselben getrennten Sollgruppen |
| Materialwechsel durch abweichenden Strichstil | 14 bzw. 6 Segmente | Dieselben getrennten Sollgruppen |
| Nur Punktkontakt | 14 bzw. 6 Segmente | Dieselben getrennten Sollgruppen |
| Gleiche Strichrichtung und gleicher Abstand, aber verschobene Phase | 14 bzw. 6 Segmente | Dieselben getrennten Sollgruppen |

Die geometrische Auswertung fand in diesen Ergebnissen keine zusätzlichen
Segmente. Die exakten Sollgruppen erzeugt [das Prüfskript](../qa/hatch_boundaries.py).

```bash
QT_QPA_PLATFORM=offscreen python qa/hatch_boundaries.py
```

## Realplan-Ergebnis

| Stichklick IGSB, Seite 1 | Bisher | Neuer Stand |
| --- | ---: | ---: |
| Vertikaler Außenabschnitt, Referenz 217100 | 21 | 63 |
| Schräger Außenabschnitt, Referenz 48091 | 33 | dieselben 63 |
| Zweiter schräger Klick, Referenz 48087 | 33 | dieselben 63 |
| Linke Wandschale, Referenz 54042 | 87 | getrennte 87 |

Die 63 markierten Originalsegmente decken alle vier beteiligten
Clipflächen ab. Drei sehr kurze Randfragmente unter 0,15 mm wurden
bei der gemeinsamen Prüfung aussortiert. Für sie besteht kein
Vollständigkeitsnachweis. Ein oberer überlagerter Stichklick
(Referenz 54138) liefert weiterhin die vorgelagerte Linienauswahl
mit 13 Segmenten. Die Innenwand wird durch die Außenwandfortsetzung
nicht einbezogen.

Haus A behielt die Wandschraffur mit 53 Strichen. In 4570-HORN blieben
die 399er-Gruppe und der separate Kontrollstrich erhalten. FWG und H2
lieferten an den Stichstellen aus dem früheren [Prüfbericht](schraffuren-pilot.md)
dieselben Einzelobjekte. In RBK A blieben die getrennt geprüfte Stütze
mit fünf und die Mauerwerksschraffur mit 57 Segmenten konsistent. Die
jeweils elf getrennten Legendenschraffuren beider D14195-Stände blieben
auswählbar. Alle 206 automatisierten Tests bestanden.

Im Linux-GUI-Einzellauf am großen Haus-A-Plan war die Vorschau nach
3,64 s vorher und 3,20 s nachher sichtbar. Die Hintergrundarbeit war
nach 11,71 s bzw. 11,19 s beendet. Die zwei Folge-Klicks einschließlich
der GUI-Aufträge dauerten vorher 0,40 und 0,41 s und nachher je rund
0,41 s. Diese Messung weist keine Beschleunigung nach.

Vor der Übernahme in den PDF-Vergleich bleiben gepaarte Realfälle mit
geändertem Wandaufbau, unterschiedlich exportierten Teilflächen und
sehr kurzen Randfragmenten zu prüfen. Für diese Etappe wurden der
PDF-Vergleich und der Ergebnisexport nicht verändert.
