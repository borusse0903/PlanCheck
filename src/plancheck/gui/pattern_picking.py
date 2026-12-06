"""Index groups of periodic straight ink for the PDF preview."""

from collections import defaultdict, deque
from dataclasses import dataclass
from math import atan2, cos, hypot, sin
from threading import Lock

from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree

from ..model import PathElement, Point as Coordinate

# All distances here are in physical sheet millimetres.
_AXIS_ERROR = .04
_INK_ERROR = .055
_MAX_GAP = 20
_MAX_PERIOD = 12
_MAX_AXIS_HYPOTHESES = 8
_MAX_COMPONENT = 512


@dataclass(frozen=True)
class Ink:
    ref: tuple[int, ...]
    start: Coordinate
    end: Coordinate


def _straight_ink(element, sheet):
    """Keep disconnected m/l strokes with their original object and endpoints."""
    start = end = None
    for segment in element.segments:
        if segment.kind == "move":
            if end is not None:
                yield Ink(element.object_path, sheet.apply(start), sheet.apply(end))
            start, end = segment.points[0], None
        elif segment.kind == "line" and not segment.closes_subpath and start is not None:
            if end is None:
                end = segment.points[0]
            else:
                start = end = None
        else:
            start = end = None
    if end is not None:
        yield Ink(element.object_path, sheet.apply(start), sheet.apply(end))


def _unit(stroke):
    dx = stroke.end[0] - stroke.start[0]
    dy = stroke.end[1] - stroke.start[1]
    length = hypot(dx, dy)
    if length > .25:
        sign = 1 if (dx if abs(dx) >= abs(dy) else dy) > 0 else -1
        return sign * dx / length, sign * dy / length
    return None


def _style_key(element):
    if (not isinstance(element, PathElement) or not element.stroked or element.clip_paths
            or element.style.fill_rule or element.style.dash_array != ()):
        return None
    t = element.transform
    return (element.layer_name, element.style, t.a, t.b, t.c, t.d)


def _distance(stroke, point):
    if stroke.start == stroke.end:
        return point.distance(Point(stroke.start))
    return point.distance(LineString((stroke.start, stroke.end)))


def _center(stroke):
    return tuple((a + b) / 2 for a, b in zip(stroke.start, stroke.end))


def _projection(mark, origin, axis):
    ux, uy = axis
    ox, oy = origin
    a, b = mark.start, mark.end
    offsets = [(x - ox) * uy - (y - oy) * ux for x, y in (a, b)]
    if (max(map(abs, offsets)) > _AXIS_ERROR
            or abs(offsets[0] - offsets[1]) > min(.045, .06 * hypot(b[0] - a[0], b[1] - a[1]))):
        return None
    return tuple(sorted((x - ox) * ux + (y - oy) * uy for x, y in (a, b)))


def _neighbours(a, b):
    # The line between the two centres is independent of which mark was
    # clicked and is less sensitive to endpoint rounding on short marks.
    origin = _center(a)
    x, y = _center(b)
    dx, dy = x - origin[0], y - origin[1]
    span = hypot(dx, dy)
    if span <= .06 or (_unit(a) is None and _unit(b) is None):
        return False
    axis = dx / span, dy / span
    first = _projection(a, origin, axis)
    second = _projection(b, origin, axis)
    return first is not None and second is not None and .06 < second[0] - first[1] <= _MAX_GAP


def _carrier_runs(ink, origin, axis):
    spans = [(*interval, mark) for mark in ink if (interval := _projection(mark, origin, axis)) is not None]
    spans.sort(key=lambda span: span[:2])
    start = 0
    for i, (left, right) in enumerate(zip(spans, spans[1:]), 1):
        if not .06 < right[0] - left[1] <= _MAX_GAP:
            if i - start >= 4:
                yield spans[start:i]
            start = i
    if len(spans) - start >= 4:
        yield spans[start:]


def _periodic_groups(spans):
    lengths = [hi - lo for lo, hi, _ in spans]
    gaps = [b[0] - a[1] for a, b in zip(spans, spans[1:])]
    matches = set()
    for period in range(1, min(_MAX_PERIOD, len(spans) // 3) + 1):
        required = max(4, 3 * period)
        covered_end = 0
        for start in range(len(spans) - required + 1):
            # A full periodic fit already contains all later starts.
            if covered_end == len(spans):
                break
            end = start + period
            while end < len(spans):
                phase = start + (end - start) % period
                gap_phase = start + (end - start - 1) % period
                if (abs(lengths[end] - lengths[phase]) > _INK_ERROR
                        or abs(gaps[end - 1] - gaps[gap_phase]) > _INK_ERROR):
                    break
                end += 1
            if end - start < required:
                continue
            left, right = start, end
            if (start > 0 and lengths[start - 1] < lengths[start + period - 1]
                    and abs(gaps[start - 1] - gaps[start + period - 1]) <= _INK_ERROR):
                left -= 1
            if (end < len(spans) and lengths[end] < lengths[start + (end - start) % period]
                    and abs(gaps[end - 1] - gaps[start + (end - start - 1) % period]) <= _INK_ERROR):
                right += 1
            matches.add((left, right))
            covered_end = end
    for left, right in sorted(matches):
        if not any((a, b) != (left, right) and a <= left and right <= b for a, b in matches):
            yield tuple(stroke for _, _, stroke in spans[left:right])


def _axis_hypotheses(ink, clicked):
    """Use longer neighbouring marks to correct direction noise on short ink."""
    direction = _unit(clicked)
    ox, oy = _center(clicked)
    axes = []
    for mark in ink:
        ax, ay = _center(mark)
        dx, dy = ax - ox, ay - oy
        if abs(dx) > 25 or abs(dy) > 25:
            continue
        axis = _unit(mark)
        if axis is None:
            continue
        ux, uy = axis
        if direction is not None and abs(ux * direction[1] - uy * direction[0]) > .06:
            continue
        distance = hypot(dx, dy)
        if abs(dx * uy - dy * ux) <= _AXIS_ERROR:
            length = hypot(mark.end[0] - mark.start[0], mark.end[1] - mark.start[1])
            axes.append((length, -distance, axis))
            if distance > 1:
                sign = 1 if dx * ux + dy * uy > 0 else -1
                axes.append((min(distance, 2 * length), -distance, (sign * dx / distance, sign * dy / distance)))

    directions = []
    for _, _, axis in sorted(axes, reverse=True):
        if all(abs(axis[0] * uy - axis[1] * ux) > .00015 for ux, uy in directions):
            directions.append(axis)
        if len(directions) == _MAX_AXIS_HYPOTHESES:
            break
    if direction is not None and direction not in directions:
        directions.append(direction)
    return directions


def _component_axes(ink, directional):
    centers = [_center(mark) for mark in ink]
    ox = sum(x for x, _ in centers) / len(centers)
    oy = sum(y for _, y in centers) / len(centers)
    xx = sum((x - ox) ** 2 for x, _ in centers)
    yy = sum((y - oy) ** 2 for _, y in centers)
    xy = sum((x - ox) * (y - oy) for x, y in centers)
    angle = .5 * atan2(2 * xy, xx - yy)
    origin, axis = (ox, oy), (cos(angle), sin(angle))
    if all(_projection(mark, origin, axis) is not None for mark in ink):
        # If all the evidence supports one fit, do not introduce competing
        # endpoints through the noisier axes of individual short strokes.
        yield origin, axis
        return

    strongest = sorted(directional, key=lambda mark: -hypot(mark.end[0] - mark.start[0],
                                                             mark.end[1] - mark.start[1]))[:4]
    anchors = dict.fromkeys(strongest + directional[::max(1, len(directional) // 8)])
    for seed in anchors:
        for axis in _axis_hypotheses(ink, seed):
            yield _center(seed), axis


class _StyleInk:
    def __init__(self, elements, sheet):
        self.ink = [mark for element in elements for mark in _straight_ink(element, sheet)]
        self.refs = defaultdict(list)
        geometries = []
        for number, mark in enumerate(self.ink):
            self.refs[mark.ref].append(number)
            geometries.append(Point(mark.start) if mark.start == mark.end else LineString((mark.start, mark.end)))
        self.tree = STRtree(geometries)
        self.members = {}

    def _component(self, first):
        seen = {first}
        pending = deque([first])
        while pending:
            number = pending.popleft()
            mark = self.ink[number]
            (x0, y0), (x1, y1) = mark.start, mark.end
            window = box(min(x0, x1) - _MAX_GAP, min(y0, y1) - _MAX_GAP,
                         max(x0, x1) + _MAX_GAP, max(y0, y1) + _MAX_GAP)
            for neighbour in self.tree.query(window):
                index = int(neighbour)
                if index not in seen and _neighbours(mark, self.ink[index]):
                    seen.add(index)
                    if len(seen) > _MAX_COMPONENT:
                        return ()
                    pending.append(index)
        return sorted(seen)

    def _classify(self, component):
        ink = [self.ink[index] for index in component]
        if len(ink) < 4:
            return
        directional = [mark for mark in ink if _unit(mark) is not None]
        if not directional:
            return
        candidates = {}
        for origin, axis in _component_axes(ink, directional):
            for run in _carrier_runs(ink, origin, axis):
                for members in _periodic_groups(run):
                    candidates.setdefault(frozenset(members), members)
        maximal = [group for group in candidates if not any(group < other for other in candidates)]
        membership = defaultdict(list)
        for group in maximal:
            for mark in group:
                membership[mark].append(group)
        for index in component:
            mark = self.ink[index]
            groups = membership[mark]
            if len(groups) == 1:
                self.members[index] = candidates[groups[0]]
            elif groups:
                self.members[index] = (mark,)

    def pick(self, ref, point, limit):
        number = min(self.refs.get(ref, ()), key=lambda index: _distance(self.ink[index], point), default=None)
        if number is None or _distance(self.ink[number], point) > limit:
            return ()
        if number not in self.members:
            component = self._component(number)
            for index in component or (number,):
                self.members[index] = ()
            self._classify(component)
        return self.members[number]


class PatternIndex:
    """Lazily classify connected ink groups once per page and style."""

    def __init__(self, page, sheet):
        self.page = page
        self.sheet = sheet
        self.styles = {}
        self.source_keys = None
        self.lock = Lock()
        self.scale = hypot(sheet.a, sheet.b)

    def pick(self, ref, position, stroke_limit):
        with self.lock:
            return self._pick(ref, position, stroke_limit)

    def _pick(self, ref, position, stroke_limit):
        if self.source_keys is None:
            self.source_keys = {}
            self.elements = defaultdict(list)
            for element in self.page.elements:
                if (key := _style_key(element)) is not None:
                    self.source_keys[element.object_path] = key
                    self.elements[key].append(element)
        key = self.source_keys.get(ref)
        if key is None:
            return ()
        if key not in self.styles:
            self.styles[key] = _StyleInk(self.elements.pop(key), self.sheet)
        return self.styles[key].pick(ref, Point(self.sheet.apply(position)), stroke_limit * self.scale)
