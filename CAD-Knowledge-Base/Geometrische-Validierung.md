# Geometrische Validierung vor einer Bestandsmessung

## Bestätigte Befunde

Ein Unterpfad der Länge null kann mit runder Kappe als Punkt erscheinen. Sichtbarkeit muss nach Transformation, Beschnitt und allen späteren Zeichenoperationen ermittelt werden. Ist die Farbe schon im Ausgangsplan ähnlich, kann ein schwacher Farbwechsel trotz zugehöriger Geometrie auftreten. Antialiasing kann bei Auflösungswechsel einzelne Restpixel erzeugen oder entfernen. Solche Pixel sind keine robuste eigene Klickfläche.

Ein Kopf kann über einen Polygoneckpunkt dezentral angeschlossen sein. Eine eindeutige Kerngruppe kann trotz konkurrierender Endmarke geprüft werden. Trenne Endmarken von der Körpergeometrie. Bei gemeinsamer Teilstrecke Quelloperation und Eigentümer getrennt erfassen. Gleiche Bezeichnung, gleiche Flucht oder gemeinsame Endpunkte beweisen weder Identität noch eine Fehlverbindung.

## Prüfverfahren

Vergleiche Original, isolierte Tinte, Auslassung, zwei kontrastierende Prüffarben vor den Folgeoperationen und Isolation ohne lokalen Clip. Halte andere Zustände konstant. Getrennte Unterpfade können selektiv entfallen, bei verbundenen Pfaden sind Kappen und Verbindungen erneut zu prüfen. Bei Formobjekten die Instanzmatrix berücksichtigen. Keine pauschale Textsubstitution für unbekannte Inhaltsströme. Kontrolliere zusätzliche, durch die Probe verursachte Änderungen. Eine überdeckende Objektbox allein genügt nicht.

Bei Maßzahlen Farbflächen, freie Zwischenräume und historische Auswahlabsichten getrennt prüfen. Die Schriftbox kann leere Bereiche einschließen. Ein nachgewiesener Kernfarbpunkt garantiert keine eindeutige Auswahl innerhalb eines größeren Toleranzkreises.

## Hypothesen und Grenzen

Restpixel können von fast deckungsgleicher Überzeichnung oder vom Rasterverfahren stammen. Fehlende Farbänderung beweist keine bestimmte überdeckende Objektart. Geknickte Sequenzen mit zwei Köpfen können einen einzigen Verlauf oder zwei Abschnitte mit gemeinsamem Mittelstück bilden. Bis zur fachlichen Entscheidung getrennte Hypothesen bewahren und die gemeinsame Geometrie einmal zählen.

## Bewertung

Vergleiche Kurven und Striche in Seitenpunkten rollenweise in beiden Richtungen. Das Modul geometry_review.py prüft normierte Linien und kubische Kurven. Die Abtastung ist eine Näherung. Glyphen und Flächen benötigen gesonderte Masken. Fehlende Pflichtgeometrie und zusätzliche Fremdgeometrie getrennt zählen. Alternative Zuordnungen und optisch verdeckte Teile sind nur innerhalb der betreffenden Gruppe zulässig. Keine Toleranzerweiterung anhand von Ergebnissen der später geprüften Engine.

Jede Darstellung erhält eine Stimme. Klick-, Gruppen- und Segmentstatistiken sowie Mehrdeutigkeiten getrennt ausweisen. Negativfälle und Fehlverbindungen separat berichten. Vor der Messung Auswahlmenge, Toleranzen und Prüfsummen festlegen. Bekannte Zeichnungen eignen sich als Regression. Übertragbarkeit an unabhängigen Exporten prüfen.
