# Quellregister · Q

Statische Bestandsaufnahme von 8a55e7c. Links führen zu Definitionen auf Modulebene. Tests sind im Testinventar aufgelöst. Die Kapitelnummern der Übergabe beziehen sich auf die private Fassung.

### [qa/benchmark.py](../qa/benchmark.py)

[_sheet](../qa/benchmark.py#L22), [_rss_mib](../qa/benchmark.py#L51), [measure](../qa/benchmark.py#L60), [benchmark](../qa/benchmark.py#L97)

### [qa/dimension_pilot.py](../qa/dimension_pilot.py)

[main](../qa/dimension_pilot.py#L13)

### [qa/hatch_boundaries.py](../qa/hatch_boundaries.py)

[fixture](../qa/hatch_boundaries.py#L12), [main](../qa/hatch_boundaries.py#L43)

### [qa/hatch_pilot.py](../qa/hatch_pilot.py)

[write_case](../qa/hatch_pilot.py#L19), [score](../qa/hatch_pilot.py#L101), [main](../qa/hatch_pilot.py#L109)

### [qa/pattern_boundaries.py](../qa/pattern_boundaries.py)

[write_case](../qa/pattern_boundaries.py#L17), [selection_ink](../qa/pattern_boundaries.py#L70), [key](../qa/pattern_boundaries.py#L78), [score](../qa/pattern_boundaries.py#L82), [main](../qa/pattern_boundaries.py#L87)

### [qa/pattern_pilot.py](../qa/pattern_pilot.py)

[write_case](../qa/pattern_pilot.py#L15), [score](../qa/pattern_pilot.py#L56), [raster_probe](../qa/pattern_pilot.py#L94), [main](../qa/pattern_pilot.py#L114)

### [qa/run.py](../qa/run.py)

[_center](../qa/run.py#L17), [_matches](../qa/run.py#L22), [_description](../qa/run.py#L37), [score](../qa/run.py#L47), [evaluate](../qa/run.py#L95), [manifests](../qa/run.py#L131), [run](../qa/run.py#L135)

### [qa/synthetic.py](../qa/synthetic.py)

[line](../qa/synthetic.py#L13), [text](../qa/synthetic.py#L17), [box](../qa/synthetic.py#L21), [dimension](../qa/synthetic.py#L25), [floor](../qa/synthetic.py#L34), [reinforcement](../qa/synthetic.py#L49), [_form](../qa/synthetic.py#L59), [make](../qa/synthetic.py#L68), [expectation](../qa/synthetic.py#L108), [build](../qa/synthetic.py#L118)

### [src/plancheck/axes.py](../src/plancheck/axes.py)

[axis_groups](../src/plancheck/axes.py#L15), [_axis_strokes](../src/plancheck/axes.py#L101), [_two_ended_axes](../src/plancheck/axes.py#L117), [_continuous_axis_ink](../src/plancheck/axes.py#L165), [_carrier](../src/plancheck/axes.py#L175)

### [src/plancheck/cli.py](../src/plancheck/cli.py)

[main](../src/plancheck/cli.py#L20)

### [src/plancheck/compare.py](../src/plancheck/compare.py)

[ComparisonOptions](../src/plancheck/compare.py#L23), [ElementRef](../src/plancheck/compare.py#L40), [Change](../src/plancheck/compare.py#L49), [PageComparison](../src/plancheck/compare.py#L65), [ComparisonResult](../src/plancheck/compare.py#L76), [_Located](../src/plancheck/compare.py#L85), [_topology](../src/plancheck/compare.py#L99), [_same_geometry](../src/plancheck/compare.py#L104), [_property_equal](../src/plancheck/compare.py#L138), [_changed_properties](../src/plancheck/compare.py#L146), [_text_revision](../src/plancheck/compare.py#L153), [_same_straight_carrier](../src/plancheck/compare.py#L169), [_line_end_sections](../src/plancheck/compare.py#L187), [_same_overlapping_stroke_style](../src/plancheck/compare.py#L226), [_match_change](../src/plancheck/compare.py#L256), [_hatch_difference](../src/plancheck/compare.py#L319), [_geometry_candidate](../src/plancheck/compare.py#L327), [_Matcher](../src/plancheck/compare.py#L340), [_references](../src/plancheck/compare.py#L968), [_compare_page](../src/plancheck/compare.py#L975), [compare_documents](../src/plancheck/compare.py#L1007), [_same_pdf_bytes](../src/plancheck/compare.py#L1018), [_analyze_pair](../src/plancheck/compare.py#L1032), [compare_pdfs](../src/plancheck/compare.py#L1040)

### [src/plancheck/dimension_compare.py](../src/plancheck/dimension_compare.py)

[annotation_dimensions](../src/plancheck/dimension_compare.py#L15), [drawn_comparison_dimensions](../src/plancheck/dimension_compare.py#L27), [_projection](../src/plancheck/dimension_compare.py#L73), [dimension_pairs](../src/plancheck/dimension_compare.py#L103), [dimension_delta](../src/plancheck/dimension_compare.py#L152)

### [src/plancheck/dimension_geometry.py](../src/plancheck/dimension_geometry.py)

[_frame](../src/plancheck/dimension_geometry.py#L16), [_end_marks](../src/plancheck/dimension_geometry.py#L34), [_leader_anchors](../src/plancheck/dimension_geometry.py#L84), [_candidate_labels](../src/plancheck/dimension_geometry.py#L96), [_join_fragments](../src/plancheck/dimension_geometry.py#L181), [geometric_dimension_groups](../src/plancheck/dimension_geometry.py#L221)

### [src/plancheck/dimensions.py](../src/plancheck/dimensions.py)

[_label_groups](../src/plancheck/dimensions.py#L13), [_measurements](../src/plancheck/dimensions.py#L39), [dimension_groups](../src/plancheck/dimensions.py#L61)

### [src/plancheck/extract.py](../src/plancheck/extract.py)

[_read_segments](../src/plancheck/extract.py#L37), [_segments](../src/plancheck/extract.py#L61), [_color](../src/plancheck/extract.py#L67), [_stroke_properties](../src/plancheck/extract.py#L74), [_image_digest](../src/plancheck/extract.py#L96), [_clip_paths](../src/plancheck/extract.py#L105), [_extract_element](../src/plancheck/extract.py#L117), [_layout_layers](../src/plancheck/extract.py#L171), [_mark_string](../src/plancheck/extract.py#L190), [_marked_names](../src/plancheck/extract.py#L200), [_layer_info](../src/plancheck/extract.py#L206), [_walk](../src/plancheck/extract.py#L225), [_read_dimension_annotations](../src/plancheck/extract.py#L260), [analyze_pdf](../src/plancheck/extract.py#L287)

### [src/plancheck/gui/app.py](../src/plancheck/gui/app.py)

[_StartMenu](../src/plancheck/gui/app.py#L40), [Window](../src/plancheck/gui/app.py#L63), [main](../src/plancheck/gui/app.py#L1288)

### [src/plancheck/gui/arc_picking.py](../src/plancheck/gui/arc_picking.py)

[_circular](../src/plancheck/gui/arc_picking.py#L8), [_runs](../src/plancheck/gui/arc_picking.py#L27), [chord_arcs](../src/plancheck/gui/arc_picking.py#L61)

### [src/plancheck/gui/backend.py](../src/plancheck/gui/backend.py)

[PageSize](../src/plancheck/gui/backend.py#L35), [PlanInfo](../src/plancheck/gui/backend.py#L42), [inspect_plan](../src/plancheck/gui/backend.py#L47), [page_sizes](../src/plancheck/gui/backend.py#L54), [render_overview](../src/plancheck/gui/backend.py#L68), [render_region](../src/plancheck/gui/backend.py#L73), [render_tiles](../src/plancheck/gui/backend.py#L81), [_highlighted_hatch](../src/plancheck/gui/backend.py#L100), [_render_regions](../src/plancheck/gui/backend.py#L131), [_prepare_preview_marks](../src/plancheck/gui/backend.py#L146), [_draw_selected_lines](../src/plancheck/gui/backend.py#L162), [_render_bitmap](../src/plancheck/gui/backend.py#L197), [Preferences](../src/plancheck/gui/backend.py#L228), [LayerSelection](../src/plancheck/gui/backend.py#L243), [build_result](../src/plancheck/gui/backend.py#L249), [save_result](../src/plancheck/gui/backend.py#L288)

### [src/plancheck/gui/dimension_ocr.py](../src/plancheck/gui/dimension_ocr.py)

[_glyph_image](../src/plancheck/gui/dimension_ocr.py#L15), [_read_pages](../src/plancheck/gui/dimension_ocr.py#L31), [_check_drawn](../src/plancheck/gui/dimension_ocr.py#L49), [check_drawn_dimension](../src/plancheck/gui/dimension_ocr.py#L76)

### [src/plancheck/gui/dimension_picking.py](../src/plancheck/gui/dimension_picking.py)

[_Module](../src/plancheck/gui/dimension_picking.py#L16), [DrawnDimension](../src/plancheck/gui/dimension_picking.py#L29), [_dot](../src/plancheck/gui/dimension_picking.py#L40), [_modules](../src/plancheck/gui/dimension_picking.py#L44), [_module_on_axis](../src/plancheck/gui/dimension_picking.py#L79), [_label_ink](../src/plancheck/gui/dimension_picking.py#L112), [_with_label](../src/plancheck/gui/dimension_picking.py#L147), [_nearby_tick](../src/plancheck/gui/dimension_picking.py#L175), [_tick_style](../src/plancheck/gui/dimension_picking.py#L191), [_tick_pair](../src/plancheck/gui/dimension_picking.py#L196), [_with_detached_ticks](../src/plancheck/gui/dimension_picking.py#L207), [drawn_dimensions](../src/plancheck/gui/dimension_picking.py#L217)

### [src/plancheck/gui/dimension_values.py](../src/plancheck/gui/dimension_values.py)

[LabelEvidence](../src/plancheck/gui/dimension_values.py#L14), [ScaleEstimate](../src/plancheck/gui/dimension_values.py#L24), [MeasurementCheck](../src/plancheck/gui/dimension_values.py#L31), [_Reading](../src/plancheck/gui/dimension_values.py#L41), [_readings](../src/plancheck/gui/dimension_values.py#L48), [_fits](../src/plancheck/gui/dimension_values.py#L63), [_estimate](../src/plancheck/gui/dimension_values.py#L67), [check_measurements](../src/plancheck/gui/dimension_values.py#L88), [match_displaced_pdf_labels](../src/plancheck/gui/dimension_values.py#L165)

### [src/plancheck/gui/hatch_picking.py](../src/plancheck/gui/hatch_picking.py)

[_Region](../src/plancheck/gui/hatch_picking.py#L24), [_paths](../src/plancheck/gui/hatch_picking.py#L29), [_longest](../src/plancheck/gui/hatch_picking.py#L35), [_width](../src/plancheck/gui/hatch_picking.py#L39), [_wall_strips](../src/plancheck/gui/hatch_picking.py#L43), [_regions](../src/plancheck/gui/hatch_picking.py#L71), [_parts](../src/plancheck/gui/hatch_picking.py#L110), [_repeats_between_lanes](../src/plancheck/gui/hatch_picking.py#L119), [_fit_face](../src/plancheck/gui/hatch_picking.py#L142), [_crossed_face](../src/plancheck/gui/hatch_picking.py#L198), [_family_directions](../src/plancheck/gui/hatch_picking.py#L224), [HatchIndex](../src/plancheck/gui/hatch_picking.py#L238)

### [src/plancheck/gui/jobs.py](../src/plancheck/gui/jobs.py)

[_Task](../src/plancheck/gui/jobs.py#L6), [Jobs](../src/plancheck/gui/jobs.py#L22)

### [src/plancheck/gui/pattern_picking.py](../src/plancheck/gui/pattern_picking.py)

[Ink](../src/plancheck/gui/pattern_picking.py#L23), [_straight_ink](../src/plancheck/gui/pattern_picking.py#L29), [_unit](../src/plancheck/gui/pattern_picking.py#L48), [_style_key](../src/plancheck/gui/pattern_picking.py#L58), [_distance](../src/plancheck/gui/pattern_picking.py#L66), [_center](../src/plancheck/gui/pattern_picking.py#L72), [_projection](../src/plancheck/gui/pattern_picking.py#L76), [_neighbours](../src/plancheck/gui/pattern_picking.py#L87), [_carrier_runs](../src/plancheck/gui/pattern_picking.py#L102), [_periodic_groups](../src/plancheck/gui/pattern_picking.py#L115), [_axis_hypotheses](../src/plancheck/gui/pattern_picking.py#L150), [_component_axes](../src/plancheck/gui/pattern_picking.py#L185), [_StyleInk](../src/plancheck/gui/pattern_picking.py#L208), [PatternIndex](../src/plancheck/gui/pattern_picking.py#L274)

### [src/plancheck/gui/picking.py](../src/plancheck/gui/picking.py)

[_path](../src/plancheck/gui/picking.py#L36), [_tag_object_layers](../src/plancheck/gui/picking.py#L51), [_layer_name](../src/plancheck/gui/picking.py#L91), [_hit](../src/plancheck/gui/picking.py#L106), [_stroke_distance](../src/plancheck/gui/picking.py#L164), [DimensionAnnotationSelection](../src/plancheck/gui/picking.py#L183), [_dimension_annotations](../src/plancheck/gui/picking.py#L192), [LineSelection](../src/plancheck/gui/picking.py#L215), [_stroke_paint](../src/plancheck/gui/picking.py#L220), [_selection_paint](../src/plancheck/gui/picking.py#L228), [ArcSelection](../src/plancheck/gui/picking.py#L234), [PatternSelection](../src/plancheck/gui/picking.py#L239), [DrawnDimensionSelection](../src/plancheck/gui/picking.py#L244), [_LegacyPatternSelection](../src/plancheck/gui/picking.py#L250), [_HatchStripSelection](../src/plancheck/gui/picking.py#L255), [ObjectGroupSelection](../src/plancheck/gui/picking.py#L260), [NativeHatchSelection](../src/plancheck/gui/picking.py#L265), [AxisSelection](../src/plancheck/gui/picking.py#L270), [NativeDimensionSelection](../src/plancheck/gui/picking.py#L275), [NativeDimensionInkSelection](../src/plancheck/gui/picking.py#L280), [FrameSelection](../src/plancheck/gui/picking.py#L286), [VectorLabelSelection](../src/plancheck/gui/picking.py#L291), [_vector_label_selections](../src/plancheck/gui/picking.py#L295), [_native_dimension_selection](../src/plancheck/gui/picking.py#L340), [_group_selections](../src/plancheck/gui/picking.py#L394), [prepare_selection](../src/plancheck/gui/picking.py#L499), [pick_element](../src/plancheck/gui/picking.py#L505), [highlight_object](../src/plancheck/gui/picking.py#L592)

### [src/plancheck/gui/preview.py](../src/plancheck/gui/preview.py)

[Canvas](../src/plancheck/gui/preview.py#L15), [Preview](../src/plancheck/gui/preview.py#L376)

### [src/plancheck/gui/preview_tiles.py](../src/plancheck/gui/preview_tiles.py)

[TileCache](../src/plancheck/gui/preview_tiles.py#L12), [TileGrid](../src/plancheck/gui/preview_tiles.py#L55), [level_for_scale](../src/plancheck/gui/preview_tiles.py#L85)

### [src/plancheck/gui/resize_edges.py](../src/plancheck/gui/resize_edges.py)

[ResizeEdge](../src/plancheck/gui/resize_edges.py#L10), [make_resize_edges](../src/plancheck/gui/resize_edges.py#L25), [position_resize_edges](../src/plancheck/gui/resize_edges.py#L41)

### [src/plancheck/gui/settings.py](../src/plancheck/gui/settings.py)

[load_preferences](../src/plancheck/gui/settings.py#L34), [store_preferences](../src/plancheck/gui/settings.py#L74), [SettingsDialog](../src/plancheck/gui/settings.py#L86)

### [src/plancheck/gui/theme.py](../src/plancheck/gui/theme.py)

[font](../src/plancheck/gui/theme.py#L112), [tint](../src/plancheck/gui/theme.py#L119), [application_icon](../src/plancheck/gui/theme.py#L123), [_stronger_asset](../src/plancheck/gui/theme.py#L127), [hand_tool_icon](../src/plancheck/gui/theme.py#L145), [pdf_file_pixmap](../src/plancheck/gui/theme.py#L152), [icon](../src/plancheck/gui/theme.py#L157), [button](../src/plancheck/gui/theme.py#L271), [FooterBar](../src/plancheck/gui/theme.py#L288), [Ribbon](../src/plancheck/gui/theme.py#L300)

### [src/plancheck/gui/widgets.py](../src/plancheck/gui/widgets.py)

[tag](../src/plancheck/gui/widgets.py#L15), [shadow](../src/plancheck/gui/widgets.py#L21), [StartButton](../src/plancheck/gui/widgets.py#L30), [HoverButton](../src/plancheck/gui/widgets.py#L55), [TitleBar](../src/plancheck/gui/widgets.py#L97), [FilenameField](../src/plancheck/gui/widgets.py#L147), [FileField](../src/plancheck/gui/widgets.py#L175), [SidebarRow](../src/plancheck/gui/widgets.py#L215), [Sidebar](../src/plancheck/gui/widgets.py#L226), [Switch](../src/plancheck/gui/widgets.py#L288), [divider](../src/plancheck/gui/widgets.py#L316), [swatch](../src/plancheck/gui/widgets.py#L323), [_DropdownJoin](../src/plancheck/gui/widgets.py#L330), [_DisplayPopup](../src/plancheck/gui/widgets.py#L363), [Dropdown](../src/plancheck/gui/widgets.py#L395), [Check](../src/plancheck/gui/widgets.py#L459)

### [src/plancheck/gui/window_shadow.py](../src/plancheck/gui/window_shadow.py)

[apply_window_shadow](../src/plancheck/gui/window_shadow.py#L6)

### [src/plancheck/hatch_ink.py](../src/plancheck/hatch_ink.py)

[native_ink](../src/plancheck/hatch_ink.py#L16), [drawn_ink](../src/plancheck/hatch_ink.py#L61), [same_mixed_hatch_ink](../src/plancheck/hatch_ink.py#L77)

### [src/plancheck/hatches.py](../src/plancheck/hatches.py)

[hatch_strips](../src/plancheck/hatches.py#L17), [compound_diagonal_strips](../src/plancheck/hatches.py#L54), [_regular_runs](../src/plancheck/hatches.py#L97), [_has_border](../src/plancheck/hatches.py#L120), [framed_hatches](../src/plancheck/hatches.py#L136), [clipped_transverse_hatches](../src/plancheck/hatches.py#L182), [_stroke_style](../src/plancheck/hatches.py#L218), [framed_pattern](../src/plancheck/hatches.py#L223), [masonry_hatches](../src/plancheck/hatches.py#L279), [diagonal_hatches](../src/plancheck/hatches.py#L330), [_diagonal_styles](../src/plancheck/hatches.py#L381), [_clipped_curve_chains](../src/plancheck/hatches.py#L435), [clipped_curved_hatches](../src/plancheck/hatches.py#L502)

### [src/plancheck/json_export.py](../src/plancheck/json_export.py)

[_ModelEncoder](../src/plancheck/json_export.py#L11), [write_json](../src/plancheck/json_export.py#L18)

### [src/plancheck/line_patterns.py](../src/plancheck/line_patterns.py)

[_canonical](../src/plancheck/line_patterns.py#L15), [_describe](../src/plancheck/line_patterns.py#L21), [_explicit](../src/plancheck/line_patterns.py#L32), [_intervals](../src/plancheck/line_patterns.py#L49), [_runs](../src/plancheck/line_patterns.py#L61), [_fit](../src/plancheck/line_patterns.py#L81), [_uniform_runs](../src/plancheck/line_patterns.py#L125), [_fit_runs](../src/plancheck/line_patterns.py#L146), [_carriers](../src/plancheck/line_patterns.py#L168), [recognize_line_patterns](../src/plancheck/line_patterns.py#L180), [same_pattern](../src/plancheck/line_patterns.py#L232), [pattern_period](../src/plancheck/line_patterns.py#L240), [same_visible_carrier](../src/plancheck/line_patterns.py#L244), [corroborate_patterns](../src/plancheck/line_patterns.py#L270), [_has_local_fragments](../src/plancheck/line_patterns.py#L321)

### [src/plancheck/model.py](../src/plancheck/model.py)

[Affine](../src/plancheck/model.py#L12), [bounds_of](../src/plancheck/model.py#L53), [Style](../src/plancheck/model.py#L59), [Segment](../src/plancheck/model.py#L71), [Element](../src/plancheck/model.py#L78), [PathElement](../src/plancheck/model.py#L87), [TextElement](../src/plancheck/model.py#L99), [ImageElement](../src/plancheck/model.py#L110), [DimensionAnnotation](../src/plancheck/model.py#L119), [Page](../src/plancheck/model.py#L125), [Document](../src/plancheck/model.py#L137)

### [src/plancheck/normalize.py](../src/plancheck/normalize.py)

[Primitive](../src/plancheck/normalize.py#L35), [_sheet_transform](../src/plancheck/normalize.py#L67), [_styles](../src/plancheck/normalize.py#L79), [_midpoint](../src/plancheck/normalize.py#L123), [_point_segment_distance](../src/plancheck/normalize.py#L127), [_flatten_cubic](../src/plancheck/normalize.py#L138), [_Piece](../src/plancheck/normalize.py#L152), [_subpaths](../src/plancheck/normalize.py#L159), [_winding](../src/plancheck/normalize.py#L187), [_filled_geometry](../src/plancheck/normalize.py#L199), [_path_primitives](../src/plancheck/normalize.py#L223), [_line_endpoints](../src/plancheck/normalize.py#L288), [_join_candidates](../src/plancheck/normalize.py#L300), [_merge_lines](../src/plancheck/normalize.py#L366), [is_exterior_wall](../src/plancheck/normalize.py#L413), [_join_continuous_lines](../src/plancheck/normalize.py#L421), [_curve_segments](../src/plancheck/normalize.py#L499), [_tangent](../src/plancheck/normalize.py#L508), [_is_circle](../src/plancheck/normalize.py#L515), [_group_circles](../src/plancheck/normalize.py#L533), [_circle_properties](../src/plancheck/normalize.py#L597), [_endpoint_chains](../src/plancheck/normalize.py#L603), [_joined_curve](../src/plancheck/normalize.py#L621), [_is_revision_cloud](../src/plancheck/normalize.py#L650), [_group_revision_clouds](../src/plancheck/normalize.py#L667), [_merge_curves](../src/plancheck/normalize.py#L691), [_visible_color](../src/plancheck/normalize.py#L708), [_clip_mask](../src/plancheck/normalize.py#L712), [_apply_clip](../src/plancheck/normalize.py#L733), [_axis_primitives](../src/plancheck/normalize.py#L750), [normalize_page](../src/plancheck/normalize.py#L774)

### [src/plancheck/pdf_assets.py](../src/plancheck/pdf_assets.py)

[ReplayAssets](../src/plancheck/pdf_assets.py#L15), [_object_clips](../src/plancheck/pdf_assets.py#L20), [_read_image](../src/plancheck/pdf_assets.py#L47), [read_assets](../src/plancheck/pdf_assets.py#L56), [grouped_paints](../src/plancheck/pdf_assets.py#L98)

### [src/plancheck/pdf_content.py](../src/plancheck/pdf_content.py)

[instruction](../src/plancheck/pdf_content.py#L19), [_gray](../src/plancheck/pdf_content.py#L23), [_paper_white](../src/plancheck/pdf_content.py#L39), [_State](../src/plancheck/pdf_content.py#L52), [_path_parts](../src/plancheck/pdf_content.py#L61), [_filtered_stroke](../src/plancheck/pdf_content.py#L103), [ContentEditor](../src/plancheck/pdf_content.py#L129)

### [src/plancheck/pdf_export.py](../src/plancheck/pdf_export.py)

[PdfExportOptions](../src/plancheck/pdf_export.py#L35), [PdfExportReport](../src/plancheck/pdf_export.py#L55), [protect_pdf_inputs](../src/plancheck/pdf_export.py#L63), [_number](../src/plancheck/pdf_export.py#L72), [_command](../src/plancheck/pdf_export.py#L77), [_color](../src/plancheck/pdf_export.py#L81), [_basis](../src/plancheck/pdf_export.py#L85), [_vector](../src/plancheck/pdf_export.py#L90), [_stroke_width](../src/plancheck/pdf_export.py#L103), [_outline_width](../src/plancheck/pdf_export.py#L108), [_draw_mark_outline](../src/plancheck/pdf_export.py#L116), [_old_text](../src/plancheck/pdf_export.py#L141), [_image_stream](../src/plancheck/pdf_export.py#L154), [_page_resources](../src/plancheck/pdf_export.py#L175), [_clip_commands](../src/plancheck/pdf_export.py#L183), [_end_section_clip](../src/plancheck/pdf_export.py#L200), [_region_path](../src/plancheck/pdf_export.py#L223), [_change_layer](../src/plancheck/pdf_export.py#L235), [_protect_adjacent_ink](../src/plancheck/pdf_export.py#L254), [_tint_without_boundary_ink](../src/plancheck/pdf_export.py#L282), [_append_overlay](../src/plancheck/pdf_export.py#L294), [_replay_old](../src/plancheck/pdf_export.py#L381), [_blank_from_old](../src/plancheck/pdf_export.py#L391), [export_pdf_result](../src/plancheck/pdf_export.py#L402)

### [src/plancheck/pdf_layer_highlight.py](../src/plancheck/pdf_layer_highlight.py)

[LayerHighlighter](../src/plancheck/pdf_layer_highlight.py#L17)

### [src/plancheck/pdf_layers.py](../src/plancheck/pdf_layers.py)

[PdfLayer](../src/plancheck/pdf_layers.py#L17), [_groups](../src/plancheck/pdf_layers.py#L27), [read_layers](../src/plancheck/pdf_layers.py#L37), [_marked_instructions](../src/plancheck/pdf_layers.py#L55), [_has_unassigned_content](../src/plancheck/pdf_layers.py#L81), [write_layer_preview](../src/plancheck/pdf_layers.py#L113), [_LayerPruner](../src/plancheck/pdf_layers.py#L153), [write_without_layers](../src/plancheck/pdf_layers.py#L315)

### [src/plancheck/pdf_patterns.py](../src/plancheck/pdf_patterns.py)

[_pattern_digest](../src/plancheck/pdf_patterns.py#L11), [_preview_pattern_digest](../src/plancheck/pdf_patterns.py#L21), [tiling_pattern](../src/plancheck/pdf_patterns.py#L32), [_cell_strokes](../src/plancheck/pdf_patterns.py#L41), [_red_stroke_pattern](../src/plancheck/pdf_patterns.py#L68), [tagged_tiling_patterns](../src/plancheck/pdf_patterns.py#L93)

### [src/plancheck/plan_frame.py](../src/plancheck/plan_frame.py)

[_solid_stroke](../src/plancheck/plan_frame.py#L17), [_straight_segments](../src/plancheck/plan_frame.py#L24), [_sides](../src/plancheck/plan_frame.py#L43), [detect_frame](../src/plancheck/plan_frame.py#L64), [_limits](../src/plancheck/plan_frame.py#L120), [_frame_area](../src/plancheck/plan_frame.py#L125), [_border_band](../src/plancheck/plan_frame.py#L130), [_fold_marks](../src/plancheck/plan_frame.py#L185), [frame_stream](../src/plancheck/plan_frame.py#L226), [append_frame](../src/plancheck/plan_frame.py#L252), [detach_frames](../src/plancheck/plan_frame.py#L260), [source_frames](../src/plancheck/plan_frame.py#L278), [_source_frames](../src/plancheck/plan_frame.py#L285)

### [src/plancheck/text_groups.py](../src/plancheck/text_groups.py)

[group_text](../src/plancheck/text_groups.py#L10), [_join_row](../src/plancheck/text_groups.py#L42)

### [tools/windows/build.py](../tools/windows/build.py)

[install_runtime](../tools/windows/build.py#L27), [pip](../tools/windows/build.py#L48), [install_packages](../tools/windows/build.py#L52), [build_launcher](../tools/windows/build.py#L76), [pe_fields](../tools/windows/build.py#L91), [verify](../tools/windows/build.py#L106), [build](../tools/windows/build.py#L126)

### [tools/windows/launch.py](../tools/windows/launch.py)

[main](../tools/windows/launch.py#L10)

### [tools/windows/smoke.py](../tools/windows/smoke.py)

[wait](../tools/windows/smoke.py#L18), [main](../tools/windows/smoke.py#L28)

## Bestehende Berichte und Messdaten · H

Die Links bezeichnen ältere Nachweise, keine in dieser Phase erhobenen Planmessungen.

- [README.md](../README.md) — PlanCheck · Installation und Nutzung · Datenmodell · Bekannte Einschränkungen · Bearbeitungstests · Zwei PDF-Stände vergleichen · Vektorbasiertes Ergebnis-PDF · Qualitätssicherung · Desktop-Oberfläche PlanCheck 0.14.1 …
- [docs/gui/README.md](../docs/gui/README.md) — PlanCheck 0.14.1 – Desktop-Oberfläche · Start unter Windows x64 · Abgleich mit den beiden Vorlagen · Bedienung · Technische Prüfung und Grenzen
- [docs/massketten-geometrie.md](../docs/massketten-geometrie.md) — Geometrische Maßkettenerkennung · Sollgruppen vor der Änderung · Ergebnis an den Entwicklungs- und Regressionsstellen · Fremdstriche und Regressionsstellen · Abschlussprüfung und Freigabe
- [docs/massketten-massstab.md](../docs/massketten-massstab.md) — Geometrische Plausibilitätsprüfung für Maßzahlen · P03, Seite 1, oberer linker Ausschnitt · Abschlussprüfung und Zeitmessung
- [docs/massketten-pilot.md](../docs/massketten-pilot.md) — Maßketten-Pilot · Soll vor der Umsetzung · Etappe 1 – Klickauswahl im Referenzausschnitt · Exportabdeckung und OCR · Etappe 2 – Freigabe offen
- [docs/massketten-vergleich.md](../docs/massketten-vergleich.md) — Maßketten im Vergleich · Soll vor der Implementierung · Ergebnis der synthetischen Prüfung · P03, Seite 1 · Versuch einschalten · Abschlussprüfung und Freigabe · Visuelle Gegenprobe außerhalb von P03
- [docs/musterlinien-gruppengrenzen.md](../docs/musterlinien-gruppengrenzen.md) — Klickunabhängige Gruppierung von Musterlinien · Verfahren · Unabhängige synthetische Abschlussprüfung · Realplan-Regression und Klickzeit
- [docs/musterlinien-pdf-sammlung.md](../docs/musterlinien-pdf-sammlung.md) — Musterlinien in der PDF-Beispielsammlung · Bewertungsmethode · Änderung aus den Entwicklungsplänen · Entwicklungsbefunde · Abschlussprüfung auf Seite 1 der zurückgehaltenen Pläne · Klickzeit und nächster Prüfschritt
- [docs/musterlinien-pilot.md](../docs/musterlinien-pilot.md) — Musterlinien in der Klickauswahl · Erkennung · Entwicklung und unabhängige Prüfung · Nächste Etappe
- [docs/qa-performance-duplicates.json](../docs/qa-performance-duplicates.json) — JSON · 6 Einträge auf oberster Ebene
- [docs/qa-performance.json](../docs/qa-performance.json) — JSON · 6 Einträge auf oberster Ebene
- [docs/qa-results.json](../docs/qa-results.json) — JSON · 2 Einträge auf oberster Ebene
- [docs/qualitaetsbericht.md](../docs/qualitaetsbericht.md) — PlanCheck – technischer Qualitätsbericht · Umfang und Methode · Erkennungsleistung · Behobene Fehler und Optimierungen · Performance · Grenzen und nächste Schritte · Reproduktion
- [docs/schraffuren-pilot.md](../docs/schraffuren-pilot.md) — Schraffuren in der Klickauswahl · Verfahren · Exakt bewertete synthetische Fälle · Klickstichprobe der zehn PDFs · Zeitmessung und Grenzen
- [docs/schraffuren-wandknicke.md](../docs/schraffuren-wandknicke.md) — Schraffurgrenzen an Wandknicken · Welche Grenze der P05-Plan enthält · Exakte synthetische Prüfung · Realplan-Ergebnis
- [docs/vorschau-kachel-cache.md](../docs/vorschau-kachel-cache.md) — Flüssigere Planvorschau · Messung
- [docs/windows-build.md](../docs/windows-build.md) — PlanCheck für Windows x64 · Build nachbauen · Paket prüfen · GitHub-Build und Veröffentlichung
- [qa/cad/README.md](../qa/cad/README.md) — Echte CAD-PDFs lokal prüfen
