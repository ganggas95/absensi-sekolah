let canvas: HTMLCanvasElement | null = null;
let context: CanvasRenderingContext2D | null = null;

/** Capture a small JPEG frame for the realtime recognition loop. */
export function captureVideoFrame(
  video: HTMLVideoElement,
  options: { maxWidth?: number; quality?: number } = {},
): Promise<Blob | null> {
  const width = video.videoWidth;
  const height = video.videoHeight;
  if (!width || !height || typeof document === "undefined") {
    return Promise.resolve(null);
  }
  const maxWidth = options.maxWidth ?? 640;
  const scale = Math.min(1, maxWidth / width);
  const targetWidth = Math.max(1, Math.round(width * scale));
  const targetHeight = Math.max(1, Math.round(height * scale));
  if (!canvas) {
    canvas = document.createElement("canvas");
    context = canvas.getContext("2d");
  }
  if (!context || !canvas) return Promise.resolve(null);
  canvas.width = targetWidth;
  canvas.height = targetHeight;
  context.drawImage(video, 0, 0, targetWidth, targetHeight);
  return new Promise((resolve) => {
    canvas!.toBlob(
      (blob) => resolve(blob),
      "image/jpeg",
      options.quality ?? 0.65,
    );
  });
}
