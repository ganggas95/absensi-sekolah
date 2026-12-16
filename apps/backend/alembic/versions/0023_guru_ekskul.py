"""add Guru Ekskul role, schedules, attendance, and grades

Schedules and attendance are scoped to extracurricular activities instead of
subjects/rombels. Report cards keep their existing snapshot columns; the
teacher gradebook is a separate source that can be pulled into a draft card.

Revision ID: 0023_guru_ekskul
Revises: 0022_interval_length
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0023_guru_ekskul"
down_revision = "0022_interval_length"
branch_labels = None
depends_on = None


def upgrade():
    # Nilai enum hanya ditambah. Peran lama dan akun yang sudah ada tidak berubah.
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'GURU_EKSKUL'")

    attendance_status = postgresql.ENUM(
        "HADIR",
        "TERLAMBAT",
        "IZIN",
        "SAKIT",
        "ALPA",
        name="attendance_status",
        create_type=False,
    )
    semester = postgresql.ENUM(
        "GANJIL", "GENAP", name="semester", create_type=False
    )

    op.create_table(
        "extracurricular_advisors",
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "teacher_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teachers.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_extracurricular_advisors_teacher_id",
        "extracurricular_advisors",
        ["teacher_id"],
    )

    op.create_table(
        "extracurricular_participants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
            "extracurricular_id",
            "student_id",
            name="uq_extracurricular_participants_activity_student",
        ),
    )
    op.create_index(
        "ix_extracurricular_participants_extracurricular_id",
        "extracurricular_participants",
        ["extracurricular_id"],
    )
    op.create_index(
        "ix_extracurricular_participants_student_id",
        "extracurricular_participants",
        ["student_id"],
    )

    op.create_table(
        "extracurricular_schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("location", sa.String(150)),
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
        sa.CheckConstraint(
            "start_time < end_time", name="ck_extracurricular_schedules_time_order"
        ),
        sa.CheckConstraint(
            "day_of_week BETWEEN 0 AND 6",
            name="ck_extracurricular_schedules_day",
        ),
    )
    op.create_index(
        "ix_extracurricular_schedules_extracurricular_id",
        "extracurricular_schedules",
        ["extracurricular_id"],
    )

    op.create_table(
        "extracurricular_meetings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "schedule_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurricular_schedules.id", ondelete="SET NULL"),
        ),
        sa.Column("meeting_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "extracurricular_id",
            "meeting_date",
            "start_time",
            name="uq_extracurricular_meetings_activity_date_start",
        ),
    )
    op.create_index(
        "ix_extracurricular_meetings_extracurricular_id",
        "extracurricular_meetings",
        ["extracurricular_id"],
    )
    op.create_index(
        "ix_extracurricular_meetings_schedule_id",
        "extracurricular_meetings",
        ["schedule_id"],
    )
    op.create_index(
        "ix_extracurricular_meetings_meeting_date",
        "extracurricular_meetings",
        ["meeting_date"],
    )

    op.create_table(
        "extracurricular_attendances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "meeting_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurricular_meetings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", attendance_status, nullable=True),
        sa.Column("note", sa.String(255)),
        sa.Column(
            "recorded_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "meeting_id",
            "student_id",
            name="uq_extracurricular_attendances_meeting_student",
        ),
    )
    op.create_index(
        "ix_extracurricular_attendances_meeting_id",
        "extracurricular_attendances",
        ["meeting_id"],
    )
    op.create_index(
        "ix_extracurricular_attendances_student_id",
        "extracurricular_attendances",
        ["student_id"],
    )

    op.create_table(
        "extracurricular_grades",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "extracurricular_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("extracurriculars.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("semester", semester, nullable=False),
        sa.Column("score", sa.String(30)),
        sa.Column("description", sa.String(255)),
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
            "extracurricular_id",
            "student_id",
            "semester",
            name="uq_extracurricular_grades_activity_student_semester",
        ),
    )
    op.create_index(
        "ix_extracurricular_grades_extracurricular_id",
        "extracurricular_grades",
        ["extracurricular_id"],
    )
    op.create_index(
        "ix_extracurricular_grades_student_id",
        "extracurricular_grades",
        ["student_id"],
    )


def downgrade():
    op.drop_table("extracurricular_grades")
    op.drop_table("extracurricular_attendances")
    op.drop_table("extracurricular_meetings")
    op.drop_table("extracurricular_schedules")
    op.drop_table("extracurricular_participants")
    op.drop_table("extracurricular_advisors")
    # PostgreSQL tidak dapat menghapus satu nilai enum. Nilai GURU_EKSKUL
    # dibiarkan agar downgrade tidak menghapus data akun secara paksa.
