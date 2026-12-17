import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Save } from "lucide-react";
import Link from "next/link";
import AdminLayout from "../components/AdminLayout";
import Toast from "../components/Toast";
import GradeIntervalLegend from "../components/erapor/GradeIntervalLegend";
import {
  buildGradeBands,
  parseIntervalLengthInput,
  parseKkmInput,
} from "../lib/erapor-grading";
import { api } from "../services/api";
import type {
  ERaporContext,
  ERaporGradeContext,
  ERaporGradeContexts,
  ERaporOverview,
  GradeMatrix,
  ReportStatus,
  Semester,
  SubjectOption,
} from "../types";

type GradeRow = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_id: string | null;
  status: ReportStatus | null;
  knowledge: string;
  skills: string;
  finalInput: string;
  finalScore: number | null;
  predicate: string | null;
  description: string;
};

type GradeDraft = {
  key: string;
  rows: GradeRow[];
  kkmInput: string;
  intervalInput: string;
  dirty: boolean;
};

type SaveGradesVariables = {
  key: string;
  label: string;
  body: {
    academic_year_id: string;
    semester: Semester;
    rombel_id: string;
    subject_id: string;
    kkm?: number | null;
    interval_length?: number | null;
    entries: {
      student_id: string;
      knowledge_score?: number | null;
      skills_score?: number | null;
      final_score?: number | null;
      description: string | null;
    }[];
  };
};

type ToastState = { title: string; message: string; variant: "success" | "error" };

const semesters: { value: Semester; label: string }[] = [
  { value: "GANJIL", label: "Semester Ganjil" },
  { value: "GENAP", label: "Semester Genap" },
];

function errorMessage(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response
    ?.data?.detail;
  if (typeof detail === "string") return detail;
  return fallback;
}

function numberOrNull(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  return Number(trimmed);
}

function formatUpdatedAt(value: string | null) {
  if (!value) return "";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Makassar",
  }).format(new Date(value));
}

function toRow(row: GradeMatrix["students"][number]): GradeRow {
  return {
    student_id: row.student_id,
    full_name: row.full_name,
    nisn: row.nisn,
    card_id: row.card_id,
    status: row.status,
    knowledge: row.knowledge_score === null ? "" : String(row.knowledge_score),
    skills: row.skills_score === null ? "" : String(row.skills_score),
    finalInput: row.final_score === null ? "" : String(row.final_score),
    finalScore: row.final_score,
    predicate: row.predicate,
    description: row.description || "",
  };
}

export default function ERaporInputPage() {
  const queryClient = useQueryClient();
  const [academicYearId, setAcademicYearId] = useState("");
  const [semester, setSemester] = useState<Semester>("GANJIL");
  const [rombelId, setRombelId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [draft, setDraft] = useState<GradeDraft | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);

  const context = useQuery<ERaporContext>({
    queryKey: ["erapor", "context", academicYearId],
    queryFn: async () =>
      (
        await api.get("/erapor/context", {
          params: academicYearId ? { academic_year_id: academicYearId } : {},
        })
      ).data,
  });
  const years = context.data?.academic_years || [];
  const rombels = context.data?.rombels || [];
  const isAdmin = context.data?.role === "ADMIN";
  const yearRombels = useMemo(
    () => rombels.filter((rombel) => rombel.academic_year_id === academicYearId),
    [rombels, academicYearId],
  );
  const rombelReady =
    context.isSuccess &&
    Boolean(rombelId) &&
    yearRombels.some((rombel) => rombel.id === rombelId);
  const subjects = useQuery<SubjectOption[]>({
    queryKey: ["erapor", "subjects", academicYearId, rombelId, semester],
    queryFn: async () =>
      (
        await api.get("/erapor/subjects", {
          params: {
            academic_year_id: academicYearId,
            rombel_id: rombelId,
            semester,
          },
        })
      ).data,
    enabled: Boolean(academicYearId && rombelId && semester && rombelReady),
  });
  const subjectReady =
    rombelReady &&
    subjects.isSuccess &&
    Boolean(subjectId) &&
    Boolean(subjects.data?.some((subject) => subject.id === subjectId));
  const grades = useQuery<GradeMatrix>({
    queryKey: ["erapor", "grades", academicYearId, semester, rombelId, subjectId],
    queryFn: async () =>
      (
        await api.get("/erapor/grades", {
          params: {
            academic_year_id: academicYearId,
            semester,
            rombel_id: rombelId,
            subject_id: subjectId,
          },
        })
      ).data,
    enabled: Boolean(
      academicYearId && semester && rombelId && subjectId && subjectReady,
    ),
  });
  const overview = useQuery<ERaporOverview>({
    queryKey: ["erapor", "overview", academicYearId, semester, rombelId],
    queryFn: async () =>
      (
        await api.get("/erapor/overview", {
          params: {
            academic_year_id: academicYearId,
            semester,
            rombel_id: rombelId,
          },
        })
      ).data,
    enabled: Boolean(academicYearId && semester && rombelId && rombelReady),
  });
  const recentGrades = useQuery<ERaporGradeContexts>({
    queryKey: ["erapor", "grade-contexts"],
    queryFn: async () =>
      (
        await api.get("/erapor/grade-contexts", {
          params: { limit: 20 },
        })
      ).data,
    enabled: isAdmin,
    staleTime: 30_000,
  });

  useEffect(() => {
    if (academicYearId || !context.isSuccess || !years.length) return;
    const active = years.find((year) => year.is_active);
    setAcademicYearId(active?.id || years[0].id);
  }, [academicYearId, context.isSuccess, years]);

  useEffect(() => {
    if (!academicYearId || !context.isSuccess) return;
    if (rombelId && yearRombels.some((rombel) => rombel.id === rombelId)) return;
    setRombelId(yearRombels[0]?.id || "");
  }, [academicYearId, context.isSuccess, yearRombels, rombelId]);

  useEffect(() => {
    if (!rombelReady || !subjects.isSuccess) return;
    const options = subjects.data || [];
    if (!options.length) {
      if (subjectId) setSubjectId("");
      return;
    }
    if (!options.some((subject) => subject.id === subjectId)) {
      setSubjectId(options[0].id);
    }
  }, [rombelReady, subjects.isSuccess, subjects.data, subjectId]);

  const mode = context.data?.grading_mode || "K13";
  const currentKey =
    academicYearId && semester && rombelId && subjectId
      ? `${academicYearId}|${semester}|${rombelId}|${subjectId}`
      : "";
  const loadedKey = grades.data
    ? `${grades.data.academic_year_id}|${grades.data.semester}|${grades.data.rombel_id}|${grades.data.subject_id}`
    : "";
  const matrixReady = Boolean(
    currentKey && subjectReady && grades.isSuccess && loadedKey === currentKey,
  );
  const formulaActive = Boolean(matrixReady && grades.data?.formula_active);
  const activeDraft = matrixReady && draft?.key === currentKey ? draft : null;
  const rows = activeDraft?.rows || [];
  const kkmInput = activeDraft?.kkmInput ?? "";
  const intervalInput = activeDraft?.intervalInput ?? "";

  const selectedYear = useMemo(
    () => years.find((year) => year.id === academicYearId),
    [years, academicYearId],
  );
  const selectedRombel = useMemo(
    () => rombels.find((rombel) => rombel.id === rombelId),
    [rombels, rombelId],
  );
  const selectedSubject = useMemo(
    () => subjects.data?.find((subject) => subject.id === subjectId),
    [subjects.data, subjectId],
  );

  useEffect(() => {
    if (!matrixReady || !grades.data || !currentKey) return;
    const data = grades.data;
    setDraft((current) => {
      if (current?.key === currentKey && current.dirty) return current;
      return {
        key: currentKey,
        rows: data.students.map(toRow),
        kkmInput:
          data.kkm !== null && data.kkm !== undefined
            ? String(data.kkm)
            : selectedSubject?.default_kkm !== null &&
                selectedSubject?.default_kkm !== undefined
              ? String(selectedSubject.default_kkm)
              : "",
        intervalInput:
          data.interval_length !== null && data.interval_length !== undefined
            ? String(data.interval_length)
            : selectedSubject?.default_interval_length !== null &&
                selectedSubject?.default_interval_length !== undefined
              ? String(selectedSubject.default_interval_length)
              : "",
        dirty: false,
      };
    });
  }, [matrixReady, grades.data, currentKey, selectedSubject, draft?.key]);

  const parsedKkm = useMemo(() => parseKkmInput(kkmInput), [kkmInput]);
  const parsedIntervalLength = useMemo(
    () => parseIntervalLengthInput(intervalInput),
    [intervalInput],
  );
  const effectiveKkm = useMemo<number | null>(() => {
    // Only KKM mode submits a per-save KKM. Other modes are saved against the
    // subject default, so their legend must not use a stale saved KKM.
    if (mode !== "KKM") return selectedSubject?.default_kkm ?? null;
    if (!parsedKkm.valid) return null;
    if (parsedKkm.value !== null) return parsedKkm.value;
    return selectedSubject?.default_kkm ?? null;
  }, [mode, parsedKkm, selectedSubject]);
  const effectiveIntervalLength = useMemo<number | null>(() => {
    if (mode !== "KKM") return selectedSubject?.default_interval_length ?? null;
    if (!parsedIntervalLength.valid) return null;
    if (parsedIntervalLength.value !== null) return parsedIntervalLength.value;
    return selectedSubject?.default_interval_length ?? null;
  }, [mode, parsedIntervalLength, selectedSubject]);
  const gradeIntervalMessage =
    mode === "KKM" && !parsedKkm.valid
      ? "Masukkan KKM 0–100 untuk melihat interval."
      : mode === "KKM" && !parsedIntervalLength.valid
        ? "Panjang Interval harus lebih dari 0, maksimal 100, dengan maksimal dua angka desimal."
        : effectiveIntervalLength !== null && effectiveKkm === null
          ? "Isi KKM agar Panjang Interval dapat dipakai."
          : null;
  const gradeIntervalBands = useMemo(
    () =>
      context.data?.predicate_rule && !gradeIntervalMessage
        ? buildGradeBands(
            context.data.predicate_rule,
            effectiveKkm,
            effectiveIntervalLength,
          )
        : [],
    [
      context.data?.predicate_rule,
      effectiveIntervalLength,
      effectiveKkm,
      gradeIntervalMessage,
    ],
  );
  const showGradeInterval = Boolean(
    selectedSubject &&
      context.data?.predicate_rule &&
      matrixReady &&
      activeDraft,
  );
  const homeroomNames = rombels
    .filter((rombel) => rombel.is_homeroom)
    .map((rombel) => rombel.name);
  const subjectNames = context.data?.subject_names || [];
  const roleLabel = isAdmin
    ? "Admin"
    : context.data?.is_homeroom_teacher && context.data?.is_subject_teacher
      ? "Wali Kelas + Guru Mapel"
      : context.data?.is_homeroom_teacher
        ? "Wali Kelas"
        : context.data?.is_subject_teacher
          ? "Guru Mapel"
          : "Belum ada penugasan";
  const hasEnteredValues = rows.some((row) =>
    Boolean(
      row.knowledge.trim() || row.skills.trim() || row.finalInput.trim(),
    ),
  );
  const otherGradeContexts = (recentGrades.data?.items || []).filter(
    (item) =>
      !(
        item.academic_year_id === academicYearId &&
        item.semester === semester &&
        item.rombel_id === rombelId &&
        item.subject_id === subjectId
      ),
  );

  const save = useMutation({
    mutationFn: async (variables: SaveGradesVariables) =>
      (await api.put("/erapor/grades", variables.body)).data,
    onSuccess: async (_data, variables) => {
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setDraft((current) =>
        current?.key === variables.key ? null : current,
      );
      setToast({
        title: "Nilai disimpan",
        message: `Nilai ${variables.label} berhasil disimpan.`,
        variant: "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menyimpan",
        message: errorMessage(error, "Nilai gagal disimpan. Periksa kembali input."),
        variant: "error",
      }),
  });

  function updateDraft(
    updater: (current: GradeDraft) => GradeDraft,
  ) {
    setDraft((current) =>
      current && current.key === currentKey
        ? { ...updater(current), dirty: true }
        : current,
    );
  }

  function updateRow(studentId: string, key: keyof GradeRow, value: string) {
    updateDraft((current) => ({
      ...current,
      rows: current.rows.map((row) =>
        row.student_id === studentId ? { ...row, [key]: value } : row,
      ),
    }));
  }

  function updateKkmInput(value: string) {
    updateDraft((current) => ({ ...current, kkmInput: value }));
  }

  function updateIntervalInput(value: string) {
    updateDraft((current) => ({ ...current, intervalInput: value }));
  }

  function openGradeContext(item: ERaporGradeContext) {
    setAcademicYearId(item.academic_year_id);
    setSemester(item.semester);
    setRombelId(item.rombel_id);
    setSubjectId(item.subject_id);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (save.isPending || formulaActive) return;
    if (!academicYearId || !rombelId || !subjectId) {
      setToast({
        title: "Pilih konteks",
        message: "Tahun ajaran, rombel, dan mata pelajaran wajib dipilih.",
        variant: "error",
      });
      return;
    }
    if (!matrixReady || !activeDraft) {
      setToast({
        title: "Nilai belum siap",
        message: "Tunggu data nilai untuk konteks yang dipilih selesai dimuat.",
        variant: "error",
      });
      return;
    }
    if (mode === "KKM" && (!parsedKkm.valid || !parsedIntervalLength.valid)) {
      setToast({
        title: "Periksa skala nilai",
        message: gradeIntervalMessage || "KKM dan Panjang Interval belum valid.",
        variant: "error",
      });
      return;
    }
    const entries = activeDraft.rows.map((row) => ({
      student_id: row.student_id,
      ...(mode === "KKM" || mode === "MERDEKA"
        ? { final_score: numberOrNull(row.finalInput) }
        : {
            knowledge_score: numberOrNull(row.knowledge),
            skills_score: numberOrNull(row.skills),
          }),
      description: row.description.trim() || null,
    }));
    save.mutate({
      key: currentKey,
      label: `${selectedSubject?.name || "mata pelajaran"} · ${
        selectedRombel?.name || "rombel"
      } · ${semester === "GANJIL" ? "Ganjil" : "Genap"}`,
      body: {
        academic_year_id: academicYearId,
        semester,
        rombel_id: rombelId,
        subject_id: subjectId,
        kkm: mode === "KKM" ? numberOrNull(activeDraft.kkmInput) : undefined,
        interval_length:
          mode === "KKM" ? (parsedIntervalLength.value ?? null) : undefined,
        entries,
      },
    });
  }

  return (
    <AdminLayout
      title="Input Nilai E-Rapor"
      description={
        isAdmin
          ? "Input nilai per tahun ajaran, semester, rombel, dan mata pelajaran."
          : "Input nilai sesuai penugasan wali kelas dan mata pelajaran Anda."
      }
    >
      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}
      {context.isPending && <p className="muted">Memuat penugasan e-Rapor...</p>}
      {context.isError && (
        <p className="error" role="alert">
          Penugasan e-Rapor gagal dimuat. Periksa koneksi lalu coba lagi.
        </p>
      )}
      {!context.isPending && !context.isError && !isAdmin && !rombels.length && (
        <section className="panel erapor-empty-scope">
          <p className="eyebrow">PENUGASAN E-RAPOR</p>
          <h3>Belum ada kelas yang dapat dinilai</h3>
          <p className="muted">
            Pastikan Anda tercatat sebagai wali kelas, mata pelajaran yang diampu
            sudah diatur, dan jadwal KBM untuk mapel tersebut sudah dibuat. Hubungi
            admin bila penugasan belum lengkap.
          </p>
        </section>
      )}
      {!context.isPending && !context.isError && (isAdmin || rombels.length > 0) && (
      <form className="erapor-page" onSubmit={submit}>
        <section className="panel erapor-context">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">KONTEKS NILAI</p>
              <h3>Pilih semester dan kelas</h3>
            </div>
            <span className={`erapor-mode-badge ${mode === "MERDEKA" ? "merdeka" : ""} ${mode === "KKM" ? "kkm" : ""}`}>
              {mode === "K13" ? "Kurikulum K13" : mode === "MERDEKA" ? "Kurikulum Merdeka" : "Rapor KKM"}
            </span>
          </div>
          <div className="erapor-selectors">
            <label>
              <span>Tahun ajaran</span>
              <select
                aria-label="Tahun ajaran"
                value={academicYearId}
                disabled={save.isPending}
                onChange={(event) => setAcademicYearId(event.target.value)}
              >
                {years.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.year_name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Semester</span>
              <select
                aria-label="Semester"
                value={semester}
                disabled={save.isPending}
                onChange={(event) => setSemester(event.target.value as Semester)}
              >
                {semesters.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Rombel</span>
              <select
                aria-label="Rombel"
                value={rombelId}
                disabled={save.isPending}
                onChange={(event) => setRombelId(event.target.value)}
              >
                {yearRombels.map((rombel) => (
                  <option key={rombel.id} value={rombel.id}>
                    {rombel.name}
                    {rombel.is_homeroom ? " (wali kelas)" : ""}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Mata pelajaran</span>
              <select
                aria-label="Mata pelajaran"
                value={subjectId}
                disabled={save.isPending}
                onChange={(event) => setSubjectId(event.target.value)}
              >
                {subjects.data?.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                    {!subject.in_schedule ? " (di luar jadwal)" : ""}
                    {subject.has_grades ? " · ada nilai" : ""}
                  </option>
                ))}
              </select>
            </label>
            {mode === "KKM" && (
              <>
                <label>
                  <span>KKM</span>
                  <input
                    aria-label="KKM mapel"
                    type="number"
                    min={0}
                    max={100}
                    step="0.01"
                    value={kkmInput}
                    disabled={!activeDraft || save.isPending || formulaActive}
                    onChange={(event) => updateKkmInput(event.target.value)}
                  />
                </label>
                <label>
                  <span>Panjang Interval</span>
                  <input
                    aria-label="Panjang interval"
                    type="number"
                    min={0.01}
                    max={100}
                    step="0.01"
                    inputMode="decimal"
                    placeholder="Contoh: 13,3"
                    value={intervalInput}
                    disabled={!activeDraft || save.isPending || formulaActive}
                    onChange={(event) => updateIntervalInput(event.target.value)}
                  />
                </label>
              </>
            )}
          </div>
          <div className="erapor-teacher-scope">
            <span
              className={`erapor-role-badge ${
                context.data?.is_homeroom_teacher && context.data?.is_subject_teacher
                  ? "combined"
                  : context.data?.is_homeroom_teacher
                    ? "homeroom"
                    : context.data?.is_subject_teacher
                      ? "subject"
                      : ""
              }`}
            >
              {roleLabel}
            </span>
            {!isAdmin && homeroomNames.length > 0 && (
              <span>Wali kelas: {homeroomNames.join(", ")}</span>
            )}
            {!isAdmin && subjectNames.length > 0 && (
              <span>Guru mapel: {subjectNames.join(", ")}</span>
            )}
          </div>
          {selectedRombel && !subjects.isPending && !subjects.isError && !subjects.data?.length && (
            <p className="muted" role="status">
              Tidak ada mata pelajaran yang dapat Anda nilai di kelas ini.
            </p>
          )}
          {selectedYear && selectedRombel && selectedSubject && (
            <p className="erapor-context-summary">
              {selectedYear.year_name} · {semester === "GANJIL" ? "Ganjil" : "Genap"} ·{" "}
              {selectedRombel.name} · {selectedSubject.name}
            </p>
          )}
          {formulaActive && (
            <p className="erapor-formula-banner" role="status">
              Nilai periode ini dihitung dari komponen (versi skema {grades.data?.scheme_version}). Input langsung dinonaktifkan. Periksa atau ubah{" "}
              <Link href="/erapor/ujian">Nilai Ujian</Link>, nilai harian di sesi absensi, dan kehadiran.
            </p>
          )}
          <div className="erapor-context-footer">
            {overview.data && (
              <div className="erapor-progress">
                <span>{overview.data.students} siswa</span>
                <span>{overview.data.cards} rapor</span>
                <span>{overview.data.finalized} final</span>
                <span>{overview.data.draft} draft</span>
              </div>
            )}
            <button
              type="submit"
              className="button-with-icon erapor-context-save"
              disabled={!matrixReady || !activeDraft || formulaActive || save.isPending}
              title="Simpan nilai dan hitung ulang predikat siswa"
            >
              <Save size={16} aria-hidden="true" />
              {save.isPending ? "Menyimpan..." : "Simpan"}
            </button>
          </div>
        </section>

        {isAdmin && recentGrades.data?.items.length ? (
          <section className="panel erapor-recent-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">NILAI TERSIMPAN</p>
                <h3>Input nilai terbaru</h3>
              </div>
            </div>
            <p className="erapor-recent-hint">
              Pilih konteks yang pernah diisi guru untuk langsung membuka nilainya.
            </p>
            <div className="erapor-recent-list">
              {recentGrades.data.items.map((item) => (
                <button
                  key={[
                    item.academic_year_id,
                    item.semester,
                    item.rombel_id,
                    item.subject_id,
                  ].join("|")}
                  type="button"
                  className="erapor-recent-item"
                  disabled={save.isPending}
                  onClick={() => openGradeContext(item)}
                >
                  <strong>{item.subject_name}</strong>
                  <span>
                    {item.rombel_name} · {item.academic_year_name} ·{" "}
                    {item.semester === "GANJIL" ? "Ganjil" : "Genap"}
                  </span>
                  <small>
                    {item.graded_students} siswa sudah dinilai
                    {item.last_updated_at
                      ? ` · ${formatUpdatedAt(item.last_updated_at)}`
                      : ""}
                  </small>
                </button>
              ))}
            </div>
          </section>
        ) : null}

        <section className="panel erapor-grade-panel">
          <div className="panel-heading erapor-grade-heading">
            <div>
              <p className="eyebrow">INPUT NILAI</p>
              <h3>{selectedSubject?.name || "Pilih mata pelajaran"}</h3>
            </div>
            <button
              type="submit"
              className="button-with-icon"
              disabled={!matrixReady || !activeDraft || formulaActive || save.isPending}
            >
              <Save size={16} aria-hidden="true" />
              {save.isPending ? "Menyimpan..." : formulaActive ? "Nilai Terkunci" : "Simpan Nilai"}
            </button>
            {showGradeInterval && (
              <GradeIntervalLegend
                bands={gradeIntervalBands}
                kkm={effectiveKkm}
                intervalLength={effectiveIntervalLength}
                message={gradeIntervalMessage}
              />
            )}
          </div>
          {rombelReady && subjects.isPending && (
            <p className="muted">Memuat mata pelajaran...</p>
          )}
          {subjectReady && grades.isError && (
            <p className="error" role="alert">
              Nilai gagal dimuat. Periksa konteks yang dipilih.
            </p>
          )}
          {subjectReady && grades.isPending && (
            <p className="muted">Memuat nilai...</p>
          )}
          {matrixReady && activeDraft && !rows.length && (
            <p className="muted">Tidak ada siswa aktif di rombel ini.</p>
          )}
          {matrixReady && activeDraft && rows.length > 0 && !hasEnteredValues && (
            <p className="erapor-empty-values" role="status">
              Belum ada nilai pada {selectedSubject?.name || "mapel ini"} di
              konteks ini.
              {otherGradeContexts[0] ? (
                <>
                  {" "}Nilai terbaru tersedia di{" "}
                  <button
                    type="button"
                    disabled={save.isPending}
                    onClick={() => openGradeContext(otherGradeContexts[0])}
                  >
                    {otherGradeContexts[0].subject_name} ·{" "}
                    {otherGradeContexts[0].rombel_name}
                  </button>
                  .
                </>
              ) : null}
            </p>
          )}
          {rows.length > 0 && (
            <div
              className="erapor-table-wrap"
              data-grades-subject={grades.data?.subject_id || ""}
            >
              <table className="reports-table erapor-grade-table">
                <thead>
                  <tr>
                    <th>No</th>
                    <th>Nama</th>
                    <th>NISN</th>
                    {mode === "KKM" ? (
                      <>
                        <th>KKM</th>
                        <th>Nilai</th>
                      </>
                    ) : mode === "MERDEKA" ? (
                      <th>Nilai Akhir</th>
                    ) : (
                      <>
                        <th>Pengetahuan</th>
                        <th>Keterampilan</th>
                        <th>Nilai Akhir</th>
                      </>
                    )}
                    <th>Predikat</th>
                    <th>Deskripsi</th>
                    <th>Status</th>
                    {isAdmin && <th>Aksi</th>}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row, index) => (
                    <tr key={row.student_id}>
                      <td data-label="No">{index + 1}</td>
                      <td data-label="Nama">{row.full_name}</td>
                      <td data-label="NISN">{row.nisn || "-"}</td>
                      {mode === "KKM" ? (
                        <>
                          <td data-label="KKM">{kkmInput || "-"}</td>
                          <td data-label="Nilai">
                            <input
                              aria-label={`Nilai ${row.full_name}`}
                              type="number"
                              min={0}
                              max={100}
                              step="0.01"
                              value={row.finalInput}
                              disabled={save.isPending || formulaActive}
                              onChange={(event) =>
                                updateRow(row.student_id, "finalInput", event.target.value)
                              }
                            />
                          </td>
                        </>
                      ) : mode === "MERDEKA" ? (
                        <td data-label="Nilai Akhir">
                          <input
                            aria-label={`Nilai akhir ${row.full_name}`}
                            type="number"
                            min={0}
                            max={100}
                            step="0.01"
                            value={row.finalInput}
                            onChange={(event) =>
                              updateRow(row.student_id, "finalInput", event.target.value)
                            }
                          />
                        </td>
                      ) : (
                        <>
                          <td data-label="Pengetahuan">
                            <input
                              aria-label={`Pengetahuan ${row.full_name}`}
                              type="number"
                              min={0}
                              max={100}
                              step="0.01"
                              value={row.knowledge}
                              disabled={save.isPending || formulaActive}
                              onChange={(event) =>
                                updateRow(row.student_id, "knowledge", event.target.value)
                              }
                            />
                          </td>
                          <td data-label="Keterampilan">
                            <input
                              aria-label={`Keterampilan ${row.full_name}`}
                              type="number"
                              min={0}
                              max={100}
                              step="0.01"
                              value={row.skills}
                              disabled={save.isPending || formulaActive}
                              onChange={(event) =>
                                updateRow(row.student_id, "skills", event.target.value)
                              }
                            />
                          </td>
                          <td data-label="Nilai Akhir">{row.finalScore ?? "-"}</td>
                        </>
                      )}
                      <td data-label="Predikat">{row.predicate || "-"}</td>
                      <td data-label="Deskripsi">
                        <input
                          aria-label={`Deskripsi ${row.full_name}`}
                          value={row.description}
                          disabled={save.isPending || formulaActive}
                          onChange={(event) =>
                            updateRow(row.student_id, "description", event.target.value)
                          }
                          placeholder="Deskripsi capaian"
                        />
                      </td>
                      <td data-label="Status">{row.status || "BELUM ADA"}</td>
                      {isAdmin && (
                        <td data-label="Aksi">
                          <Link
                            className="button-with-icon"
                            href={{
                              pathname: "/erapor/rapor",
                              query: {
                                academic_year_id: academicYearId,
                                semester,
                                rombel_id: rombelId,
                                student_id: row.student_id,
                              },
                            }}
                          >
                            <ExternalLink size={14} aria-hidden="true" />
                            Rapor
                          </Link>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </form>
      )}
    </AdminLayout>
  );
}
