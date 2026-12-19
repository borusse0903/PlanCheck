import pytest
from checkpoint import measure, compare_order, classify_probe


def test_interrupted_run(tmp_path):
    db = tmp_path / "run.db"
    jobs = [dict(position=[x, .3], tolerance=.4) for x in [.2, .2, .5]]
    calls = []

    def pick(job):
        calls.append(job)
        if len(calls) == 2:
            raise RuntimeError
        return job["position"]

    with pytest.raises(RuntimeError):
        list(measure(db, "a", jobs, pick))
    assert len(list(measure(db, "a", jobs, pick))) == 3
    assert len(calls) == 3
    list(measure(db, "b", jobs, pick))
    assert len(calls) == 5
    list(measure(db, "b", [dict(jobs[0], tolerance=.5)], pick))
    assert len(calls) == 6


def test_order_exposure():
    state = {}

    def pick(point):
        return state.setdefault("owner", point)

    assert compare_order(pick, state.clear, "a", "b") == ("a", "b", "a")


@pytest.mark.parametrize("rate,full,text,same,expected", [
    (0, True, True, True, "text"),
    (0, False, False, True, "open"),
    (.01, True, False, True, "line_clear"),
    (.02, False, False, True, "overlap"),
    (.9, True, False, False, "recheck"),
    (None, True, False, True, "open"),
])
def test_probe(rate, full, text, same, expected):
    assert classify_probe(rate, full, text, same) == expected


def test_cache_must_not_replace_a_crossing_choice():
    choices = {"crossing": ("axis", "dimension"), "arm": ("dimension",)}
    cache = {}

    def pick(position):
        return cache.setdefault(position, choices[position])

    cold, warm, replay = compare_order(pick, cache.clear, "crossing", "arm")
    assert cold == warm == replay == ("axis", "dimension")
