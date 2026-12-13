import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

async function login(
  page: import("@playwright/test").Page,
  username: string,
  password: string,
) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill(username);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/attendance$/);
}

async function openERapor(page: import("@playwright/test").Page) {
  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();
  await expect(page.getByLabel("Tahun ajaran")).toBeVisible();
}

async function selectSubject(
  page: import("@playwright/test").Page,
  name: string,
) {
  const select = page.getByLabel("Mata pelajaran");
  const value = await select
    .locator("option")
    .filter({ hasText: name })
    .first()
    .getAttribute("value");
  expect(value).toBeTruthy();
  const gradesLoaded = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      response.request().method() === "GET" &&
      url.pathname.endsWith("/api/v1/erapor/grades") &&
      url.searchParams.get("subject_id") === value
    );
  });
  await select.selectOption(value!);
  await gradesLoaded;
  await expect(page.locator(`[data-grades-subject="${value}"]`)).toBeVisible();
}

test("combined homeroom and subject teacher gets both scopes", async ({ page }) => {
  await login(page, "e2e-guru", "e2e-guru-pass");
  await openERapor(page);

  await expect(page.locator(".erapor-role-badge")).toContainText(
    "Wali Kelas + Guru Mapel",
  );
  await expect(page.locator(".erapor-teacher-scope")).toContainText(
    "Wali kelas: E2E Kelas 7B",
  );
  await expect(page.locator(".erapor-teacher-scope")).toContainText(
    "Guru mapel: E2E Matematika",
  );

  await page.getByLabel("Rombel").selectOption({ label: "E2E Kelas 7B (wali kelas)" });
  await expect(page.getByLabel("Mata pelajaran")).toContainText("E2E IPA");
  await selectSubject(page, "E2E IPA");
  await page.getByLabel("KKM mapel").fill("70");
  await page.getByLabel("Nilai E2E Murid 7B").fill("82");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByText("Nilai disimpan")).toBeVisible();
  await expect(page.getByLabel("Nilai E2E Murid 7B")).toHaveValue("82");

  // Outside the homeroom, the combined teacher only gets the scheduled subject.
  await page.getByLabel("Rombel").selectOption({ label: "E2E Kelas 7F" });
  const subjectOptions = page.getByLabel("Mata pelajaran").locator("option");
  await expect(subjectOptions).toHaveCount(1);
  await expect(subjectOptions).toContainText("E2E Matematika");
  await page.getByLabel("KKM mapel").fill("70");
  await page.getByLabel("Nilai E2E Murid 7F").fill("78");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByLabel("Nilai E2E Murid 7F")).toHaveValue("78");
});

test("subject teacher only sees assigned subject and scheduled classes", async ({ page }) => {
  await login(page, "e2e-mapel", "e2e-mapel-pass");
  await openERapor(page);

  await expect(page.locator(".erapor-role-badge")).toContainText("Guru Mapel");
  await expect(page.locator(".erapor-teacher-scope")).toContainText(
    "Guru mapel: E2E IPA",
  );

  const rombelOptions = page.getByLabel("Rombel").locator("option");
  await expect(rombelOptions).toHaveCount(2);
  await expect(page.getByLabel("Rombel")).toContainText("E2E Kelas 7C");
  await expect(page.getByLabel("Rombel")).toContainText("E2E Kelas 7D");

  await page.getByLabel("Rombel").selectOption({ label: "E2E Kelas 7C" });
  const subjectOptions = page.getByLabel("Mata pelajaran").locator("option");
  await expect(subjectOptions).toHaveCount(1);
  await expect(subjectOptions).toContainText("E2E IPA");

  await page.getByLabel("KKM mapel").fill("70");
  await page.getByLabel("Nilai E2E Murid 7C").fill("88");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByLabel("Nilai E2E Murid 7C")).toHaveValue("88");

  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  const paper = await page.request.get(`${API_URL}/erapor/paper-settings`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(paper.status()).toBe(403);
  const cards = await page.request.get(`${API_URL}/erapor/cards`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(cards.status()).toBe(403);

  await page.goto("/erapor/rapor");
  await expect(page).toHaveURL(/\/attendance$/);
});

test("homeroom-only teacher can grade every subject in the homeroom", async ({ page }) => {
  await login(page, "e2e-wali", "e2e-wali-pass");
  await openERapor(page);

  await expect(page.locator(".erapor-role-badge")).toContainText("Wali Kelas");
  await expect(page.locator(".erapor-teacher-scope")).toContainText(
    "Wali kelas: E2E Kelas 7E",
  );

  const rombelOptions = page.getByLabel("Rombel").locator("option");
  await expect(rombelOptions).toHaveCount(1);
  await expect(rombelOptions).toContainText("E2E Kelas 7E");

  await expect(page.getByLabel("Mata pelajaran")).toContainText("E2E Matematika");
  await expect(page.getByLabel("Mata pelajaran")).toContainText("E2E IPA");
  await selectSubject(page, "E2E IPA");
  await page.getByLabel("KKM mapel").fill("70");
  await page.getByLabel("Nilai E2E Murid 7E").fill("85");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByLabel("Nilai E2E Murid 7E")).toHaveValue("85");
});
