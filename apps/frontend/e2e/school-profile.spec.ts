import { expect, test } from "@playwright/test";

const logoPng = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAgUlEQVR4nNXOMREAIBDAsFJHGMK/BxZE/MA1CrL2uZRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMRJnMT5OzD1AIPsAgpRPcUPAAAAAElFTkSuQmCC",
  "base64",
);

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

test.beforeEach(async ({ page }) => login(page));

test("admin edits school profile, logo, and headmaster history", async ({ page }) => {
  await page.goto("/management/school-profile");
  await expect(
    page.getByRole("heading", { name: "Konfigurasi Sekolah" }).first(),
  ).toBeVisible();

  await page.getByLabel("Nama sekolah").fill("SMPI E2E Baru");
  await page.getByLabel("Alamat").fill("Jl. E2E No. 1");
  await page.getByLabel("Kota").fill("Makassar");
  await page.getByLabel("NPSN").fill("12345678");
  await page.getByLabel("Nama yayasan").fill("Yayasan E2E");
  await page.getByLabel("Status akreditasi").fill("A");
  await page.getByLabel("Nomor akreditasi").fill("123");
  await page.getByLabel("Website").fill("-");
  await page.getByLabel("E-mail sekolah").fill("e2e@example.com");
  await page.getByLabel("Telepon sekolah").fill("0852");
  await page.getByRole("button", { name: "Simpan Profil" }).click();
  await expect(page.getByText("Profil disimpan")).toBeVisible();
  await expect(page.getByText("SMPI E2E Baru").first()).toBeVisible();

  await page.getByLabel("Tempat rapor").fill("Gitak Demung");
  await page.getByRole("button", { name: "Simpan Tempat Rapor" }).click();
  await expect(page.getByText("Profil disimpan")).toBeVisible();

  await page
    .getByLabel("Unggah logo sekolah")
    .setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: logoPng });
  await expect(page.getByText("Logo diperbarui")).toBeVisible();

  await page.getByRole("button", { name: "Tambah" }).click();
  const dialog = page.getByRole("dialog", { name: "Tambah Kepala Sekolah" });
  await dialog.getByLabel("Nama kepala sekolah").fill("Kepsek E2E");
  await dialog.getByLabel("Tanggal mulai kepala sekolah").fill("2025-07-01");
  await dialog.getByRole("button", { name: "Simpan" }).click();
  await expect(page.getByText("Kepsek E2E").first()).toBeVisible();

  await page.goto("/login");
  await page.getByRole("button", { name: "Profil Sekolah" }).click();
  const publicDialog = page.getByRole("dialog", { name: "Profil Sekolah" });
  await expect(publicDialog).toContainText("Kepsek E2E");
  await expect(publicDialog).toContainText("Jl. E2E No. 1");
});
