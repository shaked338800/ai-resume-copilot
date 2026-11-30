// Presentation helpers shared by the results view and the PDF report, so both
// describe an analysis the same way. Nothing here changes the API data.

export const DISCLAIMER =
  "Scores reflect what your resume shows, not your real-world ability. Review every suggestion before using it.";

// Removed text is excluded from scoring, so if it was legitimate the score
// can be lower than it should be - the notice says so rather than claiming
// the removal had no effect.
export const INJECTION_NOTICE =
  "Some text looked like instructions aimed at an AI reviewer, so it was left out of the analysis. " +
  "If it was ordinary resume content, the score may not reflect it.";

// Score bands are presentation only; the score itself comes from the API.
const BANDS = [
  { max: 39, label: "Weak match", tone: "missing" },
  { max: 59, label: "Partial match", tone: "partial" },
  { max: 79, label: "Good match", tone: "accent" },
  { max: 100, label: "Strong match", tone: "met" },
];

export function clampScore(score) {
  return Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
}

export function bandFor(score) {
  return BANDS.find((band) => score <= band.max) ?? BANDS[BANDS.length - 1];
}

export function stateOf(requirement) {
  if (requirement.credit >= 0.999) return "met";
  if (requirement.credit > 0) return "partial";
  return "missing";
}

export const STATE_LABEL = { met: "Met", partial: "Partly met", missing: "Missing" };

export function countStates(requirements) {
  return requirements.reduce(
    (counts, r) => ({ ...counts, [stateOf(r)]: counts[stateOf(r)] + 1 }),
    { met: 0, partial: 0, missing: 0 },
  );
}

export function coverageSentence(counts, total) {
  const parts = [`${counts.met} of ${total} met`];
  if (counts.partial) parts.push(`${counts.partial} partly met`);
  if (counts.missing) parts.push(`${counts.missing} missing`);
  return parts.join(", ");
}

// Strips a leading list marker that quotes copied from the resume often carry.
export function stripListMarker(text) {
  return text.replace(/^[-•*]\s*/, "");
}

// The resume quote that best supports a requirement, if there is one.
export function supportingQuote(requirement) {
  const quote =
    requirement.evidence?.find((e) => e.relation !== "negated")?.quote || requirement.transferable?.[0]?.quote;
  return quote ? stripListMarker(quote) : "";
}

// Gaps arrive as "Requirement (reason)"; the reason is secondary text.
export function splitGap(text) {
  const match = text.match(/^(.*\S)\s+\((.+)\)$/);
  return match ? { main: match[1], detail: match[2] } : { main: text, detail: "" };
}

// Newer API versions add evidence and question provenance; fall back to the
// plain string lists when they're absent.
export function bulletsOf(result) {
  return result.tailored_bullet_details?.length
    ? result.tailored_bullet_details
    : (result.tailored_bullet_points ?? []).map((bullet) => ({ bullet, evidence: "" }));
}

export function questionsOf(result) {
  return result.interview_question_details?.length
    ? result.interview_question_details
    : (result.interview_questions ?? []).map((question) => ({ question, source: null }));
}

export function questionSourceLabel(source) {
  if (source === "retrieved") return "From our question bank";
  if (source === "generated") return "Written for this role";
  return "";
}
