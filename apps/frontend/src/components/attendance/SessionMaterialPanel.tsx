import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { api } from "../../services/api";
import type { AttendanceSession } from "../../types";

function errorMessage(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : "Materi gagal disimpan. Silakan coba lagi.";
}

export default function SessionMaterialPanel({
  session,
}: {
  session: AttendanceSession;
}) {
  const queryClient = useQueryClient();
  const [material, setMaterial] = useState(session.material || "");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setMaterial(session.material || "");
    setDirty(false);
    setMessage("");
    setError("");
  }, [session.id]);

  useEffect(() => {
    if (!dirty) setMaterial(session.material || "");
  }, [session.material, dirty]);

  const save = useMutation({
    mutationFn: async () =>
      (
        await api.put(`/attendance/daily/sessions/${session.id}/material`, {
          material: material.trim() ? material.trim() : null,
        })
      ).data as AttendanceSession,
    onSuccess: (updated) => {
      setDirty(false);
      setMaterial(updated.material || "");
      setMessage("Materi tersimpan.");
      setError("");
      queryClient.setQueryData(
        ["attendance-session", updated.schedule_event_id],
        (current: AttendanceSession[] | undefined) => {
          if (!current) return [updated];
          return current.map((item) => (item.id === updated.id ? updated : item));
        },
      );
      queryClient.invalidateQueries({ queryKey: ["attendance-session"] });
    },
    onError: (err) => {
      setMessage("");
      setError(errorMessage(err));
    },
  });

  const readOnly = !session.is_open;

  useEffect(() => {
    if (!dirty) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);

  return (
    <div className="panel session-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">CATATAN PEMBELAJARAN</p>
          <h3>Pembahasan / Materi</h3>
        </div>
      </div>
      <p className="muted">
        Catat pokok bahasan atau pembahasan yang disampaikan pada pertemuan ini.
        {readOnly ? " Sesi sudah ditutup sehingga catatan hanya dapat dibaca." : ""}
      </p>
      <label className="session-field">
        <span>Materi atau pembahasan</span>
        <textarea
          rows={7}
          maxLength={5000}
          value={material}
          onChange={(event) => {
            setDirty(true);
            setMessage("");
            setMaterial(event.target.value);
          }}
          disabled={readOnly || save.isPending}
          placeholder="Contoh: Persamaan linear satu variabel — latihan soal cerita"
        />
      </label>
      {!readOnly && (
        <div className="session-panel-actions">
          <button
            type="button"
            className="button-with-icon"
            onClick={() => save.mutate()}
            disabled={save.isPending || !dirty}
          >
            <Save size={16} aria-hidden="true" />
            {save.isPending ? "Menyimpan..." : "Simpan materi"}
          </button>
          {dirty && <span className="muted">Perubahan belum disimpan.</span>}
          {session.material_updated_at && (
            <span className="muted">
              Terakhir diubah {session.material_updated_by_name || "pengguna"}
              {" · "}
              {new Date(session.material_updated_at).toLocaleString("id-ID", {
                dateStyle: "medium",
                timeStyle: "short",
              })}
            </span>
          )}
        </div>
      )}
      {message && <p className="inline-message" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
