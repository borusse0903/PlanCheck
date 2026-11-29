"""Reassemble text in reading order from positioned PDF text objects."""

from collections import defaultdict
from dataclasses import replace
from itertools import groupby

from shapely.geometry import Polygon


def group_text(items):
    directions = defaultdict(list)
    for item in items:
        if item.kind != "text" or item.text_basis is None or item.visible is not None:
            yield item
            continue
        ux, uy, em = item.text_basis
        key = (item.layer_name, item.object_paths[0][:-1], round(ux, 3), round(uy, 3), round(em, 3))
        directions[key].append(item)

    for fragments in directions.values():
        ux, uy, em = fragments[0].text_basis

        def along(point):
            return point[0] * ux + point[1] * uy

        def across(point):
            return -point[0] * uy + point[1] * ux

        row = []
        baseline = None
        for item in sorted(fragments, key=lambda item: across(item.text_origin)):
            level = across(item.text_origin)
            if baseline is not None and level - baseline > min(.08, .04 * em):
                yield from _join_row(row, along, across, ux, uy, em)
                row = []
            if not row:
                baseline = level
            row.append(item)
        yield from _join_row(row, along, across, ux, uy, em)


def _join_row(row, along, across, ux, uy, em):
    def style(item):
        return {key: value for key, value in item.properties.items() if key != "text"}

    def merge(fragments, words):
        if len(fragments) == 1:
            return fragments[0]
        points = [point for item in fragments for point in item.quad]
        x0, x1 = min(map(along, points)), max(map(along, points))
        y0, y1 = min(map(across, points)), max(map(across, points))
        quad = tuple((x * ux - y * uy, x * uy + y * ux)
                     for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        first = fragments[0]
        refs = tuple(ref for item in fragments for ref in item.object_paths)
        return replace(first, geometry=Polygon(quad), quad=quad, object_paths=refs,
                       properties={**first.properties, "text": "".join(words).strip()})

    for _, partition in groupby(sorted(row, key=lambda item: along(item.text_origin)), key=style):
        fragments = []
        words = []
        spaces = []
        previous_end = 0
        for item in partition:
            text = item.properties["text"]
            if not text.strip():
                if fragments:
                    spaces.append(item)
                continue
            start = min(map(along, item.quad))
            gap = start - previous_end
            if fragments:
                if not -.12 * em <= gap <= .60 * em:
                    yield merge(fragments, words)
                    fragments, words = [], []
                else:
                    if spaces or words[-1][-1:].isspace() or text[:1].isspace() or gap >= .24 * em:
                        words[-1] = words[-1].rstrip() + " "
                    fragments.extend(spaces)
            fragments.append(item)
            words.append(text.lstrip() if len(words) else text)
            spaces.clear()
            previous_end = max(map(along, item.quad))
        if fragments:
            yield merge(fragments, words)
