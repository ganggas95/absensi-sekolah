import { describe, expect, it } from "vitest";
import {
  INITIAL_STABILIZER,
  stabilizePrediction,
  type PredictionStabilizerState,
} from "./stabilizer";
import type { FacePreviewResponse, FaceTestFace } from "../../types";

function frame(face: FaceTestFace | null): Pick<FacePreviewResponse, "primary"> {
  return { primary: face };
}

function match(id: string, name: string, similarity = 0.9): FaceTestFace {
  return {
    index: 0,
    bbox: [10, 10, 50, 50],
    quality: null,
    status: "MATCHED",
    reason: "MATCHED",
    message: "",
    similarity,
    student: { id, full_name: name },
    candidates: [],
  };
}

function run(
  state: PredictionStabilizerState,
  primary: FaceTestFace | null,
  now: number,
  options = {},
) {
  return stabilizePrediction(state, frame(primary), now, options);
}

describe("stabilizePrediction", () => {
  it("requires two consecutive frames before confirming a candidate", () => {
    let state = run(INITIAL_STABILIZER, match("a", "Ani"), 0);
    expect(state.confirmed).toBeNull();
    state = run(state, match("a", "Ani"), 500);
    expect(state.confirmed?.label).toBe("Ani");
    expect(state.confirmed?.status).toBe("MATCHED");
  });

  it("does not switch candidate on one frame", () => {
    let state = run(INITIAL_STABILIZER, match("a", "Ani"), 0);
    state = run(state, match("a", "Ani"), 500);
    state = run(state, match("b", "Budi"), 1000);
    expect(state.confirmed?.label).toBe("Ani");
    state = run(state, match("b", "Budi"), 1500);
    expect(state.confirmed?.label).toBe("Budi");
  });

  it("holds the last label briefly when the face disappears", () => {
    let state = run(INITIAL_STABILIZER, match("a", "Ani"), 0);
    state = run(state, match("a", "Ani"), 500);
    state = run(state, frame(null).primary, 1000);
    expect(state.confirmed?.label).toBe("Ani");
    state = run(state, frame(null).primary, 1400);
    expect(state.confirmed?.label).toBe("Wajah tidak terdeteksi");
    expect(state.confirmed?.status).toBe("NO_FACE");
  });

  it("confirms ambiguous and no-match states after two frames", () => {
    const ambiguous: FaceTestFace = {
      ...match("a", "Ani"),
      status: "AMBIGUOUS",
      reason: "AMBIGUOUS",
      student: null,
    };
    let state = run(INITIAL_STABILIZER, ambiguous, 0);
    state = run(state, ambiguous, 500);
    expect(state.confirmed?.key).toBe("ambiguous");
    expect(state.confirmed?.label).toBe("Wajah ambigu");

    const unknown: FaceTestFace = {
      ...match("a", "Ani"),
      status: "NO_MATCH",
      reason: "NO_MATCH",
      student: null,
    };
    state = run(INITIAL_STABILIZER, unknown, 0);
    state = run(state, unknown, 500);
    expect(state.confirmed?.key).toBe("no_match");
    expect(state.confirmed?.label).toBe("Tidak dikenal");
  });
});
