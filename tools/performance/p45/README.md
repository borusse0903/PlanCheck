# P.4.5 – Diagnose ohne Eingriff ins Produkt

[Entscheidung und Messgrenzen](../../../CAD-Knowledge-Base/P45.md). Linux x86-64.
Die Programme gehören in ein separates Prüfverzeichnis außerhalb des Git-Baums.
Ausgaben sind **vertraulich**, auch Pfade, Objektkennungen, Tabellen und Profildaten.
Keine Dateien davon veröffentlichen. Kein Import durch die Anwendung.

## Aufruf

Die private Wiederherstellung enthält die geprüften Eingaben und eine vollständige Messung.
Für neue Läufe ein frisches Verzeichnis mit p2/01-Originale, v23, p512, perf44 und raw anlegen.
P bezeichnet den absoluten Python-3.12-Interpreter mit den Abhängigkeiten von 0.17,
T dieses Verzeichnis absolut, R die Projektwurzel. Der steuernde Interpreter benötigt
psutil, für das PDF zusätzlich Matplotlib und numpy. Einzelne Befehle separat ausführen.
Die Laufzeit hängt stark von Gleichzeitigkeit, Priorität und CPU-Kontingent ab.

```sh
export P T R QT_QPA_PLATFORM=offscreen PYTHONPATH="$R/src" OPENBLAS_NUM_THREADS=1
python "$T/series.py" 2 >series.log
"$P" "$T/nav.py" p2/01-Originale 5 10 5 9 2 7 6 3 8 1 4 >raw/nav
"$P" "$T/endurance.py" p2/01-Originale >raw/soak
"$P" "$T/inventory.py" p2/01-Originale >raw/inventory
"$P" "$T/layers.py" p2/01-Originale >raw/layers
"$P" "$T/dual.py" >raw/dual
"$P" "$T/interrupt.py" 10 5 9 2 7 6 3 8 1 4 >raw/interrupt
"$P" "$T/export.py" p2/01-Originale "$R/examples/pdf-export" 0 10 >raw/compare-now
mkdir old
git -C "$R" archive bec147d src | tar xf - -C old
PYTHONPATH="$PWD/old/src" "$P" "$T/export.py" p2/01-Originale "$R/examples/pdf-export" 0 10 >raw/compare-old
"$P" "$T/ink.py" >raw/ink
```

Der Viewer-Test benötigt ein leeres Xvfb und ausschließlich lokale, geprüfte Viewer.
Er sendet Tasten nur in diese Sitzung. Ein installierter mupdf-Befehl muss die X11-Variante starten.
localdisplay.py sperrt neue Nicht-Unix-Sockets unter Linux, ersetzt keine komplette Systemisolation.

```sh
unset QT_QPA_PLATFORM
python "$T/localdisplay.py" xvfb-run -a -s '-screen 0 1280x900x24 -nolisten tcp' dbus-run-session -- python "$T/viewers.py" --isolated-xvfb p2/01-Originale/*.pdf >raw/viewers
export QT_QPA_PLATFORM=offscreen
```

Kontrollen erst nach Ende der übrigen Last. Kein Löschen des Betriebssystemcaches.

```sh
for i in 5 9 10; do
  mkdir -p quiet/$i
  (cd perf44 && "$P" "$T/case.py" "$i" "$PWD/../quiet/$i" normal >../quiet/$i/log)
done
"$P" "$T/ink.py" >raw/ink-solo
"$P" "$T/controls.py" p2/01-Originale 10 4 >raw/cache
"$P" "$T/aggregate.py"
python "$T/plots.py"
```

## Interpretation

* Alle Rohzeiten in Sekunden der monotonen Uhr, Tabellen ebenfalls Sekunden außer explizitem ms. Speicher in Bytes, PSS/RSS/USS der Kerntabelle in MiB. Ebenen-, Export- und Navigationswerte enthalten unterschiedliche Arbeit.
* series prüft Reihenfolge und SHA-256 gegen v23. Je Blatt und Lauf wird ein eigener Prozess mit temporären Einstellungen gestartet. ok markiert vollständige Läufe. In Durchgang 1 und 3 protokolliert sampler/sitecustomize.py die Python-Stacks der Worker per SIGPROF mit 50 ms CPU-Intervall. Stichproben enthalten keine exakte native Funktionszeit. Keine dynamische Änderung des Produktcodes auf Datenträger.
* case.py misst wie P.4.4 den expliziten Start der Vorbereitung nach dem Öffnen. Das Menü- oder Mausereignis wird nicht physisch erzeugt. Die erste Vorschau ist ein verfügbarer Bildpuffer, open verlangt zusätzlich Plan und is_sharp. Die 20 identischen Klicks enden bei inaktiver Analysespur, nicht zwingend beim gezeichneten Ergebnis. Nur der erste ist neu. switch, back und repeat verlangen eine neue scharfe Revision. Qt-Pausen enthalten die Testschleife. jobs.queue endet beim Start im Qt-Pool, nicht bei Eintritt in Lane. threadCPU ist der Poolthread ohne Worker-CPU. usage enthält Zeit und PID/RSS/PSS/USS/CPU/geschriebene Bytes, ca. alle 500 ms. Keine Addition von RSS als physischer Verbrauch.
* interrupt startet bei einem frischen Fenster nach 0,5 s eine Ebene oder Auswahl. Zeit bis zum scharfen paintEvent mit neuer Revision bzw. Markierung. dual verwendet zwei Blätter und ruft Steuerfunktionen direkt auf. Beide globalen Schalterrichtungen werden chronologisch aufgezeichnet. settled ist der Anfang einer 50-ms-Stabilitätsprüfung. Bei identischen Ergebnissen kann eine neue Zeichnung ausbleiben.
* nav wechselt die Zoomstufen schnell hintereinander. Keine 49 isolierten Schärfemessungen. Zeilen enthalten Blatt, Lauf, Aktion, Start, Zeit bis zur letzten Einreichung, Gesamtdauer, größte Pumpenlücke, Paint-Zeitpunkte mit Schärfestatus, Kachelaufrufe und Cache/RSS. requested_px zählt Kacheln inklusive Rand, bounding_px ihre umschließende Rechteckfläche, keine Messung der tatsächlichen Pixelarbeit. Abbrüche vor dem Aufruf bleiben unsichtbar.
* layers verwendet eine frische Basis je Runde, ohne GUI-Vorschaubildcache. other ist der letzte sichtbare Eintrag, oft ohne Zuordnung. all und show verändern die anfangs sichtbaren Einträge. mark nur in Runde 0. Die Markierungsprobe misst den Bau der Dateien und eine einfache Übersicht, keine vollständige Konturkomposition. Verschachtelte Zeiten nicht addieren.
* inventory zählt Operatoren inklusive Formaufrufen. l, c, y, v und re dienen als Komplexitätsindikator, keine exakte Segmentzahl. Textbytes sind keine Glyphen. Spearman-Ränge über zehn Blätter sind explorativ.
* export vergleicht ein vorhandenes Beispiel und eine kontrollierte Ein-Linien-Revision einer Originalkopie. ink misst den echten Qt-Zeichenpfad isoliert in RGB888 bei Maßstab 1. controls enthält zusätzlich einen vorläufigen synthetischen Test mit abweichender Konturbreite, für Aussagen nur ink verwenden.
* Statistiken in tables. Minimum, Maximum, Mittelwert, Median und Stichprobenstreuung. Ab 100 Werten zusätzlich empirische Perzentile nach nächstem Rang. Keine Interpolation bei Fehlversuchen. Diagnose-Skripte sind keine Prüfkataloge.
