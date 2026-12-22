# PlanCheck

PlanCheck liest technische Vektor-PDFs und exportiert ein strukturiertes Inventar
der Pfade, Texte und Bilder. Die Analyseengine ist von der Kommandozeile und vom
JSON-Format getrennt.

## Installation und Nutzung

Python 3.11 oder neuer. Unter Windows empfiehlt sich Python x64.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[test]"
.venv\Scripts\python -m plancheck "Plan.pdf" "Plan.json"
.venv\Scripts\python -m pytest
```

Unter Linux lauten die entsprechenden Aufrufe `python3 -m venv .venv` und
`.venv/bin/python`. Die Analyse ist auch über
`plancheck.analyze_pdf(path)` nutzbar. Diese API akzeptiert optional ein Passwort
und eine maximale Formtiefe. `plancheck.write_json(document, path)` schreibt
das Modell als UTF-8-Datei.

## Datenmodell

- `model.py` definiert PDF-unabhängige Datentypen. `extract.py` liest das
  Dokument mit PDFium und die Seiteneinheit mit pikepdf. `json_export.py` und
  `cli.py` bilden die Ausgabeschicht.
- Das JSON-Einstiegsobjekt enthält `schema_version` und `pages`. Seiten sind
  ab 1 nummeriert. `object_path` enthält die ab 0 gezählten PDFium-Objektindizes
  von der Seite bis zum Element. Wiederverwendete Formen ergeben getrennte
  Vorkommen. Die Indizes gelten nur für die aktuelle Analyse.
- Pfade enthalten `move`-, `line`- und `cubic`-Segmente. Bei kubischen
  Kurven stehen die beiden Kontrollpunkte vor dem Endpunkt. Ein Segment kann
  einen Teilpfad schließen. Flächen sind gefüllte Pfade. Die Füllregel
  (`nonzero` oder `evenodd`) bestimmt, wie Teilpfade und Löcher wirken.
  Eine PDF-Füllung schließt offene Teilpfade implizit.
- Koordinaten liegen im unrotierten PDF-Seitenraum mit x nach rechts und y nach
  oben. Der ursprüngliche Ursprung bleibt erhalten. Die Seitenrotation wird
  separat gespeichert. Ein Koordinatenwert in Blatteinheiten entspricht
  `user_unit / 72` Zoll pro Einheit. Ein CAD-Maßstab ist daraus allein nicht
  ableitbar. Text- und Bildvierecke liegen ebenfalls im Seitenraum.
- Die affine Matrix eines Elements bildet aus seinem lokalen Raum in den
  Seitenraum ab. Strichbreiten, Dash-Werte und Schriftgrößen sind die von
  PDFium gelieferten lokalen Werte. Null als Strichbreite steht für einen
  Haarstrich. Ein leeres Dash-Array kennzeichnet einen durchgezogenen Strich.
  Fehlende oder nicht anwendbare Eigenschaften erscheinen als JSON-`null`.
- Bildobjekte enthalten Pixelmaße, Filter und Platzierung. Die JSON-Datei
  enthält keine eingebetteten Bilddaten.

## Bekannte Einschränkungen

- Die Geometrie beschreibt PDF-Zeichenobjekte. Einfache Clip-Pfade werden
  mit erfasst und eindeutige ausgeschaltete OCG-Markierungen übersprungen.
  Maskierung, Überdeckung, komplexe Ebenenzustände und Annotationen bleiben
  außerhalb des vollständigen Sichtbarkeitsmodells. Nicht unterstützte Objekttypen und lokal fehlgeschlagene
  Extraktionen erscheinen in den Seitenwarnungen.
- Pfad-Bounding-Boxes sind konservativ, insbesondere bei verschachtelten
  Drehungen und Scherungen. Sie sind keine exakten Kurvenextrema und
  berücksichtigen den sichtbaren Ausschnitt nicht. Originalfarbräume und
  komplexe Muster werden nicht rekonstruiert. RGBA-Werte stammen aus PDFium.
- Textobjekte entsprechen PDF-Schriftausgaben. Die Engine rekonstruiert keine
  visuelle Lesereihenfolge und betreibt keine OCR. Vektorisierte Buchstaben
  erscheinen als Pfade. Für Linien, Kurven und Flächen werden keine fachlichen
  CAD-Objekte rekonstruiert.
- Die Analyse rastert keine Seiten. Das Dokumentmodell und seine JSON-Darstellung
  werden jedoch im Speicher aufgebaut. Große Objektzahlen benötigen entsprechend
  Speicher. Tiefer als 32 Form-Ebenen wird standardmäßig nicht traversiert.
  PDFium kann schon vorher interne Parsing-Grenzen anwenden. Aufrufe durch
  PlanCheck sind innerhalb eines Prozesses serialisiert.
- Die Bearbeitungstests sind Machbarkeitsproben. Komplexe Grafikzustände,
  gemeinsam genutzte Ressourcenketten und die allgemeine Zuordnung zwischen
  PDFium-Objekten und PDF-Operatoren bleiben offene Aufgaben für einen PDF-Editor.

## Bearbeitungstests

`tests/test_editing.py` erstellt ein Vektor-PDF mit direkten Pfaden und zwei
Platzierungen derselben Form. Die Tests öffnen das gespeicherte Ergebnis erneut.
Für die erfolgreichen Bearbeitungen prüfen sie die Vektorobjekte und die
gerenderte Ausgabe.

| Test | Beobachtung mit pypdfium2 5.15.2 und pikepdf 10.18.2 |
| --- | --- |
| PDFium, direkte Seitenpfade | Umfärben und Entfernen bleiben nach `gen_content()` und `save()` erhalten. |
| PDFium, Pfade in geteiltem Form XObject | PDFium meldet Erfolg im geladenen Dokument. Nach dem Öffnen der gespeicherten Datei sind die ursprünglichen Pfade und Farben wieder vorhanden. |
| pikepdf, ausgewählte Forminstanz | Eine Kopie des Form-Streams erhält die neue Farbe und enthält den entfernten Pfad nicht mehr. Ein geänderter `Do`-Aufruf nutzt die Kopie. Die zweite Platzierung verwendet weiterhin das Original. PDFium bestätigt beides nach dem Speichern. |

Für die Tests werden PDFs lokal erzeugt. Ein Lauf unter Windows und eine
Leistungsmessung mit realen großformatigen Tragwerksplänen stehen aus.

## Zwei PDF-Stände vergleichen

```powershell
.venv\Scripts\python -m plancheck compare "Alt.pdf" "Neu.pdf" "Vergleich.json" --tolerance-mm 1 --max-move-mm 10
```

Mit `--exclude text --exclude image` werden beispielsweise Texte und Bilder
aus dem Vergleich ausgeschlossen. Die Option kann für `line`, `curve`, `area`,
`text` und `image` unabhängig gesetzt werden. Diese Filter bestimmen die
Vergleichsmenge vor der Kandidatensuche. Der JSON-Export schreibt sämtliche
Ergebnisse dieser Prüfung. Der bisherige Analyseaufruf bleibt verfügbar.
Reine Änderungen der Strich-, Füll- oder Textfarbe in Vektorobjekten werden
beim Vergleich ignoriert. Transparenz und Bildpixel bleiben Teil der Prüfung
für die jeweils aktivierten Elementtypen.

Explizite PDF-Musterfüllungen mit `/PatternType 1` bilden den Typ `hatch`.
Standardmäßig bleiben sie im Ergebnis sichtbar. In der Desktop-Oberfläche
ist der Schraffurvergleich standardmäßig aktiv. In der Kommandozeile
aktiviert `--compare-hatches` den Vergleich, und
`--hide-excluded hatch` blendet ausgeschlossene Schraffuren auch im Export aus.
Regelmäßige schmale Schraffurstreifen aus waagerechten oder senkrechten
Strichen zwischen zwei Randlinien werden ebenfalls als `hatch` gruppiert.
Gerahmte, rechteckig geclippte Materialmuster werden ebenfalls gruppiert.
Die Randlinien bleiben separat. Andere Strichschraffuren bleiben Einzelgeometrie.
Der Vergleich behandelt Umriss und Muster getrennt. Er markiert bei gleichem
Muster die hinzugekommene Fläche rot und die entfallene Fläche gelb.
Bei einer Musteränderung wird die gesamte neue Fläche rot markiert.
Bei Kachelmustern berücksichtigt der Vergleich Zellstream, Zellgrenzen,
Wiederholungsabstände und den linearen Teil der Mustermatrix. Die Verschiebung
des Musters in dieser Matrix bleibt ohne Auswirkung. Anders segmentierte
Zellstreams können als Eigenschaftsänderung erscheinen. Bei erkannten
gerahmten Strichmustern bewertet PlanCheck Richtungen, Abstände und
durchgezogene beziehungsweise unterbrochene Linienfamilien.

Bemaßungen (`dimension`) sind standardmäßig vom Vergleich ausgeschlossen
und bleiben im Ausgabeplan. `--compare-dimensions` aktiviert den Vergleich,
`--hide-excluded dimension` blendet erkannte Maße im Ergebnis aus. Die
Erkennung erfasst horizontale und vertikale Ketten mit gerader Maßlinie,
Schrägstrichen, Hilfslinien und lesbaren PDF-Maßzahlen auf Seitenebene.
Weitere Darstellungen bleiben bei Linien oder Texten. Beim Ausblenden
bleiben die Positionen nachfolgender Texte erhalten. Maßtext wird unsichtbar
gesetzt und kann im PDF weiterhin extrahierbar sein.

Die öffentliche Python-API besteht aus `compare_pdfs(alt, neu, options)` und
`compare_documents(alt, neu, options)`. `ComparisonOptions` hält Toleranz,
maximale Verschiebung und ausgeschlossene Typen. Bei einem Vergleich bereits
extrahierter Dokumente muss `analyze_pdf(..., image_digests=True)` verwendet
worden sein, damit Bildinhalte zugeordnet werden können. Der PDF-Direktvergleich
berechnet die Fingerabdrücke automatisch, wenn Bilder eingeschlossen sind.

### Normalisierung und Zuordnung

- Seiten werden nach ihrer Reihenfolge gepaart. Jedes Blatt hat links unten
  seinen Ursprung, x nach rechts und y nach oben. Koordinaten beziehen sich auf
  die PDFium-Seitengrenzen nach Anwendung der Seitenrotation. Die Skalierung aus
  `/UserUnit` liefert physische Millimeter auf dem Blatt.
- Linien werden richtungsunabhängig verglichen. Zusammenhängende, hinreichend
  kollineare Striche mit gleichem durchgezogenem Stil werden bei eindeutigen
  Fortsetzungen zusammengeführt. Die Verbindungstoleranz beträgt ein Viertel
  der Vergleichstoleranz, höchstens 0,025 mm. Die resultierende Linie referenziert alle beteiligten
  PDF-Objekte. Kubische Kurven werden für den Vergleich adaptiv approximiert.
  Stetig anschließende Kurven verschiedener PDF-Objekte können bei
  eindeutigem Anschluss und gleichem durchgezogenem Stil vereinigt werden.
  Gefüllte Pfade werden nach ihrer Füllregel in Flächen mit gegebenenfalls
  vorhandenen Löchern überführt. Ein konturierter, gefüllter Pfad kann sowohl
  Flächen- als auch Strichelemente erzeugen.
- Der Vergleich prüft zuerst geometrisch gleichwertige Elemente innerhalb von
  standardmäßig 1 mm auf dem Blatt. Mehrere gleichwertige Vorkommen werden
  eins zu eins abgeglichen. Echte Eigenschaftsänderungen bleiben sichtbar. Für die
  verbleibenden Elemente sucht er gleich geformte Kandidaten innerhalb der
  maximalen Verschiebung. Formtreue Kandidaten (bis 0,1 mm nach Abzug des
  Versatzes) haben Vorrang vor gröberen Treffern. Bei Textverschiebungen
  muss der Textinhalt übereinstimmen. Ein eindeutig zugeordneter Strich kann verbundene
  Linien und Kurven auflösen, wenn sie am gemeinsamen Endpunkt anschließen
  und denselben Versatz stützen. Zusätzlich können ein beidseitig eindeutiger
  formtreuer Treffer auf derselben PDF-Ebene oder eine eindeutig verschobene
  Gruppe verbundener Striche die Zuordnung auflösen. Danach sucht er nahe,
  ähnlich große Kandidaten mit
  veränderter Geometrie. Mit `--max-move-mm 0` lässt sich die Suche nach
  Verschiebungen ausschalten. Mehrere Kandidaten oder mehrere Ansprüche auf
  denselben Kandidaten bleiben ohne eindeutigen geometrischen Zusammenhang unsicher.
  Stil oder Reihenfolge entscheiden solche Konflikte nicht. Verschiebungen und
  Formänderungen sind geometrische Heuristiken, auch wenn die Zuordnung in
  ihrer Suchstufe eindeutig ist.
- Durchgezogene, kollinear anschließende Striche auf derselben PDF-Ebene
  werden auch bei verschiedenen Strichstärken zu einer Linie verbunden.
  Die jeweiligen Stricheigenschaften werden abschnittsweise verglichen und
  für die Vektormarkierungen verwendet. Bei eindeutig zugeordneten, geraden
  Linien mit gemeinsamem Verlauf markiert der Export bei Längenänderungen
  nur Endstücke oberhalb der geometrischen Toleranz. Der gemeinsame Abschnitt
  bleibt in der gewählten Planfarbe. Getrennte, geklippte und
  überlappende Striche mit unterschiedlichen Eigenschaften bleiben separat.
  Auf PDF-Ebenen für Außenwände werden auch deckende Überzeichnungen
  derselben Kante bei gleichem Strichstil zusammengefasst. Liegt eine Kante
  in beiden Plänen nahezu exakt auf demselben Verlauf, hat sie Vorrang vor
  einer benachbarten Kante innerhalb der Blatttoleranz. Bei konkurrierenden
  Längenänderungen kann ein gemeinsamer Eck- oder Laibungsanschluss die
  Zuordnung bestätigen.
- Gerade gestrichelte Linien, Punktlinien und Strichpunktlinien können als
  zusammenhängende Linien verglichen werden. PlanCheck wertet einfache
  PDF-Strichmuster direkt aus. Bei getrennten horizontalen oder vertikalen
  Strichen prüft es Layer, Farbe, Linienstärke, Linienkappe und eine
  wiederkehrende Folge. Eine längere Lücke unterbricht die Folge. Im Vergleich
  bleiben Gruppen mit passendem Musterträger im anderen Plan erhalten. Eine
  regelmäßige Folge ab acht sichtbaren Strichen kann auch ohne Gegenstück
  als Linie bestehen bleiben. Zeigt der andere Plan auf demselben Layer nahe
  dem Träger passende Einzelstriche, werden die Fragmente weiter einzeln
  verglichen. Quellobjekte bleiben für den
  Vektor-PDF-Export referenziert. Ein kleiner Versatz entlang desselben
  Trägers kann bei rekonstruierten Enden als geänderter Musterursprung
  erscheinen. Komplexe Muster, schräge zerlegte Linien und einzelne
  gefüllte Punktsymbole werden vorerst weiter als Einzelgeometrie behandelt.
- Die Vorschlagsuche nutzt pro Elementtyp einen räumlichen Shapely-STRtree für
  die rechte Revision. Teurere Geometrievergleiche finden nur unter räumlich
  passenden Kandidaten statt. Shapely liefert außerdem Polygonoperationen und
  den diskreten Hausdorff-Abstand. NumPy wird als Shapely-Abhängigkeit bezogen
  und im Anwendungscode nicht direkt verwendet. Stark überlagerte Elemente
  oder viele identische Kandidaten können weiterhin quadratische Arbeit und
  große Kandidatenlisten verursachen.

### Aufbau des Vergleichs-JSON

Seiten haben getrennte `before_elements` und `after_elements`. Jede Seite
hat eigene IDs pro Revision. `object_paths` verweisen auf die Objekte der
Analyseengine, `bounds_mm` gibt die normalisierte Begrenzung an, und
`properties` enthält die verglichenen Eigenschaften.

`changes` enthält `unchanged`, `added`, `removed`, `moved`,
`geometry_changed`, `properties_changed` und `uncertain`. Eine Verschiebung
kann zusätzlich geänderte Eigenschaften in `changed_properties` melden, ebenso
eine Formänderung. Bei `moved` enthält `displacement_mm` den Verschiebungsvektor.
`geometric_heuristic` markiert die beiden heuristischen Kategorien. Bei
`uncertain` geben `reason` und `candidate_after_ids` den Konflikt an.
`after_id` bleibt dabei leer. Die betreffenden Alternativen werden nicht
zusätzlich als sichere Hinzufügungen oder Entfernungen gemeldet.
`before_warnings` und `after_warnings` enthalten Analyse- und
Normalisierungswarnungen. Warnungen können auf unvollständige Ergebnisse hinweisen.

### Grenzen des ersten Vergleichs

- Bei eingefügten, umsortierten oder neu ausgerichteten Blättern wird die
  Seitenzuordnung nicht automatisch korrigiert. Globale Verschiebungen,
  Maßstabsänderungen und unterschiedliche Zuschnitte erfordern gegebenenfalls
  eine spätere Registrierung. Der Vergleich arbeitet in Blattmaßen.
- Eine Änderung außerhalb der Verschiebungs- oder Ähnlichkeitsgrenzen kann
  als Entfernung und Hinzufügung erscheinen. Wiederholte Symbole und
  überlagerte Duplikate können mehrdeutig bleiben. Geometrische Nähe beweist
  keine fachliche Objektidentität.
- Unterstützt werden eindeutige, annähernd kollineare Fortsetzungen mit
  durchgezogenem Stil. Überlappende Teilstücke, verzweigte Liniennetze,
  nicht tangentiale Kurvenanschlüsse, nachträglich polygonisierte Kurven und
  aus mehreren Pfaden zusammengesetzte Flächen werden nicht allgemein vereinigt.
- Komplexe Strichmuster über mehrere Teilsegmente, sichtbare Ecken und
  Grafikzustände werden nur teilweise erfasst. Bei einzelnen geraden
  Strichen berücksichtigt der Vergleich die richtungsabhängige Dash-Phase.
  Bei komplexeren Pfaden können Darstellung und verglichene Stile auseinanderfallen.
  Die Geometrie gekrümmter Pfade und Flächen wird mit einer numerischen
  Approximation verglichen.
- Text wird nach extrahiertem Inhalt, Schriftname und Platzierung verglichen.
  Geänderte Schriften am gleichen Textursprung können als Eigenschaftsänderung
  erkannt werden. Unterschiedliche Fragmentierung bleibt ein Grenzfall. Bildinhalte werden anhand dekodierter Pixel verglichen.
  Masken, Bildüberlagerungen und visuell unerhebliche Unterschiede durch
  erneute verlustbehaftete Kompression können zu abweichenden Ergebnissen führen.
- Beide Dokumentmodelle und das Vergleichsergebnis werden im Speicher gehalten.
  Der JSON-Writer serialisiert das Modell direkt.
  Ein synthetischer Linux-Lauf mit 20.000 Linien je Blatt erkannte 19.990
  unveränderte und zehn verschobene Linien. Einlesen und Vergleich dauerten
  rund 2,3 Sekunden, bei rund 189 MiB maximalem Prozess-RSS. Die JSON-Ausgabe
  war nicht Teil der Messung. Reale Zeichnungssammlungen wurden noch nicht
  vermessen.
- Für Windows x64 und CPython 3.12 wurden Binärpakete aller
  Laufzeitabhängigkeiten aufgelöst und heruntergeladen. Die Tests liefen
  unter Linux. Ein nativer Windows-Lauf steht aus.

## Vektorbasiertes Ergebnis-PDF

```powershell
.venv\Scripts\python -m plancheck export-pdf "Alt.pdf" "Neu.pdf" "Ergebnis.pdf" --plan-colors grayscale --exclude text --exclude image --hide-excluded image
```

Der Export verwendet die Seiten des neuen Plans mit deren Seitenrahmen, Rotation,
`/UserUnit` und PDF-Ressourcen. Alte Seiten ohne Gegenstück erhalten eine
Ergebnisseite im alten Blattformat. Die Quelldateien bleiben erhalten. Der
bisherige JSON-Vergleich ist weiterhin über `plancheck compare` aufrufbar.
Die Python-Schnittstelle lautet
`export_pdf_result(alt, neu, ziel, comparison=..., options=...)`. Ihr Bericht
enthält die Anzahl der markierten und der unsicheren Änderungen sowie Warnungen.

| Einstellung | Wirkung |
| --- | --- |
| `--new-color "#E60000"` | Eigene Farbe für hinzugefügte Elemente und neue Darstellungen |
| `--old-color "#FFC000"` | Eigene Farbe für entfernte Elemente und alte Darstellungen |
| `--plan-colors original\|black\|grayscale` | Originalfarben, Schwarz oder Graustufen für den Basisplan |
| `--exclude line\|curve\|area\|text\|image` | Typ vom Vergleich ausschließen. In der Ausgabe folgt er weiterhin den Planfarben. |
| `--hide-excluded line\|curve\|area\|text\|image` | Einen vom Vergleich ausgeschlossenen Typ auch aus der PDF entfernen. |

Beide Filteroptionen sind wiederholbar. Im Beispiel bleibt Text in Graustufen
erhalten, während Bilder entfernt werden. Geometrische Toleranz und Suchradius
werden wie beim JSON-Vergleich mit `--tolerance-mm` und `--max-move-mm` gesetzt.

PDFium liefert die Vergleichsgeometrien, die Positionen verschachtelter
Vorkommen und zugängliche Clip-Pfade. Pikepdf erhält den neuen Basisplan und
schreibt bei Bedarf dessen Farb- und Zeichenoperatoren um. Für gemeinsam
verwendete Form XObjects werden die Ressourcen im jeweiligen Kontext
bearbeitet. Die Änderungsmarkierungen liegen in einer separaten Vektorform
über dem Basisplan. Hinzugefügte und entfernte Pfade erhalten die jeweilige
Änderungsfarbe. Bei Verschiebungen, Geometrie- und Eigenschaftsänderungen sind
beide Stände markiert. Linien und Kurven behalten die Strichstärke ihres
jeweiligen Plans. Bei deckungsgleichen Linien kann der neue Strich den alten
verdecken. Zum Prüfen des alten Stands die neuen Markierungen ausblenden. Flächen bekommen einen farbigen Umriss und
eine durchscheinende Füllung. Text und Bilder werden durch farbige Rahmen
markiert. Unsichere Zuordnungen bleiben ohne Markierung und werden vom CLI
gemeldet.

### Grenzen des PDF-Exports

- Der Basisplan behält in der Regel seine Schriftressourcen, Vektorpfade,
  Clipping-Operatoren und Transparenz. Wird bei einem gemischten Pfad nur
  ein Segmenttyp entfernt, können sich Strichanschlüsse und Dash-Phasen ändern.
  Das Ausblenden von Text entfernt auch die Wirkung von Text als Clip-Maske.
  Annotationen, Formularfelder, Schattierungen und Muster sind von den
  Elementfiltern nur eingeschränkt abgedeckt.
- Für markierte Pfade werden die Linien und kubischen Bézierkurven als
  Vektoren geschrieben. Die Markierung verwendet eine Mindeststrichbreite
  und einen zusätzlichen Rand für Altgeometrie. Komplexe Strichtransformationen,
  Blendmodi und Masken werden für die Markierung nur teilweise rekonstruiert.
  Einfache polygonale Clip-Pfade von Objekten und ihren übergeordneten
  Formen werden übernommen. Komplexe Clips können Warnungen auslösen.
  Die Clipping-Wirkung von Form-`/BBox`, optionalen Ebenen und Textmasken
  wird für die Markierungen nicht allgemein rekonstruiert.
- Alter Text wird bei Bedarf als durchsuchbarer Ersatztext in Helvetica
  mit angenäherter Platzierung und WinAnsi-Zeichensatz ergänzt. Die alte
  Schriftdatei und exakte Glyphenpositionen werden dabei nicht übernommen.
  Alte Bilder werden aus dekodierten Bilddaten ergänzt. Farbprofile,
  Masken und Sonderfarbräume solcher Bilder können dabei abweichen.
- Graustufen und Schwarz verwenden die üblichen Gerätefarben. Vorhandene
  Rasterbilder bleiben Bildobjekte und werden bei Bedarf in Graustufen
  oder im Modus Schwarz binär umgesetzt. ICC-, Sonderfarben, komplexe
  Muster, Schattierungen und Farbschlüsselmasken können unverändert bleiben.
  Die Seiten selbst werden nicht gerastert.
- Markierungen liegen über den Seiteninhalten. Kreuzungen oder vollständig
  deckungsgleiche komplexe Markierungen können sich lokal weiterhin
  überdecken. Annotationen werden vom PDF-Betrachter gegebenenfalls darüber
  gezeichnet. Bestehende digitale Signaturen gelten nach dem Export nicht
  für die neu erzeugte Datei.

### Synthetische PDFs zur Sichtkontrolle

| Fall | Alt | Neu | Ergebnis |
| --- | --- | --- | --- |
| Änderungen mit überlagerten Linien und Flächen | [Alt](examples/pdf-export/aenderungen-alt.pdf) | [Neu](examples/pdf-export/aenderungen-neu.pdf) | [PDF](examples/pdf-export/aenderungen-ergebnis.pdf) |
| Verschobene Instanz einer verschachtelten, wiederverwendeten Form | [Alt](examples/pdf-export/form-instanz-alt.pdf) | [Neu](examples/pdf-export/form-instanz-neu.pdf) | [PDF](examples/pdf-export/form-instanz-ergebnis.pdf) |
| Graustufen, individuelle Änderungsfarben, Bild ausgeblendet und Text behalten | [Alt](examples/pdf-export/planfarben-filter-alt.pdf) | [Neu](examples/pdf-export/planfarben-filter-neu.pdf) | [PDF](examples/pdf-export/planfarben-filter-ergebnis.pdf) |

Die automatisierten Exporttests öffnen und rendern die gespeicherten PDFs
erneut. Sie prüfen unter anderem alle 32 Kombinationen der fünf Ausgabefilter,
die Planfarbmodi, die Überlagerung beider Änderungsfarben, Clipping und
wiederverwendete Formen. Die Exporttests liefen unter Linux.


## Qualitätssicherung

Die [CAD-nahen synthetischen PDFs](examples/qa) decken Schalung, Bewehrung,
Druckvarianten, Verschiebung, Ebenen, Clips und Transparenz ab. Jedes Paar
hat ein JSON-Manifest mit unabhängig definiertem Soll. Mit `python -m qa.run`
lässt sich die Erkennungsleistung auswerten. `--exports VERZEICHNIS` speichert
und rendert die Ergebnis-PDFs erneut. Echte CAD-Paare können lokal in die
[CAD-Teststruktur](qa/cad/README.md) aufgenommen werden.

Der [technische Qualitätsbericht](docs/qualitaetsbericht.md) enthält die
Trefferauswertung, Performancewerte, Grenzen und Reproduktionsbefehle.

## Desktop-Oberfläche PlanCheck 0.15

```powershell
py -3.12 -m pip install -e ".[gui,test]"
py -3.12 -m plancheck.gui
```

Die [GUI-Dokumentation](docs/gui/README.md) enthält Bedienung, Screenshots,
den Abgleich mit den Vorlagen sowie die geprüften Plattformen.

## Portabler Windows-Build

Der [Windows-Build-Leitfaden](docs/windows-build.md) beschreibt die
verpackte Version PlanCheck 0.15, den reproduzierbaren Build und den Probelauf.
