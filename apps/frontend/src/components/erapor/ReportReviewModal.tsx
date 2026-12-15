import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Download } from "lucide-react";
import ModalDialog from "../ModalDialog";
import { api } from "../../services/api";
import type { Semester } from "../../types";

export type ReportReviewTarget = {
  studentId: string;
  studentName: string;
  nisn: string | null;
};

type ReportReviewModalProps = {
  open: boolean;
  onClose: () => void;
  targets: ReportReviewTarget[];
  initialIndex?: number;
  academicYearId: string;
  semester: Semester;
};

function reviewErrorMessage(error: unknown) {
  const status = (error as { response?: { status?: number } })?.response?.status;
  if (status === 404) return "Rapor siswa belum dibuat.";
  if (status === 403) return "Anda tidak memiliki akses ke rapor siswa ini.";
  return "Pratinjau rapor gagal dimuat. Periksa koneksi lalu coba lagi.";
}

export default function ReportReviewModal({
  open,
  onClose,
  targets,
  initialIndex = 0,
  academicYearId,
  semester,
}: ReportReviewModalProps) {
  const [index, setIndex] = useState(initialIndex);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const targetCount = targets.length;

  useEffect(() => {
    if (!open || !targetCount) return;
    setIndex(Math.min(Math.max(initialIndex, 0), targetCount - 1));
    setAttempt(0);
    setPdfUrl(null);
    setLoading(false);
    setError(null);
  }, [initialIndex, open, targetCount]);

  const activeIndex = Math.min(index, Math.max(targetCount - 1, 0));
  const activeTarget = targets[activeIndex] ?? null;
  const activeStudentId = activeTarget?.studentId ?? null;

  useEffect(() => {
    if (!open || !activeStudentId) {
      setPdfUrl(null);
      setLoading(false);
      setError(null);
      return;
    }
    const controller = new AbortController();
    let objectUrl: string | null = null;
    let cancelled = false;
    setPdfUrl(null);
    setLoading(true);
    setError(null);
    api
      .get(`/erapor/cards/${activeStudentId}/pdf`, {
        params: { academic_year_id: academicYearId, semester },
        responseType: "blob",
        signal: controller.signal,
      })
      .then((response) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(response.data);
        setPdfUrl(objectUrl);
        setLoading(false);
      })
      .catch((requestError) => {
        if (cancelled) return;
        setLoading(false);
        setError(reviewErrorMessage(requestError));
      });
    return () => {
      cancelled = true;
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [academicYearId, activeStudentId, attempt, open, semester]);

  function move(delta: number) {
    const next = Math.min(Math.max(activeIndex + delta, 0), targetCount - 1);
    if (next === activeIndex) return;
    setIndex(next);
    setAttempt(0);
    setPdfUrl(null);
    setLoading(true);
    setError(null);
  }

  const studentName = activeTarget?.studentName || "Rapor Siswa";
  const filename = activeTarget
    ? `rapor-${activeTarget.nisn || activeTarget.studentId}-${semester.toLowerCase()}.pdf`
    : "";

  return (
    <ModalDialog open={open} title="Review Rapor" onClose={onClose} wide>
      <div className="report-review">
        {activeTarget ? (
          <>
            <div className="report-review-meta">
              <strong>{studentName}</strong>
              <span>
                {activeTarget.nisn
                  ? `NISN ${activeTarget.nisn}`
                  : "NISN belum diisi"}
              </span>
            </div>
            {targetCount > 1 && (
              <div className="report-review-nav">
                <button
                  type="button"
                  aria-label="Rapor sebelumnya"
                  disabled={activeIndex === 0}
                  onClick={() => move(-1)}
                >
                  <ChevronLeft size={16} aria-hidden="true" />
                  Sebelumnya
                </button>
                <p className="report-review-position" aria-live="polite">
                  Rapor {activeIndex + 1} dari {targetCount}
                </p>
                <button
                  type="button"
                  aria-label="Rapor berikutnya"
                  disabled={activeIndex === targetCount - 1}
                  onClick={() => move(1)}
                >
                  Berikutnya
                  <ChevronRight size={16} aria-hidden="true" />
                </button>
              </div>
            )}
            <div className="report-review-stage">
              {loading && (
                <p className="muted" role="status">
                  Memuat pratinjau rapor...
                </p>
              )}
              {error && !loading && (
                <div className="report-review-error" role="alert">
                  <p>{error}</p>
                  <button
                    type="button"
                    className="report-review-retry"
                    onClick={() => setAttempt((current) => current + 1)}
                  >
                    Coba lagi
                  </button>
                </div>
              )}
              {pdfUrl && !loading && !error && (
                <iframe
                  className="report-review-frame"
                  src={pdfUrl}
                  title={`Pratinjau rapor ${studentName}`}
                />
              )}
            </div>
            <div className="report-review-actions">
              {pdfUrl && !loading && !error && (
                <a
                  className="button-with-icon report-review-download"
                  href={pdfUrl}
                  download={filename}
                >
                  <Download size={16} aria-hidden="true" />
                  Unduh PDF
                </a>
              )}
              <button
                type="button"
                className="report-review-close"
                onClick={onClose}
              >
                Tutup
              </button>
            </div>
          </>
        ) : (
          <p className="muted">Belum ada rapor untuk direview.</p>
        )}
      </div>
    </ModalDialog>
  );
}
