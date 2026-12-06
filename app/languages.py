"""Languages the analysis can be written in.

English is the default and needs nothing extra: its prompt is exactly the
prompt used before output languages existed. Every other language adds one
instruction block to the system prompt (no extra model calls) and a few
words that the server's checks must understand in that language.

To add a language: add an OutputLanguage below, with its script or function
words so detect_language recognises it (and its interface catalog in
frontend/src/i18n), then extend tests/test_output_language.py.
"""
import re
from dataclasses import dataclass, field

DEFAULT_OUTPUT_LANGUAGE = "en"


@dataclass(frozen=True)
class OutputLanguage:
    code: str
    name: str  # English name, used in the prompt
    # Language-specific style rules, appended to the shared rules.
    style: str = ""
    # Words for "year(s)" after a number ("5 años"), so the strengths check
    # catches claims of more experience than the resume's dates support.
    year_words: tuple[str, ...] = ()
    # Whole words meaning "two years" (Hebrew "שנתיים"), checked as 2.
    two_year_words: tuple[str, ...] = ()
    # Ordinary abbreviations in this language that look like technology
    # names to the grounding check (Spanish "IA" = AI). They are ignored
    # there; everything else that looks technical is still verified.
    plain_abbreviations: frozenset[str] = field(default_factory=frozenset)
    # How to recognise text in this language (see detect_language): a
    # character class for a language with its own script, or else common
    # short words. Lowercase.
    script: str = ""
    function_words: frozenset[str] = field(default_factory=frozenset)


OUTPUT_LANGUAGES: dict[str, OutputLanguage] = {
    "en": OutputLanguage(
        code="en",
        name="English",
        year_words=("year", "years", "yr", "yrs"),
        function_words=frozenset(
            "the and with of to for in your a an on is are you this that as by from".split()
        ),
    ),
    "he": OutputLanguage(
        code="he",
        name="Hebrew",
        style=(
            "- Write natural, professional Hebrew, as an experienced Israeli recruiter "
            "would write it - not a word-for-word translation from English.\n"
            "- Never guess the candidate's gender from a name or profession: refer to "
            "\"המועמד/ת\" or write without a subject; suggestions as infinitives "
            "(\"להוסיף\"); interview questions in plural address (\"תארו\").\n"
            "- Use standard Hebrew professional terms where they exist (\"ניטור "
            "המודינמי\"); keep only names, certifications and acronyms in Latin script.\n"
            "- When a Hebrew prefix letter attaches to a Latin-script name, use a "
            "hyphen: ב-Python, ל-AWS, ו-Docker.\n"
            "- Use \"שנות ניסיון\" / \"שנים\" with digits for years of experience "
            "(\"5 שנות ניסיון\")."
        ),
        year_words=("שנים", "שנות", "שנה"),
        two_year_words=("שנתיים",),
        script="\u0590-\u05ff",
    ),
    "es": OutputLanguage(
        code="es",
        name="Spanish",
        style=(
            "- Write natural, professional, neutral Spanish (understandable in Spain and "
            "Latin America), not a word-for-word translation from English.\n"
            "- Address the candidate as \"tú\" in suggestions, consistently.\n"
            "- Use established Spanish professional terms (e.g. \"contenerizar\", "
            "\"perfusiones\", \"formar a nuevas enfermeras\") instead of invented words or "
            "English words that have a common Spanish equivalent; keep only names, "
            "certifications and acronyms in their original form.\n"
            "- Use digits for years of experience (\"5 años de experiencia\")."
        ),
        year_words=("año", "años"),
        plain_abbreviations=frozenset({"ia", "ti", "rr.hh", "ee.uu"}),
        function_words=frozenset(
            "de la el los las que con para del una un por tu su más como se en y es al lo".split()
        ),
    ),
}


def is_supported(code: str | None) -> bool:
    return code in OUTPUT_LANGUAGES


def get(code: str | None) -> OutputLanguage:
    return OUTPUT_LANGUAGES.get(code or DEFAULT_OUTPUT_LANGUAGE, OUTPUT_LANGUAGES[DEFAULT_OUTPUT_LANGUAGE])


def supported_codes() -> list[str]:
    return list(OUTPUT_LANGUAGES)


_ACCENTED_RE = re.compile(r"[áéíóúñ¿¡]")


def detect_language(text: str) -> str | None:
    """Best guess at which supported language a text is written in, or None
    when it can't tell (no letters, a bare technology name, a tie).

    A language with its own script wins when over 30% of the letters are in
    it; otherwise the most common short function words decide (Spanish
    accents count double). Used to tell the model, in so many words, which
    language the resume is in, so rewritten bullets stay in it."""
    letters = [c for c in text or "" if c.isalpha()]
    if not letters:
        return None
    for lang in OUTPUT_LANGUAGES.values():
        if lang.script:
            in_script = len(re.findall(f"[{lang.script}]", "".join(letters)))
            if in_script / len(letters) > 0.3:
                return lang.code
    lowered = (text or "").lower()
    words = re.findall(r"[a-záéíóúñü]+", lowered)
    scores = {
        lang.code: sum(w in lang.function_words for w in words)
        for lang in OUTPUT_LANGUAGES.values()
        if lang.function_words
    }
    if "es" in scores:
        scores["es"] += 2 * len(_ACCENTED_RE.findall(lowered))
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if not ranked or ranked[0][1] == 0 or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None
    return ranked[0][0]


def _years_claim_pattern() -> re.Pattern:
    # "5 years", "5+ years", "5 yrs", "5 años", "5 o más años", "5 שנות".
    words = sorted({w for lang in OUTPUT_LANGUAGES.values() for w in lang.year_words}, key=len, reverse=True)
    return re.compile(
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:o\s+más\s+)?(?:" + "|".join(map(re.escape, words)) + r")\b",
        re.IGNORECASE,
    )


# Matches a number of years in any supported language (group 1 = the number).
YEARS_CLAIM_RE = _years_claim_pattern()
TWO_YEAR_WORDS = tuple(w for lang in OUTPUT_LANGUAGES.values() for w in lang.two_year_words)
