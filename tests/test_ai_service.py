"""Tests for ai_service's agent loop, using a mocked LiteLLM completion call.

The agent may call tools before producing a final answer, so completion is
mocked with a sequence of responses: some with tool_calls, one final with plain
JSON content.
"""
import json

import pytest
from fastapi import HTTPException

from app.services import ai_service

VALID_LLM_JSON = json.dumps(
    {
        "match_score": 82,
        "summary": "Strong match with a few gaps in cloud experience.",
        "strengths": ["Python", "FastAPI"],
        "gaps": ["No AWS experience listed"],
        "resume_improvement_suggestions": ["Quantify impact with metrics"],
        "tailored_bullet_points": ["Built a FastAPI service handling X requests/day"],
        "interview_questions": ["Tell me about a time you used FastAPI in production"],
        "recommended_keywords": ["AWS", "CI/CD"],
    }
)


class FakeFunctionCall:
    def __init__(self, name: str, arguments: dict):
        self.name = name
        self.arguments = json.dumps(arguments)


class FakeToolCall:
    def __init__(self, call_id: str, name: str, arguments: dict):
        self.id = call_id
        self.function = FakeFunctionCall(name, arguments)


class FakeMessage:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls

    def model_dump(self):
        return {"role": "assistant", "content": self.content, "tool_calls": self.tool_calls}


def _fake_response(message: FakeMessage):
    choice = type("FakeChoice", (), {"message": message})()
    return type("FakeResponse", (), {"choices": [choice]})()


def _make_tool_use_failed_error():
    return ai_service.litellm.BadRequestError(
        message=(
            "litellm.BadRequestError: GroqException - "
            '{"error":{"message":"Failed to call a function.",'
            '"type":"invalid_request_error","code":"tool_use_failed",'
            '"failed_generation":"<function=retrieve_interview_questions,{...}>"}}'
        ),
        model="groq/llama-3.3-70b-versatile",
        llm_provider="groq",
    )


def test_analyze_resume_executes_tool_call_then_returns_final_answer(monkeypatch):
    tool_call = FakeToolCall(
        "call_1",
        "score_keyword_coverage",
        {"resume_text": "some resume", "job_description": "some job description"},
    )
    responses = [
        _fake_response(FakeMessage(content=None, tool_calls=[tool_call])),
        _fake_response(FakeMessage(content=VALID_LLM_JSON, tool_calls=None)),
    ]
    calls = iter(responses)
    monkeypatch.setattr(ai_service.litellm, "completion", lambda **kwargs: next(calls))

    result = ai_service.analyze_resume("some resume", "some job description")

    assert result.match_score == 82
    assert "Python" in result.strengths


def test_analyze_resume_parses_markdown_fenced_json(monkeypatch):
    fenced_content = f"```json\n{VALID_LLM_JSON}\n```"
    monkeypatch.setattr(
        ai_service.litellm,
        "completion",
        lambda **kwargs: _fake_response(FakeMessage(content=fenced_content, tool_calls=None)),
    )

    result = ai_service.analyze_resume("some resume", "some job description")

    assert result.match_score == 82


def test_analyze_resume_parses_json_with_surrounding_prose(monkeypatch):
    wrapped_content = (
        f"Sure, here is the analysis:\n{VALID_LLM_JSON}\nLet me know if you need anything else!"
    )
    monkeypatch.setattr(
        ai_service.litellm,
        "completion",
        lambda **kwargs: _fake_response(FakeMessage(content=wrapped_content, tool_calls=None)),
    )

    result = ai_service.analyze_resume("some resume", "some job description")

    assert result.match_score == 82


def test_analyze_resume_repairs_invalid_response_via_second_call(monkeypatch):
    responses = [
        _fake_response(FakeMessage(content="I couldn't produce JSON, sorry!", tool_calls=None)),
        _fake_response(FakeMessage(content=VALID_LLM_JSON, tool_calls=None)),
    ]
    calls = iter(responses)
    call_count = {"n": 0}

    def fake_completion(**kwargs):
        call_count["n"] += 1
        return next(calls)

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)

    result = ai_service.analyze_resume("some resume", "some job description")

    assert result.match_score == 82
    assert call_count["n"] == 2


def test_analyze_resume_raises_clean_error_when_repair_also_fails(monkeypatch):
    monkeypatch.setattr(
        ai_service.litellm,
        "completion",
        lambda **kwargs: _fake_response(FakeMessage(content="not valid json", tool_calls=None)),
    )

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume("some resume", "some job description")

    assert exc_info.value.status_code == 502
    # The client-facing message should be a clean, stable sentence - not a
    # raw json.JSONDecodeError leaking implementation details.
    assert "Expecting value" not in exc_info.value.detail
    assert "didn't return a properly formatted analysis" in exc_info.value.detail


def test_analyze_resume_retries_tool_call_after_tool_use_failed(monkeypatch):
    responses = [
        _make_tool_use_failed_error(),
        _fake_response(FakeMessage(content=VALID_LLM_JSON, tool_calls=None)),
    ]
    call_count = {"n": 0}

    def fake_completion(**kwargs):
        call_count["n"] += 1
        result = responses[call_count["n"] - 1]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)

    result = ai_service.analyze_resume("some resume", "some job description")

    assert result.match_score == 82
    assert call_count["n"] == 2


def test_analyze_resume_falls_back_to_deterministic_tools_when_tool_calling_keeps_failing(
    monkeypatch,
):
    def fake_completion(**kwargs):
        if kwargs.get("tools"):
            raise _make_tool_use_failed_error()
        return _fake_response(FakeMessage(content=VALID_LLM_JSON, tool_calls=None))

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)
    monkeypatch.setattr(
        ai_service, "retrieve_interview_questions", lambda topics: ["Canned question?"]
    )

    result = ai_service.analyze_resume(
        "Python engineer with FastAPI experience", "Looking for a Python engineer"
    )

    assert result.match_score == 82


def test_analyze_resume_fallback_still_raises_clean_502_if_final_answer_fails(monkeypatch):
    def fake_completion(**kwargs):
        if kwargs.get("tools"):
            raise _make_tool_use_failed_error()
        return _fake_response(FakeMessage(content="not valid json", tool_calls=None))

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)
    monkeypatch.setattr(
        ai_service, "retrieve_interview_questions", lambda topics: ["Canned question?"]
    )

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(
            "Python engineer with FastAPI experience", "Looking for a Python engineer"
        )

    assert exc_info.value.status_code == 502
    assert "Expecting value" not in exc_info.value.detail
    assert "didn't return a properly formatted analysis" in exc_info.value.detail


def test_analyze_resume_raises_if_agent_never_converges(monkeypatch):
    tool_call = FakeToolCall(
        "call_1",
        "score_keyword_coverage",
        {"resume_text": "some resume", "job_description": "some job description"},
    )
    monkeypatch.setattr(
        ai_service.litellm,
        "completion",
        lambda **kwargs: _fake_response(FakeMessage(content=None, tool_calls=[tool_call])),
    )

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume("some resume", "some job description")

    assert exc_info.value.status_code == 502
