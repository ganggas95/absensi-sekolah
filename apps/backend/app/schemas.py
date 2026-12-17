import uuid
from datetime import date as date_type, datetime, time
from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import (
    AssessmentComponent,
    AttendanceStatus,
    EventAttendanceStatus,
    ExamPeriodType,
    GradingMode,
    PaperMargin,
    PaperSize,
    ReportStatus,
    Role,
    ScheduleEventType,
    Semester,
    Student,
)
from app.services.report_paper import (
    MARGIN_PRESETS_MM,
    MAX_CUSTOM_HEIGHT_MM,
    MAX_CUSTOM_WIDTH_MM,
    MIN_CONTENT_WIDTH_MM,
    MIN_CUSTOM_HEIGHT_MM,
    MIN_CUSTOM_WIDTH_MM,
    PAPER_PAGE_SIZES_MM,
)
from app.services.subject_order import DEFAULT_SUBJECT_SORT_ORDER

T = TypeVar("T")


def _validate_interval_length_precision(value: float) -> float:
    if abs(round(value, 2) - value) > 1e-9:
        raise ValueError("Panjang interval maksimal memiliki dua angka desimal")
    return value


IntervalLength = Annotated[
    float,
    Field(gt=0, le=100),
    AfterValidator(_validate_interval_length_precision),
]


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    limit: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    username: str
    full_name: str
    role: Role
    is_active: bool


class MyProfileOut(BaseModel):
    """Profil akun yang sedang login, termasuk data guru bila ada."""

    id: uuid.UUID
    username: str
    full_name: str
    role: Role
    is_active: bool
    teacher_id: uuid.UUID | None = None
    nip: str | None = None
    phone: str | None = None
    subjects: list[str] = []


class MyProfileUpdate(BaseModel):
    """Data profil yang boleh diubah sendiri oleh pengguna."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    nip: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def validate_full_name(self) -> Self:
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("Nama lengkap wajib diisi")
        return self


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6)

    @model_validator(mode="after")
    def validate_new_password(self) -> Self:
        # bcrypt hanya memakai 72 byte pertama; tolak agar tidak terpotong diam-diam.
        if len(self.new_password.encode("utf-8")) > 72:
            raise ValueError("Password baru maksimal 72 karakter")
        if self.new_password == self.current_password:
            raise ValueError("Password baru harus berbeda dari password saat ini")
        return self


class LoginRequest(BaseModel):
    username: str
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=2, max_length=100)
    role: Role = Role.GURU


class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=50)
    password: str | None = Field(default=None, min_length=6)
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    role: Role | None = None
    is_active: bool | None = None


class TeacherCreate(BaseModel):
    user_id: uuid.UUID
    nip: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool = True


class TeacherUpdate(BaseModel):
    user_id: uuid.UUID | None = None
    nip: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None


class TeacherOut(TeacherCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    full_name: str | None = None
    username: str | None = None
    subject_ids: list[uuid.UUID] = []


class TeacherSubjectUpdate(BaseModel):
    subject_ids: list[uuid.UUID] = []


class SubjectCreate(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=2, max_length=100)
    category: Literal["WAJIB", "PILIHAN", "MULOK"] = "WAJIB"
    sort_order: int = Field(default=DEFAULT_SUBJECT_SORT_ORDER, ge=0, le=9999)
    default_kkm: float | None = Field(default=None, ge=0, le=100)
    default_interval_length: IntervalLength | None = None
    is_active: bool = True


class SubjectUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=100)
    category: Literal["WAJIB", "PILIHAN", "MULOK"] | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    default_kkm: float | None = Field(default=None, ge=0, le=100)
    default_interval_length: IntervalLength | None = None
    is_active: bool | None = None


class SubjectOut(SubjectCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ExtracurricularCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    academic_year_id: uuid.UUID
    name: str = Field(min_length=1, max_length=150)
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True


class ExtracurricularUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    academic_year_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None


class ExtracurricularMasterOut(ExtracurricularCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ExtracurricularAdvisorCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    teacher_id: uuid.UUID


class ExtracurricularAdvisorOut(BaseModel):
    teacher_id: uuid.UUID
    full_name: str
    username: str
    nip: str | None = None
    role: Role
    is_active: bool


class ExtracurricularParticipantOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nis: str | None = None
    nisn: str | None = None
    rombel_name: str | None = None
    is_active: bool


class ExtracurricularStudentCandidateOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nis: str | None = None
    nisn: str | None = None
    rombel_id: uuid.UUID | None = None
    rombel_name: str | None = None


class ExtracurricularParticipantsAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_students(self) -> Self:
        if len(self.student_ids) != len(set(self.student_ids)):
            raise ValueError("Siswa yang dipilih tidak boleh duplikat")
        return self


class ExtracurricularScheduleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    extracurricular_id: uuid.UUID
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    location: str | None = Field(default=None, max_length=150)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_time(self) -> Self:
        if self.start_time >= self.end_time:
            raise ValueError("Waktu selesai harus setelah waktu mulai")
        return self


class ExtracurricularScheduleUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time | None = None
    end_time: time | None = None
    location: str | None = Field(default=None, max_length=150)
    is_active: bool | None = None


class ExtracurricularScheduleOut(BaseModel):
    id: uuid.UUID
    extracurricular_id: uuid.UUID
    extracurricular_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    day_of_week: int
    start_time: time
    end_time: time
    location: str | None = None
    is_active: bool


class ExtracurricularWorkspaceItem(BaseModel):
    id: uuid.UUID
    name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    academic_year_active: bool
    is_active: bool
    participant_count: int
    active_participant_count: int
    schedule_count: int
    can_manage: bool = True


class ExtracurricularMeetingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meeting_date: date_type
    schedule_id: uuid.UUID | None = None
    start_time: time | None = None
    end_time: time | None = None

    @model_validator(mode="after")
    def validate_slot(self) -> Self:
        if self.schedule_id is None:
            if self.start_time is None or self.end_time is None:
                raise ValueError("Waktu mulai dan selesai wajib diisi untuk pertemuan tambahan")
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValueError("Waktu selesai harus setelah waktu mulai")
        return self


class ExtracurricularMeetingSummary(BaseModel):
    id: uuid.UUID
    extracurricular_id: uuid.UUID
    schedule_id: uuid.UUID | None = None
    meeting_date: date_type
    start_time: time
    end_time: time
    total_students: int
    recorded_students: int


class ExtracurricularAttendanceOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    rombel_name: str | None = None
    status: AttendanceStatus | None = None
    note: str | None = None
    recorded_at: datetime | None = None


class ExtracurricularMeetingOut(ExtracurricularMeetingSummary):
    attendance: list[ExtracurricularAttendanceOut] = Field(default_factory=list)


class ExtracurricularAttendanceEntry(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    student_id: uuid.UUID
    status: AttendanceStatus | None = None
    note: str | None = Field(default=None, max_length=255)


class ExtracurricularAttendanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entries: list[ExtracurricularAttendanceEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_students(self) -> Self:
        student_ids = [entry.student_id for entry in self.entries]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("Siswa dalam absensi tidak boleh duplikat")
        return self


class ExtracurricularGradeOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    rombel_name: str | None = None
    is_active: bool
    score: str | None = None
    description: str | None = None
    locked: bool = False


class ExtracurricularGradesOut(BaseModel):
    extracurricular_id: uuid.UUID
    semester: Semester
    items: list[ExtracurricularGradeOut] = Field(default_factory=list)


class ExtracurricularGradeIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    student_id: uuid.UUID
    score: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=255)


class ExtracurricularGradesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ExtracurricularGradeIn]

    @model_validator(mode="after")
    def validate_students(self) -> Self:
        student_ids = [item.student_id for item in self.items]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("Siswa dalam daftar nilai tidak boleh duplikat")
        return self


class ExtracurricularGradeSuggestion(BaseModel):
    extracurricular_id: uuid.UUID
    name: str
    score: str | None = None
    description: str | None = None


class ExamPeriodCreate(BaseModel):
    academic_year_id: uuid.UUID
    period_type: ExamPeriodType
    start_date: date_type
    end_date: date_type

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.start_date > self.end_date:
            raise ValueError(
                "Tanggal mulai harus sebelum atau sama dengan tanggal selesai."
            )
        return self


class ExamPeriodUpdate(BaseModel):
    academic_year_id: uuid.UUID | None = None
    period_type: ExamPeriodType | None = None
    start_date: date_type | None = None
    end_date: date_type | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError(
                "Tanggal mulai harus sebelum atau sama dengan tanggal selesai."
            )
        return self


class ExamPeriodOut(ExamPeriodCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ScheduleEventCreate(BaseModel):
    event_type: ScheduleEventType
    title: str = Field(min_length=2, max_length=100)
    description: str | None = None
    academic_year_id: uuid.UUID
    exam_period_id: uuid.UUID | None = None
    rombel_id: uuid.UUID
    rombel_ids: list[uuid.UUID] | None = None
    subject_id: uuid.UUID
    teacher_id: uuid.UUID
    schedule_date: date_type | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time
    end_time: time


class ScheduleEventUpdate(BaseModel):
    event_type: ScheduleEventType | None = None
    title: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = None
    academic_year_id: uuid.UUID | None = None
    exam_period_id: uuid.UUID | None = None
    rombel_id: uuid.UUID | None = None
    rombel_ids: list[uuid.UUID] | None = None
    subject_id: uuid.UUID | None = None
    teacher_id: uuid.UUID | None = None
    schedule_date: date_type | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time | None = None
    end_time: time | None = None


class ScheduleEventOut(ScheduleEventCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    rombel_ids: list[uuid.UUID]


class ScheduleBreakCreate(BaseModel):
    day_of_weeks: list[int] = Field(min_length=1, max_length=7)
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def validate_days_and_times(self) -> Self:
        if any(day < 0 or day > 6 for day in self.day_of_weeks) or len(
            self.day_of_weeks
        ) != len(set(self.day_of_weeks)):
            raise ValueError("Pilih hari istirahat yang valid dan tidak berulang")
        if self.start_time >= self.end_time:
            raise ValueError("Waktu selesai harus setelah waktu mulai")
        return self


class ScheduleBreakUpdate(BaseModel):
    day_of_weeks: list[int] | None = Field(default=None, min_length=1, max_length=7)
    start_time: time | None = None
    end_time: time | None = None

    @model_validator(mode="after")
    def validate_days(self) -> Self:
        if self.day_of_weeks is not None and (
            any(day < 0 or day > 6 for day in self.day_of_weeks)
            or len(self.day_of_weeks) != len(set(self.day_of_weeks))
        ):
            raise ValueError("Pilih hari istirahat yang valid dan tidak berulang")
        return self


class ScheduleBreakOut(ScheduleBreakCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class AcademicYearCreate(BaseModel):
    year_name: str = Field(min_length=1, max_length=20)
    is_active: bool = False


class AcademicYearUpdate(BaseModel):
    year_name: str | None = Field(default=None, min_length=1, max_length=20)
    is_active: bool | None = None


class AcademicYearOut(AcademicYearCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class RombelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    class_level: str | None = Field(default=None, max_length=50)
    academic_year_id: uuid.UUID | None = None
    homeroom_teacher_id: uuid.UUID | None = None


class RombelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    class_level: str | None = Field(default=None, max_length=50)
    academic_year_id: uuid.UUID | None = None
    homeroom_teacher_id: uuid.UUID | None = None


class RombelOut(RombelCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class StudentCreate(BaseModel):
    nis: str | None = Field(default=None, max_length=30)
    nisn: str | None = Field(default=None, max_length=20)
    full_name: str = Field(min_length=2, max_length=100)
    gender: str | None = Field(default=None, pattern="^[LP]$")
    rombel_id: uuid.UUID | None = None
    parent_name: str | None = Field(default=None, max_length=150)
    parent_phone: str | None = None
    is_active: bool = True


class StudentUpdate(BaseModel):
    nis: str | None = Field(default=None, max_length=30)
    nisn: str | None = Field(default=None, min_length=1, max_length=20)
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    gender: str | None = Field(default=None, pattern="^[LP]$")
    rombel_id: uuid.UUID | None = None
    parent_name: str | None = Field(default=None, max_length=150)
    parent_phone: str | None = None
    is_active: bool | None = None


class StudentOut(StudentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    id_siswa: uuid.UUID
    photo_url: str | None = None
    face_count: int = 0


class StudentCardPreview(BaseModel):
    id: uuid.UUID
    id_siswa: uuid.UUID
    nisn: str | None
    full_name: str
    gender: str | None
    class_name: str | None
    photo_url: str | None
    qr_data_url: str

    @classmethod
    def from_student(cls, student: Student, qr_data_url: str) -> Self:
        return cls(
            id=student.id,
            id_siswa=student.id_siswa,
            nisn=student.nisn,
            full_name=student.full_name,
            gender=student.gender,
            class_name=student.rombel.name if student.rombel else None,
            photo_url=student.photo_url,
            qr_data_url=qr_data_url,
        )


class StudentCardBatchRequest(BaseModel):
    student_ids: list[uuid.UUID] | None = Field(
        default=None, min_length=1, max_length=500
    )
    rombel_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_filter(self) -> Self:
        if (self.student_ids is None) == (self.rombel_id is None):
            raise ValueError("Pilih student_ids atau rombel_id.")
        if self.student_ids and len(set(self.student_ids)) != len(self.student_ids):
            raise ValueError("student_ids tidak boleh duplikat.")
        return self


class ExamCardBatchRequest(BaseModel):
    exam_period_id: uuid.UUID
    rombel_id: uuid.UUID
    student_ids: list[uuid.UUID] | None = Field(
        default=None, min_length=1, max_length=500
    )

    @model_validator(mode="after")
    def validate_student_ids(self) -> Self:
        if self.student_ids and len(set(self.student_ids)) != len(self.student_ids):
            raise ValueError("student_ids tidak boleh duplikat.")
        return self


class ExamCardPreview(BaseModel):
    id: uuid.UUID
    id_siswa: uuid.UUID
    nisn: str | None
    full_name: str
    class_name: str | None
    photo_url: str | None
    qr_data_url: str
    exam_name: str
    academic_year_name: str


class EventAttendanceRecord(BaseModel):
    schedule_event_id: uuid.UUID
    student_id: uuid.UUID
    status: EventAttendanceStatus = EventAttendanceStatus.HADIR
    notes: str | None = None


class EventAttendanceOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None
    status: EventAttendanceStatus | None
    recorded_at: datetime | None
    already_recorded: bool = False


class DailyRecord(BaseModel):
    session_id: uuid.UUID
    id_siswa: uuid.UUID | None = None
    student_id: uuid.UUID | None = None
    nisn: str | None = None
    check_in: bool = True
    status: AttendanceStatus = AttendanceStatus.HADIR
    notes: str | None = None


class AttendanceSessionOpen(BaseModel):
    schedule_event_id: uuid.UUID


class AttendanceSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    schedule_event_id: uuid.UUID
    session_date: date_type
    opened_by: uuid.UUID | None
    opened_by_name: str | None = None
    opened_at: datetime
    closed_by: uuid.UUID | None
    closed_at: datetime | None
    is_open: bool
    material: str | None = None
    material_updated_by_name: str | None = None
    material_updated_at: datetime | None = None


class AttendanceConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    config_name: str
    check_in_start: time
    check_in_end: time
    check_out_start: time
    check_out_end: time
    late_threshold: time
    is_active: bool


class DailyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    student_id: uuid.UUID
    student_name: str | None = None
    schedule_event_id: uuid.UUID | None = None
    date: date_type
    check_in_time: datetime | None
    check_out_time: datetime | None
    status: AttendanceStatus
    notes: str | None
    recording_source: str | None = None
    face_similarity: float | None = None
    already_recorded: bool = False


class FaceTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    student_id: uuid.UUID
    model_name: str
    source: str
    quality: dict | None = None
    created_at: datetime
    created_by_name: str | None = None


class FaceTemplateListOut(BaseModel):
    student_id: uuid.UUID
    count: int
    max_templates: int
    items: list[FaceTemplateOut] = Field(default_factory=list)


class FaceEnrollResult(BaseModel):
    filename: str
    stored: bool
    face_id: uuid.UUID | None = None
    code: str | None = None
    message: str | None = None


class FaceEnrollOut(BaseModel):
    student_id: uuid.UUID
    enrolled_count: int
    template_count: int
    max_templates: int
    results: list[FaceEnrollResult] = Field(default_factory=list)


class FaceVerifyStudent(BaseModel):
    id: uuid.UUID
    full_name: str
    nisn: str | None = None
    rombel_name: str | None = None


class FaceVerifyOut(BaseModel):
    matched: bool
    reason: Literal["MATCHED", "NO_MATCH", "AMBIGUOUS", "NO_ENROLLED_FACES"]
    message: str
    similarity: float | None = None
    student: FaceVerifyStudent | None = None
    attendance: DailyOut | None = None
    already_recorded: bool = False


class FaceTestCandidateOut(BaseModel):
    student: FaceVerifyStudent
    similarity: float


class FaceTestFaceOut(BaseModel):
    index: int
    bbox: list[float] | None = None
    quality: dict | None = None
    status: Literal["MATCHED", "AMBIGUOUS", "NO_MATCH", "LOW_QUALITY"]
    reason: str
    message: str
    similarity: float | None = None
    student: FaceVerifyStudent | None = None
    candidates: list[FaceTestCandidateOut] = Field(default_factory=list)


class FacePreviewOut(BaseModel):
    primary: FaceTestFaceOut | None = None
    faces: list[FaceTestFaceOut] = Field(default_factory=list)
    threshold: float
    margin: float
    model_name: str
    engine: str
    width: int | None = None
    height: int | None = None
    processing_ms: int
    message: str | None = None


class FaceTestOut(BaseModel):
    faces: list[FaceTestFaceOut] = Field(default_factory=list)
    count: int = 0
    matched_count: int = 0
    candidates_count: int = 0
    threshold: float
    margin: float
    model_name: str
    engine: str
    width: int | None = None
    height: int | None = None


class BulkFaceItemOut(BaseModel):
    index: int
    bbox: list[float] | None = None
    quality: dict | None = None
    status: Literal[
        "MATCHED",
        "AMBIGUOUS",
        "NO_MATCH",
        "LOW_QUALITY",
        "DUPLICATE",
    ]
    reason: str
    message: str
    similarity: float | None = None
    student: FaceVerifyStudent | None = None
    already_recorded: bool = False


class BulkFaceVerifyOut(BaseModel):
    faces: list[BulkFaceItemOut] = Field(default_factory=list)
    matched_count: int = 0
    unknown_count: int = 0
    message: str
    width: int | None = None
    height: int | None = None
    processing_ms: int = 0


class BulkFaceRecordItem(BaseModel):
    student_id: uuid.UUID
    similarity: float | None = Field(default=None, ge=0.0, le=1.0)


class BulkFaceRecordRequest(BaseModel):
    session_id: uuid.UUID
    matches: list[BulkFaceRecordItem] = Field(min_length=1)


class BulkFaceRecordedItem(BaseModel):
    student_id: uuid.UUID
    full_name: str
    already_recorded: bool = False
    attendance: DailyOut | None = None


class BulkFaceRecordOut(BaseModel):
    recorded: list[BulkFaceRecordedItem] = Field(default_factory=list)
    recorded_count: int = 0
    already_count: int = 0
    message: str


class StudentAttendanceStat(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    rombel_name: str
    hadir_count: int = 0
    terlambat_count: int = 0
    izin_count: int = 0
    sakit_count: int = 0
    alpa_count: int = 0
    total_unexcused: int = 0
    total_recorded: int = 0
    attendance_rate: float = 0.0


class ScheduleAttendanceStat(BaseModel):
    schedule_id: uuid.UUID
    title: str
    rombel_name: str
    subject_name: str
    day_of_week: int | None = None
    start_time: time
    end_time: time
    total_students: int = 0
    present_count: int = 0
    attendance_rate: float = 0.0


class ActiveScheduleSummary(BaseModel):
    schedule_id: uuid.UUID
    title: str
    rombel_name: str
    subject_name: str
    start_time: time
    end_time: time
    is_currently_active: bool = False
    total_students: int = 0
    recorded_count: int = 0
    hadir_count: int = 0
    terlambat_count: int = 0
    unrecorded_count: int = 0


class TeacherDashboardStatsOut(BaseModel):
    teacher_name: str
    today_date: date_type
    active_schedule: ActiveScheduleSummary | None = None
    today_schedules_count: int = 0
    top_absent_students: list[StudentAttendanceStat] = Field(default_factory=list)
    top_diligent_students: list[StudentAttendanceStat] = Field(default_factory=list)
    schedule_attendance_rates: list[ScheduleAttendanceStat] = Field(
        default_factory=list
    )


class TeacherScheduleBrief(BaseModel):
    schedule_id: uuid.UUID
    title: str
    rombel_name: str
    subject_name: str
    start_time: time
    end_time: time


class TeacherAttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    teacher_id: uuid.UUID
    teacher_name: str | None = None
    nip: str | None = None
    date: date_type
    check_in_time: datetime | None
    check_out_time: datetime | None
    status: AttendanceStatus
    notes: str | None = None
    already_recorded: bool = False


class TeacherTodayOut(BaseModel):
    date: date_type
    server_time: datetime
    has_schedule: bool
    schedules: list[TeacherScheduleBrief]
    first_start: time | None = None
    last_end: time | None = None
    late_after: time | None = None
    attendance: TeacherAttendanceOut | None = None
    on_school_network: bool
    client_ip: str | None = None
    can_check_in: bool
    can_check_out: bool
    message: str | None = None


class SchoolProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=150)
    short_name: str | None = Field(default=None, max_length=50)
    foundation_name: str | None = Field(default=None, max_length=150)
    accreditation_status: str | None = Field(default=None, max_length=100)
    accreditation_number: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    report_place: str | None = Field(default=None, max_length=150)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    npsn: str | None = Field(default=None, max_length=20)
    vision: str | None = Field(default=None, max_length=2000)
    mission: str | None = Field(default=None, max_length=5000)

    @field_validator(
        "short_name",
        "foundation_name",
        "accreditation_status",
        "accreditation_number",
        "website",
        "email",
        "phone",
        "report_place",
        "address",
        "city",
        "vision",
        "mission",
    )
    @classmethod
    def empty_optional_text_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("npsn")
    @classmethod
    def validate_npsn(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if len(value) != 8 or not value.isdigit():
            raise ValueError("NPSN harus terdiri dari 8 digit angka")
        return value


class SchoolProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_name: str | None = None
    foundation_name: str | None = None
    accreditation_status: str | None = None
    accreditation_number: str | None = None
    website: str | None = None
    email: str | None = None
    phone: str | None = None
    report_place: str | None = None
    address: str | None = None
    city: str | None = None
    npsn: str | None = None
    vision: str | None = None
    mission: str | None = None
    logo_url: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SchoolHeadmasterCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    nip: str | None = Field(default=None, max_length=30)
    start_date: date_type
    end_date: date_type | None = None
    close_current: bool = True

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("Tanggal selesai tidak boleh sebelum tanggal mulai")
        return self

    @field_validator("nip")
    @classmethod
    def empty_nip_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class SchoolHeadmasterUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    nip: str | None = Field(default=None, max_length=30)
    start_date: date_type | None = None
    end_date: date_type | None = None

    @field_validator("nip")
    @classmethod
    def empty_nip_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class SchoolHeadmasterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    nip: str | None = None
    start_date: date_type
    end_date: date_type | None = None


class SchoolCurrentHeadmasterOut(BaseModel):
    name: str
    nip: str | None = None
    start_date: date_type


class SchoolPublicProfile(BaseModel):
    name: str
    short_name: str | None = None
    address: str | None = None
    city: str | None = None
    npsn: str | None = None
    logo_url: str | None = None
    vision: str | None = None
    mission: str | None = None
    current_headmaster: SchoolCurrentHeadmasterOut | None = None


class SchoolProfileWithHistory(SchoolProfileOut):
    headmasters: list[SchoolHeadmasterOut] = Field(default_factory=list)
    current_headmaster: SchoolHeadmasterOut | None = None


class SchoolLogoOut(BaseModel):
    logo_url: str | None = None


class ReportCardSubjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_id: uuid.UUID
    kkm: float | None = Field(default=None, ge=0, le=100)
    interval_length: IntervalLength | None = None
    knowledge_score: float | None = Field(default=None, ge=0, le=100)
    skills_score: float | None = Field(default=None, ge=0, le=100)
    final_score: float | None = Field(default=None, ge=0, le=100)
    description: str | None = Field(default=None, max_length=1000)


class ExtracurricularIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    extracurricular_id: uuid.UUID
    score: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=255)


class ExtracurricularOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    extracurricular_id: uuid.UUID | None = None
    name: str
    score: str | None = None
    description: str | None = None
    sort_order: int = 0
    from_teacher: bool = False


class ExtracurricularPlanOut(BaseModel):
    """Kegiatan yang diikuti siswa, dipakai sebelum rapor dibuat."""

    extracurricular_id: uuid.UUID | None = None
    name: str
    score: str | None = None
    description: str | None = None
    sort_order: int = 0
    from_teacher: bool = False


class ReportCardRankUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    class_rank: str | None = Field(
        default=None, max_length=20, pattern=r"^(?:[0-9]+|-)?$"
    )


class ReportCardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rombel_id: uuid.UUID | None = None
    grading_mode: GradingMode | None = None
    homeroom_notes: str | None = Field(default=None, max_length=2000)
    sick_days: int = Field(default=0, ge=0, le=365)
    permission_days: int = Field(default=0, ge=0, le=365)
    absent_days: int = Field(default=0, ge=0, le=365)
    behavior_score: str | None = Field(default=None, max_length=30)
    diligence_score: str | None = Field(default=None, max_length=30)
    neatness_score: str | None = Field(default=None, max_length=30)
    extracurriculars: list[ExtracurricularIn] | None = None
    subjects: list[ReportCardSubjectIn] | None = None

    @model_validator(mode="after")
    def validate_subjects(self) -> Self:
        if self.subjects is not None:
            subject_ids = [subject.subject_id for subject in self.subjects]
            if len(subject_ids) != len(set(subject_ids)):
                raise ValueError("Mata pelajaran tidak boleh duplikat dalam satu rapor")
        if self.extracurriculars is not None:
            extracurricular_ids = [
                item.extracurricular_id for item in self.extracurriculars
            ]
            if len(extracurricular_ids) != len(set(extracurricular_ids)):
                raise ValueError(
                    "Ekstrakurikuler tidak boleh duplikat dalam satu rapor"
                )
        return self


class GradeEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    knowledge_score: float | None = Field(default=None, ge=0, le=100)
    skills_score: float | None = Field(default=None, ge=0, le=100)
    final_score: float | None = Field(default=None, ge=0, le=100)
    description: str | None = Field(default=None, max_length=1000)


class BatchGradesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID
    subject_id: uuid.UUID
    kkm: float | None = Field(default=None, ge=0, le=100)
    interval_length: IntervalLength | None = None
    entries: list[GradeEntryIn] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_entries(self) -> Self:
        student_ids = [entry.student_id for entry in self.entries]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("Siswa tidak boleh duplikat dalam satu penyimpanan")
        return self


class ReportCardSubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject_id: uuid.UUID
    subject_name: str
    category: str = "WAJIB"
    sort_order: int = 0
    kkm: float | None = None
    interval_length: float | None = None
    knowledge_score: float | None = None
    skills_score: float | None = None
    final_score: float | None = None
    predicate: str | None = None
    description: str | None = None


class ReportCardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    semester: Semester
    student_id: uuid.UUID
    rombel_id: uuid.UUID
    student_name: str
    nis: str | None = None
    nisn: str | None = None
    class_level: str | None = None
    rombel_name: str
    parent_name: str | None = None
    homeroom_teacher_name: str | None = None
    homeroom_teacher_nip: str | None = None
    headmaster_name: str | None = None
    headmaster_nip: str | None = None
    report_place: str | None = None
    grading_mode: GradingMode
    report_date: date_type | None = None
    status: ReportStatus
    homeroom_notes: str | None = None
    sick_days: int
    permission_days: int
    absent_days: int
    behavior_score: str | None = None
    diligence_score: str | None = None
    neatness_score: str | None = None
    subjects: list[ReportCardSubjectOut] = Field(default_factory=list)
    extracurriculars: list[ExtracurricularOut] = Field(default_factory=list)
    subject_count: int = 0
    total_score: float | None = None
    average_score: float | None = None
    class_rank: int | None = None
    class_size: int | None = None
    class_rank_override: str | None = None
    updated_at: datetime | None = None


class ReportCardSummary(BaseModel):
    card_id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    nisn: str | None = None
    rombel_name: str
    status: ReportStatus
    average_score: float | None = None
    subject_count: int = 0
    updated_at: datetime | None = None


class SubjectInputProgress(BaseModel):
    completed: int
    total: int
    percentage: int | None = None
    missing_subjects: list[str] = Field(default_factory=list)


class ERaporRosterStudent(BaseModel):
    student_id: uuid.UUID
    student_name: str
    nisn: str | None = None
    card: ReportCardSummary | None = None
    progress: SubjectInputProgress


class ERaporRosterOut(BaseModel):
    items: list[ERaporRosterStudent]
    total: int


class GradeMatrixStudent(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    card_id: uuid.UUID | None = None
    status: ReportStatus | None = None
    knowledge_score: float | None = None
    skills_score: float | None = None
    final_score: float | None = None
    predicate: str | None = None
    description: str | None = None
    missing_sources: list[str] = Field(default_factory=list)
    grade_breakdown: dict | None = None


class GradeMatrixOut(BaseModel):
    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    kkm: float | None = None
    interval_length: float | None = None
    formula_active: bool = False
    scheme_version: int | None = None
    students: list[GradeMatrixStudent] = Field(default_factory=list)


class BatchGradesOut(BaseModel):
    saved_count: int
    cleared_count: int
    cards_created: int
    items: list[GradeMatrixStudent] = Field(default_factory=list)


class SubjectOption(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    category: str = "WAJIB"
    sort_order: int = 0
    default_kkm: float | None = None
    default_interval_length: float | None = None
    is_active: bool
    in_schedule: bool = False
    has_grades: bool = False


class ReportPaperSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    size: PaperSize = PaperSize.A4
    margin: PaperMargin = PaperMargin.NORMAL
    custom_width_mm: float = Field(
        default=210, ge=MIN_CUSTOM_WIDTH_MM, le=MAX_CUSTOM_WIDTH_MM
    )
    custom_height_mm: float = Field(
        default=297, ge=MIN_CUSTOM_HEIGHT_MM, le=MAX_CUSTOM_HEIGHT_MM
    )

    @model_validator(mode="after")
    def validate_content_width(self) -> Self:
        page_width = (
            self.custom_width_mm
            if self.size == PaperSize.CUSTOM
            else PAPER_PAGE_SIZES_MM[self.size][0]
        )
        margin_mm = MARGIN_PRESETS_MM[self.margin]
        if page_width - (2 * margin_mm) + 1e-6 < MIN_CONTENT_WIDTH_MM:
            minimum_width = MIN_CONTENT_WIDTH_MM + (2 * margin_mm)
            raise ValueError(
                f"Lebar kertas minimal {minimum_width:g} mm untuk margin "
                f"{self.margin.value.title()} agar tabel rapor muat"
            )
        return self


class ReportPaperSettingsOut(BaseModel):
    size: PaperSize
    margin: PaperMargin
    custom_width_mm: float
    custom_height_mm: float
    page_width_mm: float
    page_height_mm: float
    margins_mm: dict[str, float]
    content_width_mm: float


class ERaporSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grading_mode: GradingMode
    paper: ReportPaperSettingsUpdate


class ERaporSettingsOut(BaseModel):
    academic_year_id: uuid.UUID
    academic_year_name: str
    grading_mode: GradingMode
    paper: ReportPaperSettingsOut
    draft_card_count: int
    is_configured: bool
    updated_at: datetime | None = None
    updated_by_name: str | None = None


class ERaporSettingsPreviewOut(BaseModel):
    draft_card_count: int
    final_card_count: int
    draft_cards_missing_kkm: int
    draft_cards_missing_final: int
    draft_cards_missing_components: int
    warnings: list[str] = Field(default_factory=list)


class ERaporSettingsAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_name: str | None = None
    action: str
    old_values: dict | None = None
    new_values: dict | None = None
    affected_draft_cards: int
    created_at: datetime


class PredicateThreshold(BaseModel):
    min: float
    label: str


class PredicateIntervalRule(BaseModel):
    type: str = "KKM_INTERVAL"
    rounding: str = "INTEGER_HALF_UP"


class PredicateRule(BaseModel):
    type: str = "KKM_OFFSET"
    a_offset: float
    b_offset: float
    c_offset: float
    fallback: list[PredicateThreshold] = Field(default_factory=list)
    interval_rule: PredicateIntervalRule | None = None


class ERaporProfile(BaseModel):
    school_name: str
    school_short_name: str | None = None
    school_logo_url: str | None = None
    school_address: str | None = None
    school_city: str | None = None
    school_npsn: str | None = None
    grading_mode: GradingMode
    predicates: list[dict[str, object]] = Field(default_factory=list)
    predicate_rule: PredicateRule
    batch_limit: int
    current_headmaster_name: str | None = None
    school_report_place: str | None = None
    paper: ReportPaperSettingsOut


class ERaporOverview(BaseModel):
    students: int
    cards: int
    finalized: int
    draft: int
    subjects_with_grades: int
    expected_subjects: int
    last_updated: datetime | None = None


class ERaporGradeContext(BaseModel):
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester: Semester
    rombel_id: uuid.UUID
    rombel_name: str
    subject_id: uuid.UUID
    subject_name: str
    graded_students: int
    last_updated_at: datetime | None = None


class ERaporGradeContextOut(BaseModel):
    items: list[ERaporGradeContext] = Field(default_factory=list)


class ERaporRombelOption(BaseModel):
    id: uuid.UUID
    name: str
    class_level: str | None = None
    academic_year_id: uuid.UUID | None = None
    is_homeroom: bool = False


class ERaporContextOut(BaseModel):
    role: Role
    teacher_id: uuid.UUID | None = None
    is_homeroom_teacher: bool = False
    is_subject_teacher: bool = False
    subject_names: list[str] = Field(default_factory=list)
    grading_mode: GradingMode
    predicate_rule: PredicateRule
    academic_years: list[AcademicYearOut] = Field(default_factory=list)
    rombels: list[ERaporRombelOption] = Field(default_factory=list)


class ERaporHomeroomRombel(BaseModel):
    id: uuid.UUID
    name: str
    class_level: str | None = None
    academic_year_id: uuid.UUID


class ERaporHomeroomContextOut(BaseModel):
    academic_years: list[AcademicYearOut] = Field(default_factory=list)
    rombels: list[ERaporHomeroomRombel] = Field(default_factory=list)


class ERaporHomeroomStudent(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    card_id: uuid.UUID | None = None
    status: ReportStatus | None = None
    rombel_conflict: bool = False
    sick_days: int = 0
    permission_days: int = 0
    absent_days: int = 0
    behavior_score: str | None = None
    diligence_score: str | None = None
    neatness_score: str | None = None
    homeroom_notes: str | None = None
    updated_at: datetime | None = None


class ERaporHomeroomUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID
    sick_days: int = Field(ge=0, le=365)
    permission_days: int = Field(ge=0, le=365)
    absent_days: int = Field(ge=0, le=365)
    behavior_score: str | None = Field(max_length=30)
    diligence_score: str | None = Field(max_length=30)
    neatness_score: str | None = Field(max_length=30)
    homeroom_notes: str | None = Field(max_length=2000)


class BatchPdfRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID
    student_ids: list[uuid.UUID] | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_student_ids(self) -> Self:
        if self.student_ids and len(set(self.student_ids)) != len(self.student_ids):
            raise ValueError("student_ids tidak boleh duplikat")
        return self


class BulkFinalizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID


class BulkFinalizeFailure(BaseModel):
    student_id: uuid.UUID
    student_name: str
    reason: str


class BulkFinalizeOut(BaseModel):
    finalized_count: int
    already_final_count: int
    failures: list[BulkFinalizeFailure] = Field(default_factory=list)
    message: str


class SessionMaterialUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    material: str | None = Field(default=None, max_length=5000)


class SessionDailyGradeEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    knowledge_score: float | None = Field(default=None, ge=0, le=100)
    skills_score: float | None = Field(default=None, ge=0, le=100)


class SessionDailyGradeBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entries: list[SessionDailyGradeEntry] = Field(default_factory=list, max_length=500)


class SessionDailyGradeStudent(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    knowledge_score: float | None = None
    skills_score: float | None = None
    card_status: ReportStatus | None = None
    grade_locked: bool = False


class SessionDailyGradesOut(BaseModel):
    session_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    is_open: bool
    can_edit: bool
    students: list[SessionDailyGradeStudent] = Field(default_factory=list)


class SessionDailyGradesSaved(BaseModel):
    saved_count: int
    cleared_count: int
    students: list[SessionDailyGradeStudent] = Field(default_factory=list)


class AcademicTermUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    semester: Semester
    start_date: date_type
    end_date: date_type

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("Tanggal selesai tidak boleh sebelum tanggal mulai")
        return self


class AcademicTermOut(BaseModel):
    id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester: Semester
    start_date: date_type
    end_date: date_type
    active_scheme_version: int | None = None
    active_scheme_id: uuid.UUID | None = None


class AssessmentSchemeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term_id: uuid.UUID
    include_daily: bool = True
    daily_weight: int = Field(default=30, ge=0, le=100)
    include_mid: bool = True
    mid_weight: int = Field(default=20, ge=0, le=100)
    include_exam: bool = True
    exam_weight: int = Field(default=40, ge=0, le=100)
    include_attendance: bool = True
    attendance_weight: int = Field(default=10, ge=0, le=100)
    good_threshold: float = Field(default=85, ge=0, le=100)
    attention_threshold: float = Field(default=75, ge=0, le=100)
    alpha_threshold: int = Field(default=3, ge=0, le=1000)
    late_threshold: int = Field(default=3, ge=0, le=1000)
    truancy_threshold: int = Field(default=2, ge=0, le=1000)

    @model_validator(mode="after")
    def validate_composition(self) -> Self:
        if not any((self.include_daily, self.include_mid, self.include_exam)):
            raise ValueError("Pilih minimal satu sumber akademik")
        if self.include_daily and self.daily_weight <= 0:
            raise ValueError("Bobot Nilai Harian harus lebih dari 0")
        if self.include_mid and self.mid_weight <= 0:
            raise ValueError("Bobot Nilai Mid Semester harus lebih dari 0")
        if self.include_exam and self.exam_weight <= 0:
            raise ValueError("Bobot Ujian Semester harus lebih dari 0")
        if self.include_attendance and self.attendance_weight <= 0:
            raise ValueError("Bobot Nilai Absensi harus lebih dari 0")
        if self.good_threshold <= self.attention_threshold:
            raise ValueError("Ambang baik harus lebih tinggi dari ambang perlu peningkatan")
        return self


class AssessmentSchemeOut(BaseModel):
    id: uuid.UUID
    term_id: uuid.UUID
    version: int
    is_active: bool
    include_daily: bool
    daily_weight: int
    include_mid: bool
    mid_weight: int
    include_exam: bool
    exam_weight: int
    include_attendance: bool
    attendance_weight: int
    good_threshold: float
    attention_threshold: float
    alpha_threshold: int
    late_threshold: int
    truancy_threshold: int
    created_by_name: str | None = None
    created_at: datetime


class AssessmentSchemeListOut(BaseModel):
    term: AcademicTermOut
    active: AssessmentSchemeOut | None = None
    versions: list[AssessmentSchemeOut] = Field(default_factory=list)


class ExamGradeEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    knowledge_score: float | None = Field(default=None, ge=0, le=100)
    skills_score: float | None = Field(default=None, ge=0, le=100)


class ExamGradeBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entries: list[ExamGradeEntry] = Field(default_factory=list, max_length=500)


class ExamGradeStudent(BaseModel):
    student_id: uuid.UUID
    full_name: str
    nisn: str | None = None
    card_status: ReportStatus | None = None
    grade_locked: bool = False
    knowledge_score: float | None = None
    skills_score: float | None = None


class ExamGradeMatrixOut(BaseModel):
    term_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester: Semester
    rombel_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    component: AssessmentComponent
    can_edit: bool = False
    students: list[ExamGradeStudent] = Field(default_factory=list)


class ExamGradeSaved(BaseModel):
    saved_count: int
    cleared_count: int
    students: list[ExamGradeStudent] = Field(default_factory=list)


class UASSummaryRow(BaseModel):
    rombel_id: uuid.UUID
    rombel_name: str
    subject_id: uuid.UUID
    subject_name: str
    student_count: int
    entered_count: int
    completion_percentage: int
    average_knowledge: float | None = None
    average_skills: float | None = None
    kkm: float
    below_kkm_count: int = 0


class StudentAchievementRow(BaseModel):
    student_id: uuid.UUID
    student_name: str
    rombel_id: uuid.UUID
    rombel_name: str
    average_knowledge: float | None = None
    average_skills: float | None = None
    assessed_subjects: int = 0
    incomplete_subjects: int = 0
    is_good: bool = False
    needs_improvement: bool = False


class StudentAttendanceRiskRow(BaseModel):
    student_id: uuid.UUID
    student_name: str
    rombel_id: uuid.UUID
    rombel_name: str
    alpha_days: int = 0
    late_sessions: int = 0
    truancy_days: int = 0
    recorded_sessions: int = 0
    needs_attention: bool = False


class AcademicDashboardOut(BaseModel):
    term: AcademicTermOut
    rombel_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    good_threshold: float
    attention_threshold: float
    alpha_threshold: int
    late_threshold: int
    truancy_threshold: int
    formula_active: bool = False
    uas_summary: list[UASSummaryRow] = Field(default_factory=list)
    students: list[StudentAchievementRow] = Field(default_factory=list)
    attendance: list[StudentAttendanceRiskRow] = Field(default_factory=list)


class AssessmentSchemePreviewOut(BaseModel):
    term_id: uuid.UUID
    normalized_weights: dict[str, float]
    draft_card_count: int
    final_card_count: int
    subjects_evaluated: int
    subjects_changed: int
    subjects_incomplete: int
    warnings: list[str] = Field(default_factory=list)
