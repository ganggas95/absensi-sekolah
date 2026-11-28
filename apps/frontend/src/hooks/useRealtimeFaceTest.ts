import { RefObject, useEffect, useRef, useState } from "react";
import { captureVideoFrame } from "../lib/face-test/frameCapture";
import {
  INITIAL_STABILIZER,
  stabilizePrediction,
  type ConfirmedPrediction,
} from "../lib/face-test/stabilizer";
import { testFaceFrame } from "../services/faces";
import type { FacePreviewResponse } from "../types";

export type RealtimeFaceStatus = "idle" | "running" | "paused" | "error";

export type RealtimeFaceState = {
  status: RealtimeFaceStatus;
  frame: FacePreviewResponse | null;
  prediction: ConfirmedPrediction | null;
  fps: number;
  latencyMs: number | null;
  error: string;
};

const INITIAL: RealtimeFaceState = {
  status: "idle",
  frame: null,
  prediction: null,
  fps: 0,
  latencyMs: null,
  error: "",
};

export function useRealtimeFaceTest({
  videoRef,
  active,
  paused = false,
  rombelId,
  threshold,
  margin,
  intervalMs = 250,
  stableFrames = 2,
  holdMs = 800,
}: {
  videoRef: RefObject<HTMLVideoElement>;
  active: boolean;
  paused?: boolean;
  rombelId?: string;
  threshold?: number;
  margin?: number;
  intervalMs?: number;
  stableFrames?: number;
  holdMs?: number;
}): RealtimeFaceState {
  const [state, setState] = useState<RealtimeFaceState>(INITIAL);
  const stabilizerRef = useRef(INITIAL_STABILIZER);
  const timestampsRef = useRef<number[]>([]);

  useEffect(() => {
    if (!active) {
      stabilizerRef.current = INITIAL_STABILIZER;
      timestampsRef.current = [];
      setState(INITIAL);
      return;
    }
    if (paused) {
      setState((previous) => ({ ...previous, status: "paused" }));
      return;
    }

    let cancelled = false;
    let timer: number | undefined;
    let inFlight = false;

    setState((previous) => ({
      ...previous,
      status: "running",
      error: "",
    }));

    const schedule = (delay: number) => {
      if (cancelled) return;
      timer = window.setTimeout(tick, delay);
    };

    const tick = async () => {
      if (cancelled || inFlight) return;
      const video = videoRef.current;
      if (!video || video.readyState < 2 || document.hidden) {
        schedule(intervalMs);
        return;
      }
      inFlight = true;
      const started = performance.now();
      try {
        const blob = await captureVideoFrame(video, {
          maxWidth: 640,
          quality: 0.65,
        });
        if (!blob || cancelled) return;
        const frame = await testFaceFrame(blob, {
          rombelId,
          threshold,
          margin,
        });
        if (cancelled) return;
        const now = performance.now();
        stabilizerRef.current = stabilizePrediction(
          stabilizerRef.current,
          frame,
          now,
          { stableFrames, holdMs },
        );
        const latency = Math.round(now - started);
        timestampsRef.current = [...timestampsRef.current, now].slice(-5);
        const stamps = timestampsRef.current;
        const fps =
          stamps.length > 1 && stamps[stamps.length - 1] > stamps[0]
            ? Math.round(
                ((stamps.length - 1) * 1000) /
                  (stamps[stamps.length - 1] - stamps[0]),
              )
            : 0;
        setState({
          status: "running",
          frame,
          prediction: stabilizerRef.current.confirmed,
          fps,
          latencyMs: latency,
          error: "",
        });
      } catch (error) {
        if (!cancelled) {
          const detail = (
            error as { response?: { data?: { detail?: unknown } } }
          )?.response?.data?.detail;
          setState((previous) => ({
            ...previous,
            status: "error",
            error: detail
              ? String(detail)
              : "Analisis realtime gagal. Periksa koneksi dan kamera.",
          }));
        }
      } finally {
        inFlight = false;
        if (!cancelled) schedule(intervalMs);
      }
    };

    schedule(0);
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [
    active,
    paused,
    intervalMs,
    holdMs,
    margin,
    rombelId,
    stableFrames,
    threshold,
    videoRef,
  ]);

  return state;
}
