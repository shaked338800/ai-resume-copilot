// Presentation helpers shared by the results view and the PDF report, so both
// describe an analysis the same way. Nothing here changes the API data.
// Interface text comes from the translation catalogs (src/i18n): helpers that
// produce words take the translator `t`.

// Score bands are presentation only; the score itself comes from the API.
const BANDS = [
  { max: 39, key: "weak", tone: "missing" },
  { max: 59, key: "partial", tone: "partial" },
  { max: 79, key: "good", tone: "accent" },
  { max: 100, key: "strong", tone: "met" },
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

export function bandLabel(band, t) {
  return t(`score.bands.${band.key}`);
}

export function stateLabel(state, t) {
  return t(`states.${state}`);
}

export function countStates(requirements) {
  return requirements.reduce(
    (counts, r) => ({ ...counts, [stateOf(r)]: counts[stateOf(r)] + 1 }),
    { met: 0, partial: 0, missing: 0 },
  );
}

// "2 of 5 met, 1 partly met, 2 missing"
export function coverageSentence(counts, total, t) {
  const parts = [t("coverage.met", { count: counts.met, total })];
  if (counts.partial) parts.push(t("coverage.partial", { count: counts.partial }));
  if (counts.missing) parts.push(t("coverage.missing", { count: counts.missing }));
  return parts.join(t("coverage.separator"));
}

// Text direction of analysis content, from its first letter (Unicode bidi
// rule P2): Hebrew or Arabic -> "rtl", anything else -> "ltr". Rows built
// around one piece of content (a requirement, a gap, a bullet, a question)
// take its direction, so their marker or pill sits at the start of the text
// in either interface language - the same rule the PDF report uses.
const STRONG_CHAR = /[A-Za-zÀ-ɏͰ-ӿ]|[֐-ࣿיִ-﷿ﹰ-ﻼ]/u;
const RTL_CHAR = /[֐-ࣿיִ-﷿ﹰ-ﻼ]/u;
export function contentDir(text) {
  const match = String(text ?? "").match(STRONG_CHAR);
  return match && RTL_CHAR.test(match[0]) ? "rtl" : "ltr";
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

export function questionSourceLabel(source, t) {
  if (source === "retrieved") return t("results.sourceRetrieved");
  if (source === "generated") return t("results.sourceGenerated");
  return "";
}
