import { expect, test } from "@playwright/test";

const API = "http://127.0.0.1:18001/api/v1";

// Two tiny but distinct JPEGs. The E2E backend uses the deterministic stub
// engine, which hashes the uploaded bytes into a 128-d unit vector.
const FACE_A = Buffer.from(
  "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4RDgsLEBYQERMUFRUVDA8XGBYUGBIUFRT/2wBDAQMEBAUEBQkFBQkUDQsNFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBT/wAARCAAMAAwDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDxSiiivzc/tU//2Q==",
  "base64",
);

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("navigation")).toBeVisible();
}

function makassarWeekday(): number {
  const label = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    timeZone: "Asia/Makassar",
  }).format(new Date());
  return ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(label);
}

function makassarTime(): { hours: number; minutes: number } {
  const label = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Makassar",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(new Date());
  const [hours, minutes] = label.split(":").map(Number);
  return { hours, minutes };
}

function clock(minutes: number): string {
  const safe = ((minutes % 1440) + 1440) % 1440;
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(
    safe % 60,
  ).padStart(2, "0")}:00`;
}

async function createScenario(page: import("@playwright/test").Page) {
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  if (!token) throw new Error("Admin access token is missing.");
  const headers = { Authorization: `Bearer ${token}` };
  const get = async (path: string) => {
    const response = await page.request.get(`${API}${path}`, { headers });
    expect(response.status()).toBe(200);
    return response.json();
  };
  const create = async (path: string, data: Record<string, unknown>) => {
    const response = await page.request.post(`${API}${path}`, { headers, data });
    expect(response.status()).toBe(201);
    return response.json();
  };

  const suffix = Date.now().toString().slice(-7);
  const years = await get("/management/academic-years");
  const year = years.find((item: { is_active: boolean }) => item.is_active);
  expect(year).toBeTruthy();
  const subjects = await get("/management/subjects");
  const subject = subjects.find((item: { code: string }) => item.code === "E2E-MTK");
  expect(subject).toBeTruthy();

  const teacherUser = await create("/management/users", {
    username: `wajah-guru-${suffix}`,
    password: "wajah-guru-pass",
    full_name: `Guru Wajah ${suffix}`,
    role: "GURU",
  });
  const teacher = await create("/management/teachers", {
    user_id: teacherUser.id,
    nip: `WG-${suffix}`,
  });
  await page.request.put(`${API}/management/teachers/${teacher.id}/subjects`, {
    headers,
    data: { subject_ids: [subject.id] },
  });
  const rombel = await create("/management/rombels", {
    name: `Wajah E2E ${suffix}`,
    academic_year_id: year.id,
  });
  const student = await create("/management/students", {
    full_name: `Siswa Wajah ${suffix}`,
    nisn: `WF-${suffix}`,
    gender: "L",
    rombel_id: rombel.id,
  });
  const { hours, minutes } = makassarTime();
  const now = hours * 60 + minutes;
  let start = now + 2;
  let end = now + 62;
  if (end >= 24 * 60) {
    start = 0;
    end = 23 * 60 + 59;
  }
  await create("/schedules/events", {
    event_type: "KBM",
    title: `Wajah E2E ${suffix}`,
    academic_year_id: year.id,
    rombel_id: rombel.id,
    subject_id: subject.id,
    teacher_id: teacher.id,
    day_of_week: String(makassarWeekday()),
    start_time: clock(start),
    end_time: clock(end),
  });
  return {
    student,
    studentName: student.full_name,
    scheduleTitle: `Wajah E2E ${suffix}`,
    headers,
  };
}

async function openFaceSession(
  page: import("@playwright/test").Page,
  scheduleTitle: string,
) {
  await page.goto("/attendance");
  await page.getByRole("button", { name: new RegExp(scheduleTitle) }).click();
  await page.getByRole("button", { name: "Buka sesi absensi" }).click();
  await expect(page.getByRole("button", { name: "Tutup sesi absensi" })).toBeVisible();
}

async function enrollViaApi(
  page: import("@playwright/test").Page,
  studentId: string,
  headers: { Authorization: string },
) {
  const enrolled = await page.request.post(
    `${API}/management/students/${studentId}/faces/enroll`,
    {
      headers,
      multipart: {
        images: { name: "wajah.jpg", mimeType: "image/jpeg", buffer: FACE_A },
      },
    },
  );
  expect(enrolled.status()).toBe(201);
}

test("enrolls one face template through the admin modal", async ({ page }) => {
  await login(page);
  const scenario = await createScenario(page);
  await page.goto("/management/students");
  await page.getByLabel("Cari Siswa").fill(scenario.studentName);
  const row = page.locator("tbody tr").filter({ hasText: scenario.studentName });
  await row.getByRole("button", { name: /Wajah 0/ }).click();
  const dialog = page.getByRole("dialog", { name: "Data wajah siswa" });
  await expect(dialog).toBeVisible();
  await dialog.locator('input[type="file"]').setInputFiles({
    name: "wajah.jpg",
    mimeType: "image/jpeg",
    buffer: FACE_A,
  });
  const responsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/faces/enroll"),
  );
  await dialog.getByRole("button", { name: /Simpan foto \(1\)/ }).click();
  expect((await responsePromise).status()).toBe(201);
  await expect(dialog.locator(".face-template-item")).toHaveCount(1);
});

test("attendance uses one Absensi Wajah page and submits confirmed students", async ({ page }) => {
  await login(page);
  const scenario = await createScenario(page);
  await enrollViaApi(page, scenario.student.id, scenario.headers);
  await openFaceSession(page, scenario.scheduleTitle);

  const scanFace = {
    index: 0,
    bbox: [100, 80, 320, 360],
    quality: { width: 640, height: 480, det_score: 0.93 },
    status: "MATCHED",
    reason: "MATCHED",
    message: "Wajah cocok.",
    similarity: 0.9,
    student: { id: scenario.student.id, full_name: scenario.studentName },
    already_recorded: false,
  };
  await page.route("**/api/v1/attendance/face/scan", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        faces: [scanFace],
        matched_count: 1,
        unknown_count: 0,
        message: "1 wajah terdeteksi.",
        width: 640,
        height: 480,
        processing_ms: 120,
      }),
    }),
  );
  await page.route("**/api/v1/attendance/face/record-bulk", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        recorded: [
          {
            student_id: scenario.student.id,
            full_name: scenario.studentName,
            already_recorded: false,
            attendance: null,
          },
        ],
        recorded_count: 1,
        already_count: 0,
        message: "1 siswa berhasil tercatat.",
      }),
    }),
  );

  await page.getByRole("button", { name: "Absensi Wajah" }).click();
  await expect(page).toHaveURL(/\/attendance\/face\?/);
  await expect(page.getByRole("heading", { name: /Absensi Wajah/ }).first()).toBeVisible();
  await expect(page.getByText(/Arahkan kamera ke seluruh wajah/)).toBeVisible();
  await expect(page.getByText("Aktif").first()).toBeVisible();
  await page.getByRole("button", { name: "Aktifkan kamera" }).click();

  await expect(page.getByText(scenario.studentName).first()).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText("Hadir").first()).toBeVisible();

  await page.getByRole("button", { name: /Submit Absensi/ }).click();
  const confirm = page.getByRole("dialog", { name: "Cross-check absensi wajah" });
  await expect(confirm).toBeVisible();
  await confirm.getByRole("button", { name: "Tutup", exact: true }).click();
  await expect(confirm).toHaveCount(0);
  await expect(page.getByText(scenario.studentName).first()).toBeVisible();

  await page.getByRole("button", { name: /Submit Absensi/ }).click();
  await confirm.getByRole("button", { name: "Kirim Absensi" }).click();
  await expect(page).toHaveURL(/\/attendance$/);
});

test("admin face-testing page detects and matches an enrolled student", async ({ page }) => {
  await login(page);
  const scenario = await createScenario(page);
  await enrollViaApi(page, scenario.student.id, scenario.headers);

  await page.goto("/management/face-testing");
  await expect(
    page.getByRole("heading", { name: "Tes Pengenalan Wajah" }).first(),
  ).toBeVisible();

  const responsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/management/face-test"),
  );
  await page.locator('input[type="file"]').setInputFiles({
    name: "wajah-tes.jpg",
    mimeType: "image/jpeg",
    buffer: FACE_A,
  });
  expect((await responsePromise).status()).toBe(200);
  await expect(page.getByText(scenario.studentName).first()).toBeVisible();
  await expect(page.getByText("Cocok").first()).toBeVisible();
});

test("admin face-testing realtime mode shows a stable candidate label", async ({ page }) => {
  await login(page);
  const scenario = await createScenario(page);
  const previewFace = {
    index: 0,
    bbox: [120, 80, 420, 380],
    quality: { width: 640, height: 480, det_score: 0.94, sharpness: 120 },
    status: "MATCHED",
    reason: "MATCHED",
    message: `Wajah cocok dengan ${scenario.studentName}.`,
    similarity: 0.92,
    student: { id: scenario.student.id, full_name: scenario.studentName },
    candidates: [
      {
        student: { id: scenario.student.id, full_name: scenario.studentName },
        similarity: 0.92,
      },
    ],
  };
  const preview = {
    primary: previewFace,
    faces: [previewFace],
    threshold: 0.4,
    margin: 0.05,
    model_name: "sface",
    engine: "sface",
    width: 640,
    height: 480,
    processing_ms: 120,
  };
  let frameRequests = 0;
  await page.route("**/api/v1/management/face-test/frame", (route) => {
    frameRequests += 1;
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(preview),
    });
  });

  await page.goto("/management/face-testing");
  await page.getByRole("button", { name: "Mulai realtime" }).click();
  await expect(page.locator(".face-test-live-label")).toContainText(
    scenario.studentName,
    { timeout: 15_000 },
  );
  await expect(page.locator(".face-test-live-label")).toContainText("92%");
  expect(frameRequests).toBeGreaterThanOrEqual(2);
  await page.getByRole("button", { name: "Hentikan" }).click();
  await expect(page.getByRole("button", { name: "Mulai realtime" })).toBeVisible();
});
