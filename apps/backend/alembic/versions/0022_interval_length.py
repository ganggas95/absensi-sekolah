"""store the KKM grade interval length on subjects and report rows

The length is optional. Rows without it keep the previous KKM-relative
predicate rule, so no existing report card or draft is changed by this
migration.

Revision ID: 0022_interval_length
Revises: 0021_erapor_snapshots
"""

from alembic import op
import sqlalchemy as sa

revision = "0022_interval_length"
down_revision = "0021_erapor_snapshots"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "subjects",
        sa.Column("default_interval_length", sa.Numeric(5, 2)),
    )
    op.add_column(
        "report_card_subjects",
        sa.Column("interval_length", sa.Numeric(5, 2)),
    )


def downgrade():
    op.drop_column("report_card_subjects", "interval_length")
    op.drop_column("subjects", "default_interval_length")
