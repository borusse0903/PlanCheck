# Schraffuren in der Klickauswahl

Die Untersuchung trennt vor der Implementierung folgende Gruppen. Die Pläne
haben jeweils eine Seite. Angaben zu Exportketten stammen aus den PDF-Metadaten.

| Rolle | Exportkette | Dateien |
| --- | --- | --- |
| Entwicklung | Allplan / Adobe PDF Library | 4570-HORN, GKZ, S003a |
| Entwicklung | PScript / Acrobat Distiller | FNB2 |
| Bekannte Regression | PDFCreator | Haus A |
| Zurückgehaltene Exportkette | Archicad / PDFTron | FWG, IGSB, GST, H2 |
| Bekannte Projektfamilie, separates Blatt | Archicad / PDFTron | RBK U2 |
| Bekannte Regressionen außerhalb der ZIP | Weitere Planstände | RBK A/B, D14195 August 2026 |

Für Haus A sind der diagonale Wandstreifen bei `(1217, 387–400)` und
die benachbarte gestrichelte Linie bei `(768, 437)` im Bezugssystem
4500 × 3183 als Kontrollen festgelegt. Für RBK A liegen Sollstellen bei
der Mauerwerkswand ab `(884,53 mm, 940,23 mm)` und der Stütze ab
`(303,38 mm, 643,83 mm)`, jeweils in PlanCheck-Blattkoordinaten.
Die getrennten Legendenschraffuren in D14195 liegen bei x ≈ 656 mm
und y ≈ 493–569 mm. Dies sind bereits bekannte Fälle.

Die exakten synthetischen Sollflächen stehen in `qa/hatch_pilot.py`.
Zwei Flächen mit gemeinsamem Rand teilen einen PDF-Sammelpfad, haben
aber getrennte Sollgruppen. Ein Wandknick, Öffnungen zwischen getrennten
Flächen sowie die niedrige Wiederholungszahl in einer kleinen Stütze
prüfen andere geometrische Bedingungen.

## Verfahren

Der Pilot sucht eine Fläche aus geschlossenen geraden Konturen,
stärkeren verbundenen Umrisslinien oder aus dem Beschneidungspfad des
geklickten Strichs. Er misst die Abstände quer zur Strichrichtung und
prüft die Abdeckung entlang der Träger innerhalb der Fläche. Eine
gemischte Schraffur muss eine wiederkehrende Folge aus ausgefüllten
und unterbrochenen Trägern zeigen. Die Folge wird aus der Fläche abgeleitet.
Originalsegmente werden mit ihren PDF-Referenzen im Seitencache hinterlegt.
Bei einem wirksamen Clip wird nur der sichtbare Teil markiert.

Bereits erkannte Gruppen und native PDF-Füllmuster verwenden die bestehende
Auswahl. Der Pilot ergänzt die Klickauswahl im Hintergrund vorbereiteter
Vorschauseiten. Die Suche nach einer zusätzlichen Fläche erfolgt bei Bedarf
und ihr Ergebnis wird wiederverwendet. PDF-Vergleich und Ergebnisexport
verwenden weiterhin die bisherige Normalisierung.

## Exakt bewertete synthetische Fälle

In der Tabelle bezeichnet die Zahl die je Klick korrekt markierten
Sollstriche. Auf die geprüften fremden Striche wurde zusätzlich separat
geklickt. Die abschließende Bewertung vergleicht Endpunkte geometrisch
mit 0,015 pt Toleranz, damit binäre PDF-Koordinaten an einer Dezimalgrenze
keine falschen Fremdstrich-Counts auslösen.

| Fall | Sollgruppe | Vorher | Pilot |
| --- | ---: | --- | --- |
| Mauerwerksstreifen mit Knick, aus einzelnen Konturlinien | 16 | 1 je Klick | 16 je Klick |
| Kleine gedrehte Stütze, Entwicklung | 3 | 1 je Klick | 3 je Klick |
| Nachbarflächen mit gleichem durchgezogenem und gestricheltem Muster, Sammelpfad | 14 und 14 | 1 je Klick | 14 je Klick, getrennt |
| Zwei Wandabschnitte mit Öffnung dazwischen | 8 und 7 | 1 je Klick | 8 und 7 je Klick, getrennt |
| Geschlossene Kontur mit Innenöffnung | 14 | 1 je Klick | 14 je Klick |
| Ungesehene Dreierfolge aus zwei durchgezogenen und einem unterbrochenen Träger | 22 | 1 je Klick | 22 je Klick |
| Gestrichelte Linie und gleichmäßig angeordnete Stufen | 7 Striche der Linie, Stufen einzeln | richtig | richtig |

Die neuen synthetischen Sollgruppen waren vollständig und enthielten in
den geprüften Klicks keine Fremdstriche. Bei gemischten Gruppen wurde auch
der Mittelteil eines unterbrochenen Trägers angeklickt. Zusätzliche GUI-Tests
prüfen einen schrägen PDF-Clip und eine native PDF-Musterfüllung neben einer
einfarbigen Füllung.

## Klickstichprobe der zehn PDFs

Alle Ausschnitte liegen auf Seite 1. Pixelkoordinaten beziehen sich auf
eine auf 1800 Pixel Breite gerenderte Übersicht. Haus A verwendet das
bekannte Bezugssystem 4500 × 3183. Wo kein segmentgenaues Soll für
einen ganzen Realplan-Zug vorliegt, zeigen die Werte das tatsächliche
Auswahlresultat, nicht die Vollständigkeit des Zugs.

| PDF | Zwei Klickpunkte | Vorher | Pilot |
| --- | --- | --- | --- |
| FWG | (148,173), (151,185) | gleiches Einzelobjekt | unverändert |
| FNB2 | (912,770), (916,781) | gleiches Einzelobjekt | unverändert |
| Haus A | (1217,386.8), (1217,400.42) | identische 53 Striche | identische 53 Striche |
| 4570-HORN | (725,360), (726,390) | je ein Strich | 399 Striche, zweiter Klick weiterhin einzelner Strich |
| IGSB Schule | (1241,538), (1242,578) | zwei Einzelobjekte | erstes Einzelobjekt, zweite Auswahl 231 Striche |
| GKZ | (253,770), (255,796) | kein Treffer | unverändert |
| GST | (254,218), (269,225) | zwei Einzelobjekte | unverändert |
| H2 | (552,827), (561,846) | gleiches Einzelobjekt | unverändert |
| RBK U2 | (141,1205), (161,1225) | gleiches Einzelobjekt | unverändert |
| S003a | (1580,624), (1596,626) | bestehende Gruppierungen mit 7 und 5 Strichen | unverändert |

Im 4570-HORN-Schnitt lieferten vier zusätzliche Stichklicks auf
verschiedene Mitglieder dieselben 399 Striche aus 14 PDF-Objekten.
Der gerenderte Ausschnitt zeigt die rote Markierung im schraffierten
Wandstreifen. Die Gegenprobe in Haus A wählt weiterhin die zehn
Striche der gestrichelten Linie. Im RBK-Plan A blieben die bekannte
Mauerwerksgruppe mit 57 und die Stützengruppe mit fünf Strichen bei
verschiedenen Klicks jeweils konsistent.

In der IGSB-Schule lieferten drei weitere Klicks auf die erkannte Gruppe
dieselben 231 PDF-Segmente. Der gerenderte Ausschnitt zeigt, dass die
Auswahl vor dem unteren Wandknick endet. Der Fall zählt deshalb als
Teiltreffer auf einem zurückgehaltenen Realplan. In beiden D14195-Ständen
blieben die elf getrennten Legendenschraffuren jeweils einzeln auswählbar.
Die Sichtprüfung und die Klickstichprobe zeigen verschiedene PDF-Strukturen,
belegen aber keine durchgängige Realplan-Abdeckung.

## Zeitmessung und Grenzen

Im GUI-Lauf unter Linux war die Haus-A-Vorschau nach 3,37 s vorher und
3,21 s nachher sichtbar. Die Hintergrundaufbereitung endete nach 11,31 s
vorher und 11,19 s nachher. Der anschließende Klick auf die vorhandene
Wandschraffur dauerte 0,34 s beziehungsweise 0,38 s. Das sind
Einzelmessungen und kein Nachweis einer Beschleunigung. Die außergewöhnlich
große IGSB-Seite benötigte in der separaten Klickstichprobe ohne warmen
Seitencache in beiden Ständen rund eine Minute.

Gekrümmte offene Begrenzungen, wechselnde Strichfamilien im selben
Bereich und unvollständig sichtbare Umrisse bleiben schwierige Fälle.
Der Pilot gruppiert geraden Strichinhalt und unterstützt gemischte
Muster aus tatsächlich unterbrochenen Teilpfaden. Daher muss vor einer
Übernahme in den Vergleich für weitere Realpläne die vollständige
Fläche einschließlich ihrer Öffnungen, Materialwechsel und Übergänge
annotiert und gegen beide Planstände geprüft werden. Der Nachweis einer
korrekten Vorschaugruppe allein reicht dafür nicht.

```bash
QT_QPA_PLATFORM=offscreen python qa/hatch_pilot.py
QT_QPA_PLATFORM=offscreen python qa/hatch_pilot.py --extra
QT_QPA_PLATFORM=offscreen python qa/hatch_pilot.py --development --house "/pfad/Haus A.pdf"
```
