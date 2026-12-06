import { AlertIcon, ChevronIcon, QuoteIcon } from "./Icons";
import ScoreRing from "./ScoreRing";
import { useI18n } from "../i18n/context";
import { isSupported } from "../i18n/core";
import {
  bandFor,
  bandLabel,
  clampScore,
  contentDir,
  countStates,
  coverageSentence,
  requirementNote,
  stateLabel,
  stateOf,
  supportingQuote,
} from "../analysis";

function CoverageBar({ requirements, label }) {
  const { t } = useI18n();
  const total = requirements.reduce((sum, r) => sum + (r.weight || 1), 0);
  return (
    <div className="coverage-bar" role="img" aria-label={label}>
      {requirements.map((r) => (
        <span
          key={r.id}
          className={`coverage-segment is-${stateOf(r)}`}
          style={{ flexGrow: (r.weight || 1) / total }}
          title={t("coverage.segmentTitle", { state: stateLabel(stateOf(r), t), requirement: r.text })}
        />
      ))}
    </div>
  );
}

// Requirement text comes from the job description and quotes from the
// resume: both are shown as written, in their own direction.
function RequirementDetails({ requirements }) {
  const { t } = useI18n();
  return (
    <details className="requirement-details">
      <summary>
        <ChevronIcon size={15} />
        {t("coverage.evidenceToggle")}
      </summary>
      <ul className="requirement-list">
        {requirements.map((r) => {
          const state = stateOf(r);
          const quote = supportingQuote(r);
          const note = requirementNote(r, t);
          return (
            <li key={r.id} className="requirement-row" dir={contentDir(r.text)}>
              <span className={`state-pill is-${state}`}>{stateLabel(state, t)}</span>
              <div className="requirement-body">
                <p className="requirement-text" dir="auto">
                  {r.text}
                  {r.priority === "optional" && (
                    <span className="requirement-optional">
                      {" "}
                      <bdi>{t("coverage.niceToHaveMarker")}</bdi>
                    </span>
                  )}
                </p>
                {quote && (
                  <p className="requirement-quote">
                    <QuoteIcon size={14} />
                    <span dir="auto">{quote}</span>
                  </p>
                )}
                {note && (!quote || state === "partial") && <p className="requirement-note" dir="auto">{note}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

function CoverageGroup({ title, requirements }) {
  const { t } = useI18n();
  const sentence = coverageSentence(countStates(requirements), requirements.length, t);
  return (
    <>
      <div className="coverage-row">
        <p className="coverage-title">{title}</p>
        <p className="coverage-count">{sentence}</p>
      </div>
      <CoverageBar requirements={requirements} label={t("coverage.barLabel", { group: title, sentence })} />
    </>
  );
}

// Older API versions don't report a content language; their analyses are English.
function contentNote(contentLanguage, t) {
  return t(`results.contentNote.${isSupported(contentLanguage) ? contentLanguage : "en"}`);
}

export default function ScoreOverview({ score, summary, breakdown, injectionSuspected, contentLanguage = "en", action }) {
  const { t, lang } = useI18n();
  const clamped = clampScore(score);
  const band = bandFor(clamped);
  const label = bandLabel(band, t);
  const requirements = breakdown?.requirements ?? [];
  const required = requirements.filter((r) => r.priority === "required");
  const optional = requirements.filter((r) => r.priority === "optional");

  return (
    <section className="overview" aria-labelledby="overview-title">
      <div className="overview-head">
        <ScoreRing
          score={clamped}
          tone={band.tone}
          size={156}
          label={t("score.ringLabel", { score: clamped, band: label })}
        />
        <div className="overview-headline">
          <h2 id="overview-title" className={`band-label is-${band.tone}`}>
            {label}
          </h2>
          <p className="overview-summary" dir="auto">{summary}</p>
        </div>
        {action && <div className="overview-action">{action}</div>}
      </div>

      {/* Until analysis output is localized, say so instead of leaving
          English results unexplained in another interface language. */}
      {/* The analysis keeps the language it was written in; after a language
          switch, say which one (results are never re-generated silently). */}
      {contentLanguage !== lang && <p className="content-note">{contentNote(contentLanguage, t)}</p>}

      {required.length > 0 && (
        <div className="coverage">
          <CoverageGroup title={t("coverage.required")} requirements={required} />
          {optional.length > 0 && <CoverageGroup title={t("coverage.optional")} requirements={optional} />}

          <ul className="legend" aria-hidden="true">
            <li><span className="legend-swatch is-met" />{stateLabel("met", t)}</li>
            <li><span className="legend-swatch is-partial" />{stateLabel("partial", t)}</li>
            <li><span className="legend-swatch is-missing" />{stateLabel("missing", t)}</li>
          </ul>

          <RequirementDetails requirements={requirements} />
        </div>
      )}

      {injectionSuspected && (
        <p className="overview-notice">
          <AlertIcon size={16} />
          {t("results.injectionNotice")}
        </p>
      )}
    </section>
  );
}
