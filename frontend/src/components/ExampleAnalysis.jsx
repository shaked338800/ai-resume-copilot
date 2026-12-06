import ScoreRing from "./ScoreRing";
import { QuoteIcon } from "./Icons";

// Static illustration for the landing area. Every value here is fictional
// sample data, labelled as such on screen and for assistive tech, so it can't
// be mistaken for the user's own analysis. Nothing is fetched or computed.
const SAMPLE_REQUIREMENTS = [
  { text: "FastAPI or Django", state: "met", label: "Met" },
  { text: "PostgreSQL and Docker", state: "met", label: "Met" },
  { text: "Automated testing and CI/CD", state: "partial", label: "Partly met" },
  { text: "Stakeholder communication", state: "missing", label: "Missing" },
];

export default function ExampleAnalysis() {
  return (
    <figure className="example-card" aria-label="Example analysis with sample data, not your results">
      <div className="example-head">
        <span className="example-badge">Example</span>
        <span className="example-role">Backend Engineer · sample resume</span>
      </div>

      <div className="example-score">
        <ScoreRing score={68} tone="accent" size={112} label="Example score 68 out of 100" />
        <div>
          <p className="example-band">Good match</p>
          <p className="example-meta">Required: 3 met · 2 partly met · 1 missing</p>
        </div>
      </div>

      <ul className="example-list">
        {SAMPLE_REQUIREMENTS.map((r) => (
          <li key={r.text}>
            <span className={`state-dot is-${r.state}`} aria-hidden="true" />
            <span className="example-req">{r.text}</span>
            <span className={`example-state is-${r.state}`}>{r.label}</span>
          </li>
        ))}
      </ul>

      <p className="example-quote">
        <QuoteIcon size={14} />
        <span>Built REST services with FastAPI and PostgreSQL handling 40,000 daily requests</span>
      </p>

      <figcaption className="example-caption">Sample data for illustration. Your analysis appears below the form.</figcaption>
    </figure>
  );
}
