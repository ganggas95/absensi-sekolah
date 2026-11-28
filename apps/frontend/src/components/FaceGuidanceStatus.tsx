import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  ScanFace,
} from "lucide-react";
import type { GuidanceState } from "../lib/face-guidance/constants";
import type { GuidanceStatus } from "../hooks/useFaceGuidance";

type Props = {
  status: GuidanceStatus;
  state: GuidanceState | null;
  message: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
};

export default function FaceGuidanceStatus({
  status,
  state,
  message,
  enabled,
  onToggle,
}: Props) {
  const tone = status === "active" ? state : null;
  const icon =
    tone === "ready" ? (
      <CheckCircle2 size={16} aria-hidden="true" />
    ) : status === "loading" ? (
      <LoaderCircle className="loading-icon" size={16} aria-hidden="true" />
    ) : status === "unavailable" ? (
      <AlertCircle size={16} aria-hidden="true" />
    ) : (
      <ScanFace size={16} aria-hidden="true" />
    );
  const toneClass =
    tone === "ready"
      ? "face-guidance-ready"
      : tone === "no_face" || tone === "multiple_faces"
        ? "face-guidance-danger"
        : tone
          ? "face-guidance-warning"
          : status === "unavailable"
            ? "face-guidance-warning"
            : "face-guidance-loading";

  return (
    <div className="face-guidance">
      {enabled && message && (
        <p className={`face-guidance-message ${toneClass}`} role="status" aria-live="polite">
          {icon}
          <span>{message}</span>
        </p>
      )}
      <label className="face-guidance-toggle">
        <input
          type="checkbox"
          checked={enabled}
          onChange={(event) => onToggle(event.target.checked)}
        />
        Panduan kamera
      </label>
    </div>
  );
}
