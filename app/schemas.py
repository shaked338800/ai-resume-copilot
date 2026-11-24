"""Pydantic request/response models for the /analyze endpoint."""
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field

# Bounds untrusted request text (abuse/cost control) and untrusted LLM output
# (a hallucinating or prompt-injected model shouldn't be able to balloon the
# response to an unbounded size).
MAX_RESUME_TEXT_LENGTH = 20_000
MAX_JOB_DESCRIPTION_LENGTH = 10_000
MAX_RESPONSE_LIST_ITEMS = 30
MAX_RESPONSE_ITEM_LENGTH = 1_000
MAX_SUMMARY_LENGTH = 2_000

_ResponseListItem = Annotated[str, Field(max_length=MAX_RESPONSE_ITEM_LENGTH)]


class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(..., min_length=1, max_length=MAX_RESUME_TEXT_LENGTH)
    job_description: str = Field(..., min_length=1, max_length=MAX_JOB_DESCRIPTION_LENGTH)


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
    # resume and excluded from the analysis.
    prompt_injection_suspected: bool = False


# --- Internal: the raw shape the LLM is asked to produce ----------------------


class LLMTailoredBullet(BaseModel):
    bullet: str = Field(..., max_length=MAX_RESPONSE_ITEM_LENGTH)
    evidence: str = Field(default="", max_length=MAX_RESPONSE_ITEM_LENGTH)


def _coerce_bullet(value):
    # A plain-string bullet (model ignored the requested shape) carries no
    # evidence, so grounding validation will drop it.
    return {"bullet": value, "evidence": ""} if isinstance(value, str) else value


class LLMResumeAnalysis(BaseModel):
    """What the model must return before server-side grounding checks. Never
    returned to clients directly."""

    match_score: int = Field(..., ge=0, le=100)
    summary: str = Field(..., max_length=MAX_SUMMARY_LENGTH)
    strengths: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    gaps: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    resume_improvement_suggestions: list[_ResponseListItem] = Field(
        ..., max_length=MAX_RESPONSE_LIST_ITEMS
    )
    tailored_bullet_points: list[
        Annotated[LLMTailoredBullet, BeforeValidator(_coerce_bullet)]
    ] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    interview_questions: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
    recommended_keywords: list[_ResponseListItem] = Field(..., max_length=MAX_RESPONSE_LIST_ITEMS)
