import type {
  Detection,
  FaceDetector as FaceDetectorApi,
} from "@mediapipe/tasks-vision";
import { FACE_GUIDANCE } from "./constants";
import type { GuidanceDetection, Point } from "./metrics";

const WASM_PATH = "/mediapipe/wasm";
const MODEL_PATH = "/mediapipe/models/blaze_face_short_range.tflite";

let detectorPromise: Promise<FaceDetectorApi | null> | null = null;
let lastTimestamp = 0;

async function createDetector(
  delegate: "GPU" | "CPU",
): Promise<FaceDetectorApi> {
  // Keep MediaPipe out of the initial page bundle; load it only when guidance
  // actually starts (camera modal opens).
  const { FaceDetector, FilesetResolver } = await import(
    "@mediapipe/tasks-vision"
  );
  const vision = await FilesetResolver.forVisionTasks(WASM_PATH);
  return FaceDetector.createFromOptions(vision, {
    baseOptions: {
      modelAssetPath: MODEL_PATH,
      delegate,
    },
    runningMode: "VIDEO",
    minDetectionConfidence: FACE_GUIDANCE.minConfidence,
    minSuppressionThreshold: 0.3,
  });
}

/** Shared monotonic timestamp for MediaPipe VIDEO mode (live + still frames). */
export function nextDetectorTimestamp(): number {
  lastTimestamp = Math.max(lastTimestamp + 1, Math.round(performance.now()));
  return lastTimestamp;
}

/** Load MediaPipe once per page. GPU is preferred, CPU is the fallback. */
export function loadFaceDetector(): Promise<FaceDetectorApi | null> {
  if (!detectorPromise) {
    detectorPromise = (async () => {
      try {
        return await createDetector("GPU");
      } catch (gpuError) {
        try {
          return await createDetector("CPU");
        } catch (cpuError) {
          console.warn(
            "Face guidance is unavailable (MediaPipe failed to load)",
            gpuError,
            cpuError,
          );
          return null;
        }
      }
    })();
  }
  return detectorPromise;
}

function toPoint(
  keypoint: Detection["keypoints"][number],
  frameWidth: number,
  frameHeight: number,
): Point {
  return {
    x: keypoint.x * frameWidth,
    y: keypoint.y * frameHeight,
    label: keypoint.label,
  };
}

function toDetection(
  detection: Detection,
  frameWidth: number,
  frameHeight: number,
): GuidanceDetection {
  const bbox = detection.boundingBox;
  return {
    score: detection.categories[0]?.score ?? 0,
    bbox: {
      x: bbox?.originX ?? 0,
      y: bbox?.originY ?? 0,
      width: bbox?.width ?? 0,
      height: bbox?.height ?? 0,
    },
    keypoints: detection.keypoints.map((keypoint) =>
      toPoint(keypoint, frameWidth, frameHeight),
    ),
  };
}

export function detectFaces(
  detector: FaceDetectorApi,
  frame: HTMLCanvasElement,
  timestamp: number,
): GuidanceDetection[] {
  const frameWidth = frame.width;
  const frameHeight = frame.height;
  if (!frameWidth || !frameHeight) return [];
  const result = detector.detectForVideo(frame, timestamp);
  return result.detections.map((detection) =>
    toDetection(detection, frameWidth, frameHeight),
  );
}

/** Test-only reset so a failed load can be retried in smoke tests. */
export function resetFaceDetectorForTests(): void {
  detectorPromise = null;
}
