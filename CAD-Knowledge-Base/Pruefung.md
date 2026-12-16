# Prüfverfahren · S / R, für spätere Freigaben

## Referenz vor Engine

1. Original unverändert und privat speichern. Prüfsumme, Exportfamilie, Seite, Rotation, UserUnit, Seitenrahmen, Instanzpfad, Koordinatenraum und Katalogversion erfassen. Bei 90° zunächst drei nicht kollineare Kontrollpunkte hin und zurück transformieren.
2. Sollgruppen unabhängig von Programmausgaben aus sichtbarer Zeichnung und Vektoren ableiten. Objektpfad und Segmentindex sowie sichtbare Intervalle, gemeinsam genutzte Teile und ausgeschlossene Nachbarn festhalten. Farbreferenz als Kopie: Orange für isolierte Achsenprüfung, kombiniert Hellgrün für Achsen, Pink für Maße und Hellblau für Schraffuren. Nur im Original klicken.
3. Pro Gruppe Mitte, beide Enden, kurze und lange Striche, Markierungen, Rand und Label prüfen. Gegenpunkte auf Nachbarlinie, Ziffer, Füllung, Zwischenraum und Kreuzung. Gleiche Position bei mehreren Zoomstufen und auf gedrehter Seite wiederholen. Keine zusätzlichen Annahmen bei unbekannter Beschriftung.
4. Über den regulären Auswahlpfad je Punkt Rohobjekt, sichtbare Tinte, Kandidaten in Reihenfolge, Zugehörigkeit, gewinnendes Objekt, vollständige Gruppe und gerenderte Auswahl erfassen. Fehler zuerst der Extraktion, Klasse, Gruppierung, Mitgliedschaft, Konkurrenz, Priorität oder Darstellung zuordnen. Kein Umgehen von _hit durch direkten Gruppenaufruf.
5. Positiv nur bei exakter Sollmenge einschließlich Enden und Beschriftung ohne fremde Segmente. Vollständig nur bei allen positiven Punkten und getrennten Gegenproben. Gruppenquote, Klickquote, Fremdtreffer und unentscheidbare Fälle separat mit Nenner ausweisen. Nie eine Gruppe pro Klick zählen.
6. Eingefrorene Fassungen erhalten. Bei Sollkorrekturen zwei Engines jeweils gegen alten und neuen Katalog prüfen. Geometrische Begründung und veränderte Mitglieder beilegen. Nach Anpassung wird ein zurückgehaltener Plan zum Entwicklungsfall. Ganze andere Exportfamilie für Abschluss reservieren.

## Vergleich und Ausgabe unabhängig absichern

Q · compare._Matcher.compare durchläuft im Vergleichsobjekt zuerst optional Maßpaare und geteilte Linien, dann unveränderte Kandidaten, Schraffurausdehnungen, Endstücke, gegebenenfalls Verschiebung, Formänderung und Restmengen. Der gesonderte Schritt für geteilte Linien ist im experimentellen Zweig. Nicht jede Segmentierung ist dadurch generell abgedeckt.

| S · Variation | Erwartung | Pflichtgegenprobe |
|---|---|---|
| Nur Segmentierung, Reihenfolge oder Kodierung | keine erfundene Änderung bei belegter Gleichheit | echte Parallelverschiebung und geänderte Breite erhalten |
| Schraffur aus/an | aus nur eindeutig eigene Tinte entfernen, an echte Änderungen lokalisieren | gleicher Pfad mit geänderter Kontur, Öffnung, Clip und fremdem Kurzstrich |
| Native Kachel gegen Kurven oder Striche | Grenzfläche, Transformation, Takt, Orientierung, Form, Breite, Farbe und Clip abgleichen | nicht lesbare Kachel bleibt ungeklärt, zwei echte Exporte desselben Modells erforderlich |
| Maß aus | nur gesicherte Maßanteile ausschließen | Wand unter gemeinsamer Hilfslinie ändern, beide Richtungen prüfen |
| Experiment an | reine Parallelverschiebung oder versetzte Zahl gleicher Zuordnung möglichst ignorieren | geänderten Wert, eingefügtes oder entfallenes Teilmaß lokalisieren, gleiche Nachbarreihe erhalten |
| Linienende | gemeinsam schwarz, Zuwachs rot, Verlust gelb | Kappen, nahe Fremdkante, echte Kreuzung und deckungsgleiche Änderung im Ergebnis und nach PDF-Neuöffnung prüfen |

Für jede Zeile erst Objektzuordnung und Änderungsintervalle, dann Filterentscheidung, dann gerenderte Ansicht und exportierte Vektoren protokollieren. Bei P11 den Wandanschluss, die identische Senkrechte und die Dämmung getrennt prüfen. P09 als unabhängige horizontale Gegenrichtung. Kein Ausblenden unsicherer Segmente zur Quotenverbesserung.

## Leistung und Freigabe

Drei Kaltstarts je Plattform mit identischen Eingaben, Zoom und Hardwareprotokoll. Zeitmarken für Öffnen, erste Vorschau, Extraktion, Normalisierung, Gruppen, Index, Hintergrundjob und Wartezeit setzen. Klickbeginn, interne Auswahl und erstes tatsächlich gezeichnetes Bild getrennt messen. Warmklicks, Speichermaximum, Zoom zum Zeiger, Pan, Synchronisation, schnellen Blatt- und Dateiwechsel mit ungültig gewordenen Kacheln prüfen. Einzelwerte und Median veröffentlichen. [Kachelkonzept](../docs/vorschau-kachel-cache.md).

Freigabe erfordert reproduzierbare Regressionen, unabhängige Gegenproben, keine verschwundenen echten Änderungen und getrennte Abnahme der drei Ausgabepfade. Ein Quotenziel ersetzt diese Schranken nicht. Windows-Verhalten und Signatur separat nach Auftrag prüfen.
