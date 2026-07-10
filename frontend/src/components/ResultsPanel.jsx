import MatchScoreMeter from "./MatchScoreMeter";

function Dot({ color }) {
  return <span className="dot" style={{ backgroundColor: color }} />;
}

function ListSection({ title, items, dotColor }) {
  if (!items?.length) return null;
  return (
    <section className="card">
      <h3>{title}</h3>
      <ul className="dot-list">
        {items.map((item, index) => (
          <li key={index}>
            <Dot color={dotColor} />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function ResultsPanel({ result }) {
  return (
    <div className="results">
      <section className="card headline-card">
        <MatchScoreMeter score={result.match_score} />
        <p className="summary">{result.summary}</p>
      </section>

      <ListSection
        title="✅ Strengths"
        items={result.strengths}
        dotColor="var(--status-good)"
      />
      <ListSection
        title="⚠️ Gaps"
        items={result.gaps}
        dotColor="var(--status-serious)"
      />
      <ListSection
        title="💡 Resume Improvement Suggestions"
        items={result.resume_improvement_suggestions}
        dotColor="var(--series-1)"
      />

      {result.tailored_bullet_points?.length > 0 && (
        <section className="card">
          <h3>📝 Tailored Bullet Points</h3>
          <ul className="bullet-list">
            {result.tailored_bullet_points.map((bullet, index) => (
              <li key={index}>{bullet}</li>
            ))}
          </ul>
        </section>
      )}

      {result.interview_questions?.length > 0 && (
        <section className="card">
          <h3>🎯 Interview Questions</h3>
          <ol className="question-list">
            {result.interview_questions.map((question, index) => (
              <li key={index}>{question}</li>
            ))}
          </ol>
        </section>
      )}

      {result.recommended_keywords?.length > 0 && (
        <section className="card">
          <h3>🏷️ Recommended Keywords</h3>
          <div className="keyword-chips">
            {result.recommended_keywords.map((keyword, index) => (
              <span className="chip" key={index}>
                {keyword}
              </span>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
