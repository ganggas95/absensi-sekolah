import type { PersonalityRating } from "../types";

export const PERSONALITY_OPTIONS: readonly PersonalityRating[] = [
  "Sangat Baik",
  "Baik",
  "Cukup",
  "Kurang",
];

export function isPersonalityRating(value: string | null): value is PersonalityRating {
  return value !== null && PERSONALITY_OPTIONS.includes(value as PersonalityRating);
}

/** Keep a stored legacy value visible until the user replaces it. */
export function legacyPersonalityOption(value: string | null): string | null {
  return value && !isPersonalityRating(value) ? value : null;
}
