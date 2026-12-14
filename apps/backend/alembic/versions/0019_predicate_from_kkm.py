"""recompute report-card predicates relative to the subject KKM

Predicates were previously fixed thresholds (A >= 90, B >= 80, C >= 70).
They are now derived from each subject's KKM: A >= KKM + 10, B >= KKM,
C >= KKM - 10, otherwise D. Cards without a KKM keep the legacy thresholds.

Only DRAFT cards are backfilled. FINAL cards are historical snapshots and must
not change after they have been printed.

Revision ID: 0019_predicate_from_kkm
Revises: 0018_report_paper_settings
"""

from alembic import op

revision = "0019_predicate_from_kkm"
down_revision = "0018_report_paper_settings"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        UPDATE report_card_subjects AS rcs
        SET predicate = CASE
            WHEN rcs.final_score IS NULL THEN NULL
            WHEN rcs.kkm IS NOT NULL AND rcs.final_score >= rcs.kkm + 10 THEN 'A'
            WHEN rcs.kkm IS NOT NULL AND rcs.final_score >= rcs.kkm THEN 'B'
            WHEN rcs.kkm IS NOT NULL AND rcs.final_score >= rcs.kkm - 10 THEN 'C'
            WHEN rcs.kkm IS NOT NULL THEN 'D'
            WHEN rcs.final_score >= 90 THEN 'A'
            WHEN rcs.final_score >= 80 THEN 'B'
            WHEN rcs.final_score >= 70 THEN 'C'
            ELSE 'D'
        END
        FROM report_cards AS rc
        WHERE rc.id = rcs.report_card_id
          AND rc.status = 'DRAFT'
        """
    )


def downgrade():
    # Restore the old fixed thresholds for editable (DRAFT) cards only.
    op.execute(
        """
        UPDATE report_card_subjects AS rcs
        SET predicate = CASE
            WHEN rcs.final_score IS NULL THEN NULL
            WHEN rcs.final_score >= 90 THEN 'A'
            WHEN rcs.final_score >= 80 THEN 'B'
            WHEN rcs.final_score >= 70 THEN 'C'
            ELSE 'D'
        END
        FROM report_cards AS rc
        WHERE rc.id = rcs.report_card_id
          AND rc.status = 'DRAFT'
        """
    )
