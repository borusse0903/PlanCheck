"""Offline station evidence. No inference of units or missing labels."""
from bisect import bisect_right
from math import isfinite
import re
from statistics import median


def cluster(values, tolerance):
    """Bound the diameter so chained near neighbours cannot bridge a gap."""
    if tolerance < 0 or not isfinite(tolerance):
        raise ValueError("Invalid tolerance")
    groups = []
    for value in sorted(values):
        if not isfinite(value):
            raise ValueError("Invalid projection")
        if not groups or value - groups[-1][0] > tolerance:
            groups.append([])
        groups[-1].append(value)
    return [median(group) for group in groups]


def intervals(stations, labels, margin=.15):
    """Return one slot per interval. Ambiguous text stays unresolved.

    Labels are pairs (projected centre, raw text). Margin is the allowed
    deviation from the midpoint as a fraction of interval length.
    """
    if not 0 <= margin < .5:
        raise ValueError("Invalid margin")
    slots = [[] for _ in stations[1:]]
    for x, text in labels:
        i = bisect_right(stations, x) - 1
        if 0 <= i < len(slots) and x > stations[i]:
            slots[i].append((x, text))
    for (a, b), entries in zip(zip(stations, stations[1:]), slots):
        if not isfinite(b-a) or b <= a:
            raise ValueError("Invalid stations")
        value = None
        if len(entries) == 1:
            x, raw = entries[0]
            if abs(x-(a+b)/2) <= margin*(b-a) and re.fullmatch(
                    r'[0-9]+[.,][0-9]+', raw.strip()):
                number = float(raw.replace(',', '.'))
                if isfinite(number) and number > 0:
                    value = number
        yield b-a, value


def held_out(slots, index, spread=.005):
    """Estimate label units per drawing unit using other slots only."""
    if not 0 <= index < len(slots):
        raise IndexError(index)
    training = [(d, v) for i, (d, v) in enumerate(slots)
                if i != index and v is not None and d > 0 and v > 0]
    if len(training) < 3:
        return None
    lengths = [d for d, _ in training]
    if max(lengths) <= min(lengths)*1.01:
        return None
    ratios = [v/d for d, v in training]
    scale = median(ratios)
    if any(abs(q-scale) > spread*scale for q in ratios):
        return None
    return scale
