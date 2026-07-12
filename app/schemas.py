"""Pydantic request/response models for the /analyze endpoint."""
from typing import Annotated

from pydantic import BaseModel, Field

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
