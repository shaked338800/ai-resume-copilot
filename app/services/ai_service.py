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
import json
import logging
import re
import time

import litellm
from fastapi import HTTPException
from pydantic import ValidationError

from app import config
from app.prompts.resume_analysis_prompt import RESPONSE_JSON_SCHEMA_HINT, build_messages
from app.schemas import LLMResumeAnalysis, ResumeAnalysisResult
from app.security_utils import redact_secrets, truncate
from app.services.grounding import ground_analysis
from app.services.injection import remove_suspected_injections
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


def _run_tool_call(tool_call) -> dict:
    """Executes one model-requested tool call. Bad arguments come back to the
    model as an error result (so it can correct itself) instead of failing
    the request. Provider errors (rate limits etc.) still propagate."""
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
        return {"questions": function(arguments)}
    except ToolArgumentError as exc:
        logger.warning("Tool call %s had invalid arguments: %s", name, exc)
        return {"error": f"Invalid arguments: {exc}"}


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


def analyze_resume(resume_text: str, job_description: str) -> ResumeAnalysisResult:
    # Instruction-like sentences aimed at an AI reviewer are removed before
    # anything else sees the resume: otherwise they'd inflate keyword coverage,
    # steer the model, and even serve as their own "evidence" in grounding.
    resume_text, injections_removed = remove_suspected_injections(resume_text)
    if injections_removed:
        logger.warning("Removed %d suspected prompt-injection sentence(s) from resume.", injections_removed)

    keywords = keyword_analysis(resume_text, job_description)
    messages = build_messages(resume_text, job_description, keywords, injections_removed)
    context_messages = list(messages)  # system + user only, for repair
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
            return _analyze_with_deterministic_fallback(
                resume_text, job_description, messages, context_messages, injections_removed
            )

        message = response.choices[0].message

        if not message.tool_calls:
            return _finalize(
                message.content, resume_text, job_description, context_messages, injections_removed
            )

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
                result = _run_tool_call(tool_call)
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
    resume_text: str,
    job_description: str,
    messages: list[dict],
    context_messages: list[dict],
    injections_removed: int = 0,
) -> ResumeAnalysisResult:
    """Used when the model can't reliably make tool calls at all: run the
    retrieval tool directly in Python and ask for the final JSON in a plain
    completion call with no tools attached. (Keyword analysis is already in
    the prompt.)"""
    interview_questions = retrieve_interview_questions([job_description])

    fallback_prompt = {
        "role": "user",
        "content": (
            "Tool calling isn't available right now, so interview questions were "
            "retrieved directly instead:\n"
            f"- retrieve_interview_questions result: {json.dumps(interview_questions)}\n"
            "Adapt the retrieved questions into interview_questions as instructed "
            "earlier, follow the factual-accuracy rules, and return ONLY the final "
            "JSON object - no tools, no markdown, no commentary."
        ),
    }
    response = _llm_call(
        messages=messages + [fallback_prompt],
        response_format={"type": "json_object"},
    )
    return _finalize(
        response.choices[0].message.content,
        resume_text,
        job_description,
        context_messages,
        injections_removed,
    )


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
    model 'repairs' an empty reply into: score 0, empty lists)."""
    return len(analysis.summary.strip()) < MIN_SUMMARY_CHARS or not (
        analysis.strengths or analysis.gaps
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


def _repair_json_via_llm(raw_content: str, context_messages: list[dict]) -> str:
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
            ),
        },
    ]
    response = _llm_call(messages=repair_messages, response_format={"type": "json_object"})
    return response.choices[0].message.content or ""


def _finalize(
    raw_content: str | None,
    resume_text: str,
    job_description: str,
    context_messages: list[dict],
    injections_removed: int = 0,
) -> ResumeAnalysisResult:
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
        repaired_content = _repair_json_via_llm(raw_content, context_messages)
        analysis = _try_parse(repaired_content)
        if analysis is None:
            logger.warning(
                "Repair attempt also failed to produce a complete analysis (%d chars).",
                len(repaired_content),
            )
            raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)

    result, _report = ground_analysis(analysis, resume_text, job_description)
    result.prompt_injection_suspected = injections_removed > 0
    return result
