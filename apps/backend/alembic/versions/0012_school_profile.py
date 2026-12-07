"""add school profile and headmaster history

Single-tenant school identity that drives branding, card PDFs, and E-Rapor.
The migration seeds the current school name so existing installations keep a
working default before an admin edits the profile.

Revision ID: 0012_school_profile
Revises: 0011_sface_128
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0012_school_profile"
down_revision = "0011_sface_128"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "school_profiles",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("short_name", sa.String(50)),
        sa.Column("address", sa.Text()),
        sa.Column("city", sa.String(100)),
        sa.Column("npsn", sa.String(20)),
        sa.Column("vision", sa.Text()),
        sa.Column("mission", sa.Text()),
        sa.Column("logo_url", sa.String(255)),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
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
        sa.CheckConstraint("id = 1", name="ck_school_profiles_singleton"),
    )
    op.create_table(
        "school_headmasters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("nip", sa.String(30)),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date()),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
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
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_school_headmasters_dates",
        ),
    )
    op.create_index(
        "ix_school_headmasters_start_date",
        "school_headmasters",
        ["start_date"],
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_school_headmasters_current "
        "ON school_headmasters ((true)) WHERE end_date IS NULL"
    )
    op.execute(
        "INSERT INTO school_profiles (id, name, short_name, created_at, updated_at) "
        "VALUES (1, 'SMPI Bina Cendekia Aqwam', 'SMPI', now(), now()) "
        "ON CONFLICT (id) DO NOTHING"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_school_headmasters_current")
    op.drop_index("ix_school_headmasters_start_date", table_name="school_headmasters")
    op.drop_table("school_headmasters")
    op.drop_table("school_profiles")
