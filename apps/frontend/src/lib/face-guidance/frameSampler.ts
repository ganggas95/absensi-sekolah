import { FACE_GUIDANCE } from "./constants";

let canvas: HTMLCanvasElement | null = null;
let context: CanvasRenderingContext2D | null = null;

/**
 * Copy the center square of the video into a small reusable canvas. Running
 * detection on 320x320 keeps the per-frame cost low on phones while matching
 * the 1:1 preview (object-fit: cover).
 */
export function sampleVideoFrame(
  video: HTMLVideoElement,
): HTMLCanvasElement | null {
  const width = video.videoWidth;
  const height = video.videoHeight;
  if (!width || !height || typeof document === "undefined") return null;
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.width = FACE_GUIDANCE.detectSize;
    canvas.height = FACE_GUIDANCE.detectSize;
    context = canvas.getContext("2d");
  }
  if (!context) return null;
  const edge = Math.min(width, height);
  context.drawImage(
    video,
    (width - edge) / 2,
    (height - edge) / 2,
    edge,
    edge,
    0,
    0,
    FACE_GUIDANCE.detectSize,
    FACE_GUIDANCE.detectSize,
  );
  return canvas;
}

let bulkCanvas: HTMLCanvasElement | null = null;
let bulkContext: CanvasRenderingContext2D | null = null;

/**
 * Sample the full camera frame (not the 1:1 center crop) for group detection.
 * The detector needs the whole frame so students at the edges are not cut.
 */
export function sampleBulkVideoFrame(
  video: HTMLVideoElement,
): HTMLCanvasElement | null {
  const width = video.videoWidth;
  const height = video.videoHeight;
  if (!width || !height || typeof document === "undefined") return null;
  const scale = Math.min(
    1,
    FACE_GUIDANCE.bulkDetectSize / Math.max(width, height),
  );
  const targetWidth = Math.max(1, Math.round(width * scale));
  const targetHeight = Math.max(1, Math.round(height * scale));
  if (!bulkCanvas) {
    bulkCanvas = document.createElement("canvas");
    bulkContext = bulkCanvas.getContext("2d");
  }
  if (!bulkContext || !bulkCanvas) return null;
  bulkCanvas.width = targetWidth;
  bulkCanvas.height = targetHeight;
  bulkContext.drawImage(video, 0, 0, targetWidth, targetHeight);
  return bulkCanvas;
}
