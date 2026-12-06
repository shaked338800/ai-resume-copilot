"""Output languages (Phase 2B): the model writes its prose in the requested
language while quotes, keywords, technology names, scoring and every check
work as in English. English requests are unchanged. Synthetic data only; all
model calls are mocked."""
import datetime as dt
import io
import json

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app import languages
from app.main import app
from app.prompts.resume_analysis_prompt import build_messages, language_instructions
from app.services import ai_service
from app.services.grounding import claim_supported, normalize, unsupported_terms
from app.services.resume_profile import build_experience, split_sections
from app.services.requirements import parse_requirements
from app.services.scoring import score_requirements, years_claim_consistent

REF = dt.date(2026, 11, 25)

RESUME = "\n".join([
    "EXPERIENCE",
    "Backend Engineer, Acme (Jan 2023 - Present)",
    "- Built FastAPI services in Python on PostgreSQL serving 2M requests/day",
    "- Deployed services with Docker",
    "SKILLS",
    "Python, FastAPI, PostgreSQL, Docker",
])
JD = "\n".join([
    "Requirements:",
    "- 3+ years of Python",
    "- FastAPI",
    "- Kubernetes",
    "- Strong communication skills",
])


# --- language registry -------------------------------------------------------------


def test_registry_has_the_three_languages_and_english_is_default():
    assert languages.supported_codes() == ["en", "he", "es"]
    assert languages.DEFAULT_OUTPUT_LANGUAGE == "en"
    assert languages.get(None).code == "en" and languages.get("xx").code == "en"
    assert not languages.is_supported("fr") and not languages.is_supported("")


# --- prompt ------------------------------------------------------------------------


def test_english_prompt_is_unchanged_by_the_language_option():
    args = (RESUME, JD, [{"id": "R1"}], {"total_years": 3}, [])
    assert build_messages(*args) == build_messages(*args, output_language="en")
    assert "OUTPUT LANGUAGE" not in build_messages(*args)[0]["content"]
    assert language_instructions("en") == ""


@pytest.mark.parametrize("code, name", [("he", "Hebrew"), ("es", "Spanish")])
def test_other_languages_add_one_block_to_the_system_prompt_only(code, name):
    english = build_messages(RESUME, JD)
    localized = build_messages(RESUME, JD, output_language=code)
    assert localized[1] == english[1]  # untrusted inputs: same tags, same text
    system = localized[0]["content"]
    assert system.startswith(english[0]["content"])
    block = system[len(english[0]["content"]):]
    assert f"OUTPUT LANGUAGE: {name}." in block
    # What must never be translated, and bullets in the resume's language.
    assert "evidence quotes" in block and "verbatim" in block
    assert "recommended_keywords" in block and "exactly as written in the job description" in block
    # The server names the resume's language (this resume is English).
    assert f"the resume is written in English, so write every bullet in English" in block
    assert f"never in {name}" in block
    assert "Kubernetes" in block and "do not translate" in block


@pytest.mark.parametrize("text, expected", [
    ("Senior Python developer. Built APIs with FastAPI and deployed them to AWS for the team.", "en"),
    ("Desarrolladora Python con 5 años de experiencia en el diseño de APIs para la empresa.", "es"),
    ("מפתחת Python עם 5 שנות ניסיון בפיתוח שירותי FastAPI ב-AWS.", "he"),
    ("Kubernetes", None),
    ("", None),
])
def test_detect_language(text, expected):
    assert languages.detect_language(text) == expected


def test_bullet_rule_names_the_resume_language_or_falls_back_to_describing_it():
    # Hebrew resume, Hebrew output: bullets in Hebrew, nothing to forbid.
    same = language_instructions("he", "he")
    assert "the resume is written in Hebrew, so write every bullet in Hebrew" in same
    assert "never in Hebrew" not in same
    # Spanish resume, Hebrew output.
    assert "write every bullet in Spanish, the same language as its evidence quote, never in Hebrew" in language_instructions("he", "es")
    # Unknown resume language: the descriptive rule.
    unknown = language_instructions("es", None)
    assert "same language as its own evidence quote" in unknown and "the resume is written in" not in unknown


def test_hebrew_block_asks_for_gender_neutral_wording_and_hyphenated_prefixes():
    block = language_instructions("he")
    assert "Never guess the candidate's gender" in block and "question bank is in English" in block and "ב-Python" in block
    assert "להוסיף" in block and "תארו" in block


# --- agent: language reaches every model call, nothing else changes -----------------


class _Message:
    def __init__(self, content):
        self.content, self.tool_calls = content, None

    def model_dump(self):
        return {"role": "assistant", "content": self.content}


def _response(content):
    return type("R", (), {"choices": [type("C", (), {"message": _Message(content)})()], "usage": None})()


def _output(**overrides):
    output = {
        "summary": "סיכום של המועמד עם ניסיון ב-Python וב-FastAPI.",
        "strengths": ["בניית שירותי FastAPI ב-Python על PostgreSQL"],
        "requirement_assessments": [{"id": "R4", "status": "not_met", "evidence": [], "note": "אין עדות לתקשורת עם בעלי עניין"}],
        "resume_improvement_suggestions": ["אם יש ניסיון עם Kubernetes, כדאי להוסיף סעיף שמתאר אותו."],
        "tailored_bullet_points": [{
            "bullet": "Built FastAPI services in Python on PostgreSQL serving 2M requests/day.",
            "evidence": "Built FastAPI services in Python on PostgreSQL serving 2M requests/day",
        }],
        "interview_questions": [{"question": "איך היית מתכנן שירות FastAPI שעומד ב-2M בקשות ביום?", "source": "generated"}],
        "recommended_keywords": ["Kubernetes"],
    }
    output.update(overrides)
    return output


class _Recorder:
    def __init__(self, *contents):
        self.contents, self.calls = list(contents), []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return _response(self.contents.pop(0) if len(self.contents) > 1 else self.contents[0])


def test_hebrew_analysis_keeps_score_quotes_keywords_and_records_content_language(monkeypatch):
    recorder = _Recorder(json.dumps(_output()))
    monkeypatch.setattr(ai_service.litellm, "completion", recorder)
    hebrew = ai_service.analyze_resume(RESUME, JD, reference_date=REF, output_language="he")

    monkeypatch.setattr(ai_service.litellm, "completion", _Recorder(json.dumps(_output())))
    english = ai_service.analyze_resume(RESUME, JD, reference_date=REF)

    assert len(recorder.calls) == 1  # no extra model calls
    assert "OUTPUT LANGUAGE: Hebrew." in recorder.calls[0]["messages"][0]["content"]
    assert hebrew.content_language == "he" and english.content_language == "en"
    # Same inputs and assessments -> same score, states, gaps and evidence.
    assert hebrew.match_score == english.match_score
    assert hebrew.score_breakdown.model_dump() == english.score_breakdown.model_dump()
    assert hebrew.gaps == english.gaps
    assert hebrew.tailored_bullet_details[0].evidence in RESUME
    assert hebrew.recommended_keywords == ["Kubernetes"]
    assert hebrew.strengths == ["בניית שירותי FastAPI ב-Python על PostgreSQL"]
    # The model's Hebrew note reaches the structured gap as written.
    note_gap = next(d for d in hebrew.gap_details if d.requirement == "Strong communication skills")
    assert note_gap.kind == "model_note" and note_gap.note == "אין עדות לתקשורת עם בעלי עניין"


def test_unsupported_language_is_rejected_before_any_model_call(monkeypatch):
    recorder = _Recorder(json.dumps(_output()))
    monkeypatch.setattr(ai_service.litellm, "completion", recorder)
    with pytest.raises(ValueError):
        ai_service.analyze_resume(RESUME, JD, output_language="fr")
    assert recorder.calls == []


def test_repair_call_repeats_the_language_rules_but_english_repair_is_unchanged(monkeypatch):
    for code, expected in (("he", True), ("en", False)):
        recorder = _Recorder("not json at all, sorry", json.dumps(_output()))
        monkeypatch.setattr(ai_service.litellm, "completion", recorder)
        ai_service.analyze_resume(RESUME, JD, reference_date=REF, output_language=code)
        repair_instruction = recorder.calls[1]["messages"][-1]["content"]
        assert ("OUTPUT LANGUAGE rules" in repair_instruction) is expected
        assert recorder.calls[1]["response_format"] == {"type": "json_object"}


def test_tool_free_fallback_repeats_the_language_rules(monkeypatch):
    calls = []

    def completion(**kwargs):
        calls.append(kwargs)
        if kwargs.get("tools"):
            raise ai_service.litellm.BadRequestError(
                message='GroqException - {"error":{"code":"tool_use_failed","message":"Failed to call a function."}}',
                model="groq/openai/gpt-oss-120b",
                llm_provider="groq",
            )
        return _response(json.dumps(_output()))

    monkeypatch.setattr(ai_service.litellm, "completion", completion)
    monkeypatch.setattr(ai_service.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        ai_service, "retrieve_interview_questions", lambda topics, profile=None: {"role_domains": [], "questions": []}
    )
    result = ai_service.analyze_resume(RESUME, JD, reference_date=REF, output_language="es")
    assert result.content_language == "es"
    assert "OUTPUT LANGUAGE rules" in calls[-1]["messages"][-1]["content"]
    assert "Spanish" in calls[-1]["messages"][-1]["content"]


# --- language-aware checks -----------------------------------------------------------


def _requirements_scored():
    lines = split_sections(RESUME)
    profile = build_experience(lines, REF)
    return score_requirements(parse_requirements(JD), lines, profile, {}, RESUME), lines


@pytest.mark.parametrize(
    "strength, consistent",
    [
        ("8 años de experiencia con Python", False),
        ("8 o más años desarrollando en Python", False),
        ("3 años de experiencia con Python", True),
        ("8 שנות ניסיון ב-Python", False),
        ("ניסיון של 6 שנים ב-Python", False),
        ("שנתיים של ניסיון ב-Python", True),
        ("8 years of Python", False),  # English unchanged
        ("3 years of Python", True),
    ],
)
def test_years_claims_are_checked_in_every_language(strength, consistent):
    score, _ = _requirements_scored()
    assert years_claim_consistent(strength, score.requirements, score.overall_years) is consistent


def test_two_years_word_counts_as_two():
    score, _ = _requirements_scored()
    # Fewer than two dated years in a scoped requirement would make "שנתיים" too many.
    assert years_claim_consistent("שנתיים", score.requirements, 1.0) is False


def test_spanish_plain_abbreviations_are_not_treated_as_technologies():
    resume_norm = normalize(RESUME)
    strength = "Desarrollo de servicios FastAPI con IA aplicada"
    es_words = languages.get("es").plain_abbreviations
    assert unsupported_terms(strength, resume_norm, plain_words=es_words) == []
    # In English the same token is still checked (unchanged behavior).
    assert unsupported_terms(strength, resume_norm) == ["IA"]


def test_accented_words_are_not_split_into_fake_terms_but_real_terms_are_checked():
    resume_norm = normalize(RESUME)
    assert unsupported_terms("Diseñó servicios en Python y Kubernetes", resume_norm) == ["Kubernetes"]
    assert unsupported_terms("Creó APIs con FastAPI; Análisis de PostgreSQL", resume_norm) == []


def test_hebrew_claims_are_checked_on_technology_names_and_numbers():
    resume_norm = normalize(RESUME)
    assert claim_supported("בניית שירותים ב-Python וב-FastAPI", resume_norm)
    assert unsupported_terms("ניסיון ב-Kubernetes ו-Python", resume_norm) == ["Kubernetes"]
    assert not claim_supported("שירותים שמטפלים ב-5M בקשות ביום", resume_norm)  # number not in resume


def test_hebrew_strength_naming_a_missing_technology_is_removed_end_to_end(monkeypatch):
    output = _output(strengths=["ניסיון ב-Kubernetes ו-Python", "8 שנות ניסיון ב-Python", "בניית שירותי FastAPI ב-Python"])
    monkeypatch.setattr(ai_service.litellm, "completion", _Recorder(json.dumps(output)))
    result = ai_service.analyze_resume(RESUME, JD, reference_date=REF, output_language="he")
    assert result.strengths == ["בניית שירותי FastAPI ב-Python"]
    assert result.removed_unsupported_items >= 2


def test_translated_evidence_is_rejected_like_any_unverifiable_quote(monkeypatch):
    output = _output(tailored_bullet_points=[{"bullet": "בניית שירותי FastAPI", "evidence": "בניתי שירותי FastAPI ב-Python"}])
    monkeypatch.setattr(ai_service.litellm, "completion", _Recorder(json.dumps(output)))
    result = ai_service.analyze_resume(RESUME, JD, reference_date=REF, output_language="he")
    assert result.tailored_bullet_points == []


# --- API --------------------------------------------------------------------------------


@pytest.fixture
def client():
    main_module.reset_rate_limit_state()
    return TestClient(app)


def _fake_result():
    return ai_service.ResumeAnalysisResult(
        match_score=50, summary="s", strengths=[], gaps=[], resume_improvement_suggestions=[],
        tailored_bullet_points=[], interview_questions=[], recommended_keywords=[],
    )


def test_analyze_passes_the_language_and_defaults_to_english(client, monkeypatch):
    seen = []
    monkeypatch.setattr(main_module, "analyze_resume", lambda r, j, **kw: seen.append(kw) or _fake_result())
    assert client.post("/analyze", json={"resume_text": "r", "job_description": "j"}).status_code == 200
    assert client.post("/analyze", json={"resume_text": "r", "job_description": "j", "output_language": "he"}).status_code == 200
    assert seen == [{"output_language": "en"}, {"output_language": "he"}]


def test_analyze_rejects_unsupported_language(client, monkeypatch):
    monkeypatch.setattr(main_module, "analyze_resume", lambda *a, **kw: pytest.fail("should not run"))
    response = client.post("/analyze", json={"resume_text": "r", "job_description": "j", "output_language": "fr"})
    assert response.status_code == 422


def test_upload_passes_the_language_and_rejects_unsupported_ones_before_reading_the_pdf(client, monkeypatch):
    seen = []
    monkeypatch.setattr(main_module, "extract_text_from_pdf", lambda data: "resume text")
    monkeypatch.setattr(main_module, "analyze_resume", lambda r, j, **kw: seen.append(kw) or _fake_result())
    pdf = {"resume_pdf": ("r.pdf", io.BytesIO(b"%PDF-1.4 test"), "application/pdf")}
    ok = client.post("/analyze/upload", files=pdf, data={"job_description": "j", "output_language": "es"})
    assert ok.status_code == 200 and seen == [{"output_language": "es"}]
    assert ok.json()["content_language"] == "en"  # from the fake result

    monkeypatch.setattr(main_module, "extract_text_from_pdf", lambda data: pytest.fail("PDF read for a bad request"))
    pdf = {"resume_pdf": ("r.pdf", io.BytesIO(b"%PDF-1.4 test"), "application/pdf")}
    bad = client.post("/analyze/upload", files=pdf, data={"job_description": "j", "output_language": "fr"})
    assert bad.status_code == 422 and "Unsupported output_language" in bad.json()["detail"]


def test_hebrew_line_with_only_capitalized_latin_names_is_not_a_title_line():
    """In Hebrew text every Latin word is a name, so all are capitalized; an
    unknown technology must still be checked (regression)."""
    resume_norm = normalize(RESUME)
    assert unsupported_terms("ניסיון ב-Snowflake ו-Python", resume_norm) == ["Snowflake"]
    assert unsupported_terms("Senior Backend Engineer - Cloud Platform", resume_norm) == []  # English heading
