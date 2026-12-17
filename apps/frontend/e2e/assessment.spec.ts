import { expect, test } from "@playwright/test";

const API_URL = "http://127.0.0.1:18001/api/v1";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByLabel("Username", { exact: true }).fill("e2e-admin");
  await page.getByLabel("Password", { exact: true }).fill("e2e-admin-pass");
  await page.getByRole("button", { name: "Masuk ke dashboard" }).click();
  await expect(page).toHaveURL(/\/admin$/);
}

test("captures session material and optional daily grades, including zero", async ({ page }) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };
  const suffix = Date.now().toString().slice(-6);
  const material = `Materi E2E ${suffix}`;
  const studentName = `E2E Materi Siswa ${suffix}`;
  const yearList = await (await page.request.get(`${API_URL}/management/academic-years`, { headers })).json();
  const year = yearList.find((item: { is_active: boolean }) => item.is_active) || yearList[0];
  const subjects = await (await page.request.get(`${API_URL}/management/subjects`, { headers })).json();
  const subject = subjects.find((item: { code: string }) => item.code === "E2E-MTK");
  const teachers = await (await page.request.get(`${API_URL}/management/teachers`, { headers })).json();
  expect(subject).toBeTruthy();
  const teacher = teachers.find((item: { subject_ids: string[] }) => item.subject_ids.includes(subject.id));
  expect(teacher).toBeTruthy();
  const create = async (path: string, data: Record<string, unknown>) => {
    const response = await page.request.post(`${API_URL}${path}`, { headers, data });
    if (response.status() !== 201) {
      throw new Error(`POST ${path} -> ${response.status()}: ${await response.text()}`);
    }
    return response.json();
  };
  const rombel = await create("/management/rombels", { name: `E2E Materi Kelas ${suffix}`, academic_year_id: year.id });
  const student = await create("/management/students", { full_name: studentName, rombel_id: rombel.id });
  const weekday = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Makassar", weekday: "short" }).format(new Date());
  const dayOfWeek = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(weekday);
  const scheduleTitle = `E2E Materi ${suffix}`;
  await create("/schedules/events", {
    event_type: "KBM",
    title: scheduleTitle,
    academic_year_id: year.id,
    rombel_id: rombel.id,
    subject_id: subject.id,
    teacher_id: teacher.id,
    day_of_week: String(dayOfWeek),
    start_time: "08:00:00",
    end_time: "09:00:00",
  });

  await page.goto("/attendance");
  await page.getByRole("button", { name: new RegExp(scheduleTitle) }).first().click();
  const openButton = page.getByRole("button", { name: "Buka sesi absensi" });
  if (await openButton.isVisible()) await openButton.click();
  await expect(page.getByRole("tab", { name: "Absensi" })).toBeVisible();

  await page.getByRole("tab", { name: "Pembahasan / Materi" }).click();
  await page.getByLabel("Materi atau pembahasan").fill(material);
  await page.getByRole("button", { name: "Simpan materi" }).click();
  await expect(page.getByText("Materi tersimpan.")).toBeVisible();

  await page.getByRole("tab", { name: "Nilai Harian" }).click();
  await page.getByLabel(`Pengetahuan ${studentName}`).fill("0");
  await page.getByLabel(`Keterampilan ${studentName}`).fill("88.5");
  await page.getByRole("button", { name: "Simpan nilai harian" }).click();
  await expect(page.getByText("Nilai harian tersimpan.")).toBeVisible();

  await page.reload();
  await page.getByRole("button", { name: new RegExp(scheduleTitle) }).first().click();
  await page.getByRole("tab", { name: "Pembahasan / Materi" }).click();
  await expect(page.getByLabel("Materi atau pembahasan")).toHaveValue(material);
  await page.getByRole("tab", { name: "Nilai Harian" }).click();
  await expect(page.getByLabel(`Pengetahuan ${studentName}`)).toHaveValue("0");
  await expect(page.getByLabel(`Keterampilan ${studentName}`)).toHaveValue("88.5");

  const close = page.getByRole("button", { name: "Tutup sesi absensi" });
  if (await close.isVisible()) await close.click();
});

test("configures composition, inputs Mid/UAS, and shows the academic dashboard", async ({ page }) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem("access_token"));
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };
  const suffix = Date.now().toString().slice(-6);
  const yearName = `E2E Komposisi ${suffix}`;
  const className = `E2E Komposisi Kelas ${suffix}`;
  const studentName = `E2E Komposisi Siswa ${suffix}`;

  const yearResponse = await page.request.post(`${API_URL}/management/academic-years`, {
    headers,
    data: { year_name: yearName, is_active: false },
  });
  expect(yearResponse.status()).toBe(201);
  const year = await yearResponse.json();
  const rombelResponse = await page.request.post(`${API_URL}/management/rombels`, {
    headers,
    data: { name: className, academic_year_id: year.id },
  });
  expect(rombelResponse.status()).toBe(201);
  const rombel = await rombelResponse.json();
  const studentResponse = await page.request.post(`${API_URL}/management/students`, {
    headers,
    data: { full_name: studentName, rombel_id: rombel.id },
  });
  expect(studentResponse.status()).toBe(201);
  const student = await studentResponse.json();

  await page.goto("/erapor/assessment");
  await expect(page.getByRole("heading", { name: "Komposisi Nilai" }).first()).toBeVisible();
  await page.getByLabel("Tahun ajaran").selectOption(year.id);
  await page.getByLabel("Mulai").fill("2098-01-10");
  await page.getByLabel("Selesai").fill("2098-06-30");
  await page.getByRole("button", { name: "Simpan periode" }).click();
  await expect(page.getByText("Periode disimpan")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /Nilai Harian/ })).toBeVisible();
  await page.getByRole("checkbox", { name: /Nilai Harian/ }).uncheck();
  await page.getByRole("checkbox", { name: /Nilai Absensi/ }).uncheck();
  await page.getByRole("button", { name: "Pratinjau dampak" }).click();
  await expect(page.getByText("Dampak pada rapor")).toBeVisible();
  await expect(page.getByText(/rapor FINAL tidak diubah/)).toBeVisible();
  await page.getByRole("button", { name: "Simpan sebagai versi baru" }).click();
  await expect(page.getByText("Komposisi nilai disimpan")).toBeVisible();
  await expect(page.getByText(/Versi 1/)).toBeVisible();

  const terms = await (
    await page.request.get(`${API_URL}/erapor/terms`, { headers, params: { academic_year_id: year.id } })
  ).json();

  const subjects = await (
    await page.request.get(`${API_URL}/erapor/subjects`, {
      headers,
      params: { academic_year_id: year.id, rombel_id: rombel.id },
    })
  ).json();
  const subject = subjects.find((item: { code: string }) => item.code === "E2E-MTK");
  const otherSubject = subjects.find((item: { code: string }) => item.code === "E2E-IPA");
  expect(subject).toBeTruthy();
  expect(otherSubject).toBeTruthy();

  await page.goto("/erapor/ujian");
  await page.getByLabel("Periode").selectOption({ label: `${yearName} · Ganjil` });
  await page.getByLabel("Rombel").selectOption(rombel.id);
  await page.getByLabel("Mata pelajaran").selectOption(subject.id);
  await page.getByRole("tab", { name: "Mid Semester" }).click();
  await page.getByLabel(`Pengetahuan ${studentName}`).fill("80");
  await page.getByLabel(`Keterampilan ${studentName}`).fill("90");
  await page.getByRole("button", { name: "Simpan nilai ujian" }).click();
  await expect(page.getByText("Nilai ujian tersimpan")).toBeVisible();

  await page.getByRole("tab", { name: "Ujian Semester" }).click();
  await page.getByLabel(`Pengetahuan ${studentName}`).fill("100");
  await page.getByLabel(`Keterampilan ${studentName}`).fill("100");
  await page.getByRole("button", { name: "Simpan nilai ujian" }).click();
  await expect(page.getByText("Nilai ujian tersimpan")).toBeVisible();

  const matrixResponse = await page.request.get(`${API_URL}/erapor/grades`, {
    headers,
    params: {
      academic_year_id: year.id,
      semester: "GANJIL",
      rombel_id: rombel.id,
      subject_id: subject.id,
    },
  });
  expect(matrixResponse.status()).toBe(200);
  const matrix = await matrixResponse.json();
  expect(matrix.formula_active).toBe(true);
  const row = matrix.students.find((item: { student_id: string }) => item.student_id === student.id);
  expect(row.final_score).toBeCloseTo(95, 2);
  expect(row.knowledge_score).toBeCloseTo(93.33, 2);
  expect(row.skills_score).toBeCloseTo(96.67, 2);

  await page.goto("/erapor/dashboard");
  await expect(page.getByRole("heading", { name: "Dasbor Akademik" }).first()).toBeVisible();
  await page.getByRole("button", { name: "Filter" }).click();
  const filterDialog = page.getByRole("dialog", { name: "Filter dasbor" });
  await filterDialog.getByRole("combobox", { name: "Periode semester" }).selectOption(terms[0].id);
  await filterDialog.getByRole("combobox", { name: "Kelas" }).selectOption(rombel.id);
  await filterDialog.getByRole("button", { name: "Terapkan" }).click();
  await expect(page.getByText(studentName).first()).toBeVisible();
  await expect(page.getByText(/Ringkasan Ujian Semester/i).first()).toBeVisible();
  await expect(page.getByText(/Capaian Baik/i).first()).toBeVisible();
  const dashboardResponse = await page.request.get(`${API_URL}/erapor/dashboard/academic`, {
    headers,
    params: { term_id: terms[0].id, rombel_id: rombel.id },
  });
  expect(dashboardResponse.status()).toBe(200);
  const dashboard = await dashboardResponse.json();
  expect(dashboard.formula_active).toBe(true);
  const studentRow = dashboard.students.find((item: { student_id: string }) => item.student_id === student.id);
  expect(studentRow.average_knowledge).toBeCloseTo(93.33, 2);
  expect(studentRow.is_good).toBe(true);

  await page.goto("/erapor");
  await page.getByLabel("Tahun ajaran", { exact: true }).selectOption(year.id);
  await page.getByLabel("Rombel", { exact: true }).selectOption(rombel.id);
  await page.getByLabel("Mata pelajaran", { exact: true }).selectOption(subject.id);
  await expect(page.getByText(/Nilai periode ini dihitung dari komponen/)).toBeVisible();
  const subjectSelect = page.getByLabel("Mata pelajaran", { exact: true });
  await expect(subjectSelect).toBeEnabled();
  await subjectSelect.selectOption(otherSubject.id);
  await expect(subjectSelect).toHaveValue(otherSubject.id);
  await expect(page.getByRole("button", { name: "Nilai Terkunci" }).first()).toBeDisabled();
});
