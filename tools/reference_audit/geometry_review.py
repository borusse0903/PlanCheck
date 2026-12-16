"""Independent geometry comparator for normalized line and cubic primitives (pt)."""
import math
import numpy as np
from scipy.spatial import cKDTree


def samples(points, step):
    points = np.asarray(points, dtype=float)
    if len(points) not in (2, 4) or step <= 0 or not np.isfinite(points).all():
        raise ValueError("invalid primitive")
    # Upper bound on derivative for curves with arbitrary control point spacing.
    bound = (len(points)-1) * np.linalg.norm(np.diff(points, axis=0), axis=1).max()
    t = np.linspace(0, 1, math.ceil(bound / step) + 1)[:, None]
    while len(points) > 1:
        points = [(1-t)*a + t*b for a,b in zip(points, points[1:])]
    return points[0]


def compare(required, selected, optional=(), tolerance=.05):
    """Rows are (unique ID, role, points). Match by role in both directions."""
    if tolerance <= 0:
        raise ValueError("positive tolerance required")
    def expand(rows):
        result = {}
        for key, role, points in rows:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = (role, samples(points, tolerance / 2))
        return result

    def uncovered(source, target):
        trees = {}
        result = {}
        for name, (role, p) in source.items():
            if role not in trees:
                others = [q for r,q in target.values() if r == role]
                trees[role] = cKDTree(np.vstack(others)) if others else None
            tree = trees[role]
            count = len(p) if tree is None else int((tree.query(p)[0] > tolerance).sum())
            if count:
                result[name] = count/len(p)
        return result
    expected = expand(required)
    actual = expand(selected)
    return dict(missing=uncovered(expected, actual),
                extra=uncovered(actual, expand([*required, *optional])))


def classify(mask, delta):
    total = np.count_nonzero(mask)
    seen = np.count_nonzero(mask & delta)
    if not total:
        return "no ink"
    if not seen:
        return "hidden"
    return "partial" if seen < .97*total else "visible"
