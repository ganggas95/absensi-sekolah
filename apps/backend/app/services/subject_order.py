"""Canonical e-Rapor subject ordering.

The school requires report-card subjects to appear in a fixed order. The order
is stored in ``subjects.sort_order`` (and snapshotted into
``report_card_subjects.sort_order``); this module owns the canonical list and
the best-effort name matching used by the one-off data migration.
"""

from __future__ import annotations

import re
import unicodedata

# New subjects are appended by default instead of jumping before position 1.
DEFAULT_SUBJECT_SORT_ORDER = 999

# Subjects outside the canonical list are placed after it, preserving their
# previous relative order.
UNLISTED_SUBJECT_SORT_ORDER_START = 100

# position -> accepted spellings (matched exactly after normalization)
ERAPOR_SUBJECT_ORDER: tuple[tuple[int, tuple[str, ...]], ...] = (
    (
        1,
        (
            "Pendidikan Agama Islam dan Budi Pekerti",
            "Pendidikan Agama Islam",
            "PAI",
            "PAIBP",
        ),
    ),
    (
        2,
        (
            "Pend. Pancasila dan Kewarganegaraan",
            "Pendidikan Pancasila dan Kewarganegaraan",
            "PPKn",
            "PKn",
            "Pendidikan Kewarganegaraan",
        ),
    ),
    (3, ("Bahasa Indonesia", "B. Indonesia", "Bindo")),
    (4, ("Matematika", "MTK")),
    (5, ("Ilmu Pengetahuan Alam", "IPA")),
    (6, ("Ilmu Pengetahuan Sosial", "IPS")),
    (7, ("Bahasa Inggris", "B. Inggris", "Bing")),
    (
        8,
        (
            "Pendidikan Jasmani dan Kesehatan",
            "Pendidikan Jasmani Olahraga dan Kesehatan",
            "PJOK",
            "Penjas",
            "Penjasorkes",
            "Olahraga",
        ),
    ),
    (9, ("Bahasa Arab", "B. Arab")),
    (
        10,
        (
            "Informatika / Design Grafis",
            "Informatika / Desain Grafis",
            "Informatika",
            "Design Grafis",
            "Desain Grafis",
            "TIK",
        ),
    ),
    (11, ("Prakarya",)),
    (12, ("Ke-NWDI-an", "Ke NWDI an", "NWDI")),
    (
        13,
        (
            "Ta'limul Muta'allim",
            "Ta’limul Muta’allim",
            "Talimul Mutaallim",
        ),
    ),
)


def normalize_subject_name(name: str) -> str:
    """Normalize a subject name for exact alias matching.

    Apostrophes are removed (so ``Ta'limul`` becomes ``talimul``), while other
    separators such as ``-``, ``.``, and ``/`` become spaces.
    """

    value = unicodedata.normalize("NFKD", name or "")
    value = value.replace("’", "").replace("‘", "").replace("'", "")
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


_ALIAS_LOOKUP: dict[str, int] = {
    normalize_subject_name(alias): position
    for position, aliases in ERAPOR_SUBJECT_ORDER
    for alias in aliases
}


def match_erapor_subject_order(name: str) -> int | None:
    """Return the canonical e-Rapor position for ``name``, if recognized."""

    return _ALIAS_LOOKUP.get(normalize_subject_name(name))


def effective_subject_sort_order(value: int | None) -> int:
    """Return a usable order value for legacy rows without an explicit order."""

    return DEFAULT_SUBJECT_SORT_ORDER if value is None else value
