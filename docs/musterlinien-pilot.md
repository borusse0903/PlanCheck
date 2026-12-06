# Musterlinien in der Klickauswahl

Der Pilot ergänzt die bisherige Auswahl, wenn ein Klick auf einen Vektorstrich
keiner vorhandenen Elementgruppe zugeordnet wurde. Die bestehende Normalisierung,
der PDF-Vergleich und der Ergebnisexport nutzen den Pilot nicht. Nativer
PDF-Strichcode bleibt ein PDF-Objekt und wird mit seinem ursprünglichen
Strichmuster hervorgehoben.

## Erkennung

1. Ermittle den angeklickten geraden Teilpfad und mögliche Achsen. In der
   überarbeiteten Auswahl helfen längere benachbarte Striche und ihre
   Mittelpunkte, Richtungsfehler kurzer Striche zu erkennen.
2. Projiziere kompatible Striche auf diese Achse. Prüfe sowohl die seitliche
   Abweichung als auch die Richtung beider Endpunkte. Ebenen, Strichstile und
   sichtbare PDF-Objekte begrenzen die Kandidaten.
3. Suche eine wiederkehrende Folge aus Strichlängen und Lücken. Die Folge wird
   aus den Abständen abgeleitet. Sie umfasst bis zu zwölf Striche pro Periode.
   Es sind mindestens drei vollständige Perioden beziehungsweise vier Striche
   bei einer einteiligen Periode nötig. Am Rand eines Laufs darf ein Strich
   kürzer sein, wenn die anschließende Lücke zur Abfolge passt.
4. Übernimm eine eindeutige Gruppe mit ihren ursprünglichen Endpunkten und
   PDF-Objektreferenzen. So kann die Vorschau die Striche markieren, ohne Lücken
   zu übermalen oder alle Teilpfade eines Sammelobjekts einzubeziehen.

Die Suche ist beim angeklickten Element verankert. Sie ist auf gerade,
offene Striche begrenzt und berücksichtigt in diesem Pilot keine neu zu
gruppierenden Striche mit PDF-Clippingpfaden. Parallele Linien lassen sich anhand
ihres seitlichen Abstands trennen. Bei vollkommen identischer Kollinearität und
Periodik lässt sich die Absicht aus dem PDF allein unter Umständen nicht ableiten.

## Entwicklung und unabhängige Prüfung

Die Sollgruppen wurden vor der Implementierung festgelegt. Die Entwicklung
verwendete eine axiale und eine gedrehte Dreierfolge sowie vier Kontrollstellen
im Grundriss Haus A. Im Original zählen dazu zehn Balkon-Striche, 15 Striche
des Abschnitts am Schnitt A–A, ein separat auszuwählender Endstrich und der
unverändert auswählbare diagonale Wandstreifen mit 53 Strichen.

Die synthetische Prüffamilie verwendet andere Winkel und Perioden. Die Fälle
und die erwarteten Segmente sind in `qa/pattern_pilot.py` reproduzierbar.

| Zurückgehaltener Fall | Bisher | Pilot |
| --- | --- | --- |
| Gedrehte Fünferfolge, Sammelpfad, verkürzte Enden und Kreuzung | Übersehen | 20 von 20 |
| Gedrehte Viererfolge, Einzelobjekte und nahe parallele Linie | Übersehen | 16 von 16 |
| Gedrehtes natives Sechser-PDF-Strichmuster | Vollständig | Vollständig |
| Unregelmäßige Abstände | Einzelauswahl | Einzelauswahl |
| Drei gleich lange Einzelstriche | Einzelauswahl | Einzelauswahl |

Im Pilot gab es in dieser Prüffamilie keine teilweise Auswahl und keine
mitmarkierten fremden Striche. Die Stichprobe belegt die getesteten
Darstellungen, Winkel und Gegenbeispiele. Sie ersetzt keine Auswertung
weiterer CAD-Exporte.

Beim Rasterversuch lagen zwei Vektorträger 0,8 PDF-Punkte auseinander.
Bei 72 dpi war ein Farbband sichtbar, bei 288 und 576 dpi waren es zwei.
Die Vektorpositionen trennten die Träger bereits eindeutig. Daher wurde für
diesen Pilot keine Rasterentscheidung in die Produktion übernommen.

Im Haus-A-Grundriss lag der Median beim ersten Klick mit leerem
Auswahlcache bei 8,51 s vor und 8,40 s nach dem Pilot, jeweils drei Läufe im
gleichen Cloud-Workspace. Der Klick traf eine bereits von der bisherigen
Erkennung unterstützte gestrichelte Linie. Am separat auswählbaren Endstrich,
bei dem der Pilot die Geometrie prüft, lagen die Mediane bei 8,80 s ohne und
8,64 s mit Pilot. Die Unterschiede liegen in der Streuung der Messungen.
Die Wartezeit umfasst die vorhandene seitenweite Normalisierung.

Im RBK-Planstand A wählten drei Klicks auf lange, kurze und abschließende Striche
derselben Rasterachse vor und nach dem Pilot dieselbe Gruppe mit 235 Segmenten.

```bash
QT_QPA_PLATFORM=offscreen python qa/pattern_pilot.py --baseline --plan /pfad/zum/grundriss.pdf
QT_QPA_PLATFORM=offscreen python qa/pattern_pilot.py --plan /pfad/zum/grundriss.pdf --raster-probe
```

Mit `--terminal-timing` misst das Skript den separat auswählbaren Endstrich.
Der Modus `--baseline` deaktiviert die neue Periodensuche. Die gesonderte
Behandlung von Punkten in Sammelpfaden ist weiterhin vorhanden. Die
ursprüngliche Messung der Klickzeit für Haus A wurde vor den Änderungen
erhoben.

## Nächste Etappe

Für Schraffuren lassen sich Richtungsprüfung, Projektion, Periodensuche und
Objektreferenzen wiederverwenden. Die Abstände werden dort quer zu den
Strichen gemessen. Die Zugehörigkeit zu einer Fläche muss zusätzlich über
Begrenzungen, Öffnungen und benachbarte Muster geprüft werden. Für Maßketten
liefert die Achse eine Grundlage, auf der sich Maßlinien, Endmarken und
Beschriftungen als zusammengesetztes Element zuordnen lassen. Die nächste
Prüffamilie sollte dieselbe Schraffur beiderseits einer Öffnung und zwei
benachbarte Füllbereiche mit identischem Muster enthalten.

Die spätere Prüfung mit zehn echten Plänen steht im [Bericht zur PDF-Sammlung](musterlinien-pdf-sammlung.md).
