"""backfill headmaster snapshots for finalized report cards

Finalized cards created before a headmaster was configured keep an empty
``headmaster_name``. Use the headmaster active on the report date first, then
the current open-ended headmaster. Draft cards are intentionally left empty;
their PDF uses the live fallback until finalization.

Revision ID: 0014_erapor_headmaster_backfill
Revises: 0013_erapor
"""

from alembic import op

revision = "0014_erapor_headmaster_backfill"
down_revision = "0013_erapor"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        UPDATE report_cards rc
        SET headmaster_name = COALESCE(
            (
                SELECT sh.name
                FROM school_headmasters sh
                WHERE sh.start_date <= COALESCE(rc.report_date, CURRENT_DATE)
                  AND (
                      sh.end_date IS NULL
                      OR sh.end_date >= COALESCE(rc.report_date, CURRENT_DATE)
                  )
                ORDER BY sh.start_date DESC
                LIMIT 1
            ),
            (
                SELECT sh.name
                FROM school_headmasters sh
                WHERE sh.start_date <= CURRENT_DATE
                  AND (
                      sh.end_date IS NULL
                      OR sh.end_date >= CURRENT_DATE
                  )
                ORDER BY sh.start_date DESC
                LIMIT 1
            ),
            (
                SELECT sh.name
                FROM school_headmasters sh
                WHERE sh.end_date IS NULL
                ORDER BY sh.start_date DESC
                LIMIT 1
            )
        )
        WHERE rc.headmaster_name IS NULL
          AND rc.status = 'FINAL'
        """
    )


def downgrade():
    # The backfill is derived data; previous NULLs are not recoverable
    # without destroying valid snapshots. No-op is intentional.
    pass
