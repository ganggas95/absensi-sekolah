import { RefObject, useCallback, useEffect, useState } from "react";
import {
  FACE_GUIDANCE,
  GUIDANCE_PREFERENCE_KEY,
  type GuidanceState,
  type GuidanceTone,
} from "../lib/face-guidance/constants";
import {
  detectFaces,
  loadFaceDetector,
  nextDetectorTimestamp,
} from "../lib/face-guidance/detector";
import { sampleVideoFrame } from "../lib/face-guidance/frameSampler";
import { computeImageStats } from "../lib/face-guidance/imageStats";
import {
  computeFaceMetrics,
  evaluateGuidance,
  guidanceTone,
  type GuidanceMetrics,
} from "../lib/face-guidance/metrics";
import {
  getGuidanceStub,
  isGuidanceStubEnabled,
  stubMessage,
  subscribeGuidanceStub,
  type GuidanceStubValue,
} from "../lib/face-guidance/stub";

export type GuidanceStatus = "loading" | "active" | "unavailable" | "off";

export type GuidanceResult = {
  status: GuidanceStatus;
  state: GuidanceState | null;
  message: string;
  tone: GuidanceTone | null;
  canCapture: boolean;
  showOverride: boolean;
  metrics: GuidanceMetrics | null;
};

type Options = {
  videoRef: RefObject<HTMLVideoElement>;
  active: boolean;
  paused?: boolean;
  enabled?: boolean;
};

const INITIAL: GuidanceResult = {
  status: "loading",
  state: null,
  message: "Menyiapkan pendeteksi wajah...",
  tone: null,
  canCapture: false,
  showOverride: false,
  metrics: null,
};

function stubResult(value: GuidanceStubValue): GuidanceResult {
  if (value === "loading") return INITIAL;
  if (value === "unavailable") {
    return {
      status: "unavailable",
      state: null,
      message: stubMessage(value),
      tone: null,
      canCapture: true,
      showOverride: false,
      metrics: null,
    };
  }
  if (value === "off") {
    return {
      status: "off",
      state: null,
      message: "",
      tone: null,
      canCapture: true,
      showOverride: false,
      metrics: null,
    };
  }
  return {
    status: "active",
    state: value,
    message: stubMessage(value),
    tone: guidanceTone(value),
    canCapture: value === "ready",
    showOverride: false,
    metrics: null,
  };
}

/** Realtime framing/quality guidance. All inference happens on the device. */
export function useFaceGuidance({
  videoRef,
  active,
  paused = false,
  enabled = true,
}: Options): GuidanceResult {
  const [result, setResult] = useState<GuidanceResult>(INITIAL);

  useEffect(() => {
    if (!active || !enabled) {
      setResult(
        enabled
          ? INITIAL
          : {
              ...INITIAL,
              status: "off",
              message: "",
              canCapture: true,
            },
      );
      return;
    }

    if (isGuidanceStubEnabled()) {
      const apply = (value: GuidanceStubValue) => setResult(stubResult(value));
      apply(getGuidanceStub());
      return subscribeGuidanceStub(apply);
    }

    if (paused) return;

    let cancelled = false;
    let timer: number | undefined;
    let overrideTimer: number | undefined;
    let currentState: GuidanceState | null = null;
    let pendingState: GuidanceState | null = null;
    let pendingSince = 0;
    let readySince = 0;

    const setUnavailable = () => {
      if (cancelled) return;
      setResult({
        status: "unavailable",
        state: null,
        message:
          "Panduan otomatis tidak tersedia. Posisikan wajah di bingkai lalu ambil foto.",
        tone: null,
        canCapture: true,
        showOverride: false,
        metrics: null,
      });
    };

    const applyEvaluation = (
      state: GuidanceState,
      message: string,
      metrics: GuidanceMetrics,
    ) => {
      setResult((previous) => ({
        ...previous,
        status: "active",
        state,
        message,
        tone: guidanceTone(state),
        canCapture: state === "ready",
        metrics,
      }));
    };

    // Offer a manual escape hatch after 6 s, even while the detector is still
    // loading, so a slow/failed model never traps the teacher.
    overrideTimer = window.setTimeout(() => {
      if (cancelled) return;
      setResult((previous) => ({ ...previous, showOverride: true }));
    }, FACE_GUIDANCE.overrideAfterMs);

    const start = async () => {
      setResult(INITIAL);
      const detector = await Promise.race([
        loadFaceDetector(),
        new Promise<null>((resolve) => {
          timer = window.setTimeout(
            () => resolve(null),
            FACE_GUIDANCE.detectorLoadTimeoutMs,
          );
        }),
      ]);
      if (timer) window.clearTimeout(timer);
      if (cancelled) return;
      if (!detector) {
        setUnavailable();
        return;
      }

      const tick = () => {
        if (cancelled) return;
        const video = videoRef.current;
        if (!video || video.readyState < 2 || document.hidden) {
          timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.fps);
          return;
        }
        try {
          const timestamp = nextDetectorTimestamp();
          const frame = sampleVideoFrame(video);
          if (!frame) {
            timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.fps);
            return;
          }
          const detections = detectFaces(detector, frame, timestamp);
          const primary = [...detections].sort(
            (left, right) => right.score - left.score,
          )[0];
          const stats = computeImageStats(frame, primary?.bbox);
          const metrics = computeFaceMetrics(
            detections,
            { width: frame.width, height: frame.height },
            stats,
          );
          const evaluation = evaluateGuidance(metrics);
          const now = performance.now();

          if (evaluation.state === "ready") {
            readySince = readySince || now;
            if (
              currentState !== "ready" &&
              now - readySince >= FACE_GUIDANCE.readyStableMs
            ) {
              currentState = "ready";
              pendingState = null;
              applyEvaluation("ready", evaluation.message, metrics);
            }
          } else {
            readySince = 0;
            if (pendingState !== evaluation.state) {
              pendingState = evaluation.state;
              pendingSince = now;
            }
            if (
              currentState !== evaluation.state &&
              (currentState === null ||
                now - pendingSince >= FACE_GUIDANCE.stateChangeMs)
            ) {
              currentState = evaluation.state;
              applyEvaluation(
                evaluation.state,
                evaluation.message,
                metrics,
              );
            }
          }
        } catch (frameError) {
          console.warn("Face guidance frame failed", frameError);
        }
        timer = window.setTimeout(tick, 1000 / FACE_GUIDANCE.fps);
      };

      tick();
    };

    start();

    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
      if (overrideTimer) window.clearTimeout(overrideTimer);
    };
  }, [active, enabled, paused, videoRef]);

  return result;
}

/** Persisted camera guidance preference (default on). */
export function useGuidancePreference(): {
  enabled: boolean;
  setEnabled: (value: boolean) => void;
} {
  const [enabled, setEnabledState] = useState(true);

  useEffect(() => {
    try {
      setEnabledState(localStorage.getItem(GUIDANCE_PREFERENCE_KEY) !== "0");
    } catch {
      // localStorage can be unavailable in privacy modes; keep the default.
    }
  }, []);

  const setEnabled = useCallback((value: boolean) => {
    setEnabledState(value);
    try {
      localStorage.setItem(GUIDANCE_PREFERENCE_KEY, value ? "1" : "0");
    } catch {
      // Ignore storage failures; the in-memory preference still applies.
    }
  }, []);

  return { enabled, setEnabled };
}
