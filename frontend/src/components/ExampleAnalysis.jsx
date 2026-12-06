import ScoreRing from "./ScoreRing";
import { QuoteIcon } from "./Icons";
import { useI18n } from "../i18n/context";
import { stateLabel } from "../analysis";

// Static illustration for the landing area. Every value here is fictional
// sample data, labelled as such on screen and for assistive tech, so it can't
// be mistaken for the user's own analysis. Nothing is fetched or computed.
//
// The interface text is translated, but the requirements and the resume quote
// stay in English in every language: they stand for job-description and
// resume content, which the app shows exactly as written.
const SAMPLE_REQUIREMENTS = [
  { text: "FastAPI or Django", state: "met" },
  { text: "PostgreSQL and Docker", state: "met" },
  { text: "Automated testing and CI/CD", state: "partial" },
  { text: "Stakeholder communication", state: "missing" },
];

export default function ExampleAnalysis() {
  const { t } = useI18n();
  return (
    <figure className="example-card" aria-label={t("example.label")}>
      <div className="example-head">
        <span className="example-badge">{t("example.badge")}</span>
        <span className="example-role">{t("example.role")}</span>
      </div>

      <div className="example-score">
        <ScoreRing score={68} tone="accent" size={112} label={t("example.scoreLabel", { score: 68 })} />
        <div>
          <p className="example-band">{t("score.bands.good")}</p>
          <p className="example-meta">{t("example.meta", { met: 3, partial: 2, missing: 1 })}</p>
        </div>
      </div>

      <ul className="example-list">
        {SAMPLE_REQUIREMENTS.map((r) => (
          <li key={r.text}>
            <span className={`state-dot is-${r.state}`} aria-hidden="true" />
            <span className="example-req" lang="en" dir="ltr">
              {r.text}
            </span>
            <span className={`example-state is-${r.state}`}>{stateLabel(r.state, t)}</span>
          </li>
        ))}
      </ul>

      <p className="example-quote">
        <QuoteIcon size={14} />
        <span lang="en" dir="ltr">
          Built REST services with FastAPI and PostgreSQL handling 40,000 daily requests
        </span>
      </p>

      <figcaption className="example-caption">{t("example.caption")}</figcaption>
    </figure>
  );
}
