import { describe, expect, it } from "vitest";
import {
  computeFaceMetrics,
  evaluateGuidance,
  guidanceTone,
  type GuidanceDetection,
  type GuidanceMetrics,
} from "./metrics";

const FRAME = { width: 640, height: 480 };

function detection(
  overrides: Partial<GuidanceDetection> = {},
): GuidanceDetection {
  return {
    score: 0.95,
    bbox: { x: 176, y: 96, width: 288, height: 288 },
    keypoints: [
      { x: 300, y: 220, label: "right eye" },
      { x: 340, y: 220, label: "left eye" },
      { x: 320, y: 240, label: "nose tip" },
    ],
    ...overrides,
  };
}

function readyMetrics(
  overrides: Partial<GuidanceMetrics> = {},
): GuidanceMetrics {
  return {
    faceCount: 1,
    confidence: 0.95,
    widthRatio: 0.45,
    centerOffset: 0,
    edgeCropped: false,
    rollDegrees: 0,
    yawProxy: 0,
    brightness: 120,
    sharpness: 80,
    ...overrides,
  };
}

describe("computeFaceMetrics", () => {
  it("derives size, center and pose from a centered detection", () => {
    const metrics = computeFaceMetrics(
      [detection()],
      FRAME,
      { brightness: 120, sharpness: 80 },
    );

    expect(metrics.faceCount).toBe(1);
    expect(metrics.widthRatio).toBeCloseTo(0.45, 2);
    expect(metrics.centerOffset).toBeCloseTo(0, 2);
    expect(metrics.rollDegrees).toBeCloseTo(0, 1);
    expect(metrics.yawProxy).toBeCloseTo(0, 1);
  });

  it("counts every detected face and uses the highest confidence", () => {
    const metrics = computeFaceMetrics(
      [
        detection({ score: 0.6, bbox: { x: 10, y: 10, width: 100, height: 100 } }),
        detection({ score: 0.9 }),
      ],
      FRAME,
      { brightness: 100, sharpness: 50 },
    );

    expect(metrics.faceCount).toBe(2);
    expect(metrics.confidence).toBe(0.9);
    expect(metrics.widthRatio).toBeCloseTo(0.45, 2);
  });

  it("keeps image statistics when no face is detected", () => {
    const metrics = computeFaceMetrics([], FRAME, {
      brightness: 12,
      sharpness: 3,
    });

    expect(metrics.faceCount).toBe(0);
    expect(metrics.brightness).toBe(12);
    expect(metrics.sharpness).toBe(3);
  });

  it("measures roll from the eye line and yaw from the nose offset", () => {
    const metrics = computeFaceMetrics(
      [
        detection({
          keypoints: [
            { x: 300, y: 200, label: "right eye" },
            { x: 340, y: 240, label: "left eye" },
            { x: 360, y: 220, label: "nose tip" },
          ],
        }),
      ],
      FRAME,
      { brightness: 100, sharpness: 50 },
    );

    expect(metrics.rollDegrees).toBeCloseTo(45, 0);
    expect(metrics.yawProxy).toBeGreaterThan(0.15);
  });
});

describe("evaluateGuidance", () => {
  it("accepts a stable, well framed face", () => {
    expect(evaluateGuidance(readyMetrics())).toEqual({
      state: "ready",
      message: expect.stringContaining("siap"),
      ready: true,
    });
  });

  it.each([
    ["faceCount", 0, "no_face"],
    ["faceCount", 2, "multiple_faces"],
    ["widthRatio", 0.1, "too_far"],
    ["widthRatio", 0.9, "too_close"],
    ["centerOffset", 0.3, "off_center"],
    ["edgeCropped", true, "face_cropped"],
    ["rollDegrees", 20, "tilted"],
    ["yawProxy", 0.3, "tilted"],
    ["brightness", 20, "too_dark"],
    ["brightness", 240, "too_bright"],
    ["sharpness", 5, "blurry"],
  ] as const)("maps %s=%s to %s", (key, value, expected) => {
    expect(evaluateGuidance(readyMetrics({ [key]: value })).state).toBe(
      expected,
    );
  });

  it("uses the documented priority between failing checks", () => {
    expect(
      evaluateGuidance(readyMetrics({ faceCount: 0, brightness: 10 })).state,
    ).toBe("no_face");
    expect(
      evaluateGuidance(readyMetrics({ faceCount: 2, widthRatio: 0.1 })).state,
    ).toBe("multiple_faces");
    expect(
      evaluateGuidance(readyMetrics({ widthRatio: 0.1, brightness: 10 })).state,
    ).toBe("too_far");
    expect(
      evaluateGuidance(readyMetrics({ centerOffset: 0.3, rollDegrees: 30 }))
        .state,
    ).toBe("off_center");
    expect(
      evaluateGuidance(readyMetrics({ brightness: 20, sharpness: 1 })).state,
    ).toBe("too_dark");
    expect(
      evaluateGuidance(readyMetrics({ sharpness: 1, brightness: 240 })).state,
    ).toBe("too_bright");
  });
});

describe("guidanceTone", () => {
  it("maps states to color tones", () => {
    expect(guidanceTone("ready")).toBe("ready");
    expect(guidanceTone("no_face")).toBe("danger");
    expect(guidanceTone("multiple_faces")).toBe("danger");
    expect(guidanceTone("too_far")).toBe("warning");
    expect(guidanceTone(null)).toBe("warning");
  });
});
