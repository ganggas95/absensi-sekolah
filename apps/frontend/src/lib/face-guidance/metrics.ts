import {
  FACE_GUIDANCE,
  GUIDANCE_MESSAGES,
  type GuidanceState,
  type GuidanceTone,
} from "./constants";

export type Point = { x: number; y: number; label?: string };

export type GuidanceDetection = {
  score: number;
  bbox: { x: number; y: number; width: number; height: number };
  keypoints: Point[];
};

export type FrameSize = { width: number; height: number };

export type ImageStats = { brightness: number; sharpness: number };

export type GuidanceMetrics = {
  faceCount: number;
  confidence: number;
  widthRatio: number;
  centerOffset: number;
  edgeCropped: boolean;
  rollDegrees: number;
  yawProxy: number;
  brightness: number;
  sharpness: number;
};

export type GuidanceEvaluation = {
  state: GuidanceState;
  message: string;
  ready: boolean;
};

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function distance(left: Point, right: Point): number {
  return Math.hypot(right.x - left.x, right.y - left.y);
}

function findEyeKeypoints(keypoints: Point[]): [Point, Point] | null {
  const labelled = keypoints.filter((point) =>
    /eye/i.test(point.label ?? ""),
  );
  if (labelled.length >= 2) return [labelled[0], labelled[1]];
  if (keypoints.length >= 2) return [keypoints[0], keypoints[1]];
  return null;
}

function findNoseKeypoint(keypoints: Point[]): Point | null {
  return (
    keypoints.find((point) => /nose/i.test(point.label ?? "")) ??
    keypoints[2] ??
    null
  );
}

export function emptyMetrics(): GuidanceMetrics {
  return {
    faceCount: 0,
    confidence: 0,
    widthRatio: 0,
    centerOffset: 1,
    edgeCropped: true,
    rollDegrees: 0,
    yawProxy: 0,
    brightness: 0,
    sharpness: 0,
  };
}

/**
 * Convert MediaPipe detections (pixel bbox + normalized keypoints) into the
 * metrics used by the framing guidance. Keep this function pure for testing.
 */
export function computeFaceMetrics(
  detections: GuidanceDetection[],
  frame: FrameSize,
  image: ImageStats,
): GuidanceMetrics {
  const usable = detections
    .filter(
      (detection) =>
        detection.bbox.width > 0 &&
        detection.bbox.height > 0 &&
        detection.score >= FACE_GUIDANCE.minConfidence,
    )
    .sort((left, right) => right.score - left.score);

  if (!usable.length || frame.width <= 0 || frame.height <= 0) {
    return { ...emptyMetrics(), ...image };
  }

  const primary = usable[0];
  const centerX = primary.bbox.x + primary.bbox.width / 2;
  const centerY = primary.bbox.y + primary.bbox.height / 2;
  const offsetX = Math.abs(centerX - frame.width / 2) / frame.width;
  const offsetY = Math.abs(centerY - frame.height / 2) / frame.height;
  const marginX = frame.width * FACE_GUIDANCE.edgeMargin;
  const marginY = frame.height * FACE_GUIDANCE.edgeMargin;
  const edgeCropped =
    primary.bbox.x < marginX ||
    primary.bbox.y < marginY ||
    primary.bbox.x + primary.bbox.width > frame.width - marginX ||
    primary.bbox.y + primary.bbox.height > frame.height - marginY;

  let rollDegrees = 0;
  let yawProxy = 0;
  const eyes = findEyeKeypoints(primary.keypoints);
  if (eyes) {
    const [rightEye, leftEye] = eyes;
    rollDegrees = Math.abs(
      (Math.atan2(leftEye.y - rightEye.y, leftEye.x - rightEye.x) * 180) /
        Math.PI,
    );
    const nose = findNoseKeypoint(primary.keypoints);
    const eyeDistance = distance(rightEye, leftEye);
    if (nose && eyeDistance > 0) {
      const eyeMidX = (rightEye.x + leftEye.x) / 2;
      yawProxy = Math.abs((nose.x - eyeMidX) / eyeDistance);
    }
  }

  return {
    faceCount: usable.length,
    confidence: primary.score,
    widthRatio: clamp(primary.bbox.width / frame.width, 0, 2),
    centerOffset: Math.max(offsetX, offsetY),
    edgeCropped,
    rollDegrees,
    yawProxy,
    brightness: image.brightness,
    sharpness: image.sharpness,
  };
}

/**
 * Decide the guidance state. When several checks fail, the first check in the
 * priority order wins (face presence > count > distance > position > pose >
 * lighting > sharpness).
 */
export function evaluateGuidance(metrics: GuidanceMetrics): GuidanceEvaluation {
  const result = (state: GuidanceState): GuidanceEvaluation => ({
    state,
    message: GUIDANCE_MESSAGES[state],
    ready: state === "ready",
  });

  if (metrics.faceCount === 0) return result("no_face");
  if (metrics.faceCount > 1) return result("multiple_faces");
  if (metrics.widthRatio < FACE_GUIDANCE.minFaceWidthRatio) return result("too_far");
  if (metrics.widthRatio > FACE_GUIDANCE.maxFaceWidthRatio) return result("too_close");
  if (metrics.edgeCropped) return result("face_cropped");
  if (metrics.centerOffset > FACE_GUIDANCE.centerTolerance) return result("off_center");
  if (
    metrics.rollDegrees > FACE_GUIDANCE.maxRollDegrees ||
    metrics.yawProxy > FACE_GUIDANCE.maxYawProxy
  ) {
    return result("tilted");
  }
  if (metrics.brightness < FACE_GUIDANCE.minBrightness) return result("too_dark");
  if (metrics.brightness > FACE_GUIDANCE.maxBrightness) return result("too_bright");
  if (metrics.sharpness < FACE_GUIDANCE.minSharpness) return result("blurry");
  return result("ready");
}

export function guidanceTone(state: GuidanceState | null): GuidanceTone {
  if (state === "ready") return "ready";
  if (state === "no_face" || state === "multiple_faces") return "danger";
  return "warning";
}

export type BulkFaceMetric = {
  index: number;
  score: number;
  bbox: { x: number; y: number; width: number; height: number };
  normalizedBbox: { x: number; y: number; width: number; height: number };
  widthRatio: number;
  edgeCropped: boolean;
  rollDegrees: number;
  yawProxy: number;
  brightness: number;
  sharpness: number;
  state: GuidanceState;
  message: string;
  tone: GuidanceTone;
  valid: boolean;
};

export type BulkGuidanceResult = {
  faces: BulkFaceMetric[];
  canCapture: boolean;
  message: string;
  tone: GuidanceTone;
  validCount: number;
};

function bulkFaceState(metrics: {
  widthRatio: number;
  edgeCropped: boolean;
  rollDegrees: number;
  yawProxy: number;
  brightness: number;
  sharpness: number;
}): GuidanceState {
  if (metrics.widthRatio < FACE_GUIDANCE.bulkMinFaceWidthRatio) return "too_far";
  if (metrics.widthRatio > FACE_GUIDANCE.bulkMaxFaceWidthRatio) return "too_close";
  if (metrics.edgeCropped) return "face_cropped";
  if (
    metrics.rollDegrees > FACE_GUIDANCE.bulkMaxRollDegrees ||
    metrics.yawProxy > FACE_GUIDANCE.bulkMaxYawProxy
  ) {
    return "tilted";
  }
  if (metrics.brightness < FACE_GUIDANCE.minBrightness) return "too_dark";
  if (metrics.brightness > FACE_GUIDANCE.maxBrightness) return "too_bright";
  if (metrics.sharpness < FACE_GUIDANCE.minSharpness) return "blurry";
  return "ready";
}

/**
 * Evaluate every face independently for group attendance. Unlike the single
 * face guidance, position is irrelevant and multiple faces are expected.
 */
export function evaluateBulkFaces(
  detections: GuidanceDetection[],
  frame: FrameSize,
  statsFor: (bbox: GuidanceDetection["bbox"]) => ImageStats,
): BulkGuidanceResult {
  const usable = detections
    .filter(
      (detection) =>
        detection.bbox.width > 0 &&
        detection.bbox.height > 0 &&
        detection.score >= FACE_GUIDANCE.minConfidence,
    )
    .sort((left, right) => left.bbox.x - right.bbox.x);

  const faces = usable.map((detection, index): BulkFaceMetric => {
    const stats = statsFor(detection.bbox);
    const marginX = frame.width * FACE_GUIDANCE.bulkEdgeMargin;
    const marginY = frame.height * FACE_GUIDANCE.bulkEdgeMargin;
    const edgeCropped =
      detection.bbox.x < marginX ||
      detection.bbox.y < marginY ||
      detection.bbox.x + detection.bbox.width > frame.width - marginX ||
      detection.bbox.y + detection.bbox.height > frame.height - marginY;
    let rollDegrees = 0;
    let yawProxy = 0;
    const eyes = findEyeKeypoints(detection.keypoints);
    if (eyes) {
      const [rightEye, leftEye] = eyes;
      rollDegrees = Math.abs(
        (Math.atan2(leftEye.y - rightEye.y, leftEye.x - rightEye.x) * 180) /
          Math.PI,
      );
      const nose = findNoseKeypoint(detection.keypoints);
      const eyeDistance = distance(rightEye, leftEye);
      if (nose && eyeDistance > 0) {
        const eyeMidX = (rightEye.x + leftEye.x) / 2;
        yawProxy = Math.abs((nose.x - eyeMidX) / eyeDistance);
      }
    }
    const widthRatio = clamp(detection.bbox.width / frame.width, 0, 2);
    const state = bulkFaceState({
      widthRatio,
      edgeCropped,
      rollDegrees,
      yawProxy,
      brightness: stats.brightness,
      sharpness: stats.sharpness,
    });
    return {
      index,
      score: detection.score,
      bbox: { ...detection.bbox },
      normalizedBbox: {
        x: detection.bbox.x / frame.width,
        y: detection.bbox.y / frame.height,
        width: detection.bbox.width / frame.width,
        height: detection.bbox.height / frame.height,
      },
      widthRatio,
      edgeCropped,
      rollDegrees,
      yawProxy,
      brightness: stats.brightness,
      sharpness: stats.sharpness,
      state,
      message: GUIDANCE_MESSAGES[state],
      tone: guidanceTone(state),
      valid: state === "ready",
    };
  });

  if (!faces.length) {
    return {
      faces,
      canCapture: false,
      message: "Arahkan kamera ke siswa. Wajah tidak terdeteksi.",
      tone: "danger",
      validCount: 0,
    };
  }
  if (faces.length > FACE_GUIDANCE.bulkMaxFaces) {
    return {
      faces,
      canCapture: false,
      message: `Terdeteksi ${faces.length} wajah. Maksimum ${FACE_GUIDANCE.bulkMaxFaces}; pecah menjadi beberapa kelompok.`,
      tone: "danger",
      validCount: 0,
    };
  }
  const validFaces = faces.filter((face) => face.valid);
  if (!validFaces.length) {
    return {
      faces,
      canCapture: false,
      message: faces[0].message,
      tone: "warning",
      validCount: 0,
    };
  }
  if (validFaces.length < faces.length) {
    return {
      faces,
      canCapture: true,
      message: `${validFaces.length} wajah siap; ${faces.length - validFaces.length} wajah perlu diperbaiki.`,
      tone: "warning",
      validCount: validFaces.length,
    };
  }
  return {
    faces,
    canCapture: true,
    message: `${validFaces.length} wajah terdeteksi dan siap difoto.`,
    tone: "ready",
    validCount: validFaces.length,
  };
}
