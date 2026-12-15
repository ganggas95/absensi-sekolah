import { expect, test } from "@playwright/test";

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

test("homeroom teacher saves attendance, personality, and notes per student", async ({
  page,
}) => {
  await login(page, "e2e-wali", "e2e-wali-pass");
  await page.goto("/erapor/wali-kelas");

  await expect(
    page.getByRole("heading", { name: "Rekap Wali Kelas" }).first(),
  ).toBeVisible();
  await expect(page.getByLabel("Kelas wali kelas")).toHaveValue(/.+/);
  await expect(page.getByLabel("Kelas wali kelas")).toContainText(
    "E2E Kelas 7E",
  );
  await expect(page.getByLabel("Kelas wali kelas").locator("option")).toHaveCount(1);

  const card = page.locator(".erapor-wali-card").filter({
    hasText: "E2E Murid 7E",
  });
  await expect(card).toBeVisible();
  await card.getByRole("button", { name: "Isi rekap" }).click();

  await page.getByLabel("Sakit").fill("3");
  await page.getByLabel("Izin").fill("1");
  await page.getByLabel("Alpa").fill("0");
  await page.getByLabel("Nilai kelakuan").selectOption("Sangat Baik");
  await page.getByLabel("Nilai kerajinan").selectOption("Baik");
  await page.getByLabel("Nilai kerapian").selectOption("Cukup");
  await page
    .getByLabel("Catatan wali kelas")
    .fill("Rajin di kelas dan aktif dalam kegiatan sekolah.");

  const saved = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      response.request().method() === "PUT" &&
      url.pathname.includes("/api/v1/erapor/homeroom/students/")
    );
  });
  await page.getByRole("button", { name: "Simpan Rekap" }).click();
  expect((await saved).status()).toBe(200);
  await expect(page.getByText("Rekap disimpan")).toBeVisible();
  await expect(card).toContainText("Sakit 3 · Izin 1 · Alpa 0");

  const review = page.getByRole("dialog", { name: "Review Rapor" });
  await card.getByRole("button", { name: "Review Rapor" }).click();
  await expect(review).toBeVisible();
  await expect(review.locator("iframe")).toHaveAttribute(
    "title",
    /Pratinjau rapor E2E Murid 7E/,
  );
  const previewDownload = page.waitForEvent("download");
  await review.getByRole("link", { name: "Unduh PDF" }).click();
  expect((await previewDownload).suggestedFilename()).toContain("rapor-");
  await review.getByRole("button", { name: "Tutup", exact: true }).click();
  await expect(review).not.toBeVisible();

  await page.reload();
  const reloadedCard = page.locator(".erapor-wali-card").filter({
    hasText: "E2E Murid 7E",
  });
  await reloadedCard.getByRole("button", { name: "Isi rekap" }).click();
  await expect(page.getByLabel("Sakit")).toHaveValue("3");
  await expect(page.getByLabel("Izin")).toHaveValue("1");
  await expect(page.getByLabel("Alpa")).toHaveValue("0");
  await expect(page.getByLabel("Nilai kelakuan")).toHaveValue("Sangat Baik");
  await expect(page.getByLabel("Nilai kerajinan")).toHaveValue("Baik");
  await expect(page.getByLabel("Nilai kerapian")).toHaveValue("Cukup");
  await expect(page.getByLabel("Catatan wali kelas")).toHaveValue(
    "Rajin di kelas dan aktif dalam kegiatan sekolah.",
  );
});

async function ensureRapor(
  page: import("@playwright/test").Page,
  name: string,
) {
  const card = page.locator(".erapor-wali-card").filter({ hasText: name });
  await expect(card).toBeVisible();
  await card.getByRole("button", { name: "Isi rekap" }).click();
  await page.getByLabel("Sakit").fill("0");
  await page.getByLabel("Izin").fill("0");
  await page.getByLabel("Alpa").fill("0");

  const saved = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      response.request().method() === "PUT" &&
      url.pathname.includes("/api/v1/erapor/homeroom/students/")
    );
  });
  await page.getByRole("button", { name: "Simpan Rekap" }).click();
  expect((await saved).status()).toBe(200);

  const toast = page
    .getByRole("status")
    .filter({ hasText: "Rekap disimpan" });
  await expect(toast).toBeVisible();
  await toast.getByRole("button", { name: "Tutup notifikasi" }).click();
  await expect(
    card.getByRole("checkbox", { name: `Pilih rapor ${name}` }),
  ).toBeVisible();
  return card;
}

test("homeroom teacher reviews selected report cards in one queue", async ({
  page,
}) => {
  await login(page, "e2e-wali", "e2e-wali-pass");
  await page.goto("/erapor/wali-kelas");

  const firstName = "E2E Murid 7E";
  const secondName = "E2E Peserta 7E Dua";
  const firstCard = await ensureRapor(page, firstName);
  const secondCard = await ensureRapor(page, secondName);

  await expect(
    page.getByRole("button", { name: "Review terpilih (0)" }),
  ).toBeDisabled();
  await page
    .getByRole("button", { name: "Pilih semua rapor tersedia" })
    .click();
  await expect(
    firstCard.getByRole("checkbox", { name: `Pilih rapor ${firstName}` }),
  ).toBeChecked();
  await expect(
    secondCard.getByRole("checkbox", { name: `Pilih rapor ${secondName}` }),
  ).toBeChecked();
  await page.getByRole("button", { name: "Batalkan semua pilihan" }).click();
  await expect(
    page.getByRole("button", { name: "Review terpilih (0)" }),
  ).toBeDisabled();

  await firstCard
    .getByRole("checkbox", { name: `Pilih rapor ${firstName}` })
    .check();
  await secondCard
    .getByRole("checkbox", { name: `Pilih rapor ${secondName}` })
    .check();

  let failedOnce = false;
  await page.route("**/api/v1/erapor/cards/*/pdf*", async (route) => {
    if (!failedOnce) {
      failedOnce = true;
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Simulasi kegagalan" }),
      });
      return;
    }
    await route.continue();
  });

  await page.getByRole("button", { name: "Review terpilih (2)" }).click();
  const dialog = page.getByRole("dialog", { name: "Review Rapor" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText("Rapor 1 dari 2")).toBeVisible();
  await expect(
    dialog.getByRole("button", { name: "Rapor sebelumnya" }),
  ).toBeDisabled();
  await expect(
    dialog.getByRole("button", { name: "Rapor berikutnya" }),
  ).toBeEnabled();
  await expect(dialog.getByRole("alert")).toContainText(
    "Pratinjau rapor gagal dimuat",
  );
  await expect(dialog.locator("iframe")).toHaveCount(0);

  await dialog.getByRole("button", { name: "Coba lagi" }).click();
  await expect(dialog.locator("iframe")).toHaveAttribute(
    "title",
    `Pratinjau rapor ${firstName}`,
  );

  await dialog.getByRole("button", { name: "Rapor berikutnya" }).click();
  await expect(dialog.getByText("Rapor 2 dari 2")).toBeVisible();
  await expect(dialog.locator("iframe")).toHaveAttribute(
    "title",
    `Pratinjau rapor ${secondName}`,
  );
  await expect(
    dialog.getByRole("button", { name: "Rapor berikutnya" }),
  ).toBeDisabled();

  const download = page.waitForEvent("download");
  await dialog.getByRole("link", { name: "Unduh PDF" }).click();
  expect((await download).suggestedFilename()).toBe(
    "rapor-E2E-TEACHER-7E-2-ganjil.pdf",
  );

  await dialog.getByRole("button", { name: "Rapor sebelumnya" }).click();
  await expect(dialog.getByText("Rapor 1 dari 2")).toBeVisible();
  await expect(dialog.locator("iframe")).toHaveAttribute(
    "title",
    `Pratinjau rapor ${firstName}`,
  );

  await page.getByLabel("Semester").selectOption("GENAP");
  await expect(dialog).toBeHidden();
  await page.getByLabel("Semester").selectOption("GANJIL");
  await expect(
    page.getByRole("button", { name: "Pilih semua rapor tersedia" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Review terpilih (0)" }),
  ).toBeDisabled();
  await expect(
    firstCard.getByRole("checkbox", { name: `Pilih rapor ${firstName}` }),
  ).not.toBeChecked();
});

test("subject teacher without a homeroom gets the empty state", async ({
  page,
}) => {
  await login(page, "e2e-mapel", "e2e-mapel-pass");
  await page.goto("/erapor/wali-kelas");

  await expect(page.getByText("Belum ada kelas wali kelas")).toBeVisible();
  await expect(page.getByLabel("Kelas wali kelas")).toHaveCount(0);
});
