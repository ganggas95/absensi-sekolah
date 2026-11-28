import { ChangeEvent, FormEvent, useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  ImagePlus,
  LoaderCircle,
  Play,
  RotateCcw,
  ScanFace,
  ShieldCheck,
  Square,
  Users,
} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import { useCameraStream } from "../../hooks/useCameraStream";
import { useRealtimeFaceTest } from "../../hooks/useRealtimeFaceTest";
import { testFaceRecognition } from "../../services/faces";
import { api } from "../../services/api";
import type {
  FaceTestFace,
  FaceTestResponse,
  Rombel,
} from "../../types";

type Mode = "realtime" | "still";

function apiMessage(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })
    ?.response?.data?.detail;
  return detail ? String(detail) : fallback;
}

function statusLabel(face: FaceTestFace): string {
  if (face.status === "MATCHED") return "Cocok";
  if (face.status === "AMBIGUOUS") return "Ambigu";
  if (face.status === "LOW_QUALITY") return "Kualitas kurang";
  return "Tidak dikenal";
}

function statusClass(face: FaceTestFace): string {
  if (face.status === "MATCHED") return "face-test-status--match";
  if (face.status === "AMBIGUOUS") return "face-test-status--warning";
  return "face-test-status--danger";
}

function predictionClass(status: string): string {
  if (status === "MATCHED") return "face-test-status--match";
  if (status === "AMBIGUOUS" || status === "LOW_QUALITY") {
    return "face-test-status--warning";
  }
  return "face-test-status--danger";
}

function numberOrUndefined(value: string): number | undefined {
  if (value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function CandidateList({ face }: { face: FaceTestFace }) {
  if (!face.candidates.length) {
    return <p className="muted">Tidak ada kandidat dengan template.</p>;
  }
  return (
    <div className="face-test-candidates">
      {face.candidates.map((candidate, rank) => (
        <div className="face-test-candidate" key={candidate.student.id}>
          <span className="face-test-rank">{rank + 1}</span>
          <div>
            <strong>{candidate.student.full_name}</strong>
            <span>
              {candidate.student.nisn || "-"} •{" "}
              {candidate.student.rombel_name || "Tanpa rombel"}
            </span>
          </div>
          <span className="face-test-score">
            {Math.round(candidate.similarity * 100)}%
          </span>
        </div>
      ))}
    </div>
  );
}

export default function FaceTestingPage() {
  const [mode, setMode] = useState<Mode>("realtime");
  const [cameraActive, setCameraActive] = useState(false);
  const [rombelId, setRombelId] = useState("");
  const [threshold, setThreshold] = useState("");
  const [margin, setMargin] = useState("");
  const [error, setError] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [result, setResult] = useState<FaceTestResponse | null>(null);
  const objectUrlRef = useRef("");

  const rombels = useQuery<Rombel[]>({
    queryKey: ["face-test-rombels"],
    queryFn: async () => (await api.get("/management/rombels")).data,
  });

  const camera = useCameraStream(cameraActive, { width: 1920, height: 1440 });
  const realtimeActive = mode === "realtime" && cameraActive && !imageUrl;
  const realtime = useRealtimeFaceTest({
    videoRef: camera.videoRef,
    active: realtimeActive,
    rombelId: rombelId || undefined,
    threshold: numberOrUndefined(threshold),
    margin: numberOrUndefined(margin),
  });

  const test = useMutation({
    mutationFn: (image: Blob) =>
      testFaceRecognition(image, {
        rombelId: rombelId || undefined,
        threshold: numberOrUndefined(threshold),
        margin: numberOrUndefined(margin),
      }),
    onSuccess: (data) => {
      setResult(data);
      setError("");
    },
    onError: (mutationError) => {
      setResult(null);
      setError(
        apiMessage(
          mutationError,
          "Gagal menganalisis foto. Pastikan foto berisi wajah yang jelas.",
        ),
      );
    },
  });

  const releaseImage = () => {
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = "";
    }
    setImageUrl("");
  };

  useEffect(() => () => releaseImage(), []);

  const analyze = (blob: Blob) => {
    releaseImage();
    const url = URL.createObjectURL(blob);
    objectUrlRef.current = url;
    setImageUrl(url);
    setMode("still");
    setCameraActive(false);
    setError("");
    test.mutate(blob);
  };

  const startRealtime = () => {
    releaseImage();
    setResult(null);
    setMode("realtime");
    setError("");
    setCameraActive(true);
  };

  const stopRealtime = () => {
    setCameraActive(false);
  };

  const freezeFrame = async () => {
    const blob = await camera.captureFrame({ maxWidth: 1920, quality: 0.9 });
    if (blob) analyze(blob);
  };

  const onFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.currentTarget.value = "";
    if (file) analyze(file);
  };

  const reset = () => {
    releaseImage();
    setResult(null);
    setError("");
    setCameraActive(false);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
  };

  const imageWidth = result?.width ?? 0;
  const imageHeight = result?.height ?? 0;
  const liveWidth = realtime.frame?.width ?? 0;
  const liveHeight = realtime.frame?.height ?? 0;
  const livePrimary = realtime.prediction;

  return (
    <AdminLayout
      adminOnly
      title="Tes Pengenalan Wajah"
      description="Ruang uji admin: prediksi wajah dari kamera secara realtime. Tidak mencatat absensi."
    >
      <div className="face-test-layout">
        <section className="panel face-test-input">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">INPUT WAJAH</p>
              <h3>Realtime dari kamera</h3>
            </div>
            <span className="face-test-chip">
              <ShieldCheck size={14} aria-hidden="true" /> Tanpa simpan foto
            </span>
          </div>

          <div className="face-test-mode" role="tablist" aria-label="Mode tes wajah">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "realtime"}
              className={mode === "realtime" ? "face-test-mode-active" : ""}
              onClick={() => {
                setMode("realtime");
                setResult(null);
              }}
            >
              <Camera size={15} aria-hidden="true" /> Realtime kamera
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "still"}
              className={mode === "still" ? "face-test-mode-active" : ""}
              onClick={() => {
                setMode("still");
                setCameraActive(false);
                reset();
              }}
            >
              <ImagePlus size={15} aria-hidden="true" /> Analisis foto
            </button>
          </div>

          <form className="face-test-controls" onSubmit={submit}>
            <label>
              Cakupan siswa
              <select
                value={rombelId}
                onChange={(event) => setRombelId(event.target.value)}
                disabled={test.isPending}
              >
                <option value="">Semua siswa aktif</option>
                {rombels.data?.map((rombel) => (
                  <option key={rombel.id} value={rombel.id}>
                    {rombel.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Threshold (opsional)
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                placeholder="default server"
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
                disabled={test.isPending}
              />
            </label>
            <label>
              Margin (opsional)
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                placeholder="default server"
                value={margin}
                onChange={(event) => setMargin(event.target.value)}
                disabled={test.isPending}
              />
            </label>
          </form>

          <div className="face-test-preview" style={{ aspectRatio: camera.aspectRatio }}>
            {imageUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={imageUrl} alt="Foto yang dianalisis" />
            ) : cameraActive && mode === "realtime" ? (
              <video ref={camera.videoRef} autoPlay muted playsInline />
            ) : (
              <div className="face-test-placeholder">
                <ScanFace size={42} aria-hidden="true" />
                <strong>Kamera belum aktif</strong>
                <span>
                  Tekan “Mulai realtime” untuk memprediksi wajah secara langsung.
                </span>
              </div>
            )}

            {imageUrl &&
              result?.faces.map((face) => {
                if (!face.bbox || !imageWidth || !imageHeight) return null;
                const [x1, y1, x2, y2] = face.bbox;
                return (
                  <div
                    key={`box-${face.index}`}
                    className={`face-test-box ${statusClass(face)}`}
                    style={{
                      left: `${(x1 / imageWidth) * 100}%`,
                      top: `${(y1 / imageHeight) * 100}%`,
                      width: `${((x2 - x1) / imageWidth) * 100}%`,
                      height: `${((y2 - y1) / imageHeight) * 100}%`,
                    }}
                  >
                    <span>{face.index + 1}</span>
                  </div>
                );
              })}

            {!imageUrl &&
              realtimeActive &&
              realtime.frame?.faces.map((face) => {
                if (!face.bbox || !liveWidth || !liveHeight) return null;
                const [x1, y1, x2, y2] = face.bbox;
                return (
                  <div
                    key={`live-box-${face.index}`}
                    className={`face-test-box ${statusClass(face)}`}
                    style={{
                      left: `${(x1 / liveWidth) * 100}%`,
                      top: `${(y1 / liveHeight) * 100}%`,
                      width: `${((x2 - x1) / liveWidth) * 100}%`,
                      height: `${((y2 - y1) / liveHeight) * 100}%`,
                    }}
                  >
                    <span>{face.index + 1}</span>
                  </div>
                );
              })}

            {!imageUrl && realtimeActive && livePrimary && (
              <div
                className="face-test-live-label"
                data-tone={predictionClass(livePrimary.status)}
              >
                <strong>{livePrimary.label}</strong>
                <span>
                  {livePrimary.similarity !== null
                    ? `${Math.round(livePrimary.similarity * 100)}%`
                    : livePrimary.status}
                </span>
              </div>
            )}

            {(test.isPending || realtimeActive) && (
              <div className="face-test-live-status">
                {test.isPending ? (
                  <>
                    <LoaderCircle className="loading-icon" size={14} /> Menganalisis
                    foto...
                  </>
                ) : (
                  <>
                    <span className="face-test-live-dot" />
                    {realtime.fps > 0 ? `${realtime.fps} FPS` : "Mengukur FPS"}
                    {realtime.latencyMs !== null
                      ? ` • ${realtime.latencyMs} ms`
                      : ""}
                  </>
                )}
              </div>
            )}
          </div>

          {camera.error && (
            <p className="scanner-error" role="alert">
              {camera.error}
            </p>
          )}
          {realtime.error && realtimeActive && (
            <p className="scanner-error" role="alert">
              {realtime.error}
            </p>
          )}
          {error && (
            <p className="scanner-error" role="alert">
              {error}
            </p>
          )}

          <div className="face-test-actions">
            {mode === "realtime" && !cameraActive && (
              <button
                type="button"
                className="button-with-icon min-h-11"
                onClick={startRealtime}
              >
                <Play size={18} aria-hidden="true" /> Mulai realtime
              </button>
            )}
            {mode === "realtime" && cameraActive && (
              <button
                type="button"
                className="button-with-icon min-h-11"
                onClick={stopRealtime}
              >
                <Square size={16} aria-hidden="true" /> Hentikan
              </button>
            )}
            {mode === "realtime" && cameraActive && (
              <button
                type="button"
                className="button-with-icon min-h-11"
                onClick={freezeFrame}
                disabled={!camera.ready || test.isPending}
              >
                <Camera size={18} aria-hidden="true" /> Bekukan & analisis
              </button>
            )}
            <label className="face-file-button min-h-11">
              <ImagePlus size={18} aria-hidden="true" /> Pilih foto
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                hidden
                disabled={test.isPending}
                onChange={onFile}
              />
            </label>
            {(imageUrl || result) && (
              <button
                type="button"
                className="button-with-icon min-h-11"
                onClick={reset}
                disabled={test.isPending}
              >
                <RotateCcw size={18} aria-hidden="true" /> Foto baru
              </button>
            )}
          </div>
          <p className="muted face-test-note">
            Mode uji: tidak mencatat kehadiran dan tidak menyimpan foto. Frame
            kamera dikirim satu per satu ke server untuk prediksi.
          </p>
        </section>

        <section className="panel face-test-results">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">HASIL PREDIKSI</p>
              <h3>Kandidat siswa</h3>
            </div>
          </div>

          {mode === "realtime" && realtime.frame && (
            <>
              <div className="face-test-summary">
                <div>
                  <span>Wajah</span>
                  <strong>{realtime.frame.faces.length}</strong>
                </div>
                <div>
                  <span>Cocok</span>
                  <strong>
                    {realtime.frame.faces.filter((face) => face.status === "MATCHED").length}
                  </strong>
                </div>
                <div>
                  <span>Kandidat</span>
                  <strong>{realtime.frame.faces[0]?.candidates.length ?? 0}</strong>
                </div>
                <div>
                  <span>Model</span>
                  <strong>{realtime.frame.model_name}</strong>
                </div>
                <div>
                  <span>Threshold</span>
                  <strong>{realtime.frame.threshold.toFixed(2)}</strong>
                </div>
                <div>
                  <span>Server</span>
                  <strong>{realtime.frame.processing_ms} ms</strong>
                </div>
              </div>

              <div className="face-test-list">
                {realtime.frame.faces.map((face) => (
                  <article className="face-test-card" key={`live-face-${face.index}`}>
                    <header>
                      <span className="face-test-index">Wajah {face.index + 1}</span>
                      <span className={`face-test-status ${statusClass(face)}`}>
                        {face.status === "MATCHED" ? (
                          <CheckCircle2 size={13} aria-hidden="true" />
                        ) : (
                          <AlertCircle size={13} aria-hidden="true" />
                        )}
                        {statusLabel(face)}
                      </span>
                    </header>
                    <p>{face.message}</p>
                    {typeof face.similarity === "number" && (
                      <p className="muted">
                        Skor terbaik: {Math.round(face.similarity * 100)}%
                      </p>
                    )}
                    <CandidateList face={face} />
                  </article>
                ))}
              </div>
            </>
          )}

          {mode === "realtime" && !realtime.frame && (
            <div className="face-test-empty">
              <Users size={30} aria-hidden="true" />
              <p>
                {cameraActive
                  ? "Arahkan kamera ke wajah. Prediksi muncul otomatis."
                  : "Tekan “Mulai realtime” untuk memulai prediksi."}
              </p>
            </div>
          )}

          {mode === "still" && !result && !test.isPending && (
            <div className="face-test-empty">
              <Users size={30} aria-hidden="true" />
              <p>Unggah foto untuk analisis detail.</p>
            </div>
          )}

          {mode === "still" && result && (
            <>
              <div className="face-test-summary">
                <div>
                  <span>Wajah</span>
                  <strong>{result.count}</strong>
                </div>
                <div>
                  <span>Cocok</span>
                  <strong>{result.matched_count}</strong>
                </div>
                <div>
                  <span>Kandidat</span>
                  <strong>{result.candidates_count}</strong>
                </div>
                <div>
                  <span>Model</span>
                  <strong>{result.model_name}</strong>
                </div>
                <div>
                  <span>Threshold</span>
                  <strong>{result.threshold.toFixed(2)}</strong>
                </div>
                <div>
                  <span>Margin</span>
                  <strong>{result.margin.toFixed(2)}</strong>
                </div>
              </div>
              <div className="face-test-list">
                {result.faces.map((face) => (
                  <article className="face-test-card" key={`face-${face.index}`}>
                    <header>
                      <span className="face-test-index">Wajah {face.index + 1}</span>
                      <span className={`face-test-status ${statusClass(face)}`}>
                        {face.status === "MATCHED" ? (
                          <CheckCircle2 size={13} aria-hidden="true" />
                        ) : (
                          <AlertCircle size={13} aria-hidden="true" />
                        )}
                        {statusLabel(face)}
                      </span>
                    </header>
                    <p>{face.message}</p>
                    {typeof face.similarity === "number" && (
                      <p className="muted">
                        Skor terbaik: {Math.round(face.similarity * 100)}%
                      </p>
                    )}
                    {face.quality && (
                      <div className="face-test-quality">
                        <span>det {Number(face.quality.det_score ?? 0).toFixed(3)}</span>
                        <span>
                          sharp {Number(face.quality.sharpness ?? 0).toFixed(0)}
                        </span>
                        <span>
                          bright {Number(face.quality.brightness ?? 0).toFixed(0)}
                        </span>
                        {face.quality.yaw !== undefined && (
                          <span>yaw {Number(face.quality.yaw ?? 0).toFixed(1)}°</span>
                        )}
                        {face.quality.roll !== undefined && (
                          <span>roll {Number(face.quality.roll ?? 0).toFixed(1)}°</span>
                        )}
                      </div>
                    )}
                    <CandidateList face={face} />
                  </article>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </AdminLayout>
  );
}
