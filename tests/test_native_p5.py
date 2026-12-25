from plancheck import preview_native as native
from plancheck.native_check import check
import pytest


def test_disabled_native_never_loads(monkeypatch):
    with monkeypatch.context() as m:
        m.setenv("PLANCHECK_DISABLE_NATIVE", "1")
        m.setattr(native.c, "CDLL", lambda *a, **k: pytest.fail("unexpected load"))
        native.library.cache_clear()
        assert check()["calls"] == {}
        assert native.mask(b"x") is None
    native.library.cache_clear()


@pytest.mark.parametrize("version", [48, 49])
def test_bad_version_or_missing_exports(monkeypatch, version):
    class Stub:
        def pc_revision(self):
            return version

    with monkeypatch.context() as m:
        m.delenv("PLANCHECK_DISABLE_NATIVE", raising=False)
        m.setenv("PLANCHECK_P48_PROBE", __file__)
        m.setattr(native.c, "CDLL", lambda *a, **k: Stub())
        native.library.cache_clear()
        assert native.library() is None
    native.library.cache_clear()


def test_all_diagnostic_calls():
    if native.library() is None:
        pytest.skip("optional acceleration disabled")
    results = check()["calls"]
    assert results.keys() == set(native.SYMBOLS)
    assert all(results.values())
