"""Preview measure checks use observed readings and independent geometry."""

import pytest

from plancheck.gui.dimension_values import LabelEvidence, check_measurements


def test_separate_scales_and_units_for_each_chain():
    stations = (0, 10, 30, 60, 100)
    explicit = tuple(LabelEvidence(text, center=center, section_hint=i, source_pdf_text=True)
                     for i, (text, center) in enumerate(zip(
                         ("1.000 m", "200.0 cm", "3000 mm", "400 cm"), (5, 20, 45, 80))))
    implicit = tuple(LabelEvidence(text, center=center, section_hint=i)
                     for i, (text, center) in enumerate(zip(("0,500", "1.000", "1.500", "2.000"),
                                                           (5, 20, 45, 80))))
    checks = check_measurements(stations, explicit)
    other = check_measurements(stations, implicit)
    assert all(check.status == "confirmed" and check.scale.explicit_mm for check in checks)
    assert all(check.status == "confirmed" and not check.scale.explicit_mm for check in other)
    assert checks[-1].scale.factor == 100
    assert other[-1].scale.factor == .05
    assert checks[-1].evidence.original == "400 cm"


def test_alternative_needs_independent_scale_and_is_never_invented():
    stations = (0, 10, 30, 60, 133.2)
    anchors = (LabelEvidence("1.000", center=5, section_hint=0),
               LabelEvidence("2.000", center=20, section_hint=1),
               LabelEvidence("3.000", center=45, section_hint=2))
    questionable = LabelEvidence("1.320", ("7.320",), 95, 3)
    result = check_measurements(stations, (*anchors, questionable))[-1]
    assert (result.status, result.section, result.reading) == ("alternative", 3, "7.320")
    assert result.evidence.original == "1.320"
    assert result.scale.support == 3
    assert result.scale.factor == pytest.approx(.1)

    result = check_measurements(stations, (*anchors[:2], questionable))[-1]
    assert result.status == "insufficient_scale"

    for label in (LabelEvidence("1.320", center=95, section_hint=3),
                  LabelEvidence("1.320", ("7.320",), 95, 3, source_pdf_text=True)):
        result = check_measurements(stations, (*anchors, label))[-1]
        assert result.status == "inconsistent"
        assert result.reading is None
        assert result.evidence.original == "1.320"


def test_shifted_label_uses_leader_to_disambiguate_equal_sections():
    stations = (0, 10, 30, 60, 61.15, 62.30)
    anchors = (LabelEvidence("1.000", center=5, section_hint=0),
               LabelEvidence("2.000", center=20, section_hint=1),
               LabelEvidence("3.000", center=45, section_hint=2))
    result = check_measurements(stations, (*anchors, LabelEvidence("0.115", center=61.15)))[-1]
    assert result.status == "ambiguous"
    assert result.section is None
    result = check_measurements(stations, (*anchors, LabelEvidence("0.115", center=61.15, leader=61.7)))[-1]
    assert (result.status, result.section) == ("confirmed", 4)


def test_crowded_pdf_row_uses_independent_scale_for_displaced_centimetres():
    from plancheck.gui.dimension_values import LabelEvidence, match_displaced_pdf_labels

    stations = (0., 20., 23., 37., 39., 69., 73., 123.)
    printed = (("2.00", 10), ("30", 18), ("1.40", 30), ("20", 35),
               ("3.00", 54), ("40", 67), ("5.00", 98), ("99", 44))
    labels = [LabelEvidence(text, center=center, source_pdf_text=True) for text, center in printed]
    assert match_displaced_pdf_labels(stations, labels) == {i: i for i in range(7)}
    assert match_displaced_pdf_labels(stations, labels[:4]) == {}
