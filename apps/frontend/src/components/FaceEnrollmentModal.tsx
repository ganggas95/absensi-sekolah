import { ChangeEvent, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Camera,
  ImagePlus,
  LoaderCircle,
  ScanFace,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import FaceGuidanceStatus from "./FaceGuidanceStatus";
import ModalDialog from "./ModalDialog";
import { useCameraStream } from "../hooks/useCameraStream";
import { validateFacePhoto } from "../lib/face-guidance/photoValidation";
import { useFaceGuidance, useGuidancePreference } from "../hooks/useFaceGuidance";
import {
  deleteStudentFace,
  enrollFaceFromProfilePhoto,
  enrollStudentFaces,
  listStudentFaces,
  purgeStudentFaces,
} from "../services/faces";
import type { FaceEnrollResponse, FaceTemplateList } from "../types";

type Props = {
  open: boolean;
  studentId: string | null;
  studentName?: string | null;
  onClose: () => void;
  onChanged?: () => void;
};

type PendingPhoto = {
  key: string;
  file: File;
  previewUrl: string;
};

const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const SOURCE_LABELS: Record<string, string> = {
  ADMIN_UPLOAD: "Unggahan admin",
  PHOTO_IMPORT: "Foto profil",
};

function apiMessage(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })
    ?.response?.data?.detail;
  return detail ? String(detail) : fallback;
}

export default function FaceEnrollmentModal({
  open,
  studentId,
  studentName,
  onClose,
  onChanged,
}: Props) {
  const queryClient = useQueryClient();
  const pendingRef = useRef<PendingPhoto[]>([]);
  const [pending, setPending] = useState<PendingPhoto[]>([]);
  const [results, setResults] = useState<FaceEnrollResponse | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [validating, setValidating] = useState(false);
  const camera = useCameraStream(open);
  const preference = useGuidancePreference();

  const templates = useQuery<FaceTemplateList>({
    queryKey: ["student-faces", studentId],
    queryFn: () => listStudentFaces(studentId!),
    enabled: open && Boolean(studentId),
  });

  useEffect(() => {
    pendingRef.current = pending;
  }, [pending]);

  useEffect(
    () => () => {
      pendingRef.current.forEach((photo) =>
        URL.revokeObjectURL(photo.previewUrl),
      );
    },
    [],
  );

  useEffect(() => {
    if (!open) {
      setResults(null);
      setMessage("");
      setError("");
      setPending((current) => {
        current.forEach((photo) => URL.revokeObjectURL(photo.previewUrl));
        return [];
      });
    }
  }, [open]);

  const refresh = async () => {
    await queryClient.invalidateQueries({
      queryKey: ["student-faces", studentId],
    });
    onChanged?.();
  };

  const clearPending = () => {
    setPending((current) => {
      current.forEach((photo) => URL.revokeObjectURL(photo.previewUrl));
      return [];
    });
  };

  const enroll = useMutation({
    mutationFn: (files: File[]) => enrollStudentFaces(studentId!, files),
    onSuccess: async (data) => {
      setResults(data);
      setError("");
      const failed = data.results.filter((result) => !result.stored).length;
      const warned = data.results.filter(
        (result) => result.stored && result.message,
      ).length;
      const summary =
        failed > 0
          ? `${data.enrolled_count} foto tersimpan, ${failed} foto dilewati.`
          : `${data.enrolled_count} foto wajah tersimpan.`;
      setMessage(
        warned > 0
          ? `${summary} ${warned} foto dinilai kurang tajam; tambahkan foto yang lebih jelas untuk hasil terbaik.`
          : summary,
      );
      clearPending();
      await refresh();
    },
    onError: (mutationError) => {
      const status = (mutationError as { response?: { status?: number } })
        ?.response?.status;
      if (status === 422) clearPending();
      setError(apiMessage(mutationError, "Pendaftaran wajah gagal."));
    },
  });

  const fromPhoto = useMutation({
    mutationFn: () => enrollFaceFromProfilePhoto(studentId!),
    onSuccess: async (data) => {
      setResults(data);
      setError("");
      setMessage("Template wajah dibuat dari foto profil siswa.");
      await refresh();
    },
    onError: (mutationError) =>
      setError(apiMessage(mutationError, "Foto profil gagal diproses.")),
  });

  const remove = useMutation({
    mutationFn: (faceId: string) => deleteStudentFace(studentId!, faceId),
    onSuccess: async () => {
      setMessage("Template wajah dihapus.");
      setError("");
      await refresh();
    },
    onError: (mutationError) =>
      setError(apiMessage(mutationError, "Template wajah gagal dihapus.")),
  });

  const purge = useMutation({
    mutationFn: () => purgeStudentFaces(studentId!),
    onSuccess: async () => {
      setResults(null);
      setMessage("Semua template wajah siswa dihapus.");
      setError("");
      await refresh();
    },
    onError: (mutationError) =>
      setError(apiMessage(mutationError, "Template wajah gagal dihapus.")),
  });

  const count = templates.data?.count ?? 0;
  const maxTemplates = templates.data?.max_templates ?? 5;
  const remaining = Math.max(0, maxTemplates - count - pending.length);
  const busy =
    enroll.isPending ||
    fromPhoto.isPending ||
    purge.isPending ||
    templates.isLoading ||
    validating;

  const guidance = useFaceGuidance({
    videoRef: camera.videoRef,
    active: open,
    paused:
      enroll.isPending || fromPhoto.isPending || purge.isPending || validating,
    enabled: preference.enabled,
  });
  const guidanceLocked =
    guidance.status === "loading" ||
    (guidance.status === "active" && !guidance.canCapture);
  const frameClass = `face-camera-frame${
    guidance.status === "active" && guidance.tone
      ? ` face-camera-frame--${guidance.tone}`
      : ""
  }`;

  const addFiles = (files: File[]) => {
    if (!files.length) return;
    const images = files.filter((file) => ALLOWED_TYPES.includes(file.type));
    if (images.length < files.length) {
      setError("Pilih file JPEG, PNG, atau WebP.");
    }
    if (remaining <= 0) {
      setError(
        "Batas maksimum template tercapai. Hapus salah satu template atau foto yang belum disimpan.",
      );
      return;
    }
    const accepted = images.slice(0, remaining);
    const added = accepted.map((file) => ({
      key: `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }));
    setPending((current) => [...current, ...added]);
  };

  const capturePhoto = async () => {
    if (remaining <= 0) {
      setError(
        "Batas maksimum template tercapai. Hapus salah satu template atau foto yang belum disimpan.",
      );
      return;
    }
    setError("");
    setValidating(true);
    try {
      const blob = await camera.capture();
      if (!blob) return;
      if (preference.enabled) {
        const validation = await validateFacePhoto(blob);
        if (!validation.ok) {
          setError(`Foto belum lolos panduan: ${validation.message}`);
          return;
        }
      }
      addFiles([
        new File([blob], `kamera-${Date.now()}.jpg`, { type: "image/jpeg" }),
      ]);
    } finally {
      setValidating(false);
    }
  };

  const onFiles = async (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    event.currentTarget.value = "";
    if (!files.length) return;
    setError("");
    setValidating(true);
    try {
      const accepted: File[] = [];
      const rejected: string[] = [];
      for (const file of files) {
        if (!ALLOWED_TYPES.includes(file.type)) {
          rejected.push(`${file.name}: format harus JPEG, PNG, atau WebP.`);
          continue;
        }
        if (!preference.enabled) {
          accepted.push(file);
          continue;
        }
        const validation = await validateFacePhoto(file);
        if (validation.ok) {
          accepted.push(file);
        } else {
          rejected.push(`${file.name}: ${validation.message}`);
        }
      }
      if (accepted.length) addFiles(accepted);
      if (rejected.length) {
        setError(
          rejected.slice(0, 2).join(" ") +
            (rejected.length > 2 ? ` (+${rejected.length - 2} lainnya)` : ""),
        );
      }
    } finally {
      setValidating(false);
    }
  };

  const removePending = (key: string) => {
    setPending((current) => {
      const target = current.find((photo) => photo.key === key);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return current.filter((photo) => photo.key !== key);
    });
  };

  const save = () => {
    if (!pending.length) return;
    setError("");
    enroll.mutate(pending.map((photo) => photo.file));
  };

  return (
    <ModalDialog
      open={open}
      title="Data wajah siswa"
      onClose={() => {
        if (!busy) onClose();
      }}
    >
      <div className="face-modal">
        <p className="face-student-name">{studentName || "Siswa"}</p>
        <p className="muted">
          Rekam 1–5 foto wajah langsung dari kamera. Posisikan satu wajah di dalam
          bingkai, menghadap kamera, tidak blur, dan cukup terang. Template wajah:
          <strong> {count}</strong> dari {maxTemplates}. Foto asli tidak disimpan,
          hanya template biometriknya.
        </p>

        {message && (
          <p className="success" role="status">
            {message}
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {templates.isError && (
          <p className="error" role="alert">
            Data wajah gagal dimuat.
          </p>
        )}

        <div className="face-camera-panel">
          <div className="face-camera-preview">
            <video
              ref={camera.videoRef}
              autoPlay
              muted
              playsInline
            />
            <div className={frameClass} aria-hidden="true">
              <ScanFace size={26} />
            </div>
            {!camera.ready && !camera.error && (
              <div className="face-camera-state">
                <LoaderCircle className="loading-icon" size={18} />
                Menyiapkan kamera...
              </div>
            )}
          </div>
          {camera.error && (
            <p className="scanner-error" role="alert">
              {camera.error}
            </p>
          )}
          {!camera.error && (
            <FaceGuidanceStatus
              status={guidance.status}
              state={guidance.state}
              message={guidance.message}
              enabled={preference.enabled}
              onToggle={preference.setEnabled}
            />
          )}
          <div className="face-capture-actions">
            <button
              type="button"
              className="button-with-icon min-h-11"
              disabled={
                !camera.ready || busy || remaining === 0 || guidanceLocked
              }
              onClick={capturePhoto}
            >
              <Camera size={18} aria-hidden="true" />
              {validating ? "Memeriksa foto..." : "Ambil foto"}
            </button>
            <label className="face-file-button min-h-11">
              <ImagePlus size={18} aria-hidden="true" />
              Pilih foto
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                multiple
                hidden
                disabled={busy}
                onChange={onFiles}
              />
            </label>
          </div>
          {guidance.status !== "off" &&
            guidance.status !== "unavailable" &&
            !guidance.canCapture &&
            guidance.showOverride && (
              <button
                type="button"
                className="face-override-button"
                disabled={!camera.ready || busy || remaining === 0}
                onClick={capturePhoto}
              >
                Tetap ambil foto
              </button>
            )}
        </div>

        {pending.length > 0 && (
          <div className="face-pending">
            <div className="face-pending-heading">
              <strong>Foto siap disimpan ({pending.length})</strong>
              <button type="button" onClick={clearPending} disabled={busy}>
                Hapus semua
              </button>
            </div>
            <ul className="face-pending-grid" aria-label="Foto wajah yang belum disimpan">
              {pending.map((photo) => (
                <li key={photo.key}>
                  <img src={photo.previewUrl} alt={photo.file.name} />
                  <button
                    type="button"
                    aria-label={`Hapus foto ${photo.file.name}`}
                    disabled={busy}
                    onClick={() => removePending(photo.key)}
                  >
                    <X size={14} />
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="button-with-icon min-h-11"
              disabled={busy}
              onClick={save}
            >
              {enroll.isPending ? (
                <LoaderCircle className="loading-icon" size={16} />
              ) : (
                <ShieldCheck size={16} aria-hidden="true" />
              )}
              Simpan foto ({pending.length})
            </button>
          </div>
        )}

        <div className="face-actions">
          <button
            type="button"
            className="button-with-icon min-h-11"
            disabled={busy || remaining === 0}
            onClick={() => fromPhoto.mutate()}
          >
            {fromPhoto.isPending ? (
              <LoaderCircle className="loading-icon" size={16} />
            ) : (
              <Camera size={16} aria-hidden="true" />
            )}
            Dari foto profil
          </button>
          {count > 0 && (
            <button
              type="button"
              className="button-with-icon min-h-11 face-danger-button"
              disabled={busy}
              onClick={() => {
                if (window.confirm("Hapus semua template wajah siswa ini?")) {
                  purge.mutate();
                }
              }}
            >
              <Trash2 size={16} aria-hidden="true" />
              Hapus semua template
            </button>
          )}
        </div>
        {remaining === 0 && pending.length === 0 && (
          <p className="muted">
            Batas maksimum template tercapai. Hapus salah satu template untuk
            merekam foto baru.
          </p>
        )}

        {results && results.results.length > 0 && (
          <ul className="face-result-list" aria-label="Hasil pendaftaran wajah">
            {results.results.map((result, index) => (
              <li
                key={`${result.filename}-${index}`}
                className={result.stored ? "face-result-ok" : "face-result-skip"}
              >
                <span>{result.filename}</span>
                <span>
                  {result.stored ? "Tersimpan" : result.message || "Dilewati"}
                </span>
              </li>
            ))}
          </ul>
        )}

        <div className="face-template-list">
          <h3>Template terdaftar</h3>
          {templates.isLoading ? (
            <p className="muted">Memuat template...</p>
          ) : count === 0 ? (
            <p className="muted">Belum ada template wajah untuk siswa ini.</p>
          ) : (
            <ul>
              {templates.data?.items.map((template) => (
                <li key={template.id} className="face-template-item">
                  <span className="face-template-icon" aria-hidden="true">
                    <ShieldCheck size={18} />
                  </span>
                  <span className="face-template-copy">
                    <strong>
                      {SOURCE_LABELS[template.source] || template.source}
                    </strong>
                    <span className="muted">
                      {new Date(template.created_at).toLocaleString("id-ID", {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}
                      {template.created_by_name
                        ? ` • ${template.created_by_name}`
                        : ""}
                    </span>
                  </span>
                  <button
                    type="button"
                    className="icon-button min-h-11 min-w-11"
                    aria-label={`Hapus template ${template.id}`}
                    disabled={remove.isPending}
                    onClick={() => {
                      if (window.confirm("Hapus template wajah ini?")) {
                        remove.mutate(template.id);
                      }
                    }}
                  >
                    <Trash2 size={16} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </ModalDialog>
  );
}
