# Echte CAD-PDFs lokal prüfen

Ein Paar liegt in einem eigenen Unterordner. Die PDF-Dateien und Fallmanifeste
unter diesem Verzeichnis werden lokal gehalten und standardmäßig von Git
ignoriert. Die annotierten synthetischen Paare unter `examples/qa` zeigen
vollständige Beispiele.

```text
qa/cad/
  projekt-revision/
    alt.pdf
    neu.pdf
    case.json
```

Die Datei `case.json` definiert das unabhängig vom Algorithmus ermittelte Soll.

```json
{
  "id": "projekt-revision",
  "before": "alt.pdf",
  "after": "neu.pdf",
  "comparison": {"tolerance_mm": 0.1, "max_move_mm": 10, "exclude": []},
  "expected": [
    {"page": 1, "kind": "line", "category": "moved",
     "before_mm": [48.5, 24.2], "after_mm": [53.5, 24.2], "radius_mm": 0.5},
    {"page": 1, "kind": "text", "category": "properties_changed",
     "before_mm": [102.0, 34.0], "property": "font_name"},
    {"page": 2, "kind": "curve", "category": "uncertain",
     "before_mm": [205.0, 141.0]}
  ]
}
```

Anker sind die Mittelpunkte der Begrenzungsrahmen in Blattmillimetern. Der
Blattursprung liegt links unten nach Rotation und Zuschnitt. Der Standardradius
für den Treffer ist 0,5 mm. `before_mm`, `after_mm` und `property` sind
optionale Bedingungen. Bei Hinzufügungen wird nur `after_mm` verwendet,
bei Entfernungen und Mehrdeutigkeiten nur `before_mm`. Eine leere Soll-Liste
bedeutet keine erwartete Änderung. Markiere jede Mehrdeutigkeit separat, wenn
sie Teil des Solls ist. Alle sicher gemeldeten Änderungen ohne Soll-Treffer
werden als Falschmeldungen gezählt.

```text
python -m qa.run qa/cad --exports qa/cad/exports --json qa/cad/results.json
python -m pytest tests/test_qa.py
```

Pytest findet hinzugefügte Fälle automatisch und verlangt vollständige
Erkennung sowie keine unerwarteten Mehrdeutigkeiten. Der Runner kann jedes
Ergebnis-PDF speichern und erneut rendern. Der Bericht enthält Details zu
Falschmeldungen, fehlenden Treffern und Mehrdeutigkeiten.
