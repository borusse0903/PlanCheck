# PlanCheck 0.17 – Desktop-Oberfläche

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
| Größenänderung | Beim Ziehen an allen vier Fensterrändern und vier Ecken unter Windows unterbindet PlanCheck das versetzte Kopieren des alten Fensterinhalts und bündelt die Aktualisierung des gesamten Fensters. Ausstehende Zeichenaufträge werden spätestens beim nächsten Ziehschritt oder Loslassen verarbeitet. |
| Hover | PlanCheck zeigt beim Überfahren von Bedienelementen keine Tooltips an. Die Hoveranimationen von Startbutton, drei Werkzeugen und beiden Uploadfeldern dauern jeweils 300 ms. Bei den Uploadfeldern dunkelt nur der Hintergrund mit einem kühlen Grauton bei 15 % Deckkraft ab. Text und Symbole behalten ihre Deckkraft. |
| Zoom | Start bei 100 %. Die Schritte betragen von 30 bis 100 % zehn, bis 500 % je 25, bis 1000 % je 50 und bis 2500 % je 100 Prozentpunkte. |
| Planauswahl | Dateifelder, Tausch und der rote Vergleichsknopf liegen oberhalb der beiden Planvorschauen. Die Einstellungen sind im Startmenü erreichbar. Die Layer-Leiste zeigt die in den PDFs benannten Ebenen (OCGs) nach Namen zusammengefasst. Auge, Kästchen und Papierkorb wirken auf diese Ebenen. |
| Ergebnis | Zusammengeführter Plan links, Abweichungen mit Farbfeld und Sprungziel rechts, Sichtbarkeitsschalter unten. Die Ansicht zeigt „Hinzugekommen“ und „Entfallen“. Bei bestätigten Verschiebungen und Änderungen gibt es je einen Eintrag für die alte und die neue Darstellung. Unsichere Zuordnungen bleiben intern. |
| Farben und Typografie | Die Bedienelemente verwenden die Rot-, Anthrazit- und Grauabstufungen der Vorlagen. Änderungsmarkierungen verwenden die Engine-Vorgaben `#E60000` und `#FFC000`. Die Oberfläche bevorzugt Segoe UI. Die Linux-Aufnahmen verwenden die vor Ort verfügbare Ersatzschrift. |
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
den Zeiger bis maximal 2.500 %. Die Hand verschiebt die Ansicht per linker Maustaste. Mit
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
Im **Pfeilmodus** wählt ein Klick das vorderste getroffene Element in Plan A
oder Plan B. Unter **Einstellungen → Markierte Elemente** lässt sich die Farbe der Auswahl
ändern. Sie gilt auch für die Flächenmarkierung von Bildern. Die Layerliste scrollt zur passenden Zeile und zeigt
dort ein Auge ohne Pupille in der gewählten Farbe. Bei erkannten Musterlinien markiert ein Klick auf einen einzelnen Strich
die gesamte Linie mit ihren sichtbaren Strichen und Punkten. Solche Linien
bleiben im Elementtyp **Linien**. Ein Klick auf einen Bestandteil einer
erkannten Maßkette färbt ihre Maßlinie, Endzeichen, Maßhilfslinien und
Maßzahlen rot. Parallele und getrennte Maßketten bleiben einzeln auswählbar.
Ein Klick auf ein Segment eines erkannten Kreises markiert den gesamten
Umriss. Kreise gehören zum Elementtyp **Kurven**.
Zeichen und Wörter auf derselben Grundlinie werden bei passender Schrift und
kleinem Abstand zu einem Text zusammengefasst. Ein Klick markiert den gesamten
Text. Spalten mit größerem Abstand bleiben getrennt auswählbar.
Ein Klick auf eine freie Stelle hebt die
Auswahl auf. Die Auswahl gilt nur für die Vorschau. Text und Bilder werden
über ihre Objektumrisse getroffen. PDF-Anmerkungen und komplexe kombinierte
Ebenenregeln sind bei der Einzelauswahl nur eingeschränkt unterstützt.

Unter **Einstellungen** gibt es den Elementtyp **Schraffuren**. Der Vergleich
ist standardmäßig eingeschaltet und **In Ausgabe behalten** ist aktiviert.
Beim ersten Start mit dem neuen Standard schaltet PlanCheck den
Schraffurvergleich auch in bestehenden Profilen einmalig ein.
Die Einstellung gilt für explizite PDF-Kachelmuster und erkannte schmale
Schraffurstreifen sowie gerahmte Musterfelder mit gemeinsamem rechteckigem
Clipping. Ein Klick auf einen Musterstrich oder Punkt markiert das Muster
des Felds. Randlinien bleiben separat. Andere
Strichschraffuren bleiben Einzelgeometrie. Beibehaltene Musterzellen
behalten im Vektor-Export zunächst ihre Originalfarben.
Ist der Schraffurvergleich aktiviert, markiert PlanCheck bei gleichem Muster
nur die geänderte Fläche. Eine neue Musterart färbt die gesamte neue
Schraffurfläche rot. Der Musterursprung allein zählt dabei nicht als Änderung,
wenn er aus der PDF-Mustermatrix oder der erkannten Strichfamilie hervorgeht.

Der Elementtyp **Bemaßungen** ist standardmäßig vom Vergleich ausgeschlossen
und bleibt in der Ausgabe. Erkennt PlanCheck eine Kette mit gerader
horizontaler oder vertikaler Maßlinie, Schrägstrichen und lesbaren Zahlen,
gelten ihre zugeordneten Linien und Texte als Bemaßung. Maße mit anderen
Endzeichen, mehrzeiligen Angaben oder in verschachtelten Form XObjects
werden noch nicht zuverlässig erkannt.

Bei neuen GUI-Einstellungen sind auch **Bilder**, **Flächen** und **Texte** vom
Vergleich ausgenommen und in der Ausgabe enthalten. Bereits gespeicherte
Vergleichsfilter werden übernommen.

Die Einstellung **Planfarben** wirkt beim Übernehmen auf beide Planvorschauen
und beim Vergleich auf den Grundplan der Ergebnis-PDF. In Schwarz werden
reguläre Vektorobjekte und Texte schwarz. **Grau** verwendet den festen
Farbton `#BBBBBE` für Linien und reguläre Vektorfarben. Weiße und nahezu weiße Füllungen bleiben in Schwarz und Grau weiß,
damit hinterlegte Maßzahlen und Achsbeschriftungen lesbar bleiben.
Bilder erscheinen in Grau in Graustufen. **Graustufen** rechnet
die Originalfarben nach Helligkeit um. Die Vorschau in Schwarz und
Graustufen ohne aktive Layer-Markierung wird zusätzlich monochrom gerendert, damit
auch Sonderfarbräume und PDF-Anmerkungen keine Restfarben zeigen.
Bei aktiver roter Layer-Markierung oder im Vektor-Export können spezielle
PDF-Farbräume und Anmerkungen ihre Originalfarbe behalten.

Das **Kästchen** steuert den Vergleich für gleichnamige Ebenen beider Pläne.
Eine vom Vergleich ausgeschlossene Ebene bleibt im neuen Plan der Ergebnis-PDF.
Der **Papierkorb** schließt die zugehörigen Ebenen beider Pläne vom Vergleich und von der Ergebnis-PDF aus. Beim Aktivieren blendet er die Ebenen in der Vorschau aus und sperrt das ausgegraute Auge. Das Sammelauge berücksichtigt ausschließlich ungesperrte Ebenen. Erneutes Klicken nimmt den Ausschluss zurück und blendet die Ebene nur in den Plänen wieder ein, in denen sie zuvor sichtbar war. Der Papierkorb verändert keine Eingabedatei.
Zusammengesetzte Ebenenregeln (OCMD) und Textblöcke, die eine ausgewählte
Ebenengrenze überschreiten, können einen gefilterten Export verhindern.


In allen vier Planfarbvarianten erhalten neue und entfernte Änderungsumrisse
eine weiße Kontur von 0,18 mm je Seite. PlanCheck zeichnet zuerst die weißen
Konturen und anschließend die farbigen Markierungen. So bleiben Kreuzungen
und Ecken verbunden. Die Kontur gehört zur jeweiligen Änderungsebene.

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

### Gestaffeltes Öffnen

Bei Originalfarben ohne Hervorhebung lässt sich ein Blatt bereits bewegen und vergrößern, während PlanCheck die Ebenenzuordnung prüft. Sobald die Prüfung abgeschlossen ist, erscheinen die Bedienelemente für die Ebenen. Die erste Änderung kann bei komplexen Zeichnungen länger dauern, weil die Vorschau den Planrahmen auch beim Ausblenden schützen muss. Ein Dokumentwechsel verwirft veraltete Vorschauaufträge.

Einzeln oder als Gruppe ausgewählte Elemente erhalten in beiden Planvorschauen eine weiße Kontur von 0,18 mm je Seite unter der Markierungsfarbe. Die Kontur skaliert mit dem Zoom. Auch ganze markierte Layer erhalten diese Kontur unter der roten Hervorhebung. Sie erscheint ausschließlich in der Vorschau.
