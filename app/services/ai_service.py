"""Runs a small hand-rolled agent loop for resume analysis.

Pipeline:
1. Deterministic keyword analysis, computed in Python from the original texts
   (not an LLM tool, so the model can't alter its inputs).
2. Agent loop: the LLM may call `retrieve_interview_questions` (RAG) over a
   bounded number of round trips, then must produce the final JSON.
3. Parsing/validation with one bounded, context-aware repair attempt.
4. Grounding: model claims about the candidate are checked against the
   original resume; unverifiable ones are removed (app.services.grounding).

Nothing derived from the resume (including model output, which quotes it) is
written to logs - only lengths, counts and reason codes.
"""
import datetime as dt
import json
import logging
import re
import time
from dataclasses import dataclass, field

import litellm
from fastapi import HTTPException
from pydantic import ValidationError

from app import config
from app.prompts.resume_analysis_prompt import RESPONSE_JSON_SCHEMA_HINT, build_messages
from app import languages
from app.schemas import LLMResumeAnalysis, ResumeAnalysisResult
from app.security_utils import redact_secrets, truncate
from app.schemas import EvidenceItem, GapDetail, InterviewQuestionDetail, RequirementScore, ScoreBreakdown
from app.services.grounding import ground_analysis
from app.services.injection import remove_suspected_injections
from app.services.requirements import Requirement, parse_requirements
from app.services.resume_profile import (
    Line,
    build_experience,
    line_demonstrates,
    line_for_quote,
    merged_years,
    scoped_years,
    split_sections,
)
from app.services.scoring import (
    SCORING_VERSION,
    ScoreResult,
    gap_entries,
    mentions_not_only_negated,
    score_requirements,
    strength_supported,
    years_claim_consistent,
)
from app.services.tools import (
    TOOL_FUNCTIONS,
    TOOLS,
    ToolArgumentError,
    keyword_analysis,
    retrieve_interview_questions,
)

logger = logging.getLogger(__name__)

# Langfuse reads LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_HOST from
# the environment itself, so we only need to register the callback when keys
# are actually present. This keeps the app runnable with zero Langfuse setup.
if config.LANGFUSE_ENABLED:
    litellm.success_callback = ["langfuse"]
    litellm.failure_callback = ["langfuse"]

# LLM round trips in the agent loop. The last one is made with tool calling
# disabled, so the loop always ends in an answer attempt rather than a 502.
MAX_AGENT_ITERATIONS = 3
# Tool executions per request (each one is an embedding call).
MAX_TOOL_CALLS_PER_REQUEST = 3

# Groq occasionally emits a malformed function call as literal text (e.g.
# "<function=retrieve_interview_questions,{...}>") instead of a real tool
# call, which Groq's API itself then rejects with this error code before we
# even get a message back.
TOOL_USE_FAILED_MARKER = "tool_use_failed"
MAX_TOOL_CALL_RETRIES = 2

# Failures worth one more attempt. Rate-limit and configuration errors are
# deliberately absent: retrying those can't help (see main.py's handling).
TRANSIENT_LLM_ERRORS = (
    litellm.Timeout,
    litellm.APIConnectionError,
    litellm.ServiceUnavailableError,
    litellm.InternalServerError,
)
TRANSIENT_RETRY_BACKOFF_SECONDS = 1.0

# A semantically empty result (e.g. a "valid" object with no content) is
# treated the same as unparseable output.
MIN_SUMMARY_CHARS = 20

# Bound on how much of a malformed model reply is sent back for repair.
MAX_REPAIR_INPUT_CHARS = 12_000

EMPTY_RESPONSE_DETAIL = "The AI model returned an empty response. Please try again."
INVALID_RESPONSE_DETAIL = (
    "The AI model didn't return a properly formatted analysis, even "
    "after an automatic retry. Please try again."
)

# Groq (and models in general) sometimes wrap the final JSON in a markdown
# fence, e.g. ```json\n{...}\n```.
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

_STRICT_TOOL_CALL_REMINDER = {
    "role": "system",
    "content": (
        "Reminder: call tools only through the model's native function-calling "
        "mechanism. Never write a tool call as literal text (e.g. "
        "`<function=name,{...}>`). If you don't need a tool right now, respond "
        "with the final plain JSON instead."
    ),
}


def _llm_call(**kwargs):
    """Every chat completion goes through here: explicit temperature, output
    token cap and timeout, LiteLLM's own retries disabled, and at most
    LLM_TRANSIENT_RETRIES extra attempts on transient failures only."""
    params = {
        "model": config.MODEL_NAME,
        "temperature": config.LLM_TEMPERATURE,
        "max_tokens": config.LLM_MAX_OUTPUT_TOKENS,
        "timeout": config.LLM_TIMEOUT_SECONDS,
        "num_retries": 0,
        **kwargs,
    }
    for attempt in range(config.LLM_TRANSIENT_RETRIES + 1):
        try:
            return litellm.completion(**params)
        except TRANSIENT_LLM_ERRORS as exc:
            if attempt >= config.LLM_TRANSIENT_RETRIES:
                raise
            logger.warning(
                "Transient LLM error (%s) on attempt %d; retrying once.",
                type(exc).__name__,
                attempt + 1,
            )
            time.sleep(TRANSIENT_RETRY_BACKOFF_SECONDS)


def _is_tool_use_failed_error(exc: Exception) -> bool:
    return TOOL_USE_FAILED_MARKER in str(exc)


def _run_tool_call(tool_call, ctx: "AnalysisContext | None" = None) -> dict:
    """Executes one model-requested tool call. Bad arguments come back to the
    model as an error result (so it can correct itself) instead of failing
    the request. Provider errors (rate limits etc.) still propagate.
    Retrieved questions are recorded on ctx so the final answer's citations
    can be verified."""
    name = tool_call.function.name
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}. The only available tool is retrieve_interview_questions."}

    try:
        arguments = json.loads(tool_call.function.arguments or "{}")
    except (json.JSONDecodeError, TypeError):
        logger.warning("Tool call %s had malformed JSON arguments.", name)
        return {"error": "Tool arguments were not valid JSON. Pass {\"topics\": [\"...\"]}."}

    try:
        result = function(arguments, ctx.retrieval_profile if ctx else None)
    except ToolArgumentError as exc:
        logger.warning("Tool call %s had invalid arguments: %s", name, exc)
        return {"error": f"Invalid arguments: {exc}"}
    if ctx is not None:
        ctx.retrieved.update({q["id"]: q["question"] for q in result.get("questions", [])})
    return result


def _complete_with_tools(messages: list[dict], allow_tools: bool = True):
    """Calls the model with tools attached, retrying a couple of times with a
    stricter reminder if Groq rejects a malformed function-call emission
    (tool_use_failed). Any other error, or a tool_use_failed that's still
    failing after retries, propagates to the caller.

    With allow_tools=False the tools stay declared (the history contains tool
    calls) but tool_choice="none" forces a final answer."""
    last_exc = None
    for attempt in range(MAX_TOOL_CALL_RETRIES + 1):
        attempt_messages = messages if attempt == 0 else messages + [_STRICT_TOOL_CALL_REMINDER]
        try:
            return _llm_call(
                messages=attempt_messages,
                tools=TOOLS,
                tool_choice="auto" if allow_tools else "none",
            )
        except litellm.BadRequestError as exc:
            if not _is_tool_use_failed_error(exc):
                raise
            logger.warning(
                "tool_use_failed on attempt %d/%d: %s",
                attempt + 1,
                MAX_TOOL_CALL_RETRIES + 1,
                truncate(redact_secrets(str(exc)), 200),
            )
            last_exc = exc

    raise last_exc


@dataclass
class AnalysisContext:
    """Per-request state computed before the LLM call and needed afterwards."""

    resume_text: str
    job_description: str
    reference_date: dt.date
    requirements: list[Requirement]
    lines: list[Line]
    profile: object
    injection_locations: list[str]
    lexical_coverage: float
    retrieval_profile: object = None
    context_messages: list[dict] = field(default_factory=list)
    retrieved: dict = field(default_factory=dict)  # bank id -> question, from tool calls
    output_language: str = languages.DEFAULT_OUTPUT_LANGUAGE


def _prepare(resume_text: str, job_description: str, reference_date: dt.date | None) -> AnalysisContext:
    # Instruction-like text aimed at an AI reviewer is removed before anything
    # else sees it: otherwise it could steer the model, become a "requirement"
    # (job description), or serve as its own "evidence" (resume).
    locations = []
    resume_text, removed = remove_suspected_injections(resume_text)
    if removed:
        locations.append("resume")
        logger.warning("Removed %d suspected prompt-injection sentence(s) from resume.", removed)
    job_description, removed = remove_suspected_injections(job_description, drop_whole_line=True)
    if removed:
        locations.append("job_description")
        logger.warning("Removed %d suspected prompt-injection sentence(s) from job description.", removed)

    reference = reference_date or dt.date.today()
    lines = split_sections(resume_text)
    requirements = parse_requirements(job_description)
    experience = build_experience(lines, reference)
    return AnalysisContext(
        resume_text=resume_text,
        job_description=job_description,
        reference_date=reference,
        requirements=requirements,
        lines=lines,
        profile=experience,
        injection_locations=locations,
        lexical_coverage=keyword_analysis(resume_text, job_description)["coverage_percent"],
        retrieval_profile=_retrieval_profile(job_description, requirements, lines, experience, resume_text),
    )


def _retrieval_profile(job_description, requirements, lines, experience, resume_text):
    """Role domain, seniority, demonstrated skills and gaps for question
    retrieval, from the deterministic (Python-only) part of score-v1. No LLM."""
    from app.services.rag_service import build_profile

    preliminary = score_requirements(requirements, lines, experience, {}, resume_text)
    required_skills, gaps, demonstrated = [], [], []
    for result in preliminary.requirements:
        req = result.requirement
        if req.priority == "required":
            required_skills += [s for component in req.components for s in component]
        for component in result.components:
            if component.level == "years":
                continue
            if component.credit >= 0.999 and component.matched:
                demonstrated.append(component.matched)
            elif component.credit < 0.999:
                gaps += component.alternatives[:1]
    min_years = max((r.min_years for r in requirements if r.min_years and r.priority == "required"), default=None)
    title = next((line.strip() for line in job_description.splitlines() if line.strip()), "")
    return build_profile(
        title[:120],
        list(dict.fromkeys(required_skills)),
        min_years,
        list(dict.fromkeys(gaps))[:8],
        list(dict.fromkeys(demonstrated))[:8],
    )


def _prompt_data(ctx: AnalysisContext) -> tuple[list[dict], dict]:
    requirements = [
        {
            "id": r.id,
            "priority": r.priority,
            "category": r.category,
            "text": r.text,
            # Only concept requirements (no known skill term) need the model;
            # the rest are checked deterministically.
            "assess": r.is_concept,
        }
        for r in ctx.requirements
    ]
    facts = {
        "reference_date": ctx.reference_date.isoformat(),
        "professional_experience_years": merged_years(ctx.profile.roles),
        "dated_roles": [
            {"role": role.header[:120], "years": round((role.end - role.start).days / 365.25, 1)}
            for role in ctx.profile.roles
        ],
        # Years counted for each "N+ years of X" requirement: only roles that
        # show X count, so these can be lower than the total career length.
        "scoped_experience_years": [
            {"requirement": r.text[:200], "years_found": scoped_years(ctx.profile, set(r.years_scope))[0]}
            for r in ctx.requirements
            if r.min_years is not None and r.years_scope
        ],
        "notes": ctx.profile.notes,
    }
    return requirements, facts


def analyze_resume(
    resume_text: str,
    job_description: str,
    reference_date: dt.date | None = None,
    output_language: str = languages.DEFAULT_OUTPUT_LANGUAGE,
) -> ResumeAnalysisResult:
    """reference_date fixes "today" for experience calculations (evaluations
    pass an explicit date for reproducibility; the API uses the current date).

    output_language sets the language of the model-written text (summary,
    strengths, notes, suggestions, interview questions). It doesn't change the
    number of model calls, the score, retrieval or any check: evidence quotes
    and keywords stay verbatim, and bullets stay in the resume's language."""
    if not languages.is_supported(output_language):
        raise ValueError(f"Unsupported output language: {output_language!r}")
    ctx = _prepare(resume_text, job_description, reference_date)
    ctx.output_language = output_language
    requirements_data, facts = _prompt_data(ctx)
    messages = build_messages(
        ctx.resume_text,
        ctx.job_description,
        requirements_data,
        facts,
        ctx.injection_locations,
        output_language=output_language,
    )
    ctx.context_messages = list(messages)  # system + user only, for repair
    context_messages = ctx.context_messages
    resume_text, job_description = ctx.resume_text, ctx.job_description
    tool_calls_made = 0

    for iteration in range(MAX_AGENT_ITERATIONS):
        is_last_iteration = iteration == MAX_AGENT_ITERATIONS - 1
        # Note: no response_format="json_object" here - some providers (e.g. Groq)
        # reject that combined with `tools`. JSON is enforced via the system
        # prompt instead, with _finalize as the safety net.
        try:
            response = _complete_with_tools(messages, allow_tools=not is_last_iteration)
        except litellm.BadRequestError as exc:
            if not _is_tool_use_failed_error(exc):
                raise
            logger.warning(
                "Tool-calling failed after retries; falling back to deterministic "
                "tool execution."
            )
            return _analyze_with_deterministic_fallback(ctx, messages)

        message = response.choices[0].message

        if not message.tool_calls:
            return _finalize(message.content, ctx)

        if is_last_iteration:
            # tool_choice="none" was ignored; don't execute more tools.
            break

        messages.append(message.model_dump())
        for tool_call in message.tool_calls:
            if tool_calls_made >= MAX_TOOL_CALLS_PER_REQUEST:
                result = {
                    "error": "Tool call limit reached. Produce the final JSON answer now."
                }
            else:
                tool_calls_made += 1
                result = _run_tool_call(tool_call, ctx)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": tool_call.function.name,
                    "content": json.dumps(result),
                }
            )

    raise HTTPException(
        status_code=502,
        detail="Agent did not produce a final answer within the iteration limit.",
    )


def _analyze_with_deterministic_fallback(
    ctx: AnalysisContext, messages: list[dict]
) -> ResumeAnalysisResult:
    """Used when the model can't reliably make tool calls at all: run the
    retrieval tool directly in Python and ask for the final JSON in a plain
    completion call with no tools attached."""
    profile = ctx.retrieval_profile
    topics = (profile.gap_skills + profile.demonstrated_skills)[:8] or [profile.title or "software engineering"]
    interview_questions = retrieve_interview_questions(topics, profile)
    ctx.retrieved.update({q["id"]: q["question"] for q in interview_questions["questions"]})

    fallback_prompt = {
        "role": "user",
        "content": (
            "Tool calling isn't available right now, so interview questions were "
            "retrieved directly instead:\n"
            f"- retrieve_interview_questions result: {json.dumps(interview_questions)}\n"
            "Adapt the retrieved questions into interview_questions as instructed "
            "earlier, follow the factual-accuracy rules, and return ONLY the final "
            "JSON object - no tools, no markdown, no commentary."
            + _language_reminder(ctx.output_language)
        ),
    }
    response = _llm_call(
        messages=messages + [fallback_prompt],
        response_format={"type": "json_object"},
    )
    return _finalize(response.choices[0].message.content, ctx)


def _extract_json_candidate(raw_content: str) -> str:
    """Best-effort extraction of a JSON object out of raw LLM text: strips
    whitespace, unwraps a markdown code fence if present, and - if there's
    still prose before/after - slices out the substring between the first
    `{` and the last `}`."""
    text = (raw_content or "").strip()

    fence_match = _JSON_FENCE_RE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]

    return text


def _is_semantically_empty(analysis: LLMResumeAnalysis) -> bool:
    """A schema-valid object can still carry no analysis at all (e.g. what a
    model 'repairs' an empty reply into: empty summary and lists)."""
    return len(analysis.summary.strip()) < MIN_SUMMARY_CHARS or not (
        analysis.strengths
        or analysis.gaps
        or analysis.requirement_assessments
        or analysis.tailored_bullet_points
        or analysis.resume_improvement_suggestions
    )


def _try_parse(raw_content: str) -> LLMResumeAnalysis | None:
    candidate = _extract_json_candidate(raw_content)
    if not candidate:
        return None

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None

    try:
        analysis = LLMResumeAnalysis(**parsed)
    except (TypeError, ValidationError):
        return None

    if _is_semantically_empty(analysis):
        return None
    return analysis


def _language_reminder(output_language: str) -> str:
    """For the fallback and repair calls of a non-English analysis (empty for
    English, so those prompts are unchanged)."""
    if output_language == languages.DEFAULT_OUTPUT_LANGUAGE:
        return ""
    return (
        f" Follow the OUTPUT LANGUAGE rules from the system instructions: prose in "
        f"{languages.get(output_language).name}; quotes, keywords and technology names "
        "exactly as written; bullets in the resume's language."
    )


def _repair_json_via_llm(raw_content: str, context_messages: list[dict], output_language: str = "en") -> str:
    """One bounded repair attempt for a non-empty but malformed reply. The
    model gets the original context (system prompt, resume, job description,
    keyword analysis) plus its own reply, and is told to reformat - not to
    add new claims. No tools, so response_format json_object is safe here even
    on providers (Groq) that reject it alongside tools. Output still goes
    through parsing, the emptiness check, and grounding."""
    repair_messages = context_messages + [
        {"role": "assistant", "content": raw_content[:MAX_REPAIR_INPUT_CHARS]},
        {
            "role": "user",
            "content": (
                "Your previous reply was not a valid JSON object in the required "
                "shape. Rewrite it as a single valid JSON object matching exactly "
                "this shape, with no markdown and no commentary:\n"
                f"{RESPONSE_JSON_SCHEMA_HINT}\n"
                "Use only the analysis in your previous reply and the resume and job "
                "description above. Do not add new claims about the candidate, and "
                "follow the factual-accuracy rules."
                + _language_reminder(output_language)
            ),
        },
    ]
    response = _llm_call(messages=repair_messages, response_format={"type": "json_object"})
    return response.choices[0].message.content or ""


def _finalize(raw_content: str | None, ctx: AnalysisContext) -> ResumeAnalysisResult:
    if not (raw_content or "").strip():
        # Never ask a model to produce an analysis out of nothing.
        logger.warning("Model returned an empty final response; not attempting repair.")
        raise HTTPException(status_code=502, detail=EMPTY_RESPONSE_DETAIL)

    analysis = _try_parse(raw_content)
    if analysis is None:
        logger.warning(
            "Could not parse LLM output as a complete analysis (%d chars); attempting one repair.",
            len(raw_content),
        )
        repaired_content = _repair_json_via_llm(raw_content, ctx.context_messages, ctx.output_language)
        analysis = _try_parse(repaired_content)
        if analysis is None:
            logger.warning(
                "Repair attempt also failed to produce a complete analysis (%d chars).",
                len(repaired_content),
            )
            raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)

    result, report = ground_analysis(analysis, ctx.resume_text, ctx.job_description, ctx.output_language)
    removed = report.total_removed

    # Bullets must rest on work/project evidence, not on a skills list, and
    # may not name a skill the resume only mentions to say it's missing.
    kept_details = []
    for detail in result.tailored_bullet_details:
        line = line_for_quote(ctx.lines, detail.evidence)
        if line is not None and line_demonstrates(line) and mentions_not_only_negated(detail.bullet, ctx.lines):
            kept_details.append(detail)
        else:
            removed += 1
    result.tailored_bullet_details = kept_details
    result.tailored_bullet_points = [d.bullet for d in kept_details]

    score = score_requirements(
        ctx.requirements,
        ctx.lines,
        ctx.profile,
        {a.id: a.model_dump() for a in analysis.requirement_assessments},
        ctx.resume_text,
    )

    # Strengths may only name skills the resume demonstrates, and may not
    # claim more years than the deterministic experience figures support.
    strengths = [
        s
        for s in result.strengths
        if strength_supported(s, ctx.lines)
        and years_claim_consistent(s, score.requirements, score.overall_years)
    ]
    removed += len(result.strengths) - len(strengths)
    if not strengths:
        strengths = [
            r.requirement.text
            for r in score.requirements
            if r.credit >= 0.999 and r.level in ("demonstrated", "credentialed")
        ][:6]
    result.strengths = strengths

    entries = gap_entries(score.requirements)
    if ctx.injection_locations:
        entries.append((
            "Red flag: instruction-like text aimed at AI screening was removed from the "
            + " and ".join(loc.replace("_", " ") for loc in ctx.injection_locations),
            {"kind": "injection", "locations": list(ctx.injection_locations)},
        ))
    entries = entries[:30]
    result.gaps = [text for text, _ in entries]
    result.gap_details = [_gap_detail(detail) for _, detail in entries]
    result.match_score = score.score
    result.content_language = ctx.output_language
    result.removed_unsupported_items = removed
    result.prompt_injection_suspected = bool(ctx.injection_locations)
    result.prompt_injection_locations = list(ctx.injection_locations)
    result.score_breakdown = _breakdown(score, ctx)
    details = _question_details(analysis, ctx)
    result.interview_question_details = details
    result.interview_questions = [d.question for d in details]
    return result


def _gap_detail(detail: dict) -> GapDetail:
    # Same bounds as the `gaps` strings and requirement texts.
    clipped = dict(detail)
    for key in ("requirement", "note"):
        if key in clipped:
            clipped[key] = clipped[key][:1000]
    return GapDetail(**clipped)


_SELF_REFERENCE_RE = re.compile(
    r"resume analy[sz]er|resume copilot|this (service|system|project|application|app|kind of service)\b|"
    r"a project like this",
    re.IGNORECASE,
)


def _question_details(analysis: LLMResumeAnalysis, ctx: AnalysisContext) -> list[InterviewQuestionDetail]:
    """Provenance for each interview question. A bank id counts only if the
    tool returned it in this request; anything else is "generated". Questions
    about this application itself are dropped."""
    details = []
    for item in analysis.interview_questions:
        text = item.question.strip()
        if not text or _SELF_REFERENCE_RE.search(text):
            continue
        source = item.source.strip()
        if source in ctx.retrieved:
            details.append(InterviewQuestionDetail(question=text, source="retrieved", bank_id=source))
        else:
            details.append(InterviewQuestionDetail(question=text, source="generated"))
    return details


def _breakdown(score: ScoreResult, ctx: AnalysisContext) -> ScoreBreakdown:
    return ScoreBreakdown(
        scoring_version=SCORING_VERSION,
        reference_date=ctx.reference_date.isoformat(),
        required_coverage=score.required_coverage,
        optional_coverage=score.optional_coverage,
        base_score=score.base_score,
        caps_applied=score.caps_applied,
        listed_credit_scale=score.listed_credit_scale,
        final_score=score.score,
        overall_professional_years=score.overall_years,
        experience_notes=score.experience_notes,
        lexical_keyword_coverage=ctx.lexical_coverage,
        requirements=[
            RequirementScore(
                id=r.requirement.id,
                text=r.requirement.text[:1000],
                priority=r.requirement.priority,
                category=r.requirement.category,
                mandatory=r.requirement.mandatory,
                weight=r.weight,
                credit=round(min(1.0, max(0.0, r.credit)), 4),
                level=r.level,
                assessed_by=r.assessed_by,
                evidence=[EvidenceItem(**{k: str(v)[:1000] for k, v in e.items()}) for e in r.evidence[:5]],
                transferable=[EvidenceItem(**{k: str(v)[:1000] for k, v in e.items()}) for e in r.transferable[:5]],
                years_found=r.years_found,
                years_required=r.requirement.min_years,
                note=r.note[:400],
                note_code=r.note_code,
                model_note=r.model_note[:400],
                note_components=r.note_components,
            )
            for r in score.requirements[:30]
        ],
    )
