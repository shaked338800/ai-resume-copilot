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

// --- Gaps and requirement notes ------------------------------------------------
// The API sends each gap twice: as an English sentence (`gaps`) and as data
// (`gap_details`: a kind plus its values). Built from the data, a gap reads
// naturally in the interface language; requirement text, skill names and the
// model's own notes are inserted exactly as written. In English the result
// is word for word the API's sentence. Older responses without the data fall
// back to the sentence.

const listOf = (items) => (items ?? []).join(", ");

function componentsText(lists, t) {
  const parts = [];
  if (lists?.shown?.length) parts.push(t("gaps.shown", { items: listOf(lists.shown) }));
  if (lists?.partly?.length) parts.push(t("gaps.partlyShown", { items: listOf(lists.partly) }));
  if (lists?.missing?.length) parts.push(t("gaps.missing", { items: listOf(lists.missing) }));
  return parts.join(t("gaps.partSeparator"));
}

function modelNote(note, unverified, t) {
  return [note, unverified ? t("gaps.unverified") : ""].filter(Boolean).join(" ");
}

function gapDetailText(d, { t, formatNumber }) {
  switch (d.kind) {
    case "negated":
      return d.transferable?.length
        ? t("gaps.negated") + t("gaps.partSeparator") + t("gaps.transferable", { skills: listOf(d.transferable) })
        : t("gaps.negated");
    case "years_short":
      return t("gaps.yearsShort", {
        found: formatNumber(d.years_found ?? 0, { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
        required: formatNumber(d.years_required ?? 0, { maximumFractionDigits: 2 }),
      });
    case "listed":
      return t("gaps.listed");
    case "components":
      return componentsText(d.components, t);
    case "related":
      return t("gaps.related", { skills: listOf(d.related) });
    case "partly":
      return t("gaps.partly");
    case "model_note":
      return modelNote(d.note, d.unverified, t);
    case "not_assessed":
      return t("gaps.notAssessed");
    case "not_shown":
      return t("gaps.notShown");
    default:
      return null;
  }
}

const INJECTION_KEYS = {
  "resume": "gaps.injection.resume",
  "job_description": "gaps.injection.jobDescription",
  "job_description,resume": "gaps.injection.both",
};

// [{ label, requirement, detail, tone }] for the gaps list. `label` is an
// interface prefix ("Nice to have:") or the whole line for a red flag;
// `requirement` is the job description's wording, shown as written.
export function gapItems(result, i18n) {
  const { t } = i18n;
  const gaps = result.gaps ?? [];
  const details = result.gap_details ?? [];
  if (details.length !== gaps.length) {
    return gaps.map((gap) => {
      const { main, detail } = splitGap(gap);
      return { label: "", requirement: main, detail, tone: gap.startsWith("Red flag") ? "missing" : "partial" };
    });
  }
  return details.map((d, i) => {
    if (d.kind === "injection") {
      const key = INJECTION_KEYS[[...(d.locations ?? [])].sort().join(",")];
      return key
        ? { label: t(key), requirement: "", detail: "", tone: "missing" }
        : { label: "", requirement: gaps[i], detail: "", tone: "missing" };
    }
    const detail = gapDetailText(d, i18n);
    // An explanation this version doesn't know yet: keep the API's sentence.
    if (detail === null) return { label: "", ...splitGapFields(gaps[i]), tone: "partial" };
    return {
      label: d.priority === "optional" ? t("gaps.optionalLabel") : "",
      requirement: d.requirement,
      detail,
      tone: "partial",
    };
  });
}

function splitGapFields(gap) {
  const { main, detail } = splitGap(gap);
  return { requirement: main, detail };
}

// A requirement's note in the interface language: which parts are shown or
// missing, or the model's own explanation (in its own language). Falls back
// to the API's English `note`.
export function requirementNote(r, t) {
  switch (r.note_code) {
    case "components": {
      const text = componentsText(r.note_components, t);
      return text ? text.charAt(0).toLocaleUpperCase() + text.slice(1) + t("gaps.noteEnd") : r.note;
    }
    case "not_assessed":
      return t("gaps.notAssessed");
    case "model":
    case "model_unverified":
      return modelNote(r.model_note, r.note_code === "model_unverified", t);
    default:
      return r.note ?? "";
  }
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
