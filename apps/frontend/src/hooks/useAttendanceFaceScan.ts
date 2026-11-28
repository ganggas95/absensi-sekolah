import { RefObject, useEffect, useRef, useState } from "react";
import { captureVideoFrame } from "../lib/face-test/frameCapture";
import { scanFaceFrame } from "../services/faces";
import type { BulkFaceVerifyResponse } from "../types";

export type AttendanceScanState = {
  frame: BulkFaceVerifyResponse | null;
  status: "idle" | "running" | "error";
  fps: number;
  latencyMs: number | null;
  error: string;
};

const INITIAL: AttendanceScanState = {
  frame: null,
  status: "idle",
  fps: 0,
  latencyMs: null,
  error: "",
};

export function useAttendanceFaceScan({
  videoRef,
  active,
  sessionId,
  intervalMs = 300,
}: {
  videoRef: RefObject<HTMLVideoElement>;
  active: boolean;
  sessionId?: string;
  intervalMs?: number;
}): AttendanceScanState {
  const [state, setState] = useState<AttendanceScanState>(INITIAL);
  const timestampsRef = useRef<number[]>([]);

  useEffect(() => {
    if (!active || !sessionId) {
      timestampsRef.current = [];
      setState(INITIAL);
      return;
    }
    let cancelled = false;
    let timer: number | undefined;
    let inFlight = false;

    setState((previous) => ({ ...previous, status: "running", error: "" }));

    const schedule = (delay: number) => {
      if (!cancelled) timer = window.setTimeout(tick, delay);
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
        const frame = await scanFaceFrame(sessionId, blob);
        if (cancelled) return;
        const now = performance.now();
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
          frame,
          status: "running",
          fps,
          latencyMs: Math.round(now - started),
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
              : "Pemindaian wajah gagal. Periksa koneksi dan kamera.",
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
  }, [active, intervalMs, sessionId, videoRef]);

  return state;
}
