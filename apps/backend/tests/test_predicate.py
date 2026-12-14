from app.models import GradingMode
from app.services.report_cards import compute_final_score, predicate_for


def test_predicate_without_kkm_uses_legacy_thresholds():
    assert predicate_for(90) == "A"
    assert predicate_for(89.99) == "B"
    assert predicate_for(80) == "B"
    assert predicate_for(79.99) == "C"
    assert predicate_for(70) == "C"
    assert predicate_for(69.99) == "D"
    assert predicate_for(None) is None


def test_predicate_uses_kkm_offsets():
    # KKM 70: A >= 80, B >= 70, C >= 60, D < 60.
    assert predicate_for(80, 70) == "A"
    assert predicate_for(79.99, 70) == "B"
    assert predicate_for(70, 70) == "B"
    assert predicate_for(69.99, 70) == "C"
    assert predicate_for(60, 70) == "C"
    assert predicate_for(59.99, 70) == "D"

    # KKM 75: A >= 85, B >= 75, C >= 65, D < 65.
    assert predicate_for(85, 75) == "A"
    assert predicate_for(84.99, 75) == "B"
    assert predicate_for(75, 75) == "B"
    assert predicate_for(65, 75) == "C"
    assert predicate_for(64.99, 75) == "D"


def test_predicate_accepts_decimal_kkm():
    assert predicate_for(89.5, 79.5) == "A"
    assert predicate_for(79.5, 79.5) == "B"
    assert predicate_for(69.5, 79.5) == "C"
    assert predicate_for(69.49, 79.5) == "D"


def test_compute_final_score_uses_kkm_for_all_modes():
    assert compute_final_score(GradingMode.K13, 85, 80, None, 70) == (82.5, "A")
    assert compute_final_score(GradingMode.MERDEKA, None, None, 75, 70) == (
        75,
        "B",
    )
    assert compute_final_score(GradingMode.KKM, None, None, 60, 70) == (60, "C")
    assert compute_final_score(GradingMode.KKM, None, None, 59, 70) == (59, "D")
    assert compute_final_score(GradingMode.KKM, None, None, 82.5, None) == (
        82.5,
        "B",
    )
