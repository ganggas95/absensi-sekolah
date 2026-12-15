import { describe, expect, it } from "vitest";
import type { PredicateRule } from "../types/erapor";
import {
  buildGradeBands,
  parseIntervalLengthInput,
  parseKkmInput,
  type GradeBand,
} from "./erapor-grading";

const RULE: PredicateRule = {
  type: "KKM_OFFSET",
  a_offset: 10,
  b_offset: 0,
  c_offset: -10,
  fallback: [
    { min: 90, label: "A" },
    { min: 80, label: "B" },
    { min: 70, label: "C" },
    { min: 0, label: "D" },
  ],
  interval_rule: { type: "KKM_INTERVAL", rounding: "INTEGER_HALF_UP" },
};

function contains(band: GradeBand, score: number): boolean {
  const above = band.lowerInclusive ? score >= band.lower : score > band.lower;
  const below = band.upperInclusive ? score <= band.upper : score < band.upper;
  return above && below;
}

function labelFor(bands: GradeBand[], score: number): string | undefined {
  return bands.find((band) => contains(band, score))?.label;
}

describe("buildGradeBands", () => {
  it("uses the rounded KKM interval rule from the example", () => {
    const bands = buildGradeBands(RULE, 60, 13.3);

    expect(bands.map((band) => band.label)).toEqual(["D", "C", "B", "A"]);
    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 60",
      "60 ≤ x ≤ 73",
      "73 < x ≤ 87",
      "87 < x ≤ 100",
    ]);
    expect(bands.map((band) => band.spokenRange)).toEqual([
      "di bawah 60",
      "60 sampai 73",
      "di atas 73 sampai 87",
      "di atas 87 sampai 100",
    ]);
    expect(labelFor(bands, 59.99)).toBe("D");
    expect(labelFor(bands, 60)).toBe("C");
    expect(labelFor(bands, 73)).toBe("C");
    expect(labelFor(bands, 73.01)).toBe("B");
    expect(labelFor(bands, 87)).toBe("B");
    expect(labelFor(bands, 87.01)).toBe("A");
    expect(labelFor(bands, 100)).toBe("A");
  });

  it("rounds derived boundaries half up", () => {
    const bands = buildGradeBands(RULE, 60, 10.25);

    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 60",
      "60 ≤ x ≤ 70",
      "70 < x ≤ 81",
      "81 < x ≤ 100",
    ]);
    expect(labelFor(bands, 70)).toBe("C");
    expect(labelFor(bands, 70.01)).toBe("B");
    expect(labelFor(bands, 81)).toBe("B");
    expect(labelFor(bands, 81.01)).toBe("A");

    const decimal = buildGradeBands(RULE, 60.25, 13.25);
    expect(decimal.map((band) => band.rangeLabel)).toEqual([
      "< 60,25",
      "60,25 ≤ x ≤ 74",
      "74 < x ≤ 87",
      "87 < x ≤ 100",
    ]);
    expect(labelFor(decimal, 60.24)).toBe("D");
    expect(labelFor(decimal, 60.25)).toBe("C");
    expect(labelFor(decimal, 74)).toBe("C");
    expect(labelFor(decimal, 74.01)).toBe("B");
  });

  it("omits unreachable bands when the rounded boundaries exceed 100", () => {
    const bands = buildGradeBands(RULE, 99, 5);

    expect(bands.map((band) => band.label)).toEqual(["D", "C"]);
    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 99",
      "99 ≤ x ≤ 100",
    ]);
    expect(labelFor(bands, 99)).toBe("C");
    expect(labelFor(bands, 100)).toBe("C");
  });

  it("keeps the legacy KKM-offset rule when no interval length is sent", () => {
    const bands = buildGradeBands(RULE, 65);

    expect(bands.map((band) => band.label)).toEqual(["D", "C", "B", "A"]);
    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 55",
      "55 ≤ x < 65",
      "65 ≤ x < 75",
      "75 ≤ x ≤ 100",
    ]);
    expect(labelFor(bands, 54.99)).toBe("D");
    expect(labelFor(bands, 55)).toBe("C");
    expect(labelFor(bands, 64.99)).toBe("C");
    expect(labelFor(bands, 65)).toBe("B");
    expect(labelFor(bands, 74.99)).toBe("B");
    expect(labelFor(bands, 75)).toBe("A");
    expect(labelFor(bands, 100)).toBe("A");
  });

  it("keeps decimal legacy boundaries exact", () => {
    const bands = buildGradeBands(RULE, 79.5);

    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 69,5",
      "69,5 ≤ x < 79,5",
      "79,5 ≤ x < 89,5",
      "89,5 ≤ x ≤ 100",
    ]);
    expect(labelFor(bands, 69.49)).toBe("D");
    expect(labelFor(bands, 79.5)).toBe("B");
    expect(labelFor(bands, 89.5)).toBe("A");
  });

  it("falls back to the fixed thresholds without a KKM", () => {
    const bands = buildGradeBands(RULE, null);

    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 70",
      "70 ≤ x < 80",
      "80 ≤ x < 90",
      "90 ≤ x ≤ 100",
    ]);
    expect(labelFor(bands, 69.99)).toBe("D");
    expect(labelFor(bands, 70)).toBe("C");
    expect(labelFor(bands, 80)).toBe("B");
    expect(labelFor(bands, 90)).toBe("A");
  });

  it("ignores an interval length without a KKM", () => {
    const bands = buildGradeBands(RULE, null, 13.3);
    expect(bands.map((band) => band.label)).toEqual(["D", "C", "B", "A"]);
    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 70",
      "70 ≤ x < 80",
      "80 ≤ x < 90",
      "90 ≤ x ≤ 100",
    ]);
  });

  it("clips legacy bands when KKM is at the score limits", () => {
    const low = buildGradeBands(RULE, 0);
    expect(low.map((band) => band.label)).toEqual(["B", "A"]);
    expect(low.map((band) => band.rangeLabel)).toEqual([
      "< 10",
      "10 ≤ x ≤ 100",
    ]);
    expect(labelFor(low, 0)).toBe("B");
    expect(labelFor(low, 10)).toBe("A");

    const high = buildGradeBands(RULE, 95);
    expect(high.map((band) => band.label)).toEqual(["D", "C", "B"]);
    expect(high.map((band) => band.rangeLabel)).toEqual([
      "< 85",
      "85 ≤ x < 95",
      "95 ≤ x ≤ 100",
    ]);
    expect(labelFor(high, 95)).toBe("B");
    expect(labelFor(high, 100)).toBe("B");
  });

  it("shows a single reachable score as a point", () => {
    const bands = buildGradeBands(RULE, 100);
    expect(bands.map((band) => band.label)).toEqual(["D", "C", "B"]);
    expect(bands.map((band) => band.rangeLabel)).toEqual([
      "< 90",
      "90 ≤ x < 100",
      "100",
    ]);
    expect(labelFor(bands, 100)).toBe("B");
  });

  it("rejects invalid values and unsupported interval-rule metadata", () => {
    expect(buildGradeBands(RULE, 101)).toEqual([]);
    expect(buildGradeBands(RULE, -1)).toEqual([]);
    expect(buildGradeBands({ ...RULE, type: "OTHER" }, 65)).toEqual([]);
    expect(buildGradeBands({ ...RULE, fallback: [] }, null)).toEqual([]);
    expect(buildGradeBands(RULE, 60, 0)).toEqual([]);
    expect(buildGradeBands(RULE, 60, 100.01)).toEqual([]);
    expect(
      buildGradeBands({ ...RULE, interval_rule: null }, 60, 13.3),
    ).toEqual([]);
    expect(
      buildGradeBands(
        { ...RULE, interval_rule: { type: "KKM_INTERVAL", rounding: "DOWN" } },
        60,
        13.3,
      ),
    ).toEqual([]);
  });

  it("leaves exactly one band for every score in the domain", () => {
    const cases: [number | null, number | null][] = [
      [0, null],
      [65, null],
      [100, null],
      [60, 13.3],
      [60, 10.25],
      [60.25, 13.25],
      [99, 5],
    ];
    for (const [kkm, interval] of cases) {
      const bands = buildGradeBands(RULE, kkm, interval);
      for (let score = 0; score <= 100; score += 0.25) {
        const matches = bands.filter((band) => contains(band, score));
        expect(
          matches,
          `KKM ${kkm}, interval ${interval}, score ${score}`,
        ).toHaveLength(1);
      }
    }
  });
});

describe("parseKkmInput", () => {
  it("distinguishes blank, valid, and invalid values", () => {
    expect(parseKkmInput("")).toEqual({ value: null, valid: true });
    expect(parseKkmInput("   ")).toEqual({ value: null, valid: true });
    expect(parseKkmInput("65")).toEqual({ value: 65, valid: true });
    expect(parseKkmInput("79.5")).toEqual({ value: 79.5, valid: true });
    expect(parseKkmInput("0")).toEqual({ value: 0, valid: true });
    expect(parseKkmInput("100")).toEqual({ value: 100, valid: true });
    expect(parseKkmInput("101").valid).toBe(false);
    expect(parseKkmInput("-1").valid).toBe(false);
    expect(parseKkmInput("abc").valid).toBe(false);
  });
});

describe("parseIntervalLengthInput", () => {
  it("requires a positive decimal with at most two decimal places", () => {
    expect(parseIntervalLengthInput("")).toEqual({ value: null, valid: true });
    expect(parseIntervalLengthInput("13.3")).toEqual({
      value: 13.3,
      valid: true,
    });
    expect(parseIntervalLengthInput("13.33")).toEqual({
      value: 13.33,
      valid: true,
    });
    expect(parseIntervalLengthInput("100")).toEqual({
      value: 100,
      valid: true,
    });
    expect(parseIntervalLengthInput("0").valid).toBe(false);
    expect(parseIntervalLengthInput("-1").valid).toBe(false);
    expect(parseIntervalLengthInput("100.01").valid).toBe(false);
    expect(parseIntervalLengthInput("13.333").valid).toBe(false);
    expect(parseIntervalLengthInput("abc").valid).toBe(false);
  });
});
