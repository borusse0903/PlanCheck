# Messungen zu P.4.6

[Architektur und Grenzen](../../../CAD-Knowledge-Base/P46.md). Alle Ausgaben sind privat. Ergebnisse außerhalb des Repositories anlegen. Unter Linux mit den Abhängigkeiten von 0.17 und Qt offscreen arbeiten. Der überwachende Python-Interpreter benötigt psutil. Die Skripte laden ausschließlich die über PYTHONPATH gewählte Produktversion. Das Archiv enthält die genauen Aufrufe.

## Reproduktion

P ist der Python-3.12-Interpreter des Produkts, T der absolute Pfad dieses Werkzeugordners. Das private Arbeitsverzeichnis enthält p2/01-Originale mit zehn nach Dateinamen sortierten und gegen den Blattkatalog geprüften PDF-Dateien. Die erste Runde der Backendmessung wurde blockweise erhoben, die übrigen Runden je Blatt abwechselnd. Keine zeitkritischen Serien gleichzeitig starten.

```sh
export QT_QPA_PLATFORM=offscreen
export PYTHONPATH="$Projekt/src"
mkdir -p gui
"$P" "$T/offsets.py" p2/01-Originale
"$P" "$T/bench.py" p2/01-Originale "$version" "$blatt" "$runde"
python "$T/monitor.py" "$P" "$blatt" "gui/$version-$runde-$blatt.mem" >"gui/$version-$runde-$blatt"
"$P" "$T/visual.py" p2/01-Originale 1 2 3 4 5 6 7 8 9 10
"$P" "$T/stress.py"
```

* Je Runde 1 bis 5, Version base und new sowie Blatt 1 bis 10 jeweils frische Prozesse verwenden. Die Ausgabe von bench für base in Runde 1 nach runs leiten, den Rest nach paired. Dieser Test umfasst PDF-Kopie, Seitengröße und Übersicht. Er umgeht den konkreten GUI-Vorschaucache. Bei nur einem Eintrag fallen die Schaltzustände zusammen. Die Aktion global folgt auf das Ausschalten des letzten sichtbaren Eintrags. Eine bereits gefilterte Kopie kann in diesem Fall wiederverwendet werden.
* gui misst für Layeraktionen den ersten stabilen Zustand mit neuer Dokumentrevision und scharfem Paint. first kann noch einen alten Bildinhalt enthalten. returned ist die Rückkehr aus dem direkten Methodenaufruf. gap misst die längste Prüfzykluspause inklusive 5 ms Wartezeit. Das Skript misst weder Hardwareeingaben noch physische Bildausgabe. Die Speicherproben erfassen GUI und Kinder im Abstand von etwa 200 ms. CPU-Differenzen sind bei kurzen Aktionen unvollständig.
* visual vergleicht Bildpuffer der markierten Ansicht und eines Ausschnitts in vier Farbmodi. Beide Versionen separat ausführen und die Ausgaben auf Identität prüfen. stress überwacht Zweiplanbetrieb, Zoom, Papierkorb, Sperren, schnelle Eingaben und Wiederholungen mindestens 1800 Sekunden. Die beiden Lastreihen vor und nach der Anpassung der Bedienelemente heißen stress und stress2. Lastwerte sind keine isolierten Referenzzeiten.
* aggregate.py erzeugt im Arbeitsverzeichnis CSV-Dateien aus runs, paired, gui und den Lastreihen. Blatt 0 steht für den Gesamtmedian. Positive gain-Werte bedeuten niedrigere Messwerte. Für Schaltzeiten gelten Sekunden, für Speicherwerte im Backend KiB und für Prozessbaumspitzen MiB. Perzentile erst ab 20 Beobachtungen auswerten. Bildprüfsummen sind keine Freigabe für andere PDF-Dateien.
