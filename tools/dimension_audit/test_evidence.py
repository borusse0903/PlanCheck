import pytest
from evidence import Hit, candidates, projected_span, rounding_compatible, countercheck


@pytest.mark.parametrize('component', ['mark', 'helper', 'crossing', 'glyph'])
def test_ties_do_not_depend_on_paint_order(component):
    hits = [Hit('axis', .01, True, True), Hit(component, .02, True, True)]
    assert candidates(hits, .2, .02) == candidates(hits[::-1], .2, .02)
    assert candidates(hits, .2, .02)[0] == 'choice'


def test_unconfirmed_neighbor_prevents_release():
    assert candidates([Hit('label', 0, True, False)], 1, 0)[0] == 'open'


def test_foreign_text_and_hidden_line():
    hits = [Hit('stamp', 0, True, True, True), Hit('hidden', 0, False, True),
            Hit('row', .01, True, True), Hit('parallel', .2, True, True)]
    assert candidates(hits, .3, .01) == ('unique', ('row',))


@pytest.mark.parametrize('direction', [(3, 4), (-6, -8)])
def test_rotation(direction):
    assert projected_span((1, 2, 4, 6), direction) == 5


def test_preserve_last_place():
    assert rounding_compatible('2,30', 2.304)
    assert not rounding_compatible('2,300', 2.304)
    with pytest.raises(ValueError):
        rounding_compatible('2.30⁵', 2.305)


@pytest.mark.parametrize('fraction,complete,want', [
    (None, True, 'open'), (0, False, 'open'), (.01, True, 'clear'),
    (.011, False, 'overlap'), (.011, True, 'overlap')])
def test_countercheck(fraction, complete, want):
    assert countercheck(fraction, complete) == want
