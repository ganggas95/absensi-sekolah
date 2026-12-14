"""per-academic-year E-Rapor settings

Paper size, margin, and grading mode used to be global (the current grading
mode also came from ``REPORT_GRADING_MODE``). Schools need a different
configuration for each academic year, and applying a mode must update every
DRAFT report card in that year while leaving FINAL snapshots untouched.

Existing years are seeded from the legacy school-profile paper settings and the
most common grading mode already stored on their report cards.

Revision ID: 0020_erapor_settings
Revises: 0019_predicate_from_kkm
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0020_erapor_settings"
down_revision = "0019_predicate_from_kkm"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "erapor_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "academic_year_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_years.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "report_paper_size",
            sa.String(10),
            nullable=False,
            server_default="A4",
        ),
        sa.Column(
            "report_paper_width_mm",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="210",
        ),
        sa.Column(
            "report_paper_height_mm",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="297",
        ),
        sa.Column(
            "report_margin",
            sa.String(10),
            nullable=False,
            server_default="NORMAL",
        ),
        sa.Column(
            "grading_mode",
            postgresql.ENUM(
                "K13", "MERDEKA", "KKM", name="grading_mode", create_type=False
            ),
            nullable=False,
        ),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "academic_year_id", name="uq_erapor_settings_academic_year"
        ),
        sa.CheckConstraint(
            "report_paper_size IN ('A4', 'F4', 'CUSTOM')",
            name="ck_erapor_settings_paper_size",
        ),
        sa.CheckConstraint(
            "report_margin IN ('NORMAL', 'NARROW', 'MODERATE')",
            name="ck_erapor_settings_paper_margin",
        ),
        sa.CheckConstraint(
            "report_paper_width_mm BETWEEN 200 AND 330",
            name="ck_erapor_settings_paper_width",
        ),
        sa.CheckConstraint(
            "report_paper_height_mm BETWEEN 200 AND 500",
            name="ck_erapor_settings_paper_height",
        ),
    )
    op.create_index(
        "ix_erapor_settings_academic_year_id",
        "erapor_settings",
        ["academic_year_id"],
    )

    op.execute(
        """
        INSERT INTO erapor_settings (
            id,
            academic_year_id,
            report_paper_size,
            report_paper_width_mm,
            report_paper_height_mm,
            report_margin,
            grading_mode,
            created_at,
            updated_at
        )
        SELECT
            gen_random_uuid(),
            ay.id,
            COALESCE(sp.report_paper_size, 'A4'),
            COALESCE(sp.report_paper_width_mm, 210),
            COALESCE(sp.report_paper_height_mm, 297),
            COALESCE(sp.report_margin, 'NORMAL'),
            COALESCE(
                (
                    SELECT rc.grading_mode
                    FROM report_cards rc
                    WHERE rc.academic_year_id = ay.id
                    GROUP BY rc.grading_mode
                    ORDER BY count(*) DESC, rc.grading_mode
                    LIMIT 1
                ),
                'KKM'
            ),
            now(),
            now()
        FROM academic_years ay
        LEFT JOIN school_profiles sp ON sp.id = 1
        ON CONFLICT (academic_year_id) DO NOTHING
        """
    )


def downgrade():
    op.drop_index(
        "ix_erapor_settings_academic_year_id", table_name="erapor_settings"
    )
    op.drop_table("erapor_settings")
