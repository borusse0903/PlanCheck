"""Geometry checks for observed measure labels in one preview chain."""

from collections import Counter
from dataclasses import dataclass, replace
from math import isfinite
import re
from statistics import median

_READING = re.compile(r"\s*(\d+(?:[.,]\d+)?|[.,]\d+)\s*(mm|cm|m)?\s*", re.IGNORECASE)
_UNITS = {"mm": 1, "cm": 10, "m": 1000}


@dataclass(frozen=True)
class LabelEvidence:
    original: str
    alternatives: tuple[str, ...] = ()
    center: float = 0.
    section_hint: int | None = None
    leader: float | None = None
    source_pdf_text: bool = False


@dataclass(frozen=True)
class ScaleEstimate:
    factor: float
    explicit_mm: bool
    support: int


@dataclass(frozen=True)
class MeasurementCheck:
    evidence: LabelEvidence
    status: str
    scale: ScaleEstimate | None = None
    section: int | None = None
    reading: str | None = None
    normalized_value: float | None = None


@dataclass(frozen=True)
class _Reading:
    text: str
    value: float
    rounding: float
    explicit: bool


def _readings(evidence):
    texts = (evidence.original,) if evidence.source_pdf_text else (evidence.original, *evidence.alternatives)
    for text in dict.fromkeys(texts):
        match = _READING.fullmatch(text)
        if not match:
            continue
        digits, unit = match.groups()
        number = digits.replace(",", ".")
        multiplier = _UNITS[unit.lower()] if unit else 1
        value = float(number) * multiplier
        decimals = len(number.partition(".")[2])
        if value > 0 and isfinite(value):
            yield _Reading(text, value, .5 * 10**-decimals * multiplier, bool(unit))


def _fits(length, factor, reading):
    return abs(reading.value / factor - length) <= .045 + .0015 * length + reading.rounding / factor


def _estimate(anchors, explicit):
    if len(anchors) < 3:
        return None
    ratios = [reading.value / length for length, reading in anchors]
    clusters = {}
    for trial in ratios:
        support = tuple(i for i, (length, reading) in enumerate(anchors) if _fits(length, trial, reading))
        if len(support) < 3 or len(support) * 2 <= len(anchors):
            continue
        if max(anchors[i][0] for i in support) - min(anchors[i][0] for i in support) <= .15:
            continue
        clusters[support] = median(ratios[i] for i in support)
    if not clusters:
        return None
    strongest = max(map(len, clusters))
    winners = [value for indices, value in clusters.items() if len(indices) == strongest]
    if max(winners) - min(winners) > .005 * median(winners):
        return None
    return ScaleEstimate(median(winners), explicit, strongest)


def check_measurements(stations, labels):
    """Match observed readings to sections using leave-one-label-out calibration."""
    pairs = tuple(zip(stations, stations[1:]))
    readings = [tuple(_readings(label)) for label in labels]
    # Explicit and implicit units are never mixed to calibrate a scale.
    anchors = []
    hints = Counter(label.section_hint for label in labels)
    for index, (label, alternatives) in enumerate(zip(labels, readings)):
        section = label.section_hint
        if section is None or not 0 <= section < len(pairs) or hints[section] != 1:
            continue
        values = {(r.value, r.explicit): r for r in alternatives}
        if len(values) != 1:
            continue
        reading, = values.values()
        left, right = pairs[section]
        where = label.leader if label.leader is not None else label.center
        length = right - left
        if (length > .08 and left - .06 <= where <= right + .06
                and reading.rounding / reading.value <= .025):
            anchors.append((index, length, reading))

    checks = []
    for index, (label, alternatives) in enumerate(zip(labels, readings)):
        if not alternatives:
            checks.append(MeasurementCheck(label, "unread"))
            continue
        forms = {reading.explicit for reading in alternatives}
        if len(forms) != 1:
            checks.append(MeasurementCheck(label, "ambiguous"))
            continue
        explicit, = forms
        scale = _estimate([(length, reading) for i, length, reading in anchors
                           if i != index and reading.explicit == explicit], explicit)
        if scale is None:
            checks.append(MeasurementCheck(label, "insufficient_scale"))
            continue

        source = label.leader if label.leader is not None else label.center
        candidates = []
        for section, (left, right) in enumerate(pairs):
            outside = max(0., left-source, source-right)
            if outside > (.1 if label.leader is not None else 9):
                continue
            # A value written inside its structurally identified section
            # may have been overridden. Do not silently relocate it.
            if (label.section_hint is not None and 0 <= label.section_hint < len(pairs)
                    and label.leader is None and section != label.section_hint
                    and pairs[label.section_hint][0] + .1 < source < pairs[label.section_hint][1] - .1):
                continue
            values = {}
            for reading in alternatives:
                if reading.explicit == scale.explicit_mm and _fits(right-left, scale.factor, reading):
                    values.setdefault(reading.value, reading)
            if values:
                candidates.append((outside, abs(source-(left+right)/2), section, values))

        candidates.sort(key=lambda candidate: candidate[:2])
        if not candidates:
            checks.append(MeasurementCheck(label, "inconsistent", scale))
            continue
        outside, distance, section, values = candidates[0]
        if (len(values) != 1 or len(candidates) > 1 and
                abs(candidates[1][0]-outside) <= .15 and abs(candidates[1][1]-distance) <= .20):
            checks.append(MeasurementCheck(label, "ambiguous", scale))
            continue
        reading, = values.values()
        status = "confirmed" if reading.text == label.original else "alternative"
        checks.append(MeasurementCheck(label, status, scale, section, reading.text, reading.value))

    claims = Counter(check.section for check in checks if check.section is not None)
    return tuple(
        replace(check, status="ambiguous", section=None, reading=None, normalized_value=None)
        if claims[check.section] > 1 else check for check in checks
    )


def match_displaced_pdf_labels(stations, labels):
    """Recover a crowded text row using independent, aligned decimal labels."""
    sections = tuple(zip(stations, stations[1:]))
    candidates = [tuple(_readings(item)) for item in labels]
    aligned = {}
    for i, (label, readings) in enumerate(zip(labels, candidates)):
        if len(readings) != 1 or readings[0].explicit or "." not in label.original:
            continue
        for j, (lo, hi) in enumerate(sections):
            if abs(label.center - (lo + hi) / 2) <= .25 * (hi - lo):
                aligned.setdefault(j, []).append((i, readings[0]))
    anchors = {j: entries[0] for j, entries in aligned.items() if len(entries) == 1}
    matches = {}
    for i, (label, readings) in enumerate(zip(labels, candidates)):
        if len(readings) != 1 or readings[0].explicit:
            continue
        scale = _estimate([(sections[j][1] - sections[j][0], reading)
                           for j, (ref, reading) in anchors.items() if ref != i], False)
        if scale is None:
            continue
        reading, = readings
        forms = (reading,)
        if label.original.isdecimal():
            forms += (replace(reading, value=reading.value / 100, rounding=reading.rounding / 100),)
        compatible = [
            (max(0., lo - label.center, label.center - hi), abs(label.center - (lo + hi) / 2), j)
            for j, (lo, hi) in enumerate(sections)
            if max(0., lo - label.center, label.center - hi) <= 8
            and any(_fits(hi - lo, scale.factor, form) for form in forms)
        ]
        if compatible:
            ranked = sorted(compatible)
            if len(ranked) == 1 or ranked[1][0] - ranked[0][0] > .15:
                matches[i] = ranked[0][2]
    counts = Counter(matches.values())
    return {section: i for i, section in matches.items() if counts[section] == 1}
