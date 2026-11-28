import { RefObject, useCallback, useEffect, useRef, useState } from "react";

export function cameraErrorMessage(error: unknown): string {
  if (
    error instanceof DOMException &&
    ["NotAllowedError", "PermissionDeniedError", "SecurityError"].includes(
      error.name,
    )
  ) {
    return "Izin kamera ditolak. Izinkan kamera untuk situs ini, lalu coba lagi. Anda tetap bisa memilih foto dari perangkat.";
  }
  if (
    error instanceof DOMException &&
    ["NotFoundError", "DevicesNotFoundError"].includes(error.name)
  ) {
    return "Kamera tidak ditemukan. Gunakan tombol pilih foto dari perangkat.";
  }
  return "Kamera tidak dapat diakses. Gunakan tombol pilih foto, atau periksa izin kamera di browser.";
}

export type CameraCaptureOptions = { size?: number; quality?: number };
export type FrameCaptureOptions = { maxWidth?: number; quality?: number };

export type CameraOptions = {
  facingMode?: ConstrainDOMString;
  width?: number;
  height?: number;
};

export type CameraStream = {
  videoRef: RefObject<HTMLVideoElement>;
  ready: boolean;
  aspectRatio: number;
  error: string;
  setError: (message: string) => void;
  capture: (options?: CameraCaptureOptions) => Promise<Blob | null>;
  captureFrame: (options?: FrameCaptureOptions) => Promise<Blob | null>;
};

/**
 * Live camera stream for biometric capture. Requires a secure context (HTTPS
 * or localhost); callers must offer a file-input fallback when `error` is set.
 */
export function useCameraStream(
  active: boolean,
  options: CameraOptions = {},
): CameraStream {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [ready, setReady] = useState(false);
  const [aspectRatio, setAspectRatio] = useState(4 / 3);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active) {
      setReady(false);
      setError("");
      return;
    }
    let stream: MediaStream | null = null;
    let cancelled = false;
    const start = async () => {
      setError("");
      setReady(false);
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        setError(
          "Kamera langsung hanya dapat digunakan melalui HTTPS dengan sertifikat yang dipercaya perangkat. Gunakan tombol pilih foto untuk mengambil foto wajah.",
        );
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            // Prefer the rear camera: staff photograph the student, not themselves.
            facingMode: options.facingMode ?? { ideal: "environment" },
            width: { ideal: options.width ?? 1280 },
            height: { ideal: options.height ?? 1280 },
          },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => undefined);
          // Wait for the first decoded frame so capture() has a real size.
          for (let attempt = 0; attempt < 20; attempt += 1) {
            if (cancelled || videoRef.current?.videoWidth) break;
            await new Promise((resolve) => setTimeout(resolve, 50));
          }
        }
        const width = videoRef.current?.videoWidth ?? 0;
        const height = videoRef.current?.videoHeight ?? 0;
        if (width && height) setAspectRatio(width / height);
        setReady(true);
      } catch (cameraFailure) {
        if (!cancelled) setError(cameraErrorMessage(cameraFailure));
      }
    };
    start();
    return () => {
      cancelled = true;
      stream?.getTracks().forEach((track) => track.stop());
      setReady(false);
    };
  }, [active, options.facingMode, options.height, options.width]);

  const capture = useCallback(
    (options?: { size?: number; quality?: number }): Promise<Blob | null> => {
      const video = videoRef.current;
      if (!video || !video.videoWidth) {
        setError("Kamera belum siap. Tunggu sebentar lalu coba lagi.");
        return Promise.resolve(null);
      }
      const size = Math.min(
        video.videoWidth,
        video.videoHeight,
        options?.size ?? 960,
      );
      const canvas = document.createElement("canvas");
      canvas.width = size;
      canvas.height = size;
      const context = canvas.getContext("2d");
      if (!context) {
        setError("Browser tidak dapat mengambil gambar dari kamera.");
        return Promise.resolve(null);
      }
      context.drawImage(
        video,
        (video.videoWidth - size) / 2,
        (video.videoHeight - size) / 2,
        size,
        size,
        0,
        0,
        size,
        size,
      );
      return new Promise((resolve) => {
        canvas.toBlob(
          (blob) => resolve(blob),
          "image/jpeg",
          options?.quality ?? 0.9,
        );
      });
    },
    [],
  );

  const captureFrame = useCallback(
    (options?: FrameCaptureOptions): Promise<Blob | null> => {
      const video = videoRef.current;
      if (!video || !video.videoWidth) {
        setError("Kamera belum siap. Tunggu sebentar lalu coba lagi.");
        return Promise.resolve(null);
      }
      const maxWidth = options?.maxWidth ?? 1920;
      const scale = Math.min(1, maxWidth / video.videoWidth);
      const width = Math.max(1, Math.round(video.videoWidth * scale));
      const height = Math.max(1, Math.round(video.videoHeight * scale));
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const context = canvas.getContext("2d");
      if (!context) {
        setError("Browser tidak dapat mengambil gambar dari kamera.");
        return Promise.resolve(null);
      }
      context.drawImage(video, 0, 0, width, height);
      return new Promise((resolve) => {
        canvas.toBlob(
          (blob) => resolve(blob),
          "image/jpeg",
          options?.quality ?? 0.9,
        );
      });
    },
    [],
  );

  return { videoRef, ready, aspectRatio, error, setError, capture, captureFrame };
}
