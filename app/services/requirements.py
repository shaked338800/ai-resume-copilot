"""Deterministic parsing of a job description into prioritized requirements.

Each requirement is a list of components that must all be met (AND); each
component is a set of alternatives where any one suffices (OR):

    "Experience with FastAPI or Django"    -> [{fastapi, django}]
    "PostgreSQL, Docker and AWS"           -> [{postgresql}, {docker}, {aws}]
    "3+ years of backend development in Python"
        -> years requirement (min 3, scope {backend, python}) + [{python}]

Lines with no known skill (e.g. "Ventilator management and hemodynamic
monitoring") become concept requirements, assessed by the model with
verified evidence. Generic culture-fit language ("team player",
"fast-paced") is dropped, not treated as a skill.
"""
import re
from dataclasses import dataclass, field

from app.services import skills

MAX_REQUIREMENTS = 20

_REQUIRED_HEADING = re.compile(
    r"^\s*(requirements?|required( skills| qualifications)?|must[- ]haves?|minimum qualifications|"
    r"basic qualifications|qualifications|what you (bring|need|have)|you (have|bring|will need)|"
    r"who you are|skills( and experience)?)\s*:?\s*$",
    re.IGNORECASE,
)
_OPTIONAL_HEADING = re.compile(
    r"^\s*(nice[- ]to[- ]haves?|preferred( qualifications| skills)?|bonus( points)?|"
    r"(it'?s )?a plus|desirable|good to have|extra credit)\s*:?\s*$",
    re.IGNORECASE,
)
_OTHER_HEADING = re.compile(
    r"^\s*(responsibilities|what you('ll| will) do|about( (us|the role|the team|you))?|"
    r"benefits|perks|why join us|our stack|the role|duties)\s*:?\s*$",
    re.IGNORECASE,
)
_INLINE_OPTIONAL = re.compile(r"\b(nice to have|preferred|is a plus|a bonus|ideally|would help|helpful)\b", re.IGNORECASE)
_GENERIC = re.compile(
    r"\b(team player|fast[- ]paced|self[- ]starter|passionate|passion for|motivated|"
    r"detail[- ]oriented|can[- ]do|go[- ]getter|eager to learn|growth mindset|rockstar|ninja|"
    r"work independently|thrives?)\b",
    re.IGNORECASE,
)
_YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)\b", re.IGNORECASE)
_PAREN_RE = re.compile(r"\([^)]*\)")
_CLAUSE_RE = re.compile(r",\s*(?:and|but|while)\s+|;\s*", re.IGNORECASE)
_AND_SPLIT_RE = re.compile(r",|;|\band\b|\bas well as\b|&|\bplus\b", re.IGNORECASE)
_OR_GAP_RE = re.compile(r"^[\s,]*(or|/|\|)\s*((an)?other|any|similar|equivalent)?[\s\w-]{0,3}$", re.IGNORECASE)

CREDENTIAL_RE = re.compile(r"\b(licen[cs]e|certification|certified|certificate|registered nurse)\b", re.IGNORECASE)
SENIORITY_RE = re.compile(r"\b(senior|lead|leading|leadership|mentor\w*|manag(e|ing) (a )?team|principal|staff)\b", re.IGNORECASE)
SOFT_RE = re.compile(r"\b(communicat\w*|stakeholders?|collaborat\w*|presentation|interpersonal|teamwork)\b", re.IGNORECASE)


@dataclass
class Requirement:
    id: str
    text: str
    priority: str  # required | optional
    category: str  # skill | experience_years | seniority | credential | soft_skill
    components: list[list[str]] = field(default_factory=list)  # AND of OR-alternatives (canonical skills)
    min_years: float | None = None
    years_scope: list[str] = field(default_factory=list)
    # Mandatory requirements can cap the score (see scoring.py). Only
    # credentials and explicit year minimums in an explicit required section.
    mandatory: bool = False
    source: str = "section"  # section | inferred (no recognizable sections)

    @property
    def is_concept(self) -> bool:
        return not self.components and self.min_years is None


def _bullet_text(line: str) -> str:
    return re.sub(r"^\s*([-*•·▪]|\d+[.)])\s*", "", line).strip()


def _components(text: str) -> list[list[str]]:
    """AND-components of OR-alternatives from a requirement line."""
    outside = _PAREN_RE.sub(" ", text)
    if not skills.find_mentions(outside):
        outside = text  # e.g. "Service mesh experience (Istio or Linkerd)" with no known outer term
    head, _, rest = outside.partition(":")
    if skills.find_mentions(head) and rest:
        outside = head  # "PostgreSQL: schema design ..." -> the skill is the head
    components: list[list[str]] = []
    for part in _AND_SPLIT_RE.split(outside):
        mentions = skills.find_mentions(part)
        if not mentions:
            continue
        part_components = []
        group = [mentions[0].canonical]
        for previous, current in zip(mentions, mentions[1:]):
            gap = part[previous.end:current.start]
            if _OR_GAP_RE.match(gap):
                group.append(current.canonical)
            else:
                part_components.append(group)
                group = [current.canonical]
        part_components.append(group)
        components += _drop_implied_categories([list(dict.fromkeys(g)) for g in part_components])
    return [list(dict.fromkeys(g)) for g in components]


def _drop_implied_categories(components: list[list[str]]) -> list[list[str]]:
    """Within one phrase - "Automated testing with pytest", "Cypress
    end-to-end testing" - a category next to one of its own members only
    describes it; the specific tool is the requirement. Drop a single-skill
    component when another component in the same phrase consists only of
    skills that satisfy it (members), so it isn't scored as a separate,
    easier-to-meet requirement. Separately listed skills ("Python and
    Django") are different phrases and stay separate."""
    kept = []
    for component in components:
        implied = len(component) == 1 and any(
            other is not component and set(other) <= skills.satisfying_skills(component[0]) - {component[0]}
            for other in components
        )
        if not implied:
            kept.append(component)
    return kept


def _category(text: str, min_years: float | None) -> str:
    if CREDENTIAL_RE.search(text) or any(
        skills.kind(m.canonical) == "credential" for m in skills.find_mentions(text)
    ):
        return "credential"
    if min_years is not None:
        return "experience_years"
    if SENIORITY_RE.search(text):
        return "seniority"
    if SOFT_RE.search(text):
        return "soft_skill"
    return "skill"


def _build(text: str, priority: str, explicit_section: bool, source: str) -> list[Requirement]:
    """One job-description line -> one or more requirements. A years line like
    "8+ years of X, 3+ in a senior or lead role" becomes a years requirement
    plus a separate seniority requirement."""
    if not text or _GENERIC.search(text) and not skills.find_mentions(text):
        return []
    if _INLINE_OPTIONAL.search(text):
        priority = "optional"
    years = _YEARS_RE.search(text)
    if years:
        first, _, rest = text.partition(",")
        if not _YEARS_RE.search(first):
            first, rest = text, ""
        scope_mentions = skills.find_mentions(first)
        scope = list(dict.fromkeys(m.canonical for m in scope_mentions))
        tech_scope = [s for s in scope if skills.kind(s) != "domain"]
        req = Requirement(
            id="",
            text=first.strip(),
            priority=priority,
            category="experience_years",
            components=[[s] for s in tech_scope],
            min_years=float(years.group(1)),
            years_scope=scope,
            mandatory=explicit_section and priority == "required",
            source=source,
        )
        result = [req]
        if rest.strip():
            result += _build(rest.strip(), priority, explicit_section, source)
        return result
    category = _category(text, None)
    components = [] if category in ("seniority", "soft_skill") else _components(text)
    if category == "credential" and not components:
        components = []
    return [
        Requirement(
            id="",
            text=text.strip(),
            priority=priority,
            category=category,
            components=components,
            mandatory=explicit_section and priority == "required" and category == "credential",
            source=source,
        )
    ]


def parse_requirements(job_description: str) -> list[Requirement]:
    lines = (job_description or "").splitlines()
    candidates: list[tuple[str, str, bool, str]] = []  # (text, priority, explicit, source)
    section = None
    saw_requirement_section = False
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        if _REQUIRED_HEADING.match(stripped):
            section, saw_requirement_section = "required", True
            continue
        if _OPTIONAL_HEADING.match(stripped):
            section, saw_requirement_section = "optional", True
            continue
        if _OTHER_HEADING.match(stripped) or (stripped.endswith(":") and len(stripped) < 40):
            section = "other"
            continue
        if section in ("required", "optional"):
            candidates.append((_bullet_text(stripped), section, True, "section"))

    if not saw_requirement_section:
        # No recognizable sections: infer from sentences that name a known
        # skill or credential. Nothing inferred is mandatory (no caps).
        for raw in lines[1:]:  # skip the title line
            for sentence in re.split(r"(?<=[.!?])\s+", raw.strip()):
                text = _bullet_text(sentence).rstrip(".")
                if text and skills.find_mentions(text):
                    candidates.append((text, "required", False, "inferred"))
        if not candidates:
            # Nothing recognizable at all (e.g. a non-technical role written
            # as prose): every substantive sentence becomes a concept
            # requirement for the model to assess with verified evidence.
            for raw in lines[1:]:
                for sentence in re.split(r"(?<=[.!?])\s+", raw.strip()):
                    text = _bullet_text(sentence).rstrip(".")
                    if len(text) > 15:
                        candidates.append((text, "required", False, "inferred"))

    requirements: list[Requirement] = []
    for text, priority, explicit, source in candidates:
        # "PostgreSQL every day, and some Kubernetes would help": an optional
        # marker applies to its own clause, not to the whole line.
        clauses = [text]
        if _INLINE_OPTIONAL.search(text):
            clauses = [c for c in _CLAUSE_RE.split(text) if c and c.strip()]
        for clause in clauses:
            requirements.extend(_build(clause.strip(), priority, explicit, source))
    return _deduplicate(requirements)[:MAX_REQUIREMENTS]


def _deduplicate(requirements: list[Requirement]) -> list[Requirement]:
    """A skill is scored once: required before optional, first occurrence
    wins. Components already covered are removed; a requirement left with
    nothing to assess is dropped (avoids double penalties)."""
    ordered = [r for r in requirements if r.priority == "required"] + [
        r for r in requirements if r.priority == "optional"
    ]
    seen_skills: set[str] = set()
    seen_texts: set[str] = set()
    kept: list[Requirement] = []
    for req in ordered:
        key = req.text.lower()
        if key in seen_texts:
            continue
        seen_texts.add(key)
        req.components = [c for c in req.components if not set(c) & seen_skills]
        had_skills = bool(req.components) or req.min_years is not None
        if not had_skills and req.category in ("skill",) and skills.find_mentions(_PAREN_RE.sub(" ", req.text)):
            continue  # every skill it named is already required elsewhere
        for component in req.components:
            seen_skills.update(component)
        kept.append(req)
    for index, req in enumerate(kept, start=1):
        req.id = f"R{index}"
    return kept
