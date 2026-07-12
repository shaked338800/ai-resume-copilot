"""Runs a small hand-rolled agent loop: the LLM can call tools (a deterministic
keyword scorer and a RAG-backed question retriever) over several round trips
before producing its final structured JSON answer.
"""
import json
import logging
import re

import litellm
from fastapi import HTTPException
from pydantic import ValidationError

from app import config
from app.prompts.resume_analysis_prompt import RESPONSE_JSON_SCHEMA_HINT, build_messages
from app.schemas import ResumeAnalysisResponse
from app.security_utils import redact_secrets, truncate
from app.services.tools import (
    TOOL_FUNCTIONS,
    TOOLS,
    retrieve_interview_questions,
    score_keyword_coverage,
)

logger = logging.getLogger(__name__)

# Langfuse reads LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_HOST from
# the environment itself, so we only need to register the callback when keys
# are actually present. This keeps the app runnable with zero Langfuse setup.
if config.LANGFUSE_ENABLED:
    litellm.success_callback = ["langfuse"]
    litellm.failure_callback = ["langfuse"]

MAX_AGENT_ITERATIONS = 4

# Groq occasionally emits a malformed function call as literal text (e.g.
# "<function=retrieve_interview_questions,{...}>") instead of a real tool
# call, which Groq's API itself then rejects with this error code before we
# even get a message back.
TOOL_USE_FAILED_MARKER = "tool_use_failed"
MAX_TOOL_CALL_RETRIES = 2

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


def _is_tool_use_failed_error(exc: Exception) -> bool:
    return TOOL_USE_FAILED_MARKER in str(exc)


def _run_tool_call(tool_call) -> dict:
    function = TOOL_FUNCTIONS.get(tool_call.function.name)
    if function is None:
        return {"error": f"Unknown tool: {tool_call.function.name}"}

    arguments = json.loads(tool_call.function.arguments)
    return function(**arguments)


def _complete_with_tools(messages: list[dict]):
    """Calls the model with tools enabled, retrying a couple of times with a
    stricter reminder if Groq rejects a malformed function-call emission
    (tool_use_failed). Any other error, or a tool_use_failed that's still
    failing after retries, propagates to the caller."""
    last_exc = None
    for attempt in range(MAX_TOOL_CALL_RETRIES + 1):
        attempt_messages = messages if attempt == 0 else messages + [_STRICT_TOOL_CALL_REMINDER]
        try:
            return litellm.completion(
                model=config.MODEL_NAME,
                messages=attempt_messages,
                tools=TOOLS,
                tool_choice="auto",
            )
        except litellm.BadRequestError as exc:
            if not _is_tool_use_failed_error(exc):
                raise
            logger.warning(
                "tool_use_failed on attempt %d/%d: %s",
                attempt + 1,
                MAX_TOOL_CALL_RETRIES + 1,
                redact_secrets(str(exc)),
            )
            last_exc = exc

    raise last_exc


def analyze_resume(resume_text: str, job_description: str) -> ResumeAnalysisResponse:
    messages = build_messages(resume_text, job_description)

    for _ in range(MAX_AGENT_ITERATIONS):
        # Note: no response_format="json_object" here - some providers (e.g. Groq)
        # reject that combined with `tools`. JSON is enforced via the system
        # prompt instead, with _parse_final_response as the safety net.
        try:
            response = _complete_with_tools(messages)
        except litellm.BadRequestError as exc:
            if not _is_tool_use_failed_error(exc):
                raise
            logger.warning(
                "Tool-calling failed after retries (%s); falling back to "
                "deterministic tool execution.",
                redact_secrets(str(exc)),
            )
            return _analyze_with_deterministic_fallback(resume_text, job_description, messages)

        message = response.choices[0].message

        if not message.tool_calls:
            return _parse_final_response(message.content)

        messages.append(message.model_dump())
        for tool_call in message.tool_calls:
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
    resume_text: str, job_description: str, messages: list[dict]
) -> ResumeAnalysisResponse:
    """Used when the model can't reliably make tool calls at all: run both
    tools directly in Python (no LLM involved) and ask for the final JSON in
    a plain completion call with no tools attached."""
    coverage_score = score_keyword_coverage(resume_text, job_description)
    interview_questions = retrieve_interview_questions([job_description])

    fallback_prompt = {
        "role": "user",
        "content": (
            "Tool calling isn't available right now, so these were computed "
            "directly instead:\n"
            f"- score_keyword_coverage result: {coverage_score}\n"
            f"- retrieve_interview_questions result: {json.dumps(interview_questions)}\n"
            "Use the score to heavily inform match_score, and adapt the "
            "retrieved questions into interview_questions as instructed "
            "earlier. Now return ONLY the final JSON object - no tools, no "
            "markdown, no commentary."
        ),
    }
    response = litellm.completion(
        model=config.MODEL_NAME,
        messages=messages + [fallback_prompt],
        response_format={"type": "json_object"},
    )
    return _parse_final_response(response.choices[0].message.content)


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


def _try_parse(raw_content: str) -> ResumeAnalysisResponse | None:
    candidate = _extract_json_candidate(raw_content)
    if not candidate:
        return None

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None

    try:
        return ResumeAnalysisResponse(**parsed)
    except (TypeError, ValidationError):
        return None


def _repair_json_via_llm(raw_content: str) -> str:
    """Last-resort fallback: ask the model to convert its own (malformed)
    output into strict JSON, in a call with no tools - so response_format
    json_object is safe to use here even on providers (Groq) that reject it
    alongside tools."""
    repair_messages = [
        {
            "role": "system",
            "content": (
                "Convert the text you're given into a single valid JSON object "
                "matching exactly this shape, with no markdown formatting, no "
                "code fences, and no commentary before or after it:\n"
                f"{RESPONSE_JSON_SCHEMA_HINT}"
            ),
        },
        {"role": "user", "content": raw_content or ""},
    ]
    response = litellm.completion(
        model=config.MODEL_NAME,
        messages=repair_messages,
        response_format={"type": "json_object"},
    )
    return response.choices[0].message.content or ""


def _parse_final_response(raw_content: str) -> ResumeAnalysisResponse:
    result = _try_parse(raw_content)
    if result is not None:
        return result

    logger.warning(
        "Could not parse LLM output as JSON on first attempt: %r",
        truncate(redact_secrets(raw_content or "")),
    )

    repaired_content = _repair_json_via_llm(raw_content)
    result = _try_parse(repaired_content)
    if result is not None:
        return result

    logger.warning(
        "Repair attempt also failed to produce valid JSON: %r",
        truncate(redact_secrets(repaired_content or "")),
    )

    raise HTTPException(
        status_code=502,
        detail=(
            "The AI model didn't return a properly formatted analysis, even "
            "after an automatic retry. Please try again."
        ),
    )
