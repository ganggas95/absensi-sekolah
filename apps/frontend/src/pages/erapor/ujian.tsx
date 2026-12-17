import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import Toast from "../../components/Toast";
import { api } from "../../services/api";
import type {
  AcademicTerm,
  ERaporContext,
  ExamComponent,
  ExamGradeMatrix,
  ExamGradeStudent,
  SubjectOption,
} from "../../types";

type ToastState = { title: string; message: string; variant: "success" | "error" };
type RowDraft = { knowledge: string; skills: string };

function asDraft(row: ExamGradeStudent): RowDraft {
  return {
    knowledge: row.knowledge_score === null ? "" : String(row.knowledge_score),
    skills: row.skills_score === null ? "" : String(row.skills_score),
  };
}

function valueOrNull(value: string): number | null | "invalid" {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed.replace(",", "."));
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > 100) return "invalid";
  return parsed;
}

function errorMessage(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item: any) => item?.msg || String(item)).join(", ");
  return fallback;
}

export default function ExamGradeInputPage() {
  const queryClient = useQueryClient();
  const [termId, setTermId] = useState("");
  const [rombelId, setRombelId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [component, setComponent] = useState<ExamComponent>("MID_SEMESTER");
  const [drafts, setDrafts] = useState<Record<string, RowDraft>>({});
  const [dirtyIds, setDirtyIds] = useState<string[]>([]);
  const [toast, setToast] = useState<ToastState | null>(null);
  const loadedContext = useRef<string | null>(null);
  const dirtyRef = useRef<string[]>([]);

  const terms = useQuery<AcademicTerm[]>({
    queryKey: ["erapor", "terms"],
    queryFn: async () => (await api.get("/erapor/terms")).data,
  });
  const context = useQuery<ERaporContext>({
    queryKey: ["erapor", "context"],
    queryFn: async () => (await api.get("/erapor/context")).data,
  });

  useEffect(() => {
    if (termId || !terms.data?.length) return;
    setTermId(terms.data[0].id);
  }, [termId, terms.data]);

  const selectedTerm = terms.data?.find((term) => term.id === termId);
  const rombels = useMemo(
    () =>
      (context.data?.rombels || []).filter(
        (rombel) => rombel.academic_year_id === selectedTerm?.academic_year_id,
      ),
    [context.data?.rombels, selectedTerm?.academic_year_id],
  );

  useEffect(() => {
    if (!selectedTerm) return;
    if (rombels.some((rombel) => rombel.id === rombelId)) return;
    setRombelId(rombels[0]?.id || "");
    setSubjectId("");
  }, [rombels, rombelId, selectedTerm]);

  const subjects = useQuery<SubjectOption[]>({
    queryKey: ["erapor", "subjects", selectedTerm?.academic_year_id, rombelId],
    queryFn: async () =>
      (
        await api.get("/erapor/subjects", {
          params: {
            academic_year_id: selectedTerm!.academic_year_id,
            rombel_id: rombelId,
          },
        })
      ).data,
    enabled: Boolean(selectedTerm?.academic_year_id && rombelId),
  });

  useEffect(() => {
    if (!subjects.data?.length) {
      if (subjectId) setSubjectId("");
      return;
    }
    if (subjects.data.some((subject) => subject.id === subjectId)) return;
    setSubjectId(subjects.data[0].id);
  }, [subjectId, subjects.data]);

  const matrix = useQuery<ExamGradeMatrix>({
    queryKey: ["erapor", "exam-grades", termId, rombelId, subjectId, component],
    queryFn: async () =>
      (
        await api.get("/erapor/exam-grades", {
          params: {
            term_id: termId,
            rombel_id: rombelId,
            subject_id: subjectId,
            component,
          },
        })
      ).data,
    enabled: Boolean(termId && rombelId && subjectId),
  });

  useEffect(() => {
    if (!matrix.data) return;
    const dataKey = [
      matrix.data.term_id,
      matrix.data.rombel_id,
      matrix.data.subject_id,
      matrix.data.component,
    ].join("|");
    const sameContext = loadedContext.current === dataKey;
    setDrafts((current) =>
      Object.fromEntries(
        matrix.data.students.map((student) => {
          const preserve =
            sameContext &&
            dirtyRef.current.includes(student.student_id) &&
            current[student.student_id];
          return [
            student.student_id,
            preserve ? current[student.student_id] : asDraft(student),
          ];
        }),
      ),
    );
    if (!sameContext) {
      loadedContext.current = dataKey;
      dirtyRef.current = [];
      setDirtyIds([]);
    }
  }, [matrix.data]);

  function markDirty(studentId: string) {
    if (dirtyRef.current.includes(studentId)) return;
    dirtyRef.current = [...dirtyRef.current, studentId];
    setDirtyIds(dirtyRef.current);
  }

  function clearDirty() {
    dirtyRef.current = [];
    setDirtyIds([]);
  }

  function confirmDiscard() {
    if (dirtyIds.length === 0) return true;
    return window.confirm(
      "Nilai yang belum disimpan akan hilang jika berpindah periode, kelas, mapel, atau tab. Lanjutkan?",
    );
  }

  function changeContext(apply: () => void) {
    if (!confirmDiscard()) return;
    clearDirty();
    apply();
  }

  useEffect(() => {
    if (dirtyIds.length === 0) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirtyIds.length]);

  const invalidRow = useMemo(() => {
    if (!matrix.data) return null;
    return matrix.data.students.find((student) => {
      const row = drafts[student.student_id];
      if (!row) return false;
      return valueOrNull(row.knowledge) === "invalid" || valueOrNull(row.skills) === "invalid";
    });
  }, [drafts, matrix.data]);

  const save = useMutation({
    mutationFn: async () => {
      if (!matrix.data) return null;
      const entries = matrix.data.students
        .filter(
          (student) =>
            !student.grade_locked && dirtyIds.includes(student.student_id),
        )
        .map((student) => {
          const row = drafts[student.student_id] || { knowledge: "", skills: "" };
          return {
            student_id: student.student_id,
            knowledge_score: valueOrNull(row.knowledge),
            skills_score: valueOrNull(row.skills),
          };
        });
      return (
        await api.put("/erapor/exam-grades", { entries }, {
          params: {
            term_id: termId,
            rombel_id: rombelId,
            subject_id: subjectId,
            component,
          },
        })
      ).data as { students: ExamGradeStudent[] };
    },
    onSuccess: (result) => {
      if (result) {
        setDrafts(
          Object.fromEntries(
            result.students.map((student) => [student.student_id, asDraft(student)]),
          ),
        );
      }
      clearDirty();
      queryClient.invalidateQueries({ queryKey: ["erapor", "exam-grades"] });
      queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({ title: "Nilai ujian tersimpan", message: component === "MID_SEMESTER" ? "Nilai Mid Semester tersimpan." : "Nilai Ujian Semester tersimpan.", variant: "success" });
    },
    onError: (error) => setToast({ title: "Nilai ujian gagal disimpan", message: errorMessage(error, "Periksa kembali input."), variant: "error" }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!matrix.data || invalidRow || save.isPending) return;
    save.mutate();
  }

  const editableRows = matrix.data?.students.filter((student) => !student.grade_locked) || [];
  return (
    <AdminLayout
      title="Nilai Ujian"
      description="Input nilai Mid Semester dan Ujian Semester per kelas dan mapel. Nilai Mid Semester tidak dicetak."
    >
      <div className="erapor-page">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">KOMPONEN NILAI</p>
              <h3>Pilih periode dan mapel</h3>
            </div>
          </div>
          {!terms.isLoading && !terms.data?.length && (
            <p className="error">Belum ada periode semester. Admin perlu mengisi tanggal semester di menu Komposisi Nilai.</p>
          )}
          <div className="exam-toolbar">
            <label>
              <span>Periode</span>
              <select
                value={termId}
                onChange={(event) => {
                  const next = event.target.value;
                  if (next === termId) return;
                  changeContext(() => {
                    setTermId(next);
                    setRombelId("");
                    setSubjectId("");
                  });
                }}
              >
                {(terms.data || []).map((term) => (
                  <option key={term.id} value={term.id}>
                    {term.academic_year_name} · {term.semester === "GANJIL" ? "Ganjil" : "Genap"}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Rombel</span>
              <select
                value={rombelId}
                onChange={(event) => {
                  const next = event.target.value;
                  if (next === rombelId) return;
                  changeContext(() => {
                    setRombelId(next);
                    setSubjectId("");
                  });
                }}
                disabled={!selectedTerm || rombels.length === 0}
              >
                {rombels.map((rombel) => <option key={rombel.id} value={rombel.id}>{rombel.name}</option>)}
              </select>
            </label>
            <label>
              <span>Mata pelajaran</span>
              <select
                value={subjectId}
                onChange={(event) => {
                  const next = event.target.value;
                  if (next === subjectId) return;
                  changeContext(() => setSubjectId(next));
                }}
                disabled={!subjects.data?.length}
              >
                {(subjects.data || []).map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}
              </select>
            </label>
            <div className="exam-component-switch" role="tablist" aria-label="Jenis nilai ujian">
              <button
                type="button"
                role="tab"
                aria-selected={component === "MID_SEMESTER"}
                className={component === "MID_SEMESTER" ? "session-tab session-tab-active" : "session-tab"}
                onClick={() => {
                  if (component === "MID_SEMESTER") return;
                  changeContext(() => setComponent("MID_SEMESTER"));
                }}
              >
                Mid Semester
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={component === "SEMESTER"}
                className={component === "SEMESTER" ? "session-tab session-tab-active" : "session-tab"}
                onClick={() => {
                  if (component === "SEMESTER") return;
                  changeContext(() => setComponent("SEMESTER"));
                }}
              >
                Ujian Semester
              </button>
            </div>
          </div>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">{component === "MID_SEMESTER" ? "NILAI MID SEMESTER" : "NILAI UJIAN SEMESTER"}</p>
              <h3>{matrix.data?.subject_name || "Nilai Ujian"}</h3>
            </div>
            {matrix.data && <span className="muted">{matrix.data.students.length} siswa · {editableRows.length} dapat diubah</span>}
          </div>
          <p className="muted">
            Isi nilai Pengetahuan dan/atau Keterampilan. Kosong berarti belum dinilai.
            {component === "MID_SEMESTER" ? " Nilai Mid Semester tidak memiliki dokumen cetak." : ""}
          </p>
          {matrix.isLoading && <p>Memuat...</p>}
          {matrix.isError && <p className="error">Nilai gagal dimuat. Periksa hak akses dan pilihan kelas/mapel.</p>}
          {matrix.data && matrix.data.students.length === 0 && (
            <p className="muted">Belum ada siswa aktif di rombel ini.</p>
          )}
          {matrix.data && matrix.data.students.length > 0 && (
            <form onSubmit={submit}>
              <div className="erapor-table-wrap">
                <table className="erapor-grade-table">
                  <thead>
                    <tr><th>Siswa</th><th>Pengetahuan</th><th>Keterampilan</th></tr>
                  </thead>
                  <tbody>
                    {matrix.data.students.map((student) => {
                      const row = drafts[student.student_id] || { knowledge: "", skills: "" };
                      const disabled = student.grade_locked;
                      return (
                        <tr key={student.student_id}>
                          <td data-label="Siswa">
                            <strong>{student.full_name}</strong>
                            <small className="muted">{student.nisn || "NISN belum diisi"}{student.grade_locked ? " · rapor final" : ""}</small>
                          </td>
                          <td data-label="Pengetahuan">
                            <input
                              type="number"
                              inputMode="decimal"
                              min={0}
                              max={100}
                              step="0.01"
                              value={row.knowledge}
                              disabled={disabled || save.isPending}
                              aria-label={`Pengetahuan ${student.full_name}`}
                              onChange={(event) => {
                                markDirty(student.student_id);
                                setDrafts((current) => ({ ...current, [student.student_id]: { ...row, knowledge: event.target.value } }));
                              }}
                              placeholder="—"
                            />
                          </td>
                          <td data-label="Keterampilan">
                            <input
                              type="number"
                              inputMode="decimal"
                              min={0}
                              max={100}
                              step="0.01"
                              value={row.skills}
                              disabled={disabled || save.isPending}
                              aria-label={`Keterampilan ${student.full_name}`}
                              onChange={(event) => {
                                markDirty(student.student_id);
                                setDrafts((current) => ({ ...current, [student.student_id]: { ...row, skills: event.target.value } }));
                              }}
                              placeholder="—"
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {invalidRow && <p className="error">Nilai harus berupa angka 0–100. Periksa baris {invalidRow.full_name}.</p>}
              <div className="assessment-actions">
                <button
                  type="submit"
                  className="button-with-icon"
                  disabled={
                    dirtyIds.length === 0 ||
                    save.isPending ||
                    editableRows.length === 0 ||
                    Boolean(invalidRow)
                  }
                >
                  <Save size={16} aria-hidden="true" /> {save.isPending ? "Menyimpan..." : "Simpan nilai ujian"}
                </button>
                {dirtyIds.length > 0 && (
                  <span className="muted">Perubahan belum disimpan.</span>
                )}
              </div>
            </form>
          )}
        </section>
      </div>
      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </AdminLayout>
  );
}
