import type { PredicateRule, PredicateThreshold } from "../types/erapor";

export type ParsedKkm = {
  value: number | null;
  valid: boolean;
};

export type ParsedIntervalLength = {
  value: number | null;
  valid: boolean;
};

export type GradeBand = {
  label: string;
  lower: number;
  upper: number;
  lowerInclusive: boolean;
  upperInclusive: boolean;
  /** Visual range, e.g. "60 ≤ x ≤ 73". */
  rangeLabel: string;
  /** Spoken range for assistive technology. */
  spokenRange: string;
};

const SCORE_MIN = 0;
const SCORE_MAX = 100;
const numberFormatter = new Intl.NumberFormat("id-ID", {
  maximumFractionDigits: 6,
});

function sortedFallback(rule: PredicateRule): PredicateThreshold[] | null {
  const fallback = [...rule.fallback].sort((left, right) => right.min - left.min);
  if (fallback.some((threshold) => !Number.isFinite(threshold.min))) return null;
  return fallback;
}

/**
 * Parse the KKM field the same way the save flow does: blank means no explicit
 * value, while a value outside 0–100 is invalid and must not produce a scale.
 */
export function parseKkmInput(raw: string): ParsedKkm {
  const trimmed = raw.trim();
  if (!trimmed) return { value: null, valid: true };
  const parsed = Number(trimmed);
  if (!Number.isFinite(parsed) || parsed < SCORE_MIN || parsed > SCORE_MAX) {
    return { value: null, valid: false };
  }
  return { value: parsed, valid: true };
}

/**
 * The interval length is optional, but when present it must be a positive
 * decimal up to 100 with at most two decimal places.
 */
export function parseIntervalLengthInput(raw: string): ParsedIntervalLength {
  const base = parseKkmInput(raw);
  if (!base.valid || base.value === null) return base;
  const value = base.value;
  if (value <= 0 || Math.abs(value * 100 - Math.round(value * 100)) > 1e-7) {
    return { value: null, valid: false };
  }
  return { value, valid: true };
}

export function formatGradeNumber(value: number): string {
  return numberFormatter.format(value);
}

function toCents(value: number): number {
  const text = value.toString();
  if (!/[eE]/.test(text)) return Math.round(Number(`${text}e2`));
  return Math.round(value * 100);
}

function roundedIntervalBoundaries(
  kkm: number,
  intervalLength: number,
): { kkm: number; first: number; second: number } {
  const kkmCents = toCents(kkm);
  const intervalCents = toCents(intervalLength);
  // Half-up rounding of a cent value to a whole number.
  const roundHalfUp = (cents: number) => Math.floor((cents + 50) / 100);
  return {
    kkm: kkmCents / 100,
    first: roundHalfUp(kkmCents + intervalCents),
    second: roundHalfUp(kkmCents + intervalCents * 2),
  };
}

type RawBand = {
  label: string;
  lower: number;
  upper: number;
  lowerInclusive: boolean;
  upperInclusive: boolean;
};

function describeBand(band: RawBand): Pick<GradeBand, "rangeLabel" | "spokenRange"> {
  if (band.lower === band.upper) {
    const value = formatGradeNumber(band.lower);
    return { rangeLabel: value, spokenRange: `tepat ${value}` };
  }
  const lower = formatGradeNumber(band.lower);
  const upper = formatGradeNumber(band.upper);
  if (
    band.lower <= SCORE_MIN &&
    band.lowerInclusive &&
    band.upper >= SCORE_MAX &&
    band.upperInclusive
  ) {
    return { rangeLabel: "0 – 100", spokenRange: "0 sampai 100" };
  }
  if (band.lower <= SCORE_MIN && band.lowerInclusive) {
    return band.upperInclusive
      ? { rangeLabel: `≤ ${upper}`, spokenRange: `paling tinggi ${upper}` }
      : { rangeLabel: `< ${upper}`, spokenRange: `di bawah ${upper}` };
  }
  if (band.lowerInclusive && band.upperInclusive) {
    return {
      rangeLabel: `${lower} ≤ x ≤ ${upper}`,
      spokenRange: `${lower} sampai ${upper}`,
    };
  }
  if (band.lowerInclusive) {
    return {
      rangeLabel: `${lower} ≤ x < ${upper}`,
      spokenRange: `${lower} sampai kurang dari ${upper}`,
    };
  }
  if (band.upperInclusive) {
    return {
      rangeLabel: `${lower} < x ≤ ${upper}`,
      spokenRange: `di atas ${lower} sampai ${upper}`,
    };
  }
  return {
    rangeLabel: `${lower} < x < ${upper}`,
    spokenRange: `di atas ${lower} dan di bawah ${upper}`,
  };
}

/**
 * Build the score bands for the KKM interval or legacy KKM-offset rule used by
 * the backend. A range endpoint belongs to at most one label, and a boundary
 * itself is kept as its own point while merging so the displayed inequalities
 * are exact for decimal scores.
 */
export function buildGradeBands(
  rule: PredicateRule,
  kkm: number | null,
  intervalLength: number | null = null,
): GradeBand[] {
  if (rule.type !== "KKM_OFFSET") return [];

  let pointsToInclude: number[];
  let labelAt: (score: number) => string | null;

  if (kkm !== null) {
    if (!Number.isFinite(kkm) || kkm < SCORE_MIN || kkm > SCORE_MAX) return [];
    if (intervalLength !== null) {
      const intervalRule = rule.interval_rule;
      if (
        !intervalRule ||
        intervalRule.type !== "KKM_INTERVAL" ||
        intervalRule.rounding !== "INTEGER_HALF_UP"
      ) {
        return [];
      }
      if (
        !Number.isFinite(intervalLength) ||
        intervalLength <= 0 ||
        intervalLength > SCORE_MAX
      ) {
        return [];
      }
      const boundaries = roundedIntervalBoundaries(kkm, intervalLength);
      pointsToInclude = [boundaries.kkm, boundaries.first, boundaries.second];
      labelAt = (score) => {
        if (score < boundaries.kkm) return "D";
        if (score <= boundaries.first) return "C";
        if (score <= boundaries.second) return "B";
        return "A";
      };
    } else {
      if (
        ![rule.a_offset, rule.b_offset, rule.c_offset].every(Number.isFinite)
      ) {
        return [];
      }
      pointsToInclude = [
        kkm + rule.a_offset,
        kkm + rule.b_offset,
        kkm + rule.c_offset,
      ];
      labelAt = (score) => {
        if (score >= kkm + rule.a_offset) return "A";
        if (score >= kkm + rule.b_offset) return "B";
        if (score >= kkm + rule.c_offset) return "C";
        return "D";
      };
    }
  } else {
    const fallback = sortedFallback(rule);
    if (!fallback?.length) return [];
    pointsToInclude = fallback.map((threshold) => threshold.min);
    labelAt = (score) =>
      fallback.find((threshold) => score >= threshold.min)?.label || "D";
  }

  const pointSet = new Set<number>([SCORE_MIN, SCORE_MAX]);
  for (const point of pointsToInclude) {
    if (Number.isFinite(point) && point >= SCORE_MIN && point <= SCORE_MAX) {
      pointSet.add(point);
    }
  }
  const points = Array.from(pointSet).sort((left, right) => left - right);

  const atoms: RawBand[] = [];
  for (let index = 0; index < points.length; index += 1) {
    const point = points[index];
    const pointLabel = labelAt(point);
    if (!pointLabel) return [];
    atoms.push({
      label: pointLabel,
      lower: point,
      upper: point,
      lowerInclusive: true,
      upperInclusive: true,
    });
    const next = points[index + 1];
    if (next !== undefined) {
      const openLabel = labelAt((point + next) / 2);
      if (!openLabel) return [];
      atoms.push({
        label: openLabel,
        lower: point,
        upper: next,
        lowerInclusive: false,
        upperInclusive: false,
      });
    }
  }

  const merged: RawBand[] = [];
  for (const atom of atoms) {
    const previous = merged[merged.length - 1];
    if (previous && previous.label === atom.label && previous.upper === atom.lower) {
      previous.upper = atom.upper;
      previous.upperInclusive = atom.upperInclusive;
    } else {
      merged.push({ ...atom });
    }
  }

  return merged.map((band) => ({
    ...band,
    ...describeBand(band),
  }));
}
