# Unabhängige Achsenprüfung

Entwicklungswerkzeuge ohne Import der Anwendung. Python 3.12 und Pakete aus requirements.txt in separater Umgebung verwenden. Alle Eingaben, Zwischenstände und Ausgaben sind vertraulich. In einem leeren privaten Arbeitsverzeichnis außerhalb des Repositorys mit einer **Kopie** des ausgepackten Prüfpakets arbeiten. Mehrere GB freihalten. Ohne Python-Optimierung ausführen, da Prüfschranken assert verwenden.

Beispiel für die Wiederholung in Bash. T bezeichnet den absoluten Werkzeugordner und R den absoluten Paketordner. Die Reihenfolge folgt den sortierten Originaldateien. Vorher im unveränderten Paket die SHA256SUMS.txt prüfen.

```bash
python "$T/test_audit.py"
python "$T/inventory.py" "$R"
for step in replay verify pixels render catalog recheck fine details; do
  python "$T/$step.py" "$R" {1..10} || exit 1
done
python "$T/object_bounds.py" "$R"
python "$T/conflicts.py" "$R"
python "$T/gaps.py" "$R" 7
python "$T/refine_clicks.py" "$R"
python "$T/validate.py" "$R"
python "$T/report.py" "$R"
```

| Schritt | Zweck, Eingaben und Ausgaben |
|---|---|
| inventory | Liest erste Seite jeder Datei in 01-Originale. Ressourcen, Zeichenereignisse und Übersicht nach 07-Berichte. Nur einseitige Quellen für diesen Ablauf. |
| replay | Prüft Quellhash und spielt manuell kuratierte Pxx.recipe aus 03-Sollgruppen nach 02-Referenz-PDFs. Nur freigegebene ganze Maloperationen. Kein universeller PDF-Parser. |
| verify | Prüft Seitendaten und vergleicht beide Zeichnungslisten nach MuPDF-Sequenz, Pfadgeometrie, Breite, Dash, Glyphen und Farbe. In check*.json müssen outside und missing leer und geometricDifferences null sein. |
| pixels | Vollbildvergleich bei 1,5 px/pt mit Korridor von drei Pixeln um approximierte Sollsegmente, Text- und Endmarkenboxen. Pixel-Dateien enthalten Plannummer, Differenzfläche und Außentreffer. |
| render | Erzeugt verdichtete Vorschau sowie lokale NumPy-Masken aus Referenzdifferenz und dunkler Originaltinte. Ein Lauf pro Paket, da Nummern als Cache-Schlüssel dienen. |
| catalog | Verknüpft Vektoren und Textspannen mit der privaten Zuordnung. Extrahiert Geometrie, SHA-Signaturen und Proben in Soll-*.json. Verwendet die Masken des vorherigen Schritts. |
| recheck, fine | Wiederholen fehlende Farbproben mit 6 bzw. 22 px/pt und aktualisieren die Einzelkataloge. Unbestätigte Sichtbarkeit ist kein Löschbeleg. |
| details | Rendert Ausschnitte aus Ausschnitte.json und Quellpunkte.json in 05-Konfliktfaelle. |
| object_bounds | Prüft überlieferte nullbasierte PDFium-Indizes auf der ersten Seite und transformiert ihre Objektgrenzen. Enthaltensein belegt keine Zeichentinte. |
| conflicts | Analysiert historische Punkte aus Quellpunkte.json gegen Textboxen und projizierte Originalstriche. Liefert Achsen-Konfliktkatalog.json. Fachliche Nachbewertung separat erhalten. |
| gaps | Liest die private Luecken.recipe für den angegebenen Blattindex. Prüft Achsfarbe zwischen zwei Zeichen und generiert Zusatzpruefungen.json und Ausschnitte bei 40 px/pt. |
| refine_clicks | Prüft den zentralen Pixel, wählt bei Bedarf einen anderen Parameter desselben Segments und legt ungeeignete Punkte in Reserve.json ab. |
| validate | Prüft Einzeldateien gegen schema.json, Mitgliedschaften, Klickpunkte, Rücktransformation und Masken. Schreibt Gesamtkatalog als Array der Einzelkataloge und Klicklisten. |
| report | Schreibt CSV aus dem Gesamtkatalog. Optional --manifest erst nach Abnahme einer neuen Kopie verwenden. Schreibt Manifest und SHA-256-Liste neu. |

## Neue Blätter und Grenzen

Erst Sollgeometrie visuell bestimmen. Pro Blatt ein JSON-Rezept mit index (ab 1), plan (neutraler Dateinamensbestandteil), sha256, offsets und groups anlegen. Gruppen enthalten id, note und Listen labels, rims, body, ends aus nullbasierten MuPDF-seqno. Eine Offsetzeile [s,t] ordnet ab s das Zeichenereignis j dem Index t+j−s der von replay.ops erfassten Mal- bzw. BT-Operatoren ohne ET zu. Jede Zuordnung einzeln am Strom und per Rückvergleich prüfen. Keine allgemeine Offsetannahme zwischen Bibliotheken. restoreBlack nur bei nachweislich schwarzer Textfüllung und fortwirkendem Textzustand.

Nur für vorgeprüfte Stream-Grammatik. Binäre Inlinebilder, Zeichenketten mit operatorähnlichen Tokens, Forminhalte, gemischte Pfade, Texte mit weiteren Farbwechseln oder mehrere Spannen je BT erfordern eigene Prüfung. Keine gemeinsamen Formressourcen ändern. Bei unbekannter Struktur stoppen. Leere Gruppenlisten erzeugen bytegleiche Kopien. Geometrieprüfung und visueller Abgleich bleiben erforderlich.

Koordinaten xy sind ungedrehte Punkte ab links oben, pdf ursprünglicher Benutzerraum, view gedrehte Punkte ab links oben. Matrizen [a,b,c,d,e,f] bilden (x,y) auf (ax+cy+e,bx+dy+f) ab. normal ist view geteilt durch sichtbare Breite bzw. Höhe, mm verwendet links unten im gedrehten Blatt und 25,4/72. Pixel = view × Zoom minus ganzzahliger Pixmap-Ursprung. Subpath bezeichnet zusammenhängende Folgen in der extrahierten Darstellung, identische aufeinanderfolgende Move-Punkte können zusammenfallen. seq und Segmentindex gelten nur für das untersuchte Original. Geometriesignaturen beziehen sich auf die gespeicherten Kontrollpunkte bzw. Zeichendaten.

required bezeichnet den zugeordneten Quellbestand. Sichtbarkeitsvorbehalte und unconfirmed gehen bei einer Bewertung vor. shared bezeichnet Mehrfachzuordnung im Arbeitskatalog, ambiguous eine ungeklärte Zuordnung. optional ist kein Ausweg für schwierige Geometrie. excluded wird im Gruppentext und durch Gegenproben beschrieben. Keine Kandidaten oder Prüfgruppen automatisch als Erfolg werten. Der Maskentest belegt Farbe im Nahbereich, keine eindeutige Trefferpriorität oder Eigentümerschaft.
