"""Membangun paket dokumen skripsi (DOCX, XLSX, BibTeX) dari data repo.

Markdown yang dipakai adalah subset yang disengaja: heading, paragraf, list,
tabel pipa, blok kode, gambar, dan placeholder {{...}}. Semua tabel data
dihasilkan dari research_data.py agar tidak ada duplikasi manual.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research_data as D  # noqa: E402

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]
ASSETS = BASE / "assets"
DOCX_PATH = BASE / "Skripsi_Absensi_SMPI_Bina_Cendekia_Aqwam.docx"
XLSX_PATH = BASE / "Matriks_Data_Penelitian_Absensi_SMPI_Bina_Cendekia_Aqwam.xlsx"
BIB_PATH = BASE / "referensi.bib"

CONTENT_WIDTH_CM = 14.0
NAVY = RGBColor(0x16, 0x21, 0x3B)
BLUE = RGBColor(0x31, 0x5E, 0xFB)
GREY = RGBColor(0x64, 0x74, 0x8B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_HEX = "EEF3FF"
HEADER_HEX = "16213B"
ALT_HEX = "F5F7FB"
YELLOW_HEX = "FFF2A8"


# ---------------------------------------------------------------------------
# OOXML helpers
# ---------------------------------------------------------------------------


def shade_cell(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def shade_paragraph(paragraph, hex_fill: str) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    p_pr.append(shd)


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    tr_pr.append(marker)


def set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    marker = OxmlElement("w:cantSplit")
    marker.set(qn("w:val"), "true")
    tr_pr.append(marker)


def set_cell_margins(table, top=20, start=50, bottom=20, end=50) -> None:
    tbl_pr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        element = OxmlElement(f"w:{tag}")
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    tbl_pr.append(margins)


def add_field(paragraph, instruction: str, placeholder: str | None = None) -> None:
    begin_run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin_run._r.append(begin)

    instr_run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    instr_run._r.append(instr)

    separate_run = paragraph.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    separate_run._r.append(separate)

    if placeholder:
        text_run = paragraph.add_run(placeholder)
        text_run.font.name = "Times New Roman"
        text_run.font.size = Pt(10)
        text_run.font.color.rgb = GREY
        text_run.italic = True

    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def add_page_number_footer(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Halaman ")
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.font.color.rgb = GREY
    add_field(paragraph, "PAGE")
    for run in paragraph.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(9)
        run.font.color.rgb = GREY


# ---------------------------------------------------------------------------
# Inline formatting
# ---------------------------------------------------------------------------


def add_inline(paragraph, text: str, size: float | None = None, color=None, bold_all=False):
    """Tambahkan teks dengan **bold**, *italic*, `code`, dan [[highlight]]."""
    pattern = re.compile(r"(\[\[.+?\]\]|\*\*.+?\*\*|`.+?`|\*[^*]+?\*)")
    for part in pattern.split(text):
        if not part:
            continue
        if part.startswith("[[") and part.endswith("]]"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
            run.font.highlight_color = 7  # yellow
        elif part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt((size or 12) - 1)
        elif part.startswith("*") and part.endswith("*"):
            run = paragraph.add_run(part[1:-1])
            run.italic = True
        else:
            run = paragraph.add_run(part)
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
        if bold_all:
            run.bold = True


def add_paragraph(doc, text: str, style=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    paragraph = doc.add_paragraph(style=style)
    paragraph.alignment = align
    if style is None:
        paragraph.paragraph_format.line_spacing = 1.5
        paragraph.paragraph_format.space_after = Pt(6)
    add_inline(paragraph, text.strip())
    return paragraph


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------


def configure_styles(doc: Document) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, bold, italic, align, before, after in (
        ("Heading 1", 14, True, False, WD_ALIGN_PARAGRAPH.CENTER, 0, 18),
        ("Heading 2", 12, True, False, WD_ALIGN_PARAGRAPH.LEFT, 14, 6),
        ("Heading 3", 12, True, True, WD_ALIGN_PARAGRAPH.LEFT, 10, 4),
    ):
        style = styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = italic
        style.font.color.rgb = NAVY
        style.paragraph_format.alignment = align
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.line_spacing = 1.15

    caption = styles["Caption"]
    caption.font.name = "Times New Roman"
    caption.font.size = Pt(10)
    caption.font.italic = False
    caption.font.color.rgb = NAVY
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_before = Pt(2)
    caption.paragraph_format.space_after = Pt(10)
    caption.paragraph_format.line_spacing = 1.0

    for list_style in ("List Bullet", "List Number"):
        style = styles[list_style]
        style.font.name = "Times New Roman"
        style.font.size = Pt(12)
        style.paragraph_format.line_spacing = 1.3
        style.paragraph_format.space_after = Pt(3)


def page_setup(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(4.0)
    section.left_margin = Cm(4.0)
    section.right_margin = Cm(3.0)
    section.bottom_margin = Cm(3.0)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)

    header = section.header
    paragraph = header.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Sistem Absensi Siswa SMPI Bina Cendekia Aqwam")
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.font.color.rgb = GREY
    run.italic = True


# ---------------------------------------------------------------------------
# Cover & TOC
# ---------------------------------------------------------------------------


def add_cover(doc: Document) -> None:
    logo = ROOT / "apps" / "backend" / "app" / "assets" / "logo.png"
    if logo.exists():
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run().add_picture(str(logo), width=Cm(3.0))

    for text, size, bold, space in (
        ("DOKUMEN DATA PENELITIAN DAN DRAF NASKAH SKRIPSI", 12, True, 10),
        ("SISTEM INFORMASI ABSENSI SISWA BERBASIS WEB MOBILE", 15, True, 2),
        ("DENGAN VERIFIKASI WAJAH MENGGUNAKAN YUNET DAN SFACE", 15, True, 18),
        ("Studi Kasus: SMPI Bina Cendekia Aqwam", 12, False, 30),
    ):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(space)
        run = paragraph.add_run(text)
        run.bold = bold
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.font.color.rgb = NAVY

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(6)
    run = paragraph.add_run("Disusun sebagai paket data penelitian skripsi")
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)
    run.italic = True

    doc.add_paragraph()
    identities = [
        ("Nama Mahasiswa", "Nama Mahasiswa"),
        ("NIM", "NIM"),
        ("Program Studi", "Program Studi"),
        ("Fakultas", "Fakultas"),
        ("Universitas", "Nama Universitas"),
        ("Dosen Pembimbing", "Dosen Pembimbing"),
    ]
    for label, value in identities:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Cm(1.5)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(5.6))
        add_inline(paragraph, f"{label}:\t[[{value}]]", size=11)

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(36)
    run = paragraph.add_run("2026")
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def add_toc(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run("DAFTAR ISI")
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.font.color.rgb = NAVY

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.paragraph_format.space_after = Pt(8)
    run = note.add_run("Klik kanan daftar ini di Word, lalu pilih Update Field.")
    run.italic = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.font.color.rgb = GREY

    paragraph = doc.add_paragraph()
    add_field(
        paragraph,
        'TOC \\o "1-3" \\h \\z \\u',
        "Daftar isi akan diperbarui otomatis setelah Anda memilih Update Field di Word.",
    )

    paragraph = doc.add_paragraph()
    paragraph.add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def add_table(doc: Document, headers: list[str], rows: list[list[str]], font_size=8.0, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.allow_autofit = False
    set_cell_margins(table)
    header_cells = table.rows[0].cells
    for index, header in enumerate(headers):
        cell = header_cells[index]
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(header)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(font_size)
        run.font.color.rgb = WHITE
        shade_cell(cell, HEADER_HEX)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_repeat_table_header(table.rows[0])
    set_row_cant_split(table.rows[0])

    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        set_row_cant_split(table.rows[-1])
        for col_index, value in enumerate(row):
            cell = cells[col_index]
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            for line_index, line in enumerate(str(value).split("\n")):
                if line_index:
                    paragraph.add_run().add_break()
                add_inline(paragraph, line, size=font_size)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            if row_index % 2 == 1:
                shade_cell(cell, ALT_HEX)

    if widths:
        total = sum(widths)
        for row in table.rows:
            for index, cell in enumerate(row.cells):
                cell.width = Cm(CONTENT_WIDTH_CM * widths[index] / total)
    else:
        for row in table.rows:
            for cell in row.cells:
                cell.width = Cm(CONTENT_WIDTH_CM / len(headers))

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(4)
    spacer.paragraph_format.line_spacing = 1.0
    return table


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="Caption")
    paragraph.paragraph_format.keep_with_next = True
    add_inline(paragraph, text, size=10, color=NAVY)


def add_image(doc: Document, path: Path, caption: str, width_cm=14.0) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    add_caption(doc, caption)


# ---------------------------------------------------------------------------
# Placeholder tables
# ---------------------------------------------------------------------------


def rows_features():
    status_map = {
        "Terimplementasi": "Ya",
        "Terimplementasi (web)": "Web",
        "Direncanakan": "Rencana",
        "Belum diimplementasikan": "Belum",
        "Dokumentasi internal": "Dok.",
    }
    return [
        [f[0], f[1], f[2], f[4], status_map.get(f[5], f[5])]
        for f in D.FEATURES
    ]


def rows_blackbox():
    return [[b[0], b[1], b[2], b[3], b[4]] for b in D.BLACKBOX]


def rows_books():
    return [[b[0], b[1], b[2], b[3], b[5]] for b in D.BOOKS]


def rows_titles():
    return [[t[0], t[1], t[2], t[3], t[4]] for t in D.TITLES]


def rows_stack():
    return [[s[0], s[1], s[2], s[3]] for s in D.STACK]


def rows_algorithms():
    return [[a[0], a[1], a[2], a[3], a[4], a[6]] for a in D.ALGORITHMS]


def rows_entities():
    return [[e[0], e[1], e[2], e[3]] for e in D.ENTITIES]


def rows_nfrs():
    return [[n[0], n[1], n[2], n[3], n[4]] for n in D.NFRS]


def rows_drift():
    return [[d[0], d[1], d[2], d[3]] for d in D.DRIFT]


def rows_glossary():
    return [[g[0], g[1]] for g in D.GLOSSARY]


def rows_test_counts():
    snap = D.snapshot()
    return [
        ["Fungsi tes backend (pytest)", str(snap["pytest_functions"])],
        ["Tes unit frontend (Vitest)", str(snap["frontend_unit_tests"])],
        ["Tes end-to-end (Playwright)", str(snap["playwright_tests"])],
        ["Migrasi Alembic", str(snap["migrations"])],
        ["Halaman Next.js", str(snap["pages"])],
        ["Komponen UI", str(snap["components"])],
        ["Hook frontend", str(snap["hooks"])],
        ["Berkas CSS", str(snap["css_files"])],
    ]


def rows_route_methods():
    counts: dict[str, int] = {}
    for route in D.extract_routes():
        counts[route["method"]] = counts.get(route["method"], 0) + 1
    return [[method, str(count)] for method, count in sorted(counts.items())]


def rows_routes_summary():
    counts: dict[str, int] = {}
    methods: dict[str, dict[str, int]] = {}
    for route in D.extract_routes():
        counts[route["router"]] = counts.get(route["router"], 0) + 1
        methods.setdefault(route["router"], {})
        methods[route["router"]][route["method"]] = methods[route["router"]].get(route["method"], 0) + 1
    rows = []
    for router, count in sorted(counts.items()):
        detail = ", ".join(f"{m} {n}" for m, n in sorted(methods[router].items()))
        rows.append([router, str(count), detail, "Bearer/RBAC"])
    return rows


def rows_snapshot():
    snap = D.snapshot()
    return [
        ["Commit", snap["commit"]],
        ["Branch", snap["branch"]],
        ["Berkas berubah (belum commit)", str(snap["dirty_count"])],
        ["Baris kode backend", f"{snap['backend_loc']:,}".replace(",", ".")],
        ["Baris kode frontend", f"{snap['frontend_loc']:,}".replace(",", ".")],
        ["Route API unik", str(len(D.extract_routes()))],
        ["Tabel database", str(len(D.ENTITIES))],
        ["Migrasi Alembic", str(snap["migrations"])],
        ["Fungsi tes pytest", str(snap["pytest_functions"])],
        ["Tes unit frontend", str(snap["frontend_unit_tests"])],
        ["Tes Playwright", str(snap["playwright_tests"])],
        ["Halaman / komponen / hook", f"{snap['pages']} / {snap['components']} / {snap['hooks']}"],
    ]


def add_references(doc: Document) -> None:
    for index, reference in enumerate(sorted(D.REFERENCES, key=lambda value: value.lower()), 1):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Cm(1.25)
        paragraph.paragraph_format.first_line_indent = Cm(-1.25)
        paragraph.paragraph_format.space_after = Pt(6)
        paragraph.paragraph_format.line_spacing = 1.0
        add_inline(paragraph, reference, size=11)


def add_list_from_captions(doc: Document, lines: list[str], prefix: str) -> None:
    selected: list[str] = []
    for line in lines:
        stripped = line.strip()
        if prefix == "Tabel ":
            # Caption sebenarnya diawali nomor lalu judul berhuruf kapital.
            # Kalimat rujukan seperti "Tabel 3.6 menyajikan ..." tidak ikut.
            if re.match(r"^Tabel\s+[A-Z0-9]+(?:\.[0-9]+)?\s+[A-Z]", stripped):
                selected.append(stripped)
        else:
            image = IMAGE_RE.match(stripped)
            if image and image.group(1).startswith(prefix):
                selected.append(image.group(1).strip())
    if not selected:
        add_paragraph(doc, "Belum ada entri.", align=WD_ALIGN_PARAGRAPH.LEFT)
        return
    for line in selected:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Cm(0.8)
        paragraph.paragraph_format.first_line_indent = Cm(-0.8)
        paragraph.paragraph_format.space_after = Pt(2)
        add_inline(paragraph, line, size=11)


# ---------------------------------------------------------------------------
# Markdown parser
# ---------------------------------------------------------------------------

IMAGE_RE = re.compile(r"^!\[(.+?)\]\((.+?)\)$")
HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")
TABLE_SEPARATOR_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$")


def is_table_start(lines: list[str], index: int) -> bool:
    if index + 1 >= len(lines):
        return False
    line = lines[index].strip()
    next_line = lines[index + 1].strip()
    return line.startswith("|") and TABLE_SEPARATOR_RE.match(next_line) is not None


def parse_table(lines: list[str], index: int) -> tuple[list[str], list[list[str]], int]:
    header_line = lines[index].strip().strip("|")
    headers = [cell.strip() for cell in header_line.split("|")]
    rows: list[list[str]] = []
    index += 2
    while index < len(lines):
        line = lines[index].strip()
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < len(headers):
            cells += [""] * (len(headers) - len(cells))
        rows.append(cells[: len(headers)])
        index += 1
    return headers, rows, index


def parse_markdown(doc: Document, markdown: str) -> None:
    lines = markdown.splitlines()
    all_lines = list(lines)
    index = 0
    in_code = False
    code_lines: list[str] = []
    in_references = False

    while index < len(lines):
        raw = lines[index]
        line = raw.rstrip()
        stripped = line.strip()

        if in_code:
            if stripped.startswith("```"):
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.left_indent = Cm(0.5)
                paragraph.paragraph_format.line_spacing = 1.0
                paragraph.paragraph_format.space_before = Pt(4)
                paragraph.paragraph_format.space_after = Pt(8)
                shade_paragraph(paragraph, "F1F5F9")
                for code_index, code_line in enumerate(code_lines):
                    if code_index:
                        paragraph.add_run().add_break()
                    run = paragraph.add_run(code_line)
                    run.font.name = "Consolas"
                    run.font.size = Pt(8.5)
                code_lines = []
                in_code = False
            else:
                code_lines.append(raw)
            index += 1
            continue

        if stripped.startswith("```"):
            in_code = True
            code_lines = []
            index += 1
            continue

        if not stripped:
            index += 1
            continue

        if stripped == "<!-- pagebreak -->":
            doc.add_page_break()
            index += 1
            continue

        if stripped == "<!-- toc -->":
            add_toc(doc)
            index += 1
            continue

        if stripped.startswith("{{") and stripped.endswith("}}"):
            key = stripped[2:-2].strip()
            if key == "SNAPSHOT":
                add_table(doc, ["Metrik", "Nilai"], rows_snapshot(), 9, [2.2, 4.0])
            elif key == "TEST_COUNTS":
                add_table(doc, ["Jenis data", "Jumlah"], rows_test_counts(), 9, [3.2, 1.4])
            elif key == "ROUTE_METHODS":
                add_table(doc, ["Metode", "Jumlah route"], rows_route_methods(), 9, [2.0, 2.0])
            elif key == "FEATURES":
                add_table(
                    doc,
                    ["ID", "Modul", "Fitur", "Endpoint", "Status"],
                    rows_features(),
                    7.4,
                    [0.6, 1.8, 6.2, 4.2, 1.2],
                )
            elif key == "NFRS":
                add_table(doc, ["ID", "Kategori", "Target", "Status", "Sumber"], rows_nfrs(), 8, [0.7, 1.2, 4.0, 1.2, 2.2])
            elif key == "ALGORITHMS":
                add_table(doc, ["ID", "Algoritma", "Input", "Output", "Parameter/rumus", "Risiko"], rows_algorithms(), 7.5, [0.6, 1.6, 1.1, 1.1, 4.6, 2.0])
            elif key == "STACK":
                add_table(doc, ["Lapisan", "Komponen", "Versi", "Fungsi"], rows_stack(), 8.5, [1.1, 2.5, 2.0, 3.4])
            elif key == "ENTITIES":
                add_table(doc, ["Tabel", "Kolom kunci", "Relasi/constraint", "Fungsi"], rows_entities(), 8, [1.6, 4.0, 2.0, 2.2])
            elif key == "BLACKBOX":
                add_table(doc, ["ID", "Modul", "Skenario", "Hasil yang diharapkan", "Bukti"], rows_blackbox(), 7.6, [0.7, 1.3, 3.0, 3.2, 1.8])
            elif key == "DRIFT":
                add_table(doc, ["Sumber", "Klaim", "Kondisi aktual", "Implikasi"], rows_drift(), 8, [1.6, 3.0, 4.0, 2.0])
            elif key == "TITLES":
                add_table(doc, ["No", "Judul", "Fokus/metode", "Prodi", "Catatan"], rows_titles(), 8, [0.6, 5.0, 2.0, 0.9, 2.5])
            elif key == "BOOKS":
                add_table(doc, ["No", "Referensi", "Bidang", "Alasan", "Prioritas"], rows_books(), 7.6, [0.5, 8.0, 1.0, 2.2, 0.8])
            elif key == "GLOSSARY":
                add_table(doc, ["Istilah", "Keterangan"], rows_glossary(), 9, [1.6, 5.0])
            elif key == "ROUTES_SUMMARY":
                add_table(doc, ["Router", "Jumlah", "Metode", "Akses"], rows_routes_summary(), 8, [2.2, 1.0, 3.6, 1.6])
            elif key == "REFERENCES":
                add_references(doc)
            elif key == "LIST_TABLES":
                add_list_from_captions(doc, all_lines, "Tabel ")
            elif key == "LIST_FIGURES":
                add_list_from_captions(doc, all_lines, "Gambar ")
            index += 1
            continue

        heading = HEADING_RE.match(stripped)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            paragraph = doc.add_heading(level=level)
            if level == 1:
                paragraph.paragraph_format.page_break_before = True
            add_inline(paragraph, text)
            in_references = text.upper().startswith("DAFTAR PUSTAKA")
            index += 1
            continue

        if is_table_start(lines, index):
            headers, rows, new_index = parse_table(lines, index)
            add_table(doc, headers, rows, 8.2)
            index = new_index
            continue

        image = IMAGE_RE.match(stripped)
        if image:
            caption, path = image.groups()
            asset = BASE / path
            if asset.exists():
                add_image(doc, asset, caption)
            else:
                add_paragraph(doc, f"[[Gambar tidak ditemukan: {path}]]")
            index += 1
            continue

        if stripped.startswith("> "):
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.6)
            paragraph.paragraph_format.right_indent = Cm(0.4)
            paragraph.paragraph_format.space_before = Pt(4)
            paragraph.paragraph_format.space_after = Pt(8)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            shade_paragraph(paragraph, "F8FAFC")
            add_inline(paragraph, stripped[2:].strip(), size=10.5, color=GREY)
            index += 1
            continue

        if stripped.startswith("- "):
            paragraph = doc.add_paragraph(style="List Bullet")
            add_inline(paragraph, stripped[2:].strip())
            index += 1
            continue

        numbered = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if numbered:
            # Nomor ditulis manual agar setiap daftar tidak melanjutkan
            # penomoran daftar sebelumnya (perilaku List Number di Word).
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.8)
            paragraph.paragraph_format.first_line_indent = Cm(-0.8)
            paragraph.paragraph_format.line_spacing = 1.3
            paragraph.paragraph_format.space_after = Pt(3)
            add_inline(paragraph, f"{numbered.group(1)}. {numbered.group(2).strip()}")
            index += 1
            continue

        if re.match(r"^(Tabel|Gambar)\s+[A-Z0-9]+(?:\.[0-9]+)?\s+[A-Z]", stripped):
            add_caption(doc, stripped)
            index += 1
            continue

        add_paragraph(doc, stripped)
        index += 1

    if in_code and code_lines:
        paragraph = doc.add_paragraph()
        for code_index, code_line in enumerate(code_lines):
            if code_index:
                paragraph.add_run().add_break()
            run = paragraph.add_run(code_line)
            run.font.name = "Consolas"
            run.font.size = Pt(8.5)


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------


def build_xlsx() -> None:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    wb.remove(wb.active)

    navy = "16213B"
    blue = "315EFB"
    light = "EEF3FF"
    amber = "FFF4D6"
    green = "DCFCE7"
    red = "FEE2E2"
    border = Border(*(Side(style="thin", color="D8DEEA"),) * 4)

    def sheet(name: str, headers: list[str], rows: list[list[str]], widths: list[int]):
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "A2"
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
            cell.fill = PatternFill("solid", fgColor=navy)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
        for row in rows:
            ws.append(row)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name="Calibri", size=9)
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = border
        for index, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(index)].width = width
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 30
        return ws

    # 00 Ringkasan
    ws = wb.create_sheet("00_Ringkasan")
    ws.sheet_view.showGridLines = False
    ws["A1"] = "PAKET DATA PENELITIAN SKRIPSI"
    ws["A1"].font = Font(name="Calibri", size=18, bold=True, color=navy)
    ws["A2"] = "Sistem Absensi Siswa SMPI Bina Cendekia Aqwam"
    ws["A2"].font = Font(name="Calibri", size=12, italic=True, color="64748B")
    ws["A4"] = "Snapshot"
    ws["A4"].font = Font(name="Calibri", size=11, bold=True, color=blue)
    for index, row in enumerate(rows_snapshot(), 5):
        ws.cell(row=index, column=1, value=row[0]).font = Font(name="Calibri", size=10, bold=True)
        ws.cell(row=index, column=2, value=row[1]).font = Font(name="Calibri", size=10)
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 72
    ws["A19"] = "Legenda status"
    ws["A19"].font = Font(name="Calibri", size=11, bold=True, color=blue)
    legend = [
        ("Terimplementasi", "Terbukti ada di kode/konfigurasi snapshot."),
        ("Dokumentasi internal", "Angka/klaim dari dokumen internal; belum diukur ulang."),
        ("Belum diukur", "Wajib diisi dari eksperimen; tidak boleh diisi angka rekaan."),
        ("Direncanakan", "Belum ada implementasi pada snapshot."),
    ]
    for index, (status, meaning) in enumerate(legend, 20):
        ws.cell(row=index, column=1, value=status).font = Font(name="Calibri", size=10, bold=True)
        ws.cell(row=index, column=2, value=meaning).font = Font(name="Calibri", size=10)

    # 01 Fitur
    ws = sheet(
        "01_Fitur",
        ["ID", "Modul", "Fitur", "Aktor", "Endpoint", "Status", "Bukti kode", "Bukti uji"],
        [[f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7]] for f in D.FEATURES],
        [8, 16, 60, 16, 42, 22, 42, 30],
    )
    dv = DataValidation(type="list", formula1='"Terimplementasi,Terimplementasi (web),Dokumentasi internal,Direncanakan,Belum diimplementasikan"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"F2:F{ws.max_row}")

    # 02 Algoritma
    sheet(
        "02_Algoritma",
        ["ID", "Algoritma", "Input", "Output", "Parameter/rumus", "Sumber", "Risiko"],
        [[a[0], a[1], a[2], a[3], a[4], a[5], a[6]] for a in D.ALGORITHMS],
        [8, 26, 20, 20, 60, 34, 38],
    )

    # 03 Tech stack
    sheet("03_TechStack", ["Lapisan", "Komponen", "Versi", "Fungsi"], rows_stack(), [16, 32, 32, 40])

    # 04 API
    routes = D.extract_routes()
    sheet(
        "04_API",
        ["No", "Metode", "Path", "Router", "Fungsi", "Akses", "Ringkasan", "Sumber"],
        [[str(i), r["method"], r["path"], r["router"], r["function"], r["access"], r["summary"], r["source"]] for i, r in enumerate(routes, 1)],
        [6, 9, 56, 16, 28, 10, 56, 50],
    )

    # 05 Data model
    sheet("05_DataModel", ["Tabel", "Kolom kunci", "Relasi/constraint", "Fungsi"], rows_entities(), [24, 70, 34, 34])

    # 06 Rencana uji
    ws = sheet(
        "06_RencanaUji",
        ["ID", "Modul", "Skenario", "Hasil yang diharapkan", "Bukti", "Status", "Catatan"],
        [[b[0], b[1], b[2], b[3], b[4], "Belum diukur", ""] for b in D.BLACKBOX],
        [8, 16, 56, 56, 26, 18, 30],
    )
    dv2 = DataValidation(type="list", formula1='"Lulus,Gagal,Belum diukur,Blocked"', allow_blank=True)
    ws.add_data_validation(dv2)
    dv2.add(f"F2:F{ws.max_row}")

    # 07 Dataset
    ws = wb.create_sheet("07_Dataset")
    ws.sheet_view.showGridLines = False
    ws["A1"] = "TEMPLATE DATASET WAJAH (ISI TANPA NAMA ASLI)"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color=navy)
    headers = ["participant_id", "split", "condition_light", "condition_distance", "accessory", "file_id", "consent", "notes"]
    ws.append([])
    ws.append(headers)
    for cell in ws[3]:
        cell.font = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
        cell.fill = PatternFill("solid", fgColor=navy)
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    for row in range(4, 64):
        ws.cell(row=row, column=1, value=f"P{row-3:03d}")
        ws.cell(row=row, column=2, value="enroll" if row % 4 else "test")
        ws.cell(row=row, column=7, value="ya")
    widths = [16, 12, 18, 20, 16, 18, 10, 30]
    for index, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.freeze_panes = "A4"

    # 08 Hasil
    ws = wb.create_sheet("08_Hasil")
    ws.sheet_view.showGridLines = False
    ws["A1"] = "KALKULATOR METRIK (ISI SEL KUNING)"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color=navy)
    ws["A3"] = "Confusion matrix verifikasi wajah"
    ws["A3"].font = Font(name="Calibri", size=11, bold=True, color=blue)
    labels = [("TP", "Genuine diterima"), ("FN", "Genuine ditolak"), ("FP", "Impostor diterima"), ("TN", "Impostor ditolak")]
    for index, (label, meaning) in enumerate(labels, 4):
        ws.cell(row=index, column=1, value=label).font = Font(name="Calibri", size=10, bold=True)
        ws.cell(row=index, column=2, value=meaning).font = Font(name="Calibri", size=10)
        ws.cell(row=index, column=3, value=0).fill = PatternFill("solid", fgColor=amber)
        ws.cell(row=index, column=3).font = Font(name="Calibri", size=10, bold=True)

    metrics = [
        ("Accuracy", "=IFERROR((C4+C7)/(C4+C5+C6+C7),0)"),
        ("Precision", "=IFERROR(C4/(C4+C6),0)"),
        ("Recall (TPR)", "=IFERROR(C4/(C4+C5),0)"),
        ("F1-score", "=IFERROR(2*C4/(2*C4+C5+C6),0)"),
        ("FAR", "=IFERROR(C6/(C6+C7),0)"),
        ("FRR", "=IFERROR(C5/(C5+C4),0)"),
    ]
    ws["A10"] = "Metrik"
    ws["C10"] = "Nilai"
    for cell in (ws["A10"], ws["C10"]):
        cell.font = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
        cell.fill = PatternFill("solid", fgColor=navy)
    for index, (name, formula) in enumerate(metrics, 11):
        ws.cell(row=index, column=1, value=name).font = Font(name="Calibri", size=10, bold=True)
        ws.cell(row=index, column=3, value=formula).number_format = "0.00%"
        ws.cell(row=index, column=3).font = Font(name="Calibri", size=10, bold=True)

    ws["G10"] = "SUS Calculator"
    ws["G10"].font = Font(name="Calibri", size=11, bold=True, color=blue)
    ws["G11"] = "Responden"
    ws["H11"] = "Skor SUS"
    for cell in (ws["G11"], ws["H11"]):
        cell.font = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
        cell.fill = PatternFill("solid", fgColor=navy)
    for index in range(12, 32):
        ws.cell(row=index, column=7, value=f"R{index-11:02d}")
        ws.cell(row=index, column=8, value=0).fill = PatternFill("solid", fgColor=amber)
    ws["G33"] = "Rata-rata SUS"
    ws["H33"] = "=IFERROR(AVERAGE(H12:H31),0)"
    ws["G34"] = "Kategori"
    ws["H34"] = '=IF(H33=0,"",IF(H33>=80,"Excellent",IF(H33>=68,"Good",IF(H33>=51,"OK","Poor"))))'
    ws["A36"] = "Petunjuk: isi sel kuning (C4:C7 dan H12:H31); metrik lain dihitung otomatis."
    ws["A36"].font = Font(name="Calibri", size=9, italic=True, color="64748B")
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 4
    ws.column_dimensions["E"].width = 4
    ws.column_dimensions["F"].width = 4
    ws.column_dimensions["G"].width = 18
    ws.column_dimensions["H"].width = 14

    # 09 Referensi
    sheet("09_Referensi", ["No", "Referensi", "Tipe"], [[str(i), ref, "Buku/Artikel/Regulasi/Dokumentasi"] for i, ref in enumerate(sorted(D.REFERENCES, key=lambda x: x.lower()), 1)], [6, 120, 24])

    wb.save(XLSX_PATH)
    print(f"XLSX: {XLSX_PATH}")


# ---------------------------------------------------------------------------
# BibTeX
# ---------------------------------------------------------------------------


def build_bib() -> None:
    lines: list[str] = ["% Referensi skripsi Sistem Absensi Siswa SMPI Bina Cendekia Aqwam", ""]
    for entry in D.BIB_ENTRIES + D.MISC_BIB:
        fields = []
        for key in ("author", "title", "journal", "booktitle", "editor", "year", "volume", "number", "pages", "publisher", "institution", "edition", "doi", "howpublished", "url"):
            value = entry.get(key)
            if value:
                fields.append(f"  {key} = {{{value}}}")
        lines.append(f"@{entry['type']}{{{entry['key']},")
        lines.append(",\n".join(fields))
        lines.append("}")
        lines.append("")
    BIB_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"BIB: {BIB_PATH}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_docx() -> None:
    content_dir = BASE / "content"
    parts = sorted(content_dir.glob("*.md"))
    if not parts:
        raise FileNotFoundError(f"Tidak ada berkas Markdown di {content_dir}")
    markdown = "\n\n".join(part.read_text(encoding="utf-8").strip() for part in parts) + "\n"
    (BASE / "naskah-skripsi.md").write_text(markdown, encoding="utf-8")

    doc = Document()
    page_setup(doc)
    configure_styles(doc)
    doc.core_properties.title = "Sistem Informasi Absensi Siswa Berbasis Web Mobile dengan Verifikasi Wajah"
    doc.core_properties.author = "Nama Mahasiswa"
    doc.core_properties.subject = "Dokumen data penelitian skripsi"
    doc.core_properties.keywords = "absensi, wajah, YuNet, SFace, FastAPI, Next.js, pgvector"
    add_cover(doc)
    add_toc(doc)
    parse_markdown(doc, markdown)
    add_page_number_footer(doc.sections[0])

    # Minta Word memperbarui field (TOC dan nomor halaman) saat dokumen dibuka.
    settings = doc.settings.element
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    compat = settings.find(qn("w:compat"))
    if compat is not None:
        compat.addprevious(update_fields)
    else:
        settings.append(update_fields)

    doc.save(DOCX_PATH)
    print(f"DOCX: {DOCX_PATH}")


if __name__ == "__main__":
    build_docx()
    build_xlsx()
    build_bib()
