# Windows-Abnahme P.4.10.2

Ausschließlich interne Messdaten. Aus dem privaten Paket die Ordner p2 und p512 in ein leeres Arbeitsverzeichnis kopieren. In einer x64 Developer PowerShell mit aktivem Python und den Abhängigkeiten laut versions.txt sowie psutil arbeiten.

    git clone -b performance/p4102 Projekt.bundle neu
    git -C neu worktree add --detach ../alt 39f52bb
    .\neu\tools\performance\p410\validate.ps1 -Baseline .\alt -Candidate .\neu -Results .\Lauf01
    .\neu\tools\performance\p4102\selection.ps1 -Results .\Lauf01

Der zweite Lauf benötigt die beiden zuvor erzeugten DLLs. Er misst die erste scharfe Markierung bei laufender Vorbereitung mit derselben Auswahl wie unter Linux. Jede Zeile enthält Plan, Aktion, aktive Analyse, Start, Dauer und größte Pump-Pause in Sekunden, Paint- und Auftragsereignisse. Ergebnisdateien lokal behalten. Die ergänzenden Bedienprüfungen in ../p410/README.md gelten auch hier. Zusätzlich die Modulpfade im installierten Paket prüfen. Ohne Bibliothek arbeitet die Anwendung im Rückfallmodus.

Im Ordner Lauf01 die Zeit der ersten scharfen Markierung mit python ../neu/tools/performance/p4102/first.py auswerten. Im CSV bezeichnet sheet 0 die Gesamtserie. Die zweite Zeit schließt die Wartezeit bis zur inaktiven Analyse ein. Bei vorzeitig abgeschlossener Analyse die Messung getrennt prüfen.

status.py erfasst den aktuellen Python-Testprozess. Für die portable Anwendung in einer zweiten PowerShell während einer Auswahl die tatsächlich geladenen Module der beteiligten Prozesse abfragen und die SHA-256-Werte mit der kontrollierten DLL abgleichen.

    Get-Process -Name 'PlanCheck*','python*' -ErrorAction SilentlyContinue | ForEach-Object {
        $pidNumber = $_.Id
        $_.Modules | Where-Object ModuleName -Like '*probe*.dll' | ForEach-Object {
            [PSCustomObject]@{ ProcessId=$pidNumber; File=$_.FileName; SHA256=(Get-FileHash $_.FileName).Hash }
        }
    }

Ein fehlender Eintrag ist kein Nachweis aktiver Beschleunigung. Nur vertrauenswürdige, lokal gebaute DLLs verwenden. Ein geladenes Modul belegt keine Ausführung jeder einzelnen Funktion. Der aktuelle Release-Workflow stellt die Erweiterung nicht automatisch bereit. Wiederöffnung unter gleichbleibender Last und paarweise prüfen, bei Stillstand vor Neustart Revision, sichtbare Fläche, Timer, Aufträge, Speicher und Handles sichern.
