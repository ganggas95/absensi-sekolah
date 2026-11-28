"""Basis fakta penelitian skripsi untuk repo absensi-sekolah.

Semua data statis diambil dari kode/konfigurasi pada snapshot repo. Data yang
belum diukur ditandai "Belum diukur" dan tidak boleh diganti dengan angka
rekaan saat dokumen dibangun.
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "apps" / "backend"
FRONTEND = ROOT / "apps" / "frontend"
DOCS = ROOT / "docs"
OUT = ROOT / "docs" / "skripsi"

STATUS_IMPLEMENTED = "Terimplementasi"
STATUS_WEB = "Terimplementasi (web)"
STATUS_PLANNED = "Direncanakan"
STATUS_NOT = "Belum diimplementasikan"
STATUS_DOC = "Dokumentasi internal"

# ---------------------------------------------------------------------------
# Snapshot
# ---------------------------------------------------------------------------


def _run(command: list[str]) -> str:
    try:
        return subprocess.check_output(
            command, cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return ""


def snapshot() -> dict[str, Any]:
    commit = _run(["git", "rev-parse", "--short", "HEAD"]) or "tidak tersedia"
    branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"]) or "tidak tersedia"
    dirty = _run(["git", "status", "--porcelain"])
    py_files = list(BACKEND.glob("app/**/*.py"))
    ts_files = [
        path
        for pattern in ("**/*.ts", "**/*.tsx", "**/*.css")
        for path in FRONTEND.glob(f"src/{pattern}")
    ]
    return {
        "commit": commit,
        "branch": branch,
        "dirty_count": len([line for line in dirty.splitlines() if line.strip()]),
        "backend_loc": sum(len(path.read_text(errors="ignore").splitlines()) for path in py_files),
        "frontend_loc": sum(len(path.read_text(errors="ignore").splitlines()) for path in ts_files),
        "pages": len(list((FRONTEND / "src" / "pages").rglob("*.tsx"))),
        "components": len(list((FRONTEND / "src" / "components").rglob("*.tsx"))),
        "hooks": len(list((FRONTEND / "src" / "hooks").glob("*.ts"))),
        "css_files": len(list((FRONTEND / "src" / "styles").glob("*.css"))),
        "migrations": len(list((BACKEND / "alembic" / "versions").glob("*.py"))),
        "pytest_functions": sum(
            len(re.findall(r"def test_[A-Za-z0-9_]+", path.read_text(errors="ignore")))
            for path in (BACKEND / "tests").glob("test_*.py")
        ),
        "frontend_unit_tests": sum(
            len(re.findall(r"\b(?:test|it)\(", path.read_text(errors="ignore")))
            for path in (FRONTEND / "src").rglob("*.test.ts")
        ),
        "playwright_tests": sum(
            len(re.findall(r"\btest\(", path.read_text(errors="ignore")))
            for path in (FRONTEND / "e2e").glob("*.spec.ts")
        ),
    }


# ---------------------------------------------------------------------------
# Route API (dibaca dari AST, bukan dari dokumentasi)
# ---------------------------------------------------------------------------


def _route_prefix(tree: ast.Module) -> str:
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
            continue
        func = node.value.func
        if not (isinstance(func, ast.Name) and func.id == "APIRouter"):
            continue
        for keyword in node.value.keywords:
            if keyword.arg == "prefix" and isinstance(keyword.value, ast.Constant):
                return str(keyword.value.value)
    return ""


def _depends_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Depends":
        if node.args and isinstance(node.args[0], ast.Name):
            return node.args[0].id
    return None


def _route_access(node: ast.FunctionDef) -> str:
    admin_markers = {"require_admin"}
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Call):
            for arg in decorator.args:
                if isinstance(arg, ast.List):
                    for item in arg.elts:
                        name = _depends_name(item)
                        if name in admin_markers:
                            return "Admin"
    for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d]:
        name = _depends_name(default)
        if name in admin_markers:
            return "Admin"
        if name == "current_user":
            return "Bearer"
    return "Bearer"


def extract_routes() -> list[dict[str, Any]]:
    routes: list[dict[str, Any]] = []
    for path in sorted((BACKEND / "app" / "api").glob("*.py")):
        if path.name == "__init__.py":
            continue
        source = path.read_text()
        tree = ast.parse(source)
        prefix = _route_prefix(tree)
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if not (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "router"
                ):
                    continue
                method = func.attr.upper()
                route_path = ""
                if decorator.args and isinstance(decorator.args[0], ast.Constant):
                    route_path = str(decorator.args[0].value)
                summary = ast.get_docstring(node) or node.name.replace("_", " ").capitalize()
                summary = summary.strip().splitlines()[0].strip().rstrip(".")
                routes.append(
                    {
                        "method": method,
                        "path": prefix + route_path,
                        "router": path.stem,
                        "function": node.name,
                        "summary": summary,
                        "access": _route_access(node),
                        "source": str(path.relative_to(ROOT)),
                    }
                )
    return routes


# ---------------------------------------------------------------------------
# Fitur
# ---------------------------------------------------------------------------

FEATURES: list[dict[str, str]] = [
    ("F-01", "Autentikasi", "Login username/password, access token JWT, refresh token dalam cookie HttpOnly", "Admin, Guru", "POST /auth/login", STATUS_IMPLEMENTED, "app/api/auth.py; app/security.py", "E2E auth; unit password"),
    ("F-02", "Autentikasi", "Perpanjangan sesi dan logout yang menghapus cookie refresh", "Admin, Guru", "POST /auth/refresh; POST /auth/logout", STATUS_IMPLEMENTED, "app/api/auth.py", "E2E auth"),
    ("F-03", "Akun", "Lihat/ubah profil sendiri dan ganti password", "Admin, Guru", "GET/PATCH /auth/me/profile; POST /auth/me/password", STATUS_IMPLEMENTED, "app/api/auth.py", "test_my_profile; test_change_password"),
    ("F-04", "Otorisasi", "RBAC Admin/Guru pada router dan dependency", "Admin, Guru", "Seluruh route terproteksi", STATUS_IMPLEMENTED, "app/deps.py", "test_feature_routes; E2E role access"),
    ("F-05", "Master data", "CRUD tahun ajaran dan status aktif", "Admin", "/management/academic-years", STATUS_IMPLEMENTED, "app/api/school.py", "E2E master data"),
    ("F-06", "Master data", "CRUD user Admin/Guru, status aktif, reset password", "Admin", "/management/users", STATUS_IMPLEMENTED, "app/api/users_teachers.py", "E2E master data"),
    ("F-07", "Master data", "CRUD profil guru dan penetapan mata pelajaran yang diampu", "Admin", "/management/teachers", STATUS_IMPLEMENTED, "app/api/users_teachers.py", "E2E master data"),
    ("F-08", "Master data", "CRUD mata pelajaran dan status aktif", "Admin", "/management/subjects", STATUS_IMPLEMENTED, "app/api/school.py", "E2E master data"),
    ("F-09", "Master data", "CRUD rombel, tahun ajaran, dan wali kelas", "Admin", "/management/rombels", STATUS_IMPLEMENTED, "app/api/school.py", "E2E master data"),
    ("F-10", "Master data", "CRUD siswa, NISN opsional, filter rombel/status/gender, pencarian", "Admin", "/management/students", STATUS_IMPLEMENTED, "app/api/students.py", "E2E siswa; test filter"),
    ("F-11", "Foto siswa", "Upload foto JPEG/PNG/WebP, validasi, re-encode, batas 5 MB, akses terlindungi", "Admin", "POST /management/students/{id}/photo", STATUS_IMPLEMENTED, "app/api/students.py; app/photo_storage.py", "test card preview"),
    ("F-12", "Jadwal", "Jadwal KBM mingguan per mapel/guru/rombel, termasuk rombel gabungan", "Admin", "/schedules/events (KBM)", STATUS_IMPLEMENTED, "app/api/schedules.py", "E2E jadwal"),
    ("F-13", "Jadwal", "Validasi konflik waktu per rombel dan per guru", "Admin", "POST/PUT /schedules/events", STATUS_IMPLEMENTED, "app/api/schedules.py", "test schedule conflict"),
    ("F-14", "Jadwal", "Jadwal istirahat per hari dan validasi irisan dengan KBM", "Admin", "/schedules/breaks", STATUS_IMPLEMENTED, "app/api/schedules.py", "E2E istirahat"),
    ("F-15", "Ujian", "Periode ujian GANJIL/GENAP/MID_SEMESTER dengan rentang tanggal", "Admin", "/schedules/exam-periods", STATUS_IMPLEMENTED, "app/api/schedules.py", "E2E periode ujian"),
    ("F-16", "Ujian", "Jadwal ujian per rombel, mapel, pengawas, dan tanggal dalam periode", "Admin", "/schedules/events (EXAM)", STATUS_IMPLEMENTED, "app/api/schedules.py", "E2E jadwal ujian"),
    ("F-17", "Absensi KBM", "Membuka sesi absensi untuk satu jadwal pada tanggal hari ini", "Guru, Admin", "POST /attendance/daily/sessions/open", STATUS_IMPLEMENTED, "app/api/attendance.py", "test_attendance_sessions"),
    ("F-18", "Absensi KBM", "Menutup dan membuka kembali sesi; record ditolak saat sesi tertutup", "Guru, Admin", "POST /attendance/daily/sessions/{id}/close", STATUS_IMPLEMENTED, "app/api/attendance.py", "test_attendance_sessions"),
    ("F-19", "Absensi KBM", "Mencatat kehadiran dari QR UUID siswa melalui sesi aktif", "Guru, Admin", "POST /attendance/daily/record", STATUS_IMPLEMENTED, "app/api/attendance.py", "test attendance; E2E"),
    ("F-20", "Absensi KBM", "Mencatat kehadiran dari NISN atau pilihan manual", "Guru, Admin", "POST /attendance/daily/record", STATUS_IMPLEMENTED, "app/api/attendance.py; app/services/attendance_records.py", "E2E absensi"),
    ("F-21", "Absensi KBM", "Status HADIR, TERLAMBAT, IZIN, SAKIT, ALPA; terlambat setelah 10 menit", "Guru, Admin", "POST /attendance/daily/record", STATUS_IMPLEMENTED, "app/services/attendance_records.py", "test late schedule"),
    ("F-22", "Absensi KBM", "Idempotensi scan ganda dan pengembalian already_recorded", "Guru, Admin", "POST /attendance/daily/record", STATUS_IMPLEMENTED, "app/services/attendance_records.py", "test idempotent"),
    ("F-23", "Absensi wajah", "Enrollment 1-5 template wajah dari kamera atau file", "Admin", "POST /management/students/{id}/faces/enroll", STATUS_IMPLEMENTED, "app/services/face_enrollment.py; app/core/face.py", "test_face_enrollment"),
    ("F-24", "Absensi wajah", "Enrollment dari foto profil siswa yang tersimpan", "Admin", "POST /management/students/{id}/faces/enroll-from-photo", STATUS_IMPLEMENTED, "app/services/face_enrollment.py", "test_face_enrollment"),
    ("F-25", "Absensi wajah", "Hapus satu template, purge semua template, dan audit log", "Admin", "DELETE /management/students/{id}/faces[/{face_id}]", STATUS_IMPLEMENTED, "app/services/face_enrollment.py", "test delete/purge"),
    ("F-26", "Absensi wajah", "Verifikasi satu wajah pada sesi terbuka dan pencatatan otomatis", "Guru, Admin", "POST /attendance/face/verify", STATUS_IMPLEMENTED, "app/services/face_attendance.py", "test_face_verify"),
    ("F-27", "Absensi wajah", "Preview semua wajah pada satu foto grup tanpa mencatat absensi", "Guru, Admin", "POST /attendance/face/verify-bulk", STATUS_IMPLEMENTED, "app/services/face_attendance.py", "test_face_bulk"),
    ("F-28", "Absensi wajah", "Scan frame kamera kecil secara periodik untuk halaman absensi wajah", "Guru, Admin", "POST /attendance/face/scan", STATUS_IMPLEMENTED, "app/api/attendance.py; app/services/face_attendance.py", "E2E face attendance"),
    ("F-29", "Absensi wajah", "Mencatat hasil bulk yang telah dikonfirmasi guru dalam satu transaksi", "Guru, Admin", "POST /attendance/face/record-bulk", STATUS_IMPLEMENTED, "app/services/face_attendance.py", "test_face_bulk"),
    ("F-30", "Absensi wajah", "Sandbox admin untuk menguji threshold/margin, kandidat, dan mode realtime", "Admin", "POST /management/face-test; /face-test/frame", STATUS_IMPLEMENTED, "app/services/face_testing.py", "test_face_testing"),
    ("F-31", "Absensi guru", "Check-in/check-out guru hanya dari jaringan sekolah dan hanya pada hari mengajar", "Guru", "/attendance/teacher/today, /check-in, /check-out", STATUS_IMPLEMENTED, "app/api/teacher_attendance.py; app/deps.py", "test_teacher_attendance"),
    ("F-32", "Absensi guru", "Rekap absensi guru dengan filter tanggal, guru, dan status", "Admin", "GET /attendance/teacher/records", STATUS_IMPLEMENTED, "app/api/teacher_attendance.py", "E2E absensi guru"),
    ("F-33", "Absensi ujian", "Daftar peserta dan pencatatan kehadiran ujian oleh pengawas/admin", "Guru, Admin", "GET /attendance/event/{id}; POST /attendance/event/record", STATUS_IMPLEMENTED, "app/api/attendance.py", "test exam attendance"),
    ("F-34", "Kartu", "Kartu pelajar CR80 dua sisi, QR UUID, single dan batch maksimum 500", "Admin", "/cards/preview, /export, /batch-print", STATUS_IMPLEMENTED, "app/services/student_cards.py; app/api/cards.py", "test_cards"),
    ("F-35", "Kartu", "Kartu peserta ujian per periode dan rombel, single dan batch", "Admin", "/cards/exams/*", STATUS_IMPLEMENTED, "app/services/student_cards.py; app/api/cards.py", "test_exam_cards"),
    ("F-36", "Laporan", "Laporan harian, KBM/kelas, dan ujian dengan filter serta ekspor PDF/XLSX", "Admin", "/reports/daily, /class, /exam (+/export)", STATUS_IMPLEMENTED, "app/api/reports.py", "test_reports"),
    ("F-37", "Dashboard", "Ringkasan jumlah siswa/user/rombel, kehadiran hari ini, dan log terbaru", "Admin", "GET /management/*; GET /attendance/daily", STATUS_IMPLEMENTED, "pages/admin.tsx", "E2E pages"),
    ("F-38", "Operasional", "Health check aplikasi dan status engine wajah", "Publik", "GET /health; GET /health/face", STATUS_IMPLEMENTED, "app/main.py", "test_health"),
    ("F-39", "UI", "UI mobile-first, modal filter, scanner QR/barcode, kamera, toast, target 44 px", "Admin, Guru", "Halaman web", STATUS_WEB, "src/components; src/pages; src/styles", "38 E2E; 15 unit"),
    ("F-40", "Rencana", "Aplikasi mobile React Native/Expo, CBT, liveness/anti-spoof, auto-close, offline", "—", "—", STATUS_PLANNED, "docs/prd-*.md; docs/rencana-fondasi-cbt.md", "Belum diuji"),
]

# ---------------------------------------------------------------------------
# Kebutuhan non-fungsional
# ---------------------------------------------------------------------------

NFRS: list[dict[str, str]] = [
    ("N-01", "Performa", "P95 scan wajah < 1,5 detik di jaringan sekolah; 1-2,5 FPS", STATUS_DOC, "PRD absensi wajah; perlu diukur"),
    ("N-02", "Performa", "P95 submit 30 siswa < 2 detik", STATUS_DOC, "PRD absensi wajah; perlu diukur"),
    ("N-03", "Throughput", "Frame scan <= 640 px, JPEG <= 250 KB, interval 250-300 ms", STATUS_IMPLEMENTED, "useAttendanceFaceScan.ts"),
    ("N-04", "Keamanan", "JWT, RBAC, CORS, validasi upload, trust proxy, HTTPS", STATUS_IMPLEMENTED, "security.py; deps.py; nginx"),
    ("N-05", "Privasi", "Hanya embedding 128-d yang disimpan; foto mentah tidak dipersist", STATUS_IMPLEMENTED, "core/face.py; face_attendance.md"),
    ("N-06", "Usability", "Target sentuh 44 px, label ARIA, kontras, pesan status", STATUS_IMPLEMENTED, "components; styles; E2E"),
    ("N-07", "Reliabilitas", "Idempotensi, transaksi, unique constraint, health check", STATUS_IMPLEMENTED, "attendance_records.py; models.py"),
    ("N-08", "Kompatibilitas", "Browser modern, Android/iOS, HTTPS untuk kamera", STATUS_IMPLEMENTED, "useCameraStream.ts; E2E Chromium"),
    ("N-09", "Maintainability", "Router per fitur, service layer, Pydantic v2, Alembic, TypeScript", STATUS_IMPLEMENTED, "apps/backend; apps/frontend"),
    ("N-10", "Portabilitas", "Docker Compose, nginx, PostgreSQL+pgvector, volume persisten", STATUS_IMPLEMENTED, "docker-compose.yml"),
    ("N-11", "Skalabilitas", "Target intranet satu sekolah; HNSW; concurrency inferensi 2", STATUS_IMPLEMENTED, "config.py; models.py"),
    ("N-12", "Auditabilitas", "face_audit_logs, recorded_by, timestamp, opened/closed_by", STATUS_IMPLEMENTED, "models.py"),
    ("N-13", "Lokalisasi", "Bahasa Indonesia, zona Asia/Makassar", STATUS_IMPLEMENTED, "attendance_records.py; reports.py"),
    ("N-14", "Aksesibilitas", "Label form, status teks, fokus, panduan kamera", STATUS_IMPLEMENTED, "components; E2E"),
]

# ---------------------------------------------------------------------------
# Algoritma
# ---------------------------------------------------------------------------

ALGORITHMS: list[dict[str, str]] = [
    ("A-01", "Decode & normalisasi gambar", "Byte gambar", "RGB terorientasi", "EXIF transpose; JPEG/PNG/WebP; maks 20 MP; re-encode", "core/face.py", "Gambar rusak/terlalu besar ditolak 422"),
    ("A-02", "Deteksi YuNet", "Frame BGR", "Bbox + 5 landmark + skor", "Resize cap det_size; NMS 0,3; top-k 5000; confidence 0,5", "core/face.py", "Wajah kecil/gelap tidak terdeteksi"),
    ("A-03", "Fallback rotasi", "Frame tanpa wajah", "Bbox terpetakan", "Rotasi 90/180/270 lalu petakan balik", "core/face.py", "Menambah latensi bila deteksi gagal"),
    ("A-04", "Quality gate", "Bbox + landmark", "Lolos/tolak + kualitas", "Bbox min; det score; yaw/roll; edge crop; variansi Laplacian; brightness", "core/face.py", "Ambang terlalu ketat menolak wajah sah"),
    ("A-05", "Embedding SFace", "Wajah teralign", "Vektor 128-d", "alignCrop 5 titik; feature; normalisasi L2", "core/face.py", "Perlu re-enrollment saat model berubah"),
    ("A-06", "Deduplikasi template", "Embedding baru + lama", "Simpan/tolak", "SHA-256 float32; cosine >= 0,99; maks 5 template", "face_enrollment.py", "Template mirip dianggap duplikat"),
    ("A-07", "Matching per siswa", "Embedding + kandidat", "Peringkat siswa", "Cosine distance; MIN per siswa; top-k HNSW", "face_attendance.py; models.py", "HNSW aproksimatif; fallback exact"),
    ("A-08", "Keputusan match", "Dua skor terbaik", "MATCHED/NO_MATCH/AMBIGUOUS", "Threshold 0,4; margin 0,05", "face_attendance.py", "Threshold perlu kalibrasi lapangan"),
    ("A-09", "Deduplikasi bulk", "Banyak wajah", "Satu wajah per siswa", "Pilih similarity tertinggi; sisanya DUPLICATE", "face_attendance.py", "Dua siswa kembar dapat ambigu"),
    ("A-10", "Status terlambat", "Waktu server + jadwal", "HADIR/TERLAMBAT", "now > start + 10 menit (Asia/Makassar)", "attendance_records.py", "Bergantung jam server"),
    ("A-11", "Idempotensi absensi", "Record berulang", "Record yang sama", "Unique constraint; commit; IntegrityError recovery", "attendance_records.py", "Race condition ditangani"),
    ("A-12", "State machine sesi", "Aksi buka/tutup", "Status sesi", "Belum ada -> dibuka -> ditutup -> dibuka kembali", "api/attendance.py", "Sesi tanggal lain ditolak"),
    ("A-13", "Konflik jadwal", "Dua event", "409/valid", "Irisan interval; rombel; guru; hari/tanggal; periode", "api/schedules.py", "Rombel gabungan menambah kompleksitas"),
    ("A-14", "Trust jaringan guru", "IP + header", "Diizinkan/ditolak", "CIDR; X-Real-IP hanya dari proxy; X-Device-IP hanya dari private peer", "deps.py", "Salah konfigurasi proxy menolak semua"),
    ("A-15", "Guidance kamera", "Frame video", "State panduan", "BlazeFace; prioritas state; histeresis 500/200/6000 ms", "frontend lib/face-guidance", "Detektor gagal -> fallback manual"),
    ("A-16", "Scan loop", "Video", "Frame + FPS", "640 px; JPEG 0,65; 300 ms; satu in-flight; pause hidden", "useAttendanceFaceScan.ts", "Latensi jaringan memengaruhi FPS"),
    ("A-17", "QR & PDF", "Data siswa", "PDF/QR", "QR error correction H + logo; CR80 85,6 x 53,98 mm", "services/student_cards.py", "Cetak fisik perlu kalibrasi"),
    ("A-18", "Laporan", "Filter", "Tabel + ringkasan", "Query filter; agregasi status; ReportLab/openpyxl", "api/reports.py", "Hanya record tercatat, bukan inferensi alpa"),
    ("A-19", "Autentikasi", "Kredensial", "Token", "bcrypt; JWT HS256; access 30 menit; refresh 7 hari", "security.py; auth.py", "Token di localStorage rentan XSS"),
]

# ---------------------------------------------------------------------------
# Tech stack
# ---------------------------------------------------------------------------

STACK: list[dict[str, str]] = [
    ("Backend", "Python", "3.12", "Runtime API"),
    ("Backend", "FastAPI", "0.115.6", "Framework REST"),
    ("Backend", "Uvicorn", "0.34.0", "ASGI server"),
    ("Backend", "SQLAlchemy", "2.0.36", "ORM"),
    ("Backend", "psycopg", "3.2.3", "Driver PostgreSQL"),
    ("Backend", "Alembic", "1.14.0", "Migrasi skema"),
    ("Backend", "Pydantic / pydantic-settings", "v2 / 2.7.1", "Validasi & konfigurasi"),
    ("Backend", "python-jose", "3.3.0", "JWT"),
    ("Backend", "passlib + bcrypt", "1.7.4 / 4.0.1", "Hash password"),
    ("Backend", "OpenCV headless", "4.10.0.84", "YuNet + SFace"),
    ("Backend", "NumPy", "1.26.4", "Operasi vektor/gambar"),
    ("Backend", "qrcode", "8.0", "QR SVG/data URL"),
    ("Backend", "ReportLab", "4.2.5", "PDF kartu & laporan"),
    ("Backend", "openpyxl", "3.1.5", "Ekspor XLSX"),
    ("Backend", "Pillow", "13.0.0", "Decode/re-encode gambar"),
    ("Database", "PostgreSQL", "16", "Database relasional"),
    ("Database", "pgvector", "image pgvector/pgvector:pg16", "Kolom vector 128-d"),
    ("Database", "HNSW", "m=16, ef_construction=64", "Index cosine"),
    ("Frontend", "Next.js", "16.4.5 (Pages Router)", "Framework UI/SSR shell"),
    ("Frontend", "React", "18.3.1", "UI runtime"),
    ("Frontend", "TypeScript", "5.9.3", "Type safety"),
    ("Frontend", "TanStack Query", "5.105.0", "Server state"),
    ("Frontend", "Axios", "1.21.0", "HTTP client"),
    ("Frontend", "Tailwind CSS", "3.4.19", "Utility styling"),
    ("Frontend", "Lucide React", "1.65.0", "Ikon"),
    ("Frontend", "MediaPipe Tasks Vision", "1.2.3", "BlazeFace on-device"),
    ("Frontend", "ZXing Browser", "0.1.5", "Scan QR/barcode"),
    ("Infra", "Docker Compose", "Compose v2", "Orkestrasi layanan"),
    ("Infra", "nginx", "stable-alpine", "Reverse proxy/static"),
    ("Infra", "GitHub Actions", "—", "CI backend & E2E"),
    ("Testing", "pytest", "8.3.4", "Unit/integration backend"),
    ("Testing", "httpx", "0.28.1", "Test client"),
    ("Testing", "Vitest", "3.2.4", "Unit frontend"),
    ("Testing", "Playwright", "1.64.1", "E2E Chromium"),
    ("Tooling", "Black", "25.1.0", "Formatter Python"),
    ("Tooling", "JupyterLab", "4.4.1", "Notebook eksperimen"),
]

# ---------------------------------------------------------------------------
# Entitas data
# ---------------------------------------------------------------------------

ENTITIES: list[dict[str, str]] = [
    ("users", "id, username, hashed_password, full_name, role, is_active", "1-N teacher; 1-N audit", "Akun Admin/Guru"),
    ("academic_years", "id, year_name, is_active", "1-N rombel, schedule_event", "Tahun ajaran"),
    ("rombels", "id, name, academic_year_id, homeroom_teacher_id", "N-1 academic_year; 1-N student", "Kelompok belajar"),
    ("students", "id, nisn, full_name, gender, rombel_id, photo_url, is_active", "N-1 rombel; 1-N face/attendance", "Data siswa"),
    ("teachers", "id, user_id, nip, phone, is_active", "1-1 user; N-N subject", "Profil guru"),
    ("subjects", "id, code, name, is_active", "N-N teacher", "Mata pelajaran"),
    ("teacher_subjects", "teacher_id, subject_id", "PK gabungan", "Assignment mapel"),
    ("exam_periods", "id, academic_year_id, period_type, start_date, end_date", "1-N schedule_event", "Periode ujian"),
    ("schedule_events", "id, event_type, title, academic_year_id, rombel_id, subject_id, teacher_id, day_of_week, schedule_date, start_time, end_time", "1-N session/attendance", "Jadwal KBM/ujian"),
    ("schedule_event_rombels", "schedule_event_id, rombel_id", "PK gabungan", "Rombel gabungan"),
    ("schedule_breaks", "id, day_of_weeks, start_time, end_time", "—", "Jadwal istirahat"),
    ("attendance_configs", "id, config_name, check_in/out window, late_threshold", "—", "Konfigurasi waktu"),
    ("attendance_sessions", "id, schedule_event_id, session_date, opened_by, opened_at, closed_by, closed_at", "unique(schedule,date)", "Sesi absensi KBM"),
    ("daily_attendances", "id, student_id, schedule_event_id, date, check_in_time, check_out_time, status, recording_source, face_similarity", "unique(student,schedule,date)", "Absensi siswa"),
    ("student_faces", "id, student_id, embedding vector(128), embedding_hash, model_name, quality", "unique(student,hash); HNSW", "Template wajah"),
    ("face_audit_logs", "id, student_id, student_name, action, actor_id, detail", "—", "Audit biometrik"),
    ("teacher_attendances", "id, teacher_id, date, check_in_time, check_out_time, status, ip", "unique(teacher,date)", "Absensi guru"),
    ("event_attendances", "id, schedule_event_id, student_id, status, recorded_by", "unique(event,student)", "Absensi ujian"),
]

# ---------------------------------------------------------------------------
# Skenario uji black-box
# ---------------------------------------------------------------------------

BLACKBOX: list[dict[str, str]] = [
    ("BB-01", "Autentikasi", "Login kredensial valid", "200, access token, cookie refresh", "E2E auth"),
    ("BB-02", "Autentikasi", "Login password salah", "401, pesan generik", "E2E auth"),
    ("BB-03", "Otorisasi", "Guru membuka endpoint admin", "403", "E2E role access"),
    ("BB-04", "Master data", "Tambah/ubah/hapus siswa", "Data tersimpan dan tampil", "E2E master data"),
    ("BB-05", "Master data", "Upload foto valid", "200, foto dapat dipratinjau", "test card preview"),
    ("BB-06", "Master data", "Upload file bukan gambar", "422", "E2E upload"),
    ("BB-07", "Jadwal", "Buat jadwal bentrok rombel", "409", "test conflict"),
    ("BB-08", "Jadwal", "Buat jadwal ujian di luar periode", "422", "test exam"),
    ("BB-09", "Sesi", "Buka sesi untuk jadwal hari ini", "200, is_open=true", "test_attendance_sessions"),
    ("BB-10", "Sesi", "Buka sesi untuk jadwal bukan hari ini", "422", "test_attendance_sessions"),
    ("BB-11", "Sesi", "Catat saat sesi tertutup", "422", "test closed session"),
    ("BB-12", "Absensi", "Scan QR UUID siswa", "200, HADIR", "E2E absensi"),
    ("BB-13", "Absensi", "Scan NISN siswa", "200, HADIR", "E2E absensi"),
    ("BB-14", "Absensi", "Scan ganda pada sesi sama", "already_recorded=true", "test idempotent"),
    ("BB-15", "Absensi", "Scan setelah toleransi 10 menit", "TERLAMBAT", "test late"),
    ("BB-16", "Absensi", "Siswa di luar rombel jadwal", "422", "test scope"),
    ("BB-17", "Wajah", "Enrollment 1 foto valid", "201/200, template bertambah", "test enrollment"),
    ("BB-18", "Wajah", "Enrollment foto tanpa wajah", "422", "test enrollment"),
    ("BB-19", "Wajah", "Enrollment melebihi 5 template", "422", "test max template"),
    ("BB-20", "Wajah", "Verifikasi wajah cocok", "200, matched=true, tercatat", "test verify"),
    ("BB-21", "Wajah", "Verifikasi wajah tidak dikenal", "200, NO_MATCH", "test no match"),
    ("BB-22", "Wajah", "Dua kandidat mirip", "200, AMBIGUOUS", "test ambiguous"),
    ("BB-23", "Wajah", "Preview grup tidak mencatat", "record count tetap", "test bulk"),
    ("BB-24", "Wajah", "Record-bulk siswa terpilih", "recorded_count sesuai", "test bulk record"),
    ("BB-25", "Guru", "Check-in dari luar jaringan sekolah", "403", "test network"),
    ("BB-26", "Guru", "Check-in setelah jam kelas terakhir", "422", "test teacher"),
    ("BB-27", "Guru", "Check-out sebelum kelas terakhir selesai", "422", "test teacher"),
    ("BB-28", "Ujian", "Pengawas mencatat peserta", "200, tercatat", "test exam attendance"),
    ("BB-29", "Kartu", "Ekspor PDF kartu pelajar", "200, PDF tidak kosong", "test cards"),
    ("BB-30", "Laporan", "Filter laporan dan ekspor XLSX", "200, file sesuai filter", "test reports"),
]

# ---------------------------------------------------------------------------
# Documentation drift (temuan verifikasi)
# ---------------------------------------------------------------------------

DRIFT: list[dict[str, str]] = [
    ("AGENTS.md", "Menyebut react-to-print dan weasyprint", "Tidak ada di package.json/requirements; PDF dibuat dengan ReportLab", "Jangan mengklaim cetak client-side/WeasyPrint"),
    ("README.md", "Menyebut nginx HTTPS pada port 443", "nginx/default.conf saat ini listen 80; blok TLS dikomentari", "Deployment aktual belum divalidasi HTTPS"),
    ("README.md", "Menyebut PDF kartu memakai inisial sampai foto tersedia", "student_cards.py memakai foto jika file ada, fallback inisial", "Kemampuan foto sudah ada"),
    ("docs/fastapi_endpoints_specification.md", "Menyebut GET /cards/qrcode/{nisn}", "Tidak ada route tersebut; QR dibuat di preview/PDF", "Spesifikasi perlu diperbarui"),
    ("docs/ANALISIS_InsightFace.md", "Menganalisis InsightFace 512-d", "Kode aktif memakai SFace 128-d; InsightFace legacy", "Dokumen bersifat historis"),
    ("README.md", "Status MVP menyebut kartu/laporan/wajah belum selesai", "Route dan halaman sudah ada; 38 E2E", "Status MVP usang"),
    ("AGENTS.md", "Menyebut architecture-and-schema.md di root", "Berkas aktual ada di docs/architecture_and_database_schema.md", "Path dokumentasi berbeda"),
]

# ---------------------------------------------------------------------------
# Judul
# ---------------------------------------------------------------------------

TITLES: list[dict[str, str]] = [
    ("1", "Rancang Bangun Sistem Informasi Absensi Siswa Berbasis Web Mobile dengan Verifikasi Wajah Menggunakan YuNet dan SFace (Studi Kasus: SMPI Bina Cendekia Aqwam)", "R&D/prototype + evaluasi akurasi & usability", "TI/SI", "Utama: artefak lengkap, ada komponen algoritma dan pengguna nyata"),
    ("2", "Implementasi dan Evaluasi Verifikasi Wajah YuNet-SFace pada Sesi Absensi KBM Berbasis Web", "Eksperimen algoritma", "TI", "Fokus akurasi; risiko data wajah terbatas"),
    ("3", "Pengembangan Sistem Absensi Terpadu Guru dan Siswa Berbasis Web Mobile dengan Sesi KBM dan Verifikasi Wajah", "R&D sistem informasi", "SI", "Fokus proses bisnis; komponen algoritma lebih ringan"),
    ("4", "Analisis Akurasi dan Latensi Verifikasi Wajah Siswa Menggunakan SFace pada Kondisi Pencahayaan Kelas", "Eksperimen kuantitatif", "TI", "Butuh dataset terkontrol dan izin penelitian"),
    ("5", "Perancangan Sistem Absensi Wajah Siswa Berbasis Web yang Memenuhi Prinsip Pelindungan Data Pribadi", "Desain + audit privasi", "TI/SI", "Fokus UU PDP; butuh kajian hukum"),
    ("6", "Evaluasi Usability dan Kinerja Sistem Absensi Wajah Mobile-First dengan SUS dan FAR/FRR", "Evaluasi HCI + kinerja", "SI/TI", "Butuh responden guru dan metrik akurasi"),
]

# ---------------------------------------------------------------------------
# Buku referensi (30+)
# ---------------------------------------------------------------------------

BOOKS: list[dict[str, str]] = [
    ("B-01", "Pressman, R. S., & Maxim, B. R. (2020). Software engineering: A practitioner's approach (9th ed.). McGraw-Hill Education.", "RPL", "Kerangka proses, kualitas, dan pengujian perangkat lunak", "BAB II, III", "Inti"),
    ("B-02", "Sommerville, I. (2016). Software engineering (10th ed.). Pearson.", "RPL", "Rekayasa kebutuhan, arsitektur, dan evolusi sistem", "BAB II, III", "Inti"),
    ("B-03", "Rosa A. S., & Shalahuddin, M. (2018). Rekayasa perangkat lunak terstruktur dan berorientasi objek. Informatika.", "RPL", "Model proses dan pemodelan UML dalam konteks Indonesia", "BAB II, III", "Inti"),
    ("B-04", "Fowler, M. (2018). Refactoring: Improving the design of existing code (2nd ed.). Addison-Wesley.", "RPL", "Kualitas desain dan perbaikan kode", "BAB IV", "Pendukung"),
    ("B-05", "Newman, S. (2021). Building microservices: Designing fine-grained systems (2nd ed.). O'Reilly Media.", "Arsitektur", "Batas layanan dan desain API", "BAB II, IV", "Pendukung"),
    ("B-06", "Kleppmann, M. (2017). Designing data-intensive applications. O'Reilly Media.", "Data", "Konsistensi, indeks, dan pemrosesan data", "BAB II, IV", "Pendukung"),
    ("B-07", "Lubanovic, B. (2023). FastAPI: Modern Python web development. O'Reilly Media.", "Backend", "Praktik FastAPI, Pydantic, dan async", "BAB III, IV", "Inti"),
    ("B-08", "Ramalho, L. (2022). Fluent Python (2nd ed.). O'Reilly Media.", "Python", "Idiom Python dan performa", "BAB IV", "Pendukung"),
    ("B-09", "Gonzalez, R. C., & Woods, R. E. (2018). Digital image processing (4th ed.). Pearson.", "Vision", "Operasi citra, filter, dan Laplacian", "BAB II", "Inti"),
    ("B-10", "Szeliski, R. (2022). Computer vision: Algorithms and applications (2nd ed.). Springer.", "Vision", "Pipeline visi komputer dan evaluasi", "BAB II", "Inti"),
    ("B-11", "Goodfellow, I., Bengio, Y., & Courville, A. (2016). Deep learning. MIT Press.", "DL", "Dasar CNN dan representasi pembelajaran", "BAB II", "Inti"),
    ("B-12", "Li, S. Z., & Jain, A. K. (Eds.). (2011). Handbook of face recognition (2nd ed.). Springer.", "Biometrik", "Deteksi, alignment, dan pengenalan wajah", "BAB II", "Inti"),
    ("B-13", "Bolle, R. M., Connell, J. H., Pankanti, S., Ratha, N. K., & Senior, A. W. (2004). Guide to biometrics. Springer.", "Biometrik", "FAR, FRR, EER, dan evaluasi biometrik", "BAB II, III", "Inti"),
    ("B-14", "Kaehler, A., & Bradski, G. (2019). Learning OpenCV 4: Computer vision with Python 3. O'Reilly Media.", "Vision", "Praktik OpenCV dan pemrosesan frame", "BAB III, IV", "Pendukung"),
    ("B-15", "Géron, A. (2022). Hands-on machine learning with Scikit-Learn, Keras, and TensorFlow (3rd ed.). O'Reilly Media.", "ML", "Alur eksperimen dan evaluasi model", "BAB III", "Pendukung"),
    ("B-16", "Kendall, K. E., & Kendall, J. E. (2019). Systems analysis and design (10th ed.). Pearson.", "SI", "Analisis kebutuhan dan desain sistem informasi", "BAB II, III", "Pendukung"),
    ("B-17", "Wroblewski, L. (2011). Mobile first. A Book Apart.", "HCI", "Prinsip mobile-first", "BAB II", "Inti"),
    ("B-18", "Krug, S. (2014). Don't make me think, revisited (3rd ed.). New Riders.", "HCI", "Usability praktis", "BAB II", "Pendukung"),
    ("B-19", "Nielsen, J. (1994). Usability engineering. Morgan Kaufmann.", "HCI", "Metode evaluasi usability", "BAB II, III", "Pendukung"),
    ("B-20", "Sauro, J., & Lewis, J. R. (2016). Quantifying the user experience (2nd ed.). Morgan Kaufmann.", "HCI", "Analisis SUS dan statistik UX", "BAB III, IV", "Inti"),
    ("B-21", "Rubin, J., & Chisnell, D. (2008). Handbook of usability testing (2nd ed.). Wiley.", "HCI", "Rencana dan pelaksanaan usability test", "BAB III", "Pendukung"),
    ("B-22", "Field, A. (2018). Discovering statistics using IBM SPSS Statistics (5th ed.). SAGE.", "Statistik", "Uji normalitas, t-test, dan pelaporan", "BAB III", "Pendukung"),
    ("B-23", "Sugiyono. (2019). Metode penelitian kuantitatif, kualitatif, dan R&D. Alfabeta.", "Metodologi", "R&D dan validasi produk", "BAB III", "Inti"),
    ("B-24", "Arikunto, S. (2019). Prosedur penelitian: Suatu pendekatan praktik. Rineka Cipta.", "Metodologi", "Prosedur dan instrumen penelitian", "BAB III", "Pendukung"),
    ("B-25", "Siregar, S. (2017). Metode penelitian kuantitatif. Kencana.", "Metodologi", "Analisis data kuantitatif", "BAB III", "Pendukung"),
    ("B-26", "Montgomery, D. C. (2017). Design and analysis of experiments (9th ed.). Wiley.", "Statistik", "Desain eksperimen faktorial", "BAB III", "Pendukung"),
    ("B-27", "Dalman. (2016). Keterampilan menulis. Rajawali Pers.", "Penulisan", "Penulisan karya ilmiah", "BAB I-V", "Pendukung"),
    ("B-28", "Jogiyanto, H. M. (2005). Analisis dan desain sistem informasi. Andi.", "SI", "Analisis sistem informasi klasik", "BAB II", "Pendukung"),
    ("B-29", "Kadir, A. (2014). Pengenalan sistem informasi (Ed. rev.). Andi.", "SI", "Konsep dasar sistem informasi", "BAB II", "Pendukung"),
    ("B-30", "Nugroho, A. (2010). Rekayasa perangkat lunak berorientasi objek dengan metode USDP. Andi.", "RPL", "Pemodelan berorientasi objek", "BAB III", "Pendukung"),
    ("B-31", "Sholiq. (2006). Pemodelan sistem informasi berorientasi objek dengan UML. Graha Ilmu.", "RPL", "UML untuk skripsi sistem informasi", "BAB III", "Pendukung"),
    ("B-32", "Al-Bahra bin Ladjamudin. (2005). Analisis dan desain sistem informasi. Graha Ilmu.", "SI", "Perancangan sistem informasi", "BAB III", "Pendukung"),
    ("B-33", "Sutabri, T. (2012). Analisis sistem informasi. Andi.", "SI", "Analisis sistem informasi", "BAB II", "Pendukung"),
    ("B-34", "American Psychological Association. (2020). Publication manual of the American Psychological Association (7th ed.). https://doi.org/10.1037/0000165-000", "Penulisan", "Aturan sitasi dan daftar pustaka", "Seluruh", "Inti"),
    ("B-35", "Badan Pengembangan dan Pembinaan Bahasa. (2022). Ejaan Bahasa Indonesia yang Disempurnakan edisi V. Kemendikbudristek.", "Penulisan", "EYD V", "Seluruh", "Inti"),
]

# ---------------------------------------------------------------------------
# Referensi lengkap
# ---------------------------------------------------------------------------

ARTICLE_REFS = [
    "Zhong, Y., Deng, W., Hu, J., Zhao, D., Li, X., & Wen, D. (2021). SFace: Sigmoid-constrained hypersphere loss for robust face recognition. IEEE Transactions on Image Processing, 30, 2587-2598. https://doi.org/10.1109/TIP.2020.3048632",
    "Wu, W., Peng, H., & Yu, S. (2023). YuNet: A tiny millisecond-level face detector. Machine Intelligence Research, 20(5), 656-665. https://doi.org/10.1007/s11633-023-1423-y",
    "Malkov, Y. A., & Yashunin, D. A. (2020). Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs. IEEE Transactions on Pattern Analysis and Machine Intelligence, 42(4), 824-836. https://doi.org/10.1109/TPAMI.2018.2889473",
    "Deng, J., Guo, J., Xue, N., & Zafeiriou, S. (2019). ArcFace: Additive angular margin loss for deep face recognition. Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition, 4690-4699. https://doi.org/10.1109/CVPR.2019.00482",
    "Schroff, F., Kalenichenko, D., & Philbin, J. (2015). FaceNet: A unified embedding for face recognition and clustering. Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition, 815-823. https://doi.org/10.1109/CVPR.2015.7298682",
    "Bazarevsky, V., Kartynnik, Y., Vakunov, A., Raveendran, K., & Grundmann, M. (2019). BlazeFace: Sub-millisecond neural face detection on mobile GPUs. arXiv. https://doi.org/10.48550/arXiv.1907.05047",
    "Lugaresi, C., Tang, J., Nash, H., McClanahan, C., Uboweja, E., Hays, M., Zhang, F., Chang, C.-L., Yong, M. G., Lee, J., Chang, W.-T., Hua, W., Georg, M., & Grundmann, M. (2019). MediaPipe: A framework for building perception pipelines. arXiv. https://doi.org/10.48550/arXiv.1906.08172",
    "Jain, A. K., Ross, A., & Prabhakar, S. (2004). An introduction to biometric recognition. IEEE Transactions on Circuits and Systems for Video Technology, 14(1), 4-20. https://doi.org/10.1109/TCSVT.2003.818349",
    "Kortli, Y., Jridi, M., Al Falou, A., & Atri, M. (2020). Face recognition systems: A survey. Sensors, 20(2), 342. https://doi.org/10.3390/s20020342",
    "Adjabi, I., Ouahabi, A., Benzaoui, A., & Taleb-Ahmed, A. (2020). Past, present, and future of face recognition: A review. Electronics, 9(8), 1188. https://doi.org/10.3390/electronics9081188",
    "Wang, M., & Deng, W. (2021). Deep face recognition: A survey. Neurocomputing, 429, 215-244. https://doi.org/10.1016/j.neucom.2020.10.081",
    "Pech-Pacheco, J. L., Cristóbal, G., Chamorro-Martínez, J., & Fernández-Valdivia, J. (2000). Diatom autofocusing in brightfield microscopy: A comparative study. Proceedings of the 15th International Conference on Pattern Recognition, 3, 314-317. https://doi.org/10.1109/ICPR.2000.903548",
    "Grother, P., Ngan, M., & Hanaoka, K. (2019). Face Recognition Vendor Test (FRVT) part 3: Demographic effects (NISTIR 8280). National Institute of Standards and Technology. https://doi.org/10.6028/NIST.IR.8280",
    "Brooke, J. (1996). SUS: A quick and dirty usability scale. In P. W. Jordan, B. Thomas, B. A. Weerdmeester, & A. L. McClelland (Eds.), Usability evaluation in industry (pp. 189-194). Taylor & Francis.",
    "Bangor, A., Kortum, P. T., & Miller, J. T. (2008). An empirical evaluation of the System Usability Scale. International Journal of Human-Computer Interaction, 24(6), 574-594. https://doi.org/10.1080/10447310802205776",
    "Lewis, J. R. (2018). The System Usability Scale: Past, present, and future. International Journal of Human-Computer Interaction, 34(7), 577-590. https://doi.org/10.1080/10447318.2018.1455307",
    "OWASP Foundation. (2021). OWASP Top 10:2021. https://owasp.org/Top10/",
    "OWASP Foundation. (2025). OWASP Application Security Verification Standard 5.0.0. https://owasp.org/www-project-application-security-verification-standard/",
    "International Organization for Standardization. (2018). Ergonomics of human-system interaction - Part 11: Usability: Definitions and concepts (ISO 9241-11:2018). ISO.",
    "International Organization for Standardization. (2023). Systems and software engineering - Systems and software Quality Requirements and Evaluation (SQuaRE) - Product quality model (ISO/IEC 25010:2023). ISO.",
    "International Organization for Standardization. (2023). Security techniques - Biometric presentation attack detection - Part 3: Testing and reporting (ISO/IEC 30107-3:2023). ISO.",
]

REG_REFS = [
    "Undang-Undang Republik Indonesia Nomor 20 Tahun 2003 tentang Sistem Pendidikan Nasional. (2003).",
    "Undang-Undang Republik Indonesia Nomor 12 Tahun 2012 tentang Pendidikan Tinggi. (2012).",
    "Undang-Undang Republik Indonesia Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi. (2022). https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022",
    "Undang-Undang Republik Indonesia Nomor 1 Tahun 2024 tentang Perubahan Kedua atas Undang-Undang Nomor 11 Tahun 2008 tentang Informasi dan Transaksi Elektronik. (2024). https://peraturan.bpk.go.id/details/274494/uu-no-1-tahun-2024",
    "Peraturan Pemerintah Republik Indonesia Nomor 57 Tahun 2021 tentang Standar Nasional Pendidikan. (2021). https://peraturan.bpk.go.id/Details/165024/pp-no-57-tahun-2021",
    "Peraturan Pemerintah Republik Indonesia Nomor 4 Tahun 2022 tentang Perubahan atas Peraturan Pemerintah Nomor 57 Tahun 2021 tentang Standar Nasional Pendidikan. (2022).",
    "Peraturan Pemerintah Republik Indonesia Nomor 71 Tahun 2019 tentang Penyelenggaraan Sistem dan Transaksi Elektronik. (2019). https://peraturan.bpk.go.id/Details/122030/pp-no-71-tahun-2019",
    "Peraturan Presiden Republik Indonesia Nomor 8 Tahun 2012 tentang Kerangka Kualifikasi Nasional Indonesia. (2012).",
    "Peraturan Menteri Pendidikan Tinggi, Sains, dan Teknologi Nomor 39 Tahun 2025 tentang Penjaminan Mutu Pendidikan Tinggi. (2025). https://peraturan.bpk.go.id/Details/333967/permendikti-saintek-no-39-tahun-2025",
    "Peraturan Menteri Pendidikan Dasar dan Menengah Nomor 13 Tahun 2025 tentang Perubahan atas Peraturan Menteri Pendidikan, Kebudayaan, Riset, dan Teknologi Nomor 12 Tahun 2024 tentang Kurikulum pada Pendidikan Anak Usia Dini, Jenjang Pendidikan Dasar, dan Jenjang Pendidikan Menengah. (2025). https://peraturan.bpk.go.id/Details/322506/permendikdasmen-no-13-",
    "Peraturan Menteri Pendidikan dan Kebudayaan Nomor 17 Tahun 2010 tentang Pencegahan dan Penanggulangan Plagiat di Perguruan Tinggi. (2010). https://peraturan.bpk.go.id/Details/163898/permendikbud-no-17-tahun-2010",
    "Peraturan Menteri Pendidikan, Kebudayaan, Riset, dan Teknologi Nomor 18 Tahun 2021 tentang Pembakuan dan Kodifikasi Kaidah Bahasa Indonesia. (2021). https://peraturan.bpk.go.id/Details/175177/permendikbudriset-no-18-tahun-2021",
]

DOC_REFS = [
    "PostgreSQL Global Development Group. (2024). PostgreSQL 16 documentation. https://www.postgresql.org/docs/16/",
    "FastAPI. (2024). FastAPI documentation. https://fastapi.tiangolo.com/",
    "Vercel. (2024). Next.js documentation. https://nextjs.org/docs",
    "OpenCV. (2024). OpenCV documentation. https://docs.opencv.org/4.x/",
    "pgvector. (2024). pgvector: Open-source vector similarity search for PostgreSQL. https://github.com/pgvector/pgvector",
    "MediaPipe. (2024). MediaPipe Tasks: Face detector. https://ai.google.dev/edge/mediapipe/solutions/vision/face_detector",
]

REFERENCES = [book[1] for book in BOOKS] + ARTICLE_REFS + REG_REFS + DOC_REFS

# ---------------------------------------------------------------------------
# Glosarium
# ---------------------------------------------------------------------------

GLOSSARY: list[tuple[str, str]] = [
    ("API", "Application Programming Interface"),
    ("CR80", "Ukuran kartu standar 85,6 x 53,98 mm"),
    ("EER", "Equal Error Rate, titik FAR = FRR"),
    ("FAR", "False Acceptance Rate, rasio impostor diterima"),
    ("FRR", "False Rejection Rate, rasio genuine ditolak"),
    ("HNSW", "Hierarchical Navigable Small World, index vektor aproksimatif"),
    ("JWT", "JSON Web Token"),
    ("KBM", "Kegiatan Belajar Mengajar"),
    ("NISN", "Nomor Induk Siswa Nasional"),
    ("PDP", "Pelindungan Data Pribadi"),
    ("pgvector", "Ekstensi vektor untuk PostgreSQL"),
    ("RBAC", "Role-Based Access Control"),
    ("Rombel", "Rombongan belajar"),
    ("SFace", "Face recognition model 128-d dari OpenCV Zoo"),
    ("SUS", "System Usability Scale"),
    ("YuNet", "Detektor wajah ringan dari OpenCV Zoo"),
]

# ---------------------------------------------------------------------------
# BibTeX
# ---------------------------------------------------------------------------

BIB_ENTRIES: list[dict[str, str]] = [
    {"key": "pressman2020", "type": "book", "author": "Pressman, Roger S. and Maxim, Bruce R.", "title": "Software Engineering: A Practitioner's Approach", "year": "2020", "publisher": "McGraw-Hill Education", "edition": "9"},
    {"key": "sommerville2016", "type": "book", "author": "Sommerville, Ian", "title": "Software Engineering", "year": "2016", "publisher": "Pearson", "edition": "10"},
    {"key": "rosa2018", "type": "book", "author": "Rosa A. S. and Shalahuddin, M.", "title": "Rekayasa Perangkat Lunak Terstruktur dan Berorientasi Objek", "year": "2018", "publisher": "Informatika"},
    {"key": "fowler2018", "type": "book", "author": "Fowler, Martin", "title": "Refactoring: Improving the Design of Existing Code", "year": "2018", "publisher": "Addison-Wesley", "edition": "2"},
    {"key": "newman2021", "type": "book", "author": "Newman, Sam", "title": "Building Microservices: Designing Fine-Grained Systems", "year": "2021", "publisher": "O'Reilly Media", "edition": "2"},
    {"key": "kleppmann2017", "type": "book", "author": "Kleppmann, Martin", "title": "Designing Data-Intensive Applications", "year": "2017", "publisher": "O'Reilly Media"},
    {"key": "lubanovic2023", "type": "book", "author": "Lubanovic, Bill", "title": "FastAPI: Modern Python Web Development", "year": "2023", "publisher": "O'Reilly Media"},
    {"key": "ramalho2022", "type": "book", "author": "Ramalho, Luciano", "title": "Fluent Python", "year": "2022", "publisher": "O'Reilly Media", "edition": "2"},
    {"key": "gonzalez2018", "type": "book", "author": "Gonzalez, Rafael C. and Woods, Richard E.", "title": "Digital Image Processing", "year": "2018", "publisher": "Pearson", "edition": "4"},
    {"key": "szeliski2022", "type": "book", "author": "Szeliski, Richard", "title": "Computer Vision: Algorithms and Applications", "year": "2022", "publisher": "Springer", "edition": "2", "doi": "10.1007/978-3-030-34372-9"},
    {"key": "goodfellow2016", "type": "book", "author": "Goodfellow, Ian and Bengio, Yoshua and Courville, Aaron", "title": "Deep Learning", "year": "2016", "publisher": "MIT Press"},
    {"key": "lijain2011", "type": "book", "author": "Li, Stan Z. and Jain, Anil K.", "title": "Handbook of Face Recognition", "year": "2011", "publisher": "Springer", "edition": "2", "doi": "10.1007/978-0-85729-932-1"},
    {"key": "bolle2004", "type": "book", "author": "Bolle, Ruud M. and Connell, Jonathan H. and Pankanti, Sharath and Ratha, Nalini K. and Senior, Andrew W.", "title": "Guide to Biometrics", "year": "2004", "publisher": "Springer", "doi": "10.1007/978-1-4757-4036-3"},
    {"key": "kaehler2019", "type": "book", "author": "Kaehler, Adrian and Bradski, Gary", "title": "Learning OpenCV 4: Computer Vision with Python 3", "year": "2019", "publisher": "O'Reilly Media"},
    {"key": "geron2022", "type": "book", "author": "Géron, Aurélien", "title": "Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow", "year": "2022", "publisher": "O'Reilly Media", "edition": "3"},
    {"key": "kendall2019", "type": "book", "author": "Kendall, Kenneth E. and Kendall, Julie E.", "title": "Systems Analysis and Design", "year": "2019", "publisher": "Pearson", "edition": "10"},
    {"key": "wroblewski2011", "type": "book", "author": "Wroblewski, Luke", "title": "Mobile First", "year": "2011", "publisher": "A Book Apart"},
    {"key": "krug2014", "type": "book", "author": "Krug, Steve", "title": "Don't Make Me Think, Revisited", "year": "2014", "publisher": "New Riders", "edition": "3"},
    {"key": "nielsen1994", "type": "book", "author": "Nielsen, Jakob", "title": "Usability Engineering", "year": "1994", "publisher": "Morgan Kaufmann"},
    {"key": "sauro2016", "type": "book", "author": "Sauro, Jeff and Lewis, James R.", "title": "Quantifying the User Experience", "year": "2016", "publisher": "Morgan Kaufmann", "edition": "2"},
    {"key": "rubin2008", "type": "book", "author": "Rubin, Jeffrey and Chisnell, Dana", "title": "Handbook of Usability Testing", "year": "2008", "publisher": "Wiley", "edition": "2"},
    {"key": "field2018", "type": "book", "author": "Field, Andy", "title": "Discovering Statistics Using IBM SPSS Statistics", "year": "2018", "publisher": "SAGE", "edition": "5"},
    {"key": "sugiyono2019", "type": "book", "author": "Sugiyono", "title": "Metode Penelitian Kuantitatif, Kualitatif, dan R&D", "year": "2019", "publisher": "Alfabeta"},
    {"key": "arikunto2019", "type": "book", "author": "Arikunto, Suharsimi", "title": "Prosedur Penelitian: Suatu Pendekatan Praktik", "year": "2019", "publisher": "Rineka Cipta"},
    {"key": "siregar2017", "type": "book", "author": "Siregar, Syofian", "title": "Metode Penelitian Kuantitatif", "year": "2017", "publisher": "Kencana"},
    {"key": "montgomery2017", "type": "book", "author": "Montgomery, Douglas C.", "title": "Design and Analysis of Experiments", "year": "2017", "publisher": "Wiley", "edition": "9"},
    {"key": "dalman2016", "type": "book", "author": "Dalman", "title": "Keterampilan Menulis", "year": "2016", "publisher": "Rajawali Pers"},
    {"key": "jogiyanto2005", "type": "book", "author": "Jogiyanto, H. M.", "title": "Analisis dan Desain Sistem Informasi", "year": "2005", "publisher": "Andi"},
    {"key": "kadir2014", "type": "book", "author": "Kadir, Abdul", "title": "Pengenalan Sistem Informasi", "year": "2014", "publisher": "Andi"},
    {"key": "nugroho2010", "type": "book", "author": "Nugroho, Adi", "title": "Rekayasa Perangkat Lunak Berorientasi Objek dengan Metode USDP", "year": "2010", "publisher": "Andi"},
    {"key": "sholiq2006", "type": "book", "author": "Sholiq", "title": "Pemodelan Sistem Informasi Berorientasi Objek dengan UML", "year": "2006", "publisher": "Graha Ilmu"},
    {"key": "alBahra2005", "type": "book", "author": "Al-Bahra bin Ladjamudin", "title": "Analisis dan Desain Sistem Informasi", "year": "2005", "publisher": "Graha Ilmu"},
    {"key": "sutabri2012", "type": "book", "author": "Sutabri, Tata", "title": "Analisis Sistem Informasi", "year": "2012", "publisher": "Andi"},
    {"key": "apa2020", "type": "book", "author": "American Psychological Association", "title": "Publication Manual of the American Psychological Association", "year": "2020", "publisher": "American Psychological Association", "edition": "7", "doi": "10.1037/0000165-000"},
    {"key": "badanbahasa2022", "type": "book", "author": "Badan Pengembangan dan Pembinaan Bahasa", "title": "Ejaan Bahasa Indonesia yang Disempurnakan Edisi V", "year": "2022", "publisher": "Kemendikbudristek"},
    {"key": "zhong2021sface", "type": "article", "author": "Zhong, Yaoyao and Deng, Weihong and Hu, Jiani and Zhao, Dongyue and Li, Xian and Wen, Dongchao", "title": "SFace: Sigmoid-Constrained Hypersphere Loss for Robust Face Recognition", "journal": "IEEE Transactions on Image Processing", "year": "2021", "volume": "30", "pages": "2587--2598", "doi": "10.1109/TIP.2020.3048632"},
    {"key": "wu2023yunet", "type": "article", "author": "Wu, Wei and Peng, Hanyang and Yu, Shiqi", "title": "YuNet: A Tiny Millisecond-Level Face Detector", "journal": "Machine Intelligence Research", "year": "2023", "volume": "20", "number": "5", "pages": "656--665", "doi": "10.1007/s11633-023-1423-y"},
    {"key": "malkov2020hnsw", "type": "article", "author": "Malkov, Yury A. and Yashunin, Dmitry A.", "title": "Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs", "journal": "IEEE Transactions on Pattern Analysis and Machine Intelligence", "year": "2020", "volume": "42", "number": "4", "pages": "824--836", "doi": "10.1109/TPAMI.2018.2889473"},
    {"key": "deng2019arcface", "type": "inproceedings", "author": "Deng, Jiankang and Guo, Jia and Xue, Niannan and Zafeiriou, Stefanos", "title": "ArcFace: Additive Angular Margin Loss for Deep Face Recognition", "booktitle": "Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition", "year": "2019", "pages": "4690--4699", "doi": "10.1109/CVPR.2019.00482"},
    {"key": "schroff2015facenet", "type": "inproceedings", "author": "Schroff, Florian and Kalenichenko, Dmitry and Philbin, James", "title": "FaceNet: A Unified Embedding for Face Recognition and Clustering", "booktitle": "Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition", "year": "2015", "pages": "815--823", "doi": "10.1109/CVPR.2015.7298682"},
    {"key": "bazarevsky2019blazeface", "type": "misc", "author": "Bazarevsky, Valentin and Kartynnik, Yury and Vakunov, Andrey and Raveendran, Karthik and Grundmann, Matthias", "title": "BlazeFace: Sub-millisecond Neural Face Detection on Mobile GPUs", "year": "2019", "doi": "10.48550/arXiv.1907.05047"},
    {"key": "lugaresi2019mediapipe", "type": "misc", "author": "Lugaresi, Camillo and Tang, Jiuqiang and Nash, Hadon and McClanahan, Chris and Uboweja, Esha and Hays, Michael and Zhang, Fan and Chang, Chuo-Ling and Yong, Ming Guang and Lee, Juhyun and Chang, Wan-Teh and Hua, Wei and Georg, Manfred and Grundmann, Matthias", "title": "MediaPipe: A Framework for Building Perception Pipelines", "year": "2019", "doi": "10.48550/arXiv.1906.08172"},
    {"key": "jain2004biometric", "type": "article", "author": "Jain, Anil K. and Ross, Arun and Prabhakar, Salil", "title": "An Introduction to Biometric Recognition", "journal": "IEEE Transactions on Circuits and Systems for Video Technology", "year": "2004", "volume": "14", "number": "1", "pages": "4--20", "doi": "10.1109/TCSVT.2003.818349"},
    {"key": "kortli2020survey", "type": "article", "author": "Kortli, Yassin and Jridi, Maher and Al Falou, Ayman and Atri, Mohamed", "title": "Face Recognition Systems: A Survey", "journal": "Sensors", "year": "2020", "volume": "20", "number": "2", "pages": "342", "doi": "10.3390/s20020342"},
    {"key": "adjabi2020review", "type": "article", "author": "Adjabi, Insaf and Ouahabi, Abdeldjalil and Benzaoui, Amir and Taleb-Ahmed, Abdelmalik", "title": "Past, Present, and Future of Face Recognition: A Review", "journal": "Electronics", "year": "2020", "volume": "9", "number": "8", "pages": "1188", "doi": "10.3390/electronics9081188"},
    {"key": "wang2021survey", "type": "article", "author": "Wang, Mei and Deng, Weihong", "title": "Deep Face Recognition: A Survey", "journal": "Neurocomputing", "year": "2021", "volume": "429", "pages": "215--244", "doi": "10.1016/j.neucom.2020.10.081"},
    {"key": "pech2000focus", "type": "inproceedings", "author": "Pech-Pacheco, José Luis and Cristóbal, Gabriel and Chamorro-Martínez, Jesús and Fernández-Valdivia, Joaquín", "title": "Diatom Autofocusing in Brightfield Microscopy: A Comparative Study", "booktitle": "Proceedings of the 15th International Conference on Pattern Recognition", "year": "2000", "volume": "3", "pages": "314--317", "doi": "10.1109/ICPR.2000.903548"},
    {"key": "grother2019frvt", "type": "techreport", "author": "Grother, Patrick and Ngan, Mei and Hanaoka, Kayee", "title": "Face Recognition Vendor Test (FRVT) Part 3: Demographic Effects", "institution": "National Institute of Standards and Technology", "year": "2019", "number": "NISTIR 8280", "doi": "10.6028/NIST.IR.8280"},
    {"key": "brooke1996sus", "type": "incollection", "author": "Brooke, John", "title": "SUS: A Quick and Dirty Usability Scale", "booktitle": "Usability Evaluation in Industry", "editor": "Jordan, Patrick W. and Thomas, Bruce and Weerdmeester, Bernard A. and McClelland, Ian L.", "year": "1996", "publisher": "Taylor & Francis", "pages": "189--194"},
    {"key": "bangor2008sus", "type": "article", "author": "Bangor, Aaron and Kortum, Philip T. and Miller, James T.", "title": "An Empirical Evaluation of the System Usability Scale", "journal": "International Journal of Human-Computer Interaction", "year": "2008", "volume": "24", "number": "6", "pages": "574--594", "doi": "10.1080/10447310802205776"},
    {"key": "lewis2018sus", "type": "article", "author": "Lewis, James R.", "title": "The System Usability Scale: Past, Present, and Future", "journal": "International Journal of Human-Computer Interaction", "year": "2018", "volume": "34", "number": "7", "pages": "577--590", "doi": "10.1080/10447318.2018.1455307"},
]

MISC_BIB: list[dict[str, str]] = [
    {"key": "owasp2021top10", "type": "misc", "author": "OWASP Foundation", "title": "OWASP Top 10:2021", "year": "2021", "howpublished": "Online", "url": "https://owasp.org/Top10/"},
    {"key": "owasp2025asvs", "type": "misc", "author": "OWASP Foundation", "title": "OWASP Application Security Verification Standard 5.0.0", "year": "2025", "howpublished": "Online", "url": "https://owasp.org/www-project-application-security-verification-standard/"},
    {"key": "iso9241", "type": "misc", "author": "International Organization for Standardization", "title": "Ergonomics of Human-System Interaction - Part 11: Usability: Definitions and Concepts (ISO 9241-11:2018)", "year": "2018", "howpublished": "Standard"},
    {"key": "iso25010", "type": "misc", "author": "International Organization for Standardization", "title": "Systems and Software Engineering - Systems and Software Quality Requirements and Evaluation (SQuaRE) - Product Quality Model (ISO/IEC 25010:2023)", "year": "2023", "howpublished": "Standard"},
    {"key": "iso30107", "type": "misc", "author": "International Organization for Standardization", "title": "Security Techniques - Biometric Presentation Attack Detection - Part 3: Testing and Reporting (ISO/IEC 30107-3:2023)", "year": "2023", "howpublished": "Standard"},
    {"key": "uu20_2003", "type": "misc", "author": "Republik Indonesia", "title": "Undang-Undang Nomor 20 Tahun 2003 tentang Sistem Pendidikan Nasional", "year": "2003", "howpublished": "Peraturan Perundang-undangan"},
    {"key": "uu12_2012", "type": "misc", "author": "Republik Indonesia", "title": "Undang-Undang Nomor 12 Tahun 2012 tentang Pendidikan Tinggi", "year": "2012", "howpublished": "Peraturan Perundang-undangan"},
    {"key": "uu27_2022", "type": "misc", "author": "Republik Indonesia", "title": "Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi", "year": "2022", "howpublished": "Peraturan Perundang-undangan", "url": "https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022"},
    {"key": "uu1_2024", "type": "misc", "author": "Republik Indonesia", "title": "Undang-Undang Nomor 1 Tahun 2024 tentang Perubahan Kedua atas Undang-Undang Nomor 11 Tahun 2008 tentang Informasi dan Transaksi Elektronik", "year": "2024", "howpublished": "Peraturan Perundang-undangan", "url": "https://peraturan.bpk.go.id/details/274494/uu-no-1-tahun-2024"},
    {"key": "pp57_2021", "type": "misc", "author": "Republik Indonesia", "title": "Peraturan Pemerintah Nomor 57 Tahun 2021 tentang Standar Nasional Pendidikan", "year": "2021", "howpublished": "Peraturan Perundang-undangan", "url": "https://peraturan.bpk.go.id/Details/165024/pp-no-57-tahun-2021"},
    {"key": "pp4_2022", "type": "misc", "author": "Republik Indonesia", "title": "Peraturan Pemerintah Nomor 4 Tahun 2022 tentang Perubahan atas Peraturan Pemerintah Nomor 57 Tahun 2021 tentang Standar Nasional Pendidikan", "year": "2022", "howpublished": "Peraturan Perundang-undangan"},
    {"key": "pp71_2019", "type": "misc", "author": "Republik Indonesia", "title": "Peraturan Pemerintah Nomor 71 Tahun 2019 tentang Penyelenggaraan Sistem dan Transaksi Elektronik", "year": "2019", "howpublished": "Peraturan Perundang-undangan", "url": "https://peraturan.bpk.go.id/Details/122030/pp-no-71-tahun-2019"},
    {"key": "perpres8_2012", "type": "misc", "author": "Republik Indonesia", "title": "Peraturan Presiden Nomor 8 Tahun 2012 tentang Kerangka Kualifikasi Nasional Indonesia", "year": "2012", "howpublished": "Peraturan Perundang-undangan"},
    {"key": "permendiktisaintek39_2025", "type": "misc", "author": "Kementerian Pendidikan Tinggi, Sains, dan Teknologi", "title": "Peraturan Menteri Pendidikan Tinggi, Sains, dan Teknologi Nomor 39 Tahun 2025 tentang Penjaminan Mutu Pendidikan Tinggi", "year": "2025", "howpublished": "Peraturan Menteri", "url": "https://peraturan.bpk.go.id/Details/333967/permendikti-saintek-no-39-tahun-2025"},
    {"key": "permendikdasmen13_2025", "type": "misc", "author": "Kementerian Pendidikan Dasar dan Menengah", "title": "Peraturan Menteri Pendidikan Dasar dan Menengah Nomor 13 Tahun 2025 tentang Perubahan atas Peraturan Menteri Pendidikan, Kebudayaan, Riset, dan Teknologi Nomor 12 Tahun 2024 tentang Kurikulum pada Pendidikan Anak Usia Dini, Jenjang Pendidikan Dasar, dan Jenjang Pendidikan Menengah", "year": "2025", "howpublished": "Peraturan Menteri", "url": "https://peraturan.bpk.go.id/Details/322506/permendikdasmen-no-13-"},
    {"key": "permendikbud17_2010", "type": "misc", "author": "Kementerian Pendidikan dan Kebudayaan", "title": "Peraturan Menteri Pendidikan dan Kebudayaan Nomor 17 Tahun 2010 tentang Pencegahan dan Penanggulangan Plagiat di Perguruan Tinggi", "year": "2010", "howpublished": "Peraturan Menteri", "url": "https://peraturan.bpk.go.id/Details/163898/permendikbud-no-17-tahun-2010"},
    {"key": "permendikbudristek18_2021", "type": "misc", "author": "Kementerian Pendidikan, Kebudayaan, Riset, dan Teknologi", "title": "Peraturan Menteri Pendidikan, Kebudayaan, Riset, dan Teknologi Nomor 18 Tahun 2021 tentang Pembakuan dan Kodifikasi Kaidah Bahasa Indonesia", "year": "2021", "howpublished": "Peraturan Menteri", "url": "https://peraturan.bpk.go.id/Details/175177/permendikbudriset-no-18-tahun-2021"},
    {"key": "postgresql16", "type": "misc", "author": "PostgreSQL Global Development Group", "title": "PostgreSQL 16 Documentation", "year": "2024", "howpublished": "Online", "url": "https://www.postgresql.org/docs/16/"},
    {"key": "fastapi", "type": "misc", "author": "FastAPI", "title": "FastAPI Documentation", "year": "2024", "howpublished": "Online", "url": "https://fastapi.tiangolo.com/"},
    {"key": "nextjs", "type": "misc", "author": "Vercel", "title": "Next.js Documentation", "year": "2024", "howpublished": "Online", "url": "https://nextjs.org/docs"},
    {"key": "opencv", "type": "misc", "author": "OpenCV", "title": "OpenCV Documentation", "year": "2024", "howpublished": "Online", "url": "https://docs.opencv.org/4.x/"},
    {"key": "pgvector", "type": "misc", "author": "pgvector", "title": "pgvector: Open-Source Vector Similarity Search for PostgreSQL", "year": "2024", "howpublished": "Online", "url": "https://github.com/pgvector/pgvector"},
    {"key": "mediapipe", "type": "misc", "author": "MediaPipe", "title": "MediaPipe Tasks: Face Detector", "year": "2024", "howpublished": "Online", "url": "https://ai.google.dev/edge/mediapipe/solutions/vision/face_detector"},
]
