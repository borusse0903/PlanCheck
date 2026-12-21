"""Recognize bounded hatch ink for picking without changing PDF comparison."""

from collections import Counter, deque
from dataclasses import dataclass
from math import hypot
from statistics import median
from threading import Lock

from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, snap, unary_union

from ..model import Affine, PathElement
from ..normalize import _clip_mask, _subpaths
from .pattern_picking import Ink, _distance, _straight_ink, _unit

# All distances are measured on the sheet, in millimetres.
_EDGE_ERROR = .07
_SEARCH_RADIUS = 30
_CLIP_JOIN_ERROR = .006


@dataclass(frozen=True)
class _Region:
    face: Polygon
    clip: tuple = ()


def _paths(element, sheet):
    for parts in _subpaths(sheet, element, .02, False):
        if parts and all(part.kind == "line" for part in parts):
            yield (parts[0].points[0], *(part.points[-1] for part in parts))


def _longest(ink):
    return max(ink, key=lambda mark: hypot(mark.end[0] - mark.start[0], mark.end[1] - mark.start[1]))


def _width(element):
    return (element.style.stroke_width or 0) * hypot(element.transform.a, element.transform.b)


def _wall_strips(borders, point):
    # Some contours only draw the two longitudinal edges. Use them as
    # a boundary candidate when both ends agree and the click is between them.
    rails = []
    for border in borders:
        coordinates = tuple(border.coords)
        for a, b in zip(coordinates, coordinates[1:]):
            length = hypot(b[0] - a[0], b[1] - a[1])
            if length >= 2 and LineString((a, b)).distance(point) <= 8:
                rails.append((min(a, b), max(a, b), length))

    for i, (a, b, length) in enumerate(rails):
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        for c, d, other_length in rails[:i]:
            if abs(length - other_length) > _EDGE_ERROR:
                continue
            dx, dy = c[0] - a[0], c[1] - a[1]
            width = abs(dx * uy - dy * ux)
            if not .3 <= width <= min(8, length / 2):
                continue
            if (abs(dx * ux + dy * uy) > _EDGE_ERROR
                    or hypot(d[0] - b[0] - dx, d[1] - b[1] - dy) > _EDGE_ERROR):
                continue
            face = Polygon((a, b, d, c))
            if face.is_valid and face.covers(point):
                yield _Region(face)


def _regions(elements, seed, sheet, point):
    rings = []
    fills = []
    borders = []
    for element in elements:
        if element.clip_paths or (element.stroked and element.style.dash_array != ()):
            continue
        closed = []
        for points in _paths(element, sheet):
            if len(points) >= 4 and points[0] == points[-1]:
                closed.append(LineString(points))
            if element.stroked and _width(element) > 1.35 * _width(seed):
                borders.append(LineString(points))
        if closed:
            # Nested contours describe bounded faces including any holes.
            for face in polygonize(unary_union(closed)):
                if face.covers(point):
                    (fills if element.style.fill_rule and not element.stroked else rings).append(_Region(face))

    if seed.clip_paths:
        clip = _clip_mask(seed.clip_paths, sheet, [], seed.object_path)
        if clip is not None and clip.geom_type == "Polygon":
            rings.append(_Region(clip, seed.clip_paths))

    # Wall outlines often use individual lines. Use the thicker linework
    # only so that transverse hatch ink does not subdivide a wall into cells.
    if borders:
        edges = unary_union([set_precision(line, .015) for line in borders])
        for face in polygonize(edges):
            if face.area < .5 or not face.covers(point):
                continue
            rings.append(_Region(face))
    return [
        *sorted(rings, key=lambda region: region.face.area),
        *sorted(fills, key=lambda region: region.face.area),
        *sorted(_wall_strips(borders, point), key=lambda region: region.face.area),
    ]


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
        phases = [Counter() for _ in range(period)]
        for index, complete in known:
            phases[index % period][complete] += 1
        if not all(phases):
            continue
        dominant = [phase.most_common(1)[0] for phase in phases]
        # An isolated interrupted carrier can occur where an overlaid
        # detail masks part of an otherwise consistently repeated hatch.
        mismatches = len(known) - sum(votes for _, votes in dominant)
        if ({complete for complete, _ in dominant} == {False, True}
                and (mismatches == 0 or mismatches == 1 and min(votes for _, votes in dominant) >= 8)):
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
    def __init__(self, page, sheet, native_faces, axis_refs):
        self.page = page
        self.sheet = sheet
        self.inverse = sheet.inverse()
        self.scale = hypot(sheet.a, sheet.b)
        self.lock = Lock()
        self.groups = {}
        self.paths = None
        self.native_faces = native_faces
        self.native_groups = {}
        self.axis_refs = axis_refs

    def pick(self, ref, position, tolerance):
        with self.lock:
            return self._pick(ref, position, tolerance)

    def _prepare_paths(self):
        if self.paths is None:
            self.paths = {element.object_path: element for element in self.page.elements
                          if isinstance(element, PathElement) and (element.stroked or element.style.fill_rule)}

    def pick_native(self, ref):
        with self.lock:
            self._prepare_paths()
            if ref in self.native_groups:
                return self.native_groups[ref]
            seed = self.paths[ref]
            if ref not in self.native_faces or seed.pattern_origin is None:
                return (ref,)
            candidates = {candidate: face for candidate, face in self.native_faces.items()
                          if self._same_native_pattern(seed, self.paths[candidate])}
            connected = {ref}
            pending = deque([self.native_faces[ref]])
            candidates.pop(ref, None)
            while pending:
                face = pending.popleft()
                for candidate, other in tuple(candidates.items()):
                    if other.distance(face) > _CLIP_JOIN_ERROR:
                        continue
                    aligned = snap(other, face, _CLIP_JOIN_ERROR)
                    if not aligned.is_valid:
                        continue
                    if not self._native_connection(face, aligned):
                        continue
                    connected.add(candidate)
                    del candidates[candidate]
                    pending.append(other)
            group = tuple(sorted(connected))
            self.native_groups.update((member, group) for member in group)
            return group

    def _same_native_pattern(self, seed, candidate):
        if (seed.layer_name != candidate.layer_name or seed.object_path[:-1] != candidate.object_path[:-1]
                or seed.tiling_pattern[1:] != candidate.tiling_pattern[1:]
                or seed.pattern_preview_digest != candidate.pattern_preview_digest
                or seed.style.fill_rgba != candidate.style.fill_rgba or candidate.pattern_origin is None):
            return False
        _, _, basis, xstep, ystep = seed.tiling_pattern
        if not xstep or not ystep:
            return False
        try:
            matrix = Affine(*basis)
            inverse = matrix.inverse()
        except ValueError:
            return False
        offset = tuple(b - a for a, b in zip(seed.pattern_origin, candidate.pattern_origin))
        steps = (xstep, ystep)
        residual = tuple(value - round(value / step) * step
                         for value, step in zip(inverse.apply(offset), steps))
        return (hypot(*matrix.apply(residual)) * self.scale <= _CLIP_JOIN_ERROR
                and all(abs(error / step) <= .03 for error, step in zip(residual, steps)))

    def _native_connection(self, face, other):
        overlap = face.intersection(other)
        if overlap.area <= _CLIP_JOIN_ERROR ** 2:
            seam = face.boundary.intersection(other.boundary)
            return seam.length >= .35 and not self._drawn_joint(seam)

        # A CAD export can extend one rectangular strip under the next.
        # Require a narrow shared strip and the same transverse boundaries.
        if overlap.area > .45 * min(face.area, other.area):
            return False
        for part in (face, other, overlap):
            if part.geom_type != "Polygon" or not part.equals(box(*part.bounds)):
                return False
        x0, y0, x1, y1 = face.bounds
        a0, b0, a1, b1 = other.bounds
        if max(abs(y0 - b0), abs(y1 - b1)) <= _CLIP_JOIN_ERROR:
            seams = [LineString(((x, y0), (x, y1))) for x in (overlap.bounds[0], overlap.bounds[2])]
        elif max(abs(x0 - a0), abs(x1 - a1)) <= _CLIP_JOIN_ERROR:
            seams = [LineString(((x0, y), (x1, y))) for y in (overlap.bounds[1], overlap.bounds[3])]
        else:
            return False
        return all(seam.length >= .35 and not self._drawn_joint(seam) for seam in seams)

    def _bounds_query(self, bounds):
        left, bottom, right, top = self.inverse.bounds(bounds)
        for element in self.paths.values():
            a, b, c, d = element.bounds
            if a <= right and c >= left and b <= top and d >= bottom:
                yield element

    @staticmethod
    def _same_ink(seed, element):
        return (element.stroked and element.layer_name == seed.layer_name and not element.style.fill_rule
                and element.style.dash_array == ()
                and element.style.stroke_rgba == seed.style.stroke_rgba
                and abs(_width(element) - _width(seed)) <= .008)

    def _region_ink(self, region, seed):
        face = region.face
        support = face.buffer(_EDGE_ERROR)
        contour = face.boundary.buffer(.025)
        ink = []
        for element in self._bounds_query(support.bounds):
            if (not self._same_ink(seed, element)
                    or element.clip_paths and element.clip_paths != seed.clip_paths):
                continue
            for mark in _straight_ink(element, self.sheet):
                if mark.start == mark.end:
                    continue
                line = LineString((mark.start, mark.end))
                if contour.covers(line):
                    continue
                if support.covers(line):
                    ink.append(mark)
                elif region.clip and element.clip_paths == region.clip:
                    ink.extend(Ink(mark.ref, part.coords[0], part.coords[-1])
                               for part in _parts(face.intersection(line)))
        return ink

    def _drawn_joint(self, seam):
        coverage = []
        for element in self._bounds_query(seam.buffer(_EDGE_ERROR).bounds):
            if (not element.stroked or element.object_path in self.axis_refs
                    or element.style.dash_array != ()):
                continue
            if element.clip_paths:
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
                adjacent = _Region(neighbor, clip)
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
        combined = _fit_face(_Region(union), ink, axis)
        # Re-evaluate the entire face as one hatch. A shared seam alone
        # does not justify joining independently phased marks.
        recognized = set(combined)
        if (len(combined) > len(group) and set(group) <= recognized
                and all(len(recognized.intersection(part)) >= 3 for part in by_part)):
            return combined
        return group

    def _pick(self, ref, position, tolerance):
        self._prepare_paths()
        seed = self.paths.get(ref)
        if seed is None or seed.style.fill_rule or seed.style.dash_array != ():
            return ()
        point = Point(self.sheet.apply(position))
        clicked = min(_straight_ink(seed, self.sheet), key=lambda mark: _distance(mark, point), default=None)
        if clicked is None or _distance(clicked, point) > tolerance*self.scale:
            return ()
        # Membership depends on the face containing the actual point.
        # A stroke can continue across a seam into another face.
        key = (ref, tuple(position), tolerance)
        if key in self.groups:
            return self.groups[key]
        if len(self.groups) >= 128:
            self.groups.clear()

        x, y = position
        radius = _SEARCH_RADIUS/self.scale
        nearby = []
        for element in self.paths.values():
            if element.layer_name != seed.layer_name or element.object_path in self.axis_refs:
                continue
            a, b, c, d = element.bounds
            if a <= x+radius and c >= x-radius and b <= y+radius and d >= y-radius:
                nearby.append(element)

        for region in _regions(nearby, seed, self.sheet, point):
            face = region.face
            if (not .5 <= face.area <= 12000 or not face.covers(point)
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
                self.groups[key] = group
                return group
        self.groups[key] = ()
        return ()
