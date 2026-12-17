import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { api } from "../../services/api";
import type {
  AttendanceSession,
  SessionDailyGrades,
  SessionDailyGradeStudent,
} from "../../types";

type RowDraft = { knowledge: string; skills: string };

function asDraft(student: SessionDailyGradeStudent): RowDraft {
  return {
    knowledge: student.knowledge_score === null ? "" : String(student.knowledge_score),
    skills: student.skills_score === null ? "" : String(student.skills_score),
  };
}

function valueOrNull(value: string): number | null | "invalid" {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed.replace(",", "."));
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > 100) return "invalid";
  return parsed;
}

function errorMessage(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : "Nilai harian gagal disimpan. Silakan coba lagi.";
}

export default function SessionDailyGradesPanel({
  session,
}: {
  session: AttendanceSession;
}) {
  const queryClient = useQueryClient();
  const [drafts, setDrafts] = useState<Record<string, RowDraft>>({});
  const [dirtyIds, setDirtyIds] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const loadedSession = useRef<string | null>(null);
  const dirtyRef = useRef<string[]>([]);

  const grades = useQuery<SessionDailyGrades>({
    queryKey: ["session-daily-grades", session.id],
    queryFn: async () =>
      (await api.get(`/attendance/daily/sessions/${session.id}/grades`)).data,
  });

  useEffect(() => {
    if (!grades.data) return;
    const sameSession = loadedSession.current === grades.data.session_id;
    setDrafts((current) =>
      Object.fromEntries(
        grades.data.students.map((student) => {
          const preserve =
            sameSession &&
            dirtyRef.current.includes(student.student_id) &&
            current[student.student_id];
          return [
            student.student_id,
            preserve ? current[student.student_id] : asDraft(student),
          ];
        }),
      ),
    );
    if (!sameSession) {
      loadedSession.current = grades.data.session_id;
      dirtyRef.current = [];
      setDirtyIds([]);
      setMessage("");
      setError("");
    }
  }, [grades.data, session.id]);

  function markDirty(studentId: string) {
    if (dirtyRef.current.includes(studentId)) return;
    dirtyRef.current = [...dirtyRef.current, studentId];
    setDirtyIds(dirtyRef.current);
  }

  const invalidRow = useMemo(() => {
    if (!grades.data) return null;
    return grades.data.students.find((student) => {
      const row = drafts[student.student_id];
      if (!row) return false;
      return valueOrNull(row.knowledge) === "invalid" || valueOrNull(row.skills) === "invalid";
    });
  }, [drafts, grades.data]);

  const save = useMutation({
    mutationFn: async () => {
      if (!grades.data) return null;
      const entries = grades.data.students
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
        await api.put(`/attendance/daily/sessions/${session.id}/grades`, { entries })
      ).data as { students: SessionDailyGradeStudent[] };
    },
    onSuccess: (result) => {
      if (result) {
        setDrafts(
          Object.fromEntries(
            result.students.map((student) => [student.student_id, asDraft(student)]),
          ),
        );
      }
      dirtyRef.current = [];
      setDirtyIds([]);
      setMessage("Nilai harian tersimpan.");
      setError("");
      queryClient.invalidateQueries({ queryKey: ["session-daily-grades", session.id] });
    },
    onError: (err) => {
      setMessage("");
      setError(errorMessage(err));
    },
  });

  useEffect(() => {
    if (dirtyIds.length === 0) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirtyIds.length]);

  const readOnly = !grades.data?.can_edit || !session.is_open;
  const filled = Object.values(drafts).filter(
    (row) => row.knowledge.trim() || row.skills.trim(),
  ).length;

  return (
    <div className="panel session-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">ASESMEN FORMATIF</p>
          <h3>Nilai Harian{ grades.data?.subject_name ? ` · ${grades.data.subject_name}` : "" }</h3>
        </div>
        <span className="muted">{filled} siswa terisi</span>
      </div>
      <p className="muted">
        Isi nilai Pengetahuan dan/atau Keterampilan secara opsional. Kosongkan bila
        belum dinilai; nilai 0 tetap tersimpan sebagai nol. Nilai akhir dihitung
        dari rata-rata pertemuan dalam semester.
      </p>
      {grades.isLoading && <p>Memuat nilai harian...</p>}
      {grades.isError && <p className="error">Nilai harian gagal dimuat.</p>}
      {grades.data?.students.length === 0 && (
        <p className="muted">Belum ada siswa pada sesi ini.</p>
      )}
      {grades.data && grades.data.students.length > 0 && (
        <>
          <div className="daily-grade-list">
            {grades.data.students.map((student) => {
              const row = drafts[student.student_id] || { knowledge: "", skills: "" };
              const disabled = readOnly || student.grade_locked || save.isPending;
              const rowInvalid =
                valueOrNull(row.knowledge) === "invalid" ||
                valueOrNull(row.skills) === "invalid";
              return (
                <div className="daily-grade-row" key={student.student_id}>
                  <div className="daily-grade-student">
                    <strong>{student.full_name}</strong>
                    <span>
                      {student.nisn || "NISN belum diisi"}
                      {student.grade_locked ? " · rapor final, terkunci" : ""}
                    </span>
                  </div>
                  <label>
                    <span>Pengetahuan</span>
                    <input
                      type="number"
                      inputMode="decimal"
                      min={0}
                      max={100}
                      step="0.01"
                      value={row.knowledge}
                      disabled={disabled}
                      aria-label={`Pengetahuan ${student.full_name}`}
                      className={rowInvalid ? "input-error" : ""}
                      onChange={(event) => {
                        markDirty(student.student_id);
                        setMessage("");
                        setDrafts((current) => ({
                          ...current,
                          [student.student_id]: {
                            ...row,
                            knowledge: event.target.value,
                          },
                        }));
                      }}
                      placeholder="—"
                    />
                  </label>
                  <label>
                    <span>Keterampilan</span>
                    <input
                      type="number"
                      inputMode="decimal"
                      min={0}
                      max={100}
                      step="0.01"
                      value={row.skills}
                      disabled={disabled}
                      aria-label={`Keterampilan ${student.full_name}`}
                      className={rowInvalid ? "input-error" : ""}
                      onChange={(event) => {
                        markDirty(student.student_id);
                        setMessage("");
                        setDrafts((current) => ({
                          ...current,
                          [student.student_id]: {
                            ...row,
                            skills: event.target.value,
                          },
                        }));
                      }}
                      placeholder="—"
                    />
                  </label>
                </div>
              );
            })}
          </div>
          {!readOnly && (
            <div className="session-panel-actions">
              <button
                type="button"
                className="button-with-icon"
                onClick={() => save.mutate()}
                disabled={
                  save.isPending ||
                  Boolean(invalidRow) ||
                  dirtyIds.length === 0
                }
              >
                <Save size={16} aria-hidden="true" />
                {save.isPending ? "Menyimpan..." : "Simpan nilai harian"}
              </button>
              {dirtyIds.length > 0 && (
                <span className="muted">Perubahan belum disimpan.</span>
              )}
            </div>
          )}
          {invalidRow && (
            <p className="error" role="alert">
              Nilai harus berupa angka 0–100. Periksa baris {invalidRow.full_name}.
            </p>
          )}
        </>
      )}
      {message && <p className="inline-message" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
