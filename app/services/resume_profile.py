"""Deterministic resume structure: sections, roles, dates, years of
experience, negation, and evidence search for known skills.

Everything here is plain Python over the resume text, so the same resume and
reference date always give the same result.
"""
import datetime as dt
import re
from dataclasses import dataclass, field

from app.services import skills

# --- sections ---------------------------------------------------------------------

SECTION_HEADINGS = {
    "experience": r"(work |professional |relevant )?experience|employment( history)?|work history|career history",
    "projects": r"(personal |academic |side |selected )?projects",
    "skills": r"(technical |core )?skills|technologies|tech stack|tools|keywords|competencies",
    "education": r"education|academic background",
    "certifications": r"certifications?|licen[cs]es?( (and|&) certifications?)?|certificates?",
    "summary": r"summary|profile|about( me)?|objective",
}
_HEADING_RES = {name: re.compile(rf"^\s*({pattern})\s*:?\s*$", re.IGNORECASE) for name, pattern in SECTION_HEADINGS.items()}

# Where a mention appears determines how much it proves (see scoring.py).
DEMONSTRATION_SECTIONS = {"experience", "projects"}
_ACTION_VERB_RE = re.compile(
    r"\b(built|developed|implemented|designed|wrote|created|trained|analy[sz]ed|led|deployed|"
    r"maintained|evaluated|compared|fine-tuned|automated|migrated|operated|tested)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Line:
    index: int
    text: str
    section: str  # header | experience | projects | skills | education | certifications | summary | other


def split_sections(resume_text: str) -> list[Line]:
    lines, section = [], "header"
    for index, raw in enumerate((resume_text or "").splitlines()):
        text = raw.strip()
        heading = next((name for name, rx in _HEADING_RES.items() if rx.match(text)), None)
        if heading:
            section = heading
            continue
        if text and len(text) <= 40 and text.isupper() and not any(c.isdigit() for c in text):
            section = "other"  # an unrecognized ALL-CAPS heading
            continue
        if text:
            lines.append(Line(index, text, section))
    return lines


def line_demonstrates(line: Line) -> bool:
    """Experience and project lines show use of a skill. Education lines do
    too when they describe work (a thesis or coursework project), so academic
    projects are treated like personal and professional ones."""
    if line.section in DEMONSTRATION_SECTIONS:
        return True
    return line.section == "education" and bool(_ACTION_VERB_RE.search(line.text))


# --- negation ---------------------------------------------------------------------

# "never used X", "no (professional) experience with X", "not familiar with X",
# "without any X experience". A cue only negates when followed by an
# experience word, so "with no downtime using Kubernetes" is not negation.
_NEGATION_RE = re.compile(
    r"\b(never|no|not|without|lack(?:s|ing)?)\b"
    r"(?:\s+\w+){0,3}?\s+"
    r"(used|worked|experience|exposure|familiar|knowledge|hands-on|touched|professional)\b",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(r"[;.]|\s+-\s+|,\s+(?:but|and)\s+")


def negated_mentions(line_text: str) -> set[str]:
    """Canonical skills that the line explicitly says the candidate lacks."""
    negated = set()
    for clause in _CLAUSE_SPLIT_RE.split(line_text):
        cue = _NEGATION_RE.search(clause)
        if not cue:
            continue
        for mention in skills.find_mentions(clause[cue.start():]):
            negated.add(mention.canonical)
    return negated


# --- dates and experience -----------------------------------------------------------

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_DATE = r"(?:(?P<{p}mon>[A-Za-z]{{3,9}})\.?\s+)?(?:(?P<{p}mm>\d{{1,2}})/)?(?P<{p}year>(?:19|20)\d{{2}})(?:-(?P<{p}mm2>\d{{2}}))?"
_RANGE_RE = re.compile(
    _DATE.format(p="s") + r"\s*(?:-|–|—|to)\s*(?:(?P<present>present|current|now|today)|" + _DATE.format(p="e") + r")",
    re.IGNORECASE,
)


@dataclass
class Role:
    header: str
    start: dt.date
    end: dt.date
    text: str  # header + bullets, used to scope experience to a skill/domain
    ambiguous: bool  # a month was missing, so the range was shortened


@dataclass
class ExperienceProfile:
    reference_date: dt.date
    roles: list[Role] = field(default_factory=list)
    undated_roles: int = 0
    notes: list[str] = field(default_factory=list)


def _month(match, prefix) -> int | None:
    name = match.group(f"{prefix}mon")
    if name and name[:3].lower() in _MONTHS:
        return _MONTHS[name[:3].lower()]
    for key in (f"{prefix}mm", f"{prefix}mm2"):
        value = match.group(key)
        if value and 1 <= int(value) <= 12:
            return int(value)
    return None


def _parse_range(text: str, reference: dt.date) -> tuple[dt.date, dt.date, bool] | None:
    """Conservative: a year without a month starts in December and ends in
    January of that year, and an end month counts up to its first day, so
    ambiguity can only shorten the counted period."""
    match = _RANGE_RE.search(text)
    if not match:
        return None
    start_year = int(match.group("syear"))
    start_month = _month(match, "s")
    ambiguous = start_month is None
    start = dt.date(start_year, start_month or 12, 1)
    if match.group("present"):
        end = reference
    else:
        end_month = _month(match, "e")
        ambiguous = ambiguous or end_month is None
        end_year = int(match.group("eyear"))
        end = dt.date(end_year, end_month or 1, 1)
    end = min(end, reference)
    if end <= start:
        return start, start, True
    return start, end, ambiguous


def build_experience(lines: list[Line], reference: dt.date) -> ExperienceProfile:
    """Roles are the dated lines of the experience section; following lines
    belong to that role until the next dated line or section change. Projects
    and education are not counted as professional experience."""
    profile = ExperienceProfile(reference_date=reference)
    current: Role | None = None
    for line in lines:
        if line.section != "experience":
            current = None
            continue
        parsed = _parse_range(line.text, reference)
        if parsed:
            start, end, ambiguous = parsed
            current = Role(line.text, start, end, line.text, ambiguous)
            profile.roles.append(current)
        elif current is not None:
            current.text += "\n" + line.text
        elif line.text and not line.text.startswith(("-", "•", "*")):
            profile.undated_roles += 1
    if profile.undated_roles:
        profile.notes.append(f"{profile.undated_roles} experience line(s) without parseable dates were not counted.")
    if any(r.ambiguous for r in profile.roles):
        profile.notes.append("Some dates had no month; ranges were shortened (conservative).")
    return profile


def merged_years(roles: list[Role]) -> float:
    """Total years covered by the roles, counting overlapping periods once."""
    intervals = sorted((r.start, r.end) for r in roles if r.end > r.start)
    total_days, current_start, current_end = 0, None, None
    for start, end in intervals:
        if current_end is None or start > current_end:
            if current_end is not None:
                total_days += (current_end - current_start).days
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        total_days += (current_end - current_start).days
    return round(total_days / 365.25, 2)


def role_matches_scope(role: Role, scope: set[str]) -> bool:
    """A role counts toward "N years of <scope>" if it mentions every scope
    group: domains (backend, ICU, ...) and technologies are separate groups,
    and within a group any satisfying skill counts. A domain is also shown by
    enough domain-typical skills in the role (skills.DOMAIN_EVIDENCE), so a
    "Software Engineer" role building FastAPI services on PostgreSQL counts as
    backend work. Roles without such evidence still don't count: years are
    never credited to a domain just because they're employment years."""
    found = {m.canonical for m in skills.find_mentions(role.text)}
    domains = {s for s in scope if skills.kind(s) == "domain"}
    techs = scope - domains
    domain_ok = not domains or any(
        found & skills.satisfying_skills(d) or skills.domain_evidenced(d, found) for d in domains
    )
    tech_ok = not techs or any(found & skills.satisfying_skills(t) for t in techs)
    return domain_ok and tech_ok


def scoped_years(profile: ExperienceProfile, scope: set[str]) -> tuple[float, int]:
    roles = [r for r in profile.roles if not scope or role_matches_scope(r, scope)]
    return merged_years(roles), len(roles)


# --- evidence search ------------------------------------------------------------------


@dataclass(frozen=True)
class Evidence:
    level: str  # demonstrated | credentialed | listed | negated | none
    relation: str | None  # exact | member | related
    quote: str = ""
    section: str = ""
    matched: str = ""  # canonical skill found in the resume


_LEVEL_RANK = {"demonstrated": 4, "credentialed": 4, "listed": 2, "negated": 1, "none": 0}


@dataclass(frozen=True)
class EvidenceSet:
    full: Evidence | None  # exact, alias or member match
    related: Evidence | None  # related technology only
    negated: Evidence | None  # explicit "never used X"


def find_evidence(lines: list[Line], required: str) -> EvidenceSet:
    """Best resume evidence for one required canonical skill, kept separate by
    relationship so the scorer can apply the right credit to each. A line
    that negates the skill never counts as positive evidence."""
    is_credential = skills.kind(required) == "credential"
    best = {"full": None, "related": None}
    negated = None
    for line in lines:
        negated_here = negated_mentions(line.text)
        for mention in skills.find_mentions(line.text):
            rel = skills.relation(required, mention.canonical)
            if rel is None:
                continue
            if mention.canonical in negated_here:
                negated = negated or Evidence("negated", rel, line.text, line.section, mention.canonical)
                continue
            if is_credential:
                level = "credentialed"
            else:
                level = "demonstrated" if line_demonstrates(line) else "listed"
            slot = "related" if rel == "related" else "full"
            if best[slot] is None or _LEVEL_RANK[level] > _LEVEL_RANK[best[slot].level]:
                best[slot] = Evidence(level, rel, line.text, line.section, mention.canonical)
    return EvidenceSet(best["full"], best["related"], negated)


def line_for_quote(lines: list[Line], quote: str) -> Line | None:
    """The resume line a verified quote comes from (first fragment match)."""
    norm = lambda s: re.sub(r"\s+", " ", s or "").strip().lower()  # noqa: E731
    target = norm(quote).strip(" .\"'")[:60]
    if not target:
        return None
    for line in lines:
        if target in norm(line.text):
            return line
    return None
