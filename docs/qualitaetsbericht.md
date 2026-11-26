# PlanCheck – technischer Qualitätsbericht

## Umfang und Methode

Geprüft wurde die gesamte Verarbeitung von der PDF-Analyse über die
Normalisierung und Zuordnung bis zum gespeicherten Vektor-PDF. Der Lauf
erfolgte unter Linux x86-64 mit Python 3.12.14, pypdfium2 5.15.2,
PDFium 8149, pikepdf 10.18.2 und Shapely 2.2.0. Echte CAD-Exporte und ein
nativer Windows-Lauf waren für diese Messung nicht verfügbar.

Die acht synthetischen Paare enthalten Schalungsgrundrisse mit Wandkonturen,
Stützen, Deckenöffnung, geklippter Strichschraffur, Achsen und
Bemaßungsketten sowie Bewehrungsansichten mit Stablagen, Haken, Positions-
und Durchmesserangaben. Die Soll-Änderungen wurden aus den erzeugten
Zeichenoperationen vorgegeben. Der Runner gleicht Typ, Seite,
Änderungskategorie und gegebenenfalls Koordinaten sowie Eigenschaft ab.
Eine Meldung kann maximal einen Soll-Eintrag erfüllen.

Die Auswertung zählt als **korrekt** eine bestätigte Meldung mit passendem Soll.
Eine bestätigte Meldung ohne Treffer ist eine **Falschmeldung**. Ein offener
Soll-Eintrag zählt als **verpasst**. **Mehrdeutig** zählt offene Zuordnungen pro
Altobjekt separat. Alle 50 Fälle entsprechen hier dem vorgegebenen Soll.
Eine falsch als Entfernung und Hinzufügung klassifizierte Verschiebung zählt
daher als zwei Falschmeldungen und eine verpasste Verschiebung.

## Erkennungsleistung

| Prüfzeichnung | Geprüft | Korrekt | Falsch | Verpasst | Mehrdeutig |
| --- | --- | ---: | ---: | ---: | ---: |
| Schalung, Druckvariante | Halbierte PDF-Einheiten mit `/UserUnit` 2, Seitenrotation und umgekehrte segmentierte Linie | 0 | 0 | 0 | 12 |
| Schalung, Revision | Größeres Blatt, Verschiebung, Längenänderung, entfernte und neue Geometrie, Strich- und Farbänderungen | 5 | 0 | 0 | 12 |
| Bewehrung, Segmentierung | Kubische Kurve in getrennten Pfaden mit Richtungswechsel, wiederverwendete verschachtelte Stabformen | 0 | 0 | 0 | 0 |
| Bewehrung, Sichtbarkeit | Veränderte Clip-Grenze, Helvetica zu Courier, unsichtbare Texte und einfach ausgeschaltete Ebene | 2 | 0 | 0 | 0 |
| Bewehrung, Transparenz | Sichtbare Alpha-Änderung und Änderungen an einem vollständig transparenten Strich | 1 | 0 | 0 | 0 |
| Bewehrung, Gesamtversatz | Verschobene Stabhaken in wiederholten Formen, andere Typen vom Vergleich ausgeschlossen | 29 | 0 | 0 | 0 |
| Schalung, Duplikate | Überlagerte Striche an Bemaßungen und doppelte Zusatzlinie | 0 | 0 | 0 | 14 |
| Schalung, Versatzgrenzfall | Verschiebung von 24,7 mm bei einem Suchradius von 10 mm | 0 | 2 | 1 | 12 |
| **Gesamt** | | **37** | **2** | **1** | **50** |

Der Grenzfall ist als bekannte Abweichung im Fallmanifest erfasst. Der
Algorithmus meldet die beiden Stände außerhalb des Suchradius als hinzugefügt
und entfernt. Eine registrierte Blattzuordnung wäre für größere Verschiebungen
und unklar ausgerichtete Blätter nötig. Bei den Bemaßungen liegen
Hilfslinien und Maßstriche benachbarter Ketten aufeinander. PlanCheck lässt
diese Objektzuordnungen offen und erzeugt dafür keine farbigen Markierungen.

**81 automatisierte Tests bestanden.** Alle acht Ergebnis-PDFs wurden nach
dem Speichern mit PDFium erneut geöffnet
und gerendert. Die ursprünglichen Dateibytes wurden in den Tests gegen
Änderungen geprüft. Die bestehenden pixelbasierten Tests prüfen unter anderem
Änderungsfarben, Überlagerungen, Clipping innerhalb verschachtelter Formen
und alle 32 Teilmengen der fünf Ausgabefilter. Ein bestehendes Testpaar
verifiziert die optische Identität unterschiedlich segmentierter Linien per
exaktem Pixelvergleich. Beim Druckvariantenpaar wird die Gleichwertigkeit
in physischen Blattkoordinaten geprüft.

## Behobene Fehler und Optimierungen

- Separat gespeicherte, tangential anschließende Béziersegmente werden bei
  eindeutigem Anschluss und gleichem durchgezogenem Stil als eine Kurve
  verglichen. Der Export behält die kubischen Bézierbefehle.
- Sichtbar wirksame einfache Polygonclips werden auf die Vergleichsgeometrie
  angewendet. Verdeckte Teile lösen in diesen Fällen keine Markierung aus.
  Änderungen einer Clip-Grenze können damit als Geometrieänderung erscheinen.
  Der Export verwendet weiterhin die ursprünglichen Vektorbefehle und Clips.
- Der Vergleich erfasst PDF-Schriftnamen ohne variable Subset-Präfixe.
  Text und Schriftänderungen am gleichen Basispunkt lassen sich trotz
  geänderter Glyphenrahmen als Eigenschaften zuordnen, wenn Ausrichtung,
  Überlappung und Eindeutigkeit ausreichend sind.
- Nicht gemalte Textmodi, Alpha null bei Pfaden und Texten sowie einfache
  ausgeschaltete PDF-Ebenengruppen werden bei der Änderungserkennung
  berücksichtigt. Unterstützt werden eindeutig benannte OCG-Markierungen
  und deren Standardkonfiguration über `/BaseState`, `/ON` und `/OFF`.
- Exakt überlagerte Geometrien teilen sich räumliche Abfragen und
  Kandidatenlisten im Speicher. Ein Regressionstest prüft für 512 identische
  Linien genau eine Kandidatenabfrage und weiterhin 512 offene Zuordnungen.
  Der JSON-Writer serialisiert Datensätze direkt und umgeht die vollständige
  rekursive Kopie des Ergebnisbaums.

## Performance

Die A0-Blätter enthalten ein Raster aus Linien, wiederholte Form XObjects
mit Bögen, Maßlinien und Text. Jede Arbeitslast wurde einmal auf demselben
Linux-Worker gemessen. Analyse zählt beide PDFs. Vergleich verwendet die
bereits extrahierten Dokumente. Der PDF-Export lief in einem frischen
Prozess und enthält erneute Analyse, Vergleich und Schreiben. Die
abschließende Renderprobe bei 0,25-facher Auflösung liegt außerhalb der
Exportlaufzeit und innerhalb des gemessenen Prozess-RSS. Dateigrößen sind
dezimale MB. RSS wird in MiB angegeben.

| Objekte je A0-Blatt | Analyse | Vergleich | JSON schreiben | PDF-Export | Spitzen-RSS Vergleich / PDF | JSON |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.081 | 0,31 s | 0,68 s | 0,33 s | 1,13 s | 105,3 / 105,5 MiB | 12,9 MB |
| 32.081 | 1,49 s | 2,87 s | 1,23 s | 4,69 s | 283,6 / 283,4 MiB | 51,4 MB |
| 8.593, davon 512 deckungsgleich | 0,36 s | 0,65 s | 0,40 s | 1,10 s | 107,8 / 110,2 MiB | 18,2 MB |

Für diese Szenen bleiben die Zeiten bei vierfacher Objektmenge annähernd
proportional. Die 512 Duplikate vergrößern den JSON-Bericht, weil die
öffentliche Darstellung weiterhin jede mögliche Zuordnung aufführt.
Dichte, nur annähernd gleiche Objekte können mehr räumliche Vergleiche
erfordern. Die Werte sind synthetische Einzelmessungen und keine
Durchsatzgarantie für reale CAD-Zeichnungen.

## Grenzen und nächste Schritte

1. **Echte CAD-Paare als erste Abnahmestufe.** Die [CAD-Teststruktur](../qa/cad/README.md)
   nimmt lokale PDF-Paare und manuell annotierte Soll-Änderungen auf.
   Sinnvoll sind Exporte mehrerer Plotter, CAD-Versionen und Ebenenzustände.
   Die kleine synthetische Stichprobe erlaubt keine Übertragung der
   Trefferquote auf diese Daten. Ein Windows-Lauf sollte dieselben
   Regressionen sowie Dateizugriffe und native Abhängigkeiten prüfen.
2. **Blattregistrierung vor der Feinsuche.** Eine optional bestätigte
   Registrierung mit stabilen Vektorankern könnte globale Translation,
   abweichenden Zuschnitt und andere Blattzuordnungen abdecken. Dichte,
   wiederholte Geometrien müssen weiterhin als mehrdeutig erkennbar bleiben.
3. **Sichtbarkeit und Plotäquivalenz ausbauen.** Der Vergleich einfacher
   Clips betrachtet bei Strichen die Mittellinie. Strichbreite, Softmasken,
   Mischmodi, Überdeckung, komplexe Clip-Regeln, Form-`/BBox` sowie
   OCG-Mitgliedschaften, Objekt-`/OC` und automatische Ebenenregeln
   werden nur teilweise oder nicht rekonstruiert. Linien-Schraffuren sind
   abgedeckt, äquivalente Musterfüllungen, Raster-Schraffuren, zerlegte
   Glyphen und semantisch gruppierte Bemaßungen bleiben offen.
4. **Speicher und Bericht bei großen Stapeln begrenzen.** Seitenweise
   Verarbeitung könnte den RSS für Mehrblattpläne senken. Eine
   versionierte Referenz auf gemeinsame Kandidatengruppen könnte
   quadratische JSON-Listen bei vielen Überlagerungen vermeiden.
5. **PDF-Treue mit realen Quellen prüfen.** Für alte Textobjekte nutzt der
   Export bei Bedarf weiterhin angenäherten Ersatztext. Die Markierungen
   kombinieren gut erkennbare Farben mit den verfügbaren Vektorgeometrien.
   Native Sonderfarben, Masken und visuell äquivalente Schriftfragmentierung
   brauchen eigene Tests. Die bisherigen Tests zeigen keinen konkreten
   Integrationsbedarf für OpenCV.

## Reproduktion

```text
python -m qa.synthetic
python -m qa.run --exports ./qa-output --json ./qa-results.json
python -m qa.benchmark --json ./qa-performance.json
python -m qa.benchmark --count 8000 --duplicates 512
python -m pytest
```

[Prüfpaare](../examples/qa) · [Trefferdetails](qa-results.json) ·
[A0-Messwerte](qa-performance.json) · [Messwerte mit Duplikaten](qa-performance-duplicates.json)
