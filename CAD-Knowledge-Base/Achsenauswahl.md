# Interaktive Achsenauswahl · Phase 4

Diese Ergänzung aktualisiert den Entwicklungszweig. [Achsen.md](Achsen.md) bleibt die historische Beschreibung des Ausgangsstands. Die Regeln gelten für die Vorschau. Die Klassifikation für Vergleich und Ergebnisausgabe in normalize.py verwendet weiterhin den bisherigen Weg.

## Ablauf

1. [axis_trains.py](../src/plancheck/axis_trains.py) arbeitet in Blattmillimetern, pro Elternpfad und Ebene. Eine einfache Schnittmaske muss den Text vollständig einschließen. Beschnittene Pfade und unklare Masken liefern keine Evidenz. Der gesonderte Weg für native Strichelung in axes.py bleibt erhalten.
2. Aufeinanderfolgende Konturstücke müssen sich schließen. Ausdehnung, normierte Randabstände und eingeschlossene Fläche prüfen die Kontur. Zwei komplementäre Halbbögen können zusammen einen Kopf bilden. Mehrfach gezeichnete gleichseitige Hälften genügen nicht. Kurze Textobjekte werden über einen räumlichen Index zugeordnet.
3. Die Zeichenreihenfolge liefert Vorschläge für zusammengehörige Strichfolgen. Gleicher Stil, seitliche Abweichung, Ausdehnung und Lücken werden vor der Annahme der gesamten Folge geprüft. Die Grenze für die größte Lücke liegt bei 1,5 Medianlücken plus 0,05 mm. Der Test lässt verschiedene Takte zu und beweist keine vollständige Periodizität. Vereinzelte Nullsegmente werden anders behandelt als regelmäßig wiederholte Punkte.
4. Nur Endpunkte können Abschnitte verbinden. Ein Raster liefert die Kandidaten, die Distanz muss unter 0,045 mm liegen. Flache Richtungsänderungen sind möglich. Eine Verbindung muss beidseitig eindeutig sein. Zwei selbstständig beschriftete Folgen werden nur bei gleicher Bezeichnung und einer kurzen Ergänzung verbunden. Eine Verzweigung kann daher absichtlich zu einer Teilauswahl führen.
5. Kleine gleichfarbige Füllungen in der Nähe eines Endes können zur Achse gehören. Das Verfahren erhält die Originalpfade und erzeugt keine neue Tinte. Für die Prüfung sichtbarer Endmarken gelten die geometrischen Äquivalenzen der eingefrorenen Referenz.
6. [picking.py](../src/plancheck/gui/picking.py) erfasst zusätzliche direkte Treffer in der bestehenden PDFium-Schleife. Es gelten weiterhin Sichtbarkeit, Schnittpfade und die Priorität von Annotationen. Pro Strich gilt zusätzlich eine Mittelliniennähe von höchstens 0,05 PDF-Punkten. Bei nicht eindeutiger Achse bleibt die reguläre Trefferreihenfolge erhalten.
7. Bei Textüberlagerung werden nur Zeichenboxen desselben PDF-Textobjekts geprüft. Eine Box inklusive 0,03 pt Rand sperrt die Umschaltung. Ein Zwischenraum erfordert Boxen beiderseits und einen einzelnen direkten Strichtreffer. Füllflächen liefern hier keinen zusätzlichen Strich. Die Boxprüfung ist konservativ, etwa im Innenraum einer Ziffer. Es findet keine Glyphenrekonstruktion statt.

## Regression und Grenzen

[Tests](../tests/test_axis_trains.py) prüfen Mehrfachklicks, Drehung, Kreuzungen, fehlende oder widersprüchliche Beschriftung, große Unterbrechungen, Clips, halbe Konturen, Endmarken, Ziffern und Zwischenräume. Eine echte Verschiebung muss auch bei aktivem Achsenfilter im Vergleich und im PDF-Export nachweisbar bleiben, solange die Vorschaugruppe keine unabhängige Vergleichsklasse ist.

Die Vollständigkeit gilt nur an geprüften Stellen. Andere Zeichenreihenfolgen, komplex beschnittene Objekte, stark überlagerte Texte und alternative Strichzerlegungen brauchen eigene Prüfungen. Die zusätzlichen Regeln basieren auf den Entwicklungszeichnungen. Die Messung liefert keine unabhängige Aussage über neue Exportfamilien. Bei einer Erweiterung zuerst die bisher vollständigen Gruppen und ihre Gegenklicks reproduzieren. Weder Geometriefilter noch Testdaten dürfen zur Laufzeit von Kundennamen oder Blattpositionen abhängen.
