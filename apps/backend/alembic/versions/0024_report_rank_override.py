"""add an administrator override for the report-card class rank

Revision ID: 0024_report_rank_override
Revises: 0023_guru_ekskul
"""

from alembic import op
import sqlalchemy as sa

revision = "0024_report_rank_override"
down_revision = "0023_guru_ekskul"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "report_cards",
        sa.Column("class_rank_override", sa.String(20), nullable=True),
    )


def downgrade():
    op.drop_column("report_cards", "class_rank_override")
