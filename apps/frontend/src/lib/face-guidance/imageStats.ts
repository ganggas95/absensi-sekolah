import { FACE_GUIDANCE } from "./constants";
import type { ImageStats } from "./metrics";

let canvas: HTMLCanvasElement | null = null;
let context: CanvasRenderingContext2D | null = null;

function ensureCanvas(): CanvasRenderingContext2D | null {
  if (typeof document === "undefined") return null;
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.width = FACE_GUIDANCE.statsSize;
    canvas.height = FACE_GUIDANCE.statsSize;
    context = canvas.getContext("2d", { willReadFrequently: true });
  }
  return context;
}

/**
 * Sample brightness and sharpness from the face area (or the center square
 * when no face is detected). Runs on a tiny 96x96 canvas so it stays cheap.
 */
export function computeImageStats(
  source: HTMLVideoElement | HTMLCanvasElement,
  bbox?: { x: number; y: number; width: number; height: number },
): ImageStats {
  const ctx = ensureCanvas();
  const width =
    source instanceof HTMLCanvasElement ? source.width : source.videoWidth;
  const height =
    source instanceof HTMLCanvasElement ? source.height : source.videoHeight;
  if (!ctx || !width || !height) return { brightness: 0, sharpness: 0 };

  const size = FACE_GUIDANCE.statsSize;
  let sourceX: number;
  let sourceY: number;
  let sourceWidth: number;
  let sourceHeight: number;
  if (bbox && bbox.width > 0 && bbox.height > 0) {
    const pad = 0.15;
    sourceX = Math.max(0, bbox.x - bbox.width * pad);
    sourceY = Math.max(0, bbox.y - bbox.height * pad);
    sourceWidth = Math.min(width - sourceX, bbox.width * (1 + pad * 2));
    sourceHeight = Math.min(height - sourceY, bbox.height * (1 + pad * 2));
  } else {
    const edge = Math.min(width, height);
    sourceX = (width - edge) / 2;
    sourceY = (height - edge) / 2;
    sourceWidth = edge;
    sourceHeight = edge;
  }
  if (sourceWidth <= 0 || sourceHeight <= 0) {
    return { brightness: 0, sharpness: 0 };
  }

  ctx.drawImage(
    source,
    sourceX,
    sourceY,
    sourceWidth,
    sourceHeight,
    0,
    0,
    size,
    size,
  );
  const pixels = ctx.getImageData(0, 0, size, size).data;
  const gray = new Float32Array(size * size);
  let sum = 0;
  for (let index = 0; index < gray.length; index += 1) {
    const offset = index * 4;
    const value =
      0.299 * pixels[offset] +
      0.587 * pixels[offset + 1] +
      0.114 * pixels[offset + 2];
    gray[index] = value;
    sum += value;
  }
  const brightness = sum / gray.length;

  let laplacianSum = 0;
  let laplacianSquareSum = 0;
  let count = 0;
  for (let y = 1; y < size - 1; y += 1) {
    for (let x = 1; x < size - 1; x += 1) {
      const index = y * size + x;
      const laplacian =
        4 * gray[index] -
        gray[index - 1] -
        gray[index + 1] -
        gray[index - size] -
        gray[index + size];
      laplacianSum += laplacian;
      laplacianSquareSum += laplacian * laplacian;
      count += 1;
    }
  }
  const mean = laplacianSum / count;
  const sharpness = Math.max(0, laplacianSquareSum / count - mean * mean);
  return { brightness, sharpness };
}
