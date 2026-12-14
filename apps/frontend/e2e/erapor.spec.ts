import { expect, test, type Download } from "@playwright/test";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

async function verifyPdf(download: Download) {
  expect(download.suggestedFilename()).toContain("rapor");
  const stream = await download.createReadStream();
  expect(stream).not.toBeNull();
  const chunks: Buffer[] = [];
  for await (const chunk of stream!) chunks.push(Buffer.from(chunk));
  const content = Buffer.concat(chunks);
  expect(content.subarray(0, 5).toString()).toBe("%PDF-");
  expect(content.includes(Buffer.from("/MediaBox [ 0 0 595"))).toBe(true);
  expect(content.includes(Buffer.from("Cambria"))).toBe(true);
  expect(content.includes(Buffer.from("Helvetica"))).toBe(false);
}

test.beforeEach(async ({ page }) => login(page));

test("admin inputs grades, finalizes, and downloads report card PDFs", async ({
  page,
}) => {
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  const headmaster = await page.request.post(
    "http://127.0.0.1:18001/api/v1/school-profile/headmasters",
    {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        name: "Kepala E2E",
        start_date: "2020-01-01",
        end_date: null,
        close_current: true,
      },
    },
  );
  expect(headmaster.status()).toBe(201);

  const years = await page.request.get(
    "http://127.0.0.1:18001/api/v1/management/academic-years",
    { headers: { Authorization: `Bearer ${token}` } },
  );
  expect(years.status()).toBe(200);
  const yearList = (await years.json()) as { id: string; is_active: boolean }[];
  const activeYear = yearList.find((year) => year.is_active) || yearList[0];
  const ekskulName = `E2E Ekskul ${Date.now().toString().slice(-7)}`;
  const ekskul = await page.request.post(
    "http://127.0.0.1:18001/api/v1/management/extracurriculars",
    {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        academic_year_id: activeYear.id,
        name: ekskulName,
        sort_order: 1,
        is_active: true,
      },
    },
  );
  expect(ekskul.status()).toBe(201);

  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();

  await expect(page.getByLabel("KKM mapel")).toBeVisible();
  await page.getByLabel("KKM mapel").fill("70");
  const rows = page.locator(".erapor-grade-table tbody tr");
  await expect(rows).toHaveCount(2);
  const studentRow = rows.filter({ hasText: "E2E Siswa" });
  await studentRow.getByLabel("Nilai E2E Siswa").fill("85");
  await studentRow.getByLabel("Deskripsi E2E Siswa").fill("Baik");
  const otherRow = rows.filter({ hasText: "E2E Report Siswa" });
  await otherRow.getByLabel("Nilai E2E Report Siswa").fill("75");

  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByText("Nilai disimpan")).toBeVisible();
  await expect(studentRow.getByLabel("Nilai E2E Siswa")).toHaveValue("85");
  await expect(studentRow.locator('[data-label="Predikat"]')).toHaveText("A");
  await expect(otherRow.locator('[data-label="Predikat"]')).toHaveText("B");

  await studentRow.getByRole("link", { name: "Rapor" }).click();
  await expect(page).toHaveURL(/\/erapor\/rapor/);
  await expect(page.getByRole("heading", { name: "E2E Siswa" }).first()).toBeVisible();
  await expect(page.getByText("E2E Matematika").first()).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Predikat" })).toBeVisible();
  await expect(page.locator('[data-label="Predikat"]').first()).toHaveText("A");
  await expect(page.getByText(ekskulName).first()).toBeVisible();
  await expect(page.locator(".erapor-headmaster-note")).toContainText("Kepala E2E");
  await expect(page.getByLabel("Tanggal rapor")).toHaveCount(0);
  await expect(page.getByLabel("Nama orang tua wali")).toHaveCount(0);
  await expect(page.getByLabel("Tempat rapor")).toHaveCount(0);
  await expect(page.locator(".erapor-readonly-summary")).toContainText("Orang tua/wali");
  await page.getByLabel(`Nilai ekstrakurikuler ${ekskulName}`).fill("B");
  await page.getByLabel(`Keterangan ekstrakurikuler ${ekskulName}`).fill("Aktif");

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Finalisasi Rapor" }).click();
  await expect(page.getByText("Rapor difinalisasi")).toBeVisible();
  await expect(page.locator(".erapor-status-label")).toContainText("FINAL");

  const cardResponse = await page.request.get(
    `http://127.0.0.1:18001/api/v1/erapor/cards/${await page.evaluate(() => {
      const query = new URLSearchParams(window.location.search);
      return query.get("student_id") || "";
    })}`,
    {
      headers: { Authorization: `Bearer ${token}` },
      params: {
        academic_year_id: activeYear.id,
        semester: "GANJIL",
      },
    },
  );
  expect(cardResponse.status()).toBe(200);
  const card = await cardResponse.json();
  expect(card.report_date).toBeTruthy();
  expect(card.extracurriculars.some((item: { name: string }) => item.name === ekskulName)).toBe(true);

  const pdfDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "PDF" }).click();
  await verifyPdf(await pdfDownload);

  await page.getByRole("button", { name: "Daftar" }).click();
  await expect(page).toHaveURL(/\/erapor\/rapor/);
  const batchDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Batch PDF" }).click();
  await verifyPdf(await batchDownload);
});
