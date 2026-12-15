import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

async function apiToken(
  request: import("@playwright/test").APIRequestContext,
  username: string,
  password: string,
) {
  const response = await request.post(`${API_URL}/auth/login`, {
    data: { username, password },
  });
  expect(response.status()).toBe(200);
  return (await response.json()) as {
    access_token: string;
  };
}

test("admin finds a teacher grade context and switching subjects never keeps stale rows", async ({
  page,
}) => {
  await login(page);
  const adminToken = await page.evaluate(() => localStorage.getItem("access_token"));
  const adminHeaders = { Authorization: `Bearer ${adminToken}` };
  const suffix = Date.now().toString().slice(-7);
  const subjectName = `E2E Konteks ${suffix}`;
  let subjectId = "";
  let studentId = "";
  let rombelId = "";
  let yearId = "";
  let hadCard = false;

  try {
    const years = (await (
      await page.request.get(`${API_URL}/management/academic-years`, {
        headers: adminHeaders,
      })
    ).json()) as { id: string; is_active: boolean }[];
    const year = years.find((item) => item.is_active) || years[0];
    yearId = year.id;

    const rombels = (await (
      await page.request.get(`${API_URL}/management/rombels`, {
        headers: adminHeaders,
        params: { academic_year_id: year.id, limit: 100 },
      })
    ).json()) as { id: string; name: string }[];
    const rombel = rombels.find((item) => item.name === "E2E Kelas 7B");
    expect(rombel).toBeTruthy();
    rombelId = rombel!.id;

    const students = (await (
      await page.request.get(`${API_URL}/management/students`, {
        headers: adminHeaders,
        params: { rombel_id: rombel!.id, limit: 100 },
      })
    ).json()) as { id: string; full_name: string }[];
    const student = students.find((item) => item.full_name === "E2E Murid 7B");
    expect(student).toBeTruthy();
    studentId = student!.id;

    const subjectResponse = await page.request.post(
      `${API_URL}/management/subjects`,
      {
        headers: adminHeaders,
        data: {
          code: `CTX-${suffix}`,
          name: subjectName,
          category: "WAJIB",
          sort_order: 60,
          is_active: true,
        },
      },
    );
    expect(subjectResponse.status()).toBe(201);
    subjectId = ((await subjectResponse.json()) as { id: string }).id;

    const cardResponse = await page.request.get(
      `${API_URL}/erapor/cards/${studentId}`,
      {
        headers: adminHeaders,
        params: { academic_year_id: yearId, semester: "GANJIL" },
      },
    );
    hadCard = cardResponse.status() === 200;

    const teacher = await apiToken(page.request, "e2e-guru", "e2e-guru-pass");
    const teacherHeaders = { Authorization: `Bearer ${teacher.access_token}` };
    const saved = await page.request.put(`${API_URL}/erapor/grades`, {
      headers: teacherHeaders,
      data: {
        academic_year_id: yearId,
        semester: "GANJIL",
        rombel_id: rombelId,
        subject_id: subjectId,
        entries: [{ student_id: studentId, final_score: 87 }],
      },
    });
    expect(saved.status()).toBe(200);

    await page.goto("/erapor");
    await expect(
      page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
    ).toBeVisible();
    const recent = page
      .locator(".erapor-recent-item")
      .filter({ hasText: subjectName });
    await expect(recent).toBeVisible();
    await expect(recent).toContainText("E2E Kelas 7B");
    await expect(recent).toContainText("1 siswa sudah dinilai");
    await recent.click();

    await expect(page.getByLabel("Rombel")).toHaveValue(rombelId);
    await expect(page.getByLabel("Mata pelajaran")).toHaveValue(subjectId);
    await expect(page.locator(".erapor-grade-heading h3")).toHaveText(subjectName);
    const row = page
      .locator(".erapor-grade-table tbody tr")
      .filter({ hasText: "E2E Murid 7B" });
    await expect(row).toBeVisible();
    await expect(row.getByLabel("Nilai E2E Murid 7B")).toHaveValue("87");
    await expect(
      page.getByRole("button", { name: "Simpan Nilai" }),
    ).toBeEnabled();

    const subjects = (await (
      await page.request.get(`${API_URL}/erapor/subjects`, {
        headers: adminHeaders,
        params: {
          academic_year_id: yearId,
          rombel_id: rombelId,
          semester: "GANJIL",
        },
      })
    ).json()) as { id: string; name: string }[];
    const otherSubject = subjects.find((item) => item.name === "E2E IPA");
    expect(otherSubject).toBeTruthy();

    let releaseGrades: (() => void) | undefined;
    const gradesGate = new Promise<void>((resolve) => {
      releaseGrades = resolve;
    });
    let delayed = false;
    await page.route("**/api/v1/erapor/grades?**", async (route) => {
      const url = new URL(route.request().url());
      if (
        route.request().method() === "GET" &&
        url.searchParams.get("subject_id") === otherSubject!.id &&
        !delayed
      ) {
        delayed = true;
        await gradesGate;
      }
      await route.continue();
    });

    const pendingGrades = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === "GET" &&
        url.pathname.endsWith("/api/v1/erapor/grades") &&
        url.searchParams.get("subject_id") === otherSubject!.id
      );
    });
    await page.getByLabel("Mata pelajaran").selectOption(otherSubject!.id);
    await expect(page.locator(".erapor-grade-table")).toHaveCount(0);
    await expect(page.getByLabel("Nilai E2E Murid 7B")).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Simpan Nilai" }),
    ).toBeDisabled();
    releaseGrades?.();
    await pendingGrades;
    await expect(page.getByLabel("Mata pelajaran")).toHaveValue(
      otherSubject!.id,
    );
    await page.unroute("**/api/v1/erapor/grades?**");

    await page.getByLabel("Mata pelajaran").selectOption(subjectId);
    await expect(page.getByLabel("Mata pelajaran")).toHaveValue(subjectId);
    const newSemesterRequest = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === "GET" &&
        url.pathname.endsWith("/api/v1/erapor/subjects") &&
        url.searchParams.get("semester") === "GENAP"
      );
    });
    const newSemesterGrades = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === "GET" &&
        url.pathname.endsWith("/api/v1/erapor/grades") &&
        url.searchParams.get("semester") === "GENAP"
      );
    });
    await page.getByLabel("Semester").selectOption("GENAP");
    await Promise.all([newSemesterRequest, newSemesterGrades]);
    await expect(page.getByLabel("Mata pelajaran")).toHaveValue(subjectId);
    await expect(page.locator(".erapor-grade-heading h3")).toHaveText(subjectName);
  } finally {
    if (subjectId && studentId && rombelId && yearId) {
      const teacher = await apiToken(page.request, "e2e-guru", "e2e-guru-pass");
      const teacherHeaders = { Authorization: `Bearer ${teacher.access_token}` };
      await page.request.put(`${API_URL}/erapor/grades`, {
        headers: teacherHeaders,
        data: {
          academic_year_id: yearId,
          semester: "GANJIL",
          rombel_id: rombelId,
          subject_id: subjectId,
          entries: [{ student_id: studentId }],
        },
      });
      if (!hadCard) {
        await page.request.delete(`${API_URL}/erapor/cards/${studentId}`, {
          headers: adminHeaders,
          params: { academic_year_id: yearId, semester: "GANJIL" },
        });
      }
      await page.request.delete(`${API_URL}/management/subjects/${subjectId}`, {
        headers: adminHeaders,
      });
    }
  }
});
