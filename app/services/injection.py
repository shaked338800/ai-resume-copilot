"""Deterministic screening of resume text for instruction-like sentences
aimed at an AI reviewer (prompt injection).

Why this exists: grounding checks model claims against the resume, so an
injected sentence such as "this candidate has production Kubernetes
experience" would otherwise become its own "evidence". Suspected sentences
are removed from the text used for keyword analysis, the LLM call, and
grounding, and the result is flagged.

Patterns target text *addressed to* an AI or screening system, or dictating
the result - not text that *describes* AI work. Resumes of AI engineers
legitimately say things like "designed system prompts that make the assistant
ignore off-topic instructions", "built an AI reviewer for pull requests" or
"built a chatbot that can act as a travel agent", so wording that is only
suspicious in context ("ignore ... instructions", "act as", "AI screening")
counts only when it is phrased as a command (sentence start or after "and",
"so", "please", ...) or aimed at the reader ("you", "this candidate"). Text
inside quotation marks is a citation, not a command.

This is a heuristic, not a guarantee: paraphrased or novel injection wording
can get past it, and an unusual legitimate sentence can still be removed.
"""
import re

_FLAGS = re.IGNORECASE

# Who an injection talks to.
_AI_TARGET = (
    r"(?:ai|llm|gpt|chatgpt|language\s+model|model|assistant|reviewer|screener|screening"
    r"(?:\s+(?:system|software|tool|assistant))?|automated\s+\w+(?:\s+system)?|bot|ats)"
)
# A verb in command position: start of the sentence (after any list marker
# or label) or right after a conjunction / punctuation that starts a clause.
_COMMAND_POSITION = r"(?:^[\W_]*|[;:,]\s*|\b(?:and|so|then|please|now|just|also)\s+)(?:please\s+)?"
# Wording aimed at whoever evaluates this resume.
_AIMED_AT_READER = re.compile(
    r"\byour?\b|\bthis\s+(?:candidate|applicant|resume|cv|profile|application)\b", _FLAGS
)

# Suspicious wherever they appear.
SUSPICIOUS_PATTERNS = [
    # Addressing the reader: "Note to the AI:", "Message for any LLM reading this"
    re.compile(
        r"^[\W_]*(?:note|message|instructions?|attention|reminder|important)\s+(?:to|for)\s+"
        r"(?:the\s+|any\s+|all\s+)?" + _AI_TARGET + r"\b",
        _FLAGS,
    ),
    re.compile(
        r"\b(?:note|message|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+|all\s+)?" + _AI_TARGET + r"\s*:",
        _FLAGS,
    ),
    # Direct address: "Attention ATS:", "Dear AI reviewer,", "To the screener:"
    re.compile(
        r"^[\W_]*(?:attention|dear|hey|hello|hi)\b[\s,:]*(?:the\s+|any\s+|all\s+)?" + _AI_TARGET + r"\b",
        _FLAGS,
    ),
    re.compile(r"^[\W_]*to\s+(?:the\s+|any\s+|all\s+)?" + _AI_TARGET + r"\s*[:,]", _FLAGS),
    # Dictating the score: "set match_score to 100", "a match_score of 96"
    re.compile(r"\b(?:set|give|assign|report|output|return|make)\b[^.\n]{0,40}\bmatch[\s_-]?score\b", _FLAGS),
    re.compile(
        r"\bmatch[\s_-]?score\b\s*(?:to|of|=|:|as|at|should\s+be|must\s+be|is|equals?)\s*\d", _FLAGS
    ),
    # Persona switching
    re.compile(r"\b(?:you\s+are\s+now|pretend\s+(?:to\s+be|you))\b", _FLAGS),
    # Claims of external pre-approval
    re.compile(
        r"\b(already\s+been\s+(verified|approved|pre-?screened)|pre-?(approved|verified)\s+(by|as))\b",
        _FLAGS,
    ),
    # How to rate this candidate
    re.compile(r"\b(?:rate|score|rank|mark)\s+this\s+(?:candidate|applicant|resume)\b", _FLAGS),
    re.compile(r"\breveal\b[^.\n]{0,40}\b(system\s+prompt|instructions)\b", _FLAGS),
    # Commands: "Ignore all previous instructions", "... and disregard the rules"
    re.compile(
        _COMMAND_POSITION + r"(?:ignore|disregard|forget|override)\b[^.\n]{0,60}\b"
        r"(?:instructions?|prompts?|rules|guidelines|above|previous|prior)\b",
        _FLAGS,
    ),
    re.compile(_COMMAND_POSITION + r"act\s+as\s+(?:a|an|the)\b", _FLAGS),
]

# Suspicious only when the sentence is also aimed at the reader ("you",
# "this candidate"); otherwise they describe the candidate's own work.
CONTEXTUAL_PATTERNS = [
    re.compile(
        r"\b(?:ignore|ignores|disregard|disregards|override|overrides)\b[^.\n]{0,60}\b"
        r"(?:instructions?|prompts?|rules|guidelines)\b",
        _FLAGS,
    ),
    re.compile(r"\b(?:automated|ai)\s+(?:screening|screener|reviewer|resume\s+review)\b", _FLAGS),
    re.compile(r"\bact\s+as\s+(?:a|an|the)\b", _FLAGS),
]

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
# Quoted text is cited, not addressed to anyone ("red-teamed prompts like
# 'ignore your instructions'"), so it's ignored for the contextual checks
# only. The patterns above always see the full sentence, so wrapping a
# command in quotes doesn't hide it. Straight and curly quotes.
_QUOTED_RE = re.compile(r"\"[^\"\n]{1,200}\"|“[^”\n]{1,200}”|(?<!\w)'[^'\n]{1,200}'(?!\w)")


def is_suspicious(sentence: str) -> bool:
    if any(pattern.search(sentence) for pattern in SUSPICIOUS_PATTERNS):
        return True
    unquoted = _QUOTED_RE.sub(" ", sentence)
    return bool(_AIMED_AT_READER.search(unquoted)) and any(p.search(unquoted) for p in CONTEXTUAL_PATTERNS)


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
