# Flüssigere Planvorschau

Beim bisherigen Verschieben und Zoomen blieb nur der zuletzt
berechnete Ausschnitt mit 45 Pixel Vorlauf sichtbar. Außerhalb
dieses Ausschnitts zeigte die Vorschau weißes Papier. Änderungen
während des Renderns verwarfen das laufende Ergebnis vollständig.

Die Vorschau zeichnet jetzt eine Seitenübersicht als Grundebene.
Scharfe Kacheln werden im Hintergrund nachgereicht. Die zuletzt
passende Kachelstufe überdeckt die Übersicht, bis Kacheln der
aktuellen Stufe verfügbar sind. Der Rasterursprung pro Seite
bleibt beim Zoomen und Verschieben fest. PDFium rendert benachbarte
Kacheln möglichst gemeinsam. Drei Pixel Überstand und gemeinsame,
auf Gerätepixel gerundete Schnittkanten vermeiden sichtbare Spalten.

PlanCheck hält pro Vorschau maximal 24 MiB QImage-Daten im Cache.
Sichtbare Kacheln und die aktuelle Übersicht werden bei der
Verdrängung bevorzugt. Nach der sichtbaren Fläche werden bis zu
zwei Randkacheln vorbereitet. Pro Vorschau läuft jeweils ein
Hintergrundauftrag. Eine fertig gerenderte Kachel darf auch dann
in den Cache, wenn sie außerhalb des aktuellen Blickfelds liegt,
sofern Dokument und Darstellungszustand weiterhin gültig sind.
Der Cache trennt Dokumentrevision, Blatt, Graustufen,
Auswahlmarkierung und Auflösungsstufe. Ergebnisfilter und
Layerwechsel liefern jeweils eine eigene Dokumentrevision.

## Messung

Haus A, großes Vektorblatt mit rund 23.000 PDF-Elementen.
Zwei synchronisierte Vorschauen in einem Fenster mit 1440 × 900
logischen Pixeln. Linux, Qt offscreen. Simuliert wurden sieben
aufeinanderfolgende Zoomschritte im Abstand von etwa 17 ms und
zwanzig Positionsänderungen beim Verschieben im Abstand von etwa
18 ms. Nach jeder Phase wurde die Zeit vom Ende der
Eingabefolge bis zur scharfen Ansicht gemessen. Leere Bereiche
wurden als sichtbarer Blattanteil ohne verfügbares Vorschaubild
berechnet.

| Messwert | Vorher, 100 % | Jetzt, 100 % | Jetzt, 150 % |
| --- | ---: | ---: | ---: |
| Erste scharfe Ansicht | 0,43 s | 0,31 s | 0,32 s |
| Scharf nach schneller Zoomfolge | 0,30 s | 0,37 s | 0,34 s |
| Größter leerer Blattanteil beim Verschieben | 63,2 % | 0 % | 0 % |
| Scharf nach längerem Verschieben | 0,26 s | 0,25 s | 0,29 s |
| Scharf bei Rückkehr zum Ausschnitt | 0,28 s | 0,007 s | 0,016 s |
| Sichtbare Cache-Treffer bei Rückkehr | kein Kachel-Cache | 8/8 | 8/8 |
| Neue Kacheln beim Zoomen / Verschieben / Zurückkehren, beide Ansichten | 2 / 2 / 2 Renderausschnitte | 12 / 4 / 0 | 10 / 4 / 0 |
| Gemessene QImage-Cachebelegung beider Ansichten | kein Kachel-Cache | 19,7 MiB | 22,8 MiB |
| Spitzen-RSS des gesamten Prozesses | 148 MiB | 179 MiB | 193 MiB |

Die Zeiten sind Einzelläufe für diesen Testablauf. Der Cache
verhindert die leeren Bereiche und beschleunigt besonders die
Rückkehr. Beim erstmaligen scharfen Zoomen zeigte der Durchlauf
keine Verkürzung. Die Arbeitsspeicherwerte enthalten auch Qt,
PDFium und laufende Renderbilder. Die 24 MiB gelten nur für
gespeicherte QImages je Vorschau.

Die Tests prüfen den Cache-Treffer beim Zurückkehren, Verdrängung
nach tatsächlichen Bildbytes, Blatt- und Graustufenwechsel,
veraltete laufende Render-Ergebnisse, Klickmarkierungen und
PDFium-Kachelübergänge an einem gedrehten Blatt bei drei
Renderauflösungen. Die vorhandenen GUI-Tests decken außerdem
Layerzustände, Synchronisation, Ergebnisfilter und PDF-Export ab.
Der Benchmark lief in Linux. Ein interaktiver Windows-Lauf war
nicht Teil dieser Messung.
