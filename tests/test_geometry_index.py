from itertools import permutations
from math import dist
from random import Random

from plancheck.axes import _inside_labels
from plancheck.normalize import _join_candidates


def test_label_index_matches_four_corner_rule():
    rng = Random(21)
    group = []
    for i in range(250):
        x, y = rng.uniform(-20, 20), rng.uniform(-10, 10)
        group.append((x, i, (x, y, x + 1, y + 3)))
    group.sort()
    for center in [(0, 0), (-7, 2), (25, 1)]:
        for radius in (1, 5, 15):
            full = [i for _, i, (a, b, c, d) in group
                    if all(dist((x, y), center) < .92 * radius
                           for x in (a, c) for y in (b, d))]
            assert _inside_labels(group, center, radius) == full
    assert not _inside_labels([(0, 1, (0, 0, .92, 0))], (0, 0), 1)


def test_adjacent_cells_require_unique_reciprocal_match():
    a, b = ((-2, 0), (-.01, -.01)), ((.01, .01), (2, 0))
    for ends in permutations([a, b]):
        links = _join_candidates(ends, .1, endpoints_only=True)
        assert len(links) == 2
        assert all(links[v] == k for k, v in links.items())
    for ends in permutations([a, b, ((.01, -.01), (0, 2))]):
        assert not _join_candidates(ends, .1, endpoints_only=True)
    assert not _join_candidates([a, b, b], .1, endpoints_only=True)
