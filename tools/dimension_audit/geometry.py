"""Offline screening of line primitives. This module never imports PlanCheck."""

from math import hypot, dist
import re


def coverage(carrier, ink, tolerance):
    """Fraction of a finite carrier covered by the union of aligned strokes."""
    (x, y), (u, v) = carrier
    length = hypot(u-x, v-y)
    if not length or tolerance < 0:
        raise ValueError("Invalid carrier or tolerance")
    dx, dy = (u-x)/length, (v-y)/length
    spans = []
    for a, b in ink:
        if any(abs((p-x)*dy-(q-y)*dx) > tolerance for p, q in (a, b)):
            continue
        left, right = sorted((p-x)*dx+(q-y)*dy for p, q in (a, b))
        spans.append((max(0, left), min(length, right)))
    total = end = 0
    for start, stop in sorted(spans):
        total += max(0, stop-max(start, end))
        end = max(end, stop)
    return min(1., total/length)


def screen(lines, labels):
    """Return possible dimension carriers with independent station evidence.

    Each line has two endpoints, a source id, segment id, layer and width.
    Labels provide bounding corners, source id, text and layer. Inputs use
    millimetres. Thresholds delimit a screen and are not acceptance rules.
    """
    from shapely import STRtree, Point, box
    marks = [r for r in lines if .15 <= dist(r[:2], r[2:4]) <= 8]
    texts = [r for r in labels if re.search(r'\d', r[5])]
    def center(r):
        return Point((r[0]+r[2])/2, (r[1]+r[3])/2)
    mid = [center(r) for r in marks]
    words = [center(r) for r in texts]
    import numpy as np
    # Bulk coordinate access avoids repeated GEOS calls for each candidate.
    from shapely import get_coordinates
    coords = get_coordinates(mid)
    centers = get_coordinates(words)
    ticks, numbers = STRtree(mid), STRtree(words)
    for row in lines:
        x, y, a, b = row[:4]
        length = hypot(a-x, b-y)
        if length < 6:
            continue
        axis = np.array([(a-x)/length, (b-y)/length])
        normal = np.array([-axis[1], axis[0]])
        region = box(min(x,a)-5, min(y,b)-5, max(x,a)+5, max(y,b)+5)
        ids = ticks.query(region)
        if len(ids) < 2:
            continue
        delta = coords[ids] - (x,y)
        along = delta @ axis
        near = (abs(delta @ normal) <= .45) & (along >= -1) & (along <= length+1)
        if near.sum() < 2:
            continue
        stations = []
        for j in ids[near]:
            m = marks[j]
            if m[6] != row[6]:
                continue
            vector = np.array(m[2:4])-m[:2]
            if abs(vector @ normal) < .55*hypot(*vector):
                continue
            stations.append(float((coords[j]-(x,y)) @ axis))
        if not stations or max(stations)-min(stations) < length*.70:
            continue
        ids = numbers.query(region)
        delta = centers[ids]-(x,y)
        along = delta @ axis
        near = (abs(delta @ normal) <= 4) & (along >= 0) & (along <= length)
        numeric = [texts[j][4] for j in ids[near]]
        yield dict(source=row[4], segment=row[5], line=row[:4], layer=row[6],
                   stations=sorted(stations), nearby_text=numeric)
