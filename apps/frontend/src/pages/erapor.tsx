import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Save } from "lucide-react";
import Link from "next/link";
import AdminLayout from "../components/AdminLayout";
import Toast from "../components/Toast";
import { api } from "../services/api";
import type {
  AcademicYear,
  ERaporOverview,
  ERaporProfile,
  GradeMatrix,
  ReportStatus,
  Rombel,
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
  const [kkmInput, setKkmInput] = useState("");
  const [rows, setRows] = useState<GradeRow[]>([]);
  const [toast, setToast] = useState<ToastState | null>(null);

  const years = useQuery<AcademicYear[]>({
    queryKey: ["academic-years"],
    queryFn: async () => (await api.get("/management/academic-years")).data,
  });
  const profile = useQuery<ERaporProfile>({
    queryKey: ["erapor", "profile"],
    queryFn: async () => (await api.get("/erapor/profile")).data,
  });
  const rombels = useQuery<Rombel[]>({
    queryKey: ["erapor", "rombels", academicYearId],
    queryFn: async () =>
      (
        await api.get("/management/rombels", {
          params: { academic_year_id: academicYearId, limit: 100 },
        })
      ).data,
    enabled: Boolean(academicYearId),
  });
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
    enabled: Boolean(academicYearId && rombelId),
  });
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
    enabled: Boolean(academicYearId && semester && rombelId && subjectId),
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
    enabled: Boolean(academicYearId && semester && rombelId),
  });

  useEffect(() => {
    if (academicYearId || !years.data?.length) return;
    const active = years.data.find((year) => year.is_active);
    setAcademicYearId(active?.id || years.data[0].id);
  }, [academicYearId, years.data]);

  useEffect(() => {
    if (!rombels.data?.length) {
      setRombelId("");
      return;
    }
    if (!rombels.data.some((rombel) => rombel.id === rombelId)) {
      setRombelId(rombels.data[0].id);
    }
  }, [rombels.data, rombelId]);

  useEffect(() => {
    if (!subjects.data?.length) {
      setSubjectId("");
      return;
    }
    if (!subjects.data.some((subject) => subject.id === subjectId)) {
      setSubjectId(subjects.data[0].id);
    }
  }, [subjects.data, subjectId]);

  useEffect(() => {
    if (grades.data) setRows(grades.data.students.map(toRow));
  }, [grades.data]);

  const mode = profile.data?.grading_mode || "K13";

  const selectedYear = useMemo(
    () => years.data?.find((year) => year.id === academicYearId),
    [years.data, academicYearId],
  );
  const selectedRombel = useMemo(
    () => rombels.data?.find((rombel) => rombel.id === rombelId),
    [rombels.data, rombelId],
  );
  const selectedSubject = useMemo(
    () => subjects.data?.find((subject) => subject.id === subjectId),
    [subjects.data, subjectId],
  );

  useEffect(() => {
    if (!grades.data) return;
    if (grades.data.kkm !== null && grades.data.kkm !== undefined) {
      setKkmInput(String(grades.data.kkm));
    } else if (selectedSubject?.default_kkm !== null && selectedSubject?.default_kkm !== undefined) {
      setKkmInput(String(selectedSubject.default_kkm));
    }
  }, [grades.data, selectedSubject]);

  const save = useMutation({
    mutationFn: async () => {
      const entries = rows.map((row) => ({
        student_id: row.student_id,
        ...(mode === "KKM" || mode === "MERDEKA"
          ? { final_score: numberOrNull(row.finalInput) }
          : {
              knowledge_score: numberOrNull(row.knowledge),
              skills_score: numberOrNull(row.skills),
            }),
        description: row.description.trim() || null,
      }));
      return (
        await api.put("/erapor/grades", {
          academic_year_id: academicYearId,
          semester,
          rombel_id: rombelId,
          subject_id: subjectId,
          kkm: mode === "KKM" ? numberOrNull(kkmInput) : undefined,
          entries,
        })
      ).data;
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({
        title: "Nilai disimpan",
        message: "Nilai mata pelajaran berhasil disimpan.",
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

  function updateRow(studentId: string, key: keyof GradeRow, value: string) {
    setRows((current) =>
      current.map((row) =>
        row.student_id === studentId ? { ...row, [key]: value } : row,
      ),
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!academicYearId || !rombelId || !subjectId) {
      setToast({
        title: "Pilih konteks",
        message: "Tahun ajaran, rombel, dan mata pelajaran wajib dipilih.",
        variant: "error",
      });
      return;
    }
    save.mutate();
  }

  return (
    <AdminLayout
      adminOnly
      title="Input Nilai E-Rapor"
      description="Input nilai per tahun ajaran, semester, rombel, dan mata pelajaran."
    >
      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}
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
                onChange={(event) => setAcademicYearId(event.target.value)}
              >
                {years.data?.map((year) => (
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
                onChange={(event) => setRombelId(event.target.value)}
              >
                {rombels.data?.map((rombel) => (
                  <option key={rombel.id} value={rombel.id}>
                    {rombel.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Mata pelajaran</span>
              <select
                aria-label="Mata pelajaran"
                value={subjectId}
                onChange={(event) => setSubjectId(event.target.value)}
              >
                {subjects.data?.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                    {subject.in_schedule ? "" : " (di luar jadwal)"}
                  </option>
                ))}
              </select>
            </label>
            {mode === "KKM" && (
              <label>
                <span>KKM</span>
                <input
                  aria-label="KKM mapel"
                  type="number"
                  min={0}
                  max={100}
                  step="0.01"
                  value={kkmInput}
                  onChange={(event) => setKkmInput(event.target.value)}
                />
              </label>
            )}
          </div>
          {selectedYear && selectedRombel && selectedSubject && (
            <p className="erapor-context-summary">
              {selectedYear.year_name} · {semester === "GANJIL" ? "Ganjil" : "Genap"} ·{" "}
              {selectedRombel.name} · {selectedSubject.name}
            </p>
          )}
          {overview.data && (
            <div className="erapor-progress">
              <span>{overview.data.students} siswa</span>
              <span>{overview.data.cards} rapor</span>
              <span>{overview.data.finalized} final</span>
              <span>{overview.data.draft} draft</span>
            </div>
          )}
        </section>

        <section className="panel erapor-grade-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">INPUT NILAI</p>
              <h3>{selectedSubject?.name || "Pilih mata pelajaran"}</h3>
            </div>
            <button type="submit" className="button-with-icon" disabled={save.isPending}>
              <Save size={16} aria-hidden="true" />
              {save.isPending ? "Menyimpan..." : "Simpan Nilai"}
            </button>
          </div>
          {grades.isError && (
            <p className="error" role="alert">
              Nilai gagal dimuat. Periksa konteks yang dipilih.
            </p>
          )}
          {grades.isPending && <p className="muted">Memuat nilai...</p>}
          {!grades.isPending && !grades.isError && !rows.length && (
            <p className="muted">Tidak ada siswa aktif di rombel ini.</p>
          )}
          {rows.length > 0 && (
            <div className="erapor-table-wrap">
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
                    {mode !== "KKM" && <th>Predikat</th>}
                    <th>Deskripsi</th>
                    <th>Status</th>
                    <th>Aksi</th>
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
                              onChange={(event) =>
                                updateRow(row.student_id, "skills", event.target.value)
                              }
                            />
                          </td>
                          <td data-label="Nilai Akhir">{row.finalScore ?? "-"}</td>
                        </>
                      )}
                      {mode !== "KKM" && (
                        <td data-label="Predikat">{row.predicate || "-"}</td>
                      )}
                      <td data-label="Deskripsi">
                        <input
                          aria-label={`Deskripsi ${row.full_name}`}
                          value={row.description}
                          onChange={(event) =>
                            updateRow(row.student_id, "description", event.target.value)
                          }
                          placeholder="Deskripsi capaian"
                        />
                      </td>
                      <td data-label="Status">{row.status || "BELUM ADA"}</td>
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
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </form>
    </AdminLayout>
  );
}
