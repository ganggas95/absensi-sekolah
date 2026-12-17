import enum
import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.vector import EMBEDDING_DIM, EmbeddingType
from app.db import Base
from app.services.subject_order import DEFAULT_SUBJECT_SORT_ORDER


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    GURU = "GURU"
    GURU_EKSKUL = "GURU_EKSKUL"


class AttendanceStatus(str, enum.Enum):
    HADIR = "HADIR"
    TERLAMBAT = "TERLAMBAT"
    IZIN = "IZIN"
    SAKIT = "SAKIT"
    ALPA = "ALPA"


class EventAttendanceStatus(str, enum.Enum):
    HADIR = "HADIR"
    IZIN = "IZIN"
    SAKIT = "SAKIT"
    ALPA = "ALPA"


class ScheduleEventType(str, enum.Enum):
    KBM = "KBM"
    EXAM = "EXAM"


class ExamPeriodType(str, enum.Enum):
    GANJIL = "GANJIL"
    GENAP = "GENAP"
    MID_SEMESTER = "MID_SEMESTER"


class Semester(str, enum.Enum):
    GANJIL = "GANJIL"
    GENAP = "GENAP"


class AssessmentComponent(str, enum.Enum):
    MID_SEMESTER = "MID_SEMESTER"
    SEMESTER = "SEMESTER"


class ReportStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    FINAL = "FINAL"


class GradingMode(str, enum.Enum):
    K13 = "K13"
    MERDEKA = "MERDEKA"
    KKM = "KKM"


class PaperSize(str, enum.Enum):
    A4 = "A4"
    F4 = "F4"
    CUSTOM = "CUSTOM"


class PaperMargin(str, enum.Enum):
    NORMAL = "NORMAL"
    NARROW = "NARROW"
    MODERATE = "MODERATE"


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class Teacher(Base):
    __tablename__ = "teachers"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    nip: Mapped[str | None] = mapped_column(String(30), unique=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    user: Mapped[User] = relationship()
    subjects: Mapped[list["Subject"]] = relationship(
        secondary="teacher_subjects", back_populates="teachers"
    )


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        CheckConstraint(
            "category IN ('WAJIB', 'PILIHAN', 'MULOK')",
            name="ck_subjects_category",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[str] = mapped_column(String(20), default="WAJIB")
    sort_order: Mapped[int] = mapped_column(Integer, default=DEFAULT_SUBJECT_SORT_ORDER)
    default_kkm: Mapped[float | None] = mapped_column(Numeric(5, 2))
    default_interval_length: Mapped[float | None] = mapped_column(Numeric(5, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    teachers: Mapped[list[Teacher]] = relationship(
        secondary="teacher_subjects", back_populates="subjects"
    )


class TeacherSubject(Base):
    __tablename__ = "teacher_subjects"
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), primary_key=True
    )


class AcademicYear(Base):
    __tablename__ = "academic_years"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    year_name: Mapped[str] = mapped_column(String(20), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    rombels: Mapped[list["Rombel"]] = relationship(back_populates="academic_year")
    extracurriculars: Mapped[list["Extracurricular"]] = relationship(
        back_populates="academic_year",
        cascade="all, delete-orphan",
        order_by="Extracurricular.sort_order, Extracurricular.name",
    )


class Extracurricular(Base):
    __tablename__ = "extracurriculars"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "name",
            name="uq_extracurriculars_year_name",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    academic_year: Mapped[AcademicYear] = relationship(
        back_populates="extracurriculars"
    )
    report_rows: Mapped[list["ReportCardExtracurricular"]] = relationship(
        back_populates="extracurricular"
    )


class Rombel(Base):
    __tablename__ = "rombels"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50))
    class_level: Mapped[str | None] = mapped_column(String(50))
    academic_year_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE")
    )
    homeroom_teacher_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    academic_year: Mapped[AcademicYear | None] = relationship(back_populates="rombels")
    students: Mapped[list["Student"]] = relationship(back_populates="rombel")


class ExamPeriod(Base):
    __tablename__ = "exam_periods"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id", "period_type", name="uq_exam_period_year_type"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"), index=True
    )
    period_type: Mapped[ExamPeriodType] = mapped_column(
        Enum(ExamPeriodType, name="exam_period_type")
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    academic_year: Mapped[AcademicYear] = relationship()


class Student(Base):
    __tablename__ = "students"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    nis: Mapped[str | None] = mapped_column(String(30), unique=True, index=True)
    nisn: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(100), index=True)
    gender: Mapped[str | None] = mapped_column(String(1))
    rombel_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rombels.id", ondelete="SET NULL"), index=True
    )
    parent_name: Mapped[str | None] = mapped_column(String(150))
    parent_phone: Mapped[str | None] = mapped_column(String(20))
    photo_url: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    rombel: Mapped[Rombel | None] = relationship(back_populates="students")

    @property
    def id_siswa(self) -> uuid.UUID:
        return self.id


class StudentFace(Base):
    """One enrolled face template. Only the embedding is persisted, never a photo."""

    __tablename__ = "student_faces"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "embedding_hash",
            name="uq_student_faces_student_hash",
        ),
        Index(
            "ix_student_faces_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
            postgresql_with={"m": 16, "ef_construction": 64},
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    embedding: Mapped[list[float]] = mapped_column(
        EmbeddingType(EMBEDDING_DIM), nullable=False
    )
    # sha256 of the normalized float32 embedding, used for exact de-duplication.
    embedding_hash: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(50), default="sface")
    source: Mapped[str] = mapped_column(String(20), default="ADMIN_UPLOAD")
    quality: Mapped[dict | None] = mapped_column(JSON)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class FaceAuditLog(Base):
    """Audit trail for biometric template enrollment and removal."""

    __tablename__ = "face_audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), index=True
    )
    student_name: Mapped[str | None] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    actor_name: Mapped[str | None] = mapped_column(String(100))
    detail: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )


class AttendanceConfig(Base):
    __tablename__ = "attendance_configs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    config_name: Mapped[str] = mapped_column(String(50))
    check_in_start: Mapped[time] = mapped_column(Time)
    check_in_end: Mapped[time] = mapped_column(Time)
    check_out_start: Mapped[time] = mapped_column(Time)
    check_out_end: Mapped[time] = mapped_column(Time)
    late_threshold: Mapped[time] = mapped_column(Time)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


schedule_event_rombels = Table(
    "schedule_event_rombels",
    Base.metadata,
    Column(
        "schedule_event_id",
        ForeignKey("schedule_events.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "rombel_id",
        ForeignKey("rombels.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ScheduleEvent(Base):
    __tablename__ = "schedule_events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_type: Mapped[ScheduleEventType] = mapped_column(
        Enum(ScheduleEventType, name="schedule_event_type")
    )
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE")
    )
    exam_period_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("exam_periods.id", ondelete="RESTRICT"), index=True
    )
    rombel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rombels.id", ondelete="CASCADE")
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT")
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teachers.id", ondelete="RESTRICT")
    )
    schedule_date: Mapped[date | None] = mapped_column(Date)
    day_of_week: Mapped[int | None] = mapped_column()
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    additional_rombels: Mapped[list[Rombel]] = relationship(
        secondary=schedule_event_rombels
    )

    @property
    def rombel_ids(self) -> list[uuid.UUID]:
        return [self.rombel_id, *(rombel.id for rombel in self.additional_rombels)]


class ScheduleBreak(Base):
    __tablename__ = "schedule_breaks"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    day_of_weeks: Mapped[list[int]] = mapped_column(JSON)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class AttendanceSession(Base):
    """A KBM attendance session opened by a teacher for one schedule on one date.

    The session is persisted so that reopening the page restores the same
    attendance scope, and so that two different schedules teaching the same
    rombel on the same day never share attendance records.
    """

    __tablename__ = "attendance_sessions"
    __table_args__ = (
        UniqueConstraint(
            "schedule_event_id",
            "session_date",
            name="uq_attendance_session_schedule_date",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    schedule_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("schedule_events.id", ondelete="CASCADE"), index=True
    )
    session_date: Mapped[date] = mapped_column(Date, index=True)
    opened_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    closed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    material: Mapped[str | None] = mapped_column(Text)
    material_updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    material_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    schedule: Mapped[ScheduleEvent] = relationship()

    @property
    def is_open(self) -> bool:
        return self.closed_at is None


class SessionDailyGrade(Base):
    """Optional knowledge/skill grades recorded while a KBM session is open."""

    __tablename__ = "session_daily_grades"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "student_id", name="uq_session_daily_grade_session_student"
        ),
        CheckConstraint(
            "knowledge_score IS NULL OR (knowledge_score >= 0 AND knowledge_score <= 100)",
            name="ck_session_daily_grades_knowledge_range",
        ),
        CheckConstraint(
            "skills_score IS NULL OR (skills_score >= 0 AND skills_score <= 100)",
            name="ck_session_daily_grades_skills_range",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    knowledge_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    skills_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class DailyAttendance(Base):
    __tablename__ = "daily_attendances"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "schedule_event_id",
            "date",
            name="uq_daily_student_schedule_date",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    # NULL only for legacy rows recorded before attendance was session-scoped.
    schedule_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("schedule_events.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date, index=True)
    check_in_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, name="attendance_status")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    # NULL for legacy/manual rows; "FACE" when recorded by face verification.
    recording_source: Mapped[str | None] = mapped_column(String(10))
    face_similarity: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class TeacherAttendance(Base):
    __tablename__ = "teacher_attendances"
    __table_args__ = (
        UniqueConstraint("teacher_id", "date", name="uq_teacher_attendance_date"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date, index=True)
    check_in_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, name="attendance_status")
    )
    check_in_ip: Mapped[str | None] = mapped_column(String(45))
    check_out_ip: Mapped[str | None] = mapped_column(String(45))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    teacher: Mapped[Teacher] = relationship()


class EventAttendance(Base):
    __tablename__ = "event_attendances"
    __table_args__ = (
        UniqueConstraint(
            "schedule_event_id",
            "student_id",
            name="uq_event_attendance_student_schedule",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    schedule_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("schedule_events.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[EventAttendanceStatus] = mapped_column(
        Enum(EventAttendanceStatus, name="event_attendance_status")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class SchoolProfile(Base):
    """Single-tenant school identity used by branding, cards, and report cards."""

    __tablename__ = "school_profiles"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_school_profiles_singleton"),
        CheckConstraint(
            "report_paper_size IN ('A4', 'F4', 'CUSTOM')",
            name="ck_school_profiles_paper_size",
        ),
        CheckConstraint(
            "report_margin IN ('NORMAL', 'NARROW', 'MODERATE')",
            name="ck_school_profiles_paper_margin",
        ),
        CheckConstraint(
            "report_paper_width_mm BETWEEN 200 AND 330",
            name="ck_school_profiles_paper_width",
        ),
        CheckConstraint(
            "report_paper_height_mm BETWEEN 200 AND 500",
            name="ck_school_profiles_paper_height",
        ),
    )
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    name: Mapped[str] = mapped_column(String(150))
    short_name: Mapped[str | None] = mapped_column(String(50))
    foundation_name: Mapped[str | None] = mapped_column(String(150))
    accreditation_status: Mapped[str | None] = mapped_column(String(100))
    accreditation_number: Mapped[str | None] = mapped_column(String(100))
    website: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    report_place: Mapped[str | None] = mapped_column(String(150))
    report_paper_size: Mapped[str] = mapped_column(
        String(10), default=PaperSize.A4.value, server_default=PaperSize.A4.value
    )
    report_paper_width_mm: Mapped[float] = mapped_column(
        Numeric(6, 2), default=210, server_default="210"
    )
    report_paper_height_mm: Mapped[float] = mapped_column(
        Numeric(6, 2), default=297, server_default="297"
    )
    report_margin: Mapped[str] = mapped_column(
        String(10),
        default=PaperMargin.NORMAL.value,
        server_default=PaperMargin.NORMAL.value,
    )
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(100))
    npsn: Mapped[str | None] = mapped_column(String(20))
    vision: Mapped[str | None] = mapped_column(Text)
    mission: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(255))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ERaporSettings(Base):
    """Per-academic-year E-Rapor paper, margin, and grading-mode settings."""

    __tablename__ = "erapor_settings"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id", name="uq_erapor_settings_academic_year"
        ),
        CheckConstraint(
            "report_paper_size IN ('A4', 'F4', 'CUSTOM')",
            name="ck_erapor_settings_paper_size",
        ),
        CheckConstraint(
            "report_margin IN ('NORMAL', 'NARROW', 'MODERATE')",
            name="ck_erapor_settings_paper_margin",
        ),
        CheckConstraint(
            "report_paper_width_mm BETWEEN 200 AND 330",
            name="ck_erapor_settings_paper_width",
        ),
        CheckConstraint(
            "report_paper_height_mm BETWEEN 200 AND 500",
            name="ck_erapor_settings_paper_height",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_paper_size: Mapped[str] = mapped_column(
        String(10), default=PaperSize.A4.value, server_default=PaperSize.A4.value
    )
    report_paper_width_mm: Mapped[float] = mapped_column(
        Numeric(6, 2), default=210, server_default="210"
    )
    report_paper_height_mm: Mapped[float] = mapped_column(
        Numeric(6, 2), default=297, server_default="297"
    )
    report_margin: Mapped[str] = mapped_column(
        String(10),
        default=PaperMargin.NORMAL.value,
        server_default=PaperMargin.NORMAL.value,
    )
    grading_mode: Mapped[GradingMode] = mapped_column(
        Enum(GradingMode, name="grading_mode"),
        default=GradingMode.KKM,
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    academic_year: Mapped[AcademicYear] = relationship()


class ERaporSettingsAudit(Base):
    """Immutable history of per-year E-Rapor setting changes."""

    __tablename__ = "erapor_settings_audit"
    __table_args__ = (
        Index(
            "ix_erapor_settings_audit_year_created",
            "academic_year_id",
            "created_at",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    actor_name: Mapped[str | None] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(20), default="UPDATE")
    old_values: Mapped[dict | None] = mapped_column(JSON)
    new_values: Mapped[dict | None] = mapped_column(JSON)
    affected_draft_cards: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class SchoolHeadmaster(Base):
    """Headmaster history. An open end_date marks the current headmaster."""

    __tablename__ = "school_headmasters"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_school_headmasters_dates",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    nip: Mapped[str | None] = mapped_column(String(30))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ReportCard(Base):
    """One student report card for one academic year and semester."""

    __tablename__ = "report_cards"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "academic_year_id",
            "semester",
            name="uq_report_cards_student_year_semester",
        ),
        Index(
            "ix_report_cards_year_semester_rombel",
            "academic_year_id",
            "semester",
            "rombel_id",
        ),
        Index("ix_report_cards_status", "status"),
        CheckConstraint(
            "paper_size IS NULL OR paper_size IN ('A4', 'F4', 'CUSTOM')",
            name="ck_report_cards_paper_size",
        ),
        CheckConstraint(
            "paper_margin IS NULL OR paper_margin IN "
            "('NORMAL', 'NARROW', 'MODERATE')",
            name="ck_report_cards_paper_margin",
        ),
        CheckConstraint(
            "paper_width_mm IS NULL OR paper_width_mm BETWEEN 200 AND 330",
            name="ck_report_cards_paper_width",
        ),
        CheckConstraint(
            "paper_height_mm IS NULL OR paper_height_mm BETWEEN 200 AND 500",
            name="ck_report_cards_paper_height",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), index=True
    )
    semester: Mapped[Semester] = mapped_column(Enum(Semester, name="semester"))
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )
    rombel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rombels.id", ondelete="RESTRICT"), index=True
    )
    student_name: Mapped[str] = mapped_column(String(100))
    nis: Mapped[str | None] = mapped_column(String(30))
    nisn: Mapped[str | None] = mapped_column(String(20))
    class_level: Mapped[str | None] = mapped_column(String(50))
    rombel_name: Mapped[str] = mapped_column(String(50))
    parent_name: Mapped[str | None] = mapped_column(String(150))
    homeroom_teacher_name: Mapped[str | None] = mapped_column(String(100))
    homeroom_teacher_nip: Mapped[str | None] = mapped_column(String(30))
    headmaster_name: Mapped[str | None] = mapped_column(String(100))
    headmaster_nip: Mapped[str | None] = mapped_column(String(30))
    report_place: Mapped[str | None] = mapped_column(String(150))
    grading_mode: Mapped[GradingMode] = mapped_column(
        Enum(GradingMode, name="grading_mode"), default=GradingMode.K13
    )
    # kosong = otomatis; "-" = sembunyikan peringkat; angka = peringkat manual
    class_rank_override: Mapped[str | None] = mapped_column(String(20))
    # Snapshot of the academic-year paper settings at finalization. DRAFT cards
    # keep these NULL and use the current year settings; FINAL cards stay stable.
    paper_size: Mapped[str | None] = mapped_column(String(10))
    paper_width_mm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    paper_height_mm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    paper_margin: Mapped[str | None] = mapped_column(String(10))
    report_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status"), default=ReportStatus.DRAFT
    )
    homeroom_notes: Mapped[str | None] = mapped_column(Text)
    sick_days: Mapped[int] = mapped_column(Integer, default=0)
    permission_days: Mapped[int] = mapped_column(Integer, default=0)
    absent_days: Mapped[int] = mapped_column(Integer, default=0)
    behavior_score: Mapped[str | None] = mapped_column(String(30))
    diligence_score: Mapped[str | None] = mapped_column(String(30))
    neatness_score: Mapped[str | None] = mapped_column(String(30))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    subjects: Mapped[list["ReportCardSubject"]] = relationship(
        back_populates="report_card",
        cascade="all, delete-orphan",
        order_by="ReportCardSubject.sort_order, ReportCardSubject.subject_name",
    )
    extracurriculars: Mapped[list["ReportCardExtracurricular"]] = relationship(
        back_populates="report_card",
        cascade="all, delete-orphan",
        order_by="ReportCardExtracurricular.sort_order, ReportCardExtracurricular.name",
    )
    academic_year: Mapped[AcademicYear] = relationship()

    @property
    def subject_count(self) -> int:
        return len(self.subjects)

    @property
    def total_score(self) -> float | None:
        scores = [
            float(subject.final_score)
            for subject in self.subjects
            if subject.final_score is not None
        ]
        return round(sum(scores), 2) if scores else None

    @property
    def average_score(self) -> float | None:
        scores = [
            float(subject.final_score)
            for subject in self.subjects
            if subject.final_score is not None
        ]
        return round(sum(scores) / len(scores), 2) if scores else None


class AcademicTerm(Base):
    """A semester with explicit date boundaries for grading aggregation."""

    __tablename__ = "academic_terms"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id", "semester", name="uq_academic_term_year_semester"
        ),
        CheckConstraint("end_date >= start_date", name="ck_academic_terms_dates"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"), index=True
    )
    semester: Mapped[Semester] = mapped_column(Enum(Semester, name="semester"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    academic_year: Mapped[AcademicYear] = relationship()


class AssessmentScheme(Base):
    """Versioned source composition used to derive report-card grades."""

    __tablename__ = "assessment_schemes"
    __table_args__ = (
        UniqueConstraint("term_id", "version", name="uq_assessment_scheme_version"),
        CheckConstraint("version > 0", name="ck_assessment_scheme_version_positive"),
        CheckConstraint(
            "daily_weight BETWEEN 0 AND 100 AND mid_weight BETWEEN 0 AND 100 "
            "AND exam_weight BETWEEN 0 AND 100 AND attendance_weight BETWEEN 0 AND 100",
            name="ck_assessment_scheme_weights_range",
        ),
        CheckConstraint(
            "good_threshold BETWEEN 0 AND 100 "
            "AND attention_threshold BETWEEN 0 AND 100 "
            "AND good_threshold > attention_threshold",
            name="ck_assessment_scheme_thresholds",
        ),
        CheckConstraint(
            "alpha_threshold >= 0 AND late_threshold >= 0 AND truancy_threshold >= 0",
            name="ck_assessment_scheme_attendance_thresholds",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    term_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    include_daily: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_weight: Mapped[int] = mapped_column(Integer, default=30)
    include_mid: Mapped[bool] = mapped_column(Boolean, default=True)
    mid_weight: Mapped[int] = mapped_column(Integer, default=20)
    include_exam: Mapped[bool] = mapped_column(Boolean, default=True)
    exam_weight: Mapped[int] = mapped_column(Integer, default=40)
    include_attendance: Mapped[bool] = mapped_column(Boolean, default=True)
    attendance_weight: Mapped[int] = mapped_column(Integer, default=10)
    good_threshold: Mapped[float] = mapped_column(
        Numeric(5, 2), default=85, server_default="85"
    )
    attention_threshold: Mapped[float] = mapped_column(
        Numeric(5, 2), default=75, server_default="75"
    )
    alpha_threshold: Mapped[int] = mapped_column(
        Integer, default=3, server_default="3"
    )
    late_threshold: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    truancy_threshold: Mapped[int] = mapped_column(
        Integer, default=2, server_default="2"
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    term: Mapped[AcademicTerm] = relationship()


class AssessmentScore(Base):
    """Teacher-entered Mid Semester or Ujian Semester component."""

    __tablename__ = "assessment_scores"
    __table_args__ = (
        UniqueConstraint(
            "term_id",
            "subject_id",
            "student_id",
            "component",
            name="uq_assessment_score_term_subject_student_component",
        ),
        CheckConstraint(
            "component IN ('MID_SEMESTER', 'SEMESTER')",
            name="ck_assessment_score_component",
        ),
        CheckConstraint(
            "knowledge_score IS NULL OR (knowledge_score >= 0 AND knowledge_score <= 100)",
            name="ck_assessment_score_knowledge_range",
        ),
        CheckConstraint(
            "skills_score IS NULL OR (skills_score >= 0 AND skills_score <= 100)",
            name="ck_assessment_score_skills_range",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    term_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    component: Mapped[str] = mapped_column(String(20))
    knowledge_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    skills_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ReportCardSubject(Base):
    __tablename__ = "report_card_subjects"
    __table_args__ = (
        UniqueConstraint(
            "report_card_id",
            "subject_id",
            name="uq_report_card_subjects_card_subject",
        ),
        CheckConstraint(
            "category IN ('WAJIB', 'PILIHAN', 'MULOK')",
            name="ck_report_card_subjects_category",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("report_cards.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), index=True
    )
    subject_name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20), default="WAJIB")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    kkm: Mapped[float | None] = mapped_column(Numeric(5, 2))
    interval_length: Mapped[float | None] = mapped_column(Numeric(5, 2))
    knowledge_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    skills_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    final_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    predicate: Mapped[str | None] = mapped_column(String(2))
    description: Mapped[str | None] = mapped_column(Text)
    assessment_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assessment_schemes.id", ondelete="SET NULL"), index=True
    )
    grade_breakdown: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    report_card: Mapped[ReportCard] = relationship(back_populates="subjects")


class ReportCardExtracurricular(Base):
    __tablename__ = "report_card_extracurriculars"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("report_cards.id", ondelete="CASCADE"), index=True
    )
    extracurricular_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    score: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(255))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    report_card: Mapped[ReportCard] = relationship(back_populates="extracurriculars")
    extracurricular: Mapped[Extracurricular | None] = relationship(
        back_populates="report_rows"
    )


class ExtracurricularAdvisor(Base):
    """Guru yang menjadi pembina sebuah ekstrakurikuler."""

    __tablename__ = "extracurricular_advisors"
    extracurricular_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="CASCADE"), primary_key=True
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    teacher: Mapped[Teacher] = relationship()


class ExtracurricularParticipant(Base):
    """Siswa yang mengikuti ekstrakurikuler pada tahun ajarannya."""

    __tablename__ = "extracurricular_participants"
    __table_args__ = (
        UniqueConstraint(
            "extracurricular_id",
            "student_id",
            name="uq_extracurricular_participants_activity_student",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    extracurricular_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    student: Mapped[Student] = relationship()


class ExtracurricularSchedule(Base):
    """Slot jadwal mingguan ekstrakurikuler."""

    __tablename__ = "extracurricular_schedules"
    __table_args__ = (
        CheckConstraint(
            "start_time < end_time", name="ck_extracurricular_schedules_time_order"
        ),
        CheckConstraint(
            "day_of_week BETWEEN 0 AND 6",
            name="ck_extracurricular_schedules_day",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    extracurricular_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="CASCADE"), index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    location: Mapped[str | None] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ExtracurricularMeeting(Base):
    """Satu pertemuan/kegiatan yang menjadi cakupan absensi."""

    __tablename__ = "extracurricular_meetings"
    __table_args__ = (
        UniqueConstraint(
            "extracurricular_id",
            "meeting_date",
            "start_time",
            name="uq_extracurricular_meetings_activity_date_start",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    extracurricular_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="CASCADE"), index=True
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extracurricular_schedules.id", ondelete="SET NULL"), index=True
    )
    meeting_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ExtracurricularAttendance(Base):
    __tablename__ = "extracurricular_attendances"
    __table_args__ = (
        UniqueConstraint(
            "meeting_id",
            "student_id",
            name="uq_extracurricular_attendances_meeting_student",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurricular_meetings.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[AttendanceStatus | None] = mapped_column(
        Enum(AttendanceStatus, name="attendance_status"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(String(255))
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    student: Mapped[Student] = relationship()


class ExtracurricularGrade(Base):
    __tablename__ = "extracurricular_grades"
    __table_args__ = (
        UniqueConstraint(
            "extracurricular_id",
            "student_id",
            "semester",
            name="uq_extracurricular_grades_activity_student_semester",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    extracurricular_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extracurriculars.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    semester: Mapped[Semester] = mapped_column(Enum(Semester, name="semester"))
    score: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(255))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    student: Mapped[Student] = relationship()
