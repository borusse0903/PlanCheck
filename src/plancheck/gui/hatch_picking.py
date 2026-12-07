"""Recognize bounded hatch ink for picking without changing PDF comparison."""

from collections import Counter, deque
from dataclasses import dataclass
from math import hypot
from statistics import median
from threading import Lock

from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, snap, unary_union

from ..model import PathElement
from ..normalize import _clip_mask, _subpaths
from .pattern_picking import Ink, _distance, _straight_ink, _unit

# All distances are measured on the sheet, in millimetres.
_EDGE_ERROR = .07
_SEARCH_RADIUS = 30
_CLIP_JOIN_ERROR = .006


@dataclass(frozen=True)
class _Region:
    face: Polygon
    border_refs: frozenset
    clip: tuple = ()


def _paths(element, sheet):
    for parts in _subpaths(sheet, element, .02, False):
        if parts and all(part.kind == "line" for part in parts):
            yield (parts[0].points[0], *(part.points[-1] for part in parts))


def _longest(ink):
    return max(ink, key=lambda mark: hypot(mark.end[0] - mark.start[0], mark.end[1] - mark.start[1]))


def _width(element):
    return (element.style.stroke_width or 0) * hypot(element.transform.a, element.transform.b)


def _regions(elements, seed, sheet, point):
    rings = []
    borders = []
    for element in elements:
        if element.clip_paths or element.style.dash_array != ():
            continue
        closed = []
        for points in _paths(element, sheet):
            if len(points) >= 4 and points[0] == points[-1]:
                closed.append(LineString(points))
            if _width(element) > 1.35 * _width(seed):
                borders.append((element.object_path, LineString(points)))
        if closed:
            # Nested contours describe bounded faces including any holes.
            for face in polygonize(unary_union(closed)):
                if face.covers(point):
                    rings.append(_Region(face, frozenset({element.object_path})))

    if seed.clip_paths:
        clip = _clip_mask(seed.clip_paths, sheet, [], seed.object_path)
        if clip is not None and clip.geom_type == "Polygon":
            rings.append(_Region(clip, frozenset(), seed.clip_paths))

    # Wall outlines often use individual lines. Use the thicker linework
    # only so that transverse hatch ink does not subdivide a wall into cells.
    if borders:
        snapped = [(ref, set_precision(line, .015)) for ref, line in borders]
        edges = unary_union([line for _, line in snapped])
        for face in polygonize(edges):
            if face.area < .5 or not face.covers(point):
                continue
            boundary = face.boundary.buffer(.025)
            refs = frozenset(ref for ref, line in snapped if boundary.covers(line))
            rings.append(_Region(face, refs))
    return sorted(rings, key=lambda region: region.face.area)


def _parts(geometry):
    if geometry.geom_type == "LineString":
        if not geometry.is_empty:
            yield geometry
    elif hasattr(geometry, "geoms"):
        for member in geometry.geoms:
            yield from _parts(member)


def _repeats_between_lanes(solid, broken, count):
    if min(len(solid), len(broken)) < 2:
        return False
    # Short boundary carriers can be entirely filled even when the
    # corresponding lane is dashed elsewhere in the area.
    known = [(index, True) for index in solid if index not in (0, count - 1)]
    known.extend((index, False) for index in broken)
    for period in range(2, min(count // 2, 8) + 1):
        phases = {}
        for index, complete in known:
            phase = index % period
            if phase in phases and phases[phase] != complete:
                break
            phases[phase] = complete
        else:
            if len(phases) == period and set(phases.values()) == {False, True}:
                return True
    return False


def _fit_face(region, ink, axis, *, rounding=0.):
    ux, uy = axis
    ox, oy = region.face.representative_point().coords[0]
    face = region.face
    boundary = face.boundary
    limit = hypot(face.bounds[2]-face.bounds[0], face.bounds[3]-face.bounds[1]) + 1
    aligned = []
    for mark in ink:
        a, b = mark.start, mark.end
        offsets = [(y-oy)*ux - (x-ox)*uy for x, y in (a, b)]
        if abs(offsets[0]-offsets[1]) > min(.07, max(rounding, .05*hypot(b[0]-a[0], b[1]-a[1]))):
            continue
        if boundary.distance(Point((a[0]+b[0])/2, (a[1]+b[1])/2)) < .045:
            continue
        along = sorted((x-ox)*ux + (y-oy)*uy for x, y in (a, b))
        aligned.append((sum(offsets)/2, *along, mark))

    lanes = []
    for row in sorted(aligned, key=lambda row: row[:3]):
        if not lanes or row[0]-lanes[-1][0][0] > .06:
            lanes.append([])
        lanes[-1].append(row)
    if len(lanes) < 2:
        return ()
    offsets = [median(row[0] for row in lane) for lane in lanes]
    gaps = [b-a for a, b in zip(offsets, offsets[1:])]
    pitch = median(gaps)
    if pitch < .20 or any(abs(gap-pitch) > max(.055, .065*pitch) for gap in gaps):
        return ()

    solid, dashed = [], []
    for number, (lane, offset) in enumerate(zip(lanes, offsets)):
        x, y = ox - uy*offset, oy + ux*offset
        carrier = LineString(((x-ux*limit, y-uy*limit), (x+ux*limit, y+uy*limit)))
        available = face.intersection(carrier).length
        if available < .15:
            continue
        end, painted = -float("inf"), 0.
        for _, lo, hi, _ in sorted(lane, key=lambda row: row[1]):
            painted += max(0., hi-max(lo, end))
            end = max(end, hi)
        if painted >= available - max(.14, .06*available):
            solid.append(number)
        elif available >= .7:
            dashed.append(number)
        else:
            return ()

    if dashed:
        if not _repeats_between_lanes(solid, dashed, len(lanes)):
            return ()
    elif len(solid) < 3 and not (len(solid) == 2 and limit <= 11):
        return ()
    return tuple(row[-1] for lane in lanes for row in lane)


def _crossed_face(region, ink, direction):
    aligned, transverse = [], []
    ux, uy = direction
    for mark in ink:
        axis = _unit(mark)
        if axis is None:
            continue
        cross = abs(ux * axis[1] - uy * axis[0])
        if cross <= .15:
            aligned.append(mark)
        elif cross >= .5:
            transverse.append(mark)
    if len(aligned) < 2 or len(transverse) < 2:
        return ()
    families = [_fit_face(region, marks, _unit(_longest(marks)), rounding=.045)
                for marks in (aligned, transverse)]
    if not all(families):
        return ()
    first, second = ([LineString((mark.start, mark.end)) for mark in family] for family in families)
    # Both families must occupy the same face and cross in its interior.
    # Touching endpoints alone also occur in outlines and adjacent fields.
    if not any(a.crosses(b) for a in first for b in second):
        return ()
    return tuple(sorted(set().union(*families), key=lambda mark: (mark.ref, mark.start, mark.end)))


def _family_directions(ink, direction):
    ux, uy = direction
    aligned = Counter()
    representative = {}
    for mark in ink:
        axis = _unit(mark)
        if axis is not None and abs(ux * axis[1] - uy * axis[0]) <= .10:
            bucket = tuple(round(value, 3) for value in axis)
            aligned[bucket] += 1
            representative.setdefault(bucket, axis)
    for bucket, _ in sorted(aligned.items(), key=lambda entry: (-entry[1], entry[0]))[:6]:
        yield representative[bucket]


class HatchIndex:
    def __init__(self, page, sheet):
        self.page = page
        self.sheet = sheet
        self.inverse = sheet.inverse()
        self.scale = hypot(sheet.a, sheet.b)
        self.lock = Lock()
        self.groups = {}
        self.paths = None

    def pick(self, ref, position, tolerance):
        with self.lock:
            return self._pick(ref, position, tolerance)

    def _bounds_query(self, bounds):
        left, bottom, right, top = self.inverse.bounds(bounds)
        for element in self.paths.values():
            a, b, c, d = element.bounds
            if a <= right and c >= left and b <= top and d >= bottom:
                yield element

    @staticmethod
    def _same_ink(seed, element):
        return (element.layer_name == seed.layer_name and not element.style.fill_rule
                and element.style.dash_array == ()
                and element.style.stroke_rgba == seed.style.stroke_rgba
                and abs(_width(element) - _width(seed)) <= .008)

    def _region_ink(self, region, seed):
        face = region.face
        support = face.buffer(_EDGE_ERROR)
        ink = []
        for element in self._bounds_query(support.bounds):
            if (not self._same_ink(seed, element) or element.object_path in region.border_refs
                    or element.clip_paths and element.clip_paths != seed.clip_paths):
                continue
            for mark in _straight_ink(element, self.sheet):
                if mark.start == mark.end:
                    continue
                line = LineString((mark.start, mark.end))
                if support.covers(line):
                    ink.append(mark)
                elif region.clip and element.clip_paths == region.clip:
                    ink.extend(Ink(mark.ref, part.coords[0], part.coords[-1])
                               for part in _parts(face.intersection(line)))
        return ink

    def _drawn_joint(self, seam):
        coverage = []
        for element in self._bounds_query(seam.buffer(_EDGE_ERROR).bounds):
            if element.clip_paths or element.style.dash_array != ():
                continue
            for points in _paths(element, self.sheet):
                covered = seam.intersection(LineString(points).buffer(.035))
                if covered.length > .12:
                    coverage.append(covered)
        return bool(coverage) and unary_union(coverage).length >= .7 * seam.length

    def _continue_clip(self, region, seed, group):
        if not region.clip:
            return group

        connected = {region.clip: (region, seed)}
        inspected = {region.clip: region.face}
        pending = deque([region])
        while pending:
            current = pending.popleft()
            face = current.face
            for element in self._bounds_query(face.buffer(_EDGE_ERROR).bounds):
                clip = element.clip_paths
                if not clip or clip in connected or not self._same_ink(seed, element):
                    continue
                if clip not in inspected:
                    inspected[clip] = _clip_mask(clip, self.sheet, [], element.object_path)
                neighbor = inspected[clip]
                if (neighbor is None or neighbor.geom_type != "Polygon"
                        or neighbor.distance(face) > _CLIP_JOIN_ERROR):
                    continue
                neighbor = snap(neighbor, face, _CLIP_JOIN_ERROR)
                if not neighbor.is_valid:
                    continue
                seam = face.boundary.intersection(neighbor.boundary)
                if (seam.length < .35
                        or face.intersection(neighbor).area > seam.length * _CLIP_JOIN_ERROR
                        or self._drawn_joint(seam)):
                    continue
                adjacent = _Region(neighbor, frozenset(), clip)
                connected[clip] = (adjacent, element)
                pending.append(adjacent)
                if len(connected) > 8:
                    return group

        if len(connected) == 1:
            return group
        parts = sorted(connected.values(), key=lambda entry: entry[0].face.bounds)
        union = unary_union([part.face for part, _ in parts])
        if union.geom_type != "Polygon" or union.area > 12000:
            return group

        by_part = [self._region_ink(part, element) for part, element in parts]
        if any(len(part) < 3 for part in by_part):
            return group
        ink = tuple(dict.fromkeys(mark for part in by_part for mark in part))
        axis = _unit(_longest(ink))
        if axis is None:
            return group
        combined = _fit_face(_Region(union, frozenset()), ink, axis)
        # Re-evaluate the entire face as one hatch. A shared seam alone
        # does not justify joining independently phased marks.
        recognized = set(combined)
        if (len(combined) > len(group) and set(group) <= recognized
                and all(len(recognized.intersection(part)) >= 3 for part in by_part)):
            return combined
        return group

    def _pick(self, ref, position, tolerance):
        if self.paths is None:
            self.paths = {element.object_path: element for element in self.page.elements
                          if isinstance(element, PathElement) and element.stroked}
        seed = self.paths.get(ref)
        if seed is None or seed.style.fill_rule or seed.style.dash_array != ():
            return ()
        point = Point(self.sheet.apply(position))
        clicked = min(_straight_ink(seed, self.sheet), key=lambda mark: _distance(mark, point), default=None)
        if clicked is None or _distance(clicked, point) > tolerance*self.scale:
            return ()
        if clicked in self.groups:
            return self.groups[clicked]

        x, y = position
        radius = _SEARCH_RADIUS/self.scale
        nearby = []
        for element in self.paths.values():
            if element.layer_name != seed.layer_name:
                continue
            a, b, c, d = element.bounds
            if a <= x+radius and c >= x-radius and b <= y+radius and d >= y-radius:
                nearby.append(element)

        for region in _regions(nearby, seed, self.sheet, point):
            face = region.face
            if (not .5 <= face.area <= 12000 or ref in region.border_refs or not face.covers(point)
                    or not region.clip and face.boundary.distance(point) <= .045):
                continue
            ink = self._region_ink(region, seed)
            hit = min((mark for mark in ink if mark.ref == ref),
                      key=lambda mark: _distance(mark, point), default=None)
            if hit is None or _distance(hit, point) > tolerance*self.scale:
                continue
            direction = _unit(hit) or _unit(_longest(ink))
            if direction is None:
                continue
            group = _crossed_face(region, ink, direction)
            if hit not in group:
                # CAD rounding changes the apparent slope from one stroke
                # to the next. Test the common slopes independently of the hit.
                if region.clip:
                    group = self._continue_clip(region, seed, _fit_face(region, ink, direction))
                else:
                    group = next((fit for axis in _family_directions(ink, direction)
                                  if hit in (fit := _fit_face(region, ink, axis))), ())
            if hit in group:
                # A smaller validated face can be bounded by a drawn joint
                # inside a larger closed path from the same PDF.
                for mark in group:
                    self.groups[mark] = group
                self.groups[clicked] = group
                return group
        self.groups[clicked] = ()
        return ()
