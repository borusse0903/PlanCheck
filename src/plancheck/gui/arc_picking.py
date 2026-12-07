"""Recognize circular arcs drawn as connected straight PDF chords."""

from math import atan2, hypot, radians

from ..normalize import _subpaths


def _circular(points):
    ax, ay = points[0]
    bx, by = points[len(points) // 2]
    cx, cy = points[-1]
    bx, by, cx, cy = bx - ax, by - ay, cx - ax, cy - ay
    cross = 2 * (bx * cy - by * cx)
    if abs(cross) < 1e-8:
        return False
    b2, c2 = bx * bx + by * by, cx * cx + cy * cy
    center_x = (cy * b2 - by * c2) / cross
    center_y = (bx * c2 - cx * b2) / cross
    radius = hypot(center_x, center_y)
    # Avoid interpreting the rounded strokes of small outlined glyphs as arcs.
    return radius >= 1.2 and all(
        abs(hypot(x - ax - center_x, y - ay - center_y) - radius) <= max(.065, .009 * radius)
        for x, y in points
    )


def _runs(pieces):
    points = []
    previous = None
    sweep = 0.
    for piece in pieces:
        if piece.kind != "line":
            if len(points) >= 6 and abs(sweep) >= radians(30) and _circular(points):
                yield points
            points, previous, sweep = [], None, 0.
            continue
        a, b = piece.points
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = hypot(dx, dy)
        if not length:
            continue
        if previous is not None:
            px, py, previous_length = previous
            turn = atan2(px * dy - py * dx, px * dx + py * dy)
            if (radians(1.5) <= abs(turn) <= radians(42)
                    and turn * sweep >= 0
                    and max(length, previous_length) <= 1.85 * min(length, previous_length)):
                points.append(b)
                sweep += turn
            else:
                if len(points) >= 6 and abs(sweep) >= radians(30) and _circular(points):
                    yield points
                points, sweep = [a, b], 0.
        else:
            points = [a, b]
        previous = dx, dy, length
    if len(points) >= 6 and abs(sweep) >= radians(30) and _circular(points):
        yield points


def chord_arcs(element, sheet):
    if (not element.stroked or element.style.fill_rule or element.style.dash_array != ()
            or element.clip_paths or len(element.segments) < 6):
        return
    for pieces in _subpaths(sheet, element, .02, False):
        for points in _runs(pieces):
            yield tuple(zip(points, points[1:]))
