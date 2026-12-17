API Endpoint Specifications (FastAPI)

All endpoints require Bearer Token Authentication unless specified.
Base URL in Monorepo Environment: http://localhost:8000/api/v1

System Router (/api/v1)

GET /version: Public release/schema information. Returns `name`, `version`, `api_version` (`v1`), `git_sha`, `build_date`, and `database` (`revision` from `alembic_version`, `latest` head shipped with the build, `up_to_date`). No authentication and no secrets.

GET /health: Liveness check returning `status`, `app`, and `version`. Also available as `/health`.

GET /health/face: Face engine status (see Face section).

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

School Configuration Router (`/api/v1/school-profile`):

- `GET /`: Admin. Returns the singleton school profile plus headmaster history (`headmasters`, `current_headmaster`).
- `PUT /`: Admin. Updates `name`, `short_name`, `foundation_name`, `accreditation_status`, `accreditation_number`, `website`, `email`, `phone`, `report_place`, `address`, `city`, `npsn`, `vision`, and `mission`. NPSN, when present, must contain 8 digits.
- `POST /logo`: Admin. Multipart field `logo` (JPEG/PNG/WebP, max 2 MB, 64×64 to 4000×4000 px). The image is validated, resized, re-encoded as PNG, and stored under `MEDIA_DIR/school`. Returns `logo_url`.
- `DELETE /logo`: Admin. Removes the configured logo; the bundled default is used instead.
- `GET /logo/{logo_id}`: Public. Serves a configured logo with immutable cache headers.
- `GET /public`: Public. Returns only branding fields and the current headmaster name; used by the login page and app shell.
- `GET /headmasters`: Admin. Lists headmaster history, newest start date first.
- `POST /headmasters`: Admin. Adds a headmaster period. `close_current` defaults to true and closes the previous open period one day before the new start date. Overlapping periods are rejected with 409.
- `PUT /headmasters/{id}`: Admin. Updates a history row; period overlap and a second open-ended period are rejected.
- `DELETE /headmasters/{id}`: Admin. Deletes a history row. Report cards retain their headmaster snapshot.

E-Rapor Router (`/api/v1/erapor`, Admin and scoped Guru):

- `GET /context?academic_year_id=`: Admin or Guru. Returns the caller's role, teacher id, `is_homeroom_teacher`, `is_subject_teacher`, assigned `subject_names`, the grading mode for the selected/active year, and the allowed `academic_years` and `rombels` (with `is_homeroom`). Admin receives every year and rombel. A teacher without an active Teacher profile receives an empty list.
- `GET /homeroom/context`: Admin or homeroom teacher. Returns academic years and classes allowed for the homeroom recap. A non-admin only receives classes where `rombels.homeroom_teacher_id` points to their account; this check does not require an active `Teacher` profile. Admin receives every class with an academic year.
- `GET /homeroom/students?academic_year_id=&semester=&rombel_id=`: Admin or homeroom teacher. Lists active students in the class, including students without a report card. Each row contains the homeroom-owned attendance counts, personality ratings, notes, report status, and a `rombel_conflict` flag when an existing card belongs to another class. The caller must own the homeroom unless they are Admin.
- `PUT /homeroom/students/{student_id}`: Admin or homeroom teacher. Body contains the year/semester/class and only the seven homeroom-owned fields (`sick_days`, `permission_days`, `absent_days`, `behavior_score`, `diligence_score`, `neatness_score`, `homeroom_notes`). Creates a DRAFT card when absent, does not modify subjects or extracurriculars, and rejects FINAL cards (409), class conflicts (409), non-members/inactive students (422), invalid counts, notes over 2,000 characters, and new personality values outside `Sangat Baik`, `Baik`, `Cukup`, or `Kurang` (422). Existing legacy personality values are accepted when submitted unchanged.
- `GET /profile?academic_year_id=`: Admin. School identity from the configuration, the grading mode and paper settings for the selected academic year (or the active year when omitted), legacy predicate thresholds (`predicates`), the active KKM-relative rule (`predicate_rule`: `a_offset` = 10, `b_offset` = 0, `c_offset` = -10, plus fallback thresholds), batch limit, the configured report place (`school_report_place`), the currently active headmaster name (`current_headmaster_name`), and the saved report paper settings (`paper`: size, margin, custom dimensions, page dimensions, margins, and printable width).
- `GET /settings?academic_year_id=`: Admin. Per-year E-Rapor configuration: `grading_mode`, `paper` (size, margin, custom dimensions, resolved page dimensions and printable width), `draft_card_count`, `is_configured`, `updated_at`, and `updated_by_name`. Omit the year to use the active academic year.
- `PUT /settings?academic_year_id=`: Admin. Body `{grading_mode, paper:{size, margin, custom_width_mm, custom_height_mm}}`. Saves the year configuration, rewrites every DRAFT report card in that year to the new mode, recomputes its final score/predicate, and writes an audit row. FINAL cards are never modified. Response includes `draft_card_count`; invalid paper geometry returns 422.
- `POST /settings/preview?academic_year_id=`: Admin. Same body as `PUT /settings`. Returns `draft_card_count`, `final_card_count`, counts of DRAFT cards missing KKM/final/components, and human-readable `warnings` without changing data.
- `GET /settings/history?academic_year_id=&limit=`: Admin. Recent settings changes with actor, action (`UPDATE` or `PAPER_UPDATE`), old/new values, affected DRAFT count, and timestamp.
- `GET /paper-settings?academic_year_id=`: Admin. Legacy paper-only view of the per-year settings (`size` = `A4`/`F4`/`CUSTOM`, `margin` = `NORMAL`/`NARROW`/`MODERATE`, custom width/height, resolved page and margin dimensions, and printable width). Omit the year to use the active academic year.
- `PUT /paper-settings?academic_year_id=`: Admin. Replaces only the saved paper settings for that year with `size`, `margin`, `custom_width_mm`, and `custom_height_mm`; the grading mode is unchanged. Custom width is 200–330 mm, custom height is 200–500 mm, and the printable width must be at least 180 mm (`422` otherwise). Only `CUSTOM` uses the custom dimensions; A4 is 210 × 297 mm and F4 is 215 × 330 mm. Margins are symmetric: Normal 15 mm, Moderate 12.5 mm, Narrow 10 mm.
- `GET /subjects?academic_year_id=&rombel_id=&semester=`: Admin or scoped Guru. Active subjects plus subjects found in the rombel's KBM schedule and subjects that already have grades. A teacher only receives subjects they may grade in that rombel; a homeroom teacher receives every available subject in the homeroom. Each row reports `in_schedule` and `has_grades`.
- `GET /overview?academic_year_id=&semester=&rombel_id=`: Admin or scoped Guru. Student, card, draft, final, graded-subject, and expected-subject counts. Teachers must have access to the rombel.
- `GET /grade-contexts?limit=20`: Admin. Lists recent contexts that contain at least one grade, grouped by academic year, semester, rombel, and subject. Each row includes the context labels, `graded_students`, and `last_updated_at`; blank rows, description-only rows, and inactive students are excluded. The endpoint uses one aggregate query, orders newest first, and is limited to 1–100 rows (default 20). Teachers receive 403. It lets Admin locate grades entered by another user without guessing the teacher's selected year, semester, class, or subject.
- `GET /grades?academic_year_id=&semester=&rombel_id=&subject_id=`: Admin or scoped Guru. Grade matrix for one subject, including active students without a card. Teachers must have access to the rombel and subject.
- `PUT /grades`: Admin or scoped Guru. Atomic batch upsert for one subject. Creates missing cards, accepts `kkm` (optional in every mode; defaults to the subject's `default_kkm`), computes `final_score` and `predicate` server-side (A >= KKM + 10, B >= KKM, C >= KKM - 10, D below; fixed 90/80/70 when KKM is empty), clears empty rows, and rejects finalized cards with 409 or invalid rows with 422. Teachers receive 403 when the rombel or subject is outside their scope.
- `GET /cards?academic_year_id=&semester=&rombel_id=&status=&q=&page=&limit=`: Admin. Paginated report-card list.
- `GET /rapor/students?academic_year_id=&semester=&rombel_id=`: Admin. Class roster containing every active student, an optional card summary, and grade-input progress. Required subjects are the class's scheduled KBM subjects plus any subject already on the student's card; a subject is complete only when its final score is present (0 counts). Progress contains `completed`, `total`, `percentage` (floored integer, null when there are no required subjects), and `missing_subjects` names. Students without a card receive all scheduled subjects as missing, and FINAL cards still report scheduled subjects absent from the card. The endpoint uses fixed queries for the class and does not query per student.
- `GET /cards/{student_id}?academic_year_id=&semester=`: Admin. Full report card with subjects, snapshots, attendance, notes, and status.
- `PUT /cards/{student_id}?academic_year_id=&semester=`: Admin. Creates or updates a report card. `rombel_id` is required on creation; `subjects` replaces subject rows when supplied. KKM data (`grading_mode=KKM`, subject `kkm`/`final_score`, personality scores, and extracurriculars by `extracurricular_id`) is supported. Personality values must use `Sangat Baik`, `Baik`, `Cukup`, or `Kurang`; an existing legacy value is accepted only when sent unchanged. The grading mode is locked to the year setting; a per-card `grading_mode` in the payload is ignored and DRAFT cards are aligned to the year mode. Parent name and report place are derived from Student/School Configuration, not from this payload. Finalized cards cannot be edited.
- `DELETE /cards/{student_id}?academic_year_id=&semester=`: Admin. Deletes a DRAFT card; FINAL cards return 409.
- `POST /cards/{student_id}/finalize?academic_year_id=&semester=`: Admin. Requires at least one subject and a final score for every subject; KKM mode also requires a KKM per subject. Recomputes each subject's predicate from its final score and KKM, sets `FINAL`, refreshes identity snapshots (NIS, class level, parent, teacher/headmaster NIPs), sets `report_date` to the finalization date, copies the school report place, ensures every active extracurricular for the year has a row, and snapshots the headmaster active on that date.
- `POST /cards/{student_id}/reopen?academic_year_id=&semester=`: Admin-only unlock back to `DRAFT`.
- `POST /cards/finalize-bulk`: Admin. Body `academic_year_id`, `semester`, `rombel_id`. Finalizes every active student's DRAFT card in that rombel; complete cards become FINAL, already-FINAL cards are counted and skipped, and cards with no report or incomplete grades are returned in `failures` with a reason. Eligible cards are finalized even when others fail, and response counts/message report the outcome. Idempotent on repeat calls.
- `GET /cards/{student_id}/pdf?academic_year_id=&semester=`: Admin or homeroom teacher of the card's class. Report-card PDF used for web review and download; non-admin access is limited to classes where `rombels.homeroom_teacher_id` points to the caller, based on the card's class (or the student's current class when no card exists, which returns 404 for an authorized class). Report-card PDF using the saved paper settings (A4/F4/Custom Size and Normal/Narrow/Moderate margin). The previous A4 → F4 fallback is removed; a long report spans pages until the admin selects a larger paper size. The report uses the card's FINAL paper snapshot, or the academic-year paper settings for DRAFT cards. KKM mode uses a compact template (KKM/nilai angka/nilai huruf/predikat/deskripsi, totals/rank, extracurriculars, personality/attendance, notes/signatures); the Nilai Huruf (spelled score) and Predikat columns are kept on one line, while Deskripsi Capaian may wrap. The headmaster name uses the card snapshot, then the headmaster active on `report_date`, then the current active headmaster. DRAFT cards have no final date and are marked as draft; responses use `Cache-Control: private, no-store`.
- `POST /batch-pdf`: Admin. Body `academic_year_id`, `semester`, `rombel_id`, optional `student_ids`. Returns one PDF for the selected cards using their common paper settings, limited by `REPORT_BATCH_LIMIT` (default 500). Returns 422 when selected FINAL snapshots use different paper sizes so mixed pages are not produced.

Guru e-Rapor scope:

- Requires an active `Teacher` profile. A teacher without one gets an empty `GET /context` and 403 on grade endpoints.
- **Wali kelas** (`rombels.homeroom_teacher_id`) may grade every available subject in the homeroom.
- **Guru mapel** is limited to subjects in `teacher_subjects`. The classes come from KBM `schedule_events` where the teacher is assigned, including `additional_rombels`.
- If an assigned subject has **no KBM schedule at all** in that academic year, every rombel of that year is opened for that subject (fallback). If the subject is scheduled (including for another teacher), a teacher without a matching schedule pair gets no class for it.
- A teacher with both roles gets the union: all subjects in the homeroom, plus scheduled/fallback subjects in other classes.
- **Rekap wali kelas** is separate from grade scope: non-admin access is granted only by a direct `rombels.homeroom_teacher_id` assignment (not by subject teaching or scheduling) through `/erapor/homeroom/*`. Admin retains access to every class.
- Admin-only endpoints remain `GET /profile`, `GET/PUT /paper-settings`, the card list/editor/delete endpoints, finalize, reopen, and batch PDF. The single-card PDF endpoint is also available to the homeroom teacher of the card's class for review/download.

E-Rapor configuration:

- `REPORT_GRADING_MODE`: `K13` (code default), `MERDEKA`, or `KKM` (Docker Compose default).
- `REPORT_BATCH_LIMIT`: maximum cards per batch PDF (default 500).
- Report paper settings are stored on the singleton `school_profiles` row (`report_paper_size`, `report_paper_width_mm`, `report_paper_height_mm`, `report_margin`) and are edited through `PUT /erapor/paper-settings`. Defaults are A4, 210 × 297 mm, and Normal 15 mm.
- School name/address/city/NPSN/logo/headmaster come from the School Configuration tables, not environment variables.
- `report_cards.headmaster_name` is a snapshot taken at finalization. A historical print therefore keeps the headmaster active on the report date even if the history is edited later. When the snapshot is empty, PDF generation falls back to the headmaster active on `report_date`, then to the current active headmaster. Migration `0014_erapor_headmaster_backfill` fills empty snapshots on already-finalized cards.

KKM master-data extensions:

- Students accept `nis` (optional, unique when present) and `parent_name`; search also matches NIS.
- Rombels accept `class_level` (for example `VII (Tujuh)`).
- Subjects accept `category` (`WAJIB`, `PILIHAN`, or `MULOK`), `sort_order`, and `default_kkm`. `sort_order` is the e-Rapor subject order (1 = top; default 999 = end of list). Both `/management/subjects` and `/erapor/subjects` sort by `sort_order`, then name. Migration `0017_subject_erapor_order` backfills the 13 canonical subject positions, places other subjects at 100+, and refreshes draft report-card snapshots; finalized cards keep their frozen order.
- Extracurricular master data is available at `GET/POST/PUT/DELETE /api/v1/management/extracurriculars`; each row belongs to an academic year and has `name`, `sort_order`, and `is_active`. Names are unique per academic year; DELETE deactivates.
- Report-card extracurricular rows reference `extracurricular_id`; the report stores a name snapshot. Finalization adds any active master rows missing from the card.
- The KKM PDF prints foundation/accreditation/contact fields from School Configuration, NIS/class/parent snapshots from the report card, KKM and numeric/spelled scores per subject, achievements, total/average/rank, extracurriculars, personality aspects, attendance, and the parent/headmaster/homeroom-teacher signature block.

Penilaian terpadu (`/api/v1/erapor` and session attendance):

- `GET /erapor/terms?academic_year_id=`: Admin or Guru. Lists semester periods with dates and the active composition version.
- `PUT /erapor/terms`: Admin. Upserts `{academic_year_id, semester, start_date, end_date}`. Rejects an end date before the start date and any overlap with another period (409).
- `GET /erapor/assessment-schemes?term_id=`: Admin or Guru. Returns the active scheme and all retained versions.
- `POST /erapor/assessment-schemes/preview`: Admin. Same body as create. Returns normalized weights, counts of DRAFT/FINAL cards, evaluated/changed/incomplete subjects, and warnings without changing data.
- `POST /erapor/assessment-schemes`: Admin. Creates a new active version (older versions become inactive). Body includes the four source checkboxes and weights (0–100), dashboard thresholds, and attendance thresholds. At least one academic source is required; checked sources need positive weight; the good threshold must exceed the attention threshold. Rapor FINAL is never changed. When a DRAFT subject with legacy manual scores is first recomputed, those scores are retained inside `grade_breakdown.legacy_manual` for audit.
- `GET /erapor/exam-grades?term_id=&rombel_id=&subject_id=&component=`: Admin or scoped Guru. Matrix of active students with existing Mid Semester or UAS knowledge/skills, report-card status, and per-student lock. Access follows the existing subject/rombel e-Rapor scope.
- `PUT /erapor/exam-grades`: Same query parameters. Saves nullable knowledge/skills for a batch of students. Clearing both removes the component row. A FINAL report locks its student (409).
- `GET /erapor/grades` remains compatible. When the period has an active scheme, each row includes calculated `knowledge_score`, `skills_score`, `final_score`, `missing_sources`, and `grade_breakdown`, with `formula_active=true` and `scheme_version`.
- `PUT /erapor/grades` returns 409 on a period with an active scheme; manual finals are not accepted.
- `GET /erapor/dashboard/academic?term_id=&rombel_id=&subject_id=`: Admin or scoped Guru. Returns UAS summary rows (completion, averages, below-KKM counts), student achievement rows (`is_good`/`needs_improvement` against configurable analytic thresholds), and homeroom attendance rows (full-alpha days, late sessions, suspected-truancy days). Subject teachers receive no whole-day attendance rows.
- `PUT /attendance/daily/sessions/{id}/material`: Owner teacher or Admin, session still open. Upserts plain text up to 5,000 characters; closed sessions return 409.
- `GET /attendance/daily/sessions/{id}/grades`: Owner teacher or Admin. Returns session roster with knowledge/skills and per-student lock when the report is FINAL.
- `PUT /attendance/daily/sessions/{id}/grades`: Batch upsert for an open session. Nullable knowledge/skills; zero is stored as a real score; both null clears the row. Non-owner access is 403 and a FINAL student is 409.
