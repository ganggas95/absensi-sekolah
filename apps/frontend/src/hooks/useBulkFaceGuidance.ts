import { RefObject, useEffect, useState } from "react";
import { FACE_GUIDANCE } from "../lib/face-guidance/constants";
import {
  detectFaces,
  loadFaceDetector,
  nextDetectorTimestamp,
} from "../lib/face-guidance/detector";
import { sampleBulkVideoFrame } from "../lib/face-guidance/frameSampler";
import { computeImageStats } from "../lib/face-guidance/imageStats";
import {
  evaluateBulkFaces,
  type BulkGuidanceResult,
} from "../lib/face-guidance/metrics";
import {
  getGuidanceStub,
  isGuidanceStubEnabled,
  stubMessage,
} from "../lib/face-guidance/stub";

export type BulkGuidanceStatus = "loading" | "active" | "unavailable" | "off";

export type BulkGuidance = BulkGuidanceResult & {
  status: BulkGuidanceStatus;
};

const INITIAL: BulkGuidance = {
  faces: [],
  canCapture: false,
  message: "Menyiapkan pendeteksi wajah...",
  tone: "warning",
  validCount: 0,
  status: "loading",
};

function stubBulk(): BulkGuidance {
  if (isGuidanceStubEnabled()) {
    const value = getGuidanceStub();
    if (value !== "ready") {
      return {
        ...INITIAL,
        status: "active",
        message: stubMessage(value),
      };
    }
    return {
      ...INITIAL,
      status: "active",
      canCapture: true,
      message: "3 wajah terdeteksi dan siap difoto.",
      tone: "ready",
      validCount: 3,
      faces: [],
    };
  }
  return INITIAL;
}

/** Multi-face framing guidance for group attendance. */
export function useBulkFaceGuidance({
  videoRef,
  active,
  paused = false,
  enabled = true,
}: {
  videoRef: RefObject<HTMLVideoElement>;
  active: boolean;
  paused?: boolean;
  enabled?: boolean;
}): BulkGuidance {
  const [result, setResult] = useState<BulkGuidance>(INITIAL);

  useEffect(() => {
    if (!active || !enabled) {
      setResult(
        enabled
          ? INITIAL
          : { ...INITIAL, status: "off", message: "", canCapture: true },
      );
      return;
    }
    if (isGuidanceStubEnabled()) {
      setResult(stubBulk());
      return;
    }
    if (paused) return;

    let cancelled = false;
    let timer: number | undefined;
    let detectorTimer: number | undefined;

    const start = async () => {
      const detector = await Promise.race([
        loadFaceDetector(),
        new Promise<null>((resolve) => {
          detectorTimer = window.setTimeout(
            () => resolve(null),
            FACE_GUIDANCE.detectorLoadTimeoutMs,
          );
        }),
      ]);
      if (detectorTimer) window.clearTimeout(detectorTimer);
      if (cancelled) return;
      if (!detector) {
        setResult({
          ...INITIAL,
          status: "unavailable",
          message:
            "Panduan otomatis tidak tersedia. Posisikan semua wajah di bingkai lalu ambil foto.",
          canCapture: true,
        });
        return;
      }

      const tick = () => {
        if (cancelled) return;
        const video = videoRef.current;
        if (!video || video.readyState < 2 || document.hidden) {
          timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.bulkFps);
          return;
        }
        try {
          const frame = sampleBulkVideoFrame(video);
          if (!frame) {
            timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.bulkFps);
            return;
          }
          const timestamp = nextDetectorTimestamp();
          const detections = detectFaces(detector, frame, timestamp);
          const evaluation = evaluateBulkFaces(
            detections,
            { width: frame.width, height: frame.height },
            (bbox) => computeImageStats(frame, bbox),
          );
          setResult({ ...evaluation, status: "active" });
        } catch (frameError) {
          console.warn("Bulk face guidance frame failed", frameError);
        }
        timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.bulkFps);
      };
      tick();
    };
    start();

    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
      if (detectorTimer) window.clearTimeout(detectorTimer);
    };
  }, [active, enabled, paused, videoRef]);

  return result;
}
