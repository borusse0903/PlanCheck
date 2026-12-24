# Private Windows-Abnahme · P.4.10

Teststand aus dem privaten Wiederherstellungsarchiv beziehen. In einem leeren NTFS-Arbeitsordner mit p2/01-Originale und den zehn vertraulichen PDFs arbeiten. Git-Bundle unter Windows in zwei getrennte Arbeitsbäume klonen. Neu ist performance/p410, alt ist 7b8e0b5. Die x64 Developer PowerShell mit aktiviertem Python-Umfeld und den Abhängigkeiten aus versions.txt sowie psutil verwenden.

    git clone -b performance/p410 Projekt.bundle neu
    git -C neu worktree add --detach ../alt 7b8e0b5
    .\neu\tools\performance\p410\validate.ps1 -Baseline .\alt -Candidate .\neu -Results .\Lauf01

Der Treiber kompiliert je Stand die lokale DLL, kontrolliert die Revision und führt pytest sowie je 120 Fensterläufe mit nativer Qt-Plattform aus. Die Ergebnisordner dürfen noch nicht existieren. Nicht alle Linux-Tests sind für Windows verfügbar. Fehler zuerst prüfen. Das Skript erstellt keine ausführbare Anwendung. Die Reihenfolge ist blockweise, für die Gegenprobe in umgekehrter Reihenfolge starten und die Ordnerbezeichnungen entsprechend zuordnen.

Einzelwerte und zusammengefasste Zeiten liegen je Stand unter actions.csv, summary.csv und percentiles.csv. Die jeweils fünfte, sechste, siebte und achte Prozessspalte im mem-Protokoll enthalten CPU, private Bytes, Handles und Threads. PSS und USS sind auf Windows Platzhalter, von der Bewertung ausschließen. Spitzenwerte gelten für den gesamten Prozesslauf. Kleine Stichproben erlauben keine verlässliche Aussage über seltene Ausreißer.

## Ergänzende Bedienabnahme

- Windows 10 und 11 x64 getrennt dokumentieren. GPU, Treiber, CPU, Netzbetrieb, Hintergrundlast und RAM festhalten. Je 100, 125, 150 und 200 Prozent Skalierung, SSD, freigegebenes Netzlaufwerk und Wechsel zwischen Monitoren prüfen.
- Während laufender Analyse mit Mausrad und Handwerkzeug navigieren, beide Fensterseiten synchronisieren, alle acht Ränder und Ecken testen, Layerzustände einschließlich Papierkorb ändern und die Oberfläche schließen.
- Extern Zeit bis zum sichtbaren scharfen Bild, ausgelassene Frames und Reaktion bei 60 Hz messen. 30 Minuten Normalbetrieb und 30 Minuten intensive Wechsel separat prüfen. 200 Wiederöffnungen, 100 Umschaltungen, 30 bis 2500 Prozent Zoom und Rückkehr zu 100 Prozent. Auf verwaiste Prozesse und gesperrte Dateien achten.
- Bei Stillstand vor Neustart Auftragskennung, Revision, Thread-Stacks, sichtbaren Ausschnitt und Cachezustand sichern. Originaldateien und Messungen ausschließlich intern ablegen.
- Produktivfreigabe erfordert darüber hinaus den CAD-Katalog, die Bildvergleiche und einen Test des späteren portablen Pakets einschließlich DLL-Suche und Worker-Start. Kein Release in dieser Phase.
