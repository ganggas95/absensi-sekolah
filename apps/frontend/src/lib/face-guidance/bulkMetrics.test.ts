import { describe, expect, it } from "vitest";
import { evaluateBulkFaces, type GuidanceDetection } from "./metrics";

const frame = { width: 640, height: 480 };
const stats = { brightness: 120, sharpness: 200 };

function face(x: number, y: number, width = 100, height = 120): GuidanceDetection {
  return {
    score: 0.9,
    bbox: { x, y, width, height },
    keypoints: [
      { x: x + 25, y: y + 40, label: "right eye" },
      { x: x + 70, y: y + 40, label: "left eye" },
      { x: x + 48, y: y + 60, label: "nose" },
    ],
  };
}

describe("evaluateBulkFaces", () => {
  it("reports an empty group as not ready", () => {
    const result = evaluateBulkFaces([], frame, () => stats);
    expect(result.faces).toHaveLength(0);
    expect(result.canCapture).toBe(false);
    expect(result.tone).toBe("danger");
  });

  it("accepts several usable faces and keeps their order", () => {
    const result = evaluateBulkFaces(
      [face(400, 100), face(80, 100)],
      frame,
      () => stats,
    );
    expect(result.faces).toHaveLength(2);
    expect(result.faces[0].bbox.x).toBe(80);
    expect(result.faces[1].bbox.x).toBe(400);
    expect(result.canCapture).toBe(true);
    expect(result.validCount).toBe(2);
    expect(result.tone).toBe("ready");
  });

  it("marks a face that is too small or at the edge", () => {
    const result = evaluateBulkFaces(
      [face(0, 0, 20, 24), face(300, 200)],
      frame,
      () => stats,
    );
    expect(result.faces[0].state).toBe("too_far");
    expect(result.faces[1].edgeCropped).toBe(false);
    expect(result.canCapture).toBe(true);
    expect(result.validCount).toBe(1);
  });

  it("rejects more faces than the configured maximum", () => {
    const faces = Array.from({ length: 26 }, (_, index) =>
      face(10 + (index % 10) * 30, 20 + Math.floor(index / 10) * 150, 40, 50),
    );
    const result = evaluateBulkFaces(faces, frame, () => stats);
    expect(result.canCapture).toBe(false);
    expect(result.message).toContain("Maksimum");
    expect(result.validCount).toBe(0);
  });
});
