"""Räumlich indizierter, konservativer Vergleich normalisierter Blattelemente."""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import zip_longest
from math import dist, hypot, isclose, isfinite
from pathlib import Path

from shapely.affinity import translate
from shapely.geometry import Point, box
from shapely.strtree import STRtree

from .extract import analyze_pdf
from .model import Document
from .normalize import KINDS, Kind, ObjectPaths, Primitive, normalize_page


@dataclass(frozen=True)
class ComparisonOptions:
    tolerance_mm: float = 0.1
    max_move_mm: float = 10.0
    exclude: frozenset[Kind] = frozenset()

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
    if any(
        abs(a + shift - b) > tolerance
        for a, b, shift in zip(left.bounds, right.bounds, (dx, dy, dx, dy))
    ):
        return False
    old, new = left.primitive, right.primitive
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
    if old.kind == "area" and _topology(a) != _topology(b):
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
    if _same_geometry(old, new, tolerance, offset):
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
        tolerance = self.options.tolerance_mm
        if stage == "unchanged":
            radius = tolerance
        elif stage == "moved":
            radius = self.options.max_move_mm
        else:
            radius = tolerance * 3 + old.size * 0.15
        x, y = old.center
        window = box(x - radius, y - radius, x + radius, y + radius)
        matches = []
        for position in index.query(window):
            j = ids[position]
            if j not in self.remaining_after:
                continue
            new = self.after[j]
            offset = new.center[0] - x, new.center[1] - y
            if stage == "unchanged":
                matched = _same_geometry(old, new, tolerance)
            elif stage == "moved":
                matched = tolerance < hypot(*offset) <= radius and _same_geometry(
                    old, new, tolerance, offset,
                )
            else:
                matched = _geometry_candidate(old, new, offset, tolerance)
            if matched:
                matches.append(j)
        return sorted(matches)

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

        for i, matches in candidates.items():
            j = matches[0]
            if len(matches) == 1 and incoming[j] == 1:
                old, new = self.before[i], self.after[j]
                displacement = new.center[0] - old.center[0], new.center[1] - old.center[1]
                change = _match_change(stage, i, j, old, new, displacement, self.options.tolerance_mm)
            else:
                change = Change(
                    "uncertain", i, reason=f"ambiguous_{stage}",
                    candidate_after_ids=matches,
                )
            self.changes.append(change)
        # Freeze every endpoint of an ambiguous component as well as definite pairs.
        self.remaining_before.difference_update(candidates)
        self.remaining_after.difference_update(incoming)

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
    left, left_warnings = normalize_page(before, kinds, options.tolerance_mm) if before else ([], [])
    left_refs = _references(left)
    if before is not None and before is after:
        right, right_warnings, right_refs = left, left_warnings, left_refs
        changes = tuple(Change("unchanged", i, i) for i in range(len(left)))
    else:
        right, right_warnings = normalize_page(after, kinds, options.tolerance_mm) if after else ([], [])
        right_refs = _references(right)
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
