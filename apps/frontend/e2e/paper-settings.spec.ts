import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

test.beforeEach(async ({ page }) => login(page));

test.afterEach(async ({ page, request }) => {
  const token = await page
    .evaluate(() => localStorage.getItem("access_token"))
    .catch(() => null);
  if (!token) return;
  await request.put(`${API_URL}/erapor/paper-settings`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      size: "A4",
      margin: "NORMAL",
      custom_width_mm: 210,
      custom_height_mm: 297,
    },
  });
});

test("admin configures report paper size and margins", async ({ page }) => {
  await page.goto("/erapor/rapor");
  await expect(
    page.getByRole("heading", { name: "Rapor Siswa" }).first(),
  ).toBeVisible();

  await page.getByRole("button", { name: "Pengaturan Kertas" }).click();
  const dialog = page.getByRole("dialog", { name: "Pengaturan Kertas Rapor" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByLabel("Ukuran kertas")).toHaveValue("A4");
  await expect(dialog.getByLabel("Margin")).toHaveValue("NORMAL");

  await dialog.getByLabel("Ukuran kertas").selectOption("F4");
  await dialog.getByLabel("Margin").selectOption("NARROW");
  await dialog.getByRole("button", { name: "Simpan Pengaturan" }).click();
  await expect(page.getByText("Pengaturan kertas disimpan")).toBeVisible();
  await expect(page.locator(".erapor-paper-summary")).toContainText("F4");
  await expect(page.locator(".erapor-paper-summary")).toContainText("Narrow");

  await page.reload();
  await expect(page.locator(".erapor-paper-summary")).toContainText("F4");
  await expect(page.locator(".erapor-paper-summary")).toContainText("Narrow");

  await page.getByRole("button", { name: "Pengaturan Kertas" }).click();
  const customDialog = page.getByRole("dialog", { name: "Pengaturan Kertas Rapor" });
  await customDialog.getByLabel("Ukuran kertas").selectOption("CUSTOM");
  await customDialog.getByLabel("Margin").selectOption("NORMAL");
  await customDialog.getByLabel("Lebar kertas (mm)").fill("205");
  await expect(customDialog.getByRole("alert")).toContainText("minimal 210 mm");
  await expect(
    customDialog.getByRole("button", { name: "Simpan Pengaturan" }),
  ).toBeDisabled();

  await customDialog.getByLabel("Lebar kertas (mm)").fill("215");
  await customDialog.getByLabel("Tinggi kertas (mm)").fill("330");
  await customDialog.getByLabel("Margin").selectOption("NARROW");
  await expect(customDialog.getByRole("alert")).toHaveCount(0);
  await customDialog.getByRole("button", { name: "Simpan Pengaturan" }).click();
  await expect(page.getByText("Pengaturan kertas disimpan")).toBeVisible();
  await expect(page.locator(".erapor-paper-summary")).toContainText(
    "Custom 215 × 330 mm",
  );
});
