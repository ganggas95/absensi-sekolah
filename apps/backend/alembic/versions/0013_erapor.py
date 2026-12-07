"""add E-Rapor report cards and subject grades

One report card per student, academic year, and semester. Headmaster is
snapshotted on the card so historical prints do not change when the school
headmaster history is edited.

Revision ID: 0013_erapor
Revises: 0012_school_profile
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0013_erapor"
down_revision = "0012_school_profile"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "report_cards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "academic_year_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_years.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "semester",
            sa.Enum("GANJIL", "GENAP", name="semester"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "rombel_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rombels.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("student_name", sa.String(100), nullable=False),
        sa.Column("nisn", sa.String(20)),
        sa.Column("rombel_name", sa.String(50), nullable=False),
        sa.Column("homeroom_teacher_name", sa.String(100)),
        sa.Column("headmaster_name", sa.String(100)),
        sa.Column(
            "grading_mode",
            sa.Enum("K13", "MERDEKA", name="grading_mode"),
            nullable=False,
            server_default="K13",
        ),
        sa.Column("report_date", sa.Date()),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "FINAL", name="report_status"),
            nullable=False,
            server_default="DRAFT",
        ),
        sa.Column("homeroom_notes", sa.Text()),
        sa.Column("sick_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("permission_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("absent_days", sa.Integer(), nullable=False, server_default="0"),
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
        sa.UniqueConstraint(
            "student_id",
            "academic_year_id",
            "semester",
            name="uq_report_cards_student_year_semester",
        ),
    )
    op.create_index(
        "ix_report_cards_academic_year_id", "report_cards", ["academic_year_id"]
    )
    op.create_index("ix_report_cards_student_id", "report_cards", ["student_id"])
    op.create_index("ix_report_cards_rombel_id", "report_cards", ["rombel_id"])
    op.create_index(
        "ix_report_cards_year_semester_rombel",
        "report_cards",
        ["academic_year_id", "semester", "rombel_id"],
    )
    op.create_index("ix_report_cards_status", "report_cards", ["status"])

    op.create_table(
        "report_card_subjects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "report_card_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("report_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subject_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("subject_name", sa.String(100), nullable=False),
        sa.Column("knowledge_score", sa.Numeric(5, 2)),
        sa.Column("skills_score", sa.Numeric(5, 2)),
        sa.Column("final_score", sa.Numeric(5, 2)),
        sa.Column("predicate", sa.String(2)),
        sa.Column("description", sa.Text()),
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
            "report_card_id",
            "subject_id",
            name="uq_report_card_subjects_card_subject",
        ),
    )
    op.create_index(
        "ix_report_card_subjects_report_card_id",
        "report_card_subjects",
        ["report_card_id"],
    )
    op.create_index(
        "ix_report_card_subjects_subject_id",
        "report_card_subjects",
        ["subject_id"],
    )


def downgrade():
    op.drop_index(
        "ix_report_card_subjects_subject_id", table_name="report_card_subjects"
    )
    op.drop_index(
        "ix_report_card_subjects_report_card_id", table_name="report_card_subjects"
    )
    op.drop_table("report_card_subjects")
    for index_name in (
        "ix_report_cards_status",
        "ix_report_cards_year_semester_rombel",
        "ix_report_cards_rombel_id",
        "ix_report_cards_student_id",
        "ix_report_cards_academic_year_id",
    ):
        op.drop_index(index_name, table_name="report_cards")
    op.drop_table("report_cards")
    op.execute("DROP TYPE IF EXISTS report_status")
    op.execute("DROP TYPE IF EXISTS grading_mode")
    op.execute("DROP TYPE IF EXISTS semester")
