// Match score is "a single ratio against a limit" -> a meter, not a chart.
// It's a good/bad signal (not neutral magnitude), so it uses the fixed status
// palette rather than a sequential ramp. Warning/serious are sub-3:1 contrast
// by design, so color is never the only signal - an icon + text label always
// ride alongside the colored fill.
const BANDS = [
  {
    max: 39,
    color: "var(--status-critical)",
    label: "Weak match",
    icon: "alert",
  },
  {
    max: 59,
    color: "var(--status-serious)",
    label: "Below-average match",
    icon: "alert",
  },
  {
    max: 79,
    color: "var(--status-warning)",
    label: "Good match",
    icon: "alert",
  },
  {
    max: 100,
    color: "var(--status-good)",
    label: "Strong match",
    icon: "check",
  },
];

function bandFor(score) {
  return BANDS.find((band) => score <= band.max) ?? BANDS[BANDS.length - 1];
}

function Icon({ type, color }) {
  if (type === "check") {
    return (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <circle cx="8" cy="8" r="7" stroke={color} strokeWidth="1.5" />
        <path d="M5 8.2l2 2 4-4.4" stroke={color} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M8 1.5l7 12.5H1l7-12.5z" stroke={color} strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M8 6.2v3.2" stroke={color} strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="8" cy="11.6" r="0.9" fill={color} />
    </svg>
  );
}

export default function MatchScoreMeter({ score }) {
  const clamped = Math.max(0, Math.min(100, score));
  const band = bandFor(clamped);

  return (
    <div className="meter">
      <div className="meter-value">
        {clamped}
        <span className="meter-value-suffix">/100</span>
      </div>
      <div className="meter-track" role="meter" aria-valuenow={clamped} aria-valuemin={0} aria-valuemax={100}>
        <div
          className="meter-fill"
          style={{ width: `${clamped}%`, backgroundColor: band.color }}
        />
      </div>
      <div className="meter-label">
        <Icon type={band.icon} color={band.color} />
        <span>{band.label}</span>
      </div>
    </div>
  );
}
