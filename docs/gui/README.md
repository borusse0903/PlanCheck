# PlanCheck 0.3 – Desktop-Oberfläche

## Start unter Windows x64

```powershell
py -3.12 -m pip install -e ".[gui,test]"
py -3.12 -m plancheck.gui
```

Nach der Installation steht auch `plancheck-gui` als Starteinstieg zur
Verfügung. Das GUI-Extra installiert PySide6 Essentials mit Qt Widgets
und Shiboken. Die bisherige PlanCheck-Kommandozeile bleibt separat nutzbar.

## Abgleich mit den beiden Vorlagen

| Bereich | Umsetzung und Abweichungen |
| --- | --- |
| Fensterrahmen | Die Titelleiste verwendet denselben dunklen Farbverlauf wie die Kopfzeilen von Plan A, Plan B und Layer. Sie enthält die rotweiße Wortmarke und die Fensterknöpfe. Unten links öffnet das bereitgestellte PlanCheck-Originalsymbol das Startmenü. |
| Planauswahl | Dateifelder, Tausch, roter Vergleichsknopf und Einstellungen liegen oberhalb der beiden Planvorschauen. Die Layer-Leiste zeigt die in den PDFs benannten Ebenen (OCGs) nach Namen zusammengefasst. Auge, Kästchen und Papierkorb wirken auf diese Ebenen. |
| Ergebnis | Zusammengeführter Plan links, Abweichungen mit Farbfeld und Sprungziel rechts, Sichtbarkeitsschalter unten. Bei Verschiebungen und Änderungen gibt es je einen Eintrag für die alte und die neue Darstellung. Unsichere Zuordnungen erscheinen grau in der Liste und bleiben im PDF ohne farbige Markierung. |
| Farben und Typografie | Die Bedienelemente verwenden die Rot-, Anthrazit- und Grauabstufungen der Vorlagen. Änderungsmarkierungen verwenden die Engine-Vorgaben `#D32F2F` und `#FFC000`. Die Oberfläche bevorzugt Segoe UI. Die Linux-Aufnahmen verwenden die vor Ort verfügbare Ersatzschrift. |
| Dialoge und Skalierung | Die Referenzen enthalten keinen geöffneten Dialog. Der Einstellungsdialog verwendet dieselbe Typografie und Farbpalette. Datei- und Farbauswahl verwenden Qt-Dialoge mit plattformabhängiger Darstellung. Bei geringer Fensterbreite werden Fußleistenbeschriftungen gekürzt oder ausgeblendet. Blattnavigation erscheint bei mehrseitigen PDFs. |

Aufnahmen der laufenden Oberfläche mit unabhängig erzeugten Beispielplänen.
Die ersten beiden Bilder haben jeweils 1.680 × 895 Pixel. Die Abweichungsliste
des Beispielvergleichs enthält drei neue und zwei entfernte Elemente.

- [Planauswahl](planauswahl.png)
- [Vergleichsergebnis](ergebnis.png)
- [Einstellungen](einstellungen.png)

## Bedienung

Das PlanCheck-Symbol öffnet oberhalb der Fußleiste das Startmenü mit
„Neuer Vergleich“, „Einstellungen“, „Über PlanCheck“ und „Beenden“.
Wer Einstellungen aus der Ergebnisansicht ändert, gelangt zurück zur
Planauswahl, um den Vergleich mit den neuen Einstellungen zu starten.

Die Ordnersymbole öffnen die PDFs. Beide Dateifelder akzeptieren auch
Dateien per Drag-and-drop in das Auswahlfenster. Das Mausrad zoomt um
den Zeiger. Die Hand verschiebt die Ansicht per linker Maustaste. Mit
der mittleren Maustaste funktioniert das Verschieben in beiden Modi.
Das gestrichelte Rahmensymbol passt das Blatt ein. Im Modus
`Nebeneinander` kann Zoom, Bildausschnitt und Blattwechsel synchronisiert
werden. Das Zielsymbol in der Ergebnisliste zentriert die Abweichung.

Die Einstellungen trennen den Vergleich von der Ausgabe. Ein vom
Vergleich ausgeschlossener Typ bleibt in der Ergebnis-PDF, solange er in
der Ausgabe behalten wird. Die Elementfilter stehen in den Einstellungen.

Gleichnamige Ebenen erscheinen in einer gemeinsamen Zeile. Das **Auge** schaltet ihre Sichtbarkeit in beiden Planvorschauen. Bei gemischter Sichtbarkeit zeigt es nur den Umriss und blendet beim Klick alle zugehörigen Ebenen ein.
Sichtbare Inhalte ohne PDF-Ebenenzuordnung erscheinen gesammelt in der
zusätzlichen Zeile **Ohne Ebenenzuordnung**. Auge, Kästchen und Papierkorb
wirken auch auf diese Gruppe.
Ein Klick auf den Namen markiert die Layerzeile sowie die sichtbaren zugehörigen
Zeichenobjekte in beiden Vorschauen rot. Ein zweiter Klick hebt die Markierung auf.
Die Hervorhebung gilt nur für die Vorschau. PDF-Anmerkungen und direkt gemalte
PDF-Verläufe können ihre Originalfarbe behalten.
Das **Kästchen** steuert den Vergleich für gleichnamige Ebenen beider Pläne.
Eine vom Vergleich ausgeschlossene Ebene bleibt im neuen Plan der Ergebnis-PDF.
Der **Papierkorb** schließt die zugehörigen Ebenen beider Pläne vom Vergleich und von der Ergebnis-PDF aus. Erneutes Klicken nimmt die Auswahl zurück. Der Papierkorb verändert keine Eingabedatei.
Zusammengesetzte Ebenenregeln (OCMD) und Textblöcke, die eine ausgewählte
Ebenengrenze überschreiten, können einen gefilterten Export verhindern.


Die beiden Farbkästchen in der Ergebnisansicht steuern die Vorschau.
`Ergebnis (PDF)` speichert die vollständige Vektor-PDF mit allen beim
Vergleich ermittelten sicheren Markierungen. Die übrigen Exportfilter
und Farboptionen gelten weiterhin. `Neuer Vergleich` im Startmenü führt zur Auswahl
zurück und behält das zuletzt ausgewählte Paar. Farben, Filter,
Darstellungsmodus, Synchronisierung, Fenstergeometrie und der letzte
Ordner werden mit QSettings gespeichert.

Tastaturkürzel für Plan A und B sind Strg+O und Strg+Umschalt+O. Strg+Enter
startet den Vergleich, Strg+S speichert das Ergebnis, Strg+0 passt das
Blatt ein und Strg+, öffnet die Einstellungen.

## Technische Prüfung und Grenzen

- Qt-Worker übernehmen Analyse, Vergleich, Vorschau und Dateiausgabe.
  Sie verwenden die gemeinsame Sperre der Engine für alle PDFium-Aufrufe.
  Die Qt-Vorschau rendert den sichtbaren Bereich als Bitmap mit einem
  Budget von rund 3,2 Millionen Pixeln pro Vorschau. Die exportierte
  Datei stammt aus dem Vektor-Export der Engine.
- Die Ergebnisfilter erzeugen temporäre Vorschauvarianten im Hintergrund.
  Die erste Umschaltung kann bei komplexen Plänen ähnlich lange dauern
  wie der Vergleich. Weitere Umschaltungen auf bereits erzeugte
  Varianten verwenden dieselbe temporäre Datei.
- Die automatisierten Tests decken echte PDF-Vorschauen, synchronen Zoom,
  Verschieben, ein kompaktes Fenster, einen A0-Ausschnitt, Einstellungen,
  Hintergrundarbeit, Fehlermeldungen, das Tauschen der Pläne und die
  Erzeugung und Speicherung einer Vektor-Ergebnisdatei ab. Dieselben
  GUI-Tests wurden mit Qt-Skalierung 100 % und 150 % unter Linux ausgeführt.
- Alle benötigten Windows-x64-Binärpakete konnten für CPython 3.12
  aufgelöst und heruntergeladen werden. Die native Windows-Darstellung
  und ein Windows-Installationslauf stehen noch aus. Die visuellen
  Aufnahmen wurden mit dem Qt-Offscreen-Plattformplugin erstellt.
- Für die Planinhalte gelten weiterhin die Grenzen der Analyse und des
  PDF-Exports aus der [Projekt-README](../../README.md).
