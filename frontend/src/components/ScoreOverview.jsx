import { AlertIcon, ChevronIcon, QuoteIcon } from "./Icons";
import ScoreRing from "./ScoreRing";
import {
  INJECTION_NOTICE,
  STATE_LABEL,
  bandFor,
  clampScore,
  countStates,
  coverageSentence,
  stateOf,
  supportingQuote,
} from "../analysis";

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
      <summary>
        <ChevronIcon size={15} />
        See the evidence for each requirement
      </summary>
      <ul className="requirement-list">
        {requirements.map((r) => {
          const state = stateOf(r);
          const quote = supportingQuote(r);
          return (
            <li key={r.id} className="requirement-row">
              <span className={`state-pill is-${state}`}>{STATE_LABEL[state]}</span>
              <div className="requirement-body">
                <p className="requirement-text" dir="auto">
                  {r.text}
                  {r.priority === "optional" && <span className="requirement-optional"> (nice to have)</span>}
                </p>
                {quote && (
                  <p className="requirement-quote">
                    <QuoteIcon size={14} />
                    <span dir="auto">{quote}</span>
                  </p>
                )}
                {r.note && (!quote || state === "partial") && <p className="requirement-note" dir="auto">{r.note}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

export default function ScoreOverview({ score, summary, breakdown, injectionSuspected, action }) {
  const clamped = clampScore(score);
  const band = bandFor(clamped);
  const requirements = breakdown?.requirements ?? [];
  const required = requirements.filter((r) => r.priority === "required");
  const optional = requirements.filter((r) => r.priority === "optional");
  const requiredCounts = countStates(required);
  const optionalCounts = countStates(optional);

  return (
    <section className="overview" aria-labelledby="overview-title">
      <div className="overview-head">
        <ScoreRing
          score={clamped}
          tone={band.tone}
          size={156}
          label={`Match score ${clamped} out of 100, ${band.label}`}
        />
        <div className="overview-headline">
          <h2 id="overview-title" className={`band-label is-${band.tone}`}>
            {band.label}
          </h2>
          <p className="overview-summary" dir="auto">{summary}</p>
        </div>
        {action && <div className="overview-action">{action}</div>}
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
          {INJECTION_NOTICE}
        </p>
      )}
    </section>
  );
}
