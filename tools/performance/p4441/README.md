# P.4.4.1 · Reproduktion unter Linux x86-64

[Bewertung](../../../CAD-Knowledge-Base/P4441.md). Keine Produktionsabhängigkeit.
Nur synthetische Eingaben. Eigene Versuchsprogramme. Keine fremden Pakete im Archiv.

1. Fremdquellen auf die im Bericht genannten Commits auschecken, jeweils außerhalb von PlanCheck. Node 24.22.3, PDF-Xploder mit npm ci --ignore-scripts --no-audit --no-fund und separatem Cache installieren. Im Checkout mit python "$D/offline.py" node node_modules/vite/bin/vite.js build bauen. D ist der absolute Pfad dieses Ordners. Vite-Bundle allein, kein vollständiger Typecheck oder Browserbetrieb.
2. KillerPDF v2.0.1 aus dem [Release](https://github.com/SteveTheKiller/KillerPDF/releases/tag/v2.0.1), KillerPDF-linux-x86_64.tar.gz, SHA-256 394f78dc09274779bbb0022a654580cca1df165c589be82f588d970c406e671f prüfen und separat entpacken. Keine Systeminstallation. K ist der absolute Pfad der ausführbaren Datei, X der absolute PDF-Xploder-Checkout. Quellstand und Release nach Versionsnummer zugeordnet, keine bitgenaue Buildzuordnung.
3. Python 3.12 mit pikepdf 10.18.4, Pillow 13.0.0, pypdfium2 5.15.2, libseccomp.so.2 und Poppler 25.03.0. In leerem temporären Verzeichnis ausführen. Die Netzsperre betrifft neue Sockets und Verbindungen, ist keine Dateisandbox. Keine offenen Netzwerkdeskriptoren vererben. Kein vertrauliches Material verwenden.

```sh
mkdir -p /tmp/pc4441home
python "$D/offline.py" node "$D/check.mjs" "$X" >checks.json
python "$D/bench.py" "$K" "$X"
echo engine,pass,ms >warm.csv
python "$D/offline.py" python "$D/warm.py" >>warm.csv
python "$D/offline.py" node "$D/warm.mjs" "$X" >>warm.csv
python "$D/stats.py"
```

Der Generator erzeugt test.pdf zweimal, zuletzt vier Seiten. Pro Gruppe zufällige Reihenfolge mit festem Seed. Die PNGs werden nach Größen- und Helligkeitskontrolle verworfen. runs.csv enthält je Prozess den Graumittelwert des letzten Bilds. warm.csv verwendet Seite eins der letzten PDF. checks.json protokolliert die erwartete Startreihenfolge und die freigegebene Seite. Zum Wiederherstellen ZIP in ein neues Verzeichnis entpacken, SHA256SUMS mit sha256sum -c prüfen. Zur Auswertung der Messungen genügt Python mit Standardbibliothek im Verzeichnis der CSV-Dateien.
