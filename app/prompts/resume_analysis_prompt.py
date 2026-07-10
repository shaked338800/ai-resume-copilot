"""Prompt template for the resume-vs-job-description analysis call."""

# Keep the field list here in sync with app.schemas.ResumeAnalysisResponse.
RESPONSE_JSON_SCHEMA_HINT = """{
  "match_score": <integer 0-100>,
  "summary": "<2-3 sentence overview of the candidate's fit>",
  "strengths": ["<point>", "..."],
  "gaps": ["<point>", "..."],
  "resume_improvement_suggestions": ["<point>", "..."],
  "tailored_bullet_points": ["<rewritten resume bullet tailored to the job>", "..."],
  "interview_questions": ["<likely interview question based on the gaps/JD>", "..."],
  "recommended_keywords": ["<keyword from the JD missing or underused in the resume>", "..."]
}"""


def build_messages(resume_text: str, job_description: str) -> list[dict]:
    """Builds the chat messages sent to the LLM via LiteLLM."""
    system_prompt = (
        "You are an expert technical recruiter and resume coach. "
        "You have two tools available: `score_keyword_coverage`, which "
        "deterministically computes what percentage of the job description's key "
        "terms appear in the resume, and `retrieve_interview_questions`, which "
        "retrieves relevant questions from a curated bank for given topics. "
        "Call `score_keyword_coverage` first and use its result to ground your "
        "match_score (it should heavily inform the number, not be ignored). Call "
        "`retrieve_interview_questions` with the key skill topics from the job "
        "description and use the returned questions as the basis for your "
        "interview_questions field, adapting them to this specific resume/job "
        "pair rather than inventing unrelated ones. "
        "Once you've used both tools, compare the given resume against the given "
        "job description and return ONLY a single valid JSON object (no markdown, "
        "no commentary) matching exactly this shape:\n"
        f"{RESPONSE_JSON_SCHEMA_HINT}"
    )
    user_prompt = (
        f"RESUME:\n{resume_text}\n\n"
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        "Return only the JSON object described in the system instructions."
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
