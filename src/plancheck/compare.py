"""Räumlich indizierter, konservativer Vergleich normalisierter Blattelemente."""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from itertools import zip_longest
from math import dist, hypot, isclose, isfinite
from pathlib import Path

from shapely.affinity import translate
from shapely.geometry import Point, box
from shapely.strtree import STRtree

from .extract import analyze_pdf
from .line_patterns import corroborate_patterns, pattern_period, same_pattern, same_visible_carrier
from .model import Document
from .normalize import KINDS, Kind, ObjectPaths, Primitive, normalize_page


@dataclass(frozen=True)
class ComparisonOptions:
    tolerance_mm: float = 1.0
    max_move_mm: float = 10.0
    exclude: frozenset[Kind] = frozenset({"hatch", "dimension"})

    def __post_init__(self):
        if not isfinite(self.tolerance_mm) or self.tolerance_mm <= 0:
            raise ValueError("Die geometrische Toleranz muss endlich und positiv sein")
        if not isfinite(self.max_move_mm) or self.max_move_mm < 0:
            raise ValueError("Die maximale Verschiebung muss endlich und nicht negativ sein")
        if set(self.exclude) - set(KINDS):
            raise ValueError("Unbekannter Elementtyp im Vergleichsfilter")
        object.__setattr__(self, "exclude", frozenset(self.exclude))


@dataclass(frozen=True)
class ElementRef:
    id: int
    kind: Kind
    object_paths: ObjectPaths
    bounds_mm: tuple[float, float, float, float]
    properties: dict


@dataclass(frozen=True)
class Change:
    category: str
    before_id: int | None = None
    after_id: int | None = None
    changed_properties: tuple[str, ...] = ()
    displacement_mm: tuple[float, float] | None = None
    reason: str | None = None
    geometric_heuristic: bool = False
    candidate_after_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class PageComparison:
    before_page: int | None
    after_page: int | None
    before_elements: tuple[ElementRef, ...]
    after_elements: tuple[ElementRef, ...]
    changes: tuple[Change, ...]
    before_warnings: tuple[str, ...]
    after_warnings: tuple[str, ...]


@dataclass(frozen=True)
class ComparisonResult:
    tolerance_mm: float
    max_move_mm: float
    excluded_kinds: tuple[Kind, ...]
    pages: tuple[PageComparison, ...]
    schema_version: int = field(default=1, init=False)


@dataclass(frozen=True)
class _Located:
    primitive: Primitive
    center: tuple[float, float]
    bounds: tuple[float, float, float, float]
    size: float

    @classmethod
    def from_primitive(cls, primitive):
        bounds = primitive.comparison_geometry.bounds
        x0, y0, x1, y1 = bounds
        center = primitive.text_origin or ((x0 + x1) / 2, (y0 + y1) / 2)
        return cls(primitive, center, bounds, hypot(x1 - x0, y1 - y0))


def _topology(geometry):
    polygons = geometry.geoms if geometry.geom_type == "MultiPolygon" else (geometry,)
    return tuple(sorted(len(polygon.interiors) for polygon in polygons))


def _same_geometry(left, right, tolerance, offset=(0.0, 0.0)):
    dx, dy = offset
    old, new = left.primitive, right.primitive
    if offset == (0.0, 0.0) and old.kind == "line" and same_visible_carrier(old, new, tolerance):
        return True
    if any(
        abs(a + shift - b) > tolerance
        for a, b, shift in zip(left.bounds, right.bounds, (dx, dy, dx, dy))
    ):
        return False
    if old.quad:
        same_quad = all(
            dist((x + dx, y + dy), point) <= tolerance
            for (x, y), point in zip(old.quad, new.quad)
        )
        if not same_quad or old.visible is None and new.visible is None:
            return same_quad
    if old.kind == "line" and old.visible is None and new.visible is None:
        a, b = old.geometry.coords
        c, d = new.geometry.coords
        a, b = (a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)
        return min(max(dist(a, c), dist(b, d)), max(dist(a, d), dist(b, c))) <= tolerance
    a, b = old.comparison_geometry, new.comparison_geometry
    if old.kind in {"area", "hatch"} and _topology(a) != _topology(b):
        return False
    if old.kind in {"line", "curve"} and (old.visible is not None or new.visible is not None):
        a_parts = len(a.geoms) if a.geom_type == "MultiLineString" else 1
        b_parts = len(b.geoms) if b.geom_type == "MultiLineString" else 1
        if a_parts != b_parts:
            return False
    geometry = a if offset == (0.0, 0.0) else translate(a, dx, dy)
    return geometry.hausdorff_distance(b) <= tolerance


def _property_equal(old, new):
    if isinstance(old, float) and isinstance(new, float):
        return isclose(old, new, rel_tol=1e-6, abs_tol=1e-6)
    if isinstance(old, tuple) and isinstance(new, tuple):
        return len(old) == len(new) and all(_property_equal(a, b) for a, b in zip(old, new))
    return old == new


def _changed_properties(old, new):
    return tuple(
        key for key in sorted(old.keys() | new.keys())
        if not _property_equal(old.get(key), new.get(key))
    )


def _text_revision(old, new, offset, tolerance):
    if old.primitive.kind != "text" or hypot(*offset) > tolerance:
        return False
    a, b = old.primitive.properties, new.primitive.properties
    if a["text"] == b["text"] and a["font_name"] == b["font_name"]:
        return False
    x0, y0, x1, y1 = old.bounds
    u0, v0, u1, v1 = new.bounds
    if min(x1, u1) <= max(x0, u0) or min(y1, v1) <= max(y0, v0):
        return False
    a, b = old.primitive.quad[:2], new.primitive.quad[:2]
    dx, dy = a[1][0] - a[0][0], a[1][1] - a[0][1]
    ux, uy = b[1][0] - b[0][0], b[1][1] - b[0][1]
    return dx * ux + dy * uy >= 0.99 * hypot(dx, dy) * hypot(ux, uy)


def _match_change(category, i, j, old, new, offset, tolerance):
    left = old.primitive.properties
    right = new.primitive.properties
    properties = _changed_properties(left, right)
    if "stroke_spans_mm" in properties and left.get("stroke_spans_mm") and right.get("stroke_spans_mm"):
        a, b = left["stroke_spans_mm"], right["stroke_spans_mm"]
        if len(a) == len(b) and all(
            abs(end_a - end_b) <= tolerance and style_a == style_b
            for (_, end_a, style_a), (_, end_b, style_b) in zip(a, b)
        ):
            properties = tuple(key for key in properties if key != "stroke_spans_mm")
    if left.get("pattern_mm") and right.get("pattern_mm"):
        ignored = {"dash_array_mm"}
        if old.primitive.pattern_inferred or new.primitive.pattern_inferred:
            ignored.add("dash_phase_mm")
        if same_pattern(left, right):
            ignored.add("pattern_mm")
            if old.primitive.pattern_inferred != new.primitive.pattern_inferred:
                ignored.add("line_cap")
        properties = tuple(key for key in properties if key not in ignored)
    if old.primitive.kind == "dimension":
        old_stations = left["station_offsets_mm"]
        new_stations = right["station_offsets_mm"]
        properties = tuple(key for key in properties if key != "station_offsets_mm")
        if category == "unchanged" and (
            len(old_stations) != len(new_stations)
            or any(dist(a, b) > tolerance + 1e-6 for a, b in zip(old_stations, new_stations))
        ):
            category = "geometry_changed"
    if old.primitive.kind == "image" and (
        left["pixel_digest"] is None or right["pixel_digest"] is None
    ):
        return Change("uncertain", i, reason="image_content_unavailable", candidate_after_ids=(j,))
    if (category == "unchanged" and properties) or (
        category == "geometry_changed" and _text_revision(old, new, offset, tolerance)
    ):
        category = "properties_changed"
    return Change(
        category, i, j, changed_properties=properties,
        displacement_mm=offset if category == "moved" else None,
        geometric_heuristic=category in ("moved", "geometry_changed"),
    )


def _geometry_candidate(old, new, offset, tolerance):
    if _text_revision(old, new, offset, tolerance):
        return True
    if min(old.size, new.size) < 0.65 * max(old.size, new.size):
        return False
    if hypot(*offset) > tolerance * 3 + min(old.size, new.size) * 0.15:
        return False
    if old.primitive.kind != "dimension" and hypot(*offset) > tolerance and _same_geometry(old, new, tolerance, offset):
        return False
    distance = old.primitive.comparison_geometry.hausdorff_distance(new.primitive.comparison_geometry)
    return distance <= max(tolerance * 3, min(old.size, new.size) * 0.25)


class _Matcher:
    def __init__(self, before, after, options):
        self.before = tuple(map(_Located.from_primitive, before))
        self.after = tuple(map(_Located.from_primitive, after))
        self.options = options
        self.remaining_before = set(range(len(before)))
        self.remaining_after = set(range(len(after)))
        self.changes = []
        groups = defaultdict(list)
        for j, located in enumerate(self.after):
            groups[located.primitive.kind].append(j)
        self.index = {
            kind: (ids, STRtree([Point(self.after[j].center) for j in ids]))
            for kind, ids in groups.items()
        }

    def _find_candidates(self, i, stage):
        old = self.before[i]
        by_kind = self.index.get(old.primitive.kind)
        if by_kind is None:
            return []
        ids, index = by_kind
        # PDFium exposes path coordinates as floats. Allow for rounding at the boundary.
        tolerance = self.options.tolerance_mm + 1e-6
        # Prefer shape preservation over proximity to repeated short strokes.
        move_shape_tolerance = min(0.1 + 1e-6, tolerance)
        if stage == "unchanged":
            radius = max(tolerance, pattern_period(old.primitive.properties))
        elif stage == "moved":
            radius = self.options.max_move_mm
        else:
            radius = tolerance * 3 + old.size * 0.15
        x, y = old.center
        window = box(x - radius, y - radius, x + radius, y + radius)
        matches = []
        approximate_moves = []
        for position in index.query(window):
            j = ids[position]
            if j not in self.remaining_after:
                continue
            new = self.after[j]
            offset = new.center[0] - x, new.center[1] - y
            if stage == "unchanged":
                matched = _same_geometry(old, new, tolerance)
            elif stage == "moved":
                same_text = old.primitive.kind != "text" or (
                    old.primitive.properties["text"] == new.primitive.properties["text"]
                )
                if not same_text or not tolerance < hypot(*offset) <= radius:
                    continue
                matched = _same_geometry(old, new, move_shape_tolerance, offset)
                if not matched and _same_geometry(old, new, tolerance, offset):
                    approximate_moves.append(j)
            else:
                matched = _geometry_candidate(old, new, offset, tolerance)
            if matched:
                matches.append(j)
        return sorted(matches or approximate_moves)

    def _equivalent_sources(self):
        coarse = defaultdict(list)
        for i in sorted(self.remaining_before):
            record = self.before[i]
            coarse[record.primitive.kind, record.bounds, record.center].append(i)
        for group in coarse.values():
            if len(group) == 1:
                yield group
                continue
            exact = defaultdict(list)
            for i in group:
                item = self.before[i].primitive
                text_key = (
                    (item.properties["text"], item.properties["font_name"])
                    if item.kind == "text" else None
                )
                exact[item.comparison_geometry.wkb, item.quad, text_key].append(i)
            yield from exact.values()

    def _match_same_position(self, candidates, pairs):
        # Match interchangeable occurrences one-to-one before looking for moves.
        # An augmenting path can reassign an earlier pair to avoid losing a match.
        owners = {j: i for i, j in pairs.items()}
        for i in sorted(candidates, key=lambda i: (len(candidates[i]), i)):
            if i in pairs:
                continue
            queue = deque([i])
            predecessors = {}
            while queue:
                left = queue.popleft()
                for right in candidates[left]:
                    if right in predecessors:
                        continue
                    predecessors[right] = left
                    if right not in owners:
                        break
                    queue.append(owners[right])
                else:
                    continue
                while right is not None:
                    left = predecessors[right]
                    previous = pairs.get(left)
                    pairs[left] = right
                    owners[right] = left
                    right = previous
                break
        return pairs

    @staticmethod
    def _endpoints(located):
        primitive = located.primitive
        geometry = primitive.comparison_geometry
        if primitive.kind not in ("line", "curve") or geometry.geom_type != "LineString":
            return ()
        return geometry.coords[0], geometry.coords[-1]

    def _same_layer_moves(self, candidates, anchors):
        """Resolve mutually unique candidates with matching PDF layer provenance."""
        used = set(anchors.values())
        forward = {}
        incoming = defaultdict(int)
        for i, matches in candidates.items():
            name = self.before[i].primitive.layer_name
            if not name or i in anchors:
                continue
            old = self.before[i]
            preferred = []
            for j in matches:
                new = self.after[j]
                if j in used or new.primitive.layer_name != name:
                    continue
                offset = new.center[0] - old.center[0], new.center[1] - old.center[1]
                if _same_geometry(old, new, min(.1, self.options.tolerance_mm) + 1e-6, offset):
                    preferred.append(j)
                    incoming[j] += 1
            forward[i] = preferred
        return {i: js[0] for i, js in forward.items() if len(js) == 1 and incoming[js[0]] == 1}

    def _move_components(self, located, ids):
        """Build short connected contours using endpoint proximity and layer identity."""
        ends = {i: self._endpoints(located[i]) for i in ids}
        joints = [(i, end) for i, points in ends.items() for end in points]
        if not joints:
            return {}
        index = STRtree([Point(end) for _, end in joints])
        unseen = set(ends)
        result = {}
        while unseen:
            queue = [unseen.pop()]
            component = set(queue)
            for i in queue:
                for x, y in ends[i]:
                    for position in index.query(box(x - .025, y - .025, x + .025, y + .025)):
                        j, point = joints[position]
                        if (j in unseen and located[j].primitive.layer_name == located[i].primitive.layer_name
                                and dist((x, y), point) <= .025):
                            unseen.remove(j)
                            component.add(j)
                            queue.append(j)
            if 3 <= len(component) <= 64:
                key = min(component)
                result[key] = component
        return result

    def _resolve_contour_moves(self, candidates, anchors):
        unmatched = {i: matches for i, matches in candidates.items() if i not in anchors}
        used = set(anchors.values())
        source_groups = self._move_components(self.before, unmatched)
        target_groups = self._move_components(
            self.after, {j for matches in unmatched.values() for j in matches} - used,
        )
        target_group = {j: key for key, group in target_groups.items() for j in group}
        proposed = defaultdict(list)
        incoming = defaultdict(int)
        tolerance = min(.1, self.options.tolerance_mm) + 1e-6
        for key, group in source_groups.items():
            seed = min(group, key=lambda i: len(unmatched[i]))
            old = self.before[seed]
            for target in unmatched[seed]:
                target_key = target_group.get(target)
                if target_key is None or len(target_groups[target_key]) != len(group):
                    continue
                new = self.after[target]
                if old.primitive.layer_name and new.primitive.layer_name != old.primitive.layer_name:
                    continue
                offset = new.center[0] - old.center[0], new.center[1] - old.center[1]
                members = target_groups[target_key]
                pairs = {}
                for i in group:
                    matches = [j for j in unmatched[i] if j in members
                               and _same_geometry(self.before[i], self.after[j], tolerance, offset)]
                    if len(matches) != 1:
                        break
                    pairs[i] = matches[0]
                if len(pairs) == len(group) and len(set(pairs.values())) == len(group):
                    if all(pairs != other for _, other in proposed[key]):
                        proposed[key].append((target_key, pairs))
                        incoming[target_key] += 1
        return {i: j for matches in proposed.values() if len(matches) == 1
                for target, pairs in matches if incoming[target] == 1 for i, j in pairs.items()}

    def _resolve_connected_moves(self, candidates, incoming):
        """Use uniquely matched neighbouring segments to resolve a common translation."""
        anchors = {
            i: matches[0] for i, matches in candidates.items()
            if len(matches) == 1 and incoming[matches[0]] == 1
        }
        anchors.update(self._same_layer_moves(candidates, anchors))
        anchors.update(self._resolve_contour_moves(candidates, anchors))
        tolerance = self.options.tolerance_mm + 1e-6
        joint_tolerance = min(0.025, tolerance / 4)
        endpoints = {i: self._endpoints(self.before[i]) for i in candidates}
        target_endpoints = {
            j: self._endpoints(self.after[j]) for j in incoming
        }
        joints = [(i, end) for i, points in endpoints.items() for end in points]
        if not joints or not anchors:
            return anchors
        index = STRtree([Point(end) for _, end in joints])
        frontier = anchors.copy()
        used = set(anchors.values())
        supported = defaultdict(set)
        while frontier:
            for anchor, target in frontier.items():
                old, new = self.before[anchor], self.after[target]
                offset = new.center[0] - old.center[0], new.center[1] - old.center[1]
                for end in endpoints[anchor]:
                    x, y = end
                    translated = x + offset[0], y + offset[1]
                    target_joints = [
                        tip for tip in target_endpoints[target] if dist(translated, tip) <= tolerance
                    ]
                    window = box(x - joint_tolerance, y - joint_tolerance,
                                 x + joint_tolerance, y + joint_tolerance)
                    for position in index.query(window):
                        i, source_joint = joints[position]
                        if i in anchors or dist(end, source_joint) > joint_tolerance:
                            continue
                        for j in candidates[i]:
                            if j in used or not any(
                                dist(tip, other) <= joint_tolerance
                                for tip in target_joints for other in target_endpoints[j]
                            ):
                                continue
                            if _same_geometry(self.before[i], self.after[j], tolerance, offset):
                                supported[i].add(j)

            # Keep multiple supported positions ambiguous, including competing claims.
            claims = defaultdict(set)
            for i, targets in supported.items():
                if i in anchors:
                    continue
                targets.difference_update(used)
                for j in targets:
                    claims[j].add(i)
            frontier = {
                i: j for j, sources in claims.items() if len(sources) == 1
                for i in sources if len(supported[i]) == 1
            }
            anchors.update(frontier)
            used.update(frontier.values())
        return anchors

    def _apply_stage(self, stage):
        candidates = {}
        incoming = defaultdict(int)
        for group in self._equivalent_sources():
            matches = tuple(self._find_candidates(group[0], stage))
            if matches:
                for i in group:
                    candidates[i] = matches
                for j in matches:
                    incoming[j] += len(group)

        if stage == "unchanged":
            # Match equal properties first, then maximize positional matches.
            equal_properties = {}
            for i, matches in candidates.items():
                old = self.before[i]
                ordered = tuple(sorted(matches, key=lambda j: (dist(old.center, self.after[j].center), j)))
                candidates[i] = ordered
                equal_properties[i] = tuple(
                    j for j in ordered if not _changed_properties(old.primitive.properties,
                                                                  self.after[j].primitive.properties)
                )
            pairs = self._match_same_position(equal_properties, {})
            self._match_same_position(candidates, pairs)
            for i, j in pairs.items():
                self.changes.append(_match_change(
                    stage, i, j, self.before[i], self.after[j], (0., 0.), self.options.tolerance_mm,
                ))
            self.remaining_before.difference_update(pairs)
            self.remaining_after.difference_update(pairs.values())
            return

        resolved = self._resolve_connected_moves(candidates, incoming) if stage == "moved" else {}
        consumed = set(resolved.values())
        frozen_after = set(consumed)
        frozen_before = set()
        for i, matches in candidates.items():
            j = resolved.get(i, matches[0])
            if i in resolved or (stage != "moved" and len(matches) == 1 and incoming[j] == 1):
                old, new = self.before[i], self.after[j]
                displacement = new.center[0] - old.center[0], new.center[1] - old.center[1]
                change = _match_change(stage, i, j, old, new, displacement, self.options.tolerance_mm)
            else:
                if consumed:
                    matches = tuple(j for j in matches if j not in consumed)
                if not matches:
                    # All of its former candidates have a supported match elsewhere.
                    continue
                change = Change(
                    "uncertain", i, reason=f"ambiguous_{stage}",
                    candidate_after_ids=matches,
                )
            frozen_before.add(i)
            frozen_after.update(change.candidate_after_ids)
            if change.after_id is not None:
                frozen_after.add(change.after_id)
            self.changes.append(change)
        self.remaining_before.difference_update(frozen_before)
        self.remaining_after.difference_update(frozen_after)

    def compare(self):
        self._apply_stage("unchanged")
        if self.options.max_move_mm > self.options.tolerance_mm:
            self._apply_stage("moved")
        self._apply_stage("geometry_changed")
        self.changes.extend(Change("removed", i) for i in sorted(self.remaining_before))
        self.changes.extend(Change("added", after_id=j) for j in sorted(self.remaining_after))
        return tuple(self.changes)


def _references(primitives):
    return tuple(
        ElementRef(i, item.kind, item.object_paths, item.comparison_geometry.bounds, item.properties)
        for i, item in enumerate(primitives)
    )


def _compare_page(before, after, options):
    kinds = frozenset(KINDS) - options.exclude
    # Keep joining/flattening precise even with a wider matching tolerance.
    normalization_tolerance = min(options.tolerance_mm, 0.1)
    left, left_warnings = normalize_page(before, kinds, normalization_tolerance) if before else ([], [])
    if before is not None and before is after:
        left_refs = _references(left)
        right, right_warnings, right_refs = left, left_warnings, left_refs
        changes = tuple(Change("unchanged", i, i) for i in range(len(left)))
    else:
        right, right_warnings = normalize_page(after, kinds, normalization_tolerance) if after else ([], [])
        left, right = (
            corroborate_patterns(left, right, options.tolerance_mm, options.max_move_mm),
            corroborate_patterns(right, left, options.tolerance_mm, options.max_move_mm),
        )
        left_refs, right_refs = _references(left), _references(right)
        changes = _Matcher(left, right, options).compare()
    report = PageComparison(
        before.number if before else None, after.number if after else None,
        left_refs, right_refs, changes,
        (*before.warnings, *left_warnings) if before else (),
        (*after.warnings, *right_warnings) if after else (),
    )
    return report, left, right


def compare_documents(
    before: Document, after: Document, options: ComparisonOptions | None = None,
) -> ComparisonResult:
    """Vergleicht Seiten in Dokumentreihenfolge. IDs gelten pro Seite und Revision."""
    options = options or ComparisonOptions()
    return ComparisonResult(
        options.tolerance_mm, options.max_move_mm, tuple(sorted(options.exclude)),
        tuple(_compare_page(a, b, options)[0] for a, b in zip_longest(before.pages, after.pages)),
    )


def _same_pdf_bytes(before: str | Path, after: str | Path) -> bool:
    left, right = Path(before), Path(after)
    if left.samefile(right):
        return True
    if left.stat().st_size != right.stat().st_size:
        return False
    chunk_size = 1024 * 1024
    with left.open("rb") as source, right.open("rb") as candidate:
        for chunk in iter(lambda: source.read(chunk_size), b""):
            if chunk != candidate.read(chunk_size):
                return False
        return not candidate.read(1)


def _analyze_pair(before: str | Path, after: str | Path, options: ComparisonOptions):
    identical = _same_pdf_bytes(before, after)
    image_digests = "image" not in options.exclude
    first = analyze_pdf(before, image_digests=image_digests)
    second = first if identical else analyze_pdf(after, image_digests=image_digests)
    return first, second


def compare_pdfs(
    before: str | Path, after: str | Path, options: ComparisonOptions | None = None,
) -> ComparisonResult:
    options = options or ComparisonOptions()
    return compare_documents(*_analyze_pair(before, after, options), options)
