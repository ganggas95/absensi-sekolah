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

test("subject teacher without a homeroom gets the empty state", async ({
  page,
}) => {
  await login(page, "e2e-mapel", "e2e-mapel-pass");
  await page.goto("/erapor/wali-kelas");

  await expect(page.getByText("Belum ada kelas wali kelas")).toBeVisible();
  await expect(page.getByLabel("Kelas wali kelas")).toHaveCount(0);
});
