API Endpoint Specifications (FastAPI)

All endpoints require Bearer Token Authentication unless specified.
Base URL in Monorepo Environment: http://localhost:8000/api/v1

Auth Router (/api/v1/auth)

POST /login: Authenticate user & return JWT token.

GET /me: Get current logged-in user details.

Users & Students Router (/api/v1/management)

GET /users: List users (Admin only).

POST /users: Create user (Admin only).

GET /students: List students with pagination & rombel filter.

POST /students: Add new student profile.

PUT /students/{id}: Update student details.

POST /students/{student_id}/photo: Upload or replace a JPEG, PNG, or WebP photo (admin only; maximum 5 MB).

GET /students/photos/{photo_id}: Fetch a protected student photo for authenticated card previews.

Uploaded images are decoded, checked for supported format and dimensions, stripped of metadata by JPEG re-encoding, resized to at most 1600×1600, and stored with a generated ID. The Docker backend stores files on the persistent `student_photos` volume.

Face Template Router (`/api/v1/management`, Admin only):

- `POST /students/{student_id}/faces/enroll`: multipart field `images` with 1 to `FACE_ENROLL_MAX_FILES` (default 5) JPEG, PNG, or WebP files, each at most `FACE_UPLOAD_MAX_BYTES` (default 5 MB). Requires exactly one detectable face per photo and applies pose, brightness, and sharpness quality gates. Enrollment uses `FACE_ENROLL_MIN_SHARPNESS` (default 8) instead of the stricter verification threshold (`FACE_MIN_SHARPNESS`, default 60); a stored photo below the verification threshold is accepted with a warning message, so admins can later add a sharper template. Only the normalized 128-d embedding (SFace) is stored; the photo is discarded. Successful photos are stored even when another photo fails, and the response reports a status per file. If no photo is valid the request returns 422. A student can have at most `FACE_MAX_TEMPLATES_PER_STUDENT` (default 5) templates; duplicates (same hash or cosine similarity ≥ `FACE_DEDUP_SIMILARITY`) are skipped.
- `GET /students/{student_id}/faces`: template metadata only (`count`, `max_templates`, `items`). Embeddings are never returned.
- `POST /students/{student_id}/faces/enroll-from-photo`: create a template from the stored profile photo (`source=PHOTO_IMPORT`). Returns 404 when the student has no stored photo.
- `DELETE /students/{student_id}/faces/{face_id}`: delete one template (404 when it does not belong to the student).
- `DELETE /students/{student_id}/faces`: purge every template for a student (graduate cleanup / retention policy).
- `POST /face-test`: admin-only recognition sandbox. Multipart `image` plus optional `rombel_id`, `threshold`, `margin`. Detects all faces and returns per-face bbox/quality/status (`MATCHED`, `AMBIGUOUS`, `NO_MATCH`, `LOW_QUALITY`) and up to five nearest students with similarity. It never records attendance and never persists the photo.
- `POST /face-test/frame`: lightweight realtime variant. Same multipart fields; processes at most `FACE_TEST_REALTIME_MAX_FACES` (default 2) largest faces at `FACE_TEST_REALTIME_DET_SIZE` (default 640). Returns `primary` (largest face) plus `faces[]`, `processing_ms`, and an empty 200 payload with `message` when no face is detected. No attendance, no photo persistence.

Every enrollment and deletion writes a row to `face_audit_logs` with the acting admin. Embeddings are biometric data; see `docs/face-attendance.md` for retention and consent guidance.

GET /rombels: Get all class groups.

POST /rombels: Create class group.

GET /academic-years: List academic years (Admin only).

POST /academic-years: Create academic year (Admin only).

PUT /academic-years/{id}: Update academic year (Admin only).

DELETE /academic-years/{id}: Delete an unused academic year (Admin only).

GET /teachers: List teacher profiles (Admin only).

POST /teachers: Create a teacher profile linked to a GURU user (Admin only).

PUT /teachers/{id}: Update teacher profile (Admin only).

DELETE /teachers/{id}: Deactivate teacher profile (Admin only).

GET /teachers/{id}/subjects: List subjects assigned to a teacher (Admin only).

PUT /teachers/{id}/subjects: Replace teacher subject assignments (Admin only).

GET /subjects: List subjects (Admin only).

POST /subjects: Create a subject (Admin only).

PUT /subjects/{id}: Update a subject (Admin only).

DELETE /subjects/{id}: Deactivate a subject (Admin only).

Student ID Card Router (/api/v1/cards)

GET /cards/preview/{student_id}: Fetch data & barcode image needed for single student ID card rendering.

POST /cards/batch-print: Generate batch printable ID cards (PDF) filtered by rombel_id or list of student_ids.

GET /cards/export/{student_id}: Download a single student's two-sided CR80 PDF card.

Batch exports return two-sided CR80 PDF pages and accept exactly one filter: `{"rombel_id":"..."}` to export all active students in that class, or `{"student_ids":["..."]}` to export selected active students. A PDF is limited to 500 cards.

Exam Participant Card Router (`/api/v1/cards/exams`)

- `GET /cards/exams/preview/{exam_period_id}/{rombel_id}/{student_id}`: Preview a student for an exam period.
- `GET /cards/exams/export/{exam_period_id}/{rombel_id}/{student_id}`: Download one two-sided CR80 exam card.
- `POST /cards/exams/batch-print`: Body contains `exam_period_id`, `rombel_id`, and optional `student_ids`; without IDs, exports all active students in the rombel. Limited to 500 cards.
- Exam cards are tied to the selected exam period, not to an individual subject schedule. A card is valid across all subjects and sessions within that period. The QR contains the stable student UUID; attendance is recorded against each selected subject schedule separately.

GET /cards/qrcode/{nisn}: Generate dynamic Barcode/QR Code SVG or PNG for student NISN.

Schedules Router (/api/v1/schedules) - Reusable Module

- `GET /exam-periods?academic_year_id=...`: List configured exam periods.
- `POST /exam-periods`: Create a period with `academic_year_id`, `period_type` (`GANJIL`, `GENAP`, or `MID_SEMESTER`), `start_date`, and `end_date`.
- `PUT /exam-periods/{id}`: Update a period; date range cannot exclude scheduled exams, and year/type cannot change after schedules exist.
- `DELETE /exam-periods/{id}`: Delete a period only when no exam schedule uses it.

GET /events: Fetch schedule events filtered by event_type (KBM or EXAM), academic_year_id, rombel_id, teacher_id, or subject_id.

POST /events: Create a schedule event. KBM requires day_of_week; EXAM requires schedule_date.

For KBM, the selected teacher must teach the selected subject. For EXAM, create the exam period first, then assign each subject/rombel schedule to a period, supervisor, date, and time. The exam date must fall within the period date range. The supervisor is not required to teach the subject. Guru users see only their assigned exam sessions and only the assigned supervisor or an admin can view or record exam attendance.

PUT /events/{id}: Edit a schedule event.

DELETE /events/{id}: Delete a schedule event.

Self-service account endpoints (`/api/v1/auth`, any logged-in user):

GET /me/profile: Own account plus teacher data (`teacher_id`, `nip`, `phone`, `subjects` names). Teacher fields are empty when the account has no teacher profile. Read-only; guru cannot use the admin-only `/management/teachers`.

PATCH /me/profile: Update own `full_name` and, when a teacher profile exists, `nip` and `phone`. Omitted fields are unchanged; `nip` and `phone` can be cleared with empty strings or `null`. Username, role, active status, and subject assignments are not editable through this endpoint. Duplicate NIP returns 409.

POST /me/password: Change own password with `current_password` and `new_password` (6 to 72 characters, different from the current one). Returns 204. A wrong current password returns 400 `Password saat ini salah` and changes nothing. The password hash is never returned. Existing tokens stay valid until they expire.

Attendance Router (/api/v1/attendance)

GET /config: Get active daily attendance time configuration.

GET /daily/schedules: List today's KBM schedules in the active academic year. Guru users see only their own schedules.

POST /daily/sessions/open: Open the KBM attendance session for a schedule today. The session is persisted (unique per `schedule_event_id` and date) and idempotent: repeating it returns the same session, and a closed session is reopened. Guru users may only open sessions for their own schedules (403 otherwise). Returns the session with `is_open`.

GET /daily/sessions: List attendance sessions for a date (default today), optionally filtered by `schedule_event_id`. Guru users only see sessions of their own schedules; admins see all.

POST /daily/sessions/{session_id}/close: Close an attendance session. Only the schedule's teacher or an admin may close it. Repeating is idempotent.

POST /daily/record: Record attendance inside an open session (supports `id_siswa` UUID QR/barcode payload and legacy NISN lookup). Requires `session_id`; the session must be open and for today, its schedule must be today's active KBM schedule and belong to the current teacher when applicable, and the student must be in the schedule's rombel. The record is stored against that schedule session, so the same student can be recorded once per schedule session per day. Recording into a closed session returns 422. A repeated scan inside the same session returns the existing record with `already_recorded: true`.

GET /daily: Get daily attendance logs. Optional `attendance_date`, `student_id`, `schedule_event_id`, and `session_id`. Guru users only see records from their own schedule sessions; passing another teacher's `session_id` returns 403. Rows recorded by face verification include `recording_source: "FACE"` and the rounded `face_similarity`.

POST /face/verify: Record attendance in an open session from one face photo (multipart `session_id`, `image`, optional `check_in` default true). The session must be today's open KBM session and accessible to the caller (its teacher or an Admin). Candidates are the active students of the session schedule's rombels. The best match per student is compared (never two templates of the same student); the response is always HTTP 200 with `matched` and `reason`:

- `MATCHED`: the student is recorded (`HADIR`, or `TERLAMBAT` after the schedule start plus `STUDENT_LATE_TOLERANCE_MINUTES`). A repeated verification returns the existing record with `already_recorded: true`. `recording_source` is `FACE` and `face_similarity` stores the cosine similarity.
- `NO_MATCH`: the best similarity is below `FACE_MATCH_THRESHOLD` (default 0.4).
- `AMBIGUOUS`: the two best students differ by less than `FACE_MATCH_MARGIN` (default 0.05). Nothing is recorded.
- `NO_ENROLLED_FACES`: no candidate in the rombel has a template.

Quality failures (no face, multiple faces, too small, low detection score, extreme pose, blurry, dark, invalid image) return 422 with `{"detail": "...", "code": "FACE_*"}`. A missing/unloaded recognition engine returns 503 with code `FACE_ENGINE_UNAVAILABLE`. `GET /health/face` reports `status` (`ready`, `not_loaded`, `unavailable`, `disabled`) and the configured `engine`.

POST /face/scan: Scan one small camera frame for the single attendance page. Multipart `session_id` and `image`; validates today's open session, limits candidates to the session rombel, and returns `faces[]`/`matched_count`/`unknown_count`/`width`/`height`/`processing_ms`. It does not record anything. A frame without faces returns HTTP 200 with `faces: []`.

POST /face/verify-bulk: Preview attendance for a classroom group photo. Multipart `session_id` and `image`; the session must be today's open KBM session and accessible to the caller. The backend detects multiple faces (YuNet/SFace), limits candidates to active students of the session schedule's rombels, and returns `faces[]` with `index`, `bbox`, `quality`, `status` (`MATCHED`, `AMBIGUOUS`, `NO_MATCH`, `LOW_QUALITY`, `DUPLICATE`), `reason`, `message`, `similarity`, `student`, and `already_recorded`, plus `matched_count`, `unknown_count`, and a summary `message`. **Nothing is recorded** by this endpoint. A photo with no face returns 422; more than `FACE_BULK_MAX_FACES` (default 25) returns 422 with code `FACE_TOO_MANY_DETECTED`.

POST /face/record-bulk: Record the teacher-confirmed bulk matches. JSON `{"session_id": "...", "matches": [{"student_id": "...", "similarity": 0.87}]}`. Every student must be active and in the session schedule's rombel; recording is idempotent and happens in one transaction with `recording_source: "FACE"`. Response has `recorded[]`, `recorded_count`, `already_count`, and `message`. Only confirmed matches are recorded; ambiguous/unknown faces are never auto-recorded.

POST /event/record: Record exam attendance for an EXAM schedule session.

GET /event/{schedule_event_id}: Get exam attendance for a specific exam session.

Teacher Attendance (`/api/v1/attendance/teacher`): guru check in before entering class and check out after teaching, from the mobile app. Only days on which the guru has an active-year KBM schedule are eligible. Time always comes from the server (Asia/Makassar); the client sends no time.

GET /teacher/today: (GURU) Today's KBM schedules, first start / last end, late cut-off, current record, whether the request comes from the school network, and `can_check_in` / `can_check_out` flags with a user-facing `message`.

POST /teacher/check-in: (GURU) Requires a KBM schedule today and a request from the school network (403 otherwise). Allowed until the last class ends. Status is `HADIR` up to `TEACHER_LATE_TOLERANCE_MINUTES` (default 10) after the first class starts, else `TERLAMBAT`. Repeating returns the existing record with `already_recorded: true`.

POST /teacher/check-out: (GURU) Requires an earlier check-in and the school network. Allowed once the last class of the day has ended (422 before that). Repeating returns the existing record with `already_recorded: true`.

GET /teacher/records: (Admin only) Teacher attendance records, filterable by `start_date`, `end_date`, `teacher_id`, `status`.

School network check: the backend reads the client IP from `X-Real-IP` only when the direct peer is inside `TRUSTED_PROXY_CIDRS` (the nginx container); otherwise the peer address is used. The school network is the host server's LAN, never a container address. It comes from, in order: `SCHOOL_NETWORK_CIDRS` (comma-separated, explicit); `SCHOOL_HOST_IP` plus `SCHOOL_HOST_PREFIX` (default 24), the LAN IP of the host machine; or, when both are empty, the private IP in the request `Host` header (the address the phone used to reach the server). A hostname or public IP in `Host` yields no network and rejects everyone. Set `SCHOOL_HOST_IP` explicitly because a container cannot discover its host's LAN IP. `REQUIRE_SCHOOL_NETWORK=false` disables the check for local development and E2E only. The backend port must not be published directly in production, otherwise a client could spoof the header. On Docker Desktop (Mac/Windows) the real device address never reaches nginx, because the VM replaces the source address with its gateway IP. The mobile app therefore sends its WiFi IP in `X-Device-Ip`. The backend trusts that header only when the address it sees itself is not a public IP, so a request from the internet can never use it. A reported IP outside `SCHOOL_NETWORK_CIDRS` is still rejected. On a Linux host the real address from nginx is used directly and the header is not needed.

For exam attendance, `GET /event/{schedule_event_id}` lists active students in the scheduled rombel, including those not yet recorded. `POST /event/record` accepts `schedule_event_id`, `student_id` (student UUID from QR), optional `status` (defaults to `HADIR`), and optional `notes`. A repeated scan returns the existing record without overwriting it; students outside the exam rombel are rejected.

Reports Router (/api/v1/reports)

All report routes are Admin-only. `GET /daily`, `/class`, and `/exam` return filtered rows with total and status summaries; the corresponding `/export` routes accept `format=pdf|xlsx` (default `pdf`) and return a downloadable file. All report rows reflect recorded attendance only; students without a record are not inferred as absent.

- Daily: optional `date_from`, `date_to`, `rombel_id`, `student_id`, and attendance `status`. Rows include the subject and schedule session of each KBM record.
- KBM/Class: optional `date_from`, `date_to`, `rombel_id`, `student_id`, `subject_id`, and `schedule_event_id`, read from session-scoped KBM records. Dates refer to the local attendance-record date in Asia/Makassar.
- Exam: optional `date_from`, `date_to`, `rombel_id`, `student_id`, `subject_id`, `schedule_event_id`, and `exam_period_id`. Dates refer to the scheduled exam date.

Start and end dates are inclusive. If both are supplied, the start date must not be after the end date.
