Architecture & Database Schema Specification

1. Feature Specifications

Student Management (Manajemen Data Siswa): CRUD operations for student profiles, NISN, parents contact, photo upload, and status.

Student ID Card Printing (Cetak Kartu Pelajar):

Single & batch card preview and export (PDF / Browser Print).

Dynamic Barcode / QR Code generation based on student UUID (`id_siswa`) for quick attendance scanning; NISN remains an optional legacy lookup value.

Standard ID card printable layout (Front & Back design).

User Management (Manajemen User): Roles (Admin, Guru).

Teacher Management (Manajemen Guru): Teacher profiles are linked one-to-one to active GURU users and can be assigned multiple subjects.

Teacher Attendance (Absensi Guru): Guru absen datang sebelum mengajar dan absen pulang setelah jam mengajar terakhir lewat aplikasi mobile, hanya pada hari guru punya jadwal KBM dan hanya dari jaringan WiFi sekolah. Admin memantau lewat halaman Absensi Guru.

Face Attendance (Verifikasi Wajah): Admin merekam 1-5 template wajah per siswa langsung dari stream kamera (dengan fallback pilih foto) atau dari foto profil siswa. Saat sesi absensi KBM terbuka, guru dapat memotret satu wajah atau satu foto grup kelas; backend memakai OpenCV SFace/YuNet untuk mendeteksi wajah, mencocokkan embedding 128-d ke siswa aktif di rombel jadwal, lalu mencatat HADIR/TERLAMBAT setelah guru mengonfirmasi hasil grup. Hanya embedding yang disimpan (tidak ada foto wajah mentah); setiap pendaftaran/penghapusan template dicatat di `face_audit_logs`.

Subject Management (Manajemen Mata Pelajaran): Maintain subject codes and names, then assign them to teachers.

Classroom & Cohort Management (Manajemen Rombel): Grouping students by class and entry year/academic year.

Reusable Schedule Event Module:

KBM Schedule (Jadwal KBM): Routine weekly learning schedule per subject.

Exam Schedule (Jadwal Ujian): Mid-term and Final exams schedule (UTS/UAS).

Semester Schedule (Jadwal Semester): Academic calendar events, holidays, active school days.

Entry & Exit Config (Konfigurasi Jadwal Masuk/Pulang): Configurable thresholds for check-in/check-out time and late rules.

Attendance Records (Record Absensi):

Daily Check-in / Check-out (Absensi Masuk/Pulang)

Subject Attendance (Absensi Kelas per Matpel): setiap sesi absensi KBM disimpan per jadwal dan tanggal sehingga dua guru yang mengajar rombel sama pada hari yang sama tidak berbagi data.

Exam Attendance (Absensi Ujian)

Reporting & Export (Report Absensi): Summaries with filters (Date, Class, Student, Subject) and export capabilities (PDF & Excel).

School Configuration (Konfigurasi Sekolah): Admin-maintained school identity used by the app shell, login page, student/exam card PDFs, and E-Rapor. Covers name, short name, foundation name, accreditation status/number, address, city, NPSN, contact fields, logo, vision, mission, report place, and a date-ranged headmaster history. An open-ended headmaster record is the current headmaster; historical report cards snapshot the headmaster active on the report date.

E-Rapor (Laporan Hasil Belajar): Admin enters one report card per student per academic year and semester (Ganjil/Genap). The **KKM** template mirrors the school's current report: KKM, numeric score, score in words, achievement description, subject groups (Pilihan/Mulok), total/average/class rank, extracurriculars, personality aspects, attendance, homeroom notes, parent/headmaster/homeroom-teacher names and NIPs, place/date, and a headmaster snapshot. Extracurricular activities are maintained per academic year in Master Data; active activities for the report year are loaded into the editor and blank scores are allowed. The report place comes from School Configuration, the parent name from the Student master, and the report date from the finalization date. The KKM PDF uses one compact table with a consistent Helvetica body size; the spelled-score column stays on one line, while achievement descriptions wrap. Paper size, margin, and grading mode are configured per academic year in `erapor_settings`; there is no automatic A4 → F4 fallback. The Predikat column is derived from each subject's KKM (A ≥ KKM+10, B ≥ KKM, C ≥ KKM−10, D below, with fixed-threshold fallback when KKM is missing). K13 (knowledge/skills) and Kurikulum Merdeka modes remain available. Finalized cards are locked until reopened by an Admin. PDF exports are available per card and per class.

2. Monorepo Architecture Overview

+-----------------------------------------------------------------------+
|                              ROOT REPO                                |
|                                                                       |
|  +---------------------------+       +-----------------------------+  |
|  |       apps/frontend       |       |        apps/backend         |  |
|  |   (Next.js Pages Router)  |       |          (FastAPI)          |  |
|  |                           |       |                             |  |
|  | - Client Side Fetching    | <---> | - REST API                  |  |
|  | - react-to-print Cards    |       | - Card QR/PDF Generation    |  |
|  | - Mobile First UI         |       | - JWT & Role Auth           |  |
|  +---------------------------+       +--------------+--------------+  |
+-----------------------------------------------------|-----------------+
                                                      |
                                                      v
                                            +-------------------+
                                            | PostgreSQL DB     |
                                            +-------------------+


3. PostgreSQL Database ERD Schema

-- Users Table
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(50) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(20) CHECK (role IN ('ADMIN', 'GURU')) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Academic Years (Angkatan/Tahun Ajaran)
CREATE TABLE academic_years (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    year_name VARCHAR(20) NOT NULL, -- e.g. "2024/2025"
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Rombel / Classrooms
CREATE TABLE rombels (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(50) NOT NULL, -- e.g. "Kelas 7A"
    academic_year_id UUID REFERENCES academic_years(id) ON DELETE CASCADE,
    homeroom_teacher_id UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Students Table
CREATE TABLE students (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nisn VARCHAR(20) UNIQUE, -- Optional; students.id is the stable card QR/barcode payload
    full_name VARCHAR(100) NOT NULL,
    gender CHAR(1) CHECK (gender IN ('L', 'P')),
    rombel_id UUID REFERENCES rombels(id) ON DELETE SET NULL,
    parent_phone VARCHAR(20),
    photo_url VARCHAR(255), -- For Student ID Card photo
    qr_code_url VARCHAR(255), -- Path or string for card QR/Barcode scanning
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

Student photos are uploaded separately after the student profile is saved. The
`photo_url` column stores a protected API path; the backend validates and
re-encodes JPEG/PNG/WebP uploads and stores generated JPEG files under
`MEDIA_DIR/students`. Docker Compose persists `MEDIA_DIR` on the `student_photos`
named volume. Card previews fetch photos through the authenticated API, and PDF
generation reads the same managed files. No schema migration is required.

-- Teacher Profiles and Subject Assignment
CREATE TABLE teachers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    nip VARCHAR(30) UNIQUE,
    phone VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE subjects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(30) UNIQUE NOT NULL,
    name VARCHAR(100) UNIQUE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE teacher_subjects (
    teacher_id UUID REFERENCES teachers(id) ON DELETE CASCADE,
    subject_id UUID REFERENCES subjects(id) ON DELETE CASCADE,
    PRIMARY KEY (teacher_id, subject_id)
);

-- Reusable Schedule Events Base
CREATE TABLE exam_periods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year_id UUID NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    period_type VARCHAR(20) CHECK (period_type IN ('GANJIL', 'GENAP', 'MID_SEMESTER')) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (academic_year_id, period_type)
);

CREATE TABLE schedule_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(30) CHECK (event_type IN ('KBM', 'EXAM')) NOT NULL,
    title VARCHAR(100) NOT NULL,
    description TEXT,
    academic_year_id UUID NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    exam_period_id UUID REFERENCES exam_periods(id) ON DELETE RESTRICT,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    rombel_id UUID REFERENCES rombels(id) ON DELETE CASCADE,
    subject_id UUID REFERENCES subjects(id) ON DELETE RESTRICT,
    teacher_id UUID REFERENCES teachers(id) ON DELETE RESTRICT,
    schedule_date DATE, -- Required for EXAM; must be inside exam period range
    day_of_week INTEGER, -- Required for KBM: 0=Monday through 5=Saturday
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Entry and Exit Configuration
CREATE TABLE attendance_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    config_name VARCHAR(50) NOT NULL, -- e.g., "Hari Normal", "Jumat"
    check_in_start TIME NOT NULL,
    check_in_end TIME NOT NULL,
    check_out_start TIME NOT NULL,
    check_out_end TIME NOT NULL,
    late_threshold TIME NOT NULL,
    is_active BOOLEAN DEFAULT TRUE
);

-- Attendance Session (sesi absensi KBM yang dibuka guru; satu per jadwal per tanggal)
CREATE TABLE attendance_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    schedule_event_id UUID NOT NULL REFERENCES schedule_events(id) ON DELETE CASCADE,
    session_date DATE NOT NULL,
    opened_by UUID REFERENCES users(id) ON DELETE SET NULL,
    opened_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    closed_at TIMESTAMP WITH TIME ZONE,
    UNIQUE(schedule_event_id, session_date)
);

-- Daily Attendance (kehadiran siswa pada satu sesi jadwal KBM)
CREATE TABLE daily_attendances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID REFERENCES students(id) ON DELETE CASCADE,
    schedule_event_id UUID REFERENCES schedule_events(id) ON DELETE CASCADE, -- NULL hanya untuk data lama
    date DATE NOT NULL,
    check_in_time TIMESTAMP WITH TIME ZONE,
    check_out_time TIMESTAMP WITH TIME ZONE,
    status VARCHAR(20) CHECK (status IN ('HADIR', 'TERLAMBAT', 'IZIN', 'SAKIT', 'ALPA')) NOT NULL,
    notes TEXT,
    recording_source VARCHAR(10), -- NULL = manual/QR lama; 'FACE' = verifikasi wajah
    face_similarity DOUBLE PRECISION, -- cosine similarity saat dicatat lewat wajah
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, schedule_event_id, date)
);

-- Face Templates (embedding wajah siswa; foto mentah tidak disimpan)
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE student_faces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    embedding vector(128) NOT NULL, -- SFace 128-d, unit vector (L2)
    embedding_hash VARCHAR(64) NOT NULL, -- sha256 embedding float32, untuk deduplikasi
    model_name VARCHAR(50) NOT NULL DEFAULT 'sface',
    source VARCHAR(20) NOT NULL DEFAULT 'ADMIN_UPLOAD', -- ADMIN_UPLOAD | PHOTO_IMPORT
    quality JSON, -- det_score, bbox, pose, sharpness, brightness, ukuran gambar
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, embedding_hash)
);

CREATE INDEX ix_student_faces_student_id ON student_faces(student_id);
CREATE INDEX ix_student_faces_embedding_hnsw ON student_faces
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- Face Audit (jejak pendaftaran/penghapusan biometrik)
CREATE TABLE face_audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID REFERENCES students(id) ON DELETE SET NULL,
    student_name VARCHAR(100),
    action VARCHAR(20) NOT NULL, -- ENROLL | DELETE | PURGE | IMPORT_PROFILE
    actor_id UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_name VARCHAR(100),
    detail JSON,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_face_audit_logs_student_id ON face_audit_logs(student_id);
CREATE INDEX ix_face_audit_logs_created_at ON face_audit_logs(created_at);

Face templates store only normalized 128-dimensional SFace embeddings in a
pgvector column; the raw face photo is never persisted. Templates are capped per
student (`FACE_MAX_TEMPLATES_PER_STUDENT`, default 5), deduplicated by hash and
cosine similarity, and audited whenever an admin enrolls, deletes, or purges
them. Verification ranks students by their smallest cosine distance (never by
raw template rows), so a student with several templates is not rejected as
ambiguous. Only active students of the attendance session's rombel are candidates.

-- Teacher Attendance (datang / pulang guru, hanya pada hari ada jadwal KBM)
CREATE TABLE teacher_attendances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id UUID REFERENCES teachers(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    check_in_time TIMESTAMP WITH TIME ZONE,
    check_out_time TIMESTAMP WITH TIME ZONE,
    status VARCHAR(20) CHECK (status IN ('HADIR', 'TERLAMBAT', 'IZIN', 'SAKIT', 'ALPA')) NOT NULL,
    check_in_ip VARCHAR(45),
    check_out_ip VARCHAR(45),
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(teacher_id, date)
);

-- Event Attendance (Ujian)
CREATE TABLE event_attendances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    schedule_event_id UUID REFERENCES schedule_events(id) ON DELETE CASCADE,
    student_id UUID REFERENCES students(id) ON DELETE CASCADE,
    status VARCHAR(20) CHECK (status IN ('HADIR', 'IZIN', 'SAKIT', 'ALPA')) NOT NULL,
    notes TEXT,
    recorded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(schedule_event_id, student_id)
);

Exam cards use the student's stable UUID QR and are scoped to a rombel in the
selected exam period, not to an individual subject schedule. Each period belongs
to an academic year and has one type (GANJIL, GENAP, MID_SEMESTER) and a date
range. Subject schedules within that period select an exam supervisor and must
fall within the configured range. One card is valid across all subject schedules
in the period. Exam attendance is recorded once per student and schedule event;
the event's rombel determines participant eligibility. The event's teacher is
its exam supervisor and does not need an assignment to the event's subject.
Only that supervisor or an admin can view or record attendance; `recorded_by`
stores the supervisor's user account.


-- School Configuration (single tenant)
CREATE TABLE school_profiles (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    name VARCHAR(150) NOT NULL,
    short_name VARCHAR(50),
    address TEXT,
    city VARCHAR(100),
    npsn VARCHAR(20),
    vision TEXT,
    mission TEXT,
    logo_url VARCHAR(255),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Headmaster history; end_date NULL = current headmaster.
CREATE TABLE school_headmasters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    nip VARCHAR(30),
    start_date DATE NOT NULL,
    end_date DATE,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date IS NULL OR end_date >= start_date)
);
CREATE UNIQUE INDEX uq_school_headmasters_current
    ON school_headmasters ((true)) WHERE end_date IS NULL;

-- E-Rapor: one card per student, academic year, and semester.
CREATE TABLE report_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year_id UUID NOT NULL REFERENCES academic_years(id) ON DELETE RESTRICT,
    semester VARCHAR(10) NOT NULL CHECK (semester IN ('GANJIL', 'GENAP')),
    student_id UUID NOT NULL REFERENCES students(id) ON DELETE RESTRICT,
    rombel_id UUID NOT NULL REFERENCES rombels(id) ON DELETE RESTRICT,
    student_name VARCHAR(100) NOT NULL,
    nisn VARCHAR(20),
    rombel_name VARCHAR(50) NOT NULL,
    homeroom_teacher_name VARCHAR(100),
    headmaster_name VARCHAR(100),
    grading_mode VARCHAR(20) NOT NULL DEFAULT 'K13'
        CHECK (grading_mode IN ('K13', 'MERDEKA', 'KKM')),
    report_date DATE,
    status VARCHAR(10) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'FINAL')),
    homeroom_notes TEXT,
    sick_days INTEGER NOT NULL DEFAULT 0 CHECK (sick_days >= 0),
    permission_days INTEGER NOT NULL DEFAULT 0 CHECK (permission_days >= 0),
    absent_days INTEGER NOT NULL DEFAULT 0 CHECK (absent_days >= 0),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, academic_year_id, semester)
);
CREATE INDEX ix_report_cards_year_semester_rombel
    ON report_cards (academic_year_id, semester, rombel_id);
CREATE INDEX ix_report_cards_status ON report_cards (status);

CREATE TABLE report_card_subjects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_card_id UUID NOT NULL REFERENCES report_cards(id) ON DELETE CASCADE,
    subject_id UUID NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    subject_name VARCHAR(100) NOT NULL,
    knowledge_score NUMERIC(5,2) CHECK (knowledge_score BETWEEN 0 AND 100),
    skills_score NUMERIC(5,2) CHECK (skills_score BETWEEN 0 AND 100),
    final_score NUMERIC(5,2) CHECK (final_score BETWEEN 0 AND 100),
    predicate VARCHAR(2) CHECK (predicate IN ('A','B','C','D')),
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (report_card_id, subject_id)
);
CREATE INDEX ix_report_card_subjects_subject ON report_card_subjects (subject_id);


-- KKM report extensions (migration 0015)
ALTER TYPE grading_mode ADD VALUE 'KKM';
ALTER TABLE school_profiles
    ADD COLUMN foundation_name VARCHAR(150),
    ADD COLUMN accreditation_status VARCHAR(100),
    ADD COLUMN accreditation_number VARCHAR(100),
    ADD COLUMN website VARCHAR(255),
    ADD COLUMN email VARCHAR(255),
    ADD COLUMN phone VARCHAR(50),
    ADD COLUMN report_place VARCHAR(150);
ALTER TABLE students ADD COLUMN nis VARCHAR(30);
ALTER TABLE students ADD COLUMN parent_name VARCHAR(150);
CREATE UNIQUE INDEX uq_students_nis ON students (nis) WHERE nis IS NOT NULL;
ALTER TABLE rombels ADD COLUMN class_level VARCHAR(50);
ALTER TABLE subjects
    ADD COLUMN category VARCHAR(20) NOT NULL DEFAULT 'WAJIB',
    ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN default_kkm NUMERIC(5,2);
ALTER TABLE report_cards
    ADD COLUMN nis VARCHAR(30),
    ADD COLUMN class_level VARCHAR(50),
    ADD COLUMN parent_name VARCHAR(150),
    ADD COLUMN homeroom_teacher_nip VARCHAR(30),
    ADD COLUMN headmaster_nip VARCHAR(30),
    ADD COLUMN report_place VARCHAR(150),
    ADD COLUMN behavior_score VARCHAR(30),
    ADD COLUMN diligence_score VARCHAR(30),
    ADD COLUMN neatness_score VARCHAR(30);
ALTER TABLE report_card_subjects
    ADD COLUMN kkm NUMERIC(5,2),
    ADD COLUMN category VARCHAR(20) NOT NULL DEFAULT 'WAJIB',
    ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0;

-- Migration 0017: e-Rapor subject ordering
-- `subjects.sort_order` is the single source of subject order:
--   1 = Pendidikan Agama Islam dan Budi Pekerti
--   2 = Pend. Pancasila dan Kewarganegaraan
--   3 = Bahasa Indonesia
--   4 = Matematika
--   5 = Ilmu Pengetahuan Alam
--   6 = Ilmu Pengetahuan Sosial
--   7 = Bahasa Inggris
--   8 = Pendidikan Jasmani dan Kesehatan
--   9 = Bahasa Arab
--  10 = Informatika / Design Grafis
--  11 = Prakarya
--  12 = Ke-NWDI-an
--  13 = Ta’limul Muta’allim
-- Subjects outside the list start at 100 (after the canonical list).
ALTER TABLE subjects ALTER COLUMN sort_order SET DEFAULT 999;

-- Migration 0018: report paper settings
-- Defaults keep A4 output with the Normal 15 mm margin. `report_paper_width_mm`
-- and `report_paper_height_mm` only take effect when report_paper_size = 'CUSTOM'.
-- The API additionally requires the printable width to be at least 180 mm.
ALTER TABLE school_profiles
    ADD COLUMN report_paper_size VARCHAR(10) NOT NULL DEFAULT 'A4'
        CHECK (report_paper_size IN ('A4', 'F4', 'CUSTOM')),
    ADD COLUMN report_paper_width_mm NUMERIC(6,2) NOT NULL DEFAULT 210
        CHECK (report_paper_width_mm BETWEEN 200 AND 330),
    ADD COLUMN report_paper_height_mm NUMERIC(6,2) NOT NULL DEFAULT 297
        CHECK (report_paper_height_mm BETWEEN 200 AND 500),
    ADD COLUMN report_margin VARCHAR(10) NOT NULL DEFAULT 'NORMAL'
        CHECK (report_margin IN ('NORMAL', 'NARROW', 'MODERATE'));

-- Migration 0020: per-academic-year E-Rapor configuration.
CREATE TABLE erapor_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year_id UUID NOT NULL UNIQUE
        REFERENCES academic_years(id) ON DELETE CASCADE,
    report_paper_size VARCHAR(10) NOT NULL DEFAULT 'A4'
        CHECK (report_paper_size IN ('A4', 'F4', 'CUSTOM')),
    report_paper_width_mm NUMERIC(6,2) NOT NULL DEFAULT 210
        CHECK (report_paper_width_mm BETWEEN 200 AND 330),
    report_paper_height_mm NUMERIC(6,2) NOT NULL DEFAULT 297
        CHECK (report_paper_height_mm BETWEEN 200 AND 500),
    report_margin VARCHAR(10) NOT NULL DEFAULT 'NORMAL'
        CHECK (report_margin IN ('NORMAL', 'NARROW', 'MODERATE')),
    grading_mode grading_mode NOT NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE report_cards
    ADD COLUMN paper_size VARCHAR(10)
        CHECK (paper_size IS NULL OR paper_size IN ('A4','F4','CUSTOM')),
    ADD COLUMN paper_width_mm NUMERIC(6,2)
        CHECK (paper_width_mm IS NULL OR paper_width_mm BETWEEN 200 AND 330),
    ADD COLUMN paper_height_mm NUMERIC(6,2)
        CHECK (paper_height_mm IS NULL OR paper_height_mm BETWEEN 200 AND 500),
    ADD COLUMN paper_margin VARCHAR(10)
        CHECK (paper_margin IS NULL OR paper_margin IN ('NORMAL','NARROW','MODERATE'));

CREATE TABLE erapor_settings_audit (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year_id UUID NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    actor_id UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_name VARCHAR(100),
    action VARCHAR(20) NOT NULL DEFAULT 'UPDATE',
    old_values JSON,
    new_values JSON,
    affected_draft_cards INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE report_card_extracurriculars (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_card_id UUID NOT NULL REFERENCES report_cards(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    score VARCHAR(30),
    description VARCHAR(255),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Extracurricular master data (migration 0016)
CREATE TABLE extracurriculars (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year_id UUID NOT NULL
        REFERENCES academic_years(id) ON DELETE RESTRICT,
    name VARCHAR(150) NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_extracurriculars_year_name UNIQUE (academic_year_id, name)
);
CREATE INDEX ix_extracurriculars_academic_year_id
    ON extracurriculars (academic_year_id);

ALTER TABLE report_card_extracurriculars
    ADD COLUMN extracurricular_id UUID
        REFERENCES extracurriculars(id) ON DELETE SET NULL;
CREATE INDEX ix_report_card_extracurriculars_extracurricular_id
    ON report_card_extracurriculars (extracurricular_id);

-- Backfill: distinct historical names become master rows per academic year,
-- then report-card rows are linked. report_card_extracurriculars.name remains
-- a snapshot so historical prints survive master-data edits.

## Penilaian terpadu (migrasi 0025)

Detail aturan dan rumus ada di [penilaian-terpadu.md](penilaian-terpadu.md).

- `academic_terms`: satu baris per `(academic_year_id, semester)` dengan `start_date`/`end_date`. Tanggal tidak boleh tumpang tindih dengan periode lain. Absensi dan nilai harian di luar rentang tidak ikut dihitung.
- `assessment_schemes`: versi komposisi per `term_id`. Menyimpan centang dan bobot Harian/Mid/UAS/Absensi, ambang capaian dasbor, dan ambang kehadiran. Versi lama tetap dapat dibaca; versi aktif adalah sumber perhitungan untuk rapor DRAFT.
- `assessment_scores`: nilai Mid Semester atau Ujian Semester, unik per `(term_id, subject_id, student_id, component)`. Nilai Pengetahuan dan Keterampilan keduanya nullable dengan rentang 0–100.
- `session_daily_grades`: nilai harian unik per `(session_id, student_id)`, dengan dua nilai nullable. Baris dihapus saat kedua nilai dikosongkan.
- `attendance_sessions.material`, `material_updated_by`, `material_updated_at`: catatan pembelajaran per sesi.
- `report_card_subjects.assessment_scheme_id` dan `grade_breakdown`: snapshot versi dan rincian komponen yang dipakai saat rapor difinalisasi. Rapor FINAL tidak dihitung ulang.

Nilai rapor tidak lagi hanya bergantung pada input manual ketika skema aktif. Server menghitung:

```text
P = weighted(Harian P, Mid P, UAS P)
K = weighted(Harian K, Mid K, UAS K)
Akademik = mean(P, K)
Semester = weighted(Akademik, Absensi)
```

Rincian sumber, bobot, jumlah catatan, komponen hilang, dan hasil disimpan di `grade_breakdown` agar nilai dapat diaudit. `assessment_scores` dan `session_daily_grades` sengaja tidak menyimpan nilai akhir; perubahan sumber akan dihitung ulang untuk rapor DRAFT, sedangkan FINAL tetap memakai snapshot.
