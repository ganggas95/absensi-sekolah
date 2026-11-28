import { FACE_GUIDANCE } from "./constants";
import {
  detectFaces,
  loadFaceDetector,
  nextDetectorTimestamp,
} from "./detector";
import { computeImageStats } from "./imageStats";
import { computeFaceMetrics, evaluateGuidance } from "./metrics";
import { isGuidanceStubEnabled } from "./stub";

export type PhotoValidation = { ok: boolean; message?: string };

let canvas: HTMLCanvasElement | null = null;
let context: CanvasRenderingContext2D | null = null;

function ensureCanvas(): CanvasRenderingContext2D | null {
  if (typeof document === "undefined") return null;
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.width = FACE_GUIDANCE.detectSize;
    canvas.height = FACE_GUIDANCE.detectSize;
    context = canvas.getContext("2d");
  }
  return context;
}

async function loadImage(
  blob: Blob,
): Promise<HTMLImageElement | ImageBitmap> {
  if (typeof createImageBitmap === "function") {
    try {
      return await createImageBitmap(blob);
    } catch {
      // Fall through to an HTMLImageElement for older browsers/formats.
    }
  }
  const url = URL.createObjectURL(blob);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  } finally {
    URL.revokeObjectURL(url);
  }
}

/**
 * Re-run the face/quality checks on the photo that will actually be uploaded.
 * Guidance on the live video is not enough: a picked gallery image or a blank
 * canvas capture must be rejected before it reaches the server.
 */
export async function validateFacePhoto(blob: Blob): Promise<PhotoValidation> {
  if (isGuidanceStubEnabled()) return { ok: true };
  const detector = await loadFaceDetector();
  if (!detector) return { ok: true }; // Degraded mode: let the server decide.

  let image: HTMLImageElement | ImageBitmap;
  try {
    image = await loadImage(blob);
  } catch {
    return { ok: false, message: "Foto tidak dapat dibaca. Coba ambil ulang." };
  }

  const width =
    "naturalWidth" in image ? image.naturalWidth : image.width;
  const height =
    "naturalHeight" in image ? image.naturalHeight : image.height;
  const ctx = ensureCanvas();
  if (!width || !height || !ctx || !canvas) {
    return { ok: false, message: "Foto tidak dapat dibaca. Coba ambil ulang." };
  }

  const edge = Math.min(width, height);
  ctx.drawImage(
    image,
    (width - edge) / 2,
    (height - edge) / 2,
    edge,
    edge,
    0,
    0,
    FACE_GUIDANCE.detectSize,
    FACE_GUIDANCE.detectSize,
  );
  if (typeof ImageBitmap !== "undefined" && image instanceof ImageBitmap) {
    image.close();
  }

  const detections = detectFaces(
    detector,
    canvas,
    nextDetectorTimestamp(),
  );
  const primary = [...detections].sort(
    (left, right) => right.score - left.score,
  )[0];
  const stats = computeImageStats(canvas, primary?.bbox);
  const metrics = computeFaceMetrics(
    detections,
    { width: canvas.width, height: canvas.height },
    stats,
  );
  const evaluation = evaluateGuidance(metrics);
  return evaluation.ready
    ? { ok: true }
    : { ok: false, message: evaluation.message };
}
