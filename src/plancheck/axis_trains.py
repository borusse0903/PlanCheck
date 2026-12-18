"""Reassemble axis ink in sheet mm, preserving original PDF object paths."""

from collections import defaultdict
from math import dist, hypot
from statistics import median

from shapely.geometry import box

from .normalize import _clip_mask


def _context(ref, obj):
    return ref[:-1], obj.layer_name


def _heads(items, labels):
    # Complete outlines, complementary semicircles and polygonal chains.
    # Limit label queries to a fixed neighbourhood in sheet space.
    bins = defaultdict(list)
    for entry in labels:
        bins[int(entry[2] // 10), int(entry[3] // 10)].append(entry)
    chain = []
    points = []
    for ref, path, pts in items:
        if not pts:
            chain = []
            continue
        if not chain or path.style != style or dist(points[-1], pts[0]) > 0.035:
            chain, points = [], []
        style = path.style
        chain.append(ref)
        points.extend(pts)
        if len(chain) > 64:
            chain = []
            continue
        if dist(points[0], points[-1]) > 0.035:
            continue
        rim, chain = chain, []
        if len(points) < 5:
            continue
        xs, ys = zip(*points)
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        w, h = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
        if not 1 <= min(w, h) <= max(w, h) <= 9 or max(w, h) > 2.15 * min(w, h):
            continue
        if any(not 0.53 < hypot((a - x) / w, (b - y) / h) < 1.4 for a, b in points):
            continue
        # A half circle traced twice cannot form a marker. Require area.
        area = (
            abs(sum((u - x) * (t - y) - (v - y) * (s - x) for (u, v), (s, t) in zip(points, points[1:]))) / 2
        )
        if not 1.8 * w * h <= area <= 3.8 * w * h:
            continue
        nearby = (
            v
            for i in range(-1, 2)
            for j in range(-1, 2)
            for v in bins.get((int(x // 10) + i, int(y // 10) + j), ())
        )
        inside = sorted((key, text) for key, text, a, b in nearby if hypot((a - x) / w, (b - y) / h) < 0.75)
        if inside and len(inside) <= 4 and (len(inside) == 1 or all(len(s) <= 3 for _, s in inside)):
            yield (x, y), w, h, "".join(s for _, s in inside), rim + [k for k, _ in inside]


def _span(points):
    origin = points[0]
    a = max(points, key=lambda p: dist(origin, p))
    b = max(points, key=lambda p: dist(a, p))
    return a, b


def _offset(p, a, b):
    return abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / max(dist(a, b), 1e-8)


def _runs(items, rims):
    # Paint order proposes candidates. Verify the entire carrier after fitting.
    refs, points = [], []
    for ref, path, pts in items:
        valid = pts and ref not in rims and not any(s.kind == "cubic" for s in path.segments)
        if valid and len(pts) > 2:
            pairs = []
            for j, s in enumerate(path.segments):
                if s.kind == "line" and j and dist(pts[j - 1], pts[j]) > 0.001:
                    pairs.extend(pts[j - 1 : j + 1])
            pts = pairs
            valid = bool(pairs)
        if refs and (
            not valid
            or path.style != style
            or any(_offset(p, a, b) > 0.09 + 0.012 * dist(p, a) / dist(a, b) for p in pts)
        ):
            if len(points) >= 8:
                yield refs, points
            refs, points = [], []
        if not valid:
            continue
        if not refs:
            a, b = _span(pts)
            if dist(a, b) < 0.01 or any(_offset(p, a, b) > 0.09 for p in pts):
                continue
            style = path.style
        refs.append(ref)
        points.extend(pts)
        if dist(a, pts[-1]) > 2 * dist(a, b):
            b = pts[-1]
    if len(points) >= 8:
        yield refs, points


def _matches(heads, point, far):
    for center, w, h, label, refs in heads:
        d = hypot((point[0] - center[0]) / w, (point[1] - center[1]) / h)
        if (
            0.79 < d < 1.85
            and _offset(center, point, far) < 0.93 * min(w, h)
            and dist(center, far) > dist(point, far)
        ):
            yield label, refs


def trains(paths, texts, sheet):
    masks = {}
    labels = defaultdict(list)
    for ref, t in texts.items():
        s = t.text.strip()
        if s and len(s) <= 10:
            x, y, z, w = sheet.bounds(t.bounds)
            if t.clip_paths:
                if t.clip_paths not in masks:
                    warnings = []
                    mask = _clip_mask(t.clip_paths, sheet, warnings, ref)
                    masks[t.clip_paths] = None if warnings else mask
                mask = masks[t.clip_paths]
                if mask is None or not mask.covers(box(x, y, z, w)):
                    continue
            labels[_context(ref, t)].append((ref, s, (x + z) / 2, (y + w) / 2))
    layers = defaultdict(list)
    for ref, path in paths.items():
        key = _context(ref, path)
        if key not in labels or path.clip_paths:
            continue
        pts = None
        if (
            path.stroked
            and not path.style.fill_rule
            and not path.style.dash_array
            and 2 <= len(path.segments) <= 512
        ):
            pts = [sheet.apply(s.points[-1]) for s in path.segments]
        layers[key].append((ref, path, pts))
    for key, items in layers.items():
        heads = list(_heads(items, labels[key]))
        if not heads:
            continue
        rims = {r for *_, rs in heads for r in rs}
        dots = []
        for r, p, pts in items:
            if p.style.fill_rule:
                x, y, u, v = sheet.bounds(p.bounds)
                if max(u - x, v - y) <= 0.3:
                    dots.append((r, ((x + u) / 2, (y + v) / 2), p.style.fill_rgba))
        runs = []
        for refs, points in _runs(items, rims):
            a, b = _span(points)
            if dist(a, b) < 8 or max(_offset(p, a, b) for p in points) > 0.09:
                continue
            intervals = sorted(sorted((dist(a, x), dist(a, y))) for x, y in zip(points[::2], points[1::2]))
            gaps = [u - v for (_, v), (u, _) in zip(intervals, intervals[1:]) if u - v > 0.04]
            # Require a repeated pitch, allowing two gap lengths for dot-dash
            # trains. Joined and truncated end strokes need not share the pitch.
            if len(gaps) < 4 or max(gaps) > 1.5 * median(gaps) + 0.05:
                continue
            if len(refs) == len(intervals) and not any(0.001 < hi - lo < 0.1 for lo, hi in intervals):
                # Discard exporter padding at joins unless dots form part of the rhythm.
                if sum(hi - lo < 0.001 for lo, hi in intervals) < len(intervals) / 10:
                    refs = [r for r, x, y in zip(refs, points[::2], points[1::2]) if dist(x, y) > 0.001]
            runs.append((refs, points, a, b))
        claimed = {r for refs, *_ in runs for r in refs}
        needed = {refs[-1][:-1] + (refs[-1][-1] + n,) for refs, *_ in runs for n in (1, 2)}
        singles = {r: pts for r, p, pts in items if r in needed and r not in claimed and pts and len(pts)==2 and r not in rims
                   and p.segments[-1].kind=="line" and dist(*pts)>.01}
        yield from _assemble(paths, heads, dots, runs, singles)


def _offset_link(paths, refs, start, end, heads, label):
    """Two connected strokes can bridge a bend to a matching second marker."""
    tail = refs[-1]
    pair = [tail[:-1] + (tail[-1] + n,) for n in (1, 2)]
    if not all(r in paths for r in pair):
        return None
    stub, bridge = (paths[r] for r in pair)
    if dist(*stub) > dist(*bridge) or dist(*bridge) > dist(start, end) / 2:
        return None
    join, outer = sorted(bridge, key=lambda p: dist(p, start))
    elbow, tip = sorted(stub, key=lambda p: dist(p, outer))
    if dist(join, start) > .035 or dist(elbow, outer) > .035:
        return None
    if _offset(outer, start, end) > .5 * dist(*bridge) or _offset(tip, join, outer) > .5 * dist(*stub):
        return None
    matches = list(_matches(heads, tip, elbow))
    if len(matches) == 1 and matches[0][0] == label:
        return pair + matches[0][1]
    return None


def _assemble(paths, heads, dots, runs, singles):
    labels = [{s for x, y in [(a, b), (b, a)] for s, _ in _matches(heads, x, y)} for _, _, a, b in runs]
    graph = defaultdict(set)
    connections = defaultdict(list)
    # Spatial index over terminal points. Interior intersections never join.
    ends = defaultdict(list)
    for i, (refs, points, a, b) in enumerate(runs):
        near = set()
        for u, v in (a, b):
            cell = (round(u, 1), round(v, 1))
            for dx in (-0.1, 0, 0.1):
                for dy in (-0.1, 0, 0.1):
                    near.update(ends.get((round(cell[0] + dx, 1), round(cell[1] + dy, 1)), ()))
        for point in (a, b):
            ends[round(point[0], 1), round(point[1], 1)].append(i)
        for j in near:
            other, _, c, d = runs[j]
            if paths[other[0]].style != paths[refs[0]].style:
                continue
            # Keep two independently labelled runs separate unless one is
            # only a short end extension (few strokes, matching identifier).
            if labels[i] and labels[j] and (labels[i] != labels[j] or min(len(points), len(runs[j][1])) > 24):
                continue
            for x in (a, b):
                for y in (c, d):
                    # A shallow bend can continue an axis. A crossing cannot.
                    if dist(x, y) < 0.045 and _offset(c if y == d else d, a, b) < 0.5 * dist(c, d):
                        connections[i, x].append(j)
                        connections[j, y].append(i)
    for (i, x), near in connections.items():
        if len(near) == 1:
            graph[i].add(near[0])
    seen = set()
    for i in range(len(runs)):
        if i in seen:
            continue
        stack = [i]
        members = set()
        matches = []
        terminals = []
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            seen.add(n)
            refs, points, a, b = runs[n]
            stack.extend(j for j in graph[n] if n in graph[j])
            members.update(refs)
            for x, y in [(a, b), (b, a)]:
                terminals.append((x, y))
                matches.extend(_matches(heads, x, y))
        if not matches or len({s for s, _ in matches}) > 1:
            continue
        if len(matches) == 1 and len(terminals) == 2:
            for start, end in terminals:
                if list(_matches(heads, start, end)):
                    continue
                extra = _offset_link(singles, refs, start, end, heads, matches[0][0])
                if extra and all(paths[r].style == paths[refs[0]].style for r in extra[:2]):
                    members.update(extra)
        members.update(r for _, rs in matches for r in rs)
        for ref, p, color in dots:
            if color == paths[refs[0]].style.stroke_rgba and any(
                dist(p, x) < 1.02 and _offset(p, x, y) < 0.04 for x, y in terminals
            ):
                members.add(ref)
        yield tuple(sorted(members))
