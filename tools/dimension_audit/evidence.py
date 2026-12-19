"""Conservative offline checks for dimension references. No GUI dependencies."""
from decimal import Decimal
from math import hypot, isfinite
from typing import NamedTuple


class Hit(NamedTuple):
    owner: str
    distance: float
    visible: bool
    confirmed: bool
    excluded: bool = False


def candidates(hits, radius, tie):
    """Retain all equally plausible owners, irrespective of object class."""
    if not all(isfinite(q) and q >= 0 for q in (radius, tie)):
        raise ValueError("Invalid distance limit")
    eligible = []
    for h in hits:
        if not isfinite(h.distance) or h.distance < 0:
            raise ValueError("Invalid distance")
        if h.visible and not h.excluded and h.distance <= radius:
            eligible.append(h)
    if not eligible:
        return "open", ()
    limit = min(h.distance for h in eligible) + tie
    near = [h for h in eligible if h.distance <= limit]
    owners = tuple(sorted({h.owner for h in near}))
    if not all(h.confirmed for h in near):
        return "open", owners
    return ("unique" if len(owners) == 1 else "choice"), owners


def projected_span(line, direction):
    """Signed orientation does not change the length of a projected span."""
    x, y, a, b = line
    u, v = direction
    norm = hypot(u, v)
    if not norm or not all(map(isfinite, (*line, u, v, norm))):
        raise ValueError("Invalid projection")
    return abs((a-x)*u + (b-y)*v)/norm


def rounding_compatible(raw, expected):
    """Test a prevalidated decimal reading, retaining displayed precision."""
    import re
    if not re.fullmatch(r'[0-9]+[.,][0-9]+', raw):
        raise ValueError("An unambiguous decimal reading is required")
    value = Decimal(raw.replace(',', '.'))
    expected = Decimal(str(expected))
    if not expected.is_finite() or expected <= 0 or value <= 0:
        raise ValueError("Positive lengths required")
    return abs(value-expected) <= Decimal(1).scaleb(value.as_tuple().exponent)/2


def countercheck(fraction, complete):
    """Positive overlap can disprove exclusion even on incomplete evidence."""
    if fraction is None:
        return "open"
    if not 0 <= fraction <= 1:
        raise ValueError("Invalid coverage")
    if fraction > .01:
        return "overlap"
    return "clear" if complete else "open"
