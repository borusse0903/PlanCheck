# Maßketten – Bestandsaufnahme und Referenzentwurf 0.1.0

## Belege und Grenzen

Die [Pilotbeschreibung](../docs/massketten-pilot.md) trennt Einzelzahlen, Ketten und mehrfach genutzte Helfer. [Geometrie](../docs/massketten-geometrie.md) und [Vergleich](../docs/massketten-vergleich.md) dokumentieren vorab definierte Sichtstellen, Teiltreffer und Fehlverbindungen. Die Versionen 0.10 und 0.11 belegen diese Entwicklungsrichtung. Der aktuelle Stand enthält diese Pfade. Kein belastbarer Beleg für eine später verlorene vollständige automatische Erkennung oder einen abweichenden verbindlichen Phasenplan. Historische Fundzahlen sind keine aktuellen Sollzahlen.

Eine lineare Kette ist eine zusammenhängende Reihe von Stationen auf einem Träger. Ein Einzelmaß besitzt ein Intervall. Gesamtmaß und benachbarte Teilmaßreihe bleiben auch bei gemeinsamen Endpunkten oder Helfern getrennt. Zur vollständigen Gruppe gehören eindeutig zugehörige Trägerteile, Stationsmarken und Beschriftungen. Gezeichnete Ziffern können mehrere Fragmente und Trägerobjekte umfassen. Nummer und Teilsegment getrennt speichern. Doppelte Markierungen nur nach Einzelnachweis als Alternativen führen. Durchlaufende Helfer dürfen mehrere Eigentümer haben. Ein Klick auf eine eindeutig zugeordnete Komponente soll die Reihe liefern. Bei geteilten Helfern ist die zulässige Kandidatenmenge offen. Keine vorsorgliche Verbindung aller Reihen.

Belegt sind horizontale und geneigte Reihen, kurze Teilmaße, Gesamtmaße, parallele Reihen, abgesetzte Zahlen, hochgestellte Stellen und gezeichnete Schrift. Vertikale Kandidaten erfordern eigene Sichtkontrolle. Höhenkoten und freie Führungslinien nicht ohne Beleg aufnehmen. Kein abgeschlossenes Soll für Bezugs-, Koordinaten-, Winkel-, Radius-, Durchmesser- oder Toleranzbemaßung. Eine leere Fundliste würde keine Abwesenheit beweisen.

## Technische Wege

1. Die Oberfläche in gui/app.py koordiniert Vorschau, Vorladen und Klickauftrag. gui/picking.py liest Ebenen und Anmerkungen, prüft sichtbare PDFium-Treffer, Formtransformationen und Clip und ordnet sie der Seite zu. Direkte Achsbeschriftungen können die Gruppenvorbereitung aufschieben.
2. extract.py liefert Pfade und Texte. normalize.py erzeugt Blattgeometrie. dimensions.py sucht klassische Maßgruppen. dimension_geometry.py bewertet Stationen, Endmarken, Zuordnung und Fragmentanschlüsse. gui/dimension_picking.py behandelt gezeichnete Gruppen. NativeDimensionSelection, NativeDimensionInkSelection und DrawnDimensionSelection unterscheiden Objekt- und Segmentauswahl. Auch ObjectGroupSelection kann zusammenhängende Linien liefern, beweist aber keine Maßsemantik.
3. gui/dimension_values.py verarbeitet beobachtete Zahlen. Die [Kalibrierung](../docs/massketten-massstab.md) prüft unabhängig vom Zielwert mit mehreren Ankern und unterschiedlichen Längen. Punkt, Komma, Einheiten und hochgestellte Stellen erhalten. gui/dimension_ocr.py ist ein gesonderter Pfad. Fehlende Lesart, unzureichende Skala und widersprüchlicher Messwert sind unterschiedliche Befunde. Keine Zahl aus der Sollgeometrie ergänzen. Summen- und Gesamtmaßprüfung sind hier nicht als allgemein verfügbare Funktion bestätigt.
4. gui/backend.py zeichnet die Auswahl. Der experimentelle Vergleich verwendet eigene Optionen und dimension_compare.py. Beschriftungsänderung, Teilmarkierung und Fremdstrich müssen im Vergleich mit Filter an und aus sowie im Export unabhängig geprüft werden. Keine Übertragung von Vorschauprioritäten ohne eigene Gegenproben.

## Reproduzierbare Teilmessung

[Prüfwerkzeuge](../tools/dimension_audit/geometry.py) verarbeiten unabhängige Linienlisten. Das Screening sucht mindestens zwei kurze Querstriche auf einem Träger ab sechs Blattmillimetern, mit Abstand von mindestens 70 Prozent seiner Länge. Textnähe ist ein Zusatzsignal. Gitter, Schraffuren und Symbole können dieselbe Bedingung erfüllen. Kurze isolierte Maße, Füllmarken, Kurven und rasterisierte Inhalte können fehlen.

Für die Tiefenprüfung bilden die Trägerfragmente die vorab festgelegte Arbeitsreferenz. Je Fragment wird die Vereinigung der projizierten Trefferintervalle auf die Fragmentlänge begrenzt. Die Summe gedeckter Längen geteilt durch die Summe der Fragmentlängen ergibt C. Gleiche Trefferintervalle werden innerhalb eines Fragments nur einmal gezählt. Toleranz quer zur Linie 0,035 Einheiten bei normierter Blattbreite 1800. Die Klicktoleranz ist separat 0,6 PDF-Punkte. Maßauswahlen und geometrische Objektgruppen werden einbezogen. Allgemeine Einzellinien gelten nicht als Kettentreffer.

Ein Trägerklick besteht bei C ab 0,999 und höchstens 0,01 Deckung jeder anderen geprüften Reihe desselben Blatts. R-Linie verlangt alle Trägerklicks. S-Linie verlangt zusätzlich höchstens 0,01 Deckung der gesperrten Reihe bei jedem zugehörigen Gegenklick. Ohne Gegenklick ist S-Linie nur formal erfüllt. Unter 35 vorläufigen Reihen bestehen 17 alle Trägerklicks. 330 von 543 Linienklicks bestehen. Alle 110 Sperrprüfungen bestehen. Die 70 Kontextproben enthalten auch legitime Bemaßungen und sind keine Sperrprüfungen.

Die vollständigen Kennzahlen bleiben offen. R verlangt an jedem bestätigten Positivpunkt alle Pflichtteile und keine verbotenen Fremdteile unter Berücksichtigung zulässiger Alternativen. S verlangt zusätzlich sämtliche Gegenproben. Objektvollständigkeit ist der Anteil gedeckter eindeutiger Pflichtteile. Die Fehlverbindungsrate zählt Treffer mit verbotenem Fremdteil unter allen positiven Auswahlversuchen. Numerische Leserate und richtige Abschnittszuordnung sind getrennt gegen unabhängig transkribierte Zahlen zu messen. Ein Status der Engine liefert dafür keine Wahrheit.

## Nächste Freigabestufe

Zuerst die Kandidaten nach Träger, Richtung und Stationsfolge konsolidieren, in zwei unabhängigen Durchgängen mit der Originaldarstellung abgleichen und nicht erfasste Reihen ergänzen. Überstände, Kreuzungen, Folgereihen, Einheiten und versetzte Zahlen einzeln entscheiden. Danach Sollteile und alternative Eigentümer einfrieren und alle Rollen erneut prüfen. Erst dann Produktionsänderungen erwägen. Achsenregression und Filtertests beibehalten. Eine Kandidatenliste am Klickpunkt wäre bei echter Mehrdeutigkeit nachvollziehbar. Wiederholtes Klicken ist weniger sichtbar und kann versehentlich wechseln. Keine Bedienänderung vorgenommen.

## Erweiterte Referenzprüfung

Der Suchkatalog ist ein Arbeitsstand. Seine Größe ist kein Nenner für die Erkennungsquote. Den bisherigen Pilotkatalog separat behalten. Suchläufe anhand von Bemaßungsebenen, kurzen Endstücken und kollinearen Abschnitten ergänzen. Sie finden auch Raster und Schraffur. Ein anderer Suchalgorithmus auf derselben Extraktion ist keine unabhängige Prüfung der PDF-Dekodierung. Originaldarstellung und Stationsfolge zusätzlich prüfen.

Bei einer bestätigten Reihe können zwei kurze Überstände außerhalb des ersten und letzten Stationspunktes liegen. Die Zahl der Trägerteile ist deshalb kein Maß für die Anzahl der Werte. Ein Textfenster kann gleichzeitig mehrteilige Raumnummern, hochgestellte Nachkommastellen und die Beschriftung der nächsten Reihe enthalten. Keine automatische Verkettung. Rohtexte, Boundingbox, Orientierung und abweichende Grundlinie sichern. Die beiden am Original geprüften Beispiele zeigen konsistente Verhältnisse, aber unterschiedliche Auswahltypen. Eine Linienauswahl belegt keine strukturierte Maßauswahl.

[Offline-Werkzeug](../tools/dimension_audit/stations.py) prüft eindimensionale Projektionen. Eingaben in Papiermillimetern, Stationscluster mit begrenztem Durchmesser, Monotonieprüfung, Mitte innerhalb von 15 Prozent der Abschnittslänge. Eine einzelne positive Dezimalzahl ist ein Lesekandidat. Kollisionen, verschobene Werte, Ganzzahlen, Einheiten und hochgestellte Stellen brauchen eigene Belege. Für Abschnitt i wird der Median der Quotienten aus Lesung und Länge aller übrigen lesbaren Abschnitte verwendet. Mindestens drei Stützwerte, Längenspanne über ein Prozent und relative Abweichung aller Quotienten vom Median höchstens 0,5 Prozent sind erforderlich. Keine Mehrheitsbereinigung von Ausreißern. Weder Einheit noch absoluter Maßstab folgen aus dieser internen Konsistenz. Die Wiederverwendung einer Quelle an mehreren Stellen muss vor der Freigabe ausgeschlossen werden.

Vor der Produktionsarbeit müssen insbesondere die Eigentümer durchlaufender Helfer, überlagerte Texte, lokale Maßstäbe und offene Gegenproben entschieden sein. Messungen mit wiederverwendeter Dokumentseite und zwischengespeicherten Abständen sind durch direkte Aufrufe stichprobenartig abzugleichen. Fehlende Segmentaufzeichnung bei einem Auswahltyp darf keine erfolgreiche Ausschlussprüfung begründen.

## Referenzentwurf 0.3.0 und Auswahlkonflikte

[Offline-Regeln](../tools/dimension_audit/evidence.py) und [synthetische Tests](../tools/dimension_audit/test_evidence.py) sind vom Produkt getrennt. Das Nachmessen der Linien schließt jetzt auch Linienauswahlen, Achspfade und Muster ein. Bei Texten, Kurven und fehlenden Pfaden bleibt der geometrische Nachweis begrenzt. Ein größerer Anteil gedeckter Träger kann allein aus erweiterter Auswertung folgen.

| Sichtbarer Treffer | Erwartung im Referenzmodell | Gegenprobe |
|---|---|---|
| Träger, Innenstück oder eindeutig zugeordnete Beschriftung | Gesamte eigene Reihe, einschließlich bestätigter Hochzahl | Parallelreihe, Gesamtmaß und Raumtext bleiben getrennt |
| Schrägmarke, Pfeil oder Stationspunkt | Bei eindeutigem Eigentümer dessen Reihe | Am Kreuzungspunkt beide Treffer und getrennte Klicks auf die Arme prüfen |
| Durchlaufender Helfer | Nur nach Beleg für gemeinsame Nutzung mehrere Eigentümer erlauben | Kein transitiver Zusammenschluss von Reihen |
| Achsstrich oder Kopf | Eigene bestätigte Achse | Maßgruppe auch bei gleicher PDF-Quelle nicht hinzunehmen |
| Gleichwertige sichtbare Treffer | Kandidaten getrennt anbieten, explizite Wahl | Zeichenreihenfolge und vorherige Auswahl dürfen keinen eindeutigen Eigentümer vortäuschen |
| Verdeckter oder unklarer Treffer | Offen lassen | Rasterfarbe allein beweist weder Sichtbarkeit eines bestimmten Objekts noch dessen Zugehörigkeit |

Die Referenz trennt Quellenpfad, Teilsegment, sichtbare Kontur und fachliche Eigentümer. Zuerst sichtbare Kandidaten mit geometrischem Abstand messen. Bei konkurrierenden Treffern innerhalb einer begründeten Toleranz alle tragfähigen Kandidaten erhalten. Für tatsächlich geteilte Elemente ist eine sichtbare Liste nachvollziehbarer als verdecktes Weiterschalten. Keine globale Vorrangregel für Achsen oder Maße. Die Abstandsgrenzen sind Eingaben des Prüfmodells und noch keine kalibrierten Produktparameter.

Ein kurzes rückwärts verlaufendes Endstück innerhalb eines längeren Originalstrichs kann eine zusätzliche falsche Station erzeugen. Das ursprüngliche Intervall separat kontrollieren. Die Anzeigepräzision ergibt sich aus der tatsächlichen Zeichenfolge einschließlich nachgestellter Nullen. Bei Rundung zum nächsten Wert ist höchstens eine halbe Einheit der letzten angezeigten Stelle kompatibel. Dies ist eine Plausibilitätsgrenze, kein Nachweis einer Rundungsregel oder korrekten Bemaßung. Ein verbleibender Widerspruch verlangt unabhängige Kalibrierung. Niemals den Maßstab an einen auffälligen Einzelwert anpassen.

### Entwurf für die nächste Entwicklungsphase

1. Unveränderliche Quellpfade mit Transformation und Clip sichern. Pro Blatt sichtbare Striche und getrennte Textkonturen räumlich indizieren.
2. Kollineare Fragmente nach Richtung, Abstand, Stil und Stationsfolge gruppieren. Überstände, Lücken und Gesamtmaße separat prüfen. Eigentümer von Marken und Helfern als Beziehungen speichern.
3. Rohtext und Konturschrift unabhängig von der Länge lesen. Grundlinie, Orientierung und Hochstellen dokumentieren. Lokale Maßstäbe und Einheiten separat belegen.
4. Alle Treffer am Klickpunkt erheben und die obige Matrix mit unabhängigen Gegenproben bewerten. Analyse pro Dokumentstand wiederverwenden. Bei Blatt- oder Dokumentwechsel Zwischenspeicher auf Gültigkeit prüfen.
5. Vor Freigabe stabile Pflichtklicks und Ausschlüsse einfrieren. Keine neue verbotene Verbindung, kein Verlust bestehender Achsvolltreffer oder erfolgreicher Gegenproben. Laufzeiten getrennt nach Erstaufruf, Wiederholung und Wechsel auswerten. Bis zur unabhängigen Vollständigkeitsprüfung keine globale Maßkettenquote festlegen.

## Konsolidierung vor der Entwicklung

Der aktuelle Entwurf 0.4.0 trennt Gruppentyp, Evidenzstufe und Segmentrolle in drei Feldern. Ein per Bild belegtes Einzelmaß ist noch kein vollständiges Auswahl-Soll. Ein Klick in der Fortsetzung desselben Trägers kann sogar ein positiver Test sein. Als negative Referenz verlangt er eine unabhängig nachgewiesene Trennung, etwa durch eine andere Stationsfolge auf einem versetzten Träger. Bei deckungsgleicher Auswahl zuerst die Quellen und die Rollen kontrollieren.

### Reproduzierter Einfluss der Klickreihenfolge

In isolierten Prüfsitzungen ergaben sich bei 35 Punkten zwei stabile Ergebnisse. Ohne Vorbelegung erschien die frühere Auswahl. Je ein vorangehender Klick aus einer Menge von fünf Auslösern reproduzierte über die reguläre Auswahlfunktion das abweichende Stapelergebnis. Nach Leeren ausschließlich der Schraffurgruppen im Testprozess trat wieder das erste Ergebnis ein. Die Isolation kontrollierte zusätzlich die Musterzuordnungen vor jedem Paar. Der Befund umfasst auch Änderungen der ausgewählten Segmente bei gleichem Rückgabetyp. Die beschleunigte Distanzsuche ist für die Reproduktion nicht erforderlich.

Im Schraffurindex liest die Suche eine vorhandene Zuordnung des getroffenen Strichs vor der lokalen Flächensuche. Ein früherer Treffer kann alle Mitglieder einer Gruppe vorbelegen. Diese Speicherung erklärt den beobachteten Einfluss der Vorgeschichte. Eine andere Reihenfolge kann daher einen anderen Klickzustand erzeugen. Das betrifft auch direkte Serien. Bei gemischter Geometrie keine serienübergreifende Wiederverwendung einer Signatur als alleiniger Nachweis. Das Prüfwerkzeug [checkpoint.py](../tools/dimension_audit/checkpoint.py) trennt Zustandsproben von wiederaufnehmbaren Punktmessungen. Die Revisionskennung muss Dokument, Seite, Software, Optionen und Messmethode identifizieren. Für Reihenfolgetests immer die vollständige Folge in isolierter Sitzung abspielen. Beim Neustart einer zustandsabhängigen Messung den Vorlauf erneut abspielen oder den Vergleich als eingeschränkt kennzeichnen.

### Auswahl und Bedienung

Der Abstand zur sichtbaren Kontur, die Rolle und die Gruppe sind getrennte Informationen. Am Kreuzungspunkt kommen mehrere Eigentümer in Betracht. Seitliche Proben auf dem Markenarm können die Maßgruppe eindeutig belegen. Bei einem eindeutigen Kandidaten sofort auswählen. Bei gleichwertigen Treffern ein kleines Menü am Klickpunkt mit Achse, Maßreihe oder Einzelgeometrie anbieten. Beim Überfahren oder Tastaturwechsel nur die jeweilige Kontur hervorheben. Bestätigen übernimmt genau diese Gruppe. Abbruch stellt die bisherige Auswahl wieder her. Keine Vereinigung der Kandidaten. Merkmale und Abstandsschwellen vor dem Einsatz anhand unabhängiger Fälle prüfen.

### Architektur und Abnahmeziele

1. Unveränderliche Dokumentanalyse mit Quellpfad, Teilindex, Transformation und Clip je Seite aufbauen. Dokumentänderungen, Ebenenwechsel, Einheiten- und Optionswechsel müssen betroffene Einträge invalidieren. Analyse in abbrechbaren Paketen mit Fortschrittsanzeige, getrennt vom UI-Thread. PDFium-Zugriffe serialisieren und keine lebenden Seitenobjekte zwischen Arbeitern teilen.
2. Striche und Flächen räumlich indizieren. Hilfsstriche, Marken und Träger getrennt halten. Winkel, Abstand, Lücke und Stationsfolge vor Zusammenschluss prüfen. Bei großen Schraffuren Kandidaten im lokalen Ausschnitt begrenzen, Flächengrenzen erhalten und Auslöserabhängigkeit testen. Speicherbudget je Dokument mit Verdrängung inaktiver Blätter vorsehen.
3. Klickauflösung auf unveränderlichen Kandidaten. Keine Speicherung eines situativen Gewinners als globale Wahrheit. Beide Klickreihenfolgen, Wiederholungen und Blattwechsel müssen denselben Kandidatenbestand ergeben. Sichtbare Zahlen anschließend unabhängig lesen. Erst nach Stationszuordnung lokale Skala ohne den Prüfwert bestimmen. Abweichungen als mögliche Planfehler erhalten.
4. Vorläufige Ziele für die erste Stufe nach belastbarer Ausgangsmessung sind mindestens 90 Prozent vollständige und sichere Gruppen auf der eingefrorenen Kernreferenz, danach 95 Prozent. Keine bestätigte Fehlverbindung und keine verlorenen Achsvolltreffer oder Gegenprüfungen. Kontrollieren, dass keine Planart wegen schwieriger Fälle entfällt. Zeitziele auf identischer Hardware sind mindestens 30 Prozent geringerer Median der Erstvorbereitung auf den beiden teuersten Blättern, maximal 0,5 Sekunden warmer Median und höchstens bisheriger Prozessspitzenverbrauch. Mindestens fünf unabhängige Kaltstarts und 20 warme Klicks je Blatt. Keine Behauptung, diese Ziele seien bereits erreicht.
