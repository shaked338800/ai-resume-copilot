"""score-v1: evidence-based hybrid scoring. Documented in docs/scoring.md.

The model never sets the score. It only assesses "concept" requirements
(lines with no known skill term, e.g. "Ventilator management") and must cite
resume quotes, which are verified here. Requirements naming known skills,
credentials or years of experience are assessed entirely in Python.

Per requirement, credit s in [0, 1] is the mean of its components:
  skill component   best evidence for any OR-alternative (see LEVEL_CREDIT)
  years component   min(1, years found / years required)
  concept           verified, model-assessed evidence (see _score_concept)
Then:
  R = weighted mean of s over required items, O over optional items (O = R if none)
  base  = 100 * (0.85 R + 0.15 O)
  score = round(min(base, caps)), caps only for clearly mandatory requirements.
"""
import re
from dataclasses import dataclass, field

from app.languages import TWO_YEAR_WORDS, YEARS_CLAIM_RE
from app.services import skills
from app.services.grounding import evidence_supported, normalize
from app.services.requirements import Requirement
from app.services.resume_profile import (
    _NEGATION_RE,
    ExperienceProfile,
    Line,
    find_evidence,
    line_demonstrates,
    line_for_quote,
    scoped_years,
)

SCORING_VERSION = "score-v1"

# Credit for a component by the strongest evidence found.
LEVEL_CREDIT = {
    "demonstrated": 1.0,  # used in experience, projects, or described academic work
    "credentialed": 1.0,  # a required license/certification is listed
    "listed": 0.3,  # only named in a skills/keywords list, summary or header
    "negated": 0.0,  # the resume says the candidate lacks it
    "none": 0.0,
}
# A related technology (Flask for Django) earns this fraction of the credit
# the same evidence would earn for the skill itself.
RELATED_FACTOR = 0.5
# Model-judged concept evidence that verifies but shares no topical words
# with the requirement (e.g. "presented to leadership" for "communication")
# is treated as inferred, not explicit.
INFERRED_FACTOR = 0.5
# Partial status from the model halves the credit.
PARTIAL_FACTOR = 0.5

CATEGORY_WEIGHT = {
    "skill": 1.0,
    "experience_years": 1.0,
    "seniority": 1.0,
    "credential": 1.0,
    "soft_skill": 0.5,  # hard to evidence from a resume; counts half
}
REQUIRED_SHARE, OPTIONAL_SHARE = 0.85, 0.15

# Caps apply only to mandatory requirements: in an explicit required section
# AND a credential or an explicit minimum number of years.
CREDENTIAL_CAP = 45  # a required license/certification is missing
YEARS_CAP = 60  # less than YEARS_CAP_RATIO of the required years
YEARS_CAP_RATIO = 0.5

# Listed-only credit from these sections is self-declared (skills/keywords
# lists, summary, header) and subject to the listed-only cap. A bare mention in
# education (e.g. "Relevant coursework: Databases") also earns listed credit
# but is not capped: it reflects study, not a keyword list, so recent
# graduates aren't zeroed out for lacking job history.
CAPPED_LISTED_SECTIONS = {"skills", "summary", "header", "other"}

_STOP = {"with", "and", "the", "for", "experience", "using", "strong", "skills", "ability", "knowledge", "work"}


@dataclass
class ComponentResult:
    alternatives: list[str]
    matched: str | None
    level: str  # demonstrated | credentialed | partial | listed | negated | none | years
    relation: str | None
    credit: float
    listed_credit: float  # part of credit subject to the listed-only cap
    quote: str = ""
    section: str = ""
    # Best related-technology evidence, reported separately as a transferable
    # skill (credited only when the skill itself isn't explicitly negated).
    transferable: object = None


@dataclass
class RequirementResult:
    requirement: Requirement
    weight: float
    credit: float = 0.0
    listed_credit: float = 0.0
    level: str = "none"
    assessed_by: str = "python"  # python | model
    components: list[ComponentResult] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    transferable: list[dict] = field(default_factory=list)
    years_found: float | None = None
    note: str = ""
    # Structured form of `note`, so clients can show it in another language
    # (`note` itself stays the English text): "" | components | not_assessed
    # | model | model_unverified. model_note is the model's own note text;
    # note_components lists the shown / partly shown / missing components.
    note_code: str = ""
    model_note: str = ""
    note_components: dict | None = None


def _listed_part(credit: float, ev) -> float:
    return credit if ev.level == "listed" and ev.section in CAPPED_LISTED_SECTIONS else 0.0


def _score_component(alternatives: list[str], lines: list[Line]) -> ComponentResult:
    """Best evidence for one AND-component (any OR-alternative).

    Precedence: direct evidence (exact/alias/member) first. If there is none
    and the resume explicitly negates the skill itself, the component gets 0
    and related technologies are only reported as transferable. Otherwise a
    related technology earns RELATED_FACTOR credit, reported as partial."""
    direct, related, negated = [], [], None
    for alt in alternatives:
        found = find_evidence(lines, alt)
        if found.full:
            direct.append(found.full)
        if found.related:
            related.append(found.related)
        if found.negated and found.negated.relation != "related" and negated is None:
            negated = found.negated
    best_related = max(related, key=lambda ev: LEVEL_CREDIT[ev.level], default=None)

    if direct:
        ev = max(direct, key=lambda e: LEVEL_CREDIT[e.level])
        credit = LEVEL_CREDIT[ev.level]
        related_credit = LEVEL_CREDIT[best_related.level] * RELATED_FACTOR if best_related else 0.0
        if related_credit > credit:  # e.g. exact skill only listed, related skill demonstrated
            return ComponentResult(
                alternatives, best_related.matched, "partial", "related", related_credit,
                _listed_part(related_credit, best_related), best_related.quote, best_related.section, best_related,
            )
        return ComponentResult(
            alternatives, ev.matched, ev.level, ev.relation, credit, _listed_part(credit, ev),
            ev.quote, ev.section, best_related,
        )
    if negated is not None:
        return ComponentResult(
            alternatives, negated.matched, "negated", negated.relation, 0.0, 0.0,
            negated.quote, negated.section, best_related,
        )
    if best_related is not None:
        credit = LEVEL_CREDIT[best_related.level] * RELATED_FACTOR
        return ComponentResult(
            alternatives, best_related.matched, "partial", "related", credit,
            _listed_part(credit, best_related), best_related.quote, best_related.section, best_related,
        )
    return ComponentResult(alternatives, None, "none", None, 0.0, 0.0)


def _content_stems(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z-]{3,}", normalize(text))
    return {w[:5] for w in words if w not in _STOP}


def _score_concept(req: Requirement, assessment: dict | None, lines: list[Line], resume_norm: str, result: RequirementResult) -> None:
    """Model-assessed requirement. A verified quote is necessary, not
    sufficient: its location sets the level, topical overlap with the
    requirement is checked, and negated lines never count."""
    result.assessed_by = "model"
    if not assessment:
        result.note = "not assessed"
        result.note_code = "not_assessed"
        return
    result.note = (assessment.get("note") or "")[:300]
    result.model_note = result.note
    result.note_code = "model" if result.note else ""
    status = assessment.get("status")
    if status not in ("met", "partial"):
        return
    best = 0.0
    for quote in assessment.get("evidence", [])[:3]:
        if not evidence_supported(quote, resume_norm):
            continue
        line = line_for_quote(lines, quote)
        if line is None or _NEGATION_RE.search(line.text):
            continue
        if req.category == "credential":
            level = "credentialed"
        else:
            level = "demonstrated" if line_demonstrates(line) else "listed"
        credit = LEVEL_CREDIT[level]
        if status == "partial":
            credit *= PARTIAL_FACTOR
        if not (_content_stems(req.text) & _content_stems(line.text)):
            credit *= INFERRED_FACTOR
        result.evidence.append({"quote": quote.strip(), "section": line.section, "matched": "", "relation": "model"})
        if credit > best:
            best = credit
            result.listed_credit = credit if level == "listed" and line.section in CAPPED_LISTED_SECTIONS else 0.0
            result.level = level if credit == LEVEL_CREDIT[level] else "partial"
    result.credit = best
    if best == 0 and status in ("met", "partial"):
        result.note = (result.note + " (no verifiable resume quote)").strip()
        result.note_code = "model_unverified"


@dataclass
class ScoreResult:
    score: int
    required_coverage: float
    optional_coverage: float
    base_score: float
    caps_applied: list[str]
    listed_credit_scale: float
    overall_years: float
    experience_notes: list[str]
    requirements: list[RequirementResult]


def score_requirements(
    requirements: list[Requirement],
    lines: list[Line],
    profile: ExperienceProfile,
    assessments: dict[str, dict],
    resume_text: str,
) -> ScoreResult:
    resume_norm = normalize(resume_text)
    results: list[RequirementResult] = []
    for req in requirements:
        result = RequirementResult(req, CATEGORY_WEIGHT[req.category])
        if req.is_concept:
            _score_concept(req, assessments.get(req.id), lines, resume_norm, result)
        else:
            comps = [_score_component(alts, lines) for alts in req.components]
            if req.min_years is not None:
                years, _ = scoped_years(profile, set(req.years_scope))
                result.years_found = years
                ratio = min(1.0, years / req.min_years) if req.min_years > 0 else 1.0
                comps.insert(0, ComponentResult(["years"], None, "years", None, ratio, 0.0))
            result.components = comps
            if comps:
                result.credit = sum(c.credit for c in comps) / len(comps)
                result.listed_credit = sum(c.listed_credit for c in comps) / len(comps)
                result.level = _requirement_level(comps, result.credit)
            if result.level == "partial":
                # Shown with the requirement, so a partly met "X and Y" says
                # which part is missing.
                summary = component_summary(result)
                result.note = summary[:1].upper() + summary[1:] + "." if summary else ""
                if summary:
                    result.note_code = "components"
                    result.note_components = component_lists(result)
            # Direct evidence only; a negating line is shown with relation
            # "negated" so it's clear why the requirement scored 0.
            result.evidence = [
                {
                    "quote": c.quote,
                    "section": c.section,
                    "matched": c.matched or "",
                    "relation": "negated" if c.level == "negated" else c.relation,
                }
                for c in comps
                if c.quote and c.relation in ("exact", "member")
            ]
            result.transferable = [
                {"quote": c.transferable.quote, "section": c.transferable.section,
                 "matched": c.transferable.matched, "relation": "related"}
                for c in comps
                if c.transferable is not None
            ]
        results.append(result)

    # A skills list can corroborate demonstrated evidence but not replace it:
    # total listed-only credit may not exceed total demonstrated credit.
    demonstrated_total = sum(r.weight * (r.credit - r.listed_credit) for r in results)
    listed_total = sum(r.weight * r.listed_credit for r in results)
    scale = 1.0
    if listed_total > demonstrated_total:
        scale = demonstrated_total / listed_total if listed_total else 1.0
        for r in results:
            r.credit = r.credit - r.listed_credit * (1 - scale)

    def coverage(priority: str) -> float | None:
        items = [r for r in results if r.requirement.priority == priority]
        total = sum(r.weight for r in items)
        return sum(r.weight * r.credit for r in items) / total if total else None

    required, optional = coverage("required"), coverage("optional")
    if required is None:
        required = optional if optional is not None else 0.0
    if optional is None:
        optional = required
    base = 100 * (REQUIRED_SHARE * required + OPTIONAL_SHARE * optional)

    caps = []
    for r in results:
        req = r.requirement
        if not req.mandatory:
            continue
        if req.category == "credential" and any(c.credit == 0 for c in r.components):
            caps.append((CREDENTIAL_CAP, f"{req.id}: required credential missing (cap {CREDENTIAL_CAP})"))
        if req.min_years and r.years_found is not None and r.years_found < YEARS_CAP_RATIO * req.min_years:
            caps.append((YEARS_CAP, f"{req.id}: under {int(YEARS_CAP_RATIO * 100)}% of required years (cap {YEARS_CAP})"))
    final = min([base] + [c for c, _ in caps])
    return ScoreResult(
        score=int(round(max(0.0, min(100.0, final)))),
        required_coverage=round(required, 4),
        optional_coverage=round(optional, 4),
        base_score=round(base, 2),
        caps_applied=[msg for _, msg in caps],
        listed_credit_scale=round(scale, 4),
        overall_years=_overall_years(profile),
        experience_notes=list(profile.notes),
        requirements=results,
    )


def _requirement_level(comps: list[ComponentResult], credit: float) -> str:
    """One label per requirement: fully met (demonstrated/credentialed),
    nothing (negated/none), only listed, or partly met."""
    levels = {c.level for c in comps}
    if credit >= 0.999:
        return "credentialed" if "credentialed" in levels else "demonstrated"
    if credit == 0:
        return "negated" if "negated" in levels else "none"
    if {c.level for c in comps if c.level != "years"} == {"listed"} and "years" not in levels:
        return "listed"
    return "partial"


def _overall_years(profile: ExperienceProfile) -> float:
    years, _ = scoped_years(profile, set())
    return years


# --- evidence-based gaps and strengths ---------------------------------------------


def _component_label(req: Requirement, comp: ComponentResult) -> str:
    """The requirement's own wording for a component ("CI/CD"), falling back
    to its canonical name."""
    for mention in skills.find_mentions(req.text):
        if mention.canonical in comp.alternatives:
            return mention.text
    return comp.alternatives[0]


def component_lists(result: RequirementResult) -> dict | None:
    """For a requirement with several skill components that is only partly
    met: {"shown", "partly", "missing"} lists of component labels, e.g.
    shown ["Automated testing (pytest)"], missing ["CI/CD"]. None when there
    is nothing to tell apart (one component, or none shown at all)."""
    comps = [c for c in result.components if c.level != "years"]
    if len(comps) < 2:
        return None
    req = result.requirement

    def label(c: ComponentResult) -> str:
        name = _component_label(req, c)
        return f"{name} ({c.matched})" if c.matched and c.matched not in c.alternatives else name

    shown = [label(c) for c in comps if c.credit >= 0.999]
    partly = [label(c) for c in comps if 0 < c.credit < 0.999]
    missing = [_component_label(req, c) for c in comps if c.credit == 0]
    if not shown and not partly:
        return None
    return {"shown": shown, "partly": partly, "missing": missing}


def component_summary(result: RequirementResult) -> str:
    """component_lists as English text, e.g.
    "shown: Automated testing (pytest); missing: CI/CD"; empty when None."""
    lists = component_lists(result)
    if lists is None:
        return ""
    shown, partly, missing = lists["shown"], lists["partly"], lists["missing"]
    parts = []
    if shown:
        parts.append("shown: " + ", ".join(shown))
    if partly:
        parts.append("partly shown: " + ", ".join(partly))
    if missing:
        parts.append("missing: " + ", ".join(missing))
    return "; ".join(parts)


def gap_entries(results: list[RequirementResult]) -> list[tuple[str, dict]]:
    """Each gap as (English text, structured detail). The text is the
    long-standing `gaps` string; the detail carries the same information as
    data (a `kind` plus its values) so clients can word it in any language.
    Requirement text, skill names and model notes are passed through as
    written."""
    entries = []
    for r in results:
        req = r.requirement
        if r.credit >= 0.999:
            continue
        prefix = "Nice to have: " if req.priority == "optional" else ""
        info = {"requirement_id": req.id, "requirement": req.text, "priority": req.priority}
        transferable = sorted({t["matched"] for t in r.transferable if t.get("matched")})
        if r.level == "negated":
            detail = "the resume states no experience with it"
            if transferable:
                detail += f"; transferable: {', '.join(transferable)}"
            info |= {"kind": "negated", "transferable": transferable}
        elif r.years_found is not None and req.min_years and r.years_found < req.min_years:
            detail = f"about {r.years_found:.1f} years found for {req.min_years:g}+ required"
            info |= {"kind": "years_short", "years_found": r.years_found, "years_required": req.min_years}
        elif r.level == "listed":
            detail = "listed, but not shown in work or project experience"
            info |= {"kind": "listed"}
        elif r.level == "partial" and component_summary(r):
            detail = component_summary(r)
            info |= {"kind": "components", "components": component_lists(r)}
        elif r.level == "partial":
            related = sorted({c.matched for c in r.components if c.relation == "related" and c.matched})
            detail = f"not shown; related experience: {', '.join(related)}" if related else "only partly shown"
            info |= {"kind": "related", "related": related} if related else {"kind": "partly"}
        elif r.assessed_by == "model" and r.note:
            detail = r.note
            if r.note_code == "not_assessed":
                info |= {"kind": "not_assessed"}
            else:
                info |= {"kind": "model_note", "note": r.model_note, "unverified": r.note_code == "model_unverified"}
        else:
            detail = "not shown in the resume"
            info |= {"kind": "not_shown"}
        entries.append((f"{prefix}{req.text} ({detail})", info))
    return entries


def gaps_from_results(results: list[RequirementResult]) -> list[str]:
    return [text for text, _ in gap_entries(results)]


def mentions_not_only_negated(text: str, lines: list[Line]) -> bool:
    """Every known skill the text names has at least one non-negated mention
    in the resume. "No professional experience with React" doesn't support a
    bullet about React."""
    for mention in skills.find_mentions(text):
        if skills.kind(mention.canonical) == "domain":
            continue
        if find_evidence(lines, mention.canonical).full is None:
            return False
    return True


# A number of years in any output language ("5 years", "5 años", "5 שנות"),
# plus words that mean two years ("שנתיים"); see app.languages.
_YEARS_CLAIM_RE = YEARS_CLAIM_RE
_TWO_YEARS_RE = re.compile(r"(?<!\w)(?:" + "|".join(TWO_YEAR_WORDS) + r")(?!\w)") if TWO_YEAR_WORDS else None
YEARS_CLAIM_TOLERANCE = 0.5  # rounding: "5 years" for 4.6 computed years is fine


def years_claim_consistent(text: str, results: list[RequirementResult], overall_years: float) -> bool:
    """False if text claims more years than the resume's dates support: more
    than the whole dated career, or more than the computed years for a years
    requirement whose scope the text names (e.g. "4 years of Python backend"
    when the scorer found 0.0 years of backend Python). Keeps model-written
    strengths from contradicting the deterministic score and gaps."""
    claims = [float(m.group(1)) for m in _YEARS_CLAIM_RE.finditer(text)]
    if _TWO_YEARS_RE is not None and _TWO_YEARS_RE.search(text):
        claims.append(2.0)
    if not claims:
        return True
    claimed = max(claims)
    if claimed > overall_years + YEARS_CLAIM_TOLERANCE:
        return False
    mentioned = {m.canonical for m in skills.find_mentions(text)}
    for r in results:
        scope = r.requirement.years_scope
        if r.years_found is None or not scope:
            continue
        names_scope = all(mentioned & skills.satisfying_skills(s) for s in scope)
        if names_scope and claimed > r.years_found + YEARS_CLAIM_TOLERANCE:
            return False
    return True


def strength_supported(strength: str, lines: list[Line]) -> bool:
    """A strength may only name skills the resume demonstrates (or, for
    credentials, lists). Skills-list-only, related-only and negated skills
    don't count as strengths."""
    for mention in skills.find_mentions(strength):
        if skills.kind(mention.canonical) == "domain":
            continue
        found = find_evidence(lines, mention.canonical)
        if not found.full or found.full.level not in ("demonstrated", "credentialed"):
            return False
    return True
