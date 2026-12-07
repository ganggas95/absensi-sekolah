"""add extracurricular master data per academic year

Extracurricular activities are maintained in Master Data and scoped to an
academic year. Existing free-form report-card extracurricular rows are
backfilled into the master table so historical reports remain intact.

Revision ID: 0016_ekstrakurikuler
Revises: 0015_kkm_rapor
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0016_ekstrakurikuler"
down_revision = "0015_kkm_rapor"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "extracurriculars",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "academic_year_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_years.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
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
            "academic_year_id",
            "name",
            name="uq_extracurriculars_year_name",
        ),
    )
    op.create_index(
        "ix_extracurriculars_academic_year_id",
        "extracurriculars",
        ["academic_year_id"],
    )

    op.add_column(
        "report_card_extracurriculars",
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="SET NULL"),
        ),
    )
    op.create_index(
        "ix_report_card_extracurriculars_extracurricular_id",
        "report_card_extracurriculars",
        ["extracurricular_id"],
    )

    op.execute(
        "INSERT INTO extracurriculars "
        "(id, academic_year_id, name, sort_order, is_active, created_at, updated_at) "
        "SELECT gen_random_uuid(), rc.academic_year_id, rce.name, "
        "MIN(rce.sort_order), TRUE, now(), now() "
        "FROM report_card_extracurriculars rce "
        "JOIN report_cards rc ON rc.id = rce.report_card_id "
        "GROUP BY rc.academic_year_id, rce.name "
        "ON CONFLICT (academic_year_id, name) DO NOTHING"
    )
    op.execute(
        "UPDATE report_card_extracurriculars rce "
        "SET extracurricular_id = e.id "
        "FROM report_cards rc, extracurriculars e "
        "WHERE rc.id = rce.report_card_id "
        "AND e.academic_year_id = rc.academic_year_id "
        "AND e.name = rce.name "
        "AND rce.extracurricular_id IS NULL"
    )


def downgrade():
    op.drop_index(
        "ix_report_card_extracurriculars_extracurricular_id",
        table_name="report_card_extracurriculars",
    )
    op.drop_column("report_card_extracurriculars", "extracurricular_id")
    op.drop_index("ix_extracurriculars_academic_year_id", table_name="extracurriculars")
    op.drop_table("extracurriculars")
