import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";
const DAY_LABELS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"];

async function login(page: import("@playwright/test").Page, username: string, password: string, expected: RegExp) {
    await page.goto("/login");
    await page.getByLabel("Username", { exact: true }).fill(username);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
    await expect(page).toHaveURL(expected);
    await expect(page.getByRole("navigation")).toBeVisible();
}

test("admin sets up Guru Ekskul; guru records attendance and grades; rapor shows them automatically", async ({ page }) => {
    const suffix = Date.now().toString().slice(-7);
    const activityName = `Ekskul E2E ${suffix}`;
    const teacherName = "E2E Pembina Ekskul";
    const studentName = `E2E Peserta Ekskul ${suffix}`;
    const rombelName = `E2E Rombel Ekskul ${suffix}`;
    const today = new Date();
    const notToday = DAY_LABELS[(today.getDay() + 1) % 7];

    await login(page, "e2e-admin", "e2e-admin-pass", /\/admin$/);
    const token = await page.evaluate(() => localStorage.getItem("access_token"));
    const headers = {Authorization: `Bearer ${token}`};
    const years = (await (await page.request.get(`${API_URL}/management/academic-years`, {headers})).json()) as {
        id: string; year_name: string;
    }[];
    const year = years.find((item) => item.year_name === "2098/2099");
    expect(year).toBeTruthy();
    const rombelResponse = await page.request.post(`${API_URL}/management/rombels`, {
        headers, data: {name: rombelName, academic_year_id: year!.id},
    });
    expect(rombelResponse.status()).toBe(201);
    const rombelId = (await rombelResponse.json()).id as string;
    const studentResponse = await page.request.post(`${API_URL}/management/students`, {
        headers,
        data: {
            full_name: studentName,
            nisn: `E2E-${suffix}`,
            gender: "P",
            rombel_id: rombelId,
        },
    });
    expect(studentResponse.status()).toBe(201);

    // Master data and pembina/peserta management.
    await page.goto("/management/extracurriculars");
    await page.getByRole("button", { name: "Tambah Ekstrakurikuler" }).click();
    await page.getByPlaceholder("Nama ekstrakurikuler").fill(activityName);
    await page.getByLabel("Tahun ajaran ekstrakurikuler").selectOption({ label: "2098/2099" });
    await page.getByRole("button", { name: "Simpan" }).click();
    await expect(page.getByText(activityName)).toBeVisible();
    await page.locator("tbody tr").filter({ hasText: activityName })
        .getByRole("link", { name: "Kelola" }).click();
    await expect(page.getByRole("heading", { name: "Kelola Ekstrakurikuler" }).first()).toBeVisible();

    await page.getByLabel("Pilih guru pembina").selectOption({ label: `${teacherName} (e2e-ekskul)` });
    await page.getByRole("button", { name: "Tambah pembina" }).click();
    await expect(page.getByText("Pembina berhasil ditambahkan.")).toBeVisible();
    await expect(page.locator(".ekskul-list-item").filter({ hasText: teacherName })).toBeVisible();

    await page.getByRole("button", { name: "Tambah peserta" }).click();
    const addDialog = page.getByRole("dialog", { name: `Tambah peserta ${activityName}` });
    await addDialog.getByPlaceholder("Nama, NIS, atau NISN").fill(studentName);
    const candidate = addDialog.locator(".ekskul-candidate").filter({ hasText: studentName });
    await expect(candidate).toBeVisible();
    await candidate.getByRole("checkbox").check();
    await addDialog.getByRole("button", { name: /Tambahkan \(1\)/ }).click();
    await expect(addDialog).toBeHidden();
    await expect(page.locator(".ekskul-list-item").filter({ hasText: studentName })).toBeVisible();

    // Jadwal mingguan admin.
    await page.goto("/schedules/extracurriculars");
    await expect(page.getByRole("heading", { name: "Jadwal Ekskul" }).first()).toBeVisible();
    await page.getByLabel("Tahun ajaran jadwal").selectOption({ label: "2098/2099" });
    await page.getByRole("button", { name: "Tambah slot" }).click();
    const scheduleDialog = page.getByRole("dialog", { name: "Tambah slot jadwal" });
    await scheduleDialog.getByLabel("Ekstrakurikuler").selectOption({ label: activityName });
    await scheduleDialog.getByLabel("Hari").selectOption({ label: notToday });
    await scheduleDialog.getByLabel("Mulai").fill("14:00");
    await scheduleDialog.getByLabel("Selesai").fill("15:00");
    await scheduleDialog.getByPlaceholder("Contoh: Lapangan").fill("Lapangan Sekolah");
    await scheduleDialog.getByRole("button", { name: "Simpan jadwal" }).click();
    await expect(scheduleDialog).toBeHidden();
    await expect(page.locator(".ekskul-slot").filter({ hasText: activityName })).toContainText("14:00–15:00");

    await page.getByRole("button", { name: "Keluar" }).click();
    await expect(page).toHaveURL(/\/login$/);

    // Login Guru Ekskul: hanya ruang kerja ekskul yang terbuka.
    await login(page, "e2e-ekskul", "e2e-ekskul-pass", /\/ekskul$/);
    await expect(page.getByRole("heading", { name: "Ekstrakurikuler" }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Peserta Ekskul" })).toBeVisible();
    await page.goto("/attendance");
    await expect(page).toHaveURL(/\/ekskul$/);
    await page.goto("/management/students");
    await expect(page).toHaveURL(/\/ekskul$/);
    await page.goto("/ekskul");
    const card = page.locator(".ekskul-card").filter({ hasText: activityName });
    await expect(card).toBeVisible();
    await card.getByRole("link", { name: "Absensi", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Absensi Ekskul" }).first()).toBeVisible();

    await page.getByRole("button", { name: "Buka pertemuan" }).click();
    await expect(page.getByText("ABSENSI PERTEMUAN")).toBeVisible();
    await page.getByLabel(`Status kehadiran ${studentName}`).selectOption("HADIR");
    await page.getByLabel(`Catatan kehadiran ${studentName}`).fill("Hadir tepat waktu");
    await page.getByRole("button", { name: "Simpan absensi" }).click();
    await expect(page.getByText("Absensi tersimpan.")).toBeVisible();
    await expect(page.locator(".ekskul-meeting-panel")).toContainText("1/1 terisi");

    await page.goto("/ekskul");
    await page.locator(".ekskul-card").filter({ hasText: activityName })
        .getByRole("link", { name: "Nilai", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Nilai Ekskul" }).first()).toBeVisible();
    await page.getByLabel("Pilih semester").selectOption("GENAP");
    await expect(page.getByText("semester genap", { exact: false })).toBeVisible();
    await page.getByLabel(`Nilai ${studentName}`, { exact: true }).fill("A");
    await page.getByLabel(`Keterangan nilai ${studentName}`).fill("Aktif dan konsisten");
    await page.getByRole("button", { name: "Simpan nilai" }).click();
    await expect(page.getByText("Nilai ekstrakurikuler tersimpan.")).toBeVisible();
    await page.reload();
    await page.getByLabel("Pilih semester").selectOption("GENAP");
    await expect(page.getByLabel(`Nilai ${studentName}`, { exact: true })).toHaveValue("A");

    // Pembina dapat menambah, menonaktifkan, dan mengaktifkan kembali peserta.
    await page.goto("/ekskul");
    await page.locator(".ekskul-card").filter({ hasText: activityName })
        .getByRole("link", { name: "Peserta", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Peserta Ekskul" }).first()).toBeVisible();
    await page.getByRole("button", { name: "Tambah peserta" }).click();
    const adviserAddDialog = page.getByRole("dialog", { name: `Tambah peserta ${activityName}` });
    await adviserAddDialog.getByPlaceholder("Nama, NIS, atau NISN").fill("E2E Murid 7B");
    const adviserCandidate = adviserAddDialog.locator(".ekskul-candidate").filter({ hasText: "E2E Murid 7B" });
    await expect(adviserCandidate).toBeVisible();
    await adviserCandidate.getByRole("checkbox").check();
    await adviserAddDialog.getByRole("button", { name: /Tambahkan \(1\)/ }).click();
    await expect(adviserAddDialog).toBeHidden();
    let extraParticipant = page.locator(".ekskul-list-item").filter({ hasText: "E2E Murid 7B" });
    await expect(extraParticipant).toBeVisible();
    page.once("dialog", (dialog) => dialog.accept());
    await extraParticipant.getByRole("button", { name: /Nonaktifkan peserta E2E Murid 7B/ }).click();
    await expect(extraParticipant).toHaveClass(/is-inactive/);
    await extraParticipant.getByRole("button", { name: "Aktifkan" }).click();
    extraParticipant = page.locator(".ekskul-list-item").filter({ hasText: "E2E Murid 7B" });
    await expect(extraParticipant).not.toHaveClass(/is-inactive/);

    // Pertemuan lama tetap memakai snapshot peserta sebelum penambahan.
    await page.goto("/ekskul");
    await page.locator(".ekskul-card").filter({ hasText: activityName })
        .getByRole("link", { name: "Absensi", exact: true }).click();
    await expect(page.locator(".ekskul-history")).toContainText("1/1 terisi");

    await page.getByRole("button", { name: "Keluar" }).click();
    await expect(page).toHaveURL(/\/login$/);

    // Admin menarik nilai ekskul ke formulir rapor siswa, bukan disimpan diam-diam.
    await login(page, "e2e-admin", "e2e-admin-pass", /\/admin$/);
    await page.goto("/erapor/rapor");
    await expect(page.getByRole("heading", { name: "Rapor Siswa" }).first()).toBeVisible();
    await page.getByRole("button", { name: "Filter" }).click();
    const filter = page.getByRole("dialog", { name: "Filter rapor" });
    await filter.getByLabel("Tahun ajaran").selectOption(year!.id);
    await filter.getByLabel("Semester").selectOption("GENAP");
    await filter.getByLabel("Rombel").selectOption(rombelId);
    await filter.getByRole("button", { name: "Terapkan filter" }).click();
    await page.locator("tr").filter({hasText: studentName}).getByRole("button", {name: "Buka"}).click();
    await expect(page.getByRole("button", {name: "Tarik nilai ekskul"})).toHaveCount(0);
    await expect(page.getByLabel(`Nilai ekstrakurikuler ${activityName}`)).toHaveValue("A");
    await expect(page.getByLabel(`Nilai ekstrakurikuler ${activityName}`)).toBeDisabled();
    await expect(page.getByLabel(`Keterangan ekstrakurikuler ${activityName}`)).toHaveValue("Aktif dan konsisten");
});
