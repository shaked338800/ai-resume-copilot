import { AlertIcon, QuoteIcon } from "./Icons";

// Score bands are presentation only; the score itself comes from the API.
const BANDS = [
  { max: 39, label: "Weak match", tone: "missing" },
  { max: 59, label: "Partial match", tone: "partial" },
  { max: 79, label: "Good match", tone: "accent" },
  { max: 100, label: "Strong match", tone: "met" },
];

function bandFor(score) {
  return BANDS.find((band) => score <= band.max) ?? BANDS[BANDS.length - 1];
}

function stateOf(requirement) {
  if (requirement.credit >= 0.999) return "met";
  if (requirement.credit > 0) return "partial";
  return "missing";
}

const STATE_LABEL = { met: "Met", partial: "Partly met", missing: "Missing" };

function countStates(requirements) {
  return requirements.reduce(
    (counts, r) => ({ ...counts, [stateOf(r)]: counts[stateOf(r)] + 1 }),
    { met: 0, partial: 0, missing: 0 },
  );
}

function coverageSentence(counts, total) {
  const parts = [`${counts.met} of ${total} met`];
  if (counts.partial) parts.push(`${counts.partial} partly met`);
  if (counts.missing) parts.push(`${counts.missing} missing`);
  return parts.join(", ");
}

function CoverageBar({ requirements, label }) {
  const total = requirements.reduce((sum, r) => sum + (r.weight || 1), 0);
  return (
    <div className="coverage-bar" role="img" aria-label={label}>
      {requirements.map((r) => (
        <span
          key={r.id}
          className={`coverage-segment is-${stateOf(r)}`}
          style={{ flexGrow: (r.weight || 1) / total }}
          title={`${STATE_LABEL[stateOf(r)]}: ${r.text}`}
        />
      ))}
    </div>
  );
}

function RequirementDetails({ requirements }) {
  return (
    <details className="requirement-details">
      <summary>See the evidence for each requirement</summary>
      <ul className="requirement-list">
        {requirements.map((r) => {
          const state = stateOf(r);
          const quote = r.evidence?.find((e) => e.relation !== "negated")?.quote || r.transferable?.[0]?.quote;
          return (
            <li key={r.id} className="requirement-row">
              <span className={`state-pill is-${state}`}>{STATE_LABEL[state]}</span>
              <div className="requirement-body">
                <p className="requirement-text">
                  {r.text}
                  {r.priority === "optional" && <span className="requirement-optional"> (nice to have)</span>}
                </p>
                {quote && (
                  <p className="requirement-quote">
                    <QuoteIcon size={14} />
                    <span>{quote.replace(/^[-•*]\s*/, "")}</span>
                  </p>
                )}
                {!quote && r.note && <p className="requirement-note">{r.note}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

export default function ScoreOverview({ score, summary, breakdown, injectionSuspected }) {
  const clamped = Math.max(0, Math.min(100, Math.round(score)));
  const band = bandFor(clamped);
  const requirements = breakdown?.requirements ?? [];
  const required = requirements.filter((r) => r.priority === "required");
  const optional = requirements.filter((r) => r.priority === "optional");
  const requiredCounts = countStates(required);
  const optionalCounts = countStates(optional);

  return (
    <section className="overview" aria-labelledby="overview-title">
      <div className="overview-head">
        <div className="score" aria-label={`Match score ${clamped} out of 100, ${band.label}`}>
          <span className="score-number">{clamped}</span>
          <span className="score-scale">/100</span>
        </div>
        <div className="overview-headline">
          <h2 id="overview-title" className={`band-label is-${band.tone}`}>
            {band.label}
          </h2>
          <p className="overview-summary">{summary}</p>
        </div>
      </div>

      {required.length > 0 && (
        <div className="coverage">
          <div className="coverage-row">
            <p className="coverage-title">Required</p>
            <p className="coverage-count">{coverageSentence(requiredCounts, required.length)}</p>
          </div>
          <CoverageBar
            requirements={required}
            label={`Required: ${coverageSentence(requiredCounts, required.length)}`}
          />

          {optional.length > 0 && (
            <>
              <div className="coverage-row">
                <p className="coverage-title">Nice to have</p>
                <p className="coverage-count">{coverageSentence(optionalCounts, optional.length)}</p>
              </div>
              <CoverageBar
                requirements={optional}
                label={`Nice to have: ${coverageSentence(optionalCounts, optional.length)}`}
              />
            </>
          )}

          <ul className="legend" aria-hidden="true">
            <li><span className="legend-swatch is-met" />Met</li>
            <li><span className="legend-swatch is-partial" />Partly met</li>
            <li><span className="legend-swatch is-missing" />Missing</li>
          </ul>

          <RequirementDetails requirements={requirements} />
        </div>
      )}

      {injectionSuspected && (
        <p className="overview-notice">
          <AlertIcon size={16} />
          Some text looked like instructions to an AI system. It was ignored and didn't affect the score.
        </p>
      )}
    </section>
  );
}
