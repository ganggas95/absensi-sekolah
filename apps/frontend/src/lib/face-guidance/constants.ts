export const FACE_GUIDANCE = {
  fps: 10,
  detectSize: 320,
  bulkDetectSize: 960,
  bulkStatsSize: 96,
  bulkFps: 5,
  bulkMaxFaces: 25,
  bulkMinFaceWidthRatio: 0.06,
  bulkMaxFaceWidthRatio: 0.6,
  bulkEdgeMargin: 0.01,
  bulkMaxRollDegrees: 15,
  bulkMaxYawProxy: 0.2,
  statsSize: 96,
  minConfidence: 0.5,
  minFaceWidthRatio: 0.32,
  maxFaceWidthRatio: 0.65,
  centerTolerance: 0.08,
  maxRollDegrees: 8,
  maxYawProxy: 0.12,
  edgeMargin: 0.02,
  minBrightness: 60,
  maxBrightness: 200,
  minSharpness: 25,
  readyStableMs: 500,
  stateChangeMs: 200,
  overrideAfterMs: 6000,
  detectorLoadTimeoutMs: 12_000,
} as const;

export const GUIDANCE_PREFERENCE_KEY = "face_guidance_enabled";

export type GuidanceState =
  | "no_face"
  | "multiple_faces"
  | "too_far"
  | "too_close"
  | "off_center"
  | "face_cropped"
  | "tilted"
  | "too_dark"
  | "too_bright"
  | "blurry"
  | "ready";

export type GuidanceTone = "ready" | "warning" | "danger";

export const GUIDANCE_MESSAGES: Record<GuidanceState, string> = {
  no_face: "Wajah tidak terdeteksi. Posisikan wajah di dalam bingkai.",
  multiple_faces:
    "Terdeteksi lebih dari satu wajah. Pastikan hanya satu siswa di dalam bingkai.",
  too_far: "Dekatkan wajah ke kamera.",
  too_close: "Jauhkan sedikit wajah dari kamera.",
  off_center: "Posisikan wajah di tengah bingkai.",
  face_cropped: "Seluruh wajah harus berada di dalam bingkai.",
  tilted: "Hadapkan wajah lurus ke kamera.",
  too_dark: "Cahaya kurang. Cari tempat dengan pencahayaan lebih baik.",
  too_bright: "Terlalu terang. Hindari cahaya langsung ke wajah.",
  blurry: "Gambar kurang tajam. Tahan kamera tetap lalu coba lagi.",
  ready: "Wajah siap. Silakan ambil foto.",
};
