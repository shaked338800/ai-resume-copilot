"""Pydantic request/response models for the /analyze endpoint."""
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, field_validator

from app import languages

# Bounds untrusted request text (abuse/cost control) and untrusted LLM output
# (a hallucinating or prompt-injected model shouldn't be able to balloon the
# response to an unbounded size).
MAX_RESUME_TEXT_LENGTH = 20_000
MAX_JOB_DESCRIPTION_LENGTH = 10_000
MAX_RESPONSE_LIST_ITEMS = 30
MAX_RESPONSE_ITEM_LENGTH = 1_000
MAX_SUMMARY_LENGTH = 2_000

_ResponseListItem = Annotated[str, Field(max_length=MAX_RESPONSE_ITEM_LENGTH)]
_ShortItem = Annotated[str, Field(max_length=200)]


class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(..., min_length=1, max_length=MAX_RESUME_TEXT_LENGTH)
    job_description: str = Field(..., min_length=1, max_length=MAX_JOB_DESCRIPTION_LENGTH)
    # Language of the model-written analysis text (see app.languages).
    # Optional; omitted means English, exactly as before.
    output_language: str = Field(default=languages.DEFAULT_OUTPUT_LANGUAGE, max_length=10)

    @field_validator("output_language")
    @classmethod
    def _supported_language(cls, value: str) -> str:
        if not languages.is_supported(value):
            raise ValueError(f"must be one of: {', '.join(languages.supported_codes())}")
        return value


class ResumeAnalysisResponse(BaseModel):
    match_score: int = Field(..., ge=0, le=100)
    summary: str = Field(..., max_length=MAX_SUMMARY_LENGTH)
    strengths: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    gaps: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    resume_improvement_suggestions: list[_ResponseListItem] = Field(
        ..., max_length=MAX_RESPONSE_LIST_ITEMS
    )
    tailored_bullet_points: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    interview_questions: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    recommended_keywords: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)


class TailoredBulletDetail(BaseModel):
    bullet: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    evidence: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)


class ResumeAnalysisResult(ResumeAnalysisResponse):
    """Public API response. Extends the original shape with optional,
    additive fields so existing clients (the current frontend) keep working:
    tailored_bullet_points stays a list of plain strings."""

    # One entry per kept tailored bullet: the bullet and the verbatim resume
    # text it is based on (verified server-side to exist in the resume).
    tailored_bullet_details: list[TailoredBulletDetail] = Field(
        default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS
    )
    # How many model-generated items (bullets, strengths, keywords) were
    # removed because the server couldn't verify them against the inputs.
    removed_unsupported_items: int = Field(default=0, ge=0)
    # True if instruction-like text aimed at an AI reviewer was found in the
    # resume or job description and excluded from the analysis.
    prompt_injection_suspected: bool = False
    # Where it was found: "resume" and/or "job_description".
    prompt_injection_locations: list[str] = Field(default_factory=list, max_length=2)
    # How match_score was computed (score-v1). Absent only for results built
    # outside the scoring pipeline.
    score_breakdown: "ScoreBreakdown | None" = None
    # One entry per interview question: whether it was adapted from the
    # curated bank (verified against this request's retrieval results) or
    # written by the model.
    interview_question_details: list["InterviewQuestionDetail"] = Field(
        default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS
    )
    # The same gaps as `gaps`, one entry each and in the same order, as data
    # rather than English sentences, so clients can present them in any
    # language. `gaps` keeps its English wording for existing clients.
    gap_details: list["GapDetail"] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)
    # Language of the model-written text (summary, strengths, notes,
    # suggestions, interview questions). Quotes, keywords and requirement
    # text are as written in the inputs; rewritten bullets follow the
    # resume's language; `gaps` and `note` stay English.
    content_language: str = languages.DEFAULT_OUTPUT_LANGUAGE


class ComponentLists(BaseModel):
    """Which parts of a multi-skill requirement the resume shows, e.g.
    shown ["Automated testing (pytest)"], missing ["CI/CD"]."""

    shown: list[_ShortItem] = Field(default_factory=list, max_length=30)
    partly: list[_ShortItem] = Field(default_factory=list, max_length=30)
    missing: list[_ShortItem] = Field(default_factory=list, max_length=30)


class GapDetail(BaseModel):
    """One gap as data. `kind` says which explanation applies:

    - negated: the resume states no experience with it (`transferable` lists
      related skills it does show)
    - years_short: `years_found` of `years_required` years
    - listed: only listed, not shown in work or project experience
    - components: some parts shown (`components`)
    - related: not shown, but related experience is (`related`)
    - partly: only partly shown
    - model_note: assessed by the model; `note` is its explanation, and
      `unverified` means no resume quote could be verified
    - not_assessed: the model didn't assess it
    - not_shown: not shown in the resume
    - injection: instruction-like text was removed from `locations`
      ("resume", "job_description"); no requirement

    Requirement text, skill names and notes are given exactly as written."""

    kind: str = Field(..., max_length=20)
    requirement_id: str | None = Field(default=None, max_length=30)
    requirement: str = Field(default="", max_length=MAX_RESPONSE_ITEM_LENGTH)
    priority: str = Field(default="required", max_length=30)  # required | optional
    years_found: float | None = None
    years_required: float | None = None
    components: ComponentLists | None = None
    related: list[_ShortItem] = Field(default_factory=list, max_length=30)
    transferable: list[_ShortItem] = Field(default_factory=list, max_length=30)
    note: str = Field(default="", max_length=MAX_RESPONSE_ITEM_LENGTH)
    unverified: bool = False
    locations: list[str] = Field(default_factory=list, max_length=2)


class InterviewQuestionDetail(BaseModel):
    question: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    source: str  # retrieved | generated
    bank_id: str | None = Field(default=None, max_length=60)


class EvidenceItem(BaseModel):
    quote: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    section: str = Field(default="", max_length=40)  # resume section the quote is from
    matched: str = Field(default="", max_length=100)  # skill found, e.g. "kubernetes" for "K8s"
    relation: str = Field(default="", max_length=20)  # exact | member | related | model


class RequirementScore(BaseModel):
    id: str
    text: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    priority: str  # required | optional
    category: str  # skill | experience_years | seniority | credential | soft_skill
    mandatory: bool
    weight: float
    credit: float = Field(..., ge=0, le=1)
    # demonstrated | credentialed | partial | listed | negated | none
    level: str
    assessed_by: str  # python | model
    evidence: list[EvidenceItem] = Field(default_factory=list, max_length=5)
    # Related-technology experience (e.g. Flask for a Django requirement),
    # shown separately from direct evidence. It earns partial credit, or none
    # when the resume explicitly negates the skill itself.
    transferable: list[EvidenceItem] = Field(default_factory=list, max_length=5)
    years_found: float | None = None
    years_required: float | None = None
    note: str = Field(default="", max_length=400)
    # Structured form of `note` (which stays English): "" | components |
    # not_assessed | model | model_unverified. model_note is the model's own
    # explanation; note_components the shown / partly shown / missing parts.
    note_code: str = Field(default="", max_length=20)
    model_note: str = Field(default="", max_length=400)
    note_components: ComponentLists | None = None


class ScoreBreakdown(BaseModel):
    scoring_version: str
    reference_date: str
    required_coverage: float
    optional_coverage: float
    base_score: float
    caps_applied: list[str] = Field(default_factory=list)
    listed_credit_scale: float
    final_score: int = Field(..., ge=0, le=100)
    overall_professional_years: float
    experience_notes: list[str] = Field(default_factory=list)
    # Diagnostic only (not used in the score): exact word overlap between
    # the job description and the resume.
    lexical_keyword_coverage: float | None = None
    requirements: list[RequirementScore] = Field(default_factory=list, max_length=30)


# --- Internal: the raw shape the LLM is asked to produce ----------------------


class LLMTailoredBullet(BaseModel):
    bullet: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    evidence: str = Field(default="", max_length=MAX_RESPONSE_ITEM_LENGTH)


def _coerce_bullet(value):
    # A plain-string bullet (model ignored the requested shape) carries no
    # evidence, so grounding validation will drop it.
    return {"bullet": value, "evidence": ""} if isinstance(value, str) else value


class LLMInterviewQuestion(BaseModel):
    question: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    source: str = Field(default="generated", max_length=60)  # a bank id or "generated"


def _coerce_question(value):
    return {"question": value, "source": "generated"} if isinstance(value, str) else value


class LLMRequirementAssessment(BaseModel):
    id: str = Field(..., max_length=10)
    status: str = Field(default="not_met", max_length=20)  # met | partial | not_met
    evidence: list[Annotated[str, Field(max_length=MAX_RESPONSE_ITEM_LENGTH)]] = Field(
        default_factory=list, max_length=5
    )
    note: str = Field(default="", max_length=MAX_RESPONSE_ITEM_LENGTH)


class LLMResumeAnalysis(BaseModel):
    """What the model must return before server-side checks. Never returned
    to clients directly. match_score and gaps are accepted for backward
    compatibility but ignored: the score and gaps are computed in Python
    (app.services.scoring)."""

    match_score: int | None = Field(default=None, ge=0, le=100)
    summary: str = Field(..., max_length=MAX_SUMMARY_LENGTH)
    strengths: list[_ResponseListItem] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)
    gaps: list[_ResponseListItem] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)
    requirement_assessments: list[LLMRequirementAssessment] = Field(
        default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS
    )
    resume_improvement_suggestions: list[_ResponseListItem] = Field(
        default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS
    )
    tailored_bullet_points: list[
        Annotated[LLMTailoredBullet, BeforeValidator(_coerce_bullet)]
    ] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)
    interview_questions: list[
        Annotated[LLMInterviewQuestion, BeforeValidator(_coerce_question)]
    ] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)
    recommended_keywords: list[_ResponseListItem] = Field(default_factory=list, max_length=MAX_RESPONSE_LIST_ITEMS)


ResumeAnalysisResult.model_rebuild()
