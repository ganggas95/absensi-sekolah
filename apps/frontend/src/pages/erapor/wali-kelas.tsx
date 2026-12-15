import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Eye, Save } from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ReportReviewModal, {
  type ReportReviewTarget,
} from "../../components/erapor/ReportReviewModal";
import Toast from "../../components/Toast";
import {
  PERSONALITY_OPTIONS,
  legacyPersonalityOption,
} from "../../lib/erapor-personality";
import { api } from "../../services/api";
import type {
  ERaporHomeroomContext,
  ERaporHomeroomStudent,
  ERaporHomeroomUpdate,
  Semester,
} from "../../types";

type StudentForm = {
  sick_days: string;
  permission_days: string;
  absent_days: string;
  behavior_score: string;
  diligence_score: string;
  neatness_score: string;
  homeroom_notes: string;
};

type ToastState = { title: string; message: string; variant: "success" | "error" };

type SaveArgs = {
  studentId: string;
  studentName: string;
  payload: ERaporHomeroomUpdate;
};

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

function formFromRow(row: ERaporHomeroomStudent): StudentForm {
  return {
    sick_days: String(row.sick_days),
    permission_days: String(row.permission_days),
    absent_days: String(row.absent_days),
    behavior_score: row.behavior_score || "",
    diligence_score: row.diligence_score || "",
    neatness_score: row.neatness_score || "",
    homeroom_notes: row.homeroom_notes || "",
  };
}

function parseCount(value: string): number | null {
  const trimmed = value.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  const number = Number(trimmed);
  return number <= 365 ? number : null;
}

function statusLabel(row: ERaporHomeroomStudent) {
  if (row.rombel_conflict) return "Rapor di kelas lain";
  if (row.status === "FINAL") return "Final";
  if (row.status === "DRAFT") return "Draft";
  return "Belum ada rapor";
}

function canReview(row: ERaporHomeroomStudent) {
  return Boolean(row.card_id && !row.rombel_conflict);
}

function reviewTarget(row: ERaporHomeroomStudent): ReportReviewTarget {
  return {
    studentId: row.student_id,
    studentName: row.full_name,
    nisn: row.nisn,
  };
}

function legacyOption(value: string) {
  return legacyPersonalityOption(value || null);
}

function PersonalitySelect({
  label,
  ariaLabel,
  value,
  onChange,
}: {
  label: string;
  ariaLabel: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const legacy = legacyOption(value);
  return (
    <label>
      <span>{label}</span>
      <select
        aria-label={ariaLabel}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">Belum diisi</option>
        {legacy && <option value={legacy}>Nilai lama: {legacy}</option>}
        {PERSONALITY_OPTIONS.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </label>
  );
}

function StudentReadonly({
  row,
  controlsId,
}: {
  row: ERaporHomeroomStudent;
  controlsId: string;
}) {
  return (
    <div id={controlsId} className="erapor-wali-readonly">
      <p className="erapor-wali-lock-note">
        {row.rombel_conflict
          ? "Rapor siswa ini tercatat di kelas lain. Hubungi admin untuk memperbaikinya."
          : "Rapor sudah final sehingga rekap tidak dapat diubah."}
      </p>
      <dl>
        <div>
          <dt>Sakit</dt>
          <dd>{row.sick_days}</dd>
        </div>
        <div>
          <dt>Izin</dt>
          <dd>{row.permission_days}</dd>
        </div>
        <div>
          <dt>Alpa</dt>
          <dd>{row.absent_days}</dd>
        </div>
        <div>
          <dt>Kelakuan</dt>
          <dd>{row.behavior_score || "-"}</dd>
        </div>
        <div>
          <dt>Kerajinan</dt>
          <dd>{row.diligence_score || "-"}</dd>
        </div>
        <div>
          <dt>Kerapian</dt>
          <dd>{row.neatness_score || "-"}</dd>
        </div>
      </dl>
      <div>
        <span className="erapor-wali-readonly-label">Catatan wali kelas</span>
        <p className="erapor-wali-readonly-notes">{row.homeroom_notes || "-"}</p>
      </div>
    </div>
  );
}

function StudentEditor({
  row,
  controlsId,
  isSaving,
  onSave,
  onCancel,
}: {
  row: ERaporHomeroomStudent;
  controlsId: string;
  isSaving: boolean;
  onSave: (form: StudentForm) => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState<StudentForm>(() => formFromRow(row));
  const [error, setError] = useState<string | null>(null);

  function updateField(key: keyof StudentForm, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const counts = [form.sick_days, form.permission_days, form.absent_days].map(
      parseCount,
    );
    if (counts.some((value) => value === null)) {
      setError("Jumlah Sakit, Izin, dan Alpa harus bilangan bulat 0 sampai 365.");
      return;
    }
    setError(null);
    onSave(form);
  }

  return (
    <form id={controlsId} className="erapor-wali-form" onSubmit={submit}>
      <fieldset>
        <legend>Rekap Kehadiran</legend>
        <div className="erapor-wali-form-grid">
          <label>
            <span>Sakit</span>
            <input
              aria-label="Sakit"
              type="number"
              min={0}
              max={365}
              step={1}
              inputMode="numeric"
              required
              value={form.sick_days}
              onChange={(event) => updateField("sick_days", event.target.value)}
            />
          </label>
          <label>
            <span>Izin</span>
            <input
              aria-label="Izin"
              type="number"
              min={0}
              max={365}
              step={1}
              inputMode="numeric"
              required
              value={form.permission_days}
              onChange={(event) => updateField("permission_days", event.target.value)}
            />
          </label>
          <label>
            <span>Alpa</span>
            <input
              aria-label="Alpa"
              type="number"
              min={0}
              max={365}
              step={1}
              inputMode="numeric"
              required
              value={form.absent_days}
              onChange={(event) => updateField("absent_days", event.target.value)}
            />
          </label>
        </div>
      </fieldset>
      <fieldset>
        <legend>Kepribadian</legend>
        <div className="erapor-wali-form-grid">
          <PersonalitySelect
            label="Kelakuan"
            ariaLabel="Nilai kelakuan"
            value={form.behavior_score}
            onChange={(value) => updateField("behavior_score", value)}
          />
          <PersonalitySelect
            label="Kerajinan"
            ariaLabel="Nilai kerajinan"
            value={form.diligence_score}
            onChange={(value) => updateField("diligence_score", value)}
          />
          <PersonalitySelect
            label="Kerapian"
            ariaLabel="Nilai kerapian"
            value={form.neatness_score}
            onChange={(value) => updateField("neatness_score", value)}
          />
        </div>
      </fieldset>
      <label className="erapor-wali-notes">
        <span>Catatan wali kelas</span>
        <textarea
          aria-label="Catatan wali kelas"
          maxLength={2000}
          rows={4}
          placeholder="Tulis catatan perkembangan siswa..."
          value={form.homeroom_notes}
          onChange={(event) => updateField("homeroom_notes", event.target.value)}
        />
        <small>{form.homeroom_notes.length}/2000 karakter</small>
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="erapor-wali-actions">
        <button type="submit" className="button-with-icon" disabled={isSaving}>
          <Save size={16} aria-hidden="true" />
          {isSaving ? "Menyimpan..." : "Simpan Rekap"}
        </button>
        <button
          type="button"
          className="erapor-wali-secondary"
          onClick={onCancel}
          disabled={isSaving}
        >
          Batal
        </button>
      </div>
    </form>
  );
}

export default function ERaporHomeroomPage() {
  const queryClient = useQueryClient();
  const [academicYearId, setAcademicYearId] = useState("");
  const [semester, setSemester] = useState<Semester>("GANJIL");
  const [rombelId, setRombelId] = useState("");
  const [expandedStudentId, setExpandedStudentId] = useState<string | null>(null);
  const [selectedStudentIds, setSelectedStudentIds] = useState<string[]>([]);
  const [reviewQueue, setReviewQueue] = useState<ReportReviewTarget[] | null>(
    null,
  );
  const [toast, setToast] = useState<ToastState | null>(null);

  const context = useQuery<ERaporHomeroomContext>({
    queryKey: ["erapor", "homeroom", "context"],
    queryFn: async () => (await api.get("/erapor/homeroom/context")).data,
  });
  const years = useMemo(
    () => context.data?.academic_years ?? [],
    [context.data],
  );
  const yearRombels = useMemo(
    () =>
      (context.data?.rombels ?? []).filter(
        (rombel) => rombel.academic_year_id === academicYearId,
      ),
    [context.data, academicYearId],
  );

  useEffect(() => {
    if (years.some((year) => year.id === academicYearId)) return;
    if (!years.length) {
      setAcademicYearId("");
      return;
    }
    const active = years.find((year) => year.is_active);
    setAcademicYearId(active?.id || years[0].id);
  }, [academicYearId, years]);

  useEffect(() => {
    if (yearRombels.some((rombel) => rombel.id === rombelId)) return;
    setRombelId(yearRombels[0]?.id || "");
  }, [rombelId, yearRombels]);

  useEffect(() => {
    setExpandedStudentId(null);
    setSelectedStudentIds([]);
    setReviewQueue(null);
  }, [academicYearId, semester, rombelId]);

  const students = useQuery<ERaporHomeroomStudent[]>({
    queryKey: [
      "erapor",
      "homeroom",
      "students",
      academicYearId,
      semester,
      rombelId,
    ],
    queryFn: async () =>
      (
        await api.get("/erapor/homeroom/students", {
          params: {
            academic_year_id: academicYearId,
            semester,
            rombel_id: rombelId,
          },
        })
      ).data,
    enabled: Boolean(academicYearId && semester && rombelId),
  });

  const reviewableStudents = useMemo(
    () => (students.data ?? []).filter(canReview),
    [students.data],
  );
  const selectedReviews = useMemo(() => {
    const selected = new Set(selectedStudentIds);
    return reviewableStudents.filter((row) => selected.has(row.student_id));
  }, [reviewableStudents, selectedStudentIds]);
  const allReviewableSelected =
    reviewableStudents.length > 0 &&
    selectedReviews.length === reviewableStudents.length;

  useEffect(() => {
    setSelectedStudentIds((current) => {
      if (!current.length) return current;
      const eligible = new Set(
        reviewableStudents.map((row) => row.student_id),
      );
      const next = current.filter((studentId) => eligible.has(studentId));
      return next.length === current.length ? current : next;
    });
  }, [reviewableStudents]);

  const save = useMutation<ERaporHomeroomStudent, unknown, SaveArgs>({
    mutationFn: async ({ studentId, payload }) =>
      (
        await api.put(`/erapor/homeroom/students/${studentId}`, payload)
      ).data,
    onSuccess: async (_, variables) => {
      setExpandedStudentId(null);
      await queryClient.invalidateQueries({
        queryKey: ["erapor", "homeroom", "students"],
      });
      setToast({
        title: "Rekap disimpan",
        message: `Rekap wali kelas ${variables.studentName} berhasil disimpan.`,
        variant: "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menyimpan",
        message: errorMessage(
          error,
          "Rekap wali kelas gagal disimpan. Periksa kembali input.",
        ),
        variant: "error",
      }),
  });

  function saveStudent(row: ERaporHomeroomStudent, form: StudentForm) {
    save.mutate({
      studentId: row.student_id,
      studentName: row.full_name,
      payload: {
        academic_year_id: academicYearId,
        semester,
        rombel_id: rombelId,
        sick_days: Number(form.sick_days),
        permission_days: Number(form.permission_days),
        absent_days: Number(form.absent_days),
        behavior_score: form.behavior_score || null,
        diligence_score: form.diligence_score || null,
        neatness_score: form.neatness_score || null,
        homeroom_notes: form.homeroom_notes.trim() || null,
      },
    });
  }

  function toggleStudent(studentId: string) {
    setExpandedStudentId((current) =>
      current === studentId ? null : studentId,
    );
  }

  function toggleSelection(studentId: string) {
    setSelectedStudentIds((current) =>
      current.includes(studentId)
        ? current.filter((id) => id !== studentId)
        : [...current, studentId],
    );
  }

  function toggleSelectAll() {
    if (allReviewableSelected) {
      setSelectedStudentIds([]);
      return;
    }
    setSelectedStudentIds(reviewableStudents.map((row) => row.student_id));
  }

  function openReviewQueue(rows: ERaporHomeroomStudent[]) {
    if (!rows.length) return;
    setReviewQueue(rows.map(reviewTarget));
  }

  const hasClasses = years.length > 0 && (context.data?.rombels.length ?? 0) > 0;

  return (
    <AdminLayout
      title="Rekap Wali Kelas"
      description="Isi rekap kehadiran, kepribadian, dan catatan wali kelas untuk siswa di kelas yang Anda ampu."
    >
      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}
      {context.isPending && (
        <p className="muted">Memuat penugasan wali kelas...</p>
      )}
      {context.isError && (
        <p className="error" role="alert">
          Penugasan wali kelas gagal dimuat. Periksa koneksi lalu coba lagi.
        </p>
      )}
      {!context.isPending && !context.isError && !hasClasses && (
        <section className="panel erapor-empty-scope">
          <p className="eyebrow">REKAP WALI KELAS</p>
          <h3>Belum ada kelas wali kelas</h3>
          <p className="muted">
            Anda belum ditugaskan sebagai wali kelas. Hubungi admin bila penugasan
            kelas belum diatur.
          </p>
        </section>
      )}
      {!context.isPending && !context.isError && hasClasses && (
        <div className="erapor-wali-page">
          <section className="panel erapor-context">
            <div>
              <p className="eyebrow">KELAS WALI KELAS</p>
              <h3>Pilih kelas dan semester</h3>
            </div>
            <div className="erapor-wali-filters">
              <label>
                <span>Tahun ajaran</span>
                <select
                  aria-label="Tahun ajaran"
                  value={academicYearId}
                  onChange={(event) => setAcademicYearId(event.target.value)}
                >
                  {years.map((year) => (
                    <option key={year.id} value={year.id}>
                      {year.year_name}
                      {year.is_active ? " (aktif)" : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Semester</span>
                <select
                  aria-label="Semester"
                  value={semester}
                  onChange={(event) =>
                    setSemester(event.target.value as Semester)
                  }
                >
                  {semesters.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Kelas</span>
                <select
                  aria-label="Kelas wali kelas"
                  value={rombelId}
                  onChange={(event) => setRombelId(event.target.value)}
                >
                  {yearRombels.length === 0 && (
                    <option value="">Tidak ada kelas</option>
                  )}
                  {yearRombels.map((rombel) => (
                    <option key={rombel.id} value={rombel.id}>
                      {rombel.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </section>

          <section className="panel erapor-wali-students">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">DAFTAR SISWA</p>
                <h3>Rekap per siswa</h3>
              </div>
              {students.data && (
                <span className="muted">{students.data.length} siswa aktif</span>
              )}
            </div>
            {students.data && reviewableStudents.length > 0 && (
              <div className="erapor-wali-review-bar">
                <button
                  type="button"
                  className="erapor-wali-select-all"
                  onClick={toggleSelectAll}
                >
                  {allReviewableSelected
                    ? "Batalkan semua pilihan"
                    : "Pilih semua rapor tersedia"}
                </button>
                <button
                  type="button"
                  className="button-with-icon erapor-wali-review-selected"
                  onClick={() => openReviewQueue(selectedReviews)}
                  disabled={!selectedReviews.length}
                >
                  <Eye size={16} aria-hidden="true" />
                  Review terpilih ({selectedReviews.length})
                </button>
              </div>
            )}
            {students.isPending && rombelId && (
              <p className="muted">Memuat daftar siswa...</p>
            )}
            {students.isError && (
              <p className="error" role="alert">
                Daftar siswa gagal dimuat. Periksa koneksi lalu coba lagi.
              </p>
            )}
            {!students.isPending &&
              !students.isError &&
              students.data?.length === 0 && (
                <p className="muted">Belum ada siswa aktif di kelas ini.</p>
              )}
            {students.data && students.data.length > 0 && (
              <ul className="erapor-wali-list">
                {students.data.map((row) => {
                  const expanded = expandedStudentId === row.student_id;
                  const controlsId = `wali-student-${row.student_id}`;
                  const locked = row.status === "FINAL" || row.rombel_conflict;
                  const reviewable = canReview(row);
                  const isSaving =
                    save.isPending && save.variables?.studentId === row.student_id;
                  return (
                    <li key={row.student_id} className="erapor-wali-card">
                      <div className="erapor-wali-summary">
                        <div className="erapor-wali-identity-row">
                          {reviewableStudents.length > 0 &&
                            (reviewable ? (
                              <label className="erapor-wali-check">
                                <input
                                  type="checkbox"
                                  aria-label={`Pilih rapor ${row.full_name}`}
                                  checked={selectedStudentIds.includes(
                                    row.student_id,
                                  )}
                                  onChange={() =>
                                    toggleSelection(row.student_id)
                                  }
                                />
                              </label>
                            ) : (
                              <span
                                className="erapor-wali-check-placeholder"
                                aria-hidden="true"
                              />
                            ))}
                          <div className="erapor-wali-identity">
                            <strong>{row.full_name}</strong>
                            <span className="muted">
                              {row.nisn
                                ? `NISN ${row.nisn}`
                                : "NISN belum diisi"}
                            </span>
                          </div>
                        </div>
                        <span
                          className={`erapor-wali-status${
                            locked ? " locked" : ""
                          }`}
                        >
                          {statusLabel(row)}
                        </span>
                        <p className="erapor-wali-stats">
                          Sakit {row.sick_days} · Izin {row.permission_days} ·
                          Alpa {row.absent_days}
                        </p>
                        <div className="erapor-wali-actions-row">
                          {reviewable && (
                            <button
                              type="button"
                              className="button-with-icon erapor-wali-review"
                              onClick={() => openReviewQueue([row])}
                            >
                              <Eye size={16} aria-hidden="true" />
                              Review Rapor
                            </button>
                          )}
                          <button
                            type="button"
                            className="erapor-wali-toggle"
                            aria-expanded={expanded}
                            aria-controls={controlsId}
                            onClick={() => toggleStudent(row.student_id)}
                          >
                            {expanded ? (
                              <ChevronUp size={16} aria-hidden="true" />
                            ) : (
                              <ChevronDown size={16} aria-hidden="true" />
                            )}
                            {locked
                              ? "Lihat data"
                              : expanded
                                ? "Tutup"
                                : "Isi rekap"}
                          </button>
                        </div>
                      </div>
                      {expanded &&
                        (locked ? (
                          <StudentReadonly row={row} controlsId={controlsId} />
                        ) : (
                          <StudentEditor
                            key={row.student_id}
                            row={row}
                            controlsId={controlsId}
                            isSaving={isSaving}
                            onSave={(form) => saveStudent(row, form)}
                            onCancel={() => setExpandedStudentId(null)}
                          />
                        ))}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      )}
      {reviewQueue && (
        <ReportReviewModal
          open
          onClose={() => setReviewQueue(null)}
          targets={reviewQueue}
          academicYearId={academicYearId}
          semester={semester}
        />
      )}
    </AdminLayout>
  );
}
