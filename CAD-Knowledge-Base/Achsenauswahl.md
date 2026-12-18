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

## Phase 4.1 · Lokale Prüfung und Suchindex

Die folgenden Regeln ergänzen die Punkte 4 und 7 des Phase-4-Stands. Der Zweig betrifft weiterhin die interaktive Auswahl. Die Sollkataloge, der Vergleich und die Exportlogik bleiben unabhängig.

### Versetzter Anschluss

Ein gestrichelter Träger kann über zwei weitere Striche in einen gleich beschrifteten Gegenkopf münden. Der Export kann den kurzen Schenkel vor dem längeren Verbindungsstück zeichnen. Die beiden unmittelbar folgenden Originalobjekte sind deshalb Kandidaten. Der längere Strich muss am freien Trägerende anliegen und der kurze Strich an dessen anderem Ende. Beide Anschlüsse dürfen höchstens 0,035 Blatt-mm voneinander abweichen. Die Längen, Richtungen, Zeichenstile, Forminstanzen und Ebenen müssen passen. Bereits einem Strichzug zugeordnete Einzelstriche bleiben ausgeschlossen. Ein fehlender oder anders beschrifteter Kopf verhindert die Ergänzung. Der Test test_two_stroke_offset_requires_matching_head_and_contact umfasst einen realen Knick, einen fehlenden Anschluss und konkurrierende Bezeichnungen.

Die Regel betrifft keine beliebigen Linien zwischen gleichnamigen Köpfen. Zwei lange, eigenständig beschriftete Züge können sich in derselben Zeichnung berühren und trotzdem verschiedene Achsen bezeichnen. Eine querende Endmarke darf nicht allein aufgrund ihrer Lage auf der Trägermitte in die Auswahl gelangen.

### Schrift und Achstinte

Die Prüfung der Zeichenlücke bleibt der erste Weg. Für genau einen direkten Strich unter einem Textobjekt kann die Textbox auch am Rand freie Stellen enthalten. Die zentrale Hälfte der Breite und Höhe einer Zeichenbox bleibt geschützt, auch bei einer Ziffer mit Binnenraum. Am Rand prüft _clear_text_pixel den Alphakanal des einzelnen Textobjekts bei 32 Pixeln je PDF-Punkt. Der Prüfbereich ist sieben Pixel breit und hoch. Ein gesetztes Alphapixel genügt als Sperre. Geprüft wird in den ungedrehten Seitenkoordinaten des PDF-Objekts, nach Umrechnung der Geräteposition. Die zusätzliche Freigabe greift ausschließlich bei einer Achse als Ergebnis. Für geschützte Maßgruppen, komplexe Textmodi, Formtexte, leere Raster oder Objekte oberhalb der Rastergrenze gibt es keine Freigabe durch den Pixeltest. Die Rastergrenze liegt bei zwei Millionen Pixeln und 8192 Pixeln je Richtung. Der Bitmap-Speicher wird unmittelbar nach Auswertung freigegeben.

### Laufzeit und Speicher

Das zuletzt aufbereitete Dokument wird nach aufgelöstem Pfad, Seite, Änderungszeit, Dateigröße und Statusänderungszeit wiederverwendet. Der Suchindex speichert pro Zelle numerische Objektindizes. Objekte mit mehr als 32 Zellen oder unbekannter Box bleiben für jede Anfrage Kandidaten. Die genaue Boxprüfung und die umgekehrte Zeichenreihenfolge bleiben erhalten. Nur die oberste Ebene ist indiziert. Verschachtelte Formen durchlaufen weiterhin die ursprüngliche Suche mit der jeweiligen Matrix. Keine PDFium-Objektzeiger überleben das Schließen der Seite im Index. Die Dateiprüfung verwendet Metadaten, keinen Inhalts-Hash.

Die Erstmessung umfasst die Erstellung des Index und die normale Vorbereitung. Folgeklicks auf derselben Seite sind getrennt zu messen. Die reine Kandidatensuche ist weder die gesamte Auswahl noch die erste sichtbare Markierung. Messprotokolle der Originale bleiben privat.

## Direkte Beschriftungen und vollständige Aufbereitung (4.2)

Die Vorschau bildet aus der Analyse einer Dateigeneration zunächst Rahmen und Achsenzüge. Bei einem direkten Treffer auf die Beschriftung eines erkannten Zugs kann sie vor der vollständigen Normalisierung antworten. Dafür darf keine weitere zu prüfende Alternative vorliegen. Die Beschriftung muss mindestens einen Buchstaben außerhalb der von der klassischen Maßsuche akzeptierten Buchstaben m und c enthalten. Rahmen bleiben ausgeschlossen. Bei einer Änderung der Maßgrammatik muss dieser Ausschluss erneut geprüft werden. Der zweite geometrische Maßdetektor belegt Maßtinte, hat aber im vollständigen Ablauf keinen Vorrang vor Zugbeschriftungen.

Die vollständige Vorbereitung nutzt dieselben Züge. Sie bleibt für Linien, numerische Köpfe und sonstige Objektklassen erhalten. Die Oberfläche kann sie bereits vor dem ersten Klick anfordern. Die Abkürzung wirkt vor allem bei einem direkten Aufruf vor dieser Vorbereitung. Der erste andere Treffer kann die aufgeschobene Arbeit auslösen. Deshalb getrennt messen, wie lange der Erstklick, ein anderer Klick und die gesamte Folge dauern. Keine Aussage über die gesamte Oberfläche aus dem isolierten Treffer ableiten.

Der Cache-Schlüssel umfasst aufgelösten Pfad, Seite, Dateigröße sowie Änderungs- und Statuszeit. Die Statuszeit ist plattformabhängig und kein Inhaltsnachweis. Ein Schloss schützt die Fertigstellung je Seiteneintrag. Nach erfolgreicher Berechnung wird dessen ausstehender Datensatz freigegeben. Keine offenen PDFium-Objekte in diesem Cache halten.

### Grenzen der Zuordnung

* Eine Marke im Inneren eines Achskörpers kann gleichzeitig das exakte Ende einer zweiten Achse sein. Deckungsgleiche Fremdtinte beweist keine gemeinsame Zugehörigkeit.
* Kontakt zweier Körpersegmente mit gleicher Beschriftung reicht auch bei exakt identischen Punkten nicht aus. In der geprüften Stichprobe verlangten 30 von 31 gleichnamigen Kontaktpaaren eine Trennung. Eine Ecke kann sowohl einen Knick als auch zwei unabhängige Züge darstellen.
* Ein transparenter Punkt im zentralen Teil einer Ziffer kann über transparente Pixel den Außenrand erreichen. Der Kernschutz ist eine Bedienentscheidung. Er ist kein topologischer Nachweis eines geschlossenen Innenraums. Eine Flutfüllung löst die Frage der Auswahlabsicht nicht.
* Sichtbare Schrift und mehrere konkurrierende Texte behalten ihre bisherige Priorität. Als mögliche spätere Bedienoption könnte eine explizite Kandidatenauswahl zwischen Vordergrund und darunterliegender Achse angeboten werden. Dafür liegt noch keine Bedienentscheidung vor.

Belegt durch direkte PDF-Prüfungen und [synthetische Auswahltests](../tests/test_axis_trains.py). Die Aussagen beschreiben die Vorschau. Vergleich und Export besitzen eigene Regeln. Historische Zuordnungen bleiben Prüfziele und liefern keine Laufzeitmerkmale.
