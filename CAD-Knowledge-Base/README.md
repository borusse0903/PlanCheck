# CAD-Wissensbasis · PlanCheck

**Phase 1 · Rekonstruktion auf Basis von 0.14.1, Commit 8a55e7c.** Die letzte reproduzierte Messung umfasst 300 Testfälle. Die 287 historischen Sollachsen konnten ohne Originalpläne und Kataloge nicht ausgewertet werden.

| Arbeitsfrage | Einstieg |
|---|---|
| Was ist vorhanden, was fehlt? | [Bestandsmatrix](Bestand.md) und [Quellregister](Register.md) |
| Wo entstehen Auswahl, Vergleich und Export? | [Architektur und Geometrie](Technik.md) |
| Was funktionierte historisch, was blieb offen? | [Achsen und Klickpriorität](Achsen.md), [Prüfserien](Historie.md) |
| Wie lässt sich ein Fehler isolieren? | [Fehlerkatalog](Fehlerkatalog.md) und [JSON](Fehlerkatalog.json) |
| Was ist reproduziert? | [Testinventar](Tests.md), [Prüfverfahren](Pruefung.md) |
| Welche Unterlagen fehlen? | [Wiederherstellung und Planung](Wiederherstellung.md) und [Arbeitsanweisung](../AGENTS.md) |

## Quellen und Nachweisgrade

- **Q · bestätigt im Quellcode** des genannten Commits. Symbole und Pfade beziehen sich auf diesen Stand.
- **T · bestätigt im Test** durch die in Tests.md protokollierte Ausführung. Ein Test belegt nur seine konkreten Assertions.
- **H · historisch dokumentiert** in der übergebenen technischen Zusammenfassung (Kapitelnummern als Fundstellen) oder in verlinkten Altberichten. Keine neue Messung.
- **R · rekonstruiert** als prüfbare Hypothese oder vorgeschlagene Regel. **S · Soll** bezeichnet eine fachliche Anforderung.
- **O · offen** mangels eindeutiger Evidenz. **W · Widerspruch** erfordert einen getrennten Nachweis. Fehlende Funktionsnamen schließen alternative Implementierungen nicht aus.

## Änderungshistorie

Erstausgabe der Rekonstruktion. Bestehende Berichte bleiben unverändert. Die öffentlichen Plan-Aliase P01–P12 ersetzen Originalnamen. Die private Zuordnung und Positionsdaten sind bewusst aus Git ausgeschlossen. Diese Ausgabe enthält keine reproduzierten Originalkataloge. Spätere Änderungen mit Beleg, Versionsbezug und Auswirkungen ergänzen.

## Phase 2

[Unabhängige Referenzprüfung und Abnahmegrenzen](Referenzverfahren.md) · Arbeitsfassung 2.0-rc1.

[Referenzfreigabe, historische Algorithmen und Nachweisgrenzen](Referenzfreigabe.md)

## Entwicklungszweig

[Interaktive Achsenauswahl ab Phase 4](Achsenauswahl.md) ergänzt die historische Bestandsaufnahme. Vergleich und Export behalten die bisherige Klassifikation.

- [Maßketten, historische Belege und Teilmessung](Massketten.md)

[PDF Rendering & Performance Engineering](Performance.md) · Messverfahren, Ursachen und Abnahmeziele.

[Performance P.4.6.2 · Layerwechsel und Seitensitzungen](P462.md)

[Performance P.4.7 · Entscheidung zum PDF-Renderer](P47.md)

[Performance P.4.8 · Interne Dokumentaufbereitung](P48.md)

- [P.4.9 – Erste Ebenenumschaltung und Windows-Prüfung](P49.md)

- [P.4.10 – Ebenenliste, Schärfe und Speicher](P410.md)

[Abschluss P.4.10.2 und Korrektur des Vorbereitungstests](P4102.md)

[P.5 · Wiederöffnen, Speicher und Windows-Testversion](P5.md)
