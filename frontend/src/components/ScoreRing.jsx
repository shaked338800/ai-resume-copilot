// Circular score gauge (0-100). Pure SVG + CSS: the arc fills once on mount
// (disabled under prefers-reduced-motion by the global rule in index.css).
// `tone` is a band tone from analysis.js: met | accent | partial | missing.
const RADIUS = 52;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export default function ScoreRing({ score, tone = "accent", size = 168, label }) {
  const value = Math.max(0, Math.min(100, Number(score) || 0));
  const offset = CIRCUMFERENCE * (1 - value / 100);
  return (
    <div
      className={`score-ring tone-${tone}`}
      style={{ width: size, height: size }}
      role="img"
      aria-label={label ?? `Match score ${value} out of 100`}
    >
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle className="score-ring-track" cx="60" cy="60" r={RADIUS} />
        <circle
          className="score-ring-arc"
          cx="60"
          cy="60"
          r={RADIUS}
          style={{ "--circumference": CIRCUMFERENCE, "--offset": offset }}
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
        />
      </svg>
      <span className="score-ring-value" aria-hidden="true">
        <span className="score-ring-number">{value}</span>
        <span className="score-ring-scale">/100</span>
      </span>
    </div>
  );
}
