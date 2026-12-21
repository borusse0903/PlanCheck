# Testinventar · T

8a55e7c · Linux, Python 3.12.14, Qt offscreen. 300 bestanden in 50,05 s, keine ausgelassen. Zwei DeprecationWarnings aus tests/test_gui.py:1196 beim Erstellen von QDragEnterEvent. Kein Windows-Test, keine neue Planmessung. Historisch 350 laut Kap. 13. Die Differenz von 50 Fällen ist keine Liste verlorener Tests.

In einer separaten virtuellen Umgebung mit pytest 9.2.0, pypdfium2 5.15.2, pikepdf 10.18.4, shapely 2.2.0 und PySide6-Essentials 6.12.1 im Projektstamm ausgeführt:

    QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m pytest -p no:cacheprovider -v

Zahl in Klammern = bestandene Varianten einschließlich Parametrisierung. Die verlinkten Assertions begrenzen die Aussagekraft.

## tests/test_analysis.py · 5

- [test_drawing_extracts_nested_geometry](../tests/test_analysis.py#L9) (1)
- [test_depth_limit_is_visible](../tests/test_analysis.py#L48) (1)
- [test_cli_json_and_input_protection](../tests/test_analysis.py#L55) (1)
- [test_cli_rejects_invalid_pdf](../tests/test_analysis.py#L68) (1)
- [test_local_path_matrix_and_fill_only](../tests/test_analysis.py#L80) (1)

## tests/test_comparison.py · 58

- [test_all_definite_change_categories](../tests/test_comparison.py#L33) (1)
- [test_equivalent_pdf_reordered_segmented_and_with_form_rotation](../tests/test_comparison.py#L57) (1)
- [test_ambiguous_moves_are_unassigned](../tests/test_comparison.py#L88) (2)
- [test_move_prefers_precise_shape_over_approximate_candidate](../tests/test_comparison.py#L101) (1)
- [test_connected_triangle_resolves_ambiguous_edge_move](../tests/test_comparison.py#L110) (1)
- [test_complete_contour_resolves_when_no_edge_is_unique](../tests/test_comparison.py#L121) (1)
- [test_layer_transfer_of_one_line_segment](../tests/test_comparison.py#L135) (2)
- [test_move_prefers_mutual_same_layer_match](../tests/test_comparison.py#L158) (1)
- [test_straight_pattern_is_compared_as_one_line](../tests/test_comparison.py#L213) (6)
- [test_faceted_revision_cloud_is_one_curve_and_keeps_open_ends](../tests/test_comparison.py#L226) (1)
- [test_three_dashes_and_two_dots_form_one_line_only_with_regular_gaps](../tests/test_comparison.py#L248) (2)
- [test_short_nearly_vertical_dash_runs_stay_separate](../tests/test_comparison.py#L264) (1)
- [test_pattern_gap_does_not_join_disconnected_axes](../tests/test_comparison.py#L280) (1)
- [test_explicit_and_segmented_axis_have_same_pattern](../tests/test_comparison.py#L288) (1)
- [test_masonry_wall_hatch_follows_corner_and_leaves_room_empty](../tests/test_comparison.py#L296) (1)
- [test_parallel_edges_keep_their_carrier_before_matching_stroke_width](../tests/test_comparison.py#L327) (1)
- [test_excluding_hatch_still_reports_changed_wall_edge](../tests/test_comparison.py#L351) (1)
- [test_small_column_hatch_detects_change_from_solid_to_alternating](../tests/test_comparison.py#L390) (1)
- [test_alternating_long_and_short_dashes_compare_as_one_line](../tests/test_comparison.py#L402) (1)
- [test_duplicate_geometry_at_same_position_is_unchanged](../tests/test_comparison.py#L413) (1)
- [test_one_millimeter_default](../tests/test_comparison.py#L424) (3)
- [test_filters_are_independent](../tests/test_comparison.py#L434) (5)
- [test_tolerance_and_maximum_move_are_in_sheet_mm](../tests/test_comparison.py#L444) (1)
- [test_area_holes_and_explicit_vs_implicit_closure](../tests/test_comparison.py#L453) (1)
- [test_image_content_and_absent_fingerprints](../tests/test_comparison.py#L463) (1)
- [test_unpaired_pages_and_analysis_warnings](../tests/test_comparison.py#L475) (1)
- [test_compare_cli_json](../tests/test_comparison.py#L487) (1)
- [test_segmented_drawings_render_identically](../tests/test_comparison.py#L503) (1)
- [test_moved_line_can_also_have_changed_properties](../tests/test_comparison.py#L529) (1)
- [test_reversed_dash_phase_accounts_for_direction](../tests/test_comparison.py#L537) (1)
- [test_identical_pdf_and_renamed_copy_have_zero_discrepancies](../tests/test_comparison.py#L547) (1)
- [test_contiguous_line_does_not_split_on_recoloring](../tests/test_comparison.py#L565) (1)
- [test_contiguous_stroke_width_changes_remain_one_line](../tests/test_comparison.py#L573) (1)
- [test_continuous_stroke_join_does_not_fill_a_gap](../tests/test_comparison.py#L588) (1)
- [test_connected_strokes_with_a_small_angle_stay_separate](../tests/test_comparison.py#L594) (1)
- [test_periodic_run_does_not_include_an_unrelated_long_end_stroke](../tests/test_comparison.py#L604) (1)
- [test_isolated_periodic_run_is_one_change](../tests/test_comparison.py#L611) (2)
- [test_partial_ink_on_same_carrier_preserves_matching_fragments](../tests/test_comparison.py#L622) (1)
- [test_periodic_run_with_adjacent_unrelated_strokes](../tests/test_comparison.py#L629) (1)
- [test_exterior_wall_unions_opaque_overlaps_and_duplicates](../tests/test_comparison.py#L650) (1)
- [test_wall_opening_keeps_parallel_faces_and_marks_only_changed_ends](../tests/test_comparison.py#L663) (1)
- [test_exterior_wall_transverse_move_stays_a_real_change](../tests/test_comparison.py#L683) (1)
- [test_shared_corner_disambiguates_changed_wall_end](../tests/test_comparison.py#L692) (1)

## tests/test_dimension_values.py · 4

- [test_separate_scales_and_units_for_each_chain](../tests/test_dimension_values.py#L8) (1)
- [test_alternative_needs_independent_scale_and_is_never_invented](../tests/test_dimension_values.py#L25) (1)
- [test_shifted_label_uses_leader_to_disambiguate_equal_sections](../tests/test_dimension_values.py#L48) (1)
- [test_crowded_pdf_row_uses_independent_scale_for_displaced_centimetres](../tests/test_dimension_values.py#L60) (1)

## tests/test_editing.py · 3

- [test_pdfium_direct_edits_survive_save_and_reopen](../tests/test_editing.py#L57) (1)
- [test_pdfium_nested_edits_are_lost_on_roundtrip](../tests/test_editing.py#L76) (1)
- [test_pikepdf_edit_isolated_form_instance](../tests/test_editing.py#L93) (1)

## tests/test_gui.py · 91

- [test_single_plan_fills_preview_area_without_widening_layers](../tests/test_gui.py#L61) (2)
- [test_uncertain_changes_stay_internal](../tests/test_gui.py#L79) (2)
- [test_picking_fragmented_text_keeps_adjacent_columns_separate](../tests/test_gui.py#L114) (1)
- [test_picking_connected_curves_includes_corner_but_stops_at_gap](../tests/test_gui.py#L146) (1)
- [test_picking_one_chord_highlights_circle_without_leader](../tests/test_gui.py#L167) (1)
- [test_picking_compound_stroke_highlights_only_the_contiguous_straight_line](../tests/test_gui.py#L191) (1)
- [test_picking_near_parallel_strokes_uses_distance_before_paint_order](../tests/test_gui.py#L209) (2)
- [test_concrete_hatch_selects_both_diagonal_styles_within_one_swatch](../tests/test_gui.py#L226) (1)
- [test_picking_infers_a_rotated_motif_from_a_dash_or_dot](../tests/test_gui.py#L272) (1)
- [test_picking_uses_longer_marks_when_short_ones_have_rounded_directions](../tests/test_gui.py#L287) (1)
- [test_picking_pattern_keeps_group_across_crossings_and_nearby_text](../tests/test_gui.py#L319) (1)
- [test_hatch_continues_across_supported_clip_seams](../tests/test_gui.py#L353) (3)
- [test_picking_native_tiling_hatch_keeps_its_fill_separate](../tests/test_gui.py#L372) (1)
- [test_picking_hatch_uses_slanted_clip_and_selects_only_visible_ink](../tests/test_gui.py#L395) (1)
- [test_picking_compound_hatch_and_quantized_dashes](../tests/test_gui.py#L418) (1)
- [test_picking_drawn_dimensions_keeps_three_rows_and_a_wall_distinct](../tests/test_gui.py#L459) (2)
- [test_picking_dimension_connects_split_interval_with_neighboring_ticks](../tests/test_gui.py#L505) (1)
- [test_picking_dimension_recovers_end_ticks_from_separate_pdf_paths](../tests/test_gui.py#L544) (1)
- [test_picking_axis_groups_labelled_marker_with_native_dash](../tests/test_gui.py#L573) (1)
- [test_picking_axis_with_two_heads_and_split_strokes](../tests/test_gui.py#L601) (2)
- [test_picking_dimension_follows_leader_to_offset_vector_label](../tests/test_gui.py#L661) (1)
- [test_picking_dimension_annotation_on_a_rotated_page](../tests/test_gui.py#L686) (1)
- [test_picking_groups_stroked_label_but_leaves_the_adjacent_row_separate](../tests/test_gui.py#L715) (1)
- [test_selected_segment_uses_full_transformed_stroke_width](../tests/test_gui.py#L741) (2)
- [test_picking_polyline_arcs_keeps_door_leaf_and_wc_sides_separate](../tests/test_gui.py#L764) (1)
- [test_picking_crossed_hatch_marks_both_directions_in_one_face](../tests/test_gui.py#L799) (1)
- [test_picking_hatch_and_outline_in_same_pdf_path](../tests/test_gui.py#L840) (1)
- [test_native_hatch_selection_recolors_only_its_pattern_strokes](../tests/test_gui.py#L874) (2)
- [test_native_hatch_continues_across_axis_but_stops_at_solid_joint](../tests/test_gui.py#L912) (2)
- [test_picking_hatch_uses_solid_fill_as_boundary](../tests/test_gui.py#L948) (1)
- [test_picking_wall_hatch_follows_open_junctions](../tests/test_gui.py#L986) (3)
- [test_picking_continuous_wall_hatch_across_transverse_connections](../tests/test_gui.py#L1031) (1)
- [test_picking_round_dot_selects_framed_hatch](../tests/test_gui.py#L1061) (1)
- [test_picking_dimension_marks_its_members_without_parallel_chain](../tests/test_gui.py#L1079) (2)
- [test_result_list_focuses_only_extended_line_end](../tests/test_gui.py#L1134) (1)
- [test_result_list_focuses_only_extended_dimension_end](../tests/test_gui.py#L1155) (1)
- [test_drop_pdf_on_either_plan_field](../tests/test_gui.py#L1186) (1)
- [test_file_dialog_comparison_preview_and_vector_save](../tests/test_gui.py#L1216) (1)
- [test_plan_colors_popup_opens_below_field](../tests/test_gui.py#L1318) (1)
- [test_settings_preferences](../tests/test_gui.py#L1342) (1)
- [test_layer_sidebar_sorts_unique_names_across_sources](../tests/test_gui.py#L1372) (1)
- [test_settings_applied_to_real_pdf](../tests/test_gui.py#L1406) (1)
- [test_pdf_errors_and_swap](../tests/test_gui.py#L1434) (1)
- [test_a0_preview_renders_only_requested_pixels](../tests/test_gui.py#L1452) (1)
- [test_settings_dialog_applies_and_persists_via_start_menu](../tests/test_gui.py#L1468) (1)
- [test_saved_filters_enable_hatch_once_and_keep_other_choices](../tests/test_gui.py#L1498) (1)
- [test_compare_button_aligns_with_pdf_fields](../tests/test_gui.py#L1516) (3)
- [test_compact_window_keeps_primary_actions_visible](../tests/test_gui.py#L1534) (1)
- [test_gui_remains_responsive_while_comparing](../tests/test_gui.py#L1545) (1)
- [test_start_menu_opens_above_full_height_button](../tests/test_gui.py#L1577) (1)
- [test_footer_tools_stay_together_and_divider_gains_space](../tests/test_gui.py#L1627) (1)
- [test_layer_controls_change_preview_comparison_and_export](../tests/test_gui.py#L1661) (1)
- [test_old_color_default_migrates_once](../tests/test_gui.py#L1763) (3)
- [test_layer_master_eye_tracks_and_toggles_both_plans](../tests/test_gui.py#L1780) (1)
- [test_plan_color_setting_updates_both_loaded_previews](../tests/test_gui.py#L1813) (3)
- [test_opening_two_plans_shows_previews_before_background_analysis](../tests/test_gui.py#L1842) (1)
- [test_opening_plan_prepares_selection_and_early_click_reuses_it](../tests/test_gui.py#L1869) (1)
- [test_early_pick_reserves_preparation_and_discards_stale_result](../tests/test_gui.py#L1914) (3)
- [test_pointer_selects_only_clicked_element_and_indicates_layer](../tests/test_gui.py#L1962) (1)
- [test_pointer_highlights_entire_patterned_line](../tests/test_gui.py#L2021) (3)
- [test_geometric_dimension_picks_joined_rotated_row_and_keeps_unowned_ink](../tests/test_gui.py#L2063) (1)
- [test_tile_cache_budget_uses_allocated_bytes_and_keeps_visible_tiles](../tests/test_gui.py#L2111) (1)
- [test_preview_reuses_tiles_when_returning_and_rejects_old_layer_state](../tests/test_gui.py#L2127) (1)
- [test_preview_keeps_sharp_frame_until_new_selection_is_ready](../tests/test_gui.py#L2173) (1)
- [test_preview_drops_completed_tiles_for_replaced_pdf](../tests/test_gui.py#L2220) (1)
- [test_preview_tiles_share_pdfium_pixel_grid_at_seam](../tests/test_gui.py#L2254) (3)

## tests/test_pdf_export.py · 129

- [test_plan_frame_survives_layer_and_line_filters_without_being_compared](../tests/test_pdf_export.py#L68) (1)
- [test_double_plan_frame_survives_missing_outer_side_and_compound_fold_marks](../tests/test_pdf_export.py#L117) (1)
- [test_change_colors_and_coincident_layers](../tests/test_pdf_export.py#L140) (1)
- [test_recolored_vector_text_uses_original_ink_without_change_marks](../tests/test_pdf_export.py#L193) (1)
- [test_only_changed_line_ends_are_marked](../tests/test_pdf_export.py#L207) (4)
- [test_changed_line_halo_preserves_adjacent_unchanged_ink](../tests/test_pdf_export.py#L228) (1)
- [test_line_marker_keeps_real_crossing_but_clips_overhanging_end](../tests/test_pdf_export.py#L242) (2)
- [test_coincident_stroke_width_change_still_shows_both_colors](../tests/test_pdf_export.py#L260) (1)
- [test_split_edge_marks_only_the_changed_end_next_to_a_moved_edge](../tests/test_pdf_export.py#L271) (2)
- [test_elongated_edge_reassigned_to_another_layer_marks_only_extension](../tests/test_pdf_export.py#L288) (1)
- [test_short_paint_tail_and_overdraw_do_not_recolor_shared_carrier](../tests/test_pdf_export.py#L311) (1)
- [test_short_thicker_end_does_not_recolor_the_identical_continuation](../tests/test_pdf_export.py#L321) (1)
- [test_shortening_dashed_line_keeps_phase_and_respects_filters](../tests/test_pdf_export.py#L339) (1)
- [test_only_visible_line_extension_is_marked](../tests/test_pdf_export.py#L353) (1)
- [test_circle_chords_follow_curve_filter](../tests/test_pdf_export.py#L365) (1)
- [test_four_bezier_arcs_form_one_circle](../tests/test_pdf_export.py#L385) (1)
- [test_framed_diagonal_hatch_and_unclipped_internal_stroke](../tests/test_pdf_export.py#L400) (1)
- [test_clipped_hatch_frame_marks_only_the_changed_wall_end](../tests/test_pdf_export.py#L432) (8)
- [test_clipped_hatch_pitch_change_leaves_frame_unchanged_when_excluded](../tests/test_pdf_export.py#L453) (2)
- [test_narrow_clipped_transverse_hatch_keeps_contour_and_foreign_stroke](../tests/test_pdf_export.py#L469) (4)
- [test_bounded_stroke_hatch_export_filter](../tests/test_pdf_export.py#L507) (1)
- [test_plan_modes_independent_of_custom_changes](../tests/test_pdf_export.py#L533) (3)
- [test_ambiguous_changes_never_get_marker](../tests/test_pdf_export.py#L555) (1)
- [test_all_hide_combinations_on_nested_mixed_content](../tests/test_pdf_export.py#L572) (32)
- [test_one_reused_form_occurrence_is_marked](../tests/test_pdf_export.py#L590) (1)
- [test_clipping_and_curve_commands_are_retained](../tests/test_pdf_export.py#L616) (1)
- [test_removed_text_and_existing_image_stay_pdf_objects](../tests/test_pdf_export.py#L633) (1)
- [test_preserves_page_metadata_and_old_only_pages](../tests/test_pdf_export.py#L647) (1)
- [test_cli_options_input_protection_and_validation](../tests/test_pdf_export.py#L676) (1)
- [test_overlay_inherits_transformed_form_clip](../tests/test_pdf_export.py#L692) (1)
- [test_plan_colors_keep_white_and_near_white_label_backgrounds](../tests/test_pdf_export.py#L726) (2)
- [test_black_plan_preserves_original_graphics_state_alpha](../tests/test_pdf_export.py#L751) (1)
- [test_inline_image_is_recolored_or_removed](../tests/test_pdf_export.py#L765) (1)
- [test_unassigned_filter_handles_form_reused_inside_and_outside_layer](../tests/test_pdf_export.py#L780) (1)
- [test_hatch_comparison_opt_in_and_output_filter](../tests/test_pdf_export.py#L816) (1)
- [test_dimensions_default_keep_output_and_can_be_compared_or_hidden](../tests/test_pdf_export.py#L853) (1)
- [test_export_marks_contiguous_line_with_mixed_widths](../tests/test_pdf_export.py#L889) (1)
- [test_hatch_compares_extent_and_material_independently](../tests/test_pdf_export.py#L905) (10)
- [test_experimental_dimension_comparison_marks_only_local_changes](../tests/test_pdf_export.py#L971) (10)
- [test_experimental_dimension_annotations_use_explicit_pdf_endpoints](../tests/test_pdf_export.py#L1057) (2)
- [test_experimental_drawn_dimension_compares_ink_without_inventing_a_value](../tests/test_pdf_export.py#L1084) (2)
- [test_clipped_curve_hatches_compare_two_faces_and_keep_crossing](../tests/test_pdf_export.py#L1127) (2)
- [test_clipped_curve_candidates_stay_separate_at_branches_and_openings](../tests/test_pdf_export.py#L1143) (2)
- [test_mixed_hatch_encoding_compares_visible_stroke_shape](../tests/test_pdf_export.py#L1153) (10)
- [test_shared_dimension_and_wall_paint_keeps_wall_change_only](../tests/test_pdf_export.py#L1203) (2)
- [test_experimental_comparison_marks_only_gap_between_collinear_wall_pieces](../tests/test_pdf_export.py#L1230) (2)

## tests/test_qa.py · 10

- [test_annotated_pair](../tests/test_qa.py#L17) (8)
- [test_dense_duplicates_share_candidate_search](../tests/test_qa.py#L30) (1)
- [test_clipping_gap_is_detected_even_with_identical_endpoints](../tests/test_qa.py#L55) (1)

## Ergänzung P.2.1

Der Stand ab14a19 wurde mit 355 Tests einschließlich tools/performance/test_probe.py sowie 70 separaten Referenz- und Auditprüfungen unter Linux geprüft. Die oben stehenden historischen Zahlen bleiben erhalten. [Prozess- und Rahmentests](../tests/test_performance_workers.py) prüfen insbesondere das Navigieren während verzögerter Metadaten, den Erhalt der Vergrößerung, Vektorrahmen in vier Drehungen, scheinbare Strichbefehle in Kommentaren und Zeichenketten, Inlinebilder und den Rückfall bei mehrteiligen Seiteninhalten. [Messverfahren und Grenzen](Performance.md).

## P.3

359 Programm- und Diagnosetests einschließlich vier neuer Gegenproben in tests/test_performance_workers.py für Seitenwiederverwendung, Zoomanker, Fensterschluss und Reihenfolge beim Interpreterende. Dazu 70 getrennte Auditprüfungen. Nachweise und Grenzen im Abschnitt P.3 von [Performance.md](Performance.md). Die nicht öffentlichen Messungen und Zeichnungen bleiben im vertraulichen Wiederherstellungsarchiv.

## P.3.1

In tests/test_performance_workers.py prüfen test_cancel_tile_then_render_exact_pixels und test_cancel_only_on_return_to_complete_overview den Abbruch vor dem Rendern, einen simulierten Fortsetzungsstatus, die anschließende Wiederverwendung derselben Seite und die Einschränkung auf vollständige Übersichten. Zusätzlich wurden echte PDFium-Aufträge in den vertraulichen Lastreihen beobachtet. 361 Programm- und Diagnosetests bestanden unter Linux mit Qt offscreen. Keine Windows-Abnahme.

## P.3.2 · Ebenen

363 Programm- und Diagnosetests bestanden unter Linux. test_frame_preparation_reused_and_bounded prüft Wiederverwendung, LRU und geänderte Dateigeneration. test_frame_intent_does_not_speculate_across_plans prüft, dass unterschiedliche Pläne und ausstehende Änderungen keine spekulative Vorbereitung auslösen. Die Ebenendiagnose und der Navigationstrace wurden lokal ausgeführt. Windows-Starter nicht auf einer Windows-Maschine geprüft.

Auf zehn Zeichnungen stimmten 190 RGBA-Raster nach dem ersten Schalten überein. 48 zusätzliche Varianten mit unter anderem Hervorhebungen, Sichtbarkeitswechseln und unzugeordnetem Inhalt lieferten dieselben Übersichten und Ebenenzustände. Achsen-, Klick- und Maßprüfungen unverändert. Der Belastungstest prüfte nach je 25 Änderungen das tatsächliche Zielbild. 1.000 Änderungen, 3.000 synchronisierte Ansichtswechsel und 40 Bildkontrollen bestanden. Keine Gleichsetzung mit 1.000 vollständig gerenderten Zuständen.
