# PlanCheck für Windows x64

Die Windows-Ausgabe umfasst ein portables ZIP. Ab Version 1.0 kommt ein Installer für den aktuellen Benutzer hinzu. Nach vollständigem Entpacken des ZIP
startet `PlanCheck.exe` die Anwendung mit der mitgelieferten Python-Laufzeit.
Der Ordner `Beispiele` enthält ein synthetisches Planpaar. Die separate
Eine SHA-256-Datei ermöglicht die Prüfung jedes Downloads. Der Installer verwendet ab Version 1.0 standardmäßig `%LOCALAPPDATA%\Programs\PlanCheck`.

## Build nachbauen

Voraussetzungen sind Python ab 3.11 mit pip und Zig 0.15.2. Der Build kann auch unter
Linux erzeugt werden. Die Windows-Abhängigkeiten werden aus festgelegten
Wheels installiert. Das Skript prüft ihre SHA-256-Digests und den vom
NuGet-Paketserver veröffentlichten SHA-512-Digest für CPython.

```text
python tools/windows/build.py --zig /pfad/zu/zig
```

Das lokal erstellte, unsignierte ZIP und die Prüfsumme liegen danach in `dist`. Beim Bauen wird der für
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
$build = "C:\Test\PlanCheck-0.18-windows-x64-portabel"
& "$build\runtime\python.exe" -I -B tools\windows\smoke.py "$build"
```

Der Lauf öffnet beide Beispielpläne, zeigt den Vergleich in der GUI an,
speichert die Ergebnis-PDF und rendert sie mit PDFium zur Kontrolle
der beiden Änderungsfarben. Für die Abnahme auf dem Zielrechner gehören
auch das Starten per Doppelklick und ein Test mit eigenen CAD-PDFs dazu.

## GitHub-Build und Veröffentlichung

Der Workflow [PlanCheck Windows release](../.github/workflows/windows-release.yml)
baut die portable Ausgabe auf Linux und übergibt den entpackten Paketinhalt
als kurzlebiges Staging-Artefakt für die Übergabe an einen
Windows-Runner. Die Versionsnummer stammt aus `pyproject.toml`. Ein Push
eines passenden Tags (zum Beispiel `v0.17-rc.1` für eine Vorabversion) kann einen Release auslösen,
wenn sein Commit in `main` enthalten ist. Ein manueller Lauf auf `main` oder
ein Push auf `main` mit Änderungen am Workflow oder an `tools/windows`
erzeugt ein signiertes Test-Artefakt ohne GitHub-Release. Pull Requests
starten den Signierworkflow nicht. Schreibzugriff auf `main` und die
Erstellung von Release-Tags sollten auf Release-Verantwortliche beschränkt
sein.

Der Windows-Runner verwendet `CODE_SIGNING_PFX` und
`CODE_SIGNING_PASSWORD` ausschließlich im Signierschritt. Er importiert den
privaten Schlüssel ohne Exportfreigabe in den persönlichen Zertifikatsspeicher
des Runner-Benutzers. Der öffentliche Teil des selbstsignierten Zertifikats
wird für die Prüfung vorübergehend als vertrauenswürdige Stammzertifizierungsstelle
im Systemspeicher des temporären Runners hinterlegt. Das Skript entfernt die temporäre PFX-Datei, das importierte
Zertifikat samt privatem Schlüssel und den temporären Vertrauenseintrag.

SignTool signiert die selbst erzeugten EXE- und gegebenenfalls MSI-Dateien
außerhalb der mitgelieferten Laufzeit mit SHA-256 und einem RFC-3161-Zeitstempel
von DigiCert. Signiert wird `PlanCheck.exe`. Ab Version 1.0 wird auch die separat mit Inno Setup erzeugte Setup-EXE signiert. Sie enthält den bereits signierten Launcher. Für jede signierte
Datei erwartet der Workflow den Authenticode-Status `Valid`, einen
Zeitstempel und den Thumbprint
`68CEE60ACC07E3A03A48DEF96A79E603B20F4294` des Zertifikats von
Horn und Horn Ingenieure.

Erst nach erfolgreicher Signaturprüfung werden ZIP und Prüfsummen erstellt. Der
Windows-Probelauf prüft das entpackte ZIP und den PDF-Export. Ab Version 1.0 prüft er zusätzlich die stille Installation im Benutzerprofil und den PDF-Export der installierten Anwendung. Bei einem
Fehler stoppt der Workflow vor der Veröffentlichung. Das bereits veröffentlichte
ZIP eines älteren Releases bleibt wie veröffentlicht verfügbar.

Auf Arbeitsplatzrechnern hängt der Windows-Vertrauensstatus vom lokalen
Zertifikatsspeicher ab. Für den Status `Valid` muss das Unternehmen den
öffentlichen Teil des selbstsignierten Zertifikats als vertrauenswürdig
hinterlegen. Der Start der portablen Anwendung erfordert weiterhin
keine Installation und keine Administratorrechte.

## 0.18 · interner Test
Siehe [P.5](../CAD-Knowledge-Base/P5.md). Der geprüfte Ablauf steht in
.github/workflows/p5.yml. Das öffentliche Empfängerzertifikat diente ausschließlich
dieser Übertragung. Vor einer neuen Lieferung eigenen Empfänger konfigurieren.
Keine privaten Schlüssel einchecken. Die Beispiele unter tools/performance/p5
sind historische Einmalabläufe mit festen IDs. Nicht für neue Builds wiederverwenden.
