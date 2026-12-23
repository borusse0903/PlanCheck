# PDF Rendering & Performance Engineering

P.1 · Bezugsstand e31200a · [Werkzeuge und Ablauf](../tools/performance/README.md) · [Fehlerfälle](Fehlerkatalog.md)

## Beobachteter Ablauf

* Start und Öffnen — Window erstellt einen Jobs-Pool mit drei Threads. set_file leert Auswahleinträge und Sichtbarkeit, wechselt die Dokumentrevision, startet inspect_plan mit Priorität 1. read_layers prüft auch nicht zugeordnete Inhalte. _has_unassigned_content läuft über markierte Instruktionen und Formulare. page_sizes verwendet PDFium. Der Rückruf setzt die sichtbare Seite und ggf. eine spätere Rahmenkorrektur. Lange Lücken in der Qt-Pumpe wurden bereits während der Inspektion gemessen. Sie beweisen allein keine konkrete GIL-Ursache.
* Anzeige — Canvas lädt zuerst eine Übersicht mit maximal 960 Pixeln langer Kante. Pro Canvas läuft ein Renderauftrag. Kacheln mit 640 Pixeln Kantenlänge und 3 Pixeln Überstand teilen ein Raster. Stufen folgen ceil(2 log2(scale)), maximal 8. Benachbarte Regionen können innerhalb des Pixelbudgets gemeinsam gerendert werden. Der Cache hat ein Zielbudget von 24 MiB pro Canvas mit geschützten Einträgen. is_sharp fragt nach Abdeckung, keinem Monitorbild. PDFium wird innerhalb der Sperre für jeden Aufruf von _render_regions erneut geöffnet. Kopieren und Beschneiden sind innerhalb dieser Arbeit zu profilieren.
* Rad und Hand — wheelEvent zoomt pro Ereignis mit Faktor 1,25 bzw. 0,8. Ziehen bewegt den Mittelpunkt. set_view begrenzt Zoom und Mittelpunkt. invalidate stoppt Vorabruf und setzt den Timer meist auf 40 ms. Ein dichter Strom kann scharfe Neuberechnung hinausschieben. Seitenwechsel setzt Auswahl und Seitenrevision zurück. _sync_view überträgt Mittelpunkt, Zoom und Index ohne Rückkopplung. Zwei Anzeigen teilen Pool und Sperre.
* Layer — _set_layer_previews gruppiert pro Dokument. _refresh_layer_preview kann bei Originalfarben ohne Sonderzustand direkt zur Quelle zurückkehren. Sonst erzeugt jeder Auftrag eine neue Datei. write_layer_preview bearbeitet /D, /ON, /OFF, /AS, gegebenenfalls Highlight, Farbe und nicht zugeordnete Geometrie. Rahmen werden über detach_frames geschützt. source_frames verwendet einen LRU mit acht Schlüsseln nach Pfad, mtime und Größe. Der erste Zugriff analysiert einschließlich versteckter Elemente. Bei erkannten Rahmen folgen grouped_paints, Parsen, Neuschreiben und erneutes Anfügen. Diese Arbeit bleibt bei einem Treffer im Modellcache bestehen. Der Wechsel back misst einen anderen Pfad als ein erneutes Ausblenden.
* Revisionen — Die Prüfung des Ergebnisses schützt vor verspäteter Übergabe. Sie beendet laufende Kopien nicht. Ein schneller Wechsel zurück zur Quelle kann bereits überholte Jobs im Pool belassen. set_document löscht den Kachelcache. Die temporären Pfade erhöhen die Zahl möglicher Schlüssel für die Auswahl.
* Intelligenz — Nach 350 ms prüft _preload_idle_plans die Schärfe und ggf. verzögerte Layerkorrektur. _prepare_plan_selection stößt prepare_selection mit Priorität -1 an. _group_selections liest die Geometrie, _complete_selection normalisiert und baut Fachindizes. Ein Klick kann auf einen laufenden Auftrag warten. _pick_source bereitet Ebenenkennungen vor, _hit prüft Geometrie. Für die Ergebnisübergabe zählen Pfad, Seite und Revision. Markierungen besitzen eine eigene Auswahlrevision. Analyse und PDFium-Zugriffe dürfen keine rekursive Sperre erzeugen.
* Vergleich — build_result erhält zwei Eingaben, Vergleichsfilter und Löschzustände. comparison_input und copy_without bereiten Dokumente auf. Ergebnisvarianten werden erneut aufgebaut. save_result schreibt separat. Vorschau, Treffer, Vergleich und Export brauchen getrennte Kontrollen. closeEvent wartet bei laufender Arbeit deaktiviert auf drained. Ein geplanter Prozessabbruch darf keinen Export unterbrechen.

## Quellen und Grenzen

| Quelle | Nachweis | Konsequenz |
|---|---|---|
| [Okular 25.04.2 document.cpp](https://github.com/KDE/okular/blob/v25.04.2/core/document.cpp#L363), [pageview.cpp](https://github.com/KDE/okular/blob/v25.04.2/part/pageview.cpp#L4746) | TilesManager bereinigt nach Speicherbedarf, Preload erhält eigenen Auftrag und Priorität | Sichtbaren Bereich schützen, überholte Vorabrufe vor Start entfernen |
| [MuPDF 1.25.1 pdfapp.c](https://github.com/ArtifexSoftware/mupdf/blob/1.25.1/platform/x11/pdfapp.c#L974) | Getrennte Listen für Seite und Annotationen werden mit Transformation und Begrenzung abgespielt | Aufbau gegen Wiederverwendung und Speicher abwägen |
| [Poppler 25.03.0](https://deb.debian.org/debian/pool/main/p/poppler/poppler_25.03.0.orig.tar.xz) | poppler/OptionalContent.cc prüft Gruppen, Kombinationen und verschachtelte Sichtbarkeitsausdrücke | Einzelne Bool-Werte reichen für beliebige PDF-Strukturen nicht |
| [PDFium fpdfview.h](https://github.com/chromium/pdfium/blob/main/public/fpdfview.h#L11) | API-Aufrufe erfordern Serialisierung innerhalb eines Prozesses | Pro Prozess eigener Besitzer und keine gemeinsam benutzten Handles |
| [Qt 6.12.1 qthreadpool.cpp](https://github.com/qt/qtbase/blob/v6.12.1/src/corelib/thread/qthreadpool.cpp#L218) | Priorität sortiert wartende Arbeit | Laufende Arbeit braucht eigene Abbruchpunkte |

Die Quellen belegen einzelne Mechanismen. Keine Aussage über proprietäre Viewer. Im Messarchiv stehen Quellenfingerabdrücke. MuPDF und PyMuPDF erfordern Prüfung der AGPL oder eine geeignete kommerzielle Lizenz. Für Poppler und Okular GPL-Bedingungen prüfen. PDFium ist BSD-lizenziert mit weiteren Drittanbieterhinweisen. Für Qt und PySide6 Modul- und Vertriebsbedingungen einschließlich LGPL bzw. kommerzieller Lizenz prüfen. Keine Übernahme von Fremdcode oder Freigabe zur Distribution.

## Entscheidung und Abnahmeregeln

1. Python, Qt und PDFium zunächst behalten. Je Quelle und Dokumentgeneration einmal eine geschützte Basis aufbauen. Gruppen nach dem Speichern über eine validierte Identitätsabbildung verfolgen. Namensgleichheit genügt nicht. Basis pro Quellrevision isolieren und nach letztem Verbraucher freigeben. Änderungen an Farbe, Highlights, nicht zugeordneten Inhalten und Layern müssen im abgeleiteten Schlüssel stehen. Bei fehlender Gleichwertigkeit auf den geprüften bisherigen Pfad zurückfallen.
2. Pro Anzeige nur den neuesten gewünschten Zustand vormerken. Identische laufende Berechnungen zusammenführen. Anzeige und Trefferindex atomar zur selben Generation wechseln. Bis zur Freigabe sichtbaren Zustand kennzeichnen und veraltete Treffer ausschließen. Hintergrundarbeit begrenzen, Export separat absichern.
3. Schwere Vorarbeit in einen langlebigen Prozess mit eigener PDF-Bibliothek verlagern, falls Start- und Speicherkosten tragbar sind. Nur IDs und begrenzte Bilddaten übertragen. Absturz, ungültige Antworten, Abbruch, Schließen und Ressourcenfreigabe testen. Keine unkontrollierte Parallelisierung.
4. Danach die sichtbaren Kacheln priorisieren. Während Gesten vorhandene Pixel verschieben, neue Anforderungen bündeln und nur bei freiem Budget vorladen. Cache nach tatsächlichen Bytes über alle Ansichten begrenzen. Vorberechnete Listen sind ein Experiment. Portierung in C++ oder Rust erst bei lokalisiertem Restaufwand. GPU-Pfade erst nach einem Windows-Profil von Komposition und Upload. Eine zweite Engine erhöht Testaufwand, Speicherbedarf und Risiken bei Text, Farbe und Layern.
5. Prozessorzeit, Wartezeit, Pumplücke, Paint und sichtbare Ausgabe getrennt erfassen. Frische Prozesse, wiederholte Ansichten und dauerhaftes Wechseln getrennt testen. Windows-Zielwerte sind erste Eingabereaktion P95 unter 50 ms, bei 60 Hz 16,7 ms Bildbudget, bedienbare Erstansicht möglichst unter einer Sekunde und Layerwechsel möglichst unter zwei Sekunden. Für P95 mindestens 20 unabhängige Aktionen je Szenario, vorzugsweise mehr. Kalte Ausreißer gesondert berichten. Keine Behauptung über FPS aus Qt-Paint-Zählern.
6. Freigabe erst nach identischen Sichtbarkeiten, korrekten Rahmen, Kachelrändern, unveränderten Auswahl- und Gegenproben, Vergleich mit Filter an und aus sowie Export. Referenzen unverändert halten. Alle unterstützten Plattformen, Geräteklassen, Zoomstufen, Rotation, UserUnit, Formulare und überlappende Layer einbeziehen. Speicher nach wiederholtem Schließen auf anhaltenden Anstieg prüfen.

Offen bleiben insbesondere GIL-Anteil, Fragmentierung, GPU-Verhalten, Rendering komplexer Druckzustände und Windows-Latenz. Die Messdaten liegen getrennt vom öffentlichen Repository.

## Experimentelle Entscheidung

Der Versuch mit einer gespeicherten Rahmenbasis bewahrte in den geprüften Paaren die Pixel in beiden Ausschnitten. Einfaches Auslassen des Rahmenschutzes verursachte Unterschiede. Ein eingefrorenes Basismodell allein erspart das Neuschreiben der Inhaltsströme nicht. Die Vorbereitung pro Generation muss daher auch das geschützte Dokument umfassen.

Der isolierte Prozess hielt die Steuerung in den Stichproben besser erreichbar als ein Hintergrundthread. Eine ähnliche oder sogar längere Gesamtdauer ist möglich. Der Test umfasst noch keine produktive Bildübertragung, Referenzen auf laufende Auswahlen oder Fehlerwiederherstellung. Schnelle Reaktion und schnelle Fertigstellung sind getrennte Abnahmekriterien.

P.2 zuerst auf Reaktionsfähigkeit, zusammengefasste Layeraufträge und Rahmenbasis begrenzen. Danach Navigation, Indexlebensdauer, Sonderzustände und plattformübergreifende Lasttests. Die Versuchsergebnisse begründen weder einen Enginewechsel noch eine Produktfreigabe.

## P.2 · Implementierung und Grenzen

Stand 94204ca auf Basis von 2e5727d. Der bisherige Ablauf weiter oben beschreibt P.1. Die folgenden Änderungen gelten für die GUI. Die geometrischen Regeln und die Vergleichs- und Exportpfade bleiben bestehen.

* [Process Lane](../src/plancheck/gui/process_lane.py) führt je Fenster zwei serielle Auftragsfolgen. Der Dokumentprozess prüft Ebenen und erzeugt abgeleitete Dateien. Der Auswahlprozess hält den geometrischen Index und bearbeitet Klicks. Die beiden Python-Interpreter starten erst bei Bedarf. Qt wartet über den vorhandenen Threadpool. Anzeige und Kachelberechnung bleiben im bisherigen Prozess. Die Auswahl übergibt nur Ergebnisse, keine PDFium-Handles. Vergleich und Export teilen die Abbruchlogik der Vorschau nicht.
* [Worker](../src/plancheck/gui/worker.py) startet als eigenes Python-Modul ohne Hauptfenster. JSON beschreibt die festen Operationen. Die Binärantwort kommt ausschließlich aus der privaten Pipe des selbst gestarteten Interpreters. Diese Schnittstelle niemals für fremde Daten öffnen. Für Windows setzt der Start ein zugängliches Python-Laufzeitsystem mit installiertem Paket voraus. Kein Anspruch auf Kompatibilität mit beliebigen eingefrorenen EXE-Dateien. Die mitgelieferte Laufzeit und Dateisperren nativ testen.
* [Fenster](../src/plancheck/gui/app.py) priorisiert das Öffnen und explizite Klicks vor wartender Vorarbeit. Je Auftragstyp und Ansicht bleibt höchstens ein wartender Eintrag. Neue Änderungen verdrängen überholte Warteaufträge. Vor dem Schreiben gibt es 55 ms zum Zusammenfassen. Laufende Bibliotheksaufrufe können weiterlaufen. Die Revision verhindert die Übernahme eines alten Ergebnisses. Bei Ersatz eines Dokuments oder Schließen können betroffene Prozesse beendet werden. Nach einem Ausfall startet der nächste Auftrag den Worker neu. Es gibt keinen automatischen Wiederholungsversuch der fehlgeschlagenen Benutzeraktion.
* [Rahmenbasis](../src/plancheck/gui/frame_base.py) hält bis zu zwei vorbereitete Dokumente mit insgesamt bis zu 64 MiB serialisierten Daten. Ein privates Referenzarray verbindet ursprüngliche OCG-Identitäten auch nach Neunummerierung mit den entsprechenden indirekten Objekten. Der Eintrag wird vor der Ausgabe entfernt. Doppelte Namen sind zulässig. Mehrdeutige Referenzen, Kollision des privaten Schlüssels und Budgetüberschreitung führen zum ursprünglichen Pfad. Das Budget begrenzt weder temporäre Spitzen noch den gesamten Prozess.
* Schlüssel umfassen aufgelösten Pfad, Gerät, Inode, Dateigröße und Zeitstempel. Sie ersetzen keinen Inhaltsvergleich bei absichtlich identischen Metadaten. Sichtbarkeit, Hervorhebung, Modus und Rahmenschutz bestimmen die Variante. Die gespeicherte Übersicht ist seitenspezifisch. Es gibt vier Varianten pro Fenster und eine Originalübersicht je Ansicht. Die Bereinigung verworfener Dateien erfolgt nach Entleerung der Aufträge unter Schutz aktuell sichtbarer Pfade. Bei neuem Vergleich werden beide Prozesse zurückgesetzt.
* Während einer Aktualisierung bleibt die bisherige Ansicht navigierbar. Neue Objektauswahl in dieser Ansicht wartet auf eine erneute Benutzeraktion nach Abschluss. Verspätete Treffer werden über Dokument-, Seiten-, Layer- und Klickrevision ausgeschlossen. Vorschau, Ausschluss und Entfernung behalten ihre getrennte Bedeutung.

### Prüfentscheidung

[Messverfahren](../tools/performance/README.md) und [synthetische Gegenproben](../tests/test_performance_workers.py). Das private Protokoll enthält vollständige RGBA-Vergleiche der Übersicht und mehrerer Ausschnitte. Rohe RGB888-Puffer können Zeilenfüllbytes enthalten und sind ungeeignet für direkte Prüfsummen. Eine selbst gepumpte Qt-Schleife muss DeferredDelete bedienen, sonst bleibt Speicher für abgelöste Widgets künstlich gebunden.

Der Rückweg und der erneute Aufruf einer gültigen Variante werden deutlich schneller. Der erste komplexe Rahmenaufbau bleibt teuer. Auch Öffnungszeit und summierter Prozessspeicher sind Prüfgrenzen. Nur als Entwicklungsstand weiterverwenden. Vor einer Produktfreigabe Erstaufbau, Speicherspitzen, Last unter zwei Dokumenten, P95 der tatsächlichen Bedienung und Windows-Laufzeit erneut prüfen. Keine Vorwegnahme weiterer Phasen.

## P.2.1 – Dokument und Layer erstmals anzeigen

### Zweck und fachliche Grenzen

Der Rahmen mit Falzmarken soll auch dann genau einmal als Vektorgrafik sichtbar bleiben, wenn eine Kante einer abgeschalteten Ebene zugeordnet ist. Ein reines Umschalten der OCG-Sichtbarkeit schützt diese Kante nicht. Ein zusätzliches Overlay ohne Entfernen des vorhandenen Strichs riskiert doppelte Linien. Deshalb erzeugt PlanCheck weiter eine abgeleitete PDF-Grundlage mit den erkannten Rahmenstrichen außerhalb von Ebenen und Clips. Sichtbarkeit, Hervorhebung und Farbmodus folgen darauf. Die Originaldatei bleibt unverändert.

P.2 analysierte dafür alle Seiten inklusive Text, Bildern und Forminstanzen, ermittelte die Randobjekte, markierte Zeichenoperationen und schrieb die Ströme wiederholt. Bei leerer Menge von Vergleichsarten führt grouped_paints schon in P.2 keine Normalisierung aus. Diese darf in der Zeitbilanz nicht als Einsparung erscheinen. Vergleiche, Export und die reguläre CAD-Analyse behalten ihre eigene Objektanalyse.

### Öffnung, Arbeitsteilung und Speicher

* In der normalen Originalansicht ermittelt ein Qt-Auftrag die Abmessungen. Die erste Seite und Navigation warten nicht auf die vollständige Ebenenliste. Im Dokumentprozess prüft qpdf separat markierte Inhalte, Formverweise, Schattierungen, Bilder, Pfad- und Textoperationen. Nur diese Operatoren werden für die Zuordnungsprüfung materialisiert. Die vollständige Bearbeitung verwendet weiterhin alle Operatoren.
* Seitenwechsel und Zoom bleiben bei übereinstimmender Dateigeneration und gleichen Maßen erhalten. Frühere Aufträge verlieren bei Wechsel ihre Gültigkeit. Ein expliziter Klick kann bereits auf der unmarkierten Originalansicht analysiert werden. Automatische Analyse wartet auf vollständige Daten und scharfe sichtbare Ansichten. Der bisherige Reparaturpfad für anfänglich verborgene Rahmen bleibt erhalten.
* Einzelne Sichtbarkeitswechsel aktualisieren das Hauptauge und die betroffenen Gruppen. Bei anderer Dokumentzusammensetzung oder Auswahlmarkierung wird die Liste neu erstellt. Der Sollzustand wird beim Klick gelesen. Eine beim Bau der Zeile gespeicherte Aktion wäre nach dem ersten Wechsel veraltet.
* Keine spekulative Rahmenanalyse bei jeder Öffnung. Ein belegter Dokumentprozess würde die nächste Inspektion verzögern. Die erste Anforderung baut die gemeinsame Grundlage auf. Zwei Basen mit insgesamt höchstens 64 MiB und vier Varianten bilden weiterhin lokale Grenzen. Diese sind keine Obergrenze für den gesamten Prozessbaum. Ein Zurücksetzen beendet beide Worker. RAM-Klassen von 8, 16 und 32 GB sind ohne native Lastreihen keine belastbare Grundlage für neue Grenzwerte.

### Rahmenpfad der Vorschau

1. preview_frames behält die PDFium-Objektadressen bei. Die bestehende Entscheidung _solid_stroke berücksichtigt nur direkte Strichpfade ohne Clip oder Füllung. Reine Innenobjekte können weder die maximal 15 Prozent eingerückte Rahmenseite noch eine anschließende Falzmarke bilden. Die Vorauswahl erweitert den Rand um drei geometrische Toleranzen für die Kantenverbindung. Seiteneinheit, unrotierte Grenzen und Sichtbarkeit aller Ebenen bleiben maßgeblich. Bei Lesefehlern greift source_frames.
2. detect_frame prüft unverändert die zusammenhängenden Seiten, Mehrdeutigkeiten, Außenränder und Markierungen. Eine Gebäudelinie wird nicht allein durch die Lage am Rand als Rahmen eingestuft. Verschachtelte Formobjekte bleiben wie bisher außerhalb der direkten Rahmenkandidaten. Eine vollständige Erkennung von ausschließlich in Formen gezeichneten Rahmen ist offen.
3. preview_strokes prüft die möglichen Bytes für S und s gegen Zahl, Reihenfolge und leere Operanden der von qpdf gelesenen Strichbefehle. Auch scheinbare Treffer in Zeichenketten oder Kommentaren führen zur Ablehnung. qpdf verbindet bei Bedarf Teilströme. PDFium liest eine intern markierte Kopie. Adresse, Objekttyp, Grenzen und eindeutige Markierung müssen passen. Erst nach Erfolg für alle Seiten wird jede bestätigte Strichoperation durch n ersetzt und der Rahmen einmal angefügt. Die temporären Markierungen gelangen nicht in die Ansicht.
4. Bei Unsicherheit bleibt der allgemeine Weg über grouped_paints. Auch hier reicht ein gemeinsamer Schreibvorgang für entfernte Operationen und neuen Rahmen. Die Zuordnung von OCG-Referenzen nach dem Speichern erfolgt weiterhin über FrameBases. Eine Kollision oder ein fehlerhafter Bezug aktiviert die ursprüngliche Vorschauerzeugung.

### Alternativen und Prüfgrenzen

PDFium bleibt die Rendering-Grundlage. Eine frei umschaltbare OCG-Konfiguration mit garantierter Rahmenerhaltung steht über die verwendete Schnittstelle nicht bereit. Verbleibende Seiteninstanzen oder Display Lists müssten bei Sichtbarkeitsänderung, Wechsel und Auswahl konsistent invalidiert werden. MuPDF und Poppler sind externe Messreferenzen. Für eine Einbettung wären Lizenzprüfung, zusätzliche Windows-Binärdateien und neue Farb-, Clip- und Geometrietests erforderlich. Es wurde keine weitere Engine integriert.

Die Windows-Diagnose ist in [tools/performance](../tools/performance/README.md) beschrieben. Unicode-Pfade, temporäre Dateien, Prozessabbruch und Neustart lassen sich unter Linux funktional prüfen. Windows-Sperren, eingebettetes Python und native Eingabelatenz bleiben offen. Vor der Weiterarbeit sind die Zeit bis zur ersten Übersicht, Aufbereitung im Dokumentprozess und Zeit bis zur scharfen Ansicht getrennt zu vergleichen. P.3 betrifft die sichtbare Navigation, P.4 die Auswahl, P.5 die verbleibende Layerarbeit, P.6 das Gesamtbudget und P.7 die Plattformabnahme.

### Messentscheidung für ab14a19

Zehn Dokumente, frisches Fenster pro Dokument und Stand, Reihenfolge paarweise gewechselt, Qt offscreen unter Linux. Betriebssystemcache nicht geleert. Automatische CAD-Vorbereitung in dieser Vergleichsreihe abgeschaltet. Keine gleichzeitig laufenden Fachtests. Der Median über die Dokumente ist keine Garantie für einen bestimmten Arbeitsplatz.

| Messgröße | P.2 | P.2.1 |
|---|---:|---:|
| Erstes verfügbares Bild, Median | 1,852 s | 0,459 s |
| Scharfe Ansicht und fertige Layerliste, Median | 1,852 s | 0,833 s |
| Erster Wechsel, Median | 8,655 s | 3,101 s |
| Erster Wechsel, Maximum | 111,91 s | 19,69 s |
| Erneute Variante, Median | 65,4 ms | 12,5 ms |
| Größte gemessene Prozessbaum-PSS | 2.528 MiB | 984 MiB |
| Summe der abgetasteten CPU-Zeiten | 327,65 s | 89,29 s |

Acht erste Bilder unter einer Sekunde, vier erste Wechsel unter zwei Sekunden. Der erneute Wechsel lag stets unter 27 ms. Die größte Schleifenlücke stieg bei zwei Dokumenten, das Maximum der ganzen Reihe sank von 119 auf 109 ms. Die synthetische Zustellmessung mit zwei Dokumenten ergab bei 323 Ereignissen rund 26 ms im 95. Perzentil. Sie endet am Qt-Ereignisfilter. Sichtbare Reaktion und reale Hardwareeingaben bleiben separat zu prüfen.

Die 232 RGBA-Paare und 19 Wiederholungsprüfungen zeigten keine Abweichung. Achsen-, Gegen- und Maßproben blieben gegenüber den gesicherten Katalogen unverändert. Der Belastungslauf umfasste 100 Dokumentwechsel und 512 Layeraktionen. Nach dem Zurücksetzen verblieben keine Kindprozesse oder temporären Vorschau-PDFs. Die größten verbleibenden Kosten sind die Prüfung dichter Strichfolgen, die Entfernung unzugeordneter Inhalte und die erste Rasterisierung. Freigabe ausschließlich zur Weiterentwicklung. Keine Produktfreigabe.

## P.3 · Navigation und Bildaufbau

### Entscheidung und Ablauf

Stand 1f46d42 öffnete für jeden Ausschnitt das Dokument neu. Die 40-ms-Frist begann bei jeder Ansichtsänderung erneut. Damit konnte eine Folge schneller Eingaben das Nachladen bis zum Stillstand vertagen. P.3 zeichnet den vorhandenen Bestand sofort und bündelt sichtbare Anforderungen ab der ersten Änderung für 16 ms. Dieser Timer ist kein Nachweis von 60 Bildern pro Sekunde.

1. Canvas aktualisiert Zentrum, Seite und Zoom. Mausradbruchteile ändern den Faktor exponentiell um die Zeigerposition. Ein voller Schritt entspricht wie bisher dem Faktor 1,25. Synchronisierung überträgt die Ansicht ohne Rückkopplung.
2. Die bestehende Übersicht, die benachbarte Auflösungsstufe und exakte Kacheln werden in dieser Reihenfolge gezeichnet. Der Versuch, bei vollständiger Abdeckung die mittlere Ebene wegzulassen, veränderte an geglätteten Kanten einzelne Pixel. Die ursprüngliche Reihenfolge bleibt erhalten.
3. Pro Ansicht bleibt ein Auftrag aktiv. Bis zu sechs Kacheln werden innerhalb des Pixelbudgets zusammengefasst. Das Raster mit 640 Pixel Kantenlänge, drei Pixel Überzeichnung und 24 MiB Cache je Ansicht bleibt erhalten. Nach Ruhe werden bis zu zwei fehlende Nachbarn mit Vorrang für die Bewegungsrichtung angefordert. Neue Eingaben setzen ein Abbruchsignal für noch nicht gestartete Vorarbeit. Eine bereits laufende native Rasterisierung kann weiterhin blockieren.
4. Eine TileSession hält höchstens eine unmarkierte PDFium-Seite je Ansicht unter der bestehenden PDFium-Sperre. Für Dateien bis 32 MiB wird eine private Kopie nach Generation und Seite verwendet. Die Grenze betrifft Eingabebytes und begrenzt nicht die Größe des nativen Modells. Bei Markierungen und größeren Dateien bleibt der allgemeine Weg aktiv. Das vermeidet die Wiederverwendung einer durch Markierung veränderten Seite und dauerhafte Windows-Dateihandles.
5. Native BGR-Bilder werden vor Freigabe des PDFium-Puffers in ein eigenes Qt-Bild kopiert. Für Graustufen, Markierungen und sonstige Pixelformate bleibt die ursprüngliche Konvertierung verfügbar. Dokumentrevision, Seite, Farbe und Auswahl bestimmen die Bildschlüssel. Die Dateiprüfung beim Rendern ersetzt kein erneutes Öffnen extern veränderter Dateien.
6. Wechsel und 30 Sekunden ohne neue Renderaufträge geben die Sitzung frei. Beim Schließen beendet das Fenster die Timer, wartet auf laufende Arbeit und schließt native Seiten vor Dokumenten. Ein Testprogramm muss bei zunächst abgelehntem Schließen weiterhin Qt-Ereignisse einschließlich DeferredDelete verarbeiten.

### Ergebnisse und Einordnung

Zehn Zeichnungen, seriell mit wechselndem Startstand unter Linux. Vergleich der isolierten Zeichenfläche von 1f46d42 mit 0336c32. Der spätere Stand 1d949b7 korrigiert die Freigabe und die Behandlung einer abgelösten Sitzung. Median bis zur Kachelbereitschaft nach erstem Zoom 373 auf 157 ms, nach Verschieben 199 auf 34 ms, beim nächsten Detailzoom 310 auf 89 ms. Der langsamste Zoom dauerte noch 5,22 s. Die aufsummierte Prozess-CPU während der gemessenen Aktionen fiel von rund 44 auf 30,5 s. Das Ergebnis gilt nicht für die ganze Anwendung mit CAD-Analyse.

Die Bildabfrage auf Xvfb lieferte je nach Abtastrate stark unterschiedliche Werte. Im ersten Versuch sank der Median der beobachteten Änderungen von 53 auf 50,75 pro Sekunde. Eine schnellere Gegenprobe auf drei dichten Zeichnungen zeigte 58 bis 62 Änderungen pro Sekunde. Keine durchgehende 60-Hz-Zusage. Erstes Paint, erste beobachtete Änderung und vollständige Kachelverfügbarkeit sind getrennte Messgrößen. Vergleichsviewer hatten unterschiedliche Startzustände und Zoomfaktoren.

70 Endansichten, 112 zusätzliche Wiederholungsbilder und 190 Ebenenraster waren identisch. Achsen-, Gegen- und Maßproben unverändert. Die vollständige Matrix aus Eingabegeräten, Skalierungsfaktoren, Markierungen und synchronisierten Ergebnisansichten ist offen. Die Windows-Diagnose steht in [tools/performance](../tools/performance/README.md).

Keine zweite Engine, neue Display List, GPU-Pflicht oder zusätzlicher Rendererprozess. Eine Prozessaufteilung erfordert einen Vergleich von Übertragung, Speicher und Zeit bis zum ersten scharfen Ausschnitt. Priorität hat die verbleibende Latenz bei dichter Geometrie. Auswahlkosten, Layer-Neuerzeugung, übergreifende Budgets und Windows-Abnahme bleiben für P.4 bis P.7 getrennt.

## P.3.1 · Unterbrechbare Kacheln und Rückkehr zur Übersicht

Stand 7518491. Für unmarkierte Kacheln einer aktiven Seitensitzung prüft die progressive PDFium-Ausgabe kooperativ, ob der Auftrag noch benötigt wird. Die Sperre gilt bis zum Schließen der progressiven Ausgabe. Der Abbruch gibt die Bitmap frei, die Seite kann weiterverwendet werden. PDFium bestimmt die Unterbrechungspunkte. Die normale Übersicht, markierte Ausgaben und Seiten ohne Sitzung behalten den bisherigen Pfad. Siehe auch [Fehlerkatalog](Fehlerkatalog.md) und [Tests](Tests.md).

Zehn Zeichnungen unter Linux, je fünf Wiederholungen mit vorhandener Übersicht, neuem Detailcache und zweiter Eingabe nach 80 ms. Bei Rückkehr von dreifacher auf 75 Prozent sank die Zeit bis zur Ruhe im Median von 45,7 auf 4,0 ms. Der Renderer war bei 31 von 50 Rückwegen noch unterbrechbar. Das Bild konnte schon früher sichtbar sein. Beim Wechsel von dreifach auf sechsfach stieg der Median von 114,4 auf 125,4 ms. Alle 100 Endbilder stimmten mit P.3 überein, ebenso 70 Standardansichten und 35 zusätzliche DPI-Simulationen auf einem Blatt.

Die isolierte Standardreihe ergab 183 ms für den ersten Zoom und 24 ms für Verschieben im Median. Der langsamste Zoom dauerte 4,48 s, die erste vollständige Darstellung bis zu 10,43 s. Kein Beleg für durchgängig gleichmäßigere Bewegungen. Die getrennte Messung der geschützten Ebenenbasis zeigte im aufwendigsten Fall 16,53 s beim ersten Aufbau und 33 ms bei Wiederverwendung. 8,21 s entfielen auf die Rahmenermittlung und 7,40 s auf die Umschreibung. Eine vorbereitete Basis im Leerlauf ist vor einer Integration auf Konkurrenz zur Navigation, Dokumentgültigkeit und Speicherverbrauch zu prüfen.

10.000 synchronisierte Navigationseingaben, 470 Maßproben und die Achsentabellen ohne fachliche Abweichungen. Zwei vorherige Schließfehler nicht reproduzierbar. Eingeschränkte Freigabe zur Weiterentwicklung. Die Praxisabnahme unter Windows, eine vollständige Bildqualitätsmessung während der Bewegung und Varianten mit alternativen Renderern stehen aus. Keine Produktfreigabe.

## P.3.2 · Geschützte Ebenenbasis

Die visuelle Ebene verwendet eine temporäre PDF-Kopie. Ein bloßes Schalten der OCG-Sichtbarkeit könnte auch Rahmenbestandteile ausblenden. Die Vorschau trennt deshalb erkannte Rahmenstriche aus ihrem bisherigen Zusammenhang und stellt sie geschützt wieder her. Export und Vergleich behalten ihre eigenen Pfade.

Die Vorauswahl verwendet die öffentlichen PDFium-Funktionen für Objekttyp, Grenzen und Zeichenmodus. Python-Objekte entstehen erst für verbleibende Kandidaten. Adressen bleiben die ungefilterten Wurzelindizes. Unbekannte Zustände gehen in die bestehende umfassende Prüfung. Die für die Adressprüfung markierte Kopie wird nur im Speicher ohne zusätzliche Streamkompression geschrieben. Bei sehr großen Inhaltsströmen kann dies vorübergehend mehr Speicher benötigen. Die ausgelieferte Vorschau durchläuft weiterhin die normale Speicherung.

FrameBases.prepare teilt sich Generation, Validierung und Speicherlimit mit FrameBases.write. Nach 600 ms Aufenthalt über der Layerliste kann der Dokumentworker den Aufbau beginnen. Voraussetzung sind eine einzige eindeutige Dateigeneration, eine scharfe Ansicht und freie Dokument- und Analyseverarbeitung. Bereits aktive Analyse hat Vorrang. Navigation und erste Anzeige warten nicht auf diesen Auftrag. Sobald ein Aufbau läuft, kann die nächste Änderung ihn nutzen. Die Auswahlvorbereitung wartet während dieser Arbeit. Vorzeitiges Verlassen der Liste verhindert den noch nicht gestarteten Auftrag. Bereits laufende Arbeit kann auch ohne späteren Klick Kosten verursachen. Öffnen eines anderen Dokuments beendet eine aktive spekulative Vorbereitung. Beide Cachegrenzen gelten weiterhin, höchstens zwei Basen mit insgesamt 64 MiB pro Dokumentworker. Weitere Prozessressourcen werden separat belegt.

Eine zusätzliche Überlagerung könnte Linien verdoppeln und die Zeichenreihenfolge verändern. Eine partielle Aktualisierung ohne Kenntnis der Überdeckungen wäre unzuverlässig. Das SDK der gebundenen PDFium-Version bietet keinen öffentlichen vollständigen OCG-Schalter. Daher bleiben der sichere PDF-Pfad, Gleichnamigkeit über Objektidentitäten, Behandlung nicht zugeordneter Inhalte, Hervorhebungen und Exportregeln erhalten. Keine neue Unterstützung komplexer OCMD-Ausdrücke, eingebetteter Rahmen in Formen oder Print-Konfigurationen ableiten.

### Messgrenzen und Entscheidung

Auf zehn Zeichnungen lag der Median bis zur scharfen ersten Ebenenänderung im neuen Vergleich bei 2,71 s in P.3.1 und 2,55 s in P.3.2. Nach abgeschlossener Vorbereitung betrug er 0,60 s ab Klick. Der Vorlauf ist darin nicht enthalten. Die automatische Auswahlvorbereitung war für die isolierten Reihen abgeschaltet. Je fünf Läufe auf zwei komplexen und einer einfachen Zeichnung. Auf dem langsamsten Blatt lagen die Mediane bei 18,43 s, 16,09 s und 4,83 s. Der letzte Wert bleibt über dem Ziel. Ein bekannter Zustand ist wesentlich günstiger als eine bisher nicht erzeugte Konfiguration.

Freigabe nur zur Weiterentwicklung. Der nächste Engpass bei fertiger Basis ist der Bildaufbau nach dem Schreiben. Es fehlen insbesondere eine vollständige Windows-Praxisabnahme, alle Kombinationen der PDF-Sichtbarkeitsregeln und ein Vergleich mit interaktiven Viewern bei garantiert gleichem Rahmenzustand.

Mit aktiver Standardvorbereitung war nach zehn Sekunden in zwei komplexen Beispielen die Auswahlanalyse weiterhin beschäftigt. Die Schaltungen dauerten 15,18 und 15,65 Sekunden, während die einfache Kontrollzeichnung nach erfolgreicher Vorbereitung 0,11 Sekunden benötigte. Die RSS-Summe erreichte im umfangreichsten Versuch etwa 1,84 GiB. Vor breiterer Aktivierung zuerst die Konkurrenz zwischen Auswahlvorbereitung und Benutzereingaben untersuchen. Nicht pauschal einen weiteren Prozess starten.

## P.4 · Geometrische Auswahl

Fenster → priorisierte Warteschlange → serieller Auswahlprozess → Dateigeneration und Seite → PDFium-Treffersuche → Gruppenauflösung → Revisionsprüfung im Fenster → Markierung.

Die automatische Vorbereitung führt die Extraktion mit Transformation, Clip, Formpfad und Ebenenfilter aus. Aus dem Seitenmodell folgen Achsenzüge und Rahmen, Normalisierung, Gruppen und Indizes. Die direkte Suche benötigt zusätzlich eine markierte PDF für zuverlässige Ebenennamen. Das Raster entsteht beim ersten Klick. Eine abgeschlossene Vorbereitung garantiert daher noch keine kurze erste Antwort. Direkte eindeutige Achsenbeschriftungen können die vollständige Normalisierung überspringen. Ein wartender Vorbereitungsauftrag derselben Ansicht weicht dem Klick. Laufende Arbeit am selben Blatt wird weiterverwendet.

Zwei Gruppenergebnisse, eine markierte Quelle und höchstens eine lebende Seite je Auswahlprozess. Die Grenze von 64 MiB betrifft die gespeicherte Quelle für die offene Seite. Sie begrenzt weder den gesamten Cache noch PDFiums interne Allokationen. Unmarkierte Dateien und größere Quellen werden nach jedem Zugriff geschlossen. Dateipfad, Seite, Größe, Zeitstempel, Gerät und Inode bestimmen die Cacheidentität. Formraster gelten ausschließlich im jeweiligen Objektpfad und verwenden transformierte Grenzen. Große Objekte verbleiben in der übergreifenden Suche. Der Prozess teilt keine PDFium-Handles mit der Anzeige.

Identische benachbarte Clips teilen nach Transformation unveränderliche Werte. Die Rechteckprüfung erfolgt einmal je Maske. Schraffuren speichern höchstens 128 punktbezogene Ergebnisse je Index mit Pfad und Toleranz. Andere Punkte werden neu geprüft. Das ist keine Referenzfreigabe für Maßketten. Künftige Stations- und Ziffernzuordnung kann Pfade und Transformationen verwenden, muss Rollen und Eigentümer unabhängig validieren. Ebenenänderungen können die Zusammensetzung einer Gruppe verändern. Ein ungeprüftes Übertragen alter Gruppen auf eine neue PDF ist ausgeschlossen.

### P.4 · Ergebnis und Abnahmegrenze

In der Linux-Messung mit zehn Dokumenten und fünf frischen Fensterprozessen je Dokument sank der Median der Blattmediane für wiederholte identische Aufträge von 169 auf 68 ms. Der erste Auftrag nach Vorbereitung blieb um 0,96 s. Die Gruppenvorbereitung der beiden teuersten Dokumente wurde etwa 14 und 26 Prozent schneller und verfehlte das Ziel von 30 Prozent. Der erste Ebenenwechsel blieb um 2,9 s mit erheblichen Ausreißern. Die Spitzen der RSS-Summe der Hauptserie gingen von 3,84 auf 3,45 GiB zurück. Die Zusatzfolge mit erneuter Auswahl nach dem Umschalten erreichte weiterhin 4,73 GiB. Messgrenze ist bei den Hauptläufen die Auftragsrückgabe, nur bei der Zusatzfolge zusätzlich die scharfe Ansicht. Keine Windows-Abnahme.

Alle 35 bekannten Schraffurpaare sind in beiden Reihenfolgen stabil. Vier weitere Abweichungen in 470 Maßproben betreffen eng benachbarte Ersatzpunkte auf zwei schraffierten Wandabschnitten mit Maßlinie. Die neue Serie entspricht jeweils dem isolierten Aufruf beider Stände. Das frühere Stapelergebnis schloss mehr Striche ein als beide Einzelaufrufe. Die fachliche Eigentümerfrage bleibt offen. Der Achsenkatalog blieb unverändert. Im Belastungslauf wurden 40 abgeschlossene Endzustände nach 1.000 Umschaltungen und 10.000 Ansichtsänderungen kontrolliert.

Nachbesserung erforderlich. Die lange erste Auswahl hat Vorrang vor zusätzlichen spekulativen Vorbereitungen. Direkte Suche, Normalisierung und Markierung getrennt messen. Prüfen, wie sich zuerst der lokale Kandidatenbestand nachweislich vervollständigen lässt. Vor dem Übertragen einer Gruppe über Sichtbarkeitswechsel ihre Abhängigkeiten einschließlich Clip, Forminstanz und Nachbarschaft belegen.

## P.4.1 – Erste Auswahl und Grenzen der Wiederverwendung

Die GUI trennt Extraktion, eindeutige Maßansprüche und vollständige Gruppierung.
Zwischen den Aufträgen kann ein Klick Vorrang erhalten. Eine laufende native
Operation bleibt bis zur Rückkehr gebunden. Der serielle Auswahlprozess besitzt
die PDFium-Seite. Bei der Messung getrennt erfassen, wann das Bild scharf ist,
wann die Auswahl vorliegt und wann die gesamte Vorbereitung abgeschlossen ist.

Eine kalte Auswahl auf einem benannten Wurzelobjekt darf die vollständige
Ebene einschließlich nicht zugeordneter Geometrie untersuchen. Für Maßgruppen
zählen konkurrierende Träger, für Achsstriche zusätzlich Rahmen, Faltbereich,
andere Ansprüche und die Priorität von Endmarken. Die Achsköpfe benötigen
auch entfernte Elemente derselben Gruppe. Ein Rechteck rund um den Mauszeiger
reicht als Nachweis nicht aus. Bleibt die Zugehörigkeit offen, übernimmt die
vollständige Auswertung. Neue Klassifikatoren müssen auch gegen diese
Vorentscheidungen geprüft werden.

Ein begrenzter Prozesscache hält Grundgeometrie einfacher unveränderter
Striche. Zuschnitt, Sichtbarkeit und Gruppenzugehörigkeit werden erneut
bestimmt. Koordinatenabfragen und Größenfilter nutzen gebündelte GEOS-Aufrufe.
Ein Wechsel der PDF-Generation verwirft den räumlichen Klickindex.
Ein dauerhafter Geometriecache wäre erst mit Inhalts-, Ebenen-, Parser- und
Regelversion, Zugriffsschutz, Quoten und verlässlicher Löschung vertretbar.
Er hilft beim ersten Öffnen unbekannter Dateien nicht. Native Erweiterungen
für die Objektiteration benötigen einen Abgleich von Transformationen,
Markierungen und Formobjekten sowie eine reproduzierbare Windows-Auslieferung.

Für die Abnahme Sofortklick, Klick nach Ebenenwechsel, vorbereiteten Erstklick,
Wiederholung und wechselnde Positionen getrennt bewerten. Prozessneustarts
leeren den Betriebssystemcache nicht. CPU und Speicher über GUI und Kinder
messen. Detaillierte Messungen und Zeichnungen verbleiben im privaten Archiv.

Die Messreihe bestätigt schnellere erste Auswahlen in den schweren Fällen.
Das Ziel für die vollständige Vorbereitung wurde verfehlt. Historischer
Vergleich und unmittelbar gepaarte Läufe unterscheiden sich in der Richtung.
Die Optimierung bleibt auf dem Entwicklungszweig. Siehe auch
[Fehlerkatalog](Fehlerkatalog.md) und [lokale Diagnose](../tools/performance/README.md).

## P.4.2 – Bestätigte Klicks und laufende Vorarbeit

Die Oberfläche speichert pro Ansicht höchstens 16 positive Treffer in
Zugriffsreihenfolge. Der Schlüssel kombiniert Dateigeneration, Pfad-, Ebenen-,
Dokument- und Seitenrevision, Seite, unveränderte Position und Toleranz.
Hervorhebungen, fehlende Dateien und alternative Auswahlprovider umgehen den
Cache. Eine geänderte Auswahl muss weiterhin neu gerendert werden. Identische
Markierungen mit laufendem Renderauftrag behalten ihre Revision. Siehe
[Fehlerkatalog](Fehlerkatalog.md) und [Diagnose](../tools/performance/README.md).

Die automatische Vorbereitung wartet 1,5 s auf Ruhe. Der Auswahlprozess
verwendet bei identischer Generation und Seite die bereits extrahierten
Elemente für die lokale Gruppierung. Eine schwache Referenz bindet die
Lebenszeit an den vorhandenen Seitenbestand. Ohne Vorarbeit bleibt die
bisherige Extraktion verfügbar. Ebenenwechsel erzeugen eigene Generationen.
Übergreifende Gruppentreffer werden dabei nicht übernommen. Ein separater
Plattencache entfällt wegen Vertraulichkeit, Invalidierung und fehlender
Wirkung bei Erstkontakt. Zusätzliche Vollkopien pro Prozess wären teuer.

Ein nativer Prototyp für Objektgrenzen sparte isoliert weniger als eine
Sekunde auf den untersuchten Seiten. Auslieferung und Wartung einer weiteren
Binärbibliothek sind dafür derzeit nicht gerechtfertigt. Der bestehende
PDFium-Zugriff verwendet für Markierungsnamen einen ersten Lesepuffer und
fordert längere Werte nach.

Nachweis im Linux-Prüflauf mit zehn Dokumenten und gepaarten Starts.
Wiederholungen derselben bestätigten Anfrage umgehen die Analyse. Neue
Positionen können während laufender Vorarbeit weiter warten. Auch der
erste Ebenenwechsel überschreitet das Ziel. Die laufende native Extraktion
bleibt unteilbar. Keine Produktionsfreigabe. Eine spätere Zerlegung muss
eine vollständige Objektadressierung sowie Form-, Clip- und Ebenenkontext
erhalten. Arbeitszeiten bis zur Übergabe der Auswahl, scharfem Bild und
Ende der Analyse getrennt berichten.

## P.4.3 – Fortsetzbare Vorbereitung

Die serielle Auswahl läuft in einem eigenen Interpreter. Zwischen Arbeitspaketen
kann der Qt-Auftraggeber einen neuen Klick vorziehen. Die Rohobjektiteration
und der erste Durchlauf der Normalisierung prüfen nach jeweils 32 Elementen
die Zeit. Nach etwa 35 ms wird der Zustand zurückgestellt. Es werden weder
laufende PDFium-Aufrufe unterbrochen noch native Zeiger übertragen. Der
synchrone Vergleichs- und Exportpfad verwendet weiter die PDFium-Sperre.
Der Auswahlprozess darf die fortsetzbare Extraktion nur in seinem einzigen
Ausführungsthread betreiben.

Maximal zwei offene Extraktionen bleiben im Prozess. Eine synchrone
Vollanfrage verbraucht einen begonnenen Iterator derselben Dateigeneration.
Unterbrechungen veröffentlichen keine Zwischenergebnisse im Gruppencache.
Die neue Tabelle für Wurzelobjekte speichert kompakte Verweise auf die
effektive Ebene und Sichtbarkeit. Nur eine Generation markierter Eingabedaten
wird bis 64 MiB und höchstens 100.000 Mustereinträgen behalten. Eine Änderung
der Datei oder Seite wechselt den Index. Verdeckte Objekte werden bei der
Rahmenprüfung mit aktivierten Ebenen erneut beurteilt.

Die Wiederverwendung einer vorbereiteten Rahmenbasis verringert die Kosten
weiterer Ebenenzustände. Der erste Aufbau und die anschließende Darstellung
bleiben teuer. Identische Objektanzahl zweier Vorschauen belegt keine
identische Adressierung. Deshalb erfolgt keine pauschale Übertragung von
Objektgruppen zwischen umgeschriebenen PDFs. Ein zweiter vollständiger
Analyseprozess birgt zusätzliche Speicherkosten. Die hier gewählte
kooperative Verarbeitung vermeidet die zweite Vollkopie, bietet aber keine
harte Latenzgrenze. Strukturlesen, Musteraufbereitung, Ansprüche und die
letzte Gruppierung bleiben teilweise unteilbar.

Der native Pfadversuch in [tools/performance](../tools/performance/README.md)
prüft Rohsegmente auf binäre Gleichheit. Transformation, Formkontext, Clip
und Normalisierung sind nicht enthalten. Die isolierte Zeitersparnis
rechtfertigt derzeit keinen neuen Binärbestandteil der Auslieferung.
MuPDF und Poppler wurden nicht eingebunden. Für einen Austausch fehlen
der Nachweis der Originalobjektidentität und eine Prüfung der Lizenz- und
Weitergabebedingungen. Keine neue externe Abhängigkeit im Produkt.

Bei der Abnahme getrennt messen, ob ein Klick eine bereits erkannte Gruppe
an anderer Stelle oder eine wirklich andere Gruppe auswählt. Die gesamte
Vorbereitung kann trotz kürzerer Eingabezeiten länger dauern. Die privaten
Versuche und die [Fehlerfälle](Fehlerkatalog.md) belegen keine allgemeine
Produktionsreife. Windows bleibt separat zu prüfen.

## P.4.4 · Unterbrechbare Aufträge und Pfadattribute

Die Qt-Auftragsverwaltung fasst die Extraktion und Normalisierung jeweils
für bis zu 400 ms zusammen. Ein einzelner Arbeitsschritt kann diese Zeit
überschreiten. Der Auswahlprozess prüft die Dateigeneration weiter pro
Anfrage. Ein Klick setzt ein Ereignis im Hauptprozess. Am nächsten
Rückgabepunkt kann die Qt-Auftragsverwaltung die Auswahl vorziehen.
Ein synchroner nativer Aufruf lässt sich dadurch nicht abbrechen.

Für die Rahmenvorschau sucht der reguläre Ausdruck zuerst nach S oder s.
Die linke Tokenbegrenzung wird nur für Treffer geprüft. Betreiber müssen
weiterhin die Kosten für die qpdf-Prüfung, die markierte PDFium-Probe
und das scharfe Neuzeichnen berücksichtigen.

Der separate Versuch in tools/performance/path_headers.py prüft Pfadindex,
Segment- und Markierungszahl, Zeichenmodus, Grenzen, Breite und Matrix
in Blöcken gegen PDFium. Er erfasst weder Namen der Ebenen noch Clips,
Forminhalte oder Glyphen. Vergleich auf derselben Plattform mit selbst
kompilierter path_batch.c über vier Durchläufe und SHA-256. Keine
Laufzeitabhängigkeit und keine Freigabe für Binärverteilung.

### Abnahme P.4.4

Die Wiederholungen unter Linux zeigen eine kleine Verkürzung der
Gesamtvorbereitung auf großen Seiten. Sofortige Auswahlen konnten länger
dauern. Auch die maximale Speichernutzung bleibt nahezu gleich. Ein
schneller zweiter Klick auf dieselbe Gruppe beschreibt weder einen
unbekannten Treffer noch die Dauer der ersten Ebenenschaltung.
Die Auswahl- und Darstellungsproben zeigten keine neue fachliche Abweichung.
Keine Produktfreigabe. Die Zeitziele erfordern weitere Arbeit an der
Seitenaufbereitung und an nicht unterbrechbaren Einzeloperationen.
Der isolierte Durchsatz des nativen Versuchs lässt keinen Schluss auf die
Beschleunigung der vollständigen Verarbeitung zu.

## P.4.4.1 · Externe Architekturprüfung

[Bericht, Messreihe und Entscheidung](P4441.md). PDFium beibehalten. Kosten wartender Aufträge und fehlende scharfe Fläche messen. Keine Übernahme fremder Komponenten.

## P.4.5 · Lastmessung 0.17

[Bewertung und Folgekriterien](P45.md). Erste geschützte Basis, unzugeordnete Inhalte und exakte Wiederholung getrennt abnehmen. Worker-Wartezeit und Qt-Pausen getrennt ausweisen. Keine Produktänderung.

- [P.4.6 – Rahmenprobe und Wiederverwendung gefilterter Vorschauen](P46.md)

- [P.4.6.1 – Selektive Vorschaufilterung und Seitenübergabe](P461.md)
