"""Reconstruct straight periodic stroke sequences in sheet coordinates."""

from collections import Counter, defaultdict
from dataclasses import replace
from math import dist
from statistics import median

from shapely.geometry import LineString, box
from shapely.strtree import STRtree

# Finer than the sheet tolerance so that short dots and lapses stay distinguishable.
_PATTERN_TOLERANCE = 0.045


def _canonical(ink, gaps):
    marks = tuple(0.0 if length <= 0.25 else length for length in ink)
    pairs = tuple(zip(marks, gaps))
    return min(pairs[i:] + pairs[:i] for i in range(len(pairs)))


def _describe(item, pairs):
    ink = [length for length, _ in pairs]
    if all(length == 0 for length in ink):
        style = "dotted"
    elif any(length == 0 for length in ink):
        style = "dash_dot"
    else:
        style = "dashed"
    return replace(item, properties={**item.properties, "line_type": style, "pattern_mm": pairs})


def _explicit(item):
    dash = item.properties.get("dash_array_mm")
    if not dash or not any(dash):
        return item
    sequence = dash if len(dash) % 2 == 0 else dash + dash
    # Only simplify the common simple periods. Keep arbitrary PDF patterns intact.
    for size in range(2, len(sequence), 2):
        if len(sequence) % size == 0 and sequence == sequence[:size] * (len(sequence) // size):
            sequence = sequence[:size]
            break
    ink, gaps = sequence[::2], sequence[1::2]
    if len(ink) > 2 or min(gaps) <= 0:
        return item
    pairs = _canonical(ink, gaps)
    return _describe(item, pairs)


def _intervals(segments):
    spans = []
    for lo, hi, item in sorted(segments, key=lambda entry: entry[:2]):
        if spans and lo <= spans[-1][1] + .002:
            start, end, items = spans[-1]
            items.append(item)
            spans[-1] = (start, max(hi, end), items)
        else:
            spans.append((lo, hi, [item]))
    return spans


def _runs(spans):
    if len(spans) < 4:
        return
    gaps = [b[0] - a[1] for a, b in zip(spans, spans[1:])]
    common = Counter(round(gap / _PATTERN_TOLERANCE) for gap in gaps if gap > .07)
    if not common:
        return
    typical = [key * _PATTERN_TOLERANCE for key, count in common.items() if count >= max(2, len(gaps) * .20)]
    if not typical:
        return
    limit = max(typical) + _PATTERN_TOLERANCE
    start = 0
    for i, gap in enumerate(gaps):
        if gap <= limit:
            continue
        yield spans[start:i + 1]
        start = i + 1
    yield spans[start:]


def _fit(spans):
    # Endpoint strokes may be clipped. Fit the periodic lengths on the interior.
    lengths = [hi - lo for lo, hi, _ in spans][1:-1]
    if len(lengths) < 2:
        return None
    all_gaps = [b[0] - a[1] for a, b in zip(spans, spans[1:])]
    for period in (1, 2):
        if period == 2 and len(lengths) < 3:
            continue
        ink = [median(lengths[j::period]) for j in range(period)]
        # Alternating strokes can both have a visible length. Require two
        # distinct lengths as well as the repeating gaps checked below.
        if period == 2 and abs(ink[0] - ink[1]) <= 2 * _PATTERN_TOLERANCE:
            continue
        by_position = [all_gaps[(j + 1) % period::period] for j in range(period)]
        typical_gaps = [median(group) for group in by_position]
        if any(any(abs(gap - average) > _PATTERN_TOLERANCE for gap in group)
               for group, average in zip(by_position, typical_gaps)):
            continue
        if any(abs(length - ink[i % period]) > _PATTERN_TOLERANCE for i, length in enumerate(lengths)):
            continue
        if any(length <= .25 for length in ink) and min(all_gaps) <= .15:
            continue
        end_lengths = [spans[0][1] - spans[0][0], spans[-1][1] - spans[-1][0]]
        expected = (ink[-1], ink[(len(spans) - 2) % period])
        if period == 2 and len(lengths) == 3:
            # Two matching dots bracket a full dash. Both end dashes must
            # closely match it as well, allowing for clipping at the ends.
            if not (ink[0] <= .25 < ink[1] and all(
                abs(length - ink[1]) <= 3 * _PATTERN_TOLERANCE for length in end_lengths
            )):
                continue
        # A clipped endpoint may be shorter, but must not be an unrelated long stroke.
        if any(length > limit + _PATTERN_TOLERANCE for length, limit in zip(end_lengths, expected)):
            continue
        # Make dots points at their centre, preserving the period.
        gaps = []
        for index in range(period):
            a, b = ink[index], ink[(index + 1) % period]
            gaps.append(typical_gaps[index] + sum(v / 2 for v in (a, b) if v <= .25))
        return _canonical(ink, gaps)
    return None


def _uniform_runs(spans):
    """Recover a repeat beside strokes that do not share its cadence."""
    start = 0
    reference = None
    for index, (a, b) in enumerate(zip(spans, spans[1:])):
        lengths = (a[1] - a[0], b[1] - b[0])
        gap = b[0] - a[1]
        if reference is None:
            reference = (lengths[0], gap)
        ink, space = reference
        if gap > .07 and all(abs(length - ink) <= _PATTERN_TOLERANCE for length in lengths) \
                and abs(gap - space) <= _PATTERN_TOLERANCE:
            continue
        if index + 1 - start >= 5:
            yield spans[start:index + 1]
        start = index + 1
        reference = None
    if len(spans) - start >= 5:
        yield spans[start:]


def _fit_runs(spans):
    for run in _runs(spans):
        pairs = _fit(run)
        if pairs is not None:
            yield run, pairs
            continue
        # Section lines may have a longer terminal stroke around the
        # section marker. Keep it separate from the verified alternating run.
        if len(run) >= 8:
            for interior in (run[1:], run[:-1], run[1:-1]):
                pairs = _fit(interior)
                if pairs is not None and len(pairs) == 2:
                    yield interior, pairs
                    break
            if pairs is not None and len(pairs) == 2:
                continue
        for uniform in _uniform_runs(run):
            pairs = _fit(uniform)
            if pairs is not None:
                yield uniform, pairs


def _carriers(segments):
    """Group nearly axial segments without splitting them at coordinate bin boundaries."""
    group = []
    for entry in sorted(segments, key=lambda item: item[0]):
        if group and entry[0] - group[0][0] > .002:
            yield group
            group = []
        group.append(entry)
    if group:
        yield group


def recognize_line_patterns(items):
    result = []
    carriers = defaultdict(list)
    for item in items:
        if item.kind != "line":
            result.append(item)
            continue
        if item.properties.get("dash_array_mm"):
            result.append(_explicit(item))
            continue
        if item.visible is not None or item.properties.get("dash_array_mm") != ():
            result.append(item)
            continue
        a, b = item.geometry.coords
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        parallel = int(dy > dx)
        if min(dx, dy) > max(dx, dy) * .00012 or min(dx, dy) > .002 or max(dx, dy) < .003:
            result.append(item)
            continue
        fixed = (a[1 - parallel] + b[1 - parallel]) / 2
        key = (
            parallel, item.layer_name, item.properties.get("stroke_rgba"),
            round(item.properties.get("stroke_width_mm") or 0, 5), item.properties.get("line_cap"),
        )
        lo, hi = sorted((a[parallel], b[parallel]))
        carriers[key].append((fixed, lo, hi, item))

    for parallel, segments in (
        (key[0], [(lo, hi, item) for _, lo, hi, item in cluster])
        for key, candidates in carriers.items() for cluster in _carriers(candidates)
    ):
        used = set()
        for spans, pairs in _fit_runs(_intervals(segments)):
            members = [item for _, _, items in spans for item in items]
            used.update(map(id, members))
            fixed = median((a[1 - parallel] + b[1 - parallel]) / 2
                           for item in members for a, b in [item.geometry.coords])

            def point(value):
                return (fixed, value) if parallel else (value, fixed)

            geometry = LineString((point(spans[0][0]), point(spans[-1][1])))
            vector = tuple(command for lo, hi, _ in spans for command in (
                ("m", (point(lo),)), ("l", (point(hi),)),
            ))
            refs = tuple(sorted({ref for item in members for ref in item.object_paths}))
            result.append(_describe(replace(members[0], geometry=geometry, vector=vector,
                                            object_paths=refs, pattern_members=tuple(members)), pairs))
        result.extend(item for _, _, item in segments if id(item) not in used)
    return result


def same_pattern(left, right):
    a, b = left.get("pattern_mm"), right.get("pattern_mm")
    return bool(a and b and len(a) == len(b) and all(
        abs(x - u) <= _PATTERN_TOLERANCE and abs(y - v) <= _PATTERN_TOLERANCE
        for (x, y), (u, v) in zip(a, b)
    ))


def pattern_period(properties):
    return sum(ink + gap for ink, gap in properties.get("pattern_mm", ()))


def same_visible_carrier(left, right, tolerance):
    """Compare uncertain ink endpoints without construing a phase shift as a move."""
    if left.visible is not None or right.visible is not None:
        return False
    if not (left.pattern_inferred or right.pattern_inferred) or not same_pattern(left.properties, right.properties):
        return False
    a, b = sorted(left.geometry.coords)
    c, d = sorted(right.geometry.coords)
    length = dist(a, b)
    if length == 0:
        return False
    dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    shifts = []
    for old, new in ((a, c), (b, d)):
        x, y = new[0] - old[0], new[1] - old[1]
        if abs(x * dy - y * dx) > tolerance:
            return False
        shifts.append(x * dx + y * dy)
    period = pattern_period(left.properties)
    if max(map(abs, shifts)) >= period - _PATTERN_TOLERANCE or length < 2 * period:
        return False
    if left.pattern_inferred != right.pattern_inferred:
        return True
    return abs(shifts[0] - shifts[1]) <= tolerance


def corroborate_patterns(left, right, tolerance, max_move):
    """Retain corroborated groups and strongly periodic standalone runs."""
    patterns = [item for item in right if item.properties.get("pattern_mm") and item.visible is None]
    index = STRtree([item.geometry for item in patterns])
    fragments = [item for item in right if item.kind == "line" and not item.properties.get("pattern_mm")]
    fragment_index = STRtree([item.geometry for item in fragments])
    own_fragments = [item for item in left if item.kind == "line" and not item.properties.get("pattern_mm")]
    own_index = STRtree([item.geometry for item in own_fragments])
    result = []
    for item in left:
        if not item.pattern_inferred:
            result.append(item)
            continue
        a, b = sorted(item.geometry.coords)
        along = int(abs(a[1] - b[1]) > abs(a[0] - b[0]))
        across = 1 - along
        radius = max(tolerance, max_move)
        bounds = item.geometry.bounds
        window = box(bounds[0] - radius, bounds[1] - radius, bounds[2] + radius, bounds[3] + radius)
        for position in index.query(window):
            other = patterns[position]
            if item.layer_name != other.layer_name and item.layer_name and other.layer_name:
                continue
            c, d = sorted(other.geometry.coords)
            if abs(c[across] - d[across]) > .02 or abs(a[across] - c[across]) > radius:
                continue
            overlap = min(b[along], d[along]) - max(a[along], c[along])
            nearest_end = min(abs(a[along] - c[along]), abs(b[along] - d[along]))
            if overlap < .65 * min(b[along] - a[along], d[along] - c[along]) or nearest_end > radius:
                continue
            if abs(a[across] - c[across]) <= tolerance or same_pattern(item.properties, other.properties):
                if (other.pattern_inferred and same_pattern(item.properties, other.properties)
                        and (_has_local_fragments(item, fragment_index, fragments, along, tolerance,
                                                  outside=other.geometry.bounds[along::2])
                             or _has_local_fragments(other, own_index, own_fragments, along, tolerance,
                                                     outside=item.geometry.bounds[along::2]))):
                    result.extend(item.pattern_members)
                else:
                    result.append(item)
                break
        else:
            marks = len(item.vector) // 2
            confirmed_pattern = marks >= 8 or (marks == 5 and item.properties.get("line_type") == "dash_dot")
            if confirmed_pattern and not _has_local_fragments(item, fragment_index, fragments, along, tolerance):
                result.append(item)
            else:
                result.extend(item.pattern_members)
    result.sort(key=lambda item: (item.kind, item.comparison_geometry.bounds, item.object_paths))
    return result


def _has_local_fragments(item, index, fragments, axis, tolerance, *, outside=None):
    """Keep a fragment-by-fragment comparison if the other plan shows partial ink."""
    lo, hi = item.geometry.bounds[axis::2]
    across = item.geometry.bounds[1 - axis]
    low_side, high_side = across - tolerance, across + tolerance
    window = box(low_side, lo, high_side, hi) if axis else box(lo, low_side, hi, high_side)
    mark_limit = max(max(ink for ink, _ in item.properties["pattern_mm"]) + .08, .3)
    for position in index.query(window):
        other = fragments[position]
        start, end = other.geometry.bounds[axis::2]
        side_a, side_b = other.geometry.bounds[(1 - axis)::2]
        if (other.layer_name == item.layer_name
                and 0 < end - start <= mark_limit
                and side_b - side_a <= .01
                and min(end, hi) > max(start, lo)):
            if outside is not None and (
                abs(side_a - across) > .01
                or other.properties.get("stroke_width_mm") != item.properties.get("stroke_width_mm")
                or max(min(end, outside[0]) - max(start, lo),
                       min(end, hi) - max(start, outside[1])) <= tolerance
            ):
                continue
            return True
    return False
