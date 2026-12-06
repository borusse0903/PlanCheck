# Musterlinien in der PDF-Beispielsammlung

Geprüft wurde die Klickauswahl im Stand mit dem bisherigen Musterlinien-Pilot
sowie mit einer geänderten Achsenschätzung. Alle zehn PDFs haben eine Seite.
Die Zuordnung zu den Exportketten stützt sich auf die Metadatenfelder
`Creator` und `Producer`. Diese belegen die PDF-Erzeugung besser als den
vollständigen CAD-Exportweg.

| Gruppe | Exportkette | PDFs |
| --- | --- | --- |
| Entwicklung | PScript 5.2.2 / Acrobat Distiller 10.1.1 | 21840159 – 2-OG FNB2 |
| Entwicklung, bekannte Referenz | PDFCreator Free 4.0.3 | Haus A 1. OG + 2. OG |
| Entwicklung | Allplan 2023 / Adobe PDF Library 10.1 | 4570-HORN, GKZ, S003a |
| Abschlussprüfung | Archicad / PDFTron PDFNet 6.40292 | A-299-FWG, IGSB Schule, GST BA1, H2, RBK U2 |

Die Archicad/PDFTron-Dateien wurden bis zum Abschluss der Entwicklung nicht
mit der Klickauswahl ausgewertet. Für die Sollstellen wurden Vektorgeometrie
und gerenderte Ausschnitte betrachtet. RBK U2 ist ein anderes Blatt aus einem
bereits bekannten Projekt. Die vier übrigen Archicad-Blätter und RBK U2
stehen deshalb separat in der Auswertung. Der Abschlusstest prüft eine
zurückgehaltene Exportkette. Er deckt keine weiteren unbekannten Exportketten ab.

## Bewertungsmethode

Jede positive Sollstelle enthält die sichtbaren Striche eines festgelegten
Abschnitts. Die Seitenkoordinaten sind auf Breite und Höhe normiert und
beginnen links oben. Auf jeder Seite wurden die Mitte eines kurzen und
langen Strichs sowie soweit vorhanden der erste und letzte Strich geprüft.
Markierte Segmente wurden anhand beider Endpunkte der Soll-Liste zugeordnet.
Die Zuordnungstoleranz betrug 0,18 PDF-Punkte. Sichtbar fortlaufende
Muster können über das Sollfenster hinausgehen. Zusätzliche Segmente werden
daher als zusätzliche Auswahl ausgewiesen, solange ihre Zugehörigkeit
außerhalb des Fensters nicht einzeln geprüft wurde.

Ein Klick mit höchstens einem passenden Segment zählt bei einer Sollgruppe
als verfehlte Gruppierung. Kreuzungen, benachbarte Linien und die ältere
synthetische Prüffamilie dienen als Gegenkontrollen. Die kurze Folge aus
wiederkehrenden Maßmarken der Schule wurde vorab als mehrdeutig eingestuft.
Sie zählt nicht zu den positiven Gruppen.

## Änderung aus den Entwicklungsplänen

Im Distiller-Plan unterscheidet sich die Richtung eines kurzen Strichs um
bis zu rund 0,7° von der eines langen Strichs derselben Achse. Die bisherige
Suche leitete die Richtung bei einem normalen Strich allein aus dem Klickziel
ab. Die neue Suche nutzt außerdem Richtungen und Mittelpunkte etwas längerer
Striche in der Nähe. Eine Achse muss weiterhin die zulässige seitliche
Abweichung und die wiederkehrende Folge aus Strichlängen und Lücken erfüllen.
Teilgruppen auf derselben Achse können von einer größeren passenden Gruppe
abgedeckt werden. Bei konkurrierenden Gruppen ohne eindeutige Obergruppe
bleibt die bisherige Auswahl erhalten.

Die gerenderten Distiller-Ausschnitte bestätigen, dass dieselbe schräge
Strichfolge durch andere Planobjekte laufen kann. Die Vektorendpunkte liefern
die Mittelpunkte für die Achsenschätzung bereits direkt. Aus der Sichtprüfung
ergab sich für diesen Fehler kein zusätzlicher Gruppierungsnachweis, daher
wird für die Auswahl kein Rasterbild ausgewertet.

Die Schlussprüfung enthält Maßstäbe 1:50 und 1:100 gemäß den Planangaben.
Für native PDF-Strichmuster bleibt der synthetische Kontrollfall aus dem
vorherigen Pilot die Referenz. In den ausgewählten Realplanausschnitten
bestehen die Muster aus gezeichneten Vektorstrichen.

## Entwicklungsbefunde

| Planfamilie | Stellen auf Seite 1 | Beobachtung |
| --- | --- | --- |
| PDFCreator, Haus A | Schnitt A–A, `x=0.498456`, `y=0.200101–0.411788` | Vier Klicks erfassten in beiden Ständen jeweils alle 15 Sollstriche. |
| Distiller, FNB2 | Erste schräge Achse, `(0.087561, 0.714614)–(0.110261, 0.717483)` | Vorher jeweils ein Sollstrich, danach jeweils alle sechs im Fenster. Die Auswahl verlängert sich unterschiedlich weit auf derselben Achse. |
| Distiller, FNB2 | Zweite schräge Achse, `(0.231276, 0.732785)–(0.253958, 0.735629)` | Zwei von drei Klicks decken das Fenster vollständig ab. Je nach Klick kommen weitere Segmente hinzu. Ein Klick an überlagerter Geometrie verfehlt das Fenster weiterhin. |
| Allplan, 4570-HORN | Schräge Strichzüge `(0.430442, 0.246195)–(0.459238, 0.254323)`, `(0.334696, 0.748442)–(0.360717, 0.761759)` und `(0.426601, 0.795477)–(0.474838, 0.820164)`, vertikaler Unterzug bei `x=0.236838` | Je nach Klick Treffer außerhalb des Sollzugs oder Auswahl eines über das Fenster fortlaufenden Zugs. Die Achsenkorrektur löst diese Überlagerungen und Grenzen nicht. |
| Allplan, GKZ | Untere Punktreihe `(0.135339, 0.847061)–(0.228339, 0.847072)` und schräger Strichzug `(0.901800, 0.741771)–(0.908493, 0.747192)` | Punktreihe in beiden Ständen nur teilweise erfasst. Der schräge Strichzug markiert bei drei Klicks jeweils alle sieben Striche. |
| Allplan, S003a | Vertikale Unterzugkante bei `x=0.491298`, `y=0.275268–0.432948` | In beiden Ständen jeweils 49 von 50 Sollstrichen zuzüglich 38 weiterer Segmente. Der PDF-Objektwechsel begrenzt das sichtbare Muster dort nicht. |

## Abschlussprüfung auf Seite 1 der zurückgehaltenen Pläne

Jede Ergebniszelle listet die Anzahl passender Striche je Klick. `+N` steht
für N zusätzlich markierte Segmente außerhalb der Soll-Liste. `0+1` bedeutet,
dass zwar ein Segment markiert wurde, es aber nicht zur Sollgruppe gehört.

| Plan und Ausschnitt | Fenster (links, oben, rechts, unten) | Soll | Bisher | Neue Achsenschätzung |
| --- | --- | ---: | --- | --- |
| A-299-FWG · rote horizontale Strichfolge | `(0.772883, 0.147752, 0.83252, 0.147752)` | 13 | 13+2, 0+1, 0+1, 13+2 | 13+2, 0+1, 0+1, 13+2 |
| A-299-FWG · graue Strichfolge an grüner Schraffur | `(0.710434, 0.622795, 0.710434, 0.711287)` | 10 | 10+7, 10+7, 10+7, 10+7 | 10+7, 10+7, 10+7, 10+7 |
| IGSB Schule · schräge Strichfolge bei „DD 3,80 / 1,20“ | `(0.619622, 0.496267, 0.630951, 0.538741)` | 22 | 7, 0, 5, 5 | 22, 0, 22, 22 |
| IGSB Schule · wiederkehrende Maßmarken, mehrdeutig | `(0.865594, 0.16693, 0.865594, 0.201835)` | 6 | 6, 0, 6 | 6, 0, 6 |
| GST BA1 · schräge Strichfolge beim Treppenlauf | `(0.220014, 0.805962, 0.239377, 0.815925)` | 11 | 11+2, 11+2, 11+2 | 11+2, 11+2, 11+2 |
| H2 · durchgehender Kontrollstrich | `(0.443199, 0.365904, 0.474102, 0.365904)` | 1 | 1 | 1 |
| RBK U2 · flach geneigte Strichfolge bei Stütze 60×48 | `(0.473215, 0.538649, 0.509653, 0.540138)` | 59 | 59+80, 59+70, 37+18, 59+77 | 59+80, 59+80, 59+79, 59+80 |
| RBK U2 · horizontale Strichfolge neben Schraffur | `(0.092055, 0.565491, 0.099623, 0.565491)` | 6 | 6+2, 6+2, 6+2 | 6+2, 6+2, 6+2 |

Bei den sechs positiven Stellen deckten 15 von 22 Klicks das jeweilige
Sollfenster vorher vollständig ab. Jetzt sind es 19 von 22. Davon waren
drei Klicks in der Schule ohne zusätzliche Segmente. Weitere vollständige
Fenster enthielten in beiden Ständen zusätzliche Auswahl. Die genaue
Zugehörigkeit außerhalb der abgegrenzten Fenster ist offen. Die drei
Klicks ohne Solltreffer bleiben bestehen. Die mehrdeutigen Maßmarken und
der durchgehende Kontrollstrich sind von diesen Summen ausgenommen.

Die klarste Übertragung ist der schräge gleichmäßige Strichzug im
Schulplan. In der RBK-Zeichnung erfasst auch der zuvor partielle Klick
jetzt das Sollfenster, übernimmt aber weitere Striche auf derselben Achse.
Bei FWG und GST ändert sich die Auswahl an den geprüften Stellen nicht.
Der Kontrollstrich in H2 bleibt einzeln auswählbar. Bei den mehrdeutigen
Maßmarken in der Schule liefern beide Stände bei zwei Klicks dieselbe
Sechsergruppe. Das belegt keine zuverlässige Trennung von Maßmarken und
Musterlinien.

## Klickzeit und nächster Prüfschritt

Ein erster Klick auf dem Schulblatt mit rund 438.000 extrahierten
Seitenelementen dauerte mit leerem Auswahlcache 64,57 s vorher und 63,98 s
nachher. Auf FWG waren es 5,35 s und 5,42 s. Auf RBK U2 schwankte die
Einzelmessung zwischen 41,09 s und 44,91 s. Das sind Einzelmessungen in
einer Linux-Cloud-Umgebung inklusive der bestehenden Seitennormalisierung.
Sie belegen keine Beschleunigung.

Die Stichprobe zeigt eine Verbesserung der Achsenerkennung auf der
zurückgehaltenen Exportkette. Sie belegt noch keine stabile Abgrenzung
ganzer Musterlinien unabhängig vom angeklickten Strich. Der nächste
Entwicklungsschritt ist, eine Achse samt Ablauf und Enden einmal aus
mehreren Strichen zu bestimmen und diese Gruppe für alle Klicks auf ihr
wiederzuverwenden. Überlagerte Maßmarken brauchen einen eigenen Gegenfall.
Für diese nächste Prüfung sind frische Pläne nötig.

Die 199 vorhandenen und ergänzten automatisierten Tests waren erfolgreich.
Der Pilot bleibt auf die Klickauswahl begrenzt. PDF-Vergleich und
Ergebnisexport wurden für diese Etappe nicht geändert.
