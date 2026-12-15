import { useId } from "react";
import { formatGradeNumber, type GradeBand } from "../../lib/erapor-grading";

type GradeIntervalLegendProps = {
  bands: GradeBand[];
  kkm: number | null;
  intervalLength: number | null;
  message?: string | null;
};

export default function GradeIntervalLegend({
  bands,
  kkm,
  intervalLength,
  message = null,
}: GradeIntervalLegendProps) {
  const titleId = useId();
  if (!message && !bands.length) return null;

  return (
    <section className="erapor-grade-interval" aria-labelledby={titleId}>
      <div className="erapor-grade-interval-heading">
        <span id={titleId} className="erapor-grade-interval-title">
          Interval nilai
        </span>
        {!message && (
          <span className="erapor-grade-interval-note">
            {kkm === null
              ? "tanpa KKM · rentang tetap"
              : intervalLength === null
                ? `berdasarkan KKM ${formatGradeNumber(kkm)} · tanpa Panjang Interval`
                : `berdasarkan KKM ${formatGradeNumber(kkm)} · interval ${formatGradeNumber(intervalLength)}, batas dibulatkan`}
          </span>
        )}
      </div>
      {message ? (
        <p className="erapor-grade-interval-hint" role="status">
          {message}
        </p>
      ) : (
        <ul className="erapor-grade-interval-list">
          {bands.map((band) => (
            <li
              key={`${band.label}-${band.lower}-${band.upper}-${band.lowerInclusive ? "l" : "x"}${
                band.upperInclusive ? "u" : "x"
              }`}
              aria-label={`Nilai ${band.label}: ${band.spokenRange}`}
            >
              <strong aria-hidden="true">{band.label}</strong>
              <span aria-hidden="true">{band.rangeLabel}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
