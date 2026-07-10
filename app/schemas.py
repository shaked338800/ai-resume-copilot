"""Pydantic request/response models for the /analyze endpoint."""
from pydantic import BaseModel, Field


class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(..., min_length=1)
    job_description: str = Field(..., min_length=1)


class ResumeAnalysisResponse(BaseModel):
    match_score: int = Field(..., ge=0, le=100)
    summary: str
    strengths: list[str]
    gaps: list[str]
    resume_improvement_suggestions: list[str]
    tailored_bullet_points: list[str]
    interview_questions: list[str]
    recommended_keywords: list[str]
