# Frontend E2E testing

The browser suite uses Playwright against the real Next.js frontend and FastAPI backend. It creates a separate Docker Compose project and a disposable PostgreSQL container named `absensi-smpi-e2e`; it does not connect to the development database or the Compose stack in `docker-compose.yml`.

## Required for frontend changes

Every frontend feature and bug fix must be covered by Playwright E2E tests before it is considered complete. Add or update tests for the changed user-visible behavior, run the targeted test while iterating, then run the full suite with `npm run e2e`. Fix any product bugs revealed by the tests and rerun the affected test and the full suite. If infrastructure prevents the suite from running, report that limitation explicitly; do not mark E2E verification as passed.

## Requirements

- Node.js 20+ and npm
- Docker with the Compose plugin

## Run

From `apps/frontend`:

```bash
npm ci
npm run e2e:install
npm run e2e
```

`npm run e2e` rebuilds and migrates the isolated test backend, seeds deterministic Admin/Guru accounts and school data, starts the backend, starts the Next.js dev server on `127.0.0.1:3100`, runs Chromium tests, and removes only the `absensi-smpi-e2e` Compose containers afterward. The database is not persisted in a named volume.

To keep the test stack running while debugging:

```bash
npm run e2e:stack:up
npx playwright test --headed
npm run e2e:stack:down
```

Run one suite with `npm run e2e -- e2e/auth.spec.ts` or use Playwright options such as `--ui` and `--grep`. When using Playwright directly, the isolated backend must already be running with `npm run e2e:stack:up`.

Test credentials (hanya dibuat di database E2E sekali pakai): `e2e-admin` / `e2e-admin-pass`, `e2e-guru` / `e2e-guru-pass`, `e2e-mapel` / `e2e-mapel-pass` (guru mapel), `e2e-wali` / `e2e-wali-pass` (wali kelas), dan `e2e-ekskul` / `e2e-ekskul-pass` (Guru Ekskul).

## Coverage and limits

The tests cover every implemented frontend route, entry/login and role access, master-data creation and persistence, school configuration, report place and headmaster history, report paper settings (A4/F4/Custom Size and margins), per-year E-Rapor settings (paper, margin, grading mode) with DRAFT impact, extracurricular master data, E-Rapor KKM grade entry/finalization, admin rank override and PDF downloads, guru e-Rapor scoping (homeroom, subject teacher, combined roles), daily/exam attendance, extracurricular schedules/participant management/attendance/grades, face enrollment and face verification, card previews and PDF downloads, daily/KBM/exam report filters with PDF and Excel downloads, navigation on mobile, and scanner permission/dialog behavior including HTTPS secure-context guidance.

Face tests use the deterministic E2E-only stub engine (`FACE_ENGINE=stub`, database `*_e2e`); the backend image for E2E is built with `INSTALL_FACE_DEPS=0`, so the suite does not download or run OpenCV SFace. The stub still decodes real image files (invalid uploads are rejected) and hashes the bytes into a 128-d vector, so enrolling one image and verifying the same image matches while a different image does not. Enrollment is exercised through the live camera stream (Chromium fake media device) as well as the file-input fallback. Realtime framing guidance is covered through a deterministic E2E stub (`NEXT_PUBLIC_FACE_GUIDANCE_STUB=1`) that drives the ready/no-face/multiple/unavailable states, because the Chromium fake camera does not contain a real face; the actual MediaPipe detector is validated by the unit tests in `src/lib/face-guidance/` and the manual checklist in `face-attendance.md`. Recognition accuracy, pose/sharpness quality gates, and the real SFace/YuNet model are validated by `tests/test_face_engine.py` (opt-in) and manual checks described in `face-attendance.md`.

Playwright verifies the scanner UI and camera failure/permission path, not physical QR scanning, and the face camera path with a Chromium fake media stream, not a real webcam. It verifies PDF downloads, not printer output. Failure screenshots, traces, video, and the HTML report are written under `test-results/` and `playwright-report/`.

The single attendance face page (`/attendance/face`) is covered by a Playwright test that mocks `/attendance/face/scan` and `/attendance/face/record-bulk` while using real session/student fixtures. The old separate single/bulk face buttons are removed. Backend scan/record logic is covered by `tests/test_face_bulk.py`; the real SFace engine is covered by the opt-in engine test and manual checks.
