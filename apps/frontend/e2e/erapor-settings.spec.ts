import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

test("admin applies per-year E-Rapor settings and warns about DRAFT cards", async ({
  page,
}) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };
  const suffix = Date.now().toString().slice(-6);

  const yearResponse = await page.request.post(`${API_URL}/management/academic-years`, {
    headers,
    data: { year_name: `E2E Set ${suffix}`, is_active: false },
  });
  expect(yearResponse.status()).toBe(201);
  const year = await yearResponse.json();

  const rombelResponse = await page.request.post(`${API_URL}/management/rombels`, {
    headers,
    data: { name: `E2E Settings ${suffix}`, academic_year_id: year.id },
  });
  expect(rombelResponse.status()).toBe(201);
  const rombel = await rombelResponse.json();

  const studentResponse = await page.request.post(`${API_URL}/management/students`, {
    headers,
    data: { full_name: `E2E Settings Siswa ${suffix}`, rombel_id: rombel.id },
  });
  expect(studentResponse.status()).toBe(201);
  const student = await studentResponse.json();

  const subjectsResponse = await page.request.get(`${API_URL}/erapor/subjects`, {
    headers,
    params: {
      academic_year_id: year.id,
      rombel_id: rombel.id,
      semester: "GANJIL",
    },
  });
  expect(subjectsResponse.status()).toBe(200);
  const subjects = await subjectsResponse.json();
  const subject = subjects.find((item: { code: string }) => item.code === "E2E-MTK");
  expect(subject).toBeTruthy();

  const initialSettings = await page.request.put(
    `${API_URL}/erapor/settings`,
    {
      headers,
      params: { academic_year_id: year.id },
      data: {
        grading_mode: "K13",
        paper: {
          size: "A4",
          margin: "NORMAL",
          custom_width_mm: 210,
          custom_height_mm: 297,
        },
      },
    },
  );
  expect(initialSettings.status()).toBe(200);

  const cardResponse = await page.request.put(
    `${API_URL}/erapor/cards/${student.id}`,
    {
      headers,
      params: { academic_year_id: year.id, semester: "GANJIL" },
      data: {
        rombel_id: rombel.id,
        grading_mode: "K13",
        subjects: [
          { subject_id: subject.id, knowledge_score: 85, skills_score: 75 },
        ],
      },
    },
  );
  expect(cardResponse.status()).toBe(200);
  expect((await cardResponse.json()).grading_mode).toBe("K13");

  await page.goto("/erapor/settings");
  await expect(
    page.getByRole("heading", { name: "Pengaturan E-Rapor" }).first(),
  ).toBeVisible();
  await page.getByLabel("Tahun ajaran").selectOption(year.id);
  await expect(page.getByText(/rapor berstatus DRAFT/)).toBeVisible();

  await page.getByLabel("Mode rapor").selectOption("KKM");
  await page.getByLabel("Ukuran kertas").selectOption("F4");
  await page.getByLabel("Margin").selectOption("NARROW");
  await page.getByRole("button", { name: "Simpan & Terapkan" }).click();

  const dialog = page.getByRole("dialog", { name: "Terapkan Pengaturan E-Rapor?" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("Rapor FINAL tidak diubah");
  await dialog.getByRole("button", { name: "Ya, terapkan" }).click();
  await expect(page.getByText("Pengaturan E-Rapor diterapkan")).toBeVisible();
  await expect(page.locator(".erapor-settings-preview")).toContainText("F4");
  await expect(page.locator(".erapor-settings-preview")).toContainText("Narrow");

  const updatedCard = await page.request.get(
    `${API_URL}/erapor/cards/${student.id}`,
    {
      headers,
      params: { academic_year_id: year.id, semester: "GANJIL" },
    },
  );
  expect(updatedCard.status()).toBe(200);
  expect((await updatedCard.json()).grading_mode).toBe("KKM");

  // Mode is locked by the year setting: a per-card override is ignored.
  const lockedCard = await page.request.put(
    `${API_URL}/erapor/cards/${student.id}`,
    {
      headers,
      params: { academic_year_id: year.id, semester: "GANJIL" },
      data: { grading_mode: "K13" },
    },
  );
  expect(lockedCard.status()).toBe(200);
  expect((await lockedCard.json()).grading_mode).toBe("KKM");
});
