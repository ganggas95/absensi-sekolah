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


def test_interval_boundaries_round_half_up_to_whole_numbers():
    from app.services.report_cards import interval_boundaries

    assert interval_boundaries(60, 13.3) == (73, 87)
    assert interval_boundaries(60, 10.25) == (70, 81)
    assert interval_boundaries(60.25, 13.25) == (74, 87)


def test_interval_predicate_matches_the_printed_scale():
    # KKM 60 and interval 13.3 -> C 60..73, B >73..87, A >87..100.
    assert predicate_for(59.99, 60, 13.3) == "D"
    assert predicate_for(60, 60, 13.3) == "C"
    assert predicate_for(73, 60, 13.3) == "C"
    assert predicate_for(73.01, 60, 13.3) == "B"
    assert predicate_for(87, 60, 13.3) == "B"
    assert predicate_for(87.01, 60, 13.3) == "A"
    assert predicate_for(100, 60, 13.3) == "A"


def test_interval_predicate_without_interval_keeps_the_legacy_kkm_rule():
    assert predicate_for(80, 70) == "A"
    assert predicate_for(70, 70) == "B"
    assert predicate_for(60, 70) == "C"
    assert predicate_for(59.99, 70) == "D"


def test_interval_predicate_ignores_interval_without_kkm():
    assert predicate_for(90, None, 13.3) == "A"
    assert predicate_for(69.99, None, 13.3) == "D"


def test_interval_predicate_clips_unreachable_bands():
    assert predicate_for(100, 99, 5) == "C"
    assert predicate_for(98.99, 99, 5) == "D"


def test_compute_final_score_uses_interval_in_all_modes():
    assert compute_final_score(
        GradingMode.KKM, None, None, 73, 60, 13.3
    ) == (73, "C")
    assert compute_final_score(
        GradingMode.KKM, None, None, 74, 60, 13.3
    ) == (74, "B")
    assert compute_final_score(
        GradingMode.K13, 80, 90, None, 60, 13.3
    ) == (85, "B")
    assert compute_final_score(
        GradingMode.MERDEKA, None, None, 87.01, 60, 13.3
    ) == (87.01, "A")
