import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/router";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  LoaderCircle,
  ScanFace,
  Square,
  Trash2,
} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import Toast, { ToastVariant } from "../../components/Toast";
import { useAttendanceFaceScan } from "../../hooks/useAttendanceFaceScan";
import { useCameraStream } from "../../hooks/useCameraStream";
import { api } from "../../services/api";
import { recordFacesBulk } from "../../services/faces";
import type {
  AttendanceSession,
  BulkFaceItem,
  Rombel,
  ScheduleEvent,
} from "../../types";

type DetectedStudent = {
  id: string;
  full_name: string;
  nisn?: string | null;
  rombel_name?: string | null;
  similarity: number;
  already_recorded: boolean;
  last_seen: number;
};

function apiMessage(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })
    ?.response?.data?.detail;
  return detail ? String(detail) : fallback;
}

function faceTone(face: BulkFaceItem): string {
  if (face.status === "MATCHED") return "face-attendance-box--match";
  if (face.status === "AMBIGUOUS" || face.status === "DUPLICATE") {
    return "face-attendance-box--warning";
  }
  return "face-attendance-box--danger";
}

function faceLabel(face: BulkFaceItem): string {
  if (face.student) return face.student.full_name;
  if (face.status === "AMBIGUOUS") return "Ambigu";
  if (face.status === "LOW_QUALITY") return "Kualitas kurang";
  return "Tidak dikenal";
}

export default function AttendanceFacePage() {
  const router = useRouter();
  const sessionId = useMemo(() => {
    const raw = router.query.session_id;
    return Array.isArray(raw) ? raw[0] : raw;
  }, [router.query.session_id]);
  const [modalOpen, setModalOpen] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [detected, setDetected] = useState<Map<string, DetectedStudent>>(new Map());
  const [toast, setToast] = useState<{
    title: string;
    message: string;
    variant: ToastVariant;
  } | null>(null);

  const sessions = useQuery<AttendanceSession[]>({
    queryKey: ["face-attendance-sessions"],
    queryFn: async () => (await api.get("/attendance/daily/sessions")).data,
    enabled: Boolean(sessionId),
  });
  const schedules = useQuery<ScheduleEvent[]>({
    queryKey: ["face-attendance-schedules"],
    queryFn: async () => (await api.get("/attendance/daily/schedules")).data,
  });
  const rombels = useQuery<Rombel[]>({
    queryKey: ["face-attendance-rombels"],
    queryFn: async () => (await api.get("/management/rombels")).data,
  });

  const session = sessions.data?.find((item) => item.id === sessionId);
  const schedule = schedules.data?.find((item) => item.id === session?.schedule_event_id);
  const rombelIds = schedule?.rombel_ids?.length
    ? schedule.rombel_ids
    : schedule
      ? [schedule.rombel_id]
      : [];
  const rombelNames = rombelIds
    .map((id) => rombels.data?.find((rombel) => rombel.id === id)?.name)
    .filter((name): name is string => Boolean(name));
  const title = `Absensi Wajah ${schedule?.title || "Mapel"}${
    rombelNames.length ? ` - ${rombelNames.join(", ")}` : ""
  }`;
  const sessionOpen = Boolean(session?.is_open);

  const camera = useCameraStream(cameraActive && sessionOpen, {
    width: 1920,
    height: 1440,
  });
  const scan = useAttendanceFaceScan({
    videoRef: camera.videoRef,
    active: cameraActive && sessionOpen,
    sessionId,
  });

  useEffect(() => {
    const faces = scan.frame?.faces;
    if (!faces?.length) return;
    setDetected((previous) => {
      const next = new Map(previous);
      let changed = false;
      for (const face of faces) {
        if (
          face.status !== "MATCHED" ||
          !face.student ||
          typeof face.similarity !== "number"
        ) {
          continue;
        }
        const current = next.get(face.student.id);
        if (!current) {
          next.set(face.student.id, {
            id: face.student.id,
            full_name: face.student.full_name,
            nisn: face.student.nisn,
            rombel_name: face.student.rombel_name,
            similarity: face.similarity,
            already_recorded: face.already_recorded,
            last_seen: Date.now(),
          });
          changed = true;
        } else if (
          face.similarity > current.similarity ||
          face.already_recorded !== current.already_recorded
        ) {
          next.set(face.student.id, {
            ...current,
            similarity: Math.max(current.similarity, face.similarity),
            already_recorded: current.already_recorded || face.already_recorded,
            last_seen: Date.now(),
          });
          changed = true;
        }
      }
      return changed ? next : previous;
    });
  }, [scan.frame]);

  const pending = Array.from(detected.values()).filter(
    (student) => !student.already_recorded,
  );
  const already = Array.from(detected.values()).filter(
    (student) => student.already_recorded,
  );

  const submit = useMutation({
    mutationFn: () =>
      recordFacesBulk(
        sessionId!,
        pending.map((student) => ({
          student_id: student.id,
          similarity: student.similarity,
        })),
      ),
    onSuccess: (data) => {
      setModalOpen(false);
      setToast({
        title: data.recorded_count ? "Absensi wajah tersimpan" : "Tidak ada perubahan",
        message: data.message,
        variant: data.recorded_count ? "success" : "warning",
      });
      router.push("/attendance");
    },
    onError: (error) => {
      setToast({
        title: "Absensi wajah gagal",
        message: apiMessage(error, "Gagal menyimpan absensi. Coba lagi."),
        variant: "error",
      });
    },
  });

  const removeStudent = (id: string) => {
    setDetected((previous) => {
      if (!previous.has(id)) return previous;
      const next = new Map(previous);
      next.delete(id);
      return next;
    });
  };

  const width = scan.frame?.width ?? 0;
  const height = scan.frame?.height ?? 0;

  if (!router.isReady || sessions.isLoading || schedules.isLoading) {
    return (
      <AdminLayout title="Absensi Wajah">
        <p className="muted">Memuat sesi absensi...</p>
      </AdminLayout>
    );
  }

  if (!sessionId || !session) {
    return (
      <AdminLayout title="Absensi Wajah">
        <div className="panel face-attendance-empty">
          <AlertCircle size={26} aria-hidden="true" />
          <p>Sesi absensi tidak ditemukan atau belum dibuka.</p>
          <Link className="button-with-icon" href="/attendance">
            <ArrowLeft size={16} aria-hidden="true" /> Kembali ke absensi
          </Link>
        </div>
      </AdminLayout>
    );
  }

  return (
    <AdminLayout title="Absensi Wajah">
      <div className="face-attendance-page">
        <header className="face-attendance-header">
          <div>
            <p className="eyebrow">ABSENSI WAJAH</p>
            <h2>{title}</h2>
            <p className="muted">
              Arahkan kamera ke seluruh wajah siswa. Jika tidak muat dalam satu
              frame, geser kamera perlahan; siswa yang sudah terdeteksi tetap
              tersimpan di daftar.
            </p>
          </div>
          <Link className="button-with-icon" href="/attendance">
            <ArrowLeft size={16} aria-hidden="true" /> Kembali
          </Link>
        </header>

        <section className="face-attendance-session">
          <div>
            <span className="eyebrow">SESI AKTIF</span>
            <strong>{schedule?.title || "Jadwal KBM"}</strong>
            <span>
              {schedule?.title || "Mapel"} • {rombelNames.join(", ") || "Rombel"}
            </span>
          </div>
          <div>
            <span>Jadwal</span>
            <strong>
              {schedule?.start_time?.slice(0, 5)}–{schedule?.end_time?.slice(0, 5)}
            </strong>
            <span>{session.session_date}</span>
          </div>
          <div>
            <span>Status</span>
            <strong className={sessionOpen ? "success" : "error"}>
              {sessionOpen ? "Aktif" : "Ditutup"}
            </strong>
            <span>
              {!cameraActive
                ? "Kamera belum aktif"
                : scan.status === "running"
                  ? `${scan.fps} FPS • ${scan.latencyMs ?? 0} ms`
                  : scan.status === "error"
                    ? "Pemindaian terhenti"
                    : "Menyiapkan kamera"}
            </span>
          </div>
        </section>

        {!sessionOpen && (
          <p className="scanner-error" role="alert">
            Sesi absensi sudah ditutup. Buka sesi baru untuk memakai absensi wajah.
          </p>
        )}

        <div className="face-attendance-grid">
          <section className="face-attendance-camera">
            <div
              className="face-attendance-video-wrap"
              style={{ aspectRatio: camera.aspectRatio }}
            >
              <video ref={camera.videoRef} autoPlay muted playsInline />
              {width > 0 &&
                height > 0 &&
                scan.frame?.faces.map((face) => {
                  if (!face.bbox) return null;
                  const [x1, y1, x2, y2] = face.bbox;
                  return (
                    <div
                      key={`scan-face-${face.index}`}
                      className={`face-attendance-box ${faceTone(face)}`}
                      style={{
                        left: `${(x1 / width) * 100}%`,
                        top: `${(y1 / height) * 100}%`,
                        width: `${((x2 - x1) / width) * 100}%`,
                        height: `${((y2 - y1) / height) * 100}%`,
                      }}
                    >
                      <span>{faceLabel(face)}</span>
                    </div>
                  );
                })}
              {scan.status === "running" && (
                <div className="face-attendance-live-badge">
                  <span className="face-test-live-dot" />
                  Memindai wajah • {scan.fps} FPS
                </div>
              )}
              {!cameraActive && !camera.error && sessionOpen && (
                <div className="face-attendance-camera-activate">
                  <ScanFace size={34} aria-hidden="true" />
                  <p>Kamera belum aktif.</p>
                  <button
                    type="button"
                    className="button-with-icon"
                    onClick={() => setCameraActive(true)}
                  >
                    <Camera size={17} aria-hidden="true" /> Aktifkan kamera
                  </button>
                </div>
              )}
              {camera.error && (
                <div className="face-attendance-camera-error">{camera.error}</div>
              )}
            </div>
            <p className="muted face-attendance-note">
              <ScanFace size={14} aria-hidden="true" /> Wajah yang cocok otomatis
              ditandai Hadir di daftar kanan.
            </p>
          </section>

          <aside className="face-attendance-list">
            <header>
              <div>
                <p className="eyebrow">TERDETEKSI</p>
                <h3>{pending.length} siswa siap dicatat</h3>
              </div>
              <span className="face-attendance-count">{detected.size}</span>
            </header>
            {!detected.size ? (
              <div className="face-attendance-empty-list">
                <Camera size={26} aria-hidden="true" />
                <p>Belum ada siswa terdeteksi. Arahkan kamera ke wajah siswa.</p>
              </div>
            ) : (
              <div className="face-attendance-students">
                {[...pending, ...already].map((student) => (
                  <div className="face-attendance-student" key={student.id}>
                    <div>
                      <strong>{student.full_name}</strong>
                      <span>
                        {student.nisn || "-"} • {student.rombel_name || "Rombel"}
                      </span>
                    </div>
                    <span
                      className={`face-attendance-status ${
                        student.already_recorded
                          ? "face-attendance-status--muted"
                          : ""
                      }`}
                    >
                      {student.already_recorded ? "Sudah tercatat" : "Hadir"}
                    </span>
                    {!student.already_recorded && (
                      <button
                        type="button"
                        className="icon-button"
                        aria-label={`Hapus ${student.full_name} dari daftar`}
                        onClick={() => removeStudent(student.id)}
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
            {already.length > 0 && (
              <p className="muted face-attendance-note">
                {already.length} siswa sudah tercatat dan tidak dikirim ulang.
              </p>
            )}
            <button
              type="button"
              className="button-with-icon face-attendance-submit"
              disabled={!pending.length || submit.isPending}
              onClick={() => setModalOpen(true)}
            >
              {submit.isPending ? (
                <LoaderCircle className="loading-icon" size={18} />
              ) : (
                <CheckCircle2 size={18} />
              )}
              Submit Absensi ({pending.length})
            </button>
            <p className="muted face-attendance-note">
              <AlertCircle size={13} aria-hidden="true" /> Data belum disimpan
              sampai Submit dikonfirmasi.
            </p>
          </aside>
        </div>
      </div>

      <ModalDialog
        open={modalOpen}
        title="Cross-check absensi wajah"
        onClose={() => setModalOpen(false)}
      >
        <div className="face-attendance-confirm">
          <p>
            Periksa kembali <strong>{pending.length} siswa</strong> yang akan
            dicatat hadir pada sesi ini.
          </p>
          <div className="face-attendance-confirm-list">
            {pending.map((student) => (
              <div key={`confirm-${student.id}`}>
                <strong>{student.full_name}</strong>
                <span>
                  {student.nisn || "-"} • {student.rombel_name || "Rombel"}
                </span>
                <span>{Math.round(student.similarity * 100)}%</span>
              </div>
            ))}
          </div>
          {already.length > 0 && (
            <p className="muted">
              {already.length} siswa sudah tercatat dan tidak dikirim ulang.
            </p>
          )}
          <div className="face-attendance-modal-actions">
            <button
              type="button"
              className="button-with-icon"
              onClick={() => setModalOpen(false)}
              disabled={submit.isPending}
            >
              <Square size={15} aria-hidden="true" /> Tutup
            </button>
            <button
              type="button"
              className="button-with-icon"
              onClick={() => submit.mutate()}
              disabled={submit.isPending || !pending.length}
            >
              {submit.isPending ? (
                <LoaderCircle className="loading-icon" size={16} />
              ) : (
                <CheckCircle2 size={16} />
              )}
              Kirim Absensi
            </button>
          </div>
        </div>
      </ModalDialog>

      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </AdminLayout>
  );
}
