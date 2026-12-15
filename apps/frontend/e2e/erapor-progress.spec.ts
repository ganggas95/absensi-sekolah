import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

test.use({ hasTouch: true });

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

async function openProgressClass(
  page: import("@playwright/test").Page,
  academicYearId: string,
  rombelId: string,
) {
  await page.goto("/erapor/rapor");
  await expect(page.getByRole("heading", { name: "Rapor kelas" })).toBeVisible();
  await page.getByRole("button", { name: "Filter" }).click();
  const dialog = page.getByRole("dialog", { name: "Filter rapor" });
  await dialog.getByLabel("Tahun ajaran").selectOption(academicYearId);
  await dialog.getByLabel("Semester").selectOption("GANJIL");
  await dialog.getByLabel("Rombel").selectOption(rombelId);
  await dialog.getByRole("button", { name: "Terapkan filter" }).click();
  await expect(dialog).toBeHidden();
}

test("subject progress tooltip lists missing subjects without extra requests", async ({
  page,
}) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  const headers = { Authorization: `Bearer ${token}` };
  const yearsResponse = await page.request.get(
    `${API_URL}/management/academic-years`,
    { headers },
  );
  const years = (await yearsResponse.json()) as { id: string; is_active: boolean }[];
  const year = years.find((item) => item.is_active) || years[0];

  const rombelsResponse = await page.request.get(
    `${API_URL}/management/rombels`,
    { headers, params: { academic_year_id: year.id, limit: 100 } },
  );
  const rombels = (await rombelsResponse.json()) as { id: string; name: string }[];
  const rombel = rombels.find((item) => item.name === "E2E Kelas 7A");
  expect(rombel).toBeTruthy();

  const studentsResponse = await page.request.get(
    `${API_URL}/management/students`,
    { headers, params: { rombel_id: rombel!.id, limit: 100 } },
  );
  const students = (await studentsResponse.json()) as {
    id: string;
    full_name: string;
  }[];
  const first = students.find((item) => item.full_name === "E2E Siswa");
  const second = students.find((item) => item.full_name === "E2E Report Siswa");
  expect(first).toBeTruthy();
  expect(second).toBeTruthy();

  const subjectsResponse = await page.request.get(`${API_URL}/erapor/subjects`, {
    headers,
    params: {
      academic_year_id: year.id,
      rombel_id: rombel!.id,
      semester: "GANJIL",
    },
  });
  const subjects = (await subjectsResponse.json()) as {
    id: string;
    name: string;
    in_schedule: boolean;
  }[];
  const scheduled = subjects.find(
    (item) => item.name === "E2E Matematika" && item.in_schedule,
  );
  expect(scheduled).toBeTruthy();

  for (const student of [first!, second!]) {
    const deleteResponse = await page.request.delete(
      `${API_URL}/erapor/cards/${student.id}`,
      {
        headers,
        params: {
          academic_year_id: year.id,
          semester: "GANJIL",
        },
      },
    );
    expect([204, 404]).toContain(deleteResponse.status());
  }

  await openProgressClass(page, year.id, rombel!.id);
  await expect(page.getByRole("columnheader", { name: "Progres Nilai" })).toBeVisible();

  const firstRow = page.locator("tr").filter({ hasText: "E2E Siswa" });
  const secondRow = page.locator("tr").filter({ hasText: "E2E Report Siswa" });
  await expect(firstRow).toBeVisible();
  await expect(secondRow).toBeVisible();

  const firstProgress = firstRow.getByRole("button", {
    name: /Progres nilai E2E Siswa: 0%, 0 dari 1 mapel sudah dinilai/,
  });
  const secondProgress = secondRow.getByRole("button", {
    name: /Progres nilai E2E Report Siswa: 0%, 0 dari 1 mapel sudah dinilai/,
  });
  await expect(firstProgress).toContainText("0%");
  await expect(firstProgress).toContainText("0/1");

  const apiRequests: string[] = [];
  const recordRequest = (request: import("@playwright/test").Request) => {
    if (request.url().startsWith(API_URL)) apiRequests.push(request.url());
  };
  page.on("request", recordRequest);
  await page.waitForTimeout(300);
  apiRequests.length = 0;

  await firstProgress.hover();
  const tooltip = page.getByRole("tooltip");
  await expect(tooltip).toBeVisible();
  await expect(tooltip).toContainText("Nilai belum diinput");
  await expect(tooltip).toContainText("E2E Matematika");
  expect(apiRequests).toEqual([]);

  await firstProgress.focus();
  await expect(tooltip).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(tooltip).toBeHidden();
  page.off("request", recordRequest);

  await page.setViewportSize({ width: 390, height: 844 });
  await secondProgress.tap();
  await expect(tooltip).toBeVisible();
  await expect(tooltip).toContainText("E2E Matematika");
  const triggerBox = await secondProgress.boundingBox();
  expect(triggerBox).not.toBeNull();
  expect(triggerBox!.height).toBeGreaterThanOrEqual(44);
  const tooltipBox = await tooltip.boundingBox();
  expect(tooltipBox).not.toBeNull();
  expect(tooltipBox!.x).toBeGreaterThanOrEqual(0);
  expect(tooltipBox!.x + tooltipBox!.width).toBeLessThanOrEqual(390);
  expect(tooltipBox!.y).toBeGreaterThanOrEqual(0);
  expect(tooltipBox!.y + tooltipBox!.height).toBeLessThanOrEqual(844);
  await page.keyboard.press("Escape");

  const gradeResponse = await page.request.put(`${API_URL}/erapor/grades`, {
    headers,
    data: {
      academic_year_id: year.id,
      semester: "GANJIL",
      rombel_id: rombel!.id,
      subject_id: scheduled!.id,
      entries: [
        {
          student_id: first!.id,
          knowledge_score: 85,
          skills_score: 80,
        },
      ],
    },
  });
  expect(gradeResponse.status()).toBe(200);

  await page.setViewportSize({ width: 1280, height: 900 });
  await openProgressClass(page, year.id, rombel!.id);
  const completedProgress = page
    .locator("tr")
    .filter({ hasText: "E2E Siswa" })
    .getByRole("button", {
      name: /Progres nilai E2E Siswa: 100%, 1 dari 1 mapel sudah dinilai/,
    });
  await expect(completedProgress).toContainText("100%");
  await completedProgress.hover();
  await expect(page.getByRole("tooltip")).toContainText("Nilai rapor lengkap");

  for (const student of [first!, second!]) {
    const cleanup = await page.request.delete(
      `${API_URL}/erapor/cards/${student.id}`,
      {
        headers,
        params: {
          academic_year_id: year.id,
          semester: "GANJIL",
        },
      },
    );
    expect([204, 404]).toContain(cleanup.status());
  }

  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();
});
