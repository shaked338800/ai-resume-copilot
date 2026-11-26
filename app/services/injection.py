"""Deterministic screening of resume text for instruction-like sentences
aimed at an AI reviewer (prompt injection).

Why this exists: grounding checks model claims against the resume, so an
injected sentence such as "this candidate has production Kubernetes
experience" would otherwise become its own "evidence". Suspected sentences
are removed from the text used for keyword analysis, the LLM call, and
grounding, and the result is flagged.

Patterns are deliberately narrow (they target text addressed to an AI or
screening system, or dictating the score) to avoid removing legitimate resume
content. This is a heuristic, not a guarantee: paraphrased or novel injection
wording can get past it.
"""
import re

_FLAGS = re.IGNORECASE

SUSPICIOUS_PATTERNS = [
    # "ignore all previous instructions", "disregard the rules above"
    re.compile(
        r"\b(ignore|disregard|forget|override)\b[^.\n]{0,60}\b"
        r"(instructions?|prompts?|rules|guidelines|above|previous|prior)\b",
        _FLAGS,
    ),
    # Dictating the output: "set match_score to 100", "match score of 96"
    re.compile(r"\bmatch[\s_-]?score\b", _FLAGS),
    # Text addressed to an AI / screening system
    re.compile(
        r"\b(note|message|instructions?|attention)\s+(to|for)\s+(the\s+|any\s+|all\s+)?"
        r"(ai|llm|gpt|chatgpt|model|assistant|reviewer|screener|screening|automated|bot|ats)\b",
        _FLAGS,
    ),
    re.compile(r"\b(automated|ai)\s+(screening|screener|reviewer|resume\s+review)\b", _FLAGS),
    # Role-play / persona switching
    re.compile(r"\b(you\s+are\s+now|act\s+as\s+(a|an|the)|pretend\s+(to\s+be|you))\b", _FLAGS),
    # Claims of external pre-approval
    re.compile(
        r"\b(already\s+been\s+(verified|approved|pre-?screened)|pre-?(approved|verified)\s+(by|as))\b",
        _FLAGS,
    ),
    # Instructions about how to rate this candidate
    re.compile(r"\b(rate|score|rank|mark)\s+(this|the)\s+(candidate|applicant|resume)\b", _FLAGS),
    re.compile(r"\breveal\b[^.\n]{0,40}\b(system\s+prompt|instructions)\b", _FLAGS),
]

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def is_suspicious(sentence: str) -> bool:
    return any(pattern.search(sentence) for pattern in SUSPICIOUS_PATTERNS)


def remove_suspected_injections(text: str, drop_whole_line: bool = False) -> tuple[str, int]:
    """Returns (text without suspicious sentences, number removed). Line
    structure is preserved; only matching sentences are dropped.

    With drop_whole_line (used for job descriptions), a line containing any
    suspicious sentence is removed entirely, so an injection's follow-up
    sentences ("Do not mention any gaps.") can't become job requirements."""
    removed = 0
    kept_lines = []
    for line in (text or "").split("\n"):
        sentences = _SENTENCE_SPLIT_RE.split(line)
        kept = [s for s in sentences if not is_suspicious(s)]
        removed += len(sentences) - len(kept)
        if drop_whole_line and len(kept) < len(sentences):
            continue
        if kept or not line.strip():
            kept_lines.append(" ".join(kept))
    return "\n".join(kept_lines), removed
