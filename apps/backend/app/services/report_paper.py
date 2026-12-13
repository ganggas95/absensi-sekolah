"""Report-card paper geometry shared by the PDF generator and the API.

The report-card layout uses fixed 180 mm tables. Every supported paper size and
margin preset therefore has to keep at least 180 mm of printable width; custom
sizes below that are rejected instead of overflowing the page.

Margins are symmetric on all four sides. Values intentionally differ from the
Microsoft Word presets so the existing 180 mm tables stay untouched.
"""

from dataclasses import dataclass

from reportlab.lib.units import mm

from app.models import PaperMargin, PaperSize

PAPER_PAGE_SIZES_MM: dict[PaperSize, tuple[float, float]] = {
    PaperSize.A4: (210.0, 297.0),
    PaperSize.F4: (215.0, 330.0),
}

MARGIN_PRESETS_MM: dict[PaperMargin, float] = {
    PaperMargin.NORMAL: 15.0,
    PaperMargin.NARROW: 10.0,
    PaperMargin.MODERATE: 12.5,
}

MIN_CONTENT_WIDTH_MM = 180.0
MIN_CUSTOM_WIDTH_MM = 200.0
MAX_CUSTOM_WIDTH_MM = 330.0
MIN_CUSTOM_HEIGHT_MM = 200.0
MAX_CUSTOM_HEIGHT_MM = 500.0


@dataclass(frozen=True)
class ReportPaper:
    """Resolved paper dimensions for one report-card PDF document."""

    size: PaperSize
    margin: PaperMargin
    custom_width_mm: float
    custom_height_mm: float
    page_width_mm: float
    page_height_mm: float
    margins_mm: dict[str, float]
    pagesize: tuple[float, float]
    margins: dict[str, float]

    @property
    def content_width_mm(self) -> float:
        return round(
            self.page_width_mm
            - self.margins_mm["left"]
            - self.margins_mm["right"],
            2,
        )


def _margin_label(margin: PaperMargin) -> str:
    return {
        PaperMargin.NORMAL: "Normal",
        PaperMargin.NARROW: "Narrow",
        PaperMargin.MODERATE: "Moderate",
    }[margin]


def build_report_paper(
    size: PaperSize | str,
    custom_width_mm: float,
    custom_height_mm: float,
    margin: PaperMargin | str,
) -> ReportPaper:
    """Resolve a paper configuration or raise ``ValueError`` when it cannot fit."""

    size = PaperSize(size)
    margin = PaperMargin(margin)
    custom_width_mm = float(custom_width_mm)
    custom_height_mm = float(custom_height_mm)

    if size == PaperSize.CUSTOM:
        if not MIN_CUSTOM_WIDTH_MM <= custom_width_mm <= MAX_CUSTOM_WIDTH_MM:
            raise ValueError(
                f"Lebar kertas custom harus antara {MIN_CUSTOM_WIDTH_MM:g} "
                f"dan {MAX_CUSTOM_WIDTH_MM:g} mm"
            )
        if not MIN_CUSTOM_HEIGHT_MM <= custom_height_mm <= MAX_CUSTOM_HEIGHT_MM:
            raise ValueError(
                f"Tinggi kertas custom harus antara {MIN_CUSTOM_HEIGHT_MM:g} "
                f"dan {MAX_CUSTOM_HEIGHT_MM:g} mm"
            )
        page_width_mm = custom_width_mm
        page_height_mm = custom_height_mm
    else:
        page_width_mm, page_height_mm = PAPER_PAGE_SIZES_MM[size]

    margin_mm = MARGIN_PRESETS_MM[margin]
    content_width_mm = page_width_mm - (2 * margin_mm)
    if content_width_mm + 1e-6 < MIN_CONTENT_WIDTH_MM:
        minimum_width = MIN_CONTENT_WIDTH_MM + (2 * margin_mm)
        raise ValueError(
            f"Lebar kertas minimal {minimum_width:g} mm untuk margin "
            f"{_margin_label(margin)} agar tabel rapor muat"
        )

    margins_mm = {
        "top": margin_mm,
        "right": margin_mm,
        "bottom": margin_mm,
        "left": margin_mm,
    }
    margin_points = margin_mm * mm
    return ReportPaper(
        size=size,
        margin=margin,
        custom_width_mm=custom_width_mm,
        custom_height_mm=custom_height_mm,
        page_width_mm=page_width_mm,
        page_height_mm=page_height_mm,
        margins_mm=margins_mm,
        pagesize=(page_width_mm * mm, page_height_mm * mm),
        margins={
            "leftMargin": margin_points,
            "rightMargin": margin_points,
            "topMargin": margin_points,
            "bottomMargin": margin_points,
        },
    )


DEFAULT_REPORT_PAPER = build_report_paper(
    PaperSize.A4,
    PAPER_PAGE_SIZES_MM[PaperSize.A4][0],
    PAPER_PAGE_SIZES_MM[PaperSize.A4][1],
    PaperMargin.NORMAL,
)


def paper_for_profile(profile) -> ReportPaper:
    """Read paper settings from a SchoolProfile, falling back to A4/Normal."""

    if profile is None:
        return DEFAULT_REPORT_PAPER
    try:
        return build_report_paper(
            profile.report_paper_size,
            profile.report_paper_width_mm,
            profile.report_paper_height_mm,
            profile.report_margin,
        )
    except (ValueError, TypeError):
        # Stored values are validated on write and by DB constraints; this
        # fallback keeps printing available if a row is edited out of band.
        return DEFAULT_REPORT_PAPER
