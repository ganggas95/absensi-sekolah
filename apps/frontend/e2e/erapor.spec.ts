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

test("grade input header shows A–D intervals derived from the KKM", async ({
  page,
}) => {
  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();
  const kkm = page.getByLabel("KKM mapel");
  const interval = page.getByLabel("Panjang interval");
  await expect(kkm).toBeVisible();
  await expect(interval).toBeVisible();
  await expect(page.locator(".erapor-grade-table tbody tr")).toHaveCount(2);

  const legend = page.getByRole("region", { name: "Interval nilai" });
  await expect(legend).toBeVisible();

  await kkm.fill("");
  await interval.fill("");
  await expect(legend).toContainText("tanpa KKM");
  await expect(legend.locator("li strong")).toHaveText(["D", "C", "B", "A"]);
  await expect(
    legend.getByRole("listitem", { name: "Nilai A: 90 sampai 100" }),
  ).toBeVisible();

  await kkm.fill("65");
  await expect(legend).toContainText("berdasarkan KKM 65");
  await expect(legend).toContainText("tanpa Panjang Interval");
  await expect(
    legend.getByRole("listitem", { name: "Nilai A: 75 sampai 100" }),
  ).toBeVisible();

  await kkm.fill("60");
  await interval.fill("13.3");
  await expect(legend).toContainText("interval 13,3");
  await expect(legend.locator("li strong")).toHaveText(["D", "C", "B", "A"]);
  await expect(
    legend.getByRole("listitem", { name: "Nilai D: di bawah 60" }),
  ).toBeVisible();
  await expect(
    legend.getByRole("listitem", { name: "Nilai C: 60 sampai 73" }),
  ).toBeVisible();
  await expect(
    legend.getByRole("listitem", { name: "Nilai B: di atas 73 sampai 87" }),
  ).toBeVisible();
  await expect(
    legend.getByRole("listitem", { name: "Nilai A: di atas 87 sampai 100" }),
  ).toBeVisible();
  await expect(legend).not.toContainText(
    /Belum Tercapai|Cukup|Baik|Sangat Baik/,
  );
  await expect(legend).toContainText("60 ≤ x ≤ 73");
  await expect(legend).toContainText("73 < x ≤ 87");

  await interval.fill("0");
  await expect(legend.getByRole("status")).toContainText(
    "Panjang Interval harus lebih dari 0",
  );
  await expect(legend.locator("li")).toHaveCount(0);
  await interval.fill("13.3");

  await kkm.fill("");
  await expect(legend.getByRole("status")).toContainText(
    "Isi KKM agar Panjang Interval dapat dipakai",
  );
  await kkm.fill("60");

  await kkm.fill("120");
  await expect(legend.getByRole("status")).toContainText("Masukkan KKM 0–100");
  await expect(legend.locator("li")).toHaveCount(0);
  await kkm.fill("60");

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(legend).toBeVisible();
  const box = await legend.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.width).toBeLessThanOrEqual(390);
});

test("saving a Panjang Interval stores the rounded grade bands", async ({
  page,
}) => {
  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();
  await expect(page.locator(".erapor-grade-table tbody tr")).toHaveCount(2);

  await page.getByLabel("KKM mapel").fill("60");
  await page.getByLabel("Panjang interval").fill("13.3");
  const rows = page.locator(".erapor-grade-table tbody tr");
  const first = rows.filter({ hasText: "E2E Siswa" });
  const second = rows.filter({ hasText: "E2E Report Siswa" });
  await first.getByLabel("Nilai E2E Siswa").fill("73");
  await second.getByLabel("Nilai E2E Report Siswa").fill("74");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByText("Nilai disimpan")).toBeVisible();
  await expect(first.locator('[data-label="Predikat"]')).toHaveText("C");
  await expect(second.locator('[data-label="Predikat"]')).toHaveText("B");

  await page.reload();
  await expect(page.getByLabel("Panjang interval")).toHaveValue("13.3");
  await expect(
    page.getByRole("region", { name: "Interval nilai" }),
  ).toContainText("interval 13,3");
  await expect(first.locator('[data-label="Predikat"]')).toHaveText("C");
  await expect(second.locator('[data-label="Predikat"]')).toHaveText("B");

  // Simpan dari kartu Konteks Nilai harus menghitung ulang predikat yang
  // tersimpan meskipun input nilai siswa tidak diubah.
  await page.getByLabel("KKM mapel").fill("65");
  const recalculated = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/erapor/grades") &&
      response.request().method() === "PUT",
  );
  await page.getByRole("button", { name: "Simpan", exact: true }).click();
  expect((await recalculated).ok()).toBe(true);
  await expect(first.locator('[data-label="Predikat"]')).toHaveText("C");
  await expect(second.locator('[data-label="Predikat"]')).toHaveText("C");

  // Restore the legacy KKM-only scale so later tests start from a known state.
  await page.getByLabel("Panjang interval").fill("");
  await page.getByLabel("KKM mapel").fill("70");
  await page.getByRole("button", { name: "Simpan Nilai" }).click();
  await expect(page.getByText("Nilai disimpan")).toBeVisible();
});

test("admin inputs grades, finalizes, and downloads report card PDFs", async ({
  page,
}) => {
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  const headers = { Authorization: `Bearer ${token}` };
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
  const ekskulId = (await ekskul.json()).id as string;
  const studentSearch = await page.request.get(
    "http://127.0.0.1:18001/api/v1/management/students",
    { headers, params: { q: "E2E Siswa", is_active: true } },
  );
  expect(studentSearch.status()).toBe(200);
  const reportStudent = ((await studentSearch.json()) as {id: string; full_name: string}[])
    .find((item) => item.full_name === "E2E Siswa");
  expect(reportStudent).toBeTruthy();
  const joined = await page.request.post(
    `http://127.0.0.1:18001/api/v1/extracurriculars/${ekskulId}/participants`,
    { headers, data: { student_ids: [reportStudent!.id] } },
  );
  expect(joined.status()).toBe(201);
  const waliName = `Wali Murid E2E ${Date.now().toString().slice(-6)}`;
  const updatedWali = await page.request.put(
    `http://127.0.0.1:18001/api/v1/management/students/${reportStudent!.id}`,
    { headers, data: { parent_name: waliName } },
  );
  expect(updatedWali.status()).toBe(200);

  await page.goto("/erapor");
  await expect(
    page.getByRole("heading", { name: "Input Nilai E-Rapor" }).first(),
  ).toBeVisible();

  await expect(page.getByLabel("KKM mapel")).toBeVisible();
  await page.getByLabel("Panjang interval").fill("");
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
  await expect(page.locator(".erapor-readonly-summary")).toContainText(waliName);
  await page.getByLabel(`Nilai ekstrakurikuler ${ekskulName}`).fill("B");
  await page.getByLabel(`Keterangan ekstrakurikuler ${ekskulName}`).fill("Aktif");

  const review = page.getByRole("dialog", { name: "Review Rapor" });
  await page.getByRole("button", { name: "Review Rapor" }).click();
  await expect(review).toBeVisible();
  await expect(review.locator("iframe")).toHaveAttribute(
    "title",
    /Pratinjau rapor E2E Siswa/,
  );
  await expect(review.getByRole("link", { name: "Unduh PDF" })).toBeVisible();
  await review.getByRole("button", { name: "Tutup", exact: true }).click();
  await expect(review).not.toBeVisible();

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Finalisasi Rapor" }).click();
  await expect(page.getByText("Rapor difinalisasi")).toBeVisible();
  await expect(page.locator(".erapor-status-label")).toContainText("FINAL");

  // Admin dapat mengoreksi peringkat, termasuk pada rapor FINAL.
  const rankStrong = page.locator(".erapor-summary-line strong").nth(2);
  const autoRankText = (await rankStrong.innerText()).trim();
  const [autoRank, classSize] = autoRankText.split(" dari ");
  const manualRank = autoRank === "2" ? "1" : "2";
  await page.getByRole("button", { name: "Edit peringkat" }).click();
  let rankDialog = page.getByRole("dialog", { name: "Edit peringkat siswa" });
  let rankInput = rankDialog.getByLabel("Peringkat");
  await rankInput.fill("abc");
  await expect(rankInput).toHaveValue("");
  await rankInput.fill(manualRank);
  await expect(rankInput).toHaveValue(manualRank);
  await rankDialog.getByRole("button", { name: "Simpan" }).click();
  await expect(rankDialog).toBeHidden();
  await expect(rankStrong).toHaveText(`${manualRank} dari ${classSize}`);
  await expect(page.locator(".erapor-rank-manual")).toBeVisible();

  await page.getByRole("button", { name: "Edit peringkat" }).click();
  rankDialog = page.getByRole("dialog", { name: "Edit peringkat siswa" });
  rankInput = rankDialog.getByLabel("Peringkat");
  await expect(rankInput).toHaveValue(manualRank);
  await rankInput.fill("-");
  await rankDialog.getByRole("button", { name: "Simpan" }).click();
  await expect(rankDialog).toBeHidden();
  await expect(rankStrong).toHaveText(`- dari ${classSize}`);

  await page.getByRole("button", { name: "Edit peringkat" }).click();
  rankDialog = page.getByRole("dialog", { name: "Edit peringkat siswa" });
  rankInput = rankDialog.getByLabel("Peringkat");
  await rankInput.fill("");
  await rankDialog.getByRole("button", { name: "Simpan" }).click();
  await expect(rankDialog).toBeHidden();
  await expect(rankStrong).toHaveText(autoRankText);
  await expect(page.locator(".erapor-rank-manual")).toHaveCount(0);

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

test("admin bulk finalizes all report cards in a rombel", async ({ page }) => {
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  const headers = { Authorization: `Bearer ${token}` };
  const suffix = Date.now().toString().slice(-7);
  const rombelName = `Rombel Bulk ${suffix}`;
  const names = [
    `E2E Bulk Final ${suffix}`,
    `E2E Bulk Draft ${suffix}`,
    `E2E Bulk Kosong ${suffix}`,
  ];

  const yearResponse = await page.request.post(
    "http://127.0.0.1:18001/api/v1/management/academic-years",
    {
      headers,
      data: { year_name: `TA Bulk ${suffix}`, is_active: false },
    },
  );
  expect(yearResponse.status()).toBe(201);
  const year = await yearResponse.json();

  const rombelResponse = await page.request.post(
    "http://127.0.0.1:18001/api/v1/management/rombels",
    {
      headers,
      data: { name: rombelName, academic_year_id: year.id },
    },
  );
  expect(rombelResponse.status()).toBe(201);
  const rombel = await rombelResponse.json();

  const students: { id: string }[] = [];
  for (let index = 0; index < names.length; index += 1) {
    const fullName = names[index];
    const studentResponse = await page.request.post(
      "http://127.0.0.1:18001/api/v1/management/students",
      {
        headers,
        data: {
          full_name: fullName,
          nisn: `E2E-BULK-${suffix}-${index}`,
          rombel_id: rombel.id,
        },
      },
    );
    expect(studentResponse.status()).toBe(201);
    students.push(await studentResponse.json());
  }

  const subjectsResponse = await page.request.get(
    "http://127.0.0.1:18001/api/v1/erapor/subjects",
    {
      headers,
      params: {
        academic_year_id: year.id,
        rombel_id: rombel.id,
        semester: "GANJIL",
      },
    },
  );
  expect(subjectsResponse.status()).toBe(200);
  const subject = (
    (await subjectsResponse.json()) as { id: string; code: string }[]
  ).find((item) => item.code === "E2E-MTK");
  expect(subject).toBeTruthy();

  const saveGrades = await page.request.put(
    "http://127.0.0.1:18001/api/v1/erapor/grades",
    {
      headers,
      data: {
        academic_year_id: year.id,
        semester: "GANJIL",
        rombel_id: rombel.id,
        subject_id: subject!.id,
        kkm: 70,
        entries: [
          { student_id: students[0].id, final_score: 85 },
          { student_id: students[1].id, final_score: 75 },
        ],
      },
    },
  );
  expect(saveGrades.status()).toBe(200);

  await page.goto(
    `/erapor/rapor?academic_year_id=${year.id}&semester=GANJIL&rombel_id=${rombel.id}`,
  );
  await expect(
    page.getByRole("heading", { name: "Rapor kelas" }),
  ).toBeVisible();
  const tableRows = page.locator(".reports-table tbody tr");
  await expect(tableRows).toHaveCount(3);
  for (const fullName of names) {
    await expect(tableRows.filter({ hasText: fullName })).toHaveCount(1);
  }

  const finalizeResponsePromise = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/erapor/cards/finalize-bulk") &&
      response.request().method() === "POST",
  );
  const confirmPromise = page.waitForEvent("dialog");
  const clickPromise = page
    .getByRole("button", { name: "Finalisasi Rombel" })
    .click();
  const confirm = await confirmPromise;
  expect(confirm.message()).toContain(rombelName);
  expect(confirm.message()).toContain("belum lengkap");
  await confirm.accept();
  await clickPromise;

  const finalizeResponse = await finalizeResponsePromise;
  expect(finalizeResponse.status()).toBe(200);
  const result = await finalizeResponse.json();
  expect(result.finalized_count).toBe(2);
  expect(result.already_final_count).toBe(0);
  expect(result.failures).toHaveLength(1);
  expect(result.failures[0].student_name).toBe(names[2]);
  expect(result.failures[0].reason).toBe("Rapor belum dibuat");

  const toast = page.locator(".toast");
  await expect(toast).toContainText("Sebagian rapor difinalisasi");
  await expect(toast).toContainText("2 rapor difinalisasi");
  await expect(toast).toContainText(names[2]);
  await expect(toast).toContainText("Rapor belum dibuat");

  await expect(
    tableRows
      .filter({ hasText: names[0] })
      .locator('[data-label="Status"]'),
  ).toHaveText("FINAL");
  await expect(
    tableRows
      .filter({ hasText: names[1] })
      .locator('[data-label="Status"]'),
  ).toHaveText("FINAL");
  await expect(
    tableRows
      .filter({ hasText: names[2] })
      .locator('[data-label="Status"]'),
  ).toHaveText("BELUM ADA");
});
