"""session materials, daily grades, exam components and grade composition

Revision ID: 0025_grade_composition
Revises: 0024_report_rank_override
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0025_grade_composition"
down_revision = "0024_report_rank_override"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "academic_terms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "academic_year_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_years.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "semester",
            postgresql.ENUM("GANJIL", "GENAP", name="semester", create_type=False),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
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
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "academic_year_id", "semester", name="uq_academic_term_year_semester"
        ),
        sa.CheckConstraint("end_date >= start_date", name="ck_academic_terms_dates"),
    )
    op.create_index(
        "ix_academic_terms_academic_year_id", "academic_terms", ["academic_year_id"]
    )

    op.create_table(
        "assessment_schemes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "term_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_terms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("include_daily", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("daily_weight", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("include_mid", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("mid_weight", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("include_exam", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("exam_weight", sa.Integer(), nullable=False, server_default="40"),
        sa.Column(
            "include_attendance", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "attendance_weight", sa.Integer(), nullable=False, server_default="10"
        ),
        sa.Column("good_threshold", sa.Numeric(5, 2), nullable=False, server_default="85"),
        sa.Column(
            "attention_threshold", sa.Numeric(5, 2), nullable=False, server_default="75"
        ),
        sa.Column("alpha_threshold", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("late_threshold", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("truancy_threshold", sa.Integer(), nullable=False, server_default="2"),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("term_id", "version", name="uq_assessment_scheme_version"),
        sa.CheckConstraint("version > 0", name="ck_assessment_scheme_version_positive"),
        sa.CheckConstraint(
            "daily_weight BETWEEN 0 AND 100 AND mid_weight BETWEEN 0 AND 100 "
            "AND exam_weight BETWEEN 0 AND 100 AND attendance_weight BETWEEN 0 AND 100",
            name="ck_assessment_scheme_weights_range",
        ),
        sa.CheckConstraint(
            "good_threshold BETWEEN 0 AND 100 AND attention_threshold BETWEEN 0 AND 100 "
            "AND good_threshold > attention_threshold",
            name="ck_assessment_scheme_thresholds",
        ),
        sa.CheckConstraint(
            "alpha_threshold >= 0 AND late_threshold >= 0 AND truancy_threshold >= 0",
            name="ck_assessment_scheme_attendance_thresholds",
        ),
    )
    op.create_index("ix_assessment_schemes_term_id", "assessment_schemes", ["term_id"])
    op.create_index(
        "ix_assessment_schemes_is_active", "assessment_schemes", ["is_active"]
    )

    op.create_table(
        "assessment_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "term_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("academic_terms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subject_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("component", sa.String(20), nullable=False),
        sa.Column("knowledge_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("skills_score", sa.Numeric(5, 2), nullable=True),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "term_id",
            "subject_id",
            "student_id",
            "component",
            name="uq_assessment_score_term_subject_student_component",
        ),
        sa.CheckConstraint(
            "component IN ('MID_SEMESTER', 'SEMESTER')",
            name="ck_assessment_score_component",
        ),
        sa.CheckConstraint(
            "knowledge_score IS NULL OR (knowledge_score >= 0 AND knowledge_score <= 100)",
            name="ck_assessment_score_knowledge_range",
        ),
        sa.CheckConstraint(
            "skills_score IS NULL OR (skills_score >= 0 AND skills_score <= 100)",
            name="ck_assessment_score_skills_range",
        ),
    )
    for column in ("term_id", "subject_id", "student_id"):
        op.create_index(
            f"ix_assessment_scores_{column}", "assessment_scores", [column]
        )

    op.create_table(
        "session_daily_grades",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("knowledge_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("skills_score", sa.Numeric(5, 2), nullable=True),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "session_id", "student_id", name="uq_session_daily_grade_session_student"
        ),
        sa.CheckConstraint(
            "knowledge_score IS NULL OR (knowledge_score >= 0 AND knowledge_score <= 100)",
            name="ck_session_daily_grades_knowledge_range",
        ),
        sa.CheckConstraint(
            "skills_score IS NULL OR (skills_score >= 0 AND skills_score <= 100)",
            name="ck_session_daily_grades_skills_range",
        ),
    )
    op.create_index(
        "ix_session_daily_grades_session_id", "session_daily_grades", ["session_id"]
    )
    op.create_index(
        "ix_session_daily_grades_student_id", "session_daily_grades", ["student_id"]
    )

    op.add_column("attendance_sessions", sa.Column("material", sa.Text(), nullable=True))
    op.add_column(
        "attendance_sessions",
        sa.Column(
            "material_updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "attendance_sessions",
        sa.Column("material_updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "report_card_subjects",
        sa.Column(
            "assessment_scheme_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("assessment_schemes.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_report_card_subjects_assessment_scheme_id",
        "report_card_subjects",
        ["assessment_scheme_id"],
    )
    op.add_column(
        "report_card_subjects", sa.Column("grade_breakdown", sa.JSON(), nullable=True)
    )


def downgrade():
    op.drop_index(
        "ix_report_card_subjects_assessment_scheme_id",
        table_name="report_card_subjects",
    )
    op.drop_column("report_card_subjects", "grade_breakdown")
    op.drop_column("report_card_subjects", "assessment_scheme_id")
    op.drop_column("attendance_sessions", "material_updated_at")
    op.drop_column("attendance_sessions", "material_updated_by")
    op.drop_column("attendance_sessions", "material")
    op.drop_index(
        "ix_session_daily_grades_student_id", table_name="session_daily_grades"
    )
    op.drop_index(
        "ix_session_daily_grades_session_id", table_name="session_daily_grades"
    )
    op.drop_table("session_daily_grades")
    for column in ("student_id", "subject_id", "term_id"):
        op.drop_index(
            f"ix_assessment_scores_{column}", table_name="assessment_scores"
        )
    op.drop_table("assessment_scores")
    op.drop_index("ix_assessment_schemes_is_active", table_name="assessment_schemes")
    op.drop_index("ix_assessment_schemes_term_id", table_name="assessment_schemes")
    op.drop_table("assessment_schemes")
    op.drop_index("ix_academic_terms_academic_year_id", table_name="academic_terms")
    op.drop_table("academic_terms")
