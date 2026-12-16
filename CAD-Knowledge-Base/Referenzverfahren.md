# Unabhängige Achsenreferenz · Phase 2, Arbeitsfassung 2.0-rc1

Die [Prüfwerkzeuge](../tools/reference_audit/README.md) verarbeiten eine vorab kuratierte Auswahl von Maloperationen. Originale, konkrete Zuordnungen, Konfliktpunkte, Detailbilder und Ergebnisse liegen ausschließlich im privaten Archiv. Phase 1 bleibt in [Historie](Historie.md) separat nachvollziehbar. Kein Lauf der produktiven Achsenerkennung.

## Am Original bestätigt

- **Q · Exportstruktur.** Ein Umriss kann aus vielen eigenständigen Geraden, zwei Pfaden mit je zwei kubischen Bögen oder einem einzigen Pfad bestehen. Auch kleine Übersichtszeichnungen enthalten eigenständige Raster. Die Reihenfolge der Gegenköpfe kann von der Reihenfolge am anderen Ende abweichen. Lage und Beschriftung gemeinsam prüfen.
- **Q · Anschluss.** Eine geneigte Linie kann am unteren Rand des Kopfes ansetzen, während die verlängerte Trägergerade am Zentrum vorbeiläuft. Bei geknickten Fortsetzungen Richtung abschnittsweise betrachten. Ein Clip kann den Kopf allein oder auch seine Beschriftung entfernen.
- **Q · Punkt oder Nullstrecke.** Bestimmte Folgen enthalten regelmäßig wiederkehrende Nullstrecken mit runden Kappen. Andere Nullstrecken liegen in überlappender Tinte. Länge allein entscheidet weder über Sichtbarkeit noch Zugehörigkeit. Quelle und sichtbare Wirkung getrennt bewahren.
- **Q · Konkurrenz.** Neun Konflikte zeigen im untersuchten Ausschnitt rund 91–100 % projizierte Überdeckung eines Strichs. Abstand, Breite, Zeichenfolge und tatsächlich verbleibende Tinte entscheiden über die fachliche Auswertbarkeit. In einer Zeichenbox kann der Zielpunkt in einer Lücke oder im Zeicheninneren liegen. Ein historischer Punkt betrifft die Beschriftung statt eines Strichs.
- **T · Verfahren.** Parametrische Bézierpunkte statt Sehnenmitten, Hin- und Rücktransformation, getrennte Maloperationen und Ablehnung von Typkonflikten sind synthetisch geprüft. Der doppelte Vergleich prüft Zeichenlisten und gerenderte Unterschiede. Die Farbkontrolle allein kann eine falsche fachliche Zuordnung nicht ausschließen.

## Korrekturen und offene Entscheidungen

Zehn Einzelblätter ergaben 292 Arbeitsgruppen gegenüber 287 historischen Gruppen. Zwei zusätzliche geneigte Randanschlüsse sind geometrisch belegt. Bei drei weiteren Differenzen ist die Abgrenzung von Teilzügen ungeklärt. Es fehlen historische Einzelmanifeste. 399 beschriftete Köpfe und 121 separate Endmarken wurden zugeordnet. 7.895 positive Positionen und 620 Gegenproben sind im regulären Satz enthalten. Zusätzliche Lückenproben gehören in eine eigene Serie. Sieben vorherige Positionen ohne direkten Farbtreffer bleiben außerhalb der Wertung.

**O · Keine Freigabe zur Quotenmessung.** 281 unterschiedliche Körpersegmente besitzen keinen sicheren eigenen Farbnachweis. Sichtbare Teilintervalle, identische Endpunkte, phasenversetzte Überlappungen und konkurrierende Beschriftungen müssen vor einer verbindlichen Gruppenzählung entschieden werden. Mehrfach geführte Mittelstücke sind Zuordnungshypothesen. Nicht automatisch beiden Achsen zuschlagen. Für drei Blätter ohne belegtes Bezugssystem bleiben Negativproben erhalten.

## Sicherung und Wiederaufnahme

Privatpaket über die externe SHA-256-Liste verifizieren und in getrenntem Verzeichnis entpacken. Interne Prüfliste vor jeder Bearbeitung kontrollieren. Für Reproduktion eine zweite Kopie nutzen. Mit dem Werkzeugstand aus dem Paket beginnen, keine aktuellen Engine-Ergebnisse zur Referenzbildung verwenden. Bei abweichendem Originalhash neue Version anlegen. Erst nach fachlicher Entscheidung und Fixierung der Sollmengen die Klickmessung separat beauftragen.

## Konsolidierung vor der Bestandsmessung

Gebäuderaster, sichtbare Darstellung, Teilstrecke und Zeichenoperation getrennt erfassen. Dieselbe Bezeichnung kann unabhängige Darstellungen benennen. Gemeinsame Abschnitte über Blatt, Pfad und Segment indexieren. Ein runder Linienabschluss kann bei Länge null einen sichtbaren Punkt erzeugen. Aus fehlender Farbdifferenz allein folgt keine fehlende Zugehörigkeit.

Alte Klickkoordinaten als eigene Regression erhalten. Ein Treffer im Innenraum einer Ziffer ist kein nachgewiesener Farbtreffer. Toleranzkreis, Farbprobe, Auswahlziel und Originalprotokoll getrennt dokumentieren. Bei Bibliotheksvergleichen vor dem Endpunktvergleich die Objektmatrix und Seitentransformation anwenden. Keine konstanten Indexdifferenzen übertragen.

A und B bezeichnen bestätigte Gruppen ohne beziehungsweise mit Besonderheit. C bezeichnet teilweise bestätigte, D mehrdeutige, E fehlerhafte und F unzureichend untersuchte Gruppen. Nur bestätigte Gruppen in die Hauptwertung aufnehmen. Die Zahl ausgeschlossener Fälle und den Nenner offenlegen. Auf bekannte Entwicklungsblätter gestützte Ergebnisse messen Regression. Die Übertragbarkeit separat an bislang ungenutzten Exporten untersuchen.

`python tools/reference_audit/review.py VERZEICHNIS` prüft IDs, Katalogverweise, Wertungsausschlüsse und Sichtbarkeitsmasken der privaten Tabellen. Die fachliche Prüfung der Geometrie erfolgt separat.

[Geometrische Validierung und Bewertungsgrenzen](Geometrische-Validierung.md)
