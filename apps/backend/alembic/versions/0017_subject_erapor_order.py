"""order subjects for e-Rapor report cards

The school requires report-card subjects to appear in a fixed order. Reuse the
existing ``subjects.sort_order`` column: position 1-13 for the canonical
subjects, then the remaining subjects after them. Draft report cards are
refreshed from master data; finalized cards keep their frozen snapshots.

Revision ID: 0017_subject_erapor_order
Revises: 0016_ekstrakurikuler
"""

from alembic import op
import sqlalchemy as sa

from app.services.subject_order import (
    DEFAULT_SUBJECT_SORT_ORDER,
    UNLISTED_SUBJECT_SORT_ORDER_START,
    match_erapor_subject_order,
)

revision = "0017_subject_erapor_order"
down_revision = "0016_ekstrakurikuler"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, name, sort_order FROM subjects")).fetchall()

    unlisted: list[tuple[int, str, object]] = []
    for subject_id, name, sort_order in rows:
        position = match_erapor_subject_order(name)
        if position is None:
            unlisted.append((sort_order or 0, name, subject_id))
            continue
        bind.execute(
            sa.text("UPDATE subjects SET sort_order = :sort_order WHERE id = :id"),
            {"sort_order": position, "id": subject_id},
        )

    unlisted.sort(key=lambda item: (item[0], item[1], str(item[2])))
    for position, (_, _, subject_id) in enumerate(
        unlisted, start=UNLISTED_SUBJECT_SORT_ORDER_START
    ):
        bind.execute(
            sa.text("UPDATE subjects SET sort_order = :sort_order WHERE id = :id"),
            {"sort_order": position, "id": subject_id},
        )

    op.alter_column(
        "subjects",
        "sort_order",
        existing_type=sa.Integer(),
        server_default=str(DEFAULT_SUBJECT_SORT_ORDER),
        existing_nullable=False,
    )

    # Draft cards are not final yet: let them follow the new master order.
    # FINAL cards intentionally keep their historical snapshot.
    op.execute(
        "UPDATE report_card_subjects rcs "
        "SET sort_order = s.sort_order "
        "FROM subjects s, report_cards rc "
        "WHERE rcs.subject_id = s.id "
        "AND rc.id = rcs.report_card_id "
        "AND rc.status = 'DRAFT'"
    )


def downgrade():
    # Backfilled values cannot be restored, but restore the previous default.
    op.alter_column(
        "subjects",
        "sort_order",
        existing_type=sa.Integer(),
        server_default="0",
        existing_nullable=False,
    )
