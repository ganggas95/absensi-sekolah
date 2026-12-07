"""add KKM report template data

Adds the data needed by the school's current two-page report card: school
letterhead, NIS/class/parent snapshots, KKM and spelled-out scores, subject
groups, extracurriculars, personality aspects, and teacher/headmaster NIPs.

Revision ID: 0015_kkm_rapor
Revises: 0014_erapor_headmaster_backfill
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0015_kkm_rapor"
down_revision = "0014_erapor_headmaster_backfill"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TYPE grading_mode ADD VALUE IF NOT EXISTS 'KKM'")

    op.add_column("school_profiles", sa.Column("foundation_name", sa.String(150)))
    op.add_column("school_profiles", sa.Column("accreditation_status", sa.String(100)))
    op.add_column("school_profiles", sa.Column("accreditation_number", sa.String(100)))
    op.add_column("school_profiles", sa.Column("website", sa.String(255)))
    op.add_column("school_profiles", sa.Column("email", sa.String(255)))
    op.add_column("school_profiles", sa.Column("phone", sa.String(50)))
    op.add_column("school_profiles", sa.Column("report_place", sa.String(150)))

    op.add_column("students", sa.Column("nis", sa.String(30)))
    op.add_column("students", sa.Column("parent_name", sa.String(150)))
    op.create_index(
        "uq_students_nis",
        "students",
        ["nis"],
        unique=True,
        postgresql_where=sa.text("nis IS NOT NULL"),
    )

    op.add_column("rombels", sa.Column("class_level", sa.String(50)))

    op.add_column(
        "subjects",
        sa.Column("category", sa.String(20), nullable=False, server_default="WAJIB"),
    )
    op.add_column(
        "subjects",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("subjects", sa.Column("default_kkm", sa.Numeric(5, 2)))
    op.create_check_constraint(
        "ck_subjects_category",
        "subjects",
        "category IN ('WAJIB', 'PILIHAN', 'MULOK')",
    )

    op.add_column("report_cards", sa.Column("nis", sa.String(30)))
    op.add_column("report_cards", sa.Column("class_level", sa.String(50)))
    op.add_column("report_cards", sa.Column("parent_name", sa.String(150)))
    op.add_column("report_cards", sa.Column("homeroom_teacher_nip", sa.String(30)))
    op.add_column("report_cards", sa.Column("headmaster_nip", sa.String(30)))
    op.add_column("report_cards", sa.Column("report_place", sa.String(150)))
    op.add_column("report_cards", sa.Column("behavior_score", sa.String(30)))
    op.add_column("report_cards", sa.Column("diligence_score", sa.String(30)))
    op.add_column("report_cards", sa.Column("neatness_score", sa.String(30)))

    op.add_column("report_card_subjects", sa.Column("kkm", sa.Numeric(5, 2)))
    op.add_column(
        "report_card_subjects",
        sa.Column("category", sa.String(20), nullable=False, server_default="WAJIB"),
    )
    op.add_column(
        "report_card_subjects",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_check_constraint(
        "ck_report_card_subjects_category",
        "report_card_subjects",
        "category IN ('WAJIB', 'PILIHAN', 'MULOK')",
    )

    op.create_table(
        "report_card_extracurriculars",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "report_card_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("report_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("score", sa.String(30)),
        sa.Column("description", sa.String(255)),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
    )
    op.create_index(
        "ix_report_card_extracurriculars_card",
        "report_card_extracurriculars",
        ["report_card_id"],
    )

    # Fill snapshot columns from current master data where possible.
    op.execute(
        "UPDATE report_cards rc SET nis = s.nis "
        "FROM students s WHERE rc.student_id = s.id AND rc.nis IS NULL"
    )
    op.execute(
        "UPDATE report_cards rc SET parent_name = s.parent_name "
        "FROM students s WHERE rc.student_id = s.id AND rc.parent_name IS NULL"
    )
    op.execute(
        "UPDATE report_card_subjects rcs "
        "SET category = s.category, sort_order = s.sort_order, "
        "kkm = COALESCE(rcs.kkm, s.default_kkm) "
        "FROM subjects s WHERE rcs.subject_id = s.id"
    )


def downgrade():
    op.drop_index(
        "ix_report_card_extracurriculars_card",
        table_name="report_card_extracurriculars",
    )
    op.drop_table("report_card_extracurriculars")

    op.drop_constraint(
        "ck_report_card_subjects_category",
        "report_card_subjects",
        type_="check",
    )
    op.drop_column("report_card_subjects", "sort_order")
    op.drop_column("report_card_subjects", "category")
    op.drop_column("report_card_subjects", "kkm")

    for column in (
        "neatness_score",
        "diligence_score",
        "behavior_score",
        "report_place",
        "headmaster_nip",
        "homeroom_teacher_nip",
        "parent_name",
        "class_level",
        "nis",
    ):
        op.drop_column("report_cards", column)

    op.drop_constraint("ck_subjects_category", "subjects", type_="check")
    op.drop_column("subjects", "default_kkm")
    op.drop_column("subjects", "sort_order")
    op.drop_column("subjects", "category")

    op.drop_column("rombels", "class_level")
    op.drop_index("uq_students_nis", table_name="students")
    op.drop_column("students", "parent_name")
    op.drop_column("students", "nis")

    for column in (
        "report_place",
        "phone",
        "email",
        "website",
        "accreditation_number",
        "accreditation_status",
        "foundation_name",
    ):
        op.drop_column("school_profiles", column)
