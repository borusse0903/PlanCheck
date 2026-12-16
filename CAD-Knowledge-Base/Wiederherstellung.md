# Sicherung und Entwicklungsentscheidungen

## Nachweisgrenze

Q · Basis 8a55e7ca905f3d7edc978c0ed640fc66098a277e mit 132 versionierten Dateien. Die frühere Bestandsaufnahme fand in der verfügbaren Kopie keine neueren Commits, Stashes, verwaisten Blobs oder zusätzlichen Worktrees mit dem gesuchten Stand. Die 27 damals sichtbaren Actions-Artefakte waren anhand ihrer Metadaten bekannten Commits zugeordnet. Dies erlaubt keine Aussage, ob alte Task-Speicher gelöscht wurden.

H · Kap. 30–31 nennen einen separaten Katalog, Erkennungs-, Gruppierungs-, Mathematik-, Integrations- und Qualitätsberichte, Grenzen, Quellen und eine ML-Strategie. Aus dem Dateinamen folgt keine implementierte Lernfunktion. Ebenfalls gesucht werden Pakete für Klickaudit, Übertragbarkeit, Enden, Achsen, Schraffurkonturen, Dämmung, Kodierung, Maßketten, Wandüberlagerung und Export. Originalbezeichnungen und Planbezug stehen ausschließlich in der privaten Anlage.

## Reihenfolge bei Rückkehr der Daten

1. P07-Paket priorisieren (H · 14.12.2026 20:34 UTC, 9.680.533 Bytes, 188 Einträge). Größe und Zahl sind Indizien. Original schreibgeschützt aufbewahren, SHA-256 bilden und mit unabhängigem Manifest abgleichen. Inhalt vor isolierter Entpackung auf absolute Pfade und Traversierung prüfen. Keine Dateien über den Arbeitsbaum kopieren.
2. Quellstand, Tests und Patchbasis gegen 8a55e7c und spätere Änderungen vergleichen. Sollgruppen.json und Katalog.json als Referenzen, Ergebnisse.json und Regressionen.json als Messungen, Klickprotokolle als punktweise Evidenz und Stand.sha256 als Integritätsnachweis behandeln. Referenzen niemals aus Ist-Ergebnissen erzeugen. Berichte, Screenshots und Messungen getrennt zuordnen.
3. Vollständigkeit von Originalplänen und separater Wissensbasis eigens prüfen. Historische und rekonstruierte Einträge per Fall-ID abgleichen. Widersprüche mit beiden Quellen bewahren. Keine stillen Ersetzungen. Unabhängige private Sicherung für nicht veröffentlichbare Daten verifizieren.

## Geplante Phasen · noch nicht begonnen

| Phase | Eingang und Priorität | Abschlussnachweis |
|---|---|---|
| 2 · Referenzen | Zuerst Originalpaket und unveränderte zehn Pläne P01–P10, dann P11 in beiden Revisionen und P12, alte Sollkopien und Klickprotokolle. Für Kodierungsvergleich zwei Exporte desselben CAD-Stands. | Versionierte Sollgruppen, geprüfte Transformationen und Gegenklicks. Ersatzkatalog ausdrücklich neu kennzeichnen. |
| 3 · Regeln | Erst Basisfehler reproduzieren. Kopfpaare und Randtakt vor Textlücken, echte Überdeckung separat. Danach Kurzmaße, Hochstellung, Punktfolgen, Wandknicke und Dämmung. | Pro Eingriff synthetischer Positiv- und Negativtest sowie Vergleich auf unverändertem Katalog. |
| 4 · Qualität | Filter, echte Wandänderungen und Übermarkierung zuerst, unabhängige Exportfamilien zurückhalten. | Getrennte Berichte für Klick, Vergleich und PDF-Ausgabe mit offenen Fällen. |
| 5 · Leistung | Kaltstart und sichtbar abgeschlossene Markierung messen, dann Hintergrundarbeit und Folgeklicks optimieren. | Windows-Prüfung, gültige Signierkonfiguration und Paketinhalt nach ausdrücklicher Build-Freigabe. |

## Versionssicherung

Branch recovery/cad-knowledge-base. Öffentliche Dokumentation und AGENTS.md gemeinsam versionieren. Der [Workflow](../.github/workflows/windows-release.yml) beschränkt Branch-Pushes auf main und ausgewählte Build-Pfade, daneben bestehen Versions-Tags und manuelle Auslösung. Ein Dokumentationsbranch ist keine Release-Freigabe. Keine vertraulichen Rohdaten in Git. Nach jeder Sicherung lokalen Commit mit der Remote-Referenz vergleichen. ZIP mittels Prüfsumme nach externer Ablage verifizieren. Eine lokale Downloadmöglichkeit allein ist keine unabhängige Sicherung.
