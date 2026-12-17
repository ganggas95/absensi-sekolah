import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarRange, Save } from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import Toast from "../../components/Toast";
import { api } from "../../services/api";
import type {
  AcademicTerm,
  AcademicYear,
  AssessmentScheme,
  AssessmentSchemeList,
  AssessmentSchemePreview,
  Semester,
} from "../../types";

type ToastState = { title: string; message: string; variant: "success" | "error" };

type SchemeForm = {
  include_daily: boolean;
  daily_weight: number;
  include_mid: boolean;
  mid_weight: number;
  include_exam: boolean;
  exam_weight: number;
  include_attendance: boolean;
  attendance_weight: number;
  good_threshold: number;
  attention_threshold: number;
  alpha_threshold: number;
  late_threshold: number;
  truancy_threshold: number;
};

const DEFAULT_FORM: SchemeForm = {
  include_daily: true,
  daily_weight: 30,
  include_mid: true,
  mid_weight: 20,
  include_exam: true,
  exam_weight: 40,
  include_attendance: true,
  attendance_weight: 10,
  good_threshold: 85,
  attention_threshold: 75,
  alpha_threshold: 3,
  late_threshold: 3,
  truancy_threshold: 2,
};

function formFromScheme(scheme: AssessmentScheme): SchemeForm {
  return {
    include_daily: scheme.include_daily,
    daily_weight: scheme.daily_weight,
    include_mid: scheme.include_mid,
    mid_weight: scheme.mid_weight,
    include_exam: scheme.include_exam,
    exam_weight: scheme.exam_weight,
    include_attendance: scheme.include_attendance,
    attendance_weight: scheme.attendance_weight,
    good_threshold: scheme.good_threshold,
    attention_threshold: scheme.attention_threshold,
    alpha_threshold: scheme.alpha_threshold,
    late_threshold: scheme.late_threshold,
    truancy_threshold: scheme.truancy_threshold,
  };
}

function errorMessage(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item: any) => item?.msg || String(item)).join(", ");
  }
  return fallback;
}

function semesterLabel(semester: Semester) {
  return semester === "GANJIL" ? "Ganjil" : "Genap";
}

export default function AssessmentSettingsPage() {
  const queryClient = useQueryClient();
  const [academicYearId, setAcademicYearId] = useState("");
  const [semester, setSemester] = useState<Semester>("GANJIL");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [termId, setTermId] = useState("");
  const [form, setForm] = useState<SchemeForm>(DEFAULT_FORM);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [impact, setImpact] = useState<AssessmentSchemePreview | null>(null);

  const years = useQuery<AcademicYear[]>({
    queryKey: ["academic-years"],
    queryFn: async () => (await api.get("/management/academic-years")).data,
  });
  const terms = useQuery<AcademicTerm[]>({
    queryKey: ["erapor", "terms"],
    queryFn: async () => (await api.get("/erapor/terms")).data,
  });
  const schemes = useQuery<AssessmentSchemeList>({
    queryKey: ["erapor", "assessment-schemes", termId],
    queryFn: async () =>
      (
        await api.get("/erapor/assessment-schemes", {
          params: { term_id: termId },
        })
      ).data,
    enabled: Boolean(termId),
  });

  useEffect(() => {
    if (academicYearId || !years.data?.length) return;
    setAcademicYearId(
      years.data.find((year) => year.is_active)?.id || years.data[0].id,
    );
  }, [academicYearId, years.data]);

  useEffect(() => {
    if (termId || !terms.data?.length) return;
    setTermId(terms.data[0].id);
  }, [termId, terms.data]);

  useEffect(() => {
    if (!termId || schemes.data?.term.id !== termId) return;
    setForm(
      schemes.data.active ? formFromScheme(schemes.data.active) : DEFAULT_FORM,
    );
    setImpact(null);
  }, [termId, schemes.data?.term.id, schemes.data?.active?.id]);

  useEffect(() => {
    setImpact(null);
  }, [form]);

  const selectedTerm = terms.data?.find((term) => term.id === termId);
  const schemeReady = Boolean(termId && schemes.data?.term.id === termId);
  const normalized = useMemo(() => {
    const values = [
      { key: "Harian", enabled: form.include_daily, weight: form.daily_weight },
      { key: "Mid", enabled: form.include_mid, weight: form.mid_weight },
      { key: "UAS", enabled: form.include_exam, weight: form.exam_weight },
      { key: "Absensi", enabled: form.include_attendance, weight: form.attendance_weight },
    ];
    const total = values
      .filter((item) => item.enabled)
      .reduce((sum, item) => sum + Number(item.weight || 0), 0);
    return {
      total,
      parts: values.map((item) => ({
        ...item,
        percent: item.enabled && total > 0 ? Math.round((Number(item.weight || 0) * 1000) / total) / 10 : 0,
      })),
    };
  }, [form]);

  const saveTerm = useMutation({
    mutationFn: async () =>
      (
        await api.put("/erapor/terms", {
          academic_year_id: academicYearId,
          semester,
          start_date: startDate,
          end_date: endDate,
        })
      ).data as AcademicTerm,
    onSuccess: async (term) => {
      await queryClient.invalidateQueries({ queryKey: ["erapor", "terms"] });
      setTermId(term.id);
      setToast({ title: "Periode disimpan", message: "Tanggal semester tersimpan dan siap dipakai untuk perhitungan.", variant: "success" });
    },
    onError: (error) => setToast({ title: "Periode gagal disimpan", message: errorMessage(error, "Periksa tanggal semester."), variant: "error" }),
  });

  const previewScheme = useMutation({
    mutationFn: async () =>
      (
        await api.post("/erapor/assessment-schemes/preview", {
          term_id: termId,
          ...form,
        })
      ).data as AssessmentSchemePreview,
    onSuccess: (result) => setImpact(result),
    onError: (error) => setToast({ title: "Pratinjau gagal", message: errorMessage(error, "Periksa bobot dan pilihan sumber nilai."), variant: "error" }),
  });

  const saveScheme = useMutation({
    mutationFn: async () =>
      (
        await api.post("/erapor/assessment-schemes", {
          term_id: termId,
          ...form,
        })
      ).data as AssessmentScheme,
    onSuccess: async (scheme) => {
      await queryClient.invalidateQueries({ queryKey: ["erapor", "terms"] });
      await queryClient.invalidateQueries({ queryKey: ["erapor", "assessment-schemes", termId] });
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({ title: "Komposisi nilai disimpan", message: `Versi ${scheme.version} menjadi komposisi aktif untuk periode ini. Rapor final tidak berubah.`, variant: "success" });
    },
    onError: (error) => setToast({ title: "Komposisi gagal disimpan", message: errorMessage(error, "Periksa bobot dan pilihan sumber nilai."), variant: "error" }),
  });

  function submitTerm(event: FormEvent) {
    event.preventDefault();
    if (!academicYearId || !startDate || !endDate || saveTerm.isPending) return;
    saveTerm.mutate();
  }

  function submitScheme(event: FormEvent) {
    event.preventDefault();
    if (!termId || !schemeReady || saveScheme.isPending) return;
    saveScheme.mutate();
  }

  const setNumber = (field: keyof SchemeForm, value: string) =>
    setForm((current) => ({ ...current, [field]: Number(value) }));

  return (
    <AdminLayout
      adminOnly
      title="Komposisi Nilai"
      description="Tentukan periode semester dan sumber nilai yang membentuk Nilai Pengetahuan, Keterampilan, serta Nilai Semester."
    >
      <div className="erapor-page">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">1 · PERIODE SEMESTER</p>
              <h3>Tanggal semester</h3>
            </div>
            <CalendarRange size={20} aria-hidden="true" />
          </div>
          <p className="muted">
            Absensi dan nilai harian dihitung hanya pada rentang tanggal semester.
            Satu pertemuan tidak boleh masuk dua semester.
          </p>
          <form className="assessment-grid" onSubmit={submitTerm}>
            <label>
              <span>Tahun ajaran</span>
              <select value={academicYearId} onChange={(event) => setAcademicYearId(event.target.value)}>
                {(years.data || []).map((year) => (
                  <option key={year.id} value={year.id}>{year.year_name}</option>
                ))}
              </select>
            </label>
            <label>
              <span>Semester</span>
              <select value={semester} onChange={(event) => setSemester(event.target.value as Semester)}>
                <option value="GANJIL">Ganjil</option>
                <option value="GENAP">Genap</option>
              </select>
            </label>
            <label>
              <span>Mulai</span>
              <input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} required />
            </label>
            <label>
              <span>Selesai</span>
              <input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} required />
            </label>
            <button type="submit" className="button-with-icon" disabled={saveTerm.isPending}>
              <Save size={16} aria-hidden="true" /> Simpan periode
            </button>
          </form>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">2 · PERIODE PENILAIAN</p>
              <h3>Komposisi Nilai Semester</h3>
            </div>
            <label className="assessment-term-select">
              <span>Periode</span>
              <select
                value={termId}
                onChange={(event) => {
                  setTermId(event.target.value);
                  setImpact(null);
                }}
              >
                {(terms.data || []).map((term) => (
                  <option key={term.id} value={term.id}>
                    {term.academic_year_name} · {semesterLabel(term.semester)} · {term.start_date} s.d. {term.end_date}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {!selectedTerm && <p className="muted">Simpan periode semester terlebih dahulu.</p>}
          {selectedTerm && (
            <>
              <p className="muted">
                Centang sumber yang digunakan. Bobot dibagi otomatis agar total efektif selalu 100%.
                Rumus: Pengetahuan dan Keterampilan dihitung dari Harian/Mid/UAS, lalu Nilai Semester menggabungkan nilai akademik dengan Absensi.
              </p>
              <form className="assessment-form" onSubmit={submitScheme}>
                <div className="assessment-source-list">
                  {[
                    { key: "daily", label: "Nilai Harian", enabled: form.include_daily, weight: form.daily_weight, toggle: "include_daily", weightField: "daily_weight", note: "Rata-rata nilai pengetahuan dan keterampilan yang diisi pada sesi KBM." },
                    { key: "mid", label: "Nilai Mid Semester", enabled: form.include_mid, weight: form.mid_weight, toggle: "include_mid", weightField: "mid_weight", note: "Nilai pengetahuan/keterampilan yang diinput guru." },
                    { key: "exam", label: "Nilai Ujian Semester", enabled: form.include_exam, weight: form.exam_weight, toggle: "include_exam", weightField: "exam_weight", note: "UAS pengetahuan/keterampilan per mapel." },
                    { key: "attendance", label: "Nilai Absensi", enabled: form.include_attendance, weight: form.attendance_weight, toggle: "include_attendance", weightField: "attendance_weight", note: "Kehadiran KBM mapel: hadir/izin/sakit bernilai penuh, terlambat setengah, alpa nol." },
                  ].map((item) => (
                    <div className="assessment-source" key={item.key}>
                      <label className="assessment-check">
                        <input
                          type="checkbox"
                          checked={item.enabled as boolean}
                          onChange={(event) => setForm((current) => ({ ...current, [item.toggle]: event.target.checked }))}
                        />
                        <span>
                          <strong>{item.label}</strong>
                          <small>{item.note}</small>
                        </span>
                      </label>
                      <label className="assessment-weight">
                        <span>Bobot</span>
                        <input
                          type="number"
                          min={0}
                          max={100}
                          step={1}
                          value={item.weight as number}
                          disabled={!item.enabled}
                          onChange={(event) => setNumber(item.weightField as keyof SchemeForm, event.target.value)}
                        />
                      </label>
                      <span className="assessment-effective">{normalized.parts.find((part) => part.key === item.key)?.percent ?? 0}% efektif</span>
                    </div>
                  ))}
                </div>
                <div className="assessment-thresholds">
                  <label><span>Ambang capaian baik</span><input type="number" min={0} max={100} value={form.good_threshold} onChange={(event) => setNumber("good_threshold", event.target.value)} /></label>
                  <label><span>Ambang perlu peningkatan</span><input type="number" min={0} max={100} value={form.attention_threshold} onChange={(event) => setNumber("attention_threshold", event.target.value)} /></label>
                  <label><span>Ambang hari alpha</span><input type="number" min={0} value={form.alpha_threshold} onChange={(event) => setNumber("alpha_threshold", event.target.value)} /></label>
                  <label><span>Ambang sesi terlambat</span><input type="number" min={0} value={form.late_threshold} onChange={(event) => setNumber("late_threshold", event.target.value)} /></label>
                  <label><span>Ambang indikasi bolos</span><input type="number" min={0} value={form.truancy_threshold} onChange={(event) => setNumber("truancy_threshold", event.target.value)} /></label>
                </div>
                <div className="assessment-summary">
                  <span>Total bobot aktif: <strong>{normalized.total}%</strong></span>
                  <span>Versi aktif: <strong>{schemes.data?.active?.version ?? "belum ada"}</strong></span>
                  {schemes.data?.active && <span>Rapor final tidak dihitung ulang.</span>}
                </div>
                {impact && (
                  <div className="assessment-impact" role="status">
                    <strong>Dampak pada rapor</strong>
                    <span>{impact.draft_card_count} rapor DRAFT · {impact.final_card_count} rapor FINAL tidak diubah</span>
                    <span>{impact.subjects_changed} nilai mapel berubah · {impact.subjects_incomplete} belum lengkap</span>
                    {impact.warnings.map((warning) => <small key={warning}>{warning}</small>)}
                  </div>
                )}
                <div className="assessment-actions">
                  <button
                    type="button"
                    className="button-with-icon"
                    onClick={() => previewScheme.mutate()}
                    disabled={!schemeReady || previewScheme.isPending || saveScheme.isPending}
                  >
                    {previewScheme.isPending ? "Memeriksa..." : "Pratinjau dampak"}
                  </button>
                  <button type="submit" className="button-with-icon" disabled={!schemeReady || saveScheme.isPending}>
                    <Save size={16} aria-hidden="true" /> Simpan sebagai versi baru
                  </button>
                </div>
              </form>
            </>
          )}
        </section>
      </div>
      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </AdminLayout>
  );
}
