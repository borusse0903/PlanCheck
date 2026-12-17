# Referenzfreigabe und historische Auswahlregeln

## Nachweisstand

Die letzte Gesprächsübergabe erweitert [Historie](Historie.md). Historische Aussagen sind überliefert. Der damalige Entwicklungsbaum und das vollständige Messprotokoll fehlen. Die private Wissensbasis enthält die gesamte Übergabe einschließlich Falltabellen, Pseudocode und Messwerten. Im öffentlichen Bestand stehen ausschließlich allgemeine Verfahren.

**H · Bewertung.** Die 264 von 287 gehören zum späteren lokalen Stand nach Ergänzungen für geteilte Kreise und Ziffernlücken. Der alte Prüfer verlangte dieselbe Objektauswahl für jeden positiven Einzelklick, vollständige Anteile und separate Gegenklicks. Keine Vereinigung von Teiltreffern. Alte, ausdrücklich dokumentierte Endmarken-Ausnahmen galten katalogbezogen. Weder diese Quote noch frühere Zwischenwerte belegen die Ausgangsqualität von 0.14.1.

**Q · Ausgangsversion.** Im Basiscommit 8a55e7c hat axis_groups drei Parameter. prepare_selection nutzt Pfad, Seite, Änderungszeit und Größe. pick_element übernimmt normierte Ansichtskoordinaten und rechnet über ein Raster von 100000 Schritten mit PDFium zurück. AxisSelection speichert object_paths. Die Pfade können über Forminstanzen verschachtelt sein. Die Referenz verwendet MuPDF-Zeichenoperationen. Eine direkte Gleichsetzung der Indizes ist unzulässig.

## H · Hinweise zur Wiederentwicklung

- Die spätere interaktive Gruppierung soll axis_groups mit fragmented=True verwendet haben. Der normale Vergleich blieb getrennt. Bestehende sichere Gruppen gegen Überschreiben durch spätere Hypothesen schützen.
- _compact_label und die Kopfprüfung betrachteten kurze Beschriftungen, geschlossene, polygonale und zusammengesetzte Ränder. _arc_heads suchte Folgen aus move und zwei cubic-Abschnitten. Komplementäre Hälften nach Transformation über Endpunkte, Mittelpunkte, Radien und Beschriftung prüfen. Überliefert ist eine Mittelpunktabweichung bis 0,03 Blatt-mm. Eine ähnlich große benachbarte Kurve allein genügt nicht.
- Körper auf Richtungsachse projizieren und Quellbezüge beim Zusammenführen der Intervalle behalten. Historische Suchwerte waren 1,45 Kopfradien, Beginn ab 0,87 Radien, seitlicher Abstand 0,08 Blatt-mm, Intervallvereinigung 0,03 Blatt-mm, Überstand 0,02 Blatt-mm, Endpunktnähe 0,12 Blatt-mm und fünf Dezimalstellen für Richtungskomponenten. Diese Werte brauchen eigene Regressionen. Keine Übernahme als Produktvorgaben.
- _mixed_train untersuchte ab acht Intervallen Breiten und mediane Lücken. _joined_train verwendete ab zwölf Intervallen alternierende Medianbreiten und mehrere Ursprünge eines Intervalls. Freie Folgen verlangten teilweise fünf Striche und fünf Radien Länge. Kurze kopfgebundene Folgen dürfen dadurch nicht aus dem Soll verschwinden. Kontakte, Endphasen, Gegenköpfe und konkurrierende Richtungen einzeln prüfen.
- NativeDimensionInkSelection konkurrierte mit direkter Strichtinte. Historischer Ansatz für den Sonderfall einer freien Ziffernlücke war Abstand bis min(0,03 pt, Klicktoleranz) mit ungefähr 0,03 pt Sicherheitsbereich an Zeichenboxen. Zwischenraum desselben Textobjekts und weißer Innenraum einer Glyphe sind verschiedene Situationen. Bei tatsächlich überlagerter Tinte keine pauschale Priorität. FPDFTextObj_GetRenderedBitmap, FPDFFont_GetGlyphPath, FPDFFont_GetGlyphWidth und Glyphensegmente waren Gegenstand laufender Versuche. Kein Nachweis einer abgeschlossenen Lösung.
- Erstvorschau, erste sichtbare Auswahl und Folgeauswahl getrennt messen. Historische Offscreen-Zeiten sind keine Windows-Latenzen. Drei frische Prozesse, wechselnde Reihenfolge und warme Folgeklicks waren Teile des Verfahrens. Cache-Schlüssel, Seitenrotation, Ebenen, aktive Clips und Zeichenreihenfolge gehören in die Reproduktionsprüfung. Einen schnellen Pfad erst nach Gleichheitsprüfung gegen die reguläre GUI zulassen.

## Neue Referenzregeln

Die Wertungseinheit ist die zusammenhängende Darstellung in einer Ansicht. Gleiche Endbeschriftung, kompatible Strichart, belegte Richtungswechsel und ein durchgehender Verlauf stützen die Vereinigung. Ein gemeinsamer Abschnitt wird einmal gezählt. Widersprüchliche Beschriftung, lange unbelegte Lücke oder Nähe allein genügen nicht. Deckungsgleiche Endmarken bilden eine lokale Äquivalenzklasse, deren Auswahl keinen weiteren Körper erlaubt. An einem gemeinsamen Endpunkt nur vollständige Alternativen diagnostisch prüfen.

Ein veralteter Gegenklick kann nach einer Vereinigung die eigene Gruppe ausschließen. Frühere Prüfung archivieren, alle Bezüge über die Versionszuordnung umschreiben und nach der tatsächlichen Gerätequantisierung erneut prüfen. Soll und Engine getrennt einfrieren. Trefferklassen und Toleranzen vor der Ausführung festlegen.

## Werkzeuge und Grenzen

release_check.py erstellt die Auftragsliste und prüft Sollkonflikte. assess wertet bereits geometrisch normalisierte Teilkennungen samt Endmarken aus. capture.py validiert standardmäßig nur Aufträge und Hashes. Nur mit explizitem Ausgabepfad wird die Auswahl aufgerufen. Ausgabe enthält Rohpfade, Typ und Repräsentation. Die Normalisierung der Laufzeitobjekte und der Abgleich der sichtbaren Masken sind getrennte Arbeitsschritte im Messlauf. Kein Vergleich mit Filtern, Export oder GUI-Leistung aus diesen Tests ableiten.
