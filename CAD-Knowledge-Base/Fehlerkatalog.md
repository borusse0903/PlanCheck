# Fehlerkatalog · Schema 1.0

H · Historische Symptome und Prüfaufträge, keine aktuelle Reproduktion. R · Priorität, Prüfmodul, Regelvorschlag und Gegenprobe sind redaktionelle Zuordnungen. P1 zuerst. Unbekannte oder nicht veröffentlichte Werte sind null. Kein historischer Fix erhält den Commit der Rekonstruktion. IDs nicht neu vergeben. Bei späterer Prüfung Sollversion, tatsächliche Ergebnisse und Commit ergänzen und alte Fassung in Git erhalten.

PR01–PR17 sind Einzelpunkte. PR13 und PR14 gehören zu derselben Gruppe. Sammelfälle wie AX05 sind keine Einzelzählung. Der [Datensatz](Fehlerkatalog.json) enthält zusätzliche Nachweisfelder. [Ergebnisse](Historie.md) und [Prüfprotokoll](Pruefung.md) getrennt auswerten.

|ID|Plan / Gruppe|P|Befund|Soll|Gegenprobe|Historischer Status|
|---|---|---:|---|---|---|---|
|AX01|P07 |2|Getrennte offene Hälften ergeben keinen Kopf (Halbkreise)|beide Bögen und Label|zwei gleichseitige Bögen|historisch behoben|
|AX02|P07 |2|Berührende Endstriche verfälschen Längen (Randtakt)|komplette Musterfolge|Störung in der Mitte|historisch behoben|
|KL01|P07 |2|Maßtext gewinnt in freier Lücke (Zeichenlücke)|Achse|direkte Ziffer bleibt Maß|historisch behoben|
|AX03|P04 |1|Zwei Endrauten beinahe deckungsgleich (Endrauten)|getrennte Achsen|eindeutig getrennte Endpunkte|offen|
|AX04|P04 |1|Fremde Achse bei konkurrierender Füllung (Füllobjekt)|zugehörige Achse|direkter Fremdtreffer|offen|
|AX05|P05 |1|Nur vier Striche je Restfall (Kurze Folge)|gesicherte Fortsetzung|kurze unabhängige Linie|offen|
|AX06|P05 |1|Neun versetzte Überlappungen (Phasenkonflikt)|Zuordnung offen|gleicher Takt mit doppelter Tinte|offen|
|AX07|P05 |1|Widersprüchliche Beschriftung (Gegenkopf)|keine erzwungene Verbindung|identische Namen an anderem Ort|offen|
|AX08|P06 |2|Visuelle Referenz ließ Striche aus (Referenzfehler)|vollständige Anschlüsse|fremde Striche|historisch korrigiert|
|AX09|P09 |2|Mittelteil ohne Köpfe (Endstücke)|Achse mit beiden Enden|Unterbrechung ohne Fortsetzung|historisch behoben|
|MA01|P03 |2|Kurzmaße und separate Ticks gefährdet (Parallelreihen)|eine ganze Reihe|Nachbarreihe|offen|
|MA02|P12 |2|Separater Millimeteranteil kann fehlen (Hochstellung)|Maß inklusive Hochzahl|Flächeneinheit|offen|
|TX01|— |2|Hochgestellte Zwei separat (Flächeneinheit)|zusammengehöriger Text|Maßziffer|offen|
|SH01|P08 |1|Je vier Fremdkanten zusätzlich (Rahmen)|nur 9 bzw. 32 Striche|Klick auf Rahmen|offen|
|SH02|P03 |1|Verlauf am offenen Anschluss prüfen (Knick)|durchgehende Schraffur|massive Fuge|offen|
|SH03|P11 |1|Beschnittene Striche am Wandanschluss (Kurzstriche)|nur gesicherte Dämmung ausfiltern|geänderte Wand|offen|
|SH04|P11 |1|Native und gezeichnete Tinte vergleichen (Kodierung)|sichtbar gleiche Tinte|geänderte Teilung|offen|
|VG01|P11 |1|Gemeinsame Kante bei Verlängerung (Enddifferenz)|gemeinsame Strecke schwarz|echter Versatz|offen|
|VG02|P11 |1|Markierung überdeckt unveränderte Kante (Überdeckung)|Kante schwarz und Anschluss rot|echte Kreuzung|offen|
|VG03|P11 |1|Hilfslinie deckt Wandkante (Wandüberlagerung)|Wandänderung sichtbar|reine Maßverschiebung|offen|
|MU01|P12 |2|Gepunktete Vorwand als Einzelteile (Punktfolge)|vollständige Folge|echte Lücke|offen|
|UI01|— |3|Alter Menüeintrag bleibt hervorgehoben (Hover)|nur aktiver Eintrag|Tastaturfokus|offen|
|PR01|P02 G01|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Textüberlagerung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR02|P02 G02|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Textüberlagerung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR03|P02 G03|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Textüberlagerung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR04|P05 G04|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Konkurrenz ungeklärt)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR05|P05 G05|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Konkurrenz ungeklärt)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR06|P05 G06|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Konkurrenz ungeklärt)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR07|P05 G07|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR08|P05 G08|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR09|P05 G09|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR10|P05 G10|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR11|P05 G11|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR12|P05 G12|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR13|P05 G13|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Konkurrenz ungeklärt)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR14|P05 G13|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Konkurrenz ungeklärt)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR15|P05 G14|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR16|P05 G15|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|
|PR17|P05 G16|1|Lokaler Fehlklick trotz erreichbarer Gruppe (Linienüberdeckung)|vollständige Achse|Klick direkt auf Konkurrenz|offen|

## Prüfwerkzeuge · Nachtrag Referenzfreigabe

- Nach Vereinigung zweier Hälften kann der alte Gegenklick den eigenen Körper verbieten. Soll ist ein widerspruchsloser Auftrag. Gegenprobe mit zwei unabhängigen Nachbarachsen. release_check prüft Ausschluss und Rasterkollision.
- Eine äquivalente Endmarke darf als Alternative gelten. Fremde Körper bleiben Fehler. test_release deckt fehlende, alternative, doppelte und fremde Marken sowie zusätzliche Geometrie ab.
- Gerätekoordinaten müssen nach JSON-Rundlauf gleich bleiben. Die erste Gegenprüfung schlug wegen Tupel gegenüber Liste fehl. Der Compiler liefert Listen, die Offline-Prüfung vergleicht den vollständigen Auftrag erneut.

## Phase 4 · reproduzierte Auswahlfälle

Die folgenden synthetischen Nachweise ergänzen das historische Register. Das [Testmodul](../tests/test_axis_trains.py) enthält den jeweiligen Aufbau. Die Verfahren und Grenzen stehen in [Achsenauswahl](Achsenauswahl.md).

| Fall | Ausgangsbefund | Erwartung | Gegenprobe | Nachweis |
|---|---|---|---|---|
| Geteilte Kontur | Kein Einzelpfad schließt den Kopf | Zwei passende Hälften samt Label und Folge auswählen | Gleichseitige Hälften, fehlendes Label | test_split_marker_and_train_are_one_selection, test_incomplete_or_clipped_axis_is_not_extended |
| Einzelstriche | Der Mindestumfang je Pfad verwirft die Folge | Vollständige Strichfolge auch gedreht | Lücke, Clip und widersprechender Kopf | test_conflicting_head_labels und obige Tests |
| Endmarke | Querstrich verdrängt Füllung | Endfüllung und Achse gemeinsam auswählen | Neben dem Ende nur den Querstrich treffen | test_terminal_fill_is_selected_without_crossing_line |
| Maßtext | Objektbox sperrt den Zwischenraum | Durch den freien Zwischenraum die Achse treffen | Ziffer oder zusätzlicher Strich | test_between_digits_keeps_digit_ink, test_second_stroke_blocks_text_gap_override |
| Füllung unter Maßtext | Eine zusätzliche Fläche blockierte im Zwischenstand den Zwischenraum | Einen eindeutigen Strich trotz Flächentreffer erkennen | Ziffer bleibt getrennt | test_gap_in_front_of_background_fill |

## Phase 4.1 · Ergänzende Regressionen

| Fehler | Ist vor der Korrektur | Soll und Gegenprobe | Nachweis |
|---|---|---|---|
| Anschluss mit Knick | Die Auswahl endet vor dem Gegenkopf | Beide Schenkel und zweiter Kopf nur bei durchgehender Geometrie und gleichem Label | test_two_stroke_offset_requires_matching_head_and_contact |
| Transparenter Textrand | Auch der unbemalte Rand einer Zeichenbox sperrt den Träger | Achse am freien Rand, Text am Stamm | test_transparent_text_edge_and_solid_stem |
| Binnenraum | Eine reine Alphaprüfung gab den Ziffernkern im Versuch frei | Kern schützen und die echte Zeichenlücke erhalten | test_between_digits_keeps_digit_ink |
| Wiederholte Suche | Die Vorschau erzeugte für jeden Klick erneut alle obersten PDF-Objekte | Index wiederverwenden, nach Dateiwechsel neu aufbauen | test_spatial_cache_invalidated_after_replacement |

Die ursprünglichen historischen Einträge bleiben unverändert. Die Testfälle stehen in [test_axis_trains.py](../tests/test_axis_trains.py).

### Nachträgliche Aufbereitung und Auswahlkonflikte (4.2)

| Reproduktion | Erwartung und beobachtetes Verhalten | Gegenprobe und Beleg |
|---|---|---|
| Direkter Klick auf den Buchstaben eines Achskopfs | Der ganze Zug ist schon vor der vollständigen Normalisierung bekannt. Zuvor wartete jeder Klick auf diese Arbeit. | Drehung und Folgeauswahl liefern dieselbe Gruppe. Zahlen, Einheiten und Rahmen bleiben im vollständigen Ablauf. Synthetische Tests in test_axis_trains.py. |
| Zwei kurze Textteile im Kopf oder lange Fremdschrift darüber | Gemeinsame Kopfbestandteile dürfen zum Zug gehören. Ein fremder Text bleibt separat. | Beide Varianten als synthetisches PDF geprüft. |
| Ersatz einer Datei bei wiederhergestellter Änderungszeit | Veraltete Gruppen dürfen bei geänderter Statuszeit nicht weiterleben. | Test mit Ersatzdatei und zurückgesetzter Änderungszeit. |
| Gleiche Namen an berührenden Achsen | Einzelne Referenz fordert Zusammenführung, gleichartige Gegenfälle fordern Trennung. | Originale geprüft. Kontaktregel verworfen, Referenzabweichung offen. |
| Innere Marke auf fremdem Achsende | Gewünschte Doppelzuordnung bleibt offen. | Originalgeometrie mit deckungsgleichem Fremdobjekt. |
| Schrift im Achsverlauf | Erwarteter Durchgriff konkurriert mit direkter Schriftwahl oder geschütztem Kern. | Rasterprüfung in drei Auflösungen und direkte Klicks. Prioritätsänderung verworfen. |

### Maßketten – Referenzentwurf

| Fall | Soll und aktueller Befund | Gegenprobe und Beleg |
|---|---|---|
| Geneigte, fragmentierte Maßlinie | Äußere Abschnitte sollen zum Mittelteil gehören. Bei einem Teil der geprüften Reihen fehlen Randstücke. | Parallele Gesamtlinie separat wählen. Originalmessung, Eigentum kleiner Überstände noch offen. |
| Dicht gestaffelte Reihen | Jede Reihe soll unabhängig auswählbar sein. Einzelne Linien bleiben Linienauswahl. | Nachbarreihe sowie freie Beschriftung prüfen. Originalmessung und historische Sichtstellen. |
| Gezeichnete Maßzahlen | Zugehörige Striche auswählen und die Lesart separat prüfen. Auch vollständige Träger sind kein Beleg für richtige Zahlenerkennung. | Kurze Intervalle mit versetzten Zahlen. Abschnittsprüfung und kalibrierte Lesart getrennt protokollieren. |
| Freie Zahlen im selben Suchfenster | Naher numerischer Text kann ein Raumstempel sein. Das geometrische Fenster liefert auch Fremdtexte. | Unabhängige Sichtprüfung erforderlich. Keine pauschale Zuordnung nach Abstand. |

[Messverfahren und Grenzen](Massketten.md)

### Abschnittsprüfung im Offline-Katalog

| Reproduktion | Erwartung und beobachtetes Risiko | Gegenprobe und Beleg |
|---|---|---|
| Drei Projektionen mit jeweils knapp unter der Toleranz liegendem Abstand | Eine transitive Zusammenfassung würde verschiedene Stationen verbinden. Der maximale Clusterdurchmesser bleibt begrenzt. | Äußere Punkte jenseits der Toleranz, synthetisch in test_no_bridge. |
| Zwei Texte im selben Intervall | Nähe allein kann eine fremde Nummer oder Hochzahl zuordnen. Mehrdeutigkeit offen lassen. | Einzelner zentrierter Dezimaltext und verschobener Text in test_collision_displacement_and_outside. Überlagerung im Original belegt. |
| Auffälliger Wert in einer sonst konsistenten Reihe | Der geprüfte Wert darf den eigenen Faktor nicht bestimmen. | Prüfabschnitt wechseln und gleich lange Stützen prüfen, synthetisch in test_independent_scale. |

### Auswahlkonflikte und Prüfgrenzen

| Fall | Soll und beobachtetes Verhalten | Kontrolle |
|---|---|---|
| Markenklick auf Rastermaß | Der Träger liefert eine Maßgruppe, die Marken liefern eine Achse. Bei Mehrdeutigkeit Eigentümer getrennt erhalten. | Arme einzeln anklicken. Originalbefund und synthetischer Test test_ties_do_not_depend_on_paint_order. |
| Durchgehende Linie ohne strukturierte Werte | Volle Länge ist möglich, obwohl alle Messwerte fehlen. | Trägerdeckung und Lesung separat prüfen. Originalbefund. |
| Fehlender Geometrienachweis | Eine unvollständig erfasste Auswahl konnte wie ein erfolgreicher Ausschluss wirken. | Fehlende Evidenz offen halten, beobachtete Überdeckung melden. test_countercheck. |
| Genauigkeit der Anzeige | Eine feste absolute Schwelle markiert auch plausible Rundungen. | Gleiche Zahl mit anderer Stellenzahl prüfen. test_preserve_last_place. |

### Reihenfolge und Referenzkonsolidierung

| Reproduktion | Erwartung | Befund und Kontrolle |
|---|---|---|
| Ziel frisch, dann nach einem benachbarten Schraffurtreffer anklicken | Gleiche Kandidaten für denselben Punkt bei identischer Ansicht | Abweichende Gruppe. Isoliertes Zurücksetzen des Schraffurindex stellt das erste Ergebnis wieder her. Originalfolge privat, synthetische Kontrolle test_order_exposure. |
| Textobjekt statt Maßlinie getroffen | Die Trennung der Träger braucht einen geeigneten Kontrollpunkt | Eine leere Segmentliste kann reinen Text bedeuten. Versetzte Gegenprobe und Nachweis der Eigentümer nötig. test_probe. |
| Zwei Träger in einer Flucht | Zusammengehörigkeit vor dem Ausschluss prüfen | Getrennte Quellobjekte können Abschnitte einer Reihe sein. Das Überschreiten einer Deckungsschwelle allein beweist keine Fehlverbindung. |
| Messung während eines Pakets unterbrochen | Abgeschlossene Ergebnisse bleiben verfügbar | Einzeltransaktion pro Position, Toleranz und Revision. test_interrupted_run. |

## P.1 · Reproduzierbare Performancefälle

| Fall | Soll | Ist am Bezugsstand | Gegenprobe und Beleg |
|---|---|---|---|
| P-Zoom | Scharfe Ansichten ohne lange Wartezeit | Erste Stufe teilweise erheblich langsamer | probe.py zoom und repeat bei gleicher Ansicht. Gemessen, keine Aussage über Monitor-FPS |
| P-Rahmen | Rahmen trotz Sichtbarkeitswechsel erhalten | Wiederholte Streamarbeit auch bei gespeichertem Rahmenmodell | frame_base.py prüft Übersicht und Ausschnitt. Weglassen erzeugt Abweichungen. Wiederverwendung experimentell |
| P-Folge | Nur letzter Layerzustand benötigt Arbeit | Überholte Kopien laufen weiter | Vier schnelle Wechsel, ursprünglicher Zustand wieder sichtbar, mehrere Dateien erzeugt. Laufzeitbefund und Revisionsprüfung |
| P-Pumpe | Navigation während Vorarbeit möglich | Lange Pumpintervalle während Hintergrundaufträgen | isolation.py vergleicht Thread und Prozess bei gleicher Bildprüfung. Mechanismus nicht abschließend zugeordnet |

[Messgrundlage und Abnahme](Performance.md)

## P.2 · Ergänzungen

| Fall | Soll und beobachteter Fehler | Gegenprobe und Stand |
|---|---|---|
| P-Identität | Sichtbarkeit trotz mehrfacher Ebenennamen erhalten. Neuspeichern kann Referenzen ändern. | Temporäres Referenzarray und Prüfung der Zielmenge. Rotation, CropBox, UserUnit, zwei Seiten und Farbmodi in test_performance_workers.py. |
| P-Cache | Fehlende oder beschädigte Variante darf nicht als gültige Datei wieder erscheinen. | Dateigeneration prüfen und Variante neu aufbauen. Manipulierte temporäre Arbeitskopie im automatisierten Test. |
| P-Neustart | Beim Zurücksetzen dürfen keine wartenden Layerzustände stehenbleiben. | Neue Vergleichssitzung während einer Aktualisierung, danach erneut öffnen. Ausfall eines Workers und Folgestart getrennt geprüft. |
| P-RSS | Ein Test mit manueller Ereignisschleife zeigte stark wachsenden Speicher. | Gegenprobe mit Qt DeferredDelete. Der Effekt ging stark zurück. Höherer Gesamtspeicher der Prozesse bleibt offen. |
| P-Kalt | Trotz schneller Wiederholung bleibt die erste Rahmenvorbereitung aufwendig. | Frische Prozesse gegen erneute Variante messen. Offene Abnahmegrenze, siehe Performance.md. |

## P.2.1 · Öffnen und erster Ebenenwechsel

| Fall | Reproduktion und Befund | Soll und Gegenprobe |
|---|---|---|
| Frühe Auswahl | Nach erstem Bild vor fertiger Layerliste klicken. Der erste gestaffelte Entwurf verwarf den Klick. | Auswahl auf dem Original zulassen, veraltete Treffer verwerfen. Frühe Klicktests und verzögerte Inspektion. |
| Zeilenaufbau | Einzelnes Auge wiederholt schalten. P.2 erzeugte die komplette Liste neu. | Aktuellen Gruppenzustand auswerten, nur betroffene Augen ändern. Masterauge, gemischte Zustände und Rückkehr prüfen. |
| Strichadressen | Ein isoliertes S im Kommentar oder in einer Zeichenkette erzeugt einen falschen Bytekandidaten. | Keine direkte Ersetzung bei Abweichung zur Operatorliste. Mehrseitige Rückfallprobe, Inlinebild und vier Drehungen. |
| Geteilte Inhalte | Pfad und Strichoperation auf zwei Teilströme verteilen. Einzelstrompfad greift nicht. | qpdf zusammenführen lassen. Bei mehrdeutiger Folgeseite bleiben beide Originalarrays erhalten. |

## P.3 · Interaktive Vorschau

| Fall | Befund | Gegenprobe |
|---|---|---|
| Dauerbewegung | Wiederholtes Starten der 40-ms-Frist verschiebt das Nachladen. | Aktiven Timer bei Folgeeingabe erhalten, Zoomanker nach vier Viertelschritten prüfen. |
| Zwischenstufe | Weglassen der Zwischenebene änderte Pixel an geglätteten Fensterrändern. | Ursprüngliche Zeichenreihenfolge wiederherstellen und fertige RGBA-Puffer vergleichen. |
| Dokumentgeneration | Eine offene PdfPage kann nach Wechsel veraltet sein. | Generation inklusive Änderungszeiten und Seite kontrollieren, externe Änderung und Seitenwechsel im Test. |
| Letztes Fenster | Zwei Messprozesse endeten nach close ohne weitere Qt-Ereignisse mit Signal 11 und offener nativer Seite. | Nach Ende aktiver Aufträge Seite und Dokument vor Annahme des Schließens explizit freigeben. Bei sofortigem Interpreterende lief eine Seitenfreigabe nachweislich noch im Qt-Pool. Deshalb vor Bibliotheksabbau zusätzlich auf die Pools warten. Beide ursprünglichen Fehlerfälle liefen danach ohne Signal durch. |
| Bildrate | Die erste Messung hatte auf komplexen Zeichnungen zu wenige Bildschirmproben. | Direkte Ausschnittabfrage mit höherer Frequenz und vertauschter Reihenfolge. Keine Umdeutung von Paint-Zählern in Monitorbilder. |

## P.3.1 · Abbruch und Fensterrand

- Reproduktion. Übersicht behalten, Detailcache leeren, dreifach vergrößern und nach 80 ms auf sechsfach wechseln. Ein Abbruch jedes überholten Auftrags änderte in 32 von 50 Fällen den fertigen RGBA-Puffer. Soll ist identische Darstellung.
- Gegenprobe. Gerundete untere Ecken mischen beim Zeichnen noch Hintergrund und vorherige Zoomstufe ein. In zehn separat aufgenommenen Bildpaaren lagen alle Unterschiede innerhalb der beiden unteren 12 × 12 Pixel. Nach Entfernen älterer Zoomstufen in beiden Vergleichsarmen blieben keine Abweichungen. Die Referenzen bleiben unverändert.
- Abhilfe. Sichtbare Kacheln nur beim Rückweg zu einer vollständig deckenden Übersicht verwerfen. Vorladen und verworfene Seitensitzungen gesondert behandeln. Keine harte Thread-Unterbrechung.
- Lasttest der Ebenenanzeige. Ein synthetischer Test griff nach erfolgter Auswahl vor dem Aufbau der Ebenenknöpfe auf einen Knopf zu. Die Ebenenermittlung läuft unabhängig vom ersten Bild. Der Test wartet jetzt vor dem unveränderten Symbolvergleich auf das Steuerelement.

## P.3.2 · Erste Ebenenänderung

Die erste Schaltung kann den vollständigen Rahmenschutz und das erneute Rendern auslösen. Eine bekannte Konfiguration im Bildcache überspringt beides. Für eine belastbare Messung neuen Prozess, vorbereitete Rahmenbasis und vorhandenes Endbild unterscheiden. Eine Vorbereitung muss an die Dateigeneration gebunden bleiben. Eine neue Generation am selben Pfad darf keine ältere Basis verwenden. Bei zwei verschiedenen Dokumenten fehlt ein eindeutiges Vorbereitungsziel. Der reguläre Klick behält Vorrang.

### P.4 · Schraffur am gleichen Strich

Ein Treffer im Inneren einer geschlossenen Fläche belegte die übrigen Striche vor. Damit konnte ein zweiter Klick nahe einer Fuge dieselbe Fläche erben. Auch ein leerer Treffer am Rand konnte den Innenpunkt blockieren. Soll ist die isolierte Ortsprüfung. In umgekehrter Reihenfolge muss jeder einzelne Punkt sein Ergebnis behalten. Der Test test_hatch_miss_does_not_prejudge_another_point belegt zwei räumliche Prüfungen und die Wiederverwendung des identischen Punkts. Die Wahl der fachlich richtigen Gruppe an der Fuge braucht davon unabhängig einen Originalbeleg.

### P.4 · Lebensdauer der Auswahlseite

Vorher musste jede direkte Suche eine Seite neu öffnen. Eine Wiederverwendung ohne Seiten- und Dateigrenze könnte fremde Objekte liefern. test_pick_session_isolates_pages_and_generations vergleicht wiederholte Suchpunkte, gedrehte Folgeseite, Rückkehr und Kopie mit neuer Identität. Eine unmarkierte Datei bleibt nach dem Klick geschlossen. Der Vergleich und der Export erhalten keine lebenden Auswahlseiten.

### P.4.1 – Große Hintergrundfläche erzwingt Vollanalyse

Ein direkt getroffener Strich kann vor mehreren Füllflächen liegen. Eine
pauschale Mehrdeutigkeitsprüfung blockiert dann die frühe Gruppenauswahl.
Die beiden Achsenerkenner verwenden gefüllte Pfade nur als Punkte bis 0,3 mm.
Größere Füllungen auf Seitenebene dürfen daher bei dieser Konkurrenzprüfung
ausgenommen werden. Die normale Trefferreihenfolge bleibt erhalten. Maßgeblich
ist die Größe auf dem Blatt einschließlich UserUnit. Bei einer Änderung der
Endmarkenregeln diese Grenze in der Klickauswahl mitprüfen. Regressionstest
in test_axis_trains.py mit separat markierter Fläche und entferntem Achskopf.

### P.4.2 – Bestätigter Klick wartet auf Hintergrundarbeit

Nach einer erfolgreichen Auswahl Vorbereitung anfordern und dieselbe
Position bei gleicher Toleranz erneut anwählen. Bisher konnte die Anfrage
bis zum Ende eines Analyseabschnitts warten. Soll ist sofortige Bestätigung
ohne erneuten Analyseauftrag. Auch eine laufende identische Markierung darf
keine neue Renderrevision auslösen. Geänderte Toleranz oder Ebenenrevision
müssen die Wiederverwendung verhindern. Synthetischer GUI-Test
test_confirmed_hit_during_preparation und private Klickfolgen bestätigen
das Verhalten. Eine andere Position bleibt ein offener Leistungsfall.

### P.4.3 – Wechsel der Objektgruppe während der Vorbereitung

Bei angeforderter Vorarbeit zuerst ein Maß, anschließend einen Achskopf auf
einer anderen Ebene anklicken. Ein einziger bereits belegter Ebenenindex
führte beim zweiten Klick zur Vollanalyse. Füllungen hinter einem Text
verhinderten außerdem die frühe Textentscheidung. Die Auswahl prüft nun
die neue Ebene. Eine rein numerische Beschriftung benötigt eine Prüfung
aller Maßansprüche einschließlich unzugeordneter Träger. Bei Konkurrenz
bleibt der vollständige Weg erhalten. Im Test mit getrennt markierter
Fläche müssen Buchstabe, Zahl und entfernter Achsstrich dieselbe Gruppe wie
die Vollanalyse liefern. Die Messung an einem zweiten Teil der ersten
Gruppe ist als Gegenprobe erforderlich.

### P.4.3 – Hintergrundauftrag blockiert neue Eingaben

Die Objektiteration und der Aufbau von Primitiven hatten keinen Übergabepunkt
innerhalb der Schleifen. Ein neuer Auftrag kann nun zwischen Blöcken
übernommen werden. test_suspended_extraction_handoff_and_resume erzwingt
eine Pause und prüft die Identität der fortgesetzten Seite. Öffnung,
einzelne native Aufrufe und abschließende Gruppierung können weiterhin
länger blockieren. Eine unvollständige Seite darf nie veröffentlicht werden.

### P.4.4 · Übergabe zwischen Hintergrundvorbereitung und Klick

Bei langen Dokumenten verursachte jeder Teilschritt einen neuen Qt-Auftrag.
Soll ist eine Fortsetzung ohne unnötige Wartezeit mit Vorrang für Eingaben.
test_selection_batch_yields_on_click setzt das Ereignis beim zweiten
Schritt und prüft das Ende des Auftrags. Gegenprobe sind die vollständigen
Durchläufe ohne Eingabe. Beleggrad T für den Kontrollfluss. Die Dauer
einzelner Schritte bleibt offen.

### P.4.4 · Suche nach Strichoperatoren

Eine linke Begrenzungsprüfung an jeder Byteposition kostet auch in
Zahlenfolgen Zeit. Beim Vorziehen der Buchstabensuche dürfen Endungen
längerer Tokens keine Treffer erzeugen. test_stroke_boundaries_ignore_operator_suffixes
prüft solche Endungen neben freien Operatoren. Beleggrad T.

### Farbmarkierungen ohne weiße Kontur

Die frühere weiße Unterzeichnung von 0,18 mm pro Seite entfällt auf Wunsch
auch bei ganzen Ebenen und in allen vier Planfarben. Direkt neben dem
Farbstrich muss die ursprüngliche Umgebung sichtbar bleiben. Kreuzungen
und Ecken bleiben farbig. Die Vorschau benötigt keine zweite Masken-PDF.
Gegenproben in test_both_change_layers_without_white_borders,
test_selection_without_white_contour_at_crossing,
test_layer_highlight_without_contour und
test_changed_line_preserves_adjacent_unchanged_ink.

### Strichstärken im Änderungs-PDF

Die frühere Mindestbreite von 0,30 mm und der zusätzliche Rand von
0,65 mm für entfernte Striche verfälschten die Darstellung. Soll ist die
jeweilige Strichbreite aus Plan A oder B einschließlich der PDF-Haarlinie
mit Breite null.
Bei identischer Lage kann die neue Linie die alte vollständig verdecken.
Beleggrad T durch test_export_preserves_original_vector_widths für alle
vier Planfarben sowie test_coincident_strokes_keep_each_original_width
mit ausgeblendeter neuer Markierung.

### P.4.6 – Erste Vorschau und unzugeordnete Inhalte

* Rahmenbasis mit aktivem Rahmenschutz und einem einzelnen Seitenstrom erzeugen. Bisher las die Vorschau dieselbe Seite zweimal in PDFium ein und bestimmte den Stil jedes Randkandidaten. Soll ist eine eindeutige Strichadresse bei identischer Geometrie. Synthetische Gegenproben mit beschädigter Zuordnung, Clip, Strichelung, zweitem Rahmen, Zeichenketten und Inlinebildern in tests/test_layer_bases.py.
* Nach Ausblenden der nicht zugeordneten Inhalte eine andere echte Ebene schalten. Bisher lief die Entfernung erneut. Erwartet wird dieselbe Ausgabe bei genau einer gespeicherten gefilterten Basis pro Dateigeneration im gemeinsamen Budget. Dateiaustausch und erneutes Aktivieren sind Gegenproben.
* Papierkorb im Zweiplanbetrieb wiederholt aktivieren und zurücknehmen. Früher erzeugte jede Aktion alle Layerzeilen neu. Die betroffene Gruppe muss im selben Widget bleiben. Test test_layer_controls_change_preview_comparison_and_export kontrolliert zusätzlich Widgetidentität, Sperre, Auge, globales Schalten und Wiederherstellung getrennter Zustände.

### P.4.6.1 – Unzugeordnete Inhalte und Vorschau

* Große, klar getrennte OCG-Abschnitte durch eine freie Zeichnung ergänzen und freie Inhalte abschalten. Bisher waren sämtliche Zeichenbefehle Gegenstand der Filterung. Gegenprobe mit einem gemeinsam genutzten Form-XObject, Pfadgrenzen, Clip, Rotation und geteiltem Inhaltsstrom in tests/test_preview_filter.py. Verschachtelte Markierungen, Inlinebilder und durchgehende Text- oder Pfadobjekte müssen den vollständigen Filter verwenden.
* Bei vergrößerter Ansicht eine Ebene wechseln und sofort erneut bedienen. Die scharfe neue Revision darf nie durch eine ältere Sitzung überschrieben werden. Neu wird eine fertig geladene unmarkierte Seite nur für ausstehende Kacheln übernommen. Sitzungswechsel, Dokumentwechsel und Abbruch im Prüflauf beobachten. Bei ausbleibender Kachel folgt die übliche Freigabe über den Inaktivitätstimer.

## P.4.6.2 · Objektaktivität und optionale Inhalte

Ein gefülltes Rechteck in einer OCG mit OFF-Vorgabe laden, Objekt deaktivieren und aktivieren. Für einen echten Sichtbarkeitswechsel müsste die Füllung erscheinen. PDFium 159.0.8149 lässt das Rechteck unsichtbar. Bei ON-Vorgabe erscheint es wieder. Reproduzierbar mit tools/performance/p462/activity.py. Eine Änderung der Objektaktivität ist kein vollständiger OCG-Wechsel.

Gegenprobe mit einer vor dem Abschalten erzeugten Display List. Die Liste zeichnet weiterhin den alten Zustand. Der erneute Seitenaufruf nach dem Umschalten ändert das Bild, die Rückkehr zum Ausgangszustand liefert den vorherigen Hash. Im isolierten OCG-Versuch auf allen geprüften Dokumenten mit aktiven Gruppen reproduziert. Listen an die Sichtbarkeitsrevision binden.

## P.4.7 · Sichtbarkeit im Labor

* Synthetisches gefülltes Rechteck unter OCMD mit zwei OCGs und AllOn. Beide deaktivieren. Soll leer, im getesteten MuPDF-Adapter weiter sichtbar. Gegenprobe mit AnyOn und beiden deaktiviert sowie PDFium und Poppler. Laborbefund, keine generelle Aussage über sämtliche Versionen.
* Rechteck auf anfangs ausgeschalteter gleichnamiger zweiter Ebene. Ersten Zustand aus dem Dokument lesen, sonst unterbleibt das Einschalten. Regression mit CropBox-Versatz, vier Rotationen und zwei UserUnit-Werten. Nach Korrektur des Laboradapters alle erwarteten Kanten im synthetischen Testgitter getroffen.
* Dünne Striche beim Einpassen auf verschiedenen Renderern vergleichen. Eine künstliche Mindestbreite kann die Sichtbarkeit verbessern und zugleich die Breite verfälschen. Keine dauerhafte Anwendung ohne Prüfung der metrischen Wirkung. Der isolierte Kontrastversuch ändert die produktive Darstellung nicht.

## P.4.8 · OCMD und optionale Annotationen

Zwei indirekte Gruppen und eine gemeinsame Fläche unter AllOn. Nur bei zwei aktiven Gruppen darf die Fläche erscheinen. Der native Code von MuPDF 1.26.11 kombiniert für AllOn einen bereits wahren Startwert mit ODER. VE wird dort übergangen. [Quellenstelle](https://github.com/ArtifexSoftware/mupdf/blob/1.26.11/source/pdf/pdf-layer.c#L704-L757). Bestätigt bei erneutem Öffnen mit eindeutigen Namen und per Schaltung. Der private Adapter verwendet für solche Mitgliedschaften PDFium. Eine direkte /OC-Zuordnung an einer Square-Annotation mit eigenem Erscheinungsbild blieb dort bei abgeschalteter Gruppe sichtbar. Poppler blendete sie aus. Deshalb keine pauschale Aussage über korrekte Annotationen. Testmatrix und private Integration bleiben im Wiederherstellungsarchiv.

## P.4.8 · Freier Inhalt am Stromanfang

Ein einzelnes S in einem Kommentar, Namen oder Text darf keinen Strich beweisen. Bei geteilter Syntax und unsicherem Präfix entscheidet der vollständige Parser. Gegenproben in tests/test_document_prefix.py einschließlich Generationswechsel und deterministischem Vergleich der optionalen nativen Scanner.

Der private Versuch entfernt eindeutig ausgeschaltete direkte Gruppenannotationen aus der temporären Anzeigekopie vor dem PDFium-Rückfall. Die beiden Gegenproben bestehen damit. Keine Verallgemeinerung auf komplexe Mitgliedschaften oder auf den unveränderten Export.

## P.4.9 · Falsche Zuordnung von Rahmenstrichen

Objektindex und Position eines PDF-Malbefehls sind nicht austauschbar. Bei unklarer Zuordnung die markierte Interpretation verwenden. Mit tests/test_frame_hint.py, Inhaltsvergleich und einem separaten Bildvergleich nach Einzel- und Sammelschaltung absichern. Siehe [P.4.9](P49.md).

## P.4.10 · Ereignispausen und ausbleibende Schärfe

- Bestätigt durch Messung. Beim vollständigen Neuaufbau großer Ebenenlisten kann der GUI-Thread über 100 ms beschäftigt sein. Die Liste soll bedienbar bleiben und den letzten Zustand enthalten. Gegenprobe mit wechselnder Gruppenzahl, Auswahl, Papierkorb und Reset in test_incremental_layer_rows_reuse_and_reset. Beim Abbau bleiben Ausreißer.
- Symptom auf dem Ausgangsstand reproduziert. Nach wiederholtem Öffnen unter Objektinspektion war das Bild unscharf, ohne offene Jobs und ohne ausstehende Ebenen. Die ursprüngliche Ursache ist ungeklärt. test_idle_canvas_rearms_lost_request_without_duplicate prüft die gezielte Wiederanforderung im Leerlauf und das Unterlassen eines Doppelauftrags.
- Gegenprobe für den optionalen Decoder. Unvollständige Flate-Daten dürfen keine Adressinformation liefern. test_hint_bytes_strict_flate_and_fallback prüft vollständige, abgeschnittene und angehängte Inhalte, Größenlimit und unkomprimierte Daten. Der unabhängige Hash-Vergleich bleibt erforderlich.

## P.4.10.2 · Wiederöffnen und Messgrenze

Beobachtet im Prüfstand. Nach erneutem Öffnen sollte jede sichtbare Seite eine scharfe Darstellung erreichen. Ein Ausfall bei Zyklus 182 trotz leerer Auftragsliste, Ursache offen. Gegenprobe mit 200 erfolgreichen Zyklen. Der separate Übergabefehler im ersten Kandidaten ist mit test_suspended_extraction_handoff_and_resume abgesichert. Siehe [Befund und Messkorrektur](P4102.md).

### P.5 – Vorschau bleibt nach erneutem Laden unscharf
Altfund ohne kausale Reproduktion. Die einmalige Nachprüfung konnte nach
verlorenem Auftrag enden. Begrenzte Nachforderung und Fehleranzeige schützen
diesen Pfad. Kein Nachweis einer allgemeinen Behebung. Siehe [P.5](P5.md).
