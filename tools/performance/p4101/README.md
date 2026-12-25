# Windows-Abnahme P.4.10.1

Ausschließlich interne Messdaten. Aus dem privaten Paket die Ordner p2 und p512 in ein leeres Arbeitsverzeichnis kopieren. In einer x64 Developer PowerShell mit aktivem Python und den Abhängigkeiten laut versions.txt sowie psutil arbeiten.

    git clone -b performance/p4101 Projekt.bundle neu
    git -C neu worktree add --detach ../alt 2e1c8e9
    .\neu\tools\performance\p410\validate.ps1 -Baseline .\alt -Candidate .\neu -Results .\Lauf01
    .\neu\tools\performance\p4101\selection.ps1 -Results .\Lauf01

Der zweite Lauf benötigt die beiden zuvor erzeugten DLLs. Er misst die erste scharfe Markierung bei laufender Vorbereitung mit derselben Auswahl wie unter Linux. Jede Zeile enthält Plan, Aktion, aktive Analyse, Start, Dauer und größte Pump-Pause in Sekunden, Paint- und Auftragsereignisse. Ergebnisdateien lokal behalten. Die ergänzenden Bedienprüfungen in ../p410/README.md gelten auch hier. Zusätzlich die Modulpfade im installierten Paket prüfen. Ohne Bibliothek arbeitet die Anwendung im Rückfallmodus.
