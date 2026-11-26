# PlanCheck 0.2 für Windows x64

Die erste Testversion ist ein portables ZIP. Nach vollständigem Entpacken
startet `PlanCheck.exe` die Anwendung mit der mitgelieferten Python-Laufzeit.
Der Ordner `Beispiele` enthält ein synthetisches Planpaar. Das Programm ist
unsigniert. Die separate SHA-256-Datei ermöglicht die Prüfung der ZIP-Datei.

## Build nachbauen

Voraussetzungen sind Python mit pip und Zig 0.15.2. Der Build kann auch unter
Linux erzeugt werden. Die Windows-Abhängigkeiten werden aus festgelegten
Wheels installiert. Das Skript prüft ihre SHA-256-Digests und den vom
NuGet-Paketserver veröffentlichten SHA-512-Digest für CPython.

```text
python tools/windows/build.py --zig /pfad/zu/zig
```

Das ZIP und die Prüfsumme liegen danach in `dist`. Mit `--wheelhouse` und
`--python-package` lassen sich bereits heruntergeladene Eingaben verwenden.
Die lizenzierten Bibliotheken bleiben als separate Dateien erhalten.
Hinweise dazu liegen im Paket unter `DRITTANBIETER.txt`.

## Paket prüfen

Nach dem Entpacken lässt sich der integrierte Probelauf vom Repository aus
mit der Python-Laufzeit der Windows-Ausgabe starten.

```powershell
$build = "C:\Test\PlanCheck-0.2-windows-x64-portabel"
& "$build\runtime\python.exe" -I -B tools\windows\smoke.py "$build"
```

Der Lauf öffnet beide Beispielpläne, zeigt den Vergleich in der GUI an,
speichert die Ergebnis-PDF und rendert sie mit PDFium zur Kontrolle
der beiden Änderungsfarben. Für die Abnahme auf dem Zielrechner gehören
auch das Starten per Doppelklick und ein Test mit eigenen CAD-PDFs dazu.

## Prüfstand dieser Ausgabe

Die ZIP-Integrität, die SHA-256-Prüfsumme, die x64-Architektur aller
mitgelieferten Windows-Binärdateien sowie das Icon wurden geprüft.
Der Launcher startete unter Wine die mitgelieferte Python-Laufzeit auch aus
einem Pfad mit Leerzeichen und Umlaut. Der vollständige Probelauf wurde
unter Wine 10 durch fehlende Windows-Laufzeitfunktionen blockiert.
Die bestehende Suite mit 91 Tests bestand unter Linux. Der GUI-Probelauf
auf einem nativen Windows-Zielsystem steht aus.
