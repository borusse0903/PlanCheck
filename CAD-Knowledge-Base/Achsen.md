# Achsen · Erkennung und Trefferpriorität

## Q · Welche Geometrie 0.14.1 akzeptiert

[axis_groups](../src/plancheck/axes.py#L15) trennt nach Elternpfad und Layer und überspringt Pfade mit Clips. Kleine gefüllte Formen bis 0,3 Blatt-mm sind Punktkandidaten. Für einen Kopf gilt im ungefüllten gestrichenen Einzelpfad eine Größe von 2–18 mm und ein Seitenverhältnis von 0,85–1,18. Aus 3–16 Linien muss nach Präzisionsraster 0,02 mm genau ein Polygon entstehen. Radien dürfen höchstens um 15 % des Medianradius streuen. Genau ein passender Text muss mit allen Boxecken innerhalb von 0,92 Radius liegen. Zwei separat offene Halbbögen erfüllen den Einzelpfadtest nicht gemeinsam.

Ein Körper ist mindestens 8 mm groß und hat eine Dash-Angabe oder mindestens sechs Pfadsegmente. _two_ended_axes verbindet gleiche getrimmte Texte erst ab zehn größeren Radien Abstand und prüft projizierte Tinte nach Stil. Der einseitige Weg fordert einen eindeutigen Träger über mindestens fünf Radien und einen Anschluss im Bereich 0,9–1,18 Radius. Ohne Dash-Angabe sind mindestens zwei Lücken größer als 0,045 mm nötig. Ergänzende Folgen müssen in die Lücken passen. Punkte erhalten einen eigenen Endabstandstest. Das belegt Richtungsprojektion und einfache Endpunkte, aber keine allgemeine Fragmentrekonstruktion.

## H / R · Rekonstruktion aus Kap. 11–12

1. Richtung aus kurzem Startstrich schätzen und mit entfernten Kandidaten präzisieren. Räumlichen Index nur zur Vorauswahl nutzen. Für Einheitsrichtung u und Ursprung o die Projektion (p−o)·u sortieren und den Betrag des Querprodukts als seitlichen Abstand prüfen. Berührende Intervalle vereinigen, dabei alle ursprünglichen Segmente erhalten. Echte Unterbrechungen, versetzte Phasen und konkurrierende Fortsetzungen getrennt halten.
2. Kopfvarianten separat belegen. Für Kapseln oder einen versetzten Kopf muss eine eindeutige Verbindung zur Trägerlinie existieren. Zusammengesetzte Labels auf Zentrierung prüfen. Überstehende Boxecken können trotz innenliegender Tinte auftreten. Widersprüchliche Gegenbeschriftungen verhindern eine automatische Zusammenführung.
3. **_arc_heads**: Zwei offene Pfade aus je Move und zwei kubischen Bézierstücken. Zentrum, Durchmesser, Endpunkte in beiden Reihenfolgen, entgegengesetzte Bogenlage, Stil, eindeutige Paarung und genau ein zentriertes Label prüfen. Historische Startwerte in Blatt-mm: Radius ≥1, radiale Abweichung etwa 4 %, Zentrum und Enden etwa 0,03, gegenüberliegende Bogenmitten etwa 0,05, Betrag von Bogenlänge/Radius minus π unter etwa 0,06. Keine freigegebenen Konstanten. Zwei gleichseitige Hälften als Negativfall.
4. **_joined_train**: Mindestens zwölf sichtbare Striche, zwei medianbasierte Längenphasen im Verhältnis ≥2, regelmäßige Abstände in der Mitte. Abweichende Länge oder Breite am Rand nur bei nachweislich zusammenstoßenden Strichen zulassen. Ursprungsintervalle und regulären Erkennungsweg behalten. Störung mitten im Takt als Gegenprobe.
5. **_between_characters**: Nach vollständiger Gruppierung konkurriert eine Maßtextbox mit dem direkten Achstreffer. Mittels FPDFText_GetTextObject und get_charbox nur Zeichen desselben Maßtextes beidseits der Lücke prüfen. Keine Zeichenbox, kein weiterer direkter Treffer, eindeutige Achstinte. Historisch etwa 0,03 PDF-Punkte, keine Blatt-mm. Ein Klick auf eine Ziffer muss weiterhin die Bemaßung ergeben.

## O · Übergang von Zeichenbox zu Tinte

Kap. 15 beschreibt eine begonnene Untersuchung. FPDFTextObj_GetRenderedBitmap und FPDFFont_GetGlyphPath mit FPDFGlyphPath_CountGlyphSegments und FPDFGlyphPath_GetGlyphPathSegment waren Versuchswege. Vor Nutzung Rotation und Rückprojektion prüfen. Zwischen Zeichen, im Binnenraum eines Zeichens und auf der Tinte getrennt klicken. Bei echter Deckung keine generelle Achsenpriorität. Nur lokale Kandidaten prüfen und vorbereitete Geometrie wiederverwenden. Keine seitenweite Rasterisierung pro Klick.

## Q / O · Symbolprüfung

Von 15 in Kap. 11 genannten Funktionen existiert axis_groups. Im Quellbaum fehlen die Definitionen von _fragmented_axes, _split_heads, _compact_label, _mixed_train, _fit_direction, _repeated_span, _offset_head, _capsule_head, _capsule_axes, _capped_trains, _terminal_axis_ink, _arc_heads, _joined_train und _between_characters. Auch raised_unit_members sowie test_split_semicircles_with_joined_axis_dashes und test_axis_through_dimension_number fehlen. Teilfunktionen wie _carrier und _two_ended_axes sind erhalten. Ein eigenes gui/axis_picking.py ist im Release nicht enthalten.
