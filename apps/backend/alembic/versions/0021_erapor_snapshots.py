"""snapshot report-card paper and audit E-Rapor settings changes

FINAL cards keep a snapshot of the paper size, dimensions, and margin used at
finalization so reprints do not change when the academic-year settings change.
Existing FINAL cards are backfilled from their year settings (or the legacy
school-profile paper fallback).

Settings changes are recorded in ``erapor_settings_audit`` with the actor, old
and new values, and the number of DRAFT cards that were affected.

Revision ID: 0021_erapor_snapshots
Revises: 0020_erapor_settings
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0021_erapor_snapshots"
down_revision = "0020_erapor_settings"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("report_cards", sa.Column("paper_size", sa.String(10)))
    op.add_column("report_cards", sa.Column("paper_width_mm", sa.Numeric(6, 2)))
    op.add_column("report_cards", sa.Column("paper_height_mm", sa.Numeric(6, 2)))
    op.add_column("report_cards", sa.Column("paper_margin", sa.String(10)))
    op.create_check_constraint(
        "ck_report_cards_paper_size",
        "report_cards",
        "paper_size IS NULL OR paper_size IN ('A4', 'F4', 'CUSTOM')",
    )
    op.create_check_constraint(
        "ck_report_cards_paper_margin",
        "report_cards",
        "paper_margin IS NULL OR paper_margin IN ('NORMAL', 'NARROW', 'MODERATE')",
    )
    op.create_check_constraint(
        "ck_report_cards_paper_width",
        "report_cards",
        "paper_width_mm IS NULL OR paper_width_mm BETWEEN 200 AND 330",
    )
    op.create_check_constraint(
        "ck_report_cards_paper_height",
        "report_cards",
        "paper_height_mm IS NULL OR paper_height_mm BETWEEN 200 AND 500",
    )

    op.create_table(
        "erapor_settings_audit",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "academic_year_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_years.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("actor_name", sa.String(100)),
        sa.Column(
            "action",
            sa.String(20),
            nullable=False,
            server_default="UPDATE",
        ),
        sa.Column("old_values", sa.JSON()),
        sa.Column("new_values", sa.JSON()),
        sa.Column(
            "affected_draft_cards",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_erapor_settings_audit_academic_year_id",
        "erapor_settings_audit",
        ["academic_year_id"],
    )
    op.create_index(
        "ix_erapor_settings_audit_year_created",
        "erapor_settings_audit",
        ["academic_year_id", "created_at"],
    )

    # Preserve the paper currently used by existing FINAL reports.
    op.execute(
        """
        UPDATE report_cards rc
        SET paper_size = es.report_paper_size,
            paper_width_mm = es.report_paper_width_mm,
            paper_height_mm = es.report_paper_height_mm,
            paper_margin = es.report_margin
        FROM erapor_settings es
        WHERE rc.status = 'FINAL'
          AND es.academic_year_id = rc.academic_year_id
          AND rc.paper_size IS NULL
        """
    )
    op.execute(
        """
        UPDATE report_cards rc
        SET paper_size = sp.report_paper_size,
            paper_width_mm = sp.report_paper_width_mm,
            paper_height_mm = sp.report_paper_height_mm,
            paper_margin = sp.report_margin
        FROM school_profiles sp
        WHERE rc.status = 'FINAL'
          AND sp.id = 1
          AND rc.paper_size IS NULL
        """
    )


def downgrade():
    op.drop_index(
        "ix_erapor_settings_audit_year_created",
        table_name="erapor_settings_audit",
    )
    op.drop_index(
        "ix_erapor_settings_audit_academic_year_id",
        table_name="erapor_settings_audit",
    )
    op.drop_table("erapor_settings_audit")

    op.drop_constraint(
        "ck_report_cards_paper_height", "report_cards", type_="check"
    )
    op.drop_constraint(
        "ck_report_cards_paper_width", "report_cards", type_="check"
    )
    op.drop_constraint(
        "ck_report_cards_paper_margin", "report_cards", type_="check"
    )
    op.drop_constraint("ck_report_cards_paper_size", "report_cards", type_="check")
    op.drop_column("report_cards", "paper_margin")
    op.drop_column("report_cards", "paper_height_mm")
    op.drop_column("report_cards", "paper_width_mm")
    op.drop_column("report_cards", "paper_size")
