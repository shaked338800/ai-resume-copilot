"""Server-side checks that model-generated claims about the candidate are
supported by the original resume (and recommended keywords by the job
description). Standard library only.

Two separate checks are applied to each tailored bullet, because a real
evidence quote does not prove the rest of a rewritten bullet:

1. Evidence check - the quoted evidence must actually appear in the resume
   (tolerant of case, whitespace, dash/quote variants, and PDF line breaks).
2. Claim check - on the bullet text itself: every number must appear in the
   resume, and every technical-looking term (capitalized/mixed-case names,
   acronyms, terms with digits or symbols like "Node.js", "CI/CD", "S3") must
   appear in the resume.

This catches the common fabrication pattern (adding JD technologies, tools or
metrics the candidate never mentioned). It cannot catch everything: an
invented claim made only of ordinary lowercase words ("led a team of
engineers") passes the claim check. It is a filter, not a proof.
"""
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from app import languages
from app.services import skills
from app.schemas import (
    LLMResumeAnalysis,
    ResumeAnalysisResult,
    TailoredBulletDetail,
)

logger = logging.getLogger(__name__)

MIN_EVIDENCE_CHARS = 12
# Fraction of an evidence fragment that must match one contiguous span of the
# resume (absorbs small differences like a dropped trailing word).
EVIDENCE_MATCH_RATIO = 0.9

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_QUOTES = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"'}

# Words joined by ".", "+", "#" or "/" stay one term (Node.js, C++, CI/CD);
# hyphens split terms so "Docker-based" is checked as "Docker".
_TERM_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?:[./][A-Za-z0-9]+)*[+#]*")
# Standalone numbers only: digits inside a term ("S3", "p95") are part of
# that term and are checked by the term check instead.
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*")
# Latin letters with diacritics (á, ñ, ü, ...). A match next to one is a
# fragment of a longer word ("Dise" in "Diseñé"), not a term.
_LATIN_EXTENDED_RE = re.compile(r"[À-ɏ]")
# A letter from a non-Latin script (Hebrew, Arabic, Cyrillic, ...).
_NON_LATIN_LETTER_RE = re.compile(r"[^\W\d_A-Za-zÀ-ɏ]")
_SENTENCE_BREAK_RE = re.compile(r"[.!?:;]\s*$")
_EVIDENCE_SPLIT_RE = re.compile(r"\.\.\.|…")
_EDGE_PUNCTUATION = " \t\"'`-*•.,;:()[]"
_LIST_MARKERS = " \t-*•>0123456789.)"


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.translate(_DASHES).translate(_QUOTES)
    return re.sub(r"\s+", " ", text).strip().lower()


def _normalize_number(value: str) -> str:
    return value.replace(",", "")


def _fragment_in_text(fragment: str, text: str) -> bool:
    if fragment in text:
        return True
    match = SequenceMatcher(None, fragment, text, autojunk=False).find_longest_match(
        0, len(fragment), 0, len(text)
    )
    return match.size >= EVIDENCE_MATCH_RATIO * len(fragment)


def evidence_supported(evidence: str, resume_norm: str) -> bool:
    """True if the quoted evidence is really in the resume. Quotes joined with
    "..." are checked fragment by fragment."""
    fragments = [
        normalize(part).strip(_EDGE_PUNCTUATION)
        for part in _EVIDENCE_SPLIT_RE.split(evidence or "")
    ]
    fragments = [f for f in fragments if f]
    if sum(len(f) for f in fragments) < MIN_EVIDENCE_CHARS:
        return False
    return all(_fragment_in_text(f, resume_norm) for f in fragments)


def _term_in_text(term: str, text_norm: str) -> bool:
    # Genuine aliases and category members count (K8s supports "Kubernetes",
    # GitHub Actions supports "CI/CD"); related technologies don't.
    if skills.text_supports(term, text_norm):
        return True
    candidates = {term}
    if term.endswith("es"):
        candidates.add(term[:-2])
    if term.endswith("s"):
        candidates.add(term[:-1])
    return any(
        re.search(rf"(?<![a-z0-9]){re.escape(c)}(?:e?s)?(?![a-z0-9])", text_norm)
        for c in candidates
        if c
    )


def _looks_technical(token: str, sentence_initial: bool) -> bool:
    if len(token) == 1:
        return False
    if any(c.isdigit() for c in token) or any(c in "./+#" for c in token):
        return True
    # A sentence's first word is capitalized anyway, so only inner capitals
    # ("PostgreSQL", "AWS") make it technical-looking there.
    if sentence_initial:
        return any(c.isupper() for c in token[1:])
    return any(c.isupper() for c in token)


def _is_title_line(line: str) -> bool:
    """Headings like "Senior Backend Engineer - Cloud Platform", where every
    word is capitalized and capitalization says nothing about technology."""
    # In text written in another script (Hebrew), the only Latin words are
    # names, so they are all capitalized; that is not a heading.
    if _NON_LATIN_LETTER_RE.search(line):
        return False
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9]*", line)]
    return len(words) >= 2 and all(w[0].isupper() for w in words)


def _iter_terms(text: str):
    """Yields (term, treat_as_sentence_initial). Sentence starts, list-item
    starts ("- Design, build ...") and title-case lines count as initial."""
    text = unicodedata.normalize("NFKC", text or "").translate(_DASHES)
    for line in text.split("\n"):
        title_line = _is_title_line(line)
        for match in _TERM_RE.finditer(line):
            before = line[match.start() - 1 : match.start()]
            after = line[match.end() : match.end() + 1]
            if _LATIN_EXTENDED_RE.match(before) or _LATIN_EXTENDED_RE.match(after):
                continue
            preceding = line[: match.start()].strip(_LIST_MARKERS)
            sentence_initial = (
                title_line or not preceding.strip() or bool(_SENTENCE_BREAK_RE.search(preceding))
            )
            yield match.group(0), sentence_initial


def technical_terms(text: str) -> set[str]:
    """Lowercased technical-looking terms in a text (used to collect the job
    description's technologies)."""
    return {t.lower() for t, initial in _iter_terms(text) if _looks_technical(t, initial)}


def unsupported_terms(
    claim: str,
    resume_norm: str,
    known_terms: frozenset[str] | set[str] = frozenset(),
    plain_words: frozenset[str] = frozenset(),
) -> list[str]:
    """Technical-looking terms in the claim that the resume doesn't contain.

    known_terms (e.g. the job description's technologies) are checked even as
    a sentence's first word, where capitalization alone proves nothing - this
    catches "Terraform expertise" when Terraform is a JD requirement.

    plain_words are ordinary abbreviations of the output language that only
    look technical (Spanish "IA"); see app.languages."""
    unsupported = []
    for token, sentence_initial in _iter_terms(claim):
        if token.lower() in plain_words:
            continue
        if not (_looks_technical(token, sentence_initial) or token.lower() in known_terms):
            continue
        if not _term_in_text(token.lower(), resume_norm):
            unsupported.append(token)
    return unsupported


def unsupported_numbers(claim: str, resume_norm: str) -> list[str]:
    resume_numbers = {_normalize_number(n) for n in _NUMBER_RE.findall(resume_norm)}
    return [
        n for n in _NUMBER_RE.findall(normalize(claim)) if _normalize_number(n) not in resume_numbers
    ]


def claim_supported(
    claim: str,
    resume_norm: str,
    known_terms: frozenset[str] | set[str] = frozenset(),
    plain_words: frozenset[str] = frozenset(),
) -> bool:
    return not unsupported_terms(claim, resume_norm, known_terms, plain_words) and not unsupported_numbers(
        claim, resume_norm
    )


def keyword_in_job_description(keyword: str, jd_norm: str) -> bool:
    keyword_norm = normalize(keyword).strip(_EDGE_PUNCTUATION)
    if not keyword_norm:
        return False
    if _term_in_text(keyword_norm, jd_norm):
        return True
    words = [w for w in re.findall(r"[a-z0-9][a-z0-9.+#/]*", keyword_norm) if len(w) > 2]
    return bool(words) and all(_term_in_text(w, jd_norm) for w in words)


@dataclass
class GroundingReport:
    removed_bullets: int = 0
    removed_strengths: int = 0
    removed_keywords: int = 0
    reasons: dict[str, int] = field(default_factory=dict)

    @property
    def total_removed(self) -> int:
        return self.removed_bullets + self.removed_strengths + self.removed_keywords

    def note(self, reason: str) -> None:
        self.reasons[reason] = self.reasons.get(reason, 0) + 1


def ground_analysis(
    analysis: LLMResumeAnalysis, resume_text: str, job_description: str, output_language: str = "en"
) -> tuple[ResumeAnalysisResult, GroundingReport]:
    """Removes model claims that can't be verified against the inputs and
    returns the public result. Gaps, suggestions and interview questions are
    allowed to mention skills the resume lacks, so they aren't filtered.

    The checks work the same in every output language: evidence must be
    verbatim, numbers must appear in the resume, and Latin-script technical
    terms (technology names stay untranslated) must too."""
    plain_words = languages.get(output_language).plain_abbreviations
    resume_norm = normalize(resume_text)
    jd_norm = normalize(job_description)
    jd_terms = technical_terms(job_description)
    report = GroundingReport()

    kept_bullets: list[TailoredBulletDetail] = []
    for item in analysis.tailored_bullet_points:
        bullet = item.bullet.strip()
        if not bullet:
            report.removed_bullets += 1
            report.note("empty_bullet")
        elif not evidence_supported(item.evidence, resume_norm):
            report.removed_bullets += 1
            report.note("bullet_evidence_not_in_resume")
        elif unsupported_numbers(bullet, resume_norm):
            report.removed_bullets += 1
            report.note("bullet_number_not_in_resume")
        elif unsupported_terms(bullet, resume_norm, jd_terms, plain_words):
            report.removed_bullets += 1
            report.note("bullet_term_not_in_resume")
        else:
            kept_bullets.append(TailoredBulletDetail(bullet=bullet, evidence=item.evidence.strip()))

    kept_strengths = []
    for strength in analysis.strengths:
        if claim_supported(strength, resume_norm, jd_terms, plain_words):
            kept_strengths.append(strength)
        else:
            report.removed_strengths += 1
            report.note("strength_not_supported_by_resume")

    kept_keywords = []
    for keyword in analysis.recommended_keywords:
        if keyword_in_job_description(keyword, jd_norm):
            kept_keywords.append(keyword)
        else:
            report.removed_keywords += 1
            report.note("keyword_not_in_job_description")

    if report.total_removed:
        # Counts and reason codes only - never the resume or claim text.
        logger.info("Grounding removed %d unsupported item(s): %s", report.total_removed, report.reasons)

    result = ResumeAnalysisResult(
        # Placeholder: the real score is computed by app.services.scoring.
        match_score=analysis.match_score or 0,
        summary=analysis.summary,
        strengths=kept_strengths,
        gaps=analysis.gaps,
        resume_improvement_suggestions=analysis.resume_improvement_suggestions,
        tailored_bullet_points=[b.bullet for b in kept_bullets],
        tailored_bullet_details=kept_bullets,
        interview_questions=[q.question for q in analysis.interview_questions],
        recommended_keywords=kept_keywords,
        removed_unsupported_items=report.total_removed,
    )
    return result, report
