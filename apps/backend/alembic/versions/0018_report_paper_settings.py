"""add report paper settings to the school profile

The e-Rapor PDF used to prefer A4 and silently fall back to F4. The school now
configures the paper size and margin explicitly. Defaults keep A4 with the
Normal margin preset (15 mm on all sides) for existing installations.

Revision ID: 0018_report_paper_settings
Revises: 0017_subject_erapor_order
"""

from alembic import op
import sqlalchemy as sa

revision = "0018_report_paper_settings"
down_revision = "0017_subject_erapor_order"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "school_profiles",
        sa.Column(
            "report_paper_size",
            sa.String(10),
            nullable=False,
            server_default="A4",
        ),
    )
    op.add_column(
        "school_profiles",
        sa.Column(
            "report_paper_width_mm",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="210",
        ),
    )
    op.add_column(
        "school_profiles",
        sa.Column(
            "report_paper_height_mm",
            sa.Numeric(6, 2),
            nullable=False,
            server_default="297",
        ),
    )
    op.add_column(
        "school_profiles",
        sa.Column(
            "report_margin",
            sa.String(10),
            nullable=False,
            server_default="NORMAL",
        ),
    )
    op.create_check_constraint(
        "ck_school_profiles_paper_size",
        "school_profiles",
        "report_paper_size IN ('A4', 'F4', 'CUSTOM')",
    )
    op.create_check_constraint(
        "ck_school_profiles_paper_margin",
        "school_profiles",
        "report_margin IN ('NORMAL', 'NARROW', 'MODERATE')",
    )
    op.create_check_constraint(
        "ck_school_profiles_paper_width",
        "school_profiles",
        "report_paper_width_mm BETWEEN 200 AND 330",
    )
    op.create_check_constraint(
        "ck_school_profiles_paper_height",
        "school_profiles",
        "report_paper_height_mm BETWEEN 200 AND 500",
    )


def downgrade():
    op.drop_constraint(
        "ck_school_profiles_paper_height", "school_profiles", type_="check"
    )
    op.drop_constraint(
        "ck_school_profiles_paper_width", "school_profiles", type_="check"
    )
    op.drop_constraint(
        "ck_school_profiles_paper_margin", "school_profiles", type_="check"
    )
    op.drop_constraint(
        "ck_school_profiles_paper_size", "school_profiles", type_="check"
    )
    op.drop_column("school_profiles", "report_margin")
    op.drop_column("school_profiles", "report_paper_height_mm")
    op.drop_column("school_profiles", "report_paper_width_mm")
    op.drop_column("school_profiles", "report_paper_size")
