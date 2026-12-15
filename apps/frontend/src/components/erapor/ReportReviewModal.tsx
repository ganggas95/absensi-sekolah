import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import ModalDialog from "../ModalDialog";
import { api } from "../../services/api";
import type { Semester } from "../../types";

type ReportReviewModalProps = {
  open: boolean;
  onClose: () => void;
  studentId: string;
  studentName: string;
  nisn: string | null;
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
  studentId,
  studentName,
  nisn,
  academicYearId,
  semester,
}: ReportReviewModalProps) {
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!open) {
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
      .get(`/erapor/cards/${studentId}/pdf`, {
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
  }, [academicYearId, attempt, open, semester, studentId]);

  const filename = `rapor-${nisn || studentId}-${semester.toLowerCase()}.pdf`;

  return (
    <ModalDialog open={open} title="Review Rapor" onClose={onClose} wide>
      <div className="report-review">
        <div className="report-review-meta">
          <strong>{studentName}</strong>
          <span>{nisn ? `NISN ${nisn}` : "NISN belum diisi"}</span>
        </div>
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
      </div>
    </ModalDialog>
  );
}
