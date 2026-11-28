import type { FacePreviewResponse, FaceTestFace } from "../../types";

export type PredictionKey =
  | `student:${string}`
  | "ambiguous"
  | "no_match"
  | "low_quality"
  | "no_face";

export type ConfirmedPrediction = {
  key: PredictionKey;
  label: string;
  similarity: number | null;
  status: FaceTestFace["status"] | "NO_FACE";
  lastSeenAt: number;
  faceIndex: number | null;
};

export type PredictionStabilizerState = {
  confirmed: ConfirmedPrediction | null;
  pendingKey: PredictionKey | null;
  pendingFrames: number;
};

export type StabilizerOptions = {
  stableFrames?: number;
  holdMs?: number;
};

export const INITIAL_STABILIZER: PredictionStabilizerState = {
  confirmed: null,
  pendingKey: null,
  pendingFrames: 0,
};

function predictionKey(face: FaceTestFace | null): PredictionKey {
  if (!face) return "no_face";
  if (face.status === "MATCHED" && face.student) {
    return `student:${face.student.id}`;
  }
  if (face.status === "AMBIGUOUS") return "ambiguous";
  if (face.status === "LOW_QUALITY") return "low_quality";
  return "no_match";
}

function labelFor(face: FaceTestFace | null): string {
  if (!face) return "Wajah tidak terdeteksi";
  if (face.status === "MATCHED" && face.student) {
    return face.student.full_name;
  }
  if (face.status === "AMBIGUOUS") return "Wajah ambigu";
  if (face.status === "LOW_QUALITY") return "Kualitas wajah kurang";
  return "Tidak dikenal";
}

function statusFor(face: FaceTestFace | null): ConfirmedPrediction["status"] {
  return face?.status ?? "NO_FACE";
}

/**
 * Keep the last confirmed label for a short hold window and require several
 * consecutive frames before accepting a different candidate.
 */
export function stabilizePrediction(
  state: PredictionStabilizerState,
  frame: Pick<FacePreviewResponse, "primary">,
  now: number,
  options: StabilizerOptions = {},
): PredictionStabilizerState {
  const stableFrames = options.stableFrames ?? 2;
  const holdMs = options.holdMs ?? 800;
  const face = frame.primary;
  const key = predictionKey(face);
  const previous = state.confirmed;

  if (previous && previous.key === key) {
    return {
      confirmed: {
        ...previous,
        label: labelFor(face),
        similarity: face?.similarity ?? previous.similarity,
        status: statusFor(face),
        lastSeenAt: now,
        faceIndex: face?.index ?? previous.faceIndex,
      },
      pendingKey: null,
      pendingFrames: 0,
    };
  }

  const pendingFrames =
    state.pendingKey === key ? state.pendingFrames + 1 : 1;
  if (pendingFrames < stableFrames) {
    return { ...state, pendingKey: key, pendingFrames };
  }

  const withinHold = previous !== null && now - previous.lastSeenAt < holdMs;
  if (withinHold && previous) {
    // A one-frame miss or a newly appearing candidate should not replace a
    // recent label immediately.
    return { ...state, pendingKey: key, pendingFrames };
  }

  return {
    confirmed: {
      key,
      label: labelFor(face),
      similarity: face?.similarity ?? null,
      status: statusFor(face),
      lastSeenAt: now,
      faceIndex: face?.index ?? null,
    },
    pendingKey: key,
    pendingFrames,
  };
}
