# PlanCheck 0.3 für Windows x64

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

Das ZIP und die Prüfsumme liegen danach in `dist`. Beim Bauen wird der für
PlanCheck unbenutzte Qt-QML-Ordner ausgelassen. Archivpfade dürfen inklusive
des äußeren PlanCheck-Ordners höchstens 160 Zeichen lang sein. Damit
bleibt Spielraum für den Zielordner beim Entpacken im Windows-Explorer. Mit `--wheelhouse` und
`--python-package` lassen sich bereits heruntergeladene Eingaben verwenden.
Die lizenzierten Bibliotheken bleiben als separate Dateien erhalten.
Hinweise dazu liegen im Paket unter `DRITTANBIETER.txt`.

## Paket prüfen

Nach dem Entpacken lässt sich der integrierte Probelauf vom Repository aus
mit der Python-Laufzeit der Windows-Ausgabe starten.

```powershell
$build = "C:\Test\PlanCheck-0.3-windows-x64-portabel"
& "$build\runtime\python.exe" -I -B tools\windows\smoke.py "$build"
```

Der Lauf öffnet beide Beispielpläne, zeigt den Vergleich in der GUI an,
speichert die Ergebnis-PDF und rendert sie mit PDFium zur Kontrolle
der beiden Änderungsfarben. Für die Abnahme auf dem Zielrechner gehören
auch das Starten per Doppelklick und ein Test mit eigenen CAD-PDFs dazu.

## Prüfungen bei der Veröffentlichung

Das Buildskript prüft ZIP-Integrität, Prüfsumme, x64-Architektur, Icon und
Archivpfade. Der Release-Workflow führt vor dem Veröffentlichen zusätzlich
den GUI-Probelauf unter Windows aus.
