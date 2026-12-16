# Bestandsabgleich 0.14.1

Q = vorhandener Teil. H = Thema in der Übergabe, kein Erfolgsnachweis. T = getesteter Teilaspekt, kein vollständiger Planbeleg. Strich = kein direkter Test identifiziert. Fehlbedarf und Priorität sind rekonstruiert, 1 ist am höchsten. [Testinventar](Tests.md)

|Fachbereich|Funktion / Regel|In 0.14.1 (Q)|Historisch dokumentiert (H)|Durch Tests abgesichert (T)|Vermutlich fehlend|Erneut zu untersuchen|Priorität|Dokumentation|
|---|---|---|---|---|---|---|---:|---|
|Achsen|Einzelkopf und zwei Enden|ja|Kap. 11|test_picking_axis_with_two_heads_and_split_strokes|Kapsel, geteilte Köpfe|P06, P07|1|[Achsen](Achsen.md)|
|Achsen|Randtakt, geteilte Bögen|nur Grundregeln|Kap. 12|-|_joined_train, _arc_heads|P07 Endkontakte|1|[Achsen](Achsen.md)|
|Klick|Maßtextlücke|nur Viereck|Kap. 12|-|_between_characters|Ziffer und Lücke|1|[Achsen](Achsen.md)|
|Klick|Echte Deckung|teilweise|Kap. 15|-|fachliche Auflösung offen|P05 Richtung und Tinte|1|[Achsen](Achsen.md)|
|Linie|Strich und Punkt|ja|Kap. 9|test_three_dashes_and_two_dots_form_one_line_only_with_regular_gaps|reine Punktfolge offen|P12 Lücken|2|[Technik](Technik.md)|
|Kurve|Facettierte Wolke|ja|Kap. 20|test_faceted_revision_cloud_is_one_curve_and_keeps_open_ends|kein Befund|offener Bogen|3|[Technik](Technik.md)|
|Schraffur|Kontur im selben Pfad|ja|Kap. 18|test_picking_hatch_and_outline_in_same_pdf_path|Legendenfall offen|P08 Rahmen|1|[Technik](Technik.md)|
|Schraffur|Kreuz und Anschluss|ja|Kap. 18|test_picking_crossed_hatch_marks_both_directions_in_one_face|komplexe Wand offen|P03 Fenster|2|[Technik](Technik.md)|
|Dämmung|Kodierungswechsel|teilweise|Kap. 19|test_mixed_hatch_encoding_compares_visible_stroke_shape|Realnachweis|zwei Exporte|1|[Technik](Technik.md)|
|Text|Fragmente|ja|Kap. 17|test_picking_fragmented_text_keeps_adjacent_columns_separate|raised_unit_members|² und ⁵|2|[Technik](Technik.md)|
|Maße|Getrennte Marken|ja|Kap. 16|test_picking_dimension_recovers_end_ticks_from_separate_pdf_paths|kurze Teilmaße offen|P03, P12|2|[Technik](Technik.md)|
|Maße|Experimenteller Vergleich|optional|Kap. 23|test_experimental_dimension_comparison_marks_only_local_changes|weitere Exportfamilie|Verschiebung und Wert|1|[Pruefung](Pruefung.md)|
|Filter|Wand und Hilfslinie|teilweise|Kap. 23|test_shared_dimension_and_wall_paint_keeps_wall_change_only|Realnachweis|P11 Wandversatz|1|[Pruefung](Pruefung.md)|
|Export|Schutz der Nachbarkante|ja|Kap. 21|test_changed_line_halo_preserves_adjacent_unchanged_ink|konkreter Plan offen|P11 Endkappen|1|[Technik](Technik.md)|
|Vergleich|Parallelkanten|ja|Kap. 20|test_parallel_edges_keep_their_carrier_before_matching_stroke_width|kein Befund|Versatz und Breite|1|[Technik](Technik.md)|
|Bilder|Inhaltsprüfung|ja|Kap. 28|test_image_content_and_absent_fingerprints|kein Befund|fehlender Hash|3|[Technik](Technik.md)|
|Flächen|Löcher|ja|Kap. 28|test_area_holes_and_explicit_vs_implicit_closure|kein Befund|Füllregel|3|[Technik](Technik.md)|
|GUI|Startmenü|ja|Kap. 28|test_start_menu_opens_above_full_height_button|Hover offen|Wiederöffnen|3|[Technik](Technik.md)|
|Vorschau|Kachelwechsel|ja|Kap. 27|test_preview_keeps_sharp_frame_until_new_selection_is_ready|Windows-Messung|sichtbare Latenz|3|[Pruefung](Pruefung.md)|
