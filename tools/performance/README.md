# Performance im lokalen Quellstand messen

Ab Python 3.11 in einer Umgebung mit den GUI-Abhängigkeiten des Projekts. Im Projektstamm einmalig bei Bedarf in einer eigenen Umgebung installieren. Dafür werden Paketquellen benötigt.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install ".[gui]"
```

Doppelklick auf Start.cmd öffnet einen PDF-Dialog. Bis zum Ende des Laufs Fenstergröße und Mausposition unverändert lassen. Ergebnisse liegen als diagnose-*.jsonl im Werkzeugordner. Der Messlauf selbst sendet keine Daten. Dateinamen werden im JSON durch die Reihenfolge ersetzt. Hardwareinformationen bleiben lokal. Vor dem Teilen auch die Konsole auf vertrauliche Pfade prüfen.

```powershell
tools\performance\Start.cmd --runs 3 "D:\Pläne\Beispiel.pdf"
tools\performance\Start.cmd --runs 3 --analysis "D:\Pläne\Beispiel.pdf"
```

Für den zweiten Lauf das erste Fenster schließen. Gleiche PDF, Auflösung und Energieeinstellungen wählen. Erster Durchgang im frischen Prozess, weitere Durchgänge im selben Prozess mit erneutem set_document. Der Betriebssystemcache bleibt aktiv. Für Prozesskaltstarts neu starten. Die Analysevariante startet die Auswahlvorbereitung nach der ersten scharfen Ansicht. drain misst ausstehende Arbeiten, preparation_ok deren Erfolg. Das Werkzeug ruft die unveränderte Canvas direkt auf. Es erfasst weder Vergleichsexport noch tatsächliche Monitorbilder. ms bis is_sharp, CPU-Prozesszeit, Paint-Enden relativ zum Start, beobachtete Lücken beim Pumpen von Qt einschließlich 3 ms Schlaf, Cachebytes und gestartete Aufrufe. Bei einer Bildserie zählt das Endziel. P95 ab 20 Beobachtungen. Die Lücken sind keine reinen Hauptthread-Laufzeiten.

Für den kompletten Fensterpfad mit temporären Einstellungen aus dem Projektstamm je PDF separat ausführen. Nach dem Öffnen wechselt das Werkzeug den ersten sichtbaren Eintrag, stellt ihn zurück und schaltet erneut. Ohne OCG kann der Eintrag alle nicht zugeordneten Inhalte betreffen.

```powershell
.venv\Scripts\python.exe tools\performance\window.py "D:\Pläne\Beispiel.pdf" > fenster.jsonl
```

Spalten sind Laufnummer, relative Sekunden, Schritt, Dauer und bei Bedienaktionen größte Ereignisschleifenlücke sowie RSS-Spitze in MiB unter Linux. Verschachtelte Zeiten nicht addieren. Die Messhaken gelten nur im Diagnoseprozess. Ein Wartefehler beendet die Messung. Bei einem Fehlerdialog PDF separat prüfen. Windows-Ausführung und GPU-Treiber müssen auf Zielhardware geprüft werden.

## Isolierte Versuche

* frame_base.py PDF ... prüft für eine und bis zu vier sichtbare Gruppen den heutigen Rahmenschutz gegen Abschalten (Negativkontrolle) und Wiederverwendung einer vorbereiteten Kopie. Nur Seite 1, Originalmodus. Die letzten zwei Wahrheitswerte vergleichen gerenderte Bytes der Übersicht und einer Ecke. Der Vergleich der Namen dient als Plausibilitätskontrolle. Doppelte Namen, geänderte Objektnummern und Hilfsgruppen erfordern vor jeder Integration einen eigenen Zuordnungsnachweis.
* display_list.py PDF ... benötigt separat PyMuPDF 1.26.6 (AGPL oder kommerzielle Lizenz). Ausgabe je Eingabe mit Nummer, Listenaufbau in Sekunden, drei Paaren aus direktem und wiederholtem Zeichnen mit Pixelvergleich sowie Layerproben (Sekunden inklusive Hash, Änderung, Rückkehr). Kein Bestandteil der Anwendung. Für unbekannte oder unzuverlässige PDFs nur in isolierter Umgebung ausführen.
* Unter Linux über QT_QPA_PLATFORM=offscreen messen. Für den grafischen Vergleich werden die Debian-Pakete okular, mupdf, mupdf-tools, poppler-utils, xvfb, xdotool und dbus benötigt. Anzeige- und Engine-Tests getrennt interpretieren.
* pytest tools/performance/test_probe.py erzeugt temporär eine synthetische PDF und kontrolliert beide Messmodi. Ergebnisse und Originale außerhalb von Git halten.

engines.py PDF ... zeichnet die erste Seite auf 1600 Pixel längste Kante inklusive PNG. Ausgabe in ms, Reihenfolge PDFium, pdftoppm, mutool. Die beiden CLI-Programme starten pro Bild neu. Für viewers.py ausschließlich einen eigenen leeren Xvfb-Server ohne weitere Fenster verwenden. Der Test sendet Tasten an sichtbare Fenster und vergleicht Bildausschnitte. Beispiel unter Linux mit Pillow und X11-Unterstützung

```sh
xvfb-run -a dbus-run-session -- python viewers.py --isolated-xvfb example.pdf
```

Je Zoomschritt erste und letzte beobachtete Änderung in Sekunden sowie Zahl der Änderungen. Nullwerte nicht als Nullsekunden werten. Keine Messung der tatsächlichen Bildfrequenz oder Schärfe.

soak.py PDF ... prüft unter Linux 24 Dokumentwechsel mit je sechs einzeln abgewarteten Zoomschritten. Spalten sind Zyklus ab 0, Sekunden bis Schärfe und für die Zoomfolge, Cachebytes, Prozess-RSS vor und nach set_document(None) in KiB. Ein kurzer Lauf liefert keinen Nachweis dauerhafter Leckfreiheit.

isolation.py PDF thread und isolation.py PDF process jeweils in einem frischen Prozess ausführen. Erfordert echte PDF-Layer. Zwei Aufträge pro Lauf, jeweils mit vollständigem Rahmenschutz. Felder sind Modus, Index, Gesamtdauer und größte Pump-Lücke in Sekunden, Zahl der Lücken über 50 ms sowie SHA-256 des Übersichtsbildes. Eine leere Qt-Ereignisschleife misst die Erreichbarkeit des Steuerprozesses ohne sichtbare Oberfläche.

## P.2 · Fenster einschließlich Kindprozessen

Für die produktive Auftragssteuerung window.py verwenden. Start.cmd bleibt der isolierte P.1-Canvas-Versuch, einschließlich der absichtlich lokalen Kontrollvariante --analysis. Optional psutil in der Messumgebung installieren. Danach im Quellordner ausführen

```powershell
.venv\Scripts\python.exe -m pip install psutil
.venv\Scripts\python.exe tools\performance\tree.py "D:\Pläne\Beispiel.pdf" --no-preload > ohne.jsonl
.venv\Scripts\python.exe tools\performance\tree.py "D:\Pläne\Beispiel.pdf" > mit.jsonl
```

Der Schalter unterbindet nur im Messprogramm die automatische Auswahlvorbereitung und die verzögerte Erstkorrektur. Die Rahmenanalyse beim Wechsel bleibt aktiv. Für documents und analysis stehen gestartete Aufträge, verdrängte wartende Aufträge und Prozessstarts. layer_cache zählt wiederverwendete Varianten und gemeldete Rückfälle. IPC-Zeiten umfassen ggf. Prozessstart, Transport und Vorarbeit. tree.py ergänzt die Summe der RSS-Stichproben in Bytes (gemeinsame Seiten ggf. mehrfach), kumulierte abgetastete Prozess-CPU-Sekunden und maximale Zahl der Kinder. 50-ms-Abtastung kann kurzlebige Prozesse verfehlen. Eine Messung gilt nur bei Exit 0 und end. Nur isoliert in einer Testumgebung ausführen. Windows und die eingebettete Distribution stehen zur nativen Prüfung aus.

Mit --await-preload vor dem Umschalten das Ende des ersten automatischen Auswahlauftrags abwarten. Die Option ist eine Zeitmessung und kein fachlicher Treffernachweis. Ohne diese Option kann eine kurze Folge vollständig vor dem Vorladen enden.

### P.2.1 – gestaffelte Öffnung

Im Projektstamm mit aktivierter GUI-Umgebung ausführen, unter Windows z. B. in PowerShell.

```powershell
python tools/performance/window.py "C:\Testdaten\Blatt A.pdf" --no-preload > kalt.jsonl
python tools/performance/window.py "C:\Testdaten\Blatt A.pdf" --await-preload > vorbereitet.jsonl
```

Je Durchlauf ein neues Fenster. visible erfasst den ersten verfügbaren Bildpuffer, sharp die scharfe Ansicht, layer_list die abgeschlossene Prüfung, open die gemeinsame Bereitschaft. Das sind keine Monitor- oder Hardwareeingabezeiten. Für Prozessspeicher siehe tree.py. Vergleichsläufe bei gleicher Skalierung und Anzeigegröße durchführen. Zeit bis zur Vorbereitung mitrechnen. Die zweite Variante kann bei großen Plänen mehrere Minuten dauern. Protokolle lokal prüfen und vertraulich behandeln.

### P.3 – Navigation im echten Fenster

Nach Einrichtung der GUI-Umgebung Navigation.cmd starten. Alternativ im Projektstamm
`python tools/performance/navigation.py` ausführen. Bis zu zwei PDF-Pfade sind optional.
Zuerst das Blatt einpassen, dann langsam und schnell zoomen, ziehen, zurückkehren,
Synchronisierung einschalten und dieselbe Bewegung mit zwei Plänen wiederholen.
Zum Speichern das Fenster normal schließen. Die JSONL-Datei liegt im Benutzerordner.
Zeiten sind Sekunden seit Start. Wheel und drag stehen für ankommende Eingaben,
Paint für den Beginn der Qt-Zeichnung. sharp beschreibt die Kachelverfügbarkeit.
gap meldet Abstände des 16-ms-Timers über 50 ms. Diese Daten messen weder den
Bildschirmwechsel noch die Grafikkarte. Die Protokollierung kostet selbst Zeit.
Die Einstellungen sind temporär. Die Diagnose speichert keine Dateinamen oder Bilder.

### P.3.1 unter Windows

Im ausgecheckten Projekt mit eingerichteter GUI-Umgebung Navigation.cmd starten.
Für RSS und Kindprozesszahl optional psutil in derselben Umgebung installieren.
Die erste Zeile enthält den lokalen Git-Stand, sofern Git verfügbar ist, Systemdaten
und je Bildschirm Breite, Höhe, Skalierung und nominelle Frequenz. Die Datei
PlanCheck-Navigation-*.jsonl liegt im Benutzerordner. Zunächst ohne Eingabe warten,
dann scrollen, schnell zoomen, die Richtung wechseln und den Vorgang nach einer
Pause wiederholen. Danach ein zweites Dokument synchron bewegen, eine Ebene
umschalten und das Fenster regulär schließen. Pro Lauf eine neue Datei verwenden.

Zeiten in Sekunden. paint_interval ist der Abstand zweier Paint-Ereignisse derselben
Ansicht einschließlich etwaiger Bedienpausen. Nur Zeitfenster mit fortlaufender
Bewegung auswerten. gap bezeichnet einen Timerabstand über 50 ms. sample enthält
etwa sekündlich kumulierte CPU-Zeit des Hauptprozesses und ausstehende Aufträge.
Die Diagnosedaten enthalten keine Bilder, Eingabetexte oder Dokumentpfade.
Die Protokollierung kostet selbst Zeit. Monitorlatenz und physische Bildrate
lassen sich daraus allein nicht bestimmen.

### P.3.2 · Ebenen unter Windows

Im Projekt mit aktiver GUI-Umgebung Ebenen.cmd öffnen, lokale PDF auswählen und das Konsolenfenster bis zum Abschluss offen lassen. Die lokale JSONL-Datei im Benutzerordner protokolliert zuerst die Inspektion, dann den Wechsel der ersten sichtbaren Ebene (ersatzweise der ersten Ebene) in zwei temporären Kopien. cold baut eine neue geschützte Basis, warm verwendet dieselbe Sitzung. Die Originaldatei bleibt unverändert. Zeiten in Sekunden. write umfasst den Aufbau, detach_frames umfasst preview_frames und gegebenenfalls rewrite_preview. Diese Werte nicht addieren. overview endet beim Übersichtsbild der ersten Seite. Einträge error und fallbacks gesondert prüfen.

Für die interaktive Messung Navigation.cmd separat starten. Im ersten Durchlauf direkt schalten, im zweiten nach längerer Pause mit dem Mauszeiger über der Ebenenliste. Im dritten Durchlauf denselben Zustand erneut aufrufen. Die Zeilen layers zeigen Änderungen der Anforderungsnummern, ausstehende Ansichten, Cachetreffer und Rückfälle. Das 16-ms-Abtastraster kann kurze Übergänge übersehen. Paint mit sharp=true für die neue Dokumentgeneration kennzeichnet die Kachelbereitschaft. Die Dateien werden lokal gespeichert. Keine PDF, Ebenenbezeichnungen oder Dateipfade werden in den Messbericht übernommen.

## CAD.cmd

In einer eingerichteten Windows-Entwicklungsumgebung CAD.cmd öffnen und lokale PDFs wählen. Alternativ mit der Projektumgebung python tools/performance/cad.py DATEI ausführen. Für CPU und RSS optional psutil in der Projektumgebung installieren. Im Benutzerverzeichnis entsteht PlanCheck-CAD-*.jsonl. Das Diagnosefenster während des Ablaufs frei lassen. Die PDF bleibt unverändert. Die Ausgabe enthält keine Plannamen, Ebenennamen, Klickkoordinaten oder Planinhalte. Es gibt keine Netzübertragung.

Gemessen werden erste Seite, erstes scharfes Bild, Sofortklick in der Mitte, restliche Vorbereitung, Wiederholung, 20 Rasterpunkte, soweit verfügbar eine Ebene und der Klick danach. Die Punkte können leer sein. selected bezeichnet eine vorhandene Auswahl und bewertet keine Geometrie. Zeiten in Sekunden. gap ist der längste Abstand der Ereignisabfragen inklusive Wartezeit. rss_peak summiert die Stichproben der Prozesse in Bytes und kann gemeinsam genutzten Speicher mehrfach zählen. process_cpu_total umfasst die zuletzt abgelesene kumulative CPU-Zeit je beobachtetem Prozess im jeweiligen Schritt. Werte bei Prozesswechseln sind nur eingeschränkt vergleichbar. Die Protokolle enthalten keine privaten Dokumentdaten. CAD.cmd setzt die Projektumgebung voraus.

Die CAD-Diagnose wiederholt den Mittelklick auch bei angeforderter Vorbereitung.
`applied` erfasst die Übergabe an die Zeichenfläche, `seconds` bei Klicks
die Rückmeldung mit scharfem Bild. Bei einer unverändert sichtbaren Markierung
kann `applied` leer bleiben. `confirmed_hits` zählt sofort wiederverwendete
Treffer, `analysis_active` kennzeichnet laufende Arbeit. Ein leerer Messpunkt
(`selected` ist falsch) belegt keine erfolgreiche Objektauswahl.

### Isolierter Pfadversuch

Unter Linux im Werkzeugordner mit einer eigenen vertrauenswürdigen Bibliothek
aus dem mitgelieferten Quelltext ausführen.

```sh
cc -O3 -fPIC -shared path_batch.c -o /tmp/plancheck-paths.so
python path_batch.py /tmp/plancheck-paths.so zeichnung.pdf
```

Der Prototyp vergleicht die binären Segmentdaten der Wurzelpfade der ersten
Seite in Blöcken zu 256 Objekten. Ausgabe je Zeile sind Objektanzahl,
Segmentanzahl, native Variante und Sekunden. Die Messung umfasst keine
Formauflösung, Transformation oder Gruppierung. Keine Einbindung in die App.

Die CAD-Diagnose erfasst auch eine zweite Position. Die Zeilen worker_slice,
worker_normalize und worker_prepare zählen die Prozessaufrufe und enthalten
Gesamtdauer, Maximum, 95. Perzentil und Anzahl über 50 ms. Diese Werte
enthalten die Kommunikation mit dem Worker. Ein großer Einzelwert kann
beim Einlesen der PDF-Struktur oder bei der Gruppierung entstehen.
Für die Auswertung die JSONL-Datei im Benutzerordner öffnen. Nur Schritte
mit erfolgreicher Markierung als Auswahlzeiten werten.
