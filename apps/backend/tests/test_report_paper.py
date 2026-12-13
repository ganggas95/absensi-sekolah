from types import SimpleNamespace

import pytest
from reportlab.lib.units import mm

from app.services.report_paper import (
    DEFAULT_REPORT_PAPER,
    MAX_CUSTOM_HEIGHT_MM,
    MAX_CUSTOM_WIDTH_MM,
    MIN_CONTENT_WIDTH_MM,
    build_report_paper,
    paper_for_profile,
)


def test_default_paper_is_a4_normal():
    paper = DEFAULT_REPORT_PAPER
    assert paper.size.value == "A4"
    assert paper.margin.value == "NORMAL"
    assert paper.page_width_mm == pytest.approx(210)
    assert paper.page_height_mm == pytest.approx(297)
    assert paper.margins_mm == {
        "top": 15,
        "right": 15,
        "bottom": 15,
        "left": 15,
    }
    assert paper.content_width_mm == pytest.approx(MIN_CONTENT_WIDTH_MM)
    assert paper.pagesize == pytest.approx((210 * mm, 297 * mm))
    assert paper.margins["leftMargin"] == pytest.approx(15 * mm)


def test_f4_narrow_geometry():
    paper = build_report_paper("F4", 215, 330, "NARROW")
    assert paper.page_width_mm == pytest.approx(215)
    assert paper.page_height_mm == pytest.approx(330)
    assert paper.margins_mm["left"] == pytest.approx(10)
    assert paper.content_width_mm == pytest.approx(195)
    assert paper.pagesize == pytest.approx((215 * mm, 330 * mm))


def test_custom_paper_geometry_and_bounds():
    paper = build_report_paper("CUSTOM", 215, 330, "MODERATE")
    assert paper.page_width_mm == pytest.approx(215)
    assert paper.page_height_mm == pytest.approx(330)
    assert paper.margins_mm["top"] == pytest.approx(12.5)
    assert paper.content_width_mm == pytest.approx(190)

    with pytest.raises(ValueError, match="Lebar kertas minimal"):
        build_report_paper("CUSTOM", 205, 330, "NORMAL")
    with pytest.raises(ValueError, match="Lebar kertas custom"):
        build_report_paper("CUSTOM", MAX_CUSTOM_WIDTH_MM + 1, 330, "NARROW")
    with pytest.raises(ValueError, match="Tinggi kertas custom"):
        build_report_paper("CUSTOM", 210, MAX_CUSTOM_HEIGHT_MM + 1, "NARROW")


def test_paper_for_profile_reads_columns_and_falls_back():
    profile = SimpleNamespace(
        report_paper_size="CUSTOM",
        report_paper_width_mm=215,
        report_paper_height_mm=330,
        report_margin="NARROW",
    )
    paper = paper_for_profile(profile)
    assert paper.size.value == "CUSTOM"
    assert paper.content_width_mm == pytest.approx(195)

    broken = SimpleNamespace(
        report_paper_size="CUSTOM",
        report_paper_width_mm=100,
        report_paper_height_mm=330,
        report_margin="NORMAL",
    )
    assert paper_for_profile(broken) is DEFAULT_REPORT_PAPER
    assert paper_for_profile(None) is DEFAULT_REPORT_PAPER
