"""Pemeriksaan paket skripsi: DOCX, XLSX, BibTeX, dan Markdown."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from openpyxl import load_workbook

BASE = Path(__file__).resolve().parents[1]
DOCX = BASE / "Skripsi_Absensi_SMPI_Bina_Cendekia_Aqwam.docx"
XLSX = BASE / "Matriks_Data_Penelitian_Absensi_SMPI_Bina_Cendekia_Aqwam.xlsx"
BIB = BASE / "referensi.bib"
MD = BASE / "naskah-skripsi.md"

problems: list[str] = []
notes: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        problems.append(message)


def main() -> int:
    require(DOCX.exists(), "DOCX tidak ditemukan")
    require(XLSX.exists(), "XLSX tidak ditemukan")
    require(BIB.exists(), "BibTeX tidak ditemukan")
    require(MD.exists(), "Markdown gabungan tidak ditemukan")
    if problems:
        for problem in problems:
            print("GAGAL:", problem)
        return 1

    doc = Document(DOCX)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(paragraphs)
    require(len(doc.tables) >= 28, f"Tabel DOCX hanya {len(doc.tables)}")
    require(len(doc.inline_shapes) >= 7, f"Gambar DOCX hanya {len(doc.inline_shapes)}")
    require("BAB I PENDAHULUAN" in full_text, "BAB I tidak ditemukan")
    require("BAB V KESIMPULAN DAN SARAN" in full_text, "BAB V tidak ditemukan")
    require("DAFTAR PUSTAKA" in full_text, "Daftar pustaka tidak ditemukan")
    require("LAMPIRAN A MATRIKS FITUR" in full_text, "Lampiran A tidak ditemukan")
    require("LAMPIRAN K PETA SUMBER DATA" in full_text, "Lampiran K tidak ditemukan")
    require("lorem" not in full_text.lower(), "Terdapat teks 'lorem'")
    require(not re.search(r"\bTODO\b", full_text), "Terdapat 'TODO'")
    require("XXX" not in full_text, "Terdapat 'XXX'")
    require(not re.search(r"[\u4e00-\u9fff]", full_text), "Terdapat karakter CJK")
    require("JWT_SECRET=" not in full_text, "Terdapat nilai JWT_SECRET")
    require("BEGIN PRIVATE KEY" not in full_text, "Terdapat private key")

    md_text = MD.read_text(encoding="utf-8")
    placeholders = sorted(set(re.findall(r"\[\[(.+?)\]\]", md_text)))
    notes.append(f"Placeholder yang masih perlu diisi: {len(placeholders)}")
    for placeholder in placeholders:
        notes.append(f"  - {placeholder}")

    tables = []
    for table in doc.tables:
        if table.rows:
            tables.append([cell.text.strip() for cell in table.rows[0].cells])
    require(len(tables) >= 28, "Tabel tidak terbaca")
    notes.append(f"DOCX: {len(paragraphs)} paragraf, {len(doc.tables)} tabel, {len(doc.inline_shapes)} gambar")

    wb = load_workbook(XLSX, data_only=False)
    expected_sheets = [
        "00_Ringkasan",
        "01_Fitur",
        "02_Algoritma",
        "03_TechStack",
        "04_API",
        "05_DataModel",
        "06_RencanaUji",
        "07_Dataset",
        "08_Hasil",
        "09_Referensi",
    ]
    require(wb.sheetnames == expected_sheets, f"Sheet XLSX tidak sesuai: {wb.sheetnames}")
    require(wb["01_Fitur"].max_row == 41, "01_Fitur harus 40 data + header")
    require(wb["04_API"].max_row == 85, "04_API harus 84 data + header")
    require(wb["06_RencanaUji"].max_row == 31, "06_RencanaUji harus 30 data + header")
    require(wb["09_Referensi"].max_row >= 70, "09_Referensi terlalu sedikit")
    require(str(wb["08_Hasil"]["C11"].value).startswith("=IFERROR"), "Rumus accuracy hilang")
    require(str(wb["08_Hasil"]["H33"].value).startswith("=IFERROR"), "Rumus SUS hilang")
    notes.append(f"XLSX: {len(wb.sheetnames)} sheet, API {wb['04_API'].max_row - 1} baris")

    bib_text = BIB.read_text(encoding="utf-8")
    entries = re.findall(r"@(\w+)\{([^,]+),", bib_text)
    keys = [key for _, key in entries]
    require(len(entries) >= 45, f"Entri BibTeX hanya {len(entries)}")
    require(len(keys) == len(set(keys)), "Ada key BibTeX duplikat")
    require(bib_text.count("{") == bib_text.count("}"), "Kurung BibTeX tidak seimbang")
    notes.append(f"BibTeX: {len(entries)} entri")

    md_text = MD.read_text(encoding="utf-8")
    captions = re.findall(
        r"^(Tabel\s+[A-Z0-9]+(?:\.[0-9]+)?)\s+([A-Z].+)$", md_text, re.M
    )
    numbers = [caption[0] for caption in captions]
    duplicates = sorted({number for number in numbers if numbers.count(number) > 1})
    require(not duplicates, f"Nomor tabel duplikat: {duplicates}")
    notes.append(f"Markdown: {len(captions)} caption tabel, {len(numbers)} unik")

    print("=== RINGKASAN ===")
    for note in notes:
        print(note)
    if problems:
        print("\n=== MASALAH ===")
        for problem in problems:
            print("GAGAL:", problem)
        return 1
    print("\nSEMUA PEMERIKSAAN STRUKTUR LULUS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
