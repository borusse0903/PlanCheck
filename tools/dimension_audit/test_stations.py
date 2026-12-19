import pytest
from stations import cluster, intervals, held_out


def test_no_bridge():
    assert cluster([.18, 0, .09], .1) == [.045, .18]


@pytest.mark.parametrize("text", ["1.02.3", "12", "0,0", "7²", "2.3 m"])
def test_no_guess(text):
    assert list(intervals([1, 3], [(2, text)])) == [(2, None)]


def test_collision_displacement_and_outside():
    labels = [(0, "1.5"), (1, "1,5"), (3, "1.5"), (3.3, "5"), (5.9, "1.5")]
    assert list(intervals([0, 2, 4, 6], labels)) == [(2, 1.5), (2, None), (2, None)]


def test_independent_scale():
    slots = [(2, 4), (3, 6), (2, 4), (8, 999)]
    assert held_out(slots, 3) == 2
    assert held_out(slots, 0) is None
    assert held_out(slots[:3], 0) is None
    assert held_out([(2, 4)]*5, 0) is None


def test_zero_span():
    with pytest.raises(ValueError):
        list(intervals([2, 2], []))
