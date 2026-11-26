"""Tests for ai_service's agent loop, using a mocked LiteLLM completion call.

The agent may call its retrieval tool before producing a final answer, so
completion is mocked with a sequence of responses: some with tool_calls, one
final with plain JSON content.
"""
import json

import litellm
import pytest
from fastapi import HTTPException

import datetime as dt

from app import config
from app.services import ai_service, tools
from tests.synthetic_data import (
    AUDIT_FABRICATED_BULLETS,
    JOB_DESCRIPTION,
    RESUME,
    llm_output,
    llm_output_json,
)

VALID_LLM_JSON = llm_output_json()
REFERENCE_DATE = dt.date(2026, 11, 25)


class FakeFunctionCall:
    def __init__(self, name: str, arguments):
        self.name = name
        # Raw strings are passed through as-is to simulate malformed JSON.
        self.arguments = arguments if isinstance(arguments, str) else json.dumps(arguments)


class FakeToolCall:
    def __init__(self, call_id: str, name: str, arguments):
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


def _final(content: str = VALID_LLM_JSON):
    return _fake_response(FakeMessage(content=content, tool_calls=None))


def _tool_turn(*tool_calls):
    return _fake_response(FakeMessage(content=None, tool_calls=list(tool_calls)))


def _retrieval_call(call_id="call_1", arguments=None):
    return FakeToolCall(
        call_id,
        "retrieve_interview_questions",
        {"topics": ["kubernetes"]} if arguments is None else arguments,
    )


class Recorder:
    """Fake litellm.completion that replays scripted responses (or raises
    scripted exceptions) and records every call's kwargs."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake_retrieval(monkeypatch):
    """Replaces the RAG lookup (embedding calls) with a canned answer and
    records the topics it was called with."""
    seen = []

    def retrieve(topics, profile, k=5):
        seen.append(", ".join(topics))
        return [{"id": "be-canned", "question": "Canned question?", "topic": "api", "similarity": 0.9}]

    monkeypatch.setattr(tools.rag_service, "retrieve", retrieve)
    return seen


@pytest.fixture(autouse=True)
def _no_backoff_sleep(monkeypatch):
    monkeypatch.setattr(ai_service.time, "sleep", lambda seconds: None)


def _install(monkeypatch, recorder):
    monkeypatch.setattr(ai_service.litellm, "completion", recorder)
    return recorder


def _make_tool_use_failed_error():
    return ai_service.litellm.BadRequestError(
        message=(
            "litellm.BadRequestError: GroqException - "
            '{"error":{"message":"Failed to call a function.",'
            '"type":"invalid_request_error","code":"tool_use_failed",'
            '"failed_generation":"<function=retrieve_interview_questions,{...}>"}}'
        ),
        model="groq/openai/gpt-oss-120b",
        llm_provider="groq",
    )


def _tool_messages(recorder, call_index=-1):
    return [m for m in recorder.calls[call_index]["messages"] if m.get("role") == "tool"]


# --- Agent loop and tools --------------------------------------------------------


def test_analyze_resume_executes_retrieval_tool_then_returns_final_answer(
    monkeypatch, fake_retrieval
):
    recorder = _install(monkeypatch, Recorder(_tool_turn(_retrieval_call()), _final()))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert fake_retrieval == ["kubernetes"]
    tool_result = json.loads(_tool_messages(recorder)[0]["content"])
    assert tool_result["questions"] == [{"id": "be-canned", "question": "Canned question?"}]
    assert "backend" in tool_result["role_domains"]


def test_requirements_and_candidate_facts_are_sent_as_data(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_final()))

    ai_service.analyze_resume(RESUME, JOB_DESCRIPTION, reference_date=REFERENCE_DATE)

    user_message = recorder.calls[0]["messages"][1]["content"]
    assert "<job_requirements>" in user_message and "<candidate_facts>" in user_message
    assert '"reference_date": "2026-11-25"' in user_message
    assert "<keyword_analysis>" not in user_message  # lexical coverage is no longer a score anchor


def test_model_match_score_is_ignored(monkeypatch):
    _install(monkeypatch, Recorder(_final(llm_output_json(match_score=3))))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION, reference_date=REFERENCE_DATE)

    assert result.match_score == result.score_breakdown.final_score
    assert result.match_score != 3


def test_keyword_scorer_is_no_longer_an_agent_tool(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_final()))

    ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    tool_names = [t["function"]["name"] for t in recorder.calls[0]["tools"]]
    assert tool_names == ["retrieve_interview_questions"]


def test_model_calling_removed_keyword_tool_gets_error_result(monkeypatch):
    stale_call = FakeToolCall(
        "call_1",
        "score_keyword_coverage",
        {"resume_text": "edited resume", "job_description": "edited jd"},
    )
    recorder = _install(monkeypatch, Recorder(_tool_turn(stale_call), _final()))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert "Unknown tool" in json.loads(_tool_messages(recorder)[0]["content"])["error"]


@pytest.mark.parametrize(
    "bad_arguments",
    [
        "{not valid json",
        "",
        {"topics": 123},
        {"topics": []},
        {"topics": ["", "   "]},
        {"wrong_name": ["python"]},
        ["python"],
    ],
)
def test_malformed_tool_arguments_are_returned_to_model_not_raised(
    monkeypatch, fake_retrieval, bad_arguments
):
    recorder = _install(
        monkeypatch, Recorder(_tool_turn(_retrieval_call(arguments=bad_arguments)), _final())
    )

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert fake_retrieval == []  # never reached the embedding call
    assert "error" in json.loads(_tool_messages(recorder)[0]["content"])


def test_string_topics_are_accepted_and_topics_are_bounded(monkeypatch, fake_retrieval):
    many_long_topics = ["x" * 500] * 50
    _install(
        monkeypatch,
        Recorder(
            _tool_turn(
                _retrieval_call("c1", {"topics": "python"}),
                _retrieval_call("c2", {"topics": many_long_topics}),
            ),
            _final(),
        ),
    )

    ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert fake_retrieval[0] == "python"
    bounded_query = fake_retrieval[1].split(", ")
    assert len(bounded_query) == tools.MAX_TOPICS
    assert all(len(topic) == tools.MAX_TOPIC_LENGTH for topic in bounded_query)


def test_tool_calls_per_request_are_capped(monkeypatch, fake_retrieval):
    burst = [_retrieval_call(f"call_{i}") for i in range(6)]
    recorder = _install(monkeypatch, Recorder(_tool_turn(*burst), _final()))

    ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert len(fake_retrieval) == ai_service.MAX_TOOL_CALLS_PER_REQUEST
    results = [json.loads(m["content"]) for m in _tool_messages(recorder)]
    assert sum("error" in r for r in results) == 6 - ai_service.MAX_TOOL_CALLS_PER_REQUEST


def test_last_iteration_disables_tools_and_loop_is_bounded(monkeypatch, fake_retrieval):
    recorder = _install(monkeypatch, Recorder(_tool_turn(_retrieval_call())))

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert exc_info.value.status_code == 502
    assert len(recorder.calls) == ai_service.MAX_AGENT_ITERATIONS
    assert [c["tool_choice"] for c in recorder.calls] == ["auto", "auto", "none"]


def test_last_iteration_answer_is_accepted(monkeypatch, fake_retrieval):
    recorder = _install(
        monkeypatch,
        Recorder(_tool_turn(_retrieval_call("a")), _tool_turn(_retrieval_call("b")), _final()),
    )

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert recorder.calls[-1]["tool_choice"] == "none"


# --- Generation parameters and retries --------------------------------------------


def test_every_llm_call_sets_explicit_generation_limits(monkeypatch, fake_retrieval):
    recorder = _install(
        monkeypatch, Recorder(_tool_turn(_retrieval_call()), _final("not json"), _final())
    )

    ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert len(recorder.calls) == 3  # tool turn, final, repair
    for call in recorder.calls:
        assert call["model"] == config.MODEL_NAME
        assert call["temperature"] == config.LLM_TEMPERATURE
        assert call["max_tokens"] == config.LLM_MAX_OUTPUT_TOKENS
        assert call["timeout"] == config.LLM_TIMEOUT_SECONDS
        assert call["num_retries"] == 0


def _timeout():
    return litellm.Timeout(message="timed out", model="m", llm_provider="groq")


def test_transient_error_is_retried_once_then_succeeds(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_timeout(), _final()))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert len(recorder.calls) == 2


def test_transient_error_retries_are_bounded(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_timeout()))

    with pytest.raises(litellm.Timeout):
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert len(recorder.calls) == config.LLM_TRANSIENT_RETRIES + 1


@pytest.mark.parametrize(
    "error",
    [
        litellm.RateLimitError(message="tokens per minute (TPM)", llm_provider="groq", model="m"),
        litellm.NotFoundError(message="model_not_found", model="m", llm_provider="groq"),
    ],
)
def test_rate_limit_and_config_errors_are_not_retried(monkeypatch, error):
    """Phase 1 handling in main.py depends on these propagating untouched."""
    recorder = _install(monkeypatch, Recorder(error))

    with pytest.raises(type(error)):
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert len(recorder.calls) == 1


# --- Parsing, repair and empty responses ------------------------------------------


def test_analyze_resume_parses_markdown_fenced_json(monkeypatch):
    _install(monkeypatch, Recorder(_final(f"```json\n{VALID_LLM_JSON}\n```")))

    assert ai_service.analyze_resume(RESUME, JOB_DESCRIPTION).summary.startswith("Solid")


def test_analyze_resume_parses_json_with_surrounding_prose(monkeypatch):
    wrapped = f"Sure, here is the analysis:\n{VALID_LLM_JSON}\nLet me know!"
    _install(monkeypatch, Recorder(_final(wrapped)))

    assert ai_service.analyze_resume(RESUME, JOB_DESCRIPTION).summary.startswith("Solid")


@pytest.mark.parametrize("empty_content", [None, "", "   \n  "])
def test_empty_model_response_is_never_repaired_into_an_analysis(monkeypatch, empty_content):
    recorder = _install(monkeypatch, Recorder(_final(empty_content), _final()))

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert exc_info.value.status_code == 502
    assert exc_info.value.detail == ai_service.EMPTY_RESPONSE_DETAIL
    assert len(recorder.calls) == 1  # no repair call was made


def test_repair_call_receives_original_context(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_final("I couldn't produce JSON, sorry!"), _final()))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert result.summary.startswith("Solid")
    assert len(recorder.calls) == 2
    repair = recorder.calls[1]
    assert repair["response_format"] == {"type": "json_object"}
    assert "tools" not in repair
    contents = "\n".join(m["content"] for m in repair["messages"])
    assert RESUME in contents
    assert JOB_DESCRIPTION in contents
    assert "<job_requirements>" in contents
    assert {"role": "assistant", "content": "I couldn't produce JSON, sorry!"} in repair["messages"]


def test_analyze_resume_raises_clean_error_when_repair_also_fails(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_final("not valid json")))

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert exc_info.value.status_code == 502
    assert "Expecting value" not in exc_info.value.detail
    assert "didn't return a properly formatted analysis" in exc_info.value.detail
    assert len(recorder.calls) == 2  # exactly one bounded repair attempt


EMPTY_ANALYSIS = json.dumps(
    {
        "match_score": 0,
        "summary": "",
        "strengths": [],
        "gaps": [],
        "resume_improvement_suggestions": [],
        "tailored_bullet_points": [],
        "interview_questions": [],
        "recommended_keywords": [],
    }
)


def test_semantically_empty_analysis_is_rejected_even_if_schema_valid(monkeypatch):
    """Regression: during the audit, repairing an empty reply yielded exactly
    this (score 0, empty lists), which used to be returned as a real result."""
    recorder = _install(monkeypatch, Recorder(_final(EMPTY_ANALYSIS)))

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert exc_info.value.status_code == 502
    assert len(recorder.calls) == 2


def test_semantically_empty_first_answer_can_be_repaired(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_final(EMPTY_ANALYSIS), _final()))

    assert ai_service.analyze_resume(RESUME, JOB_DESCRIPTION).summary.startswith("Solid")
    assert len(recorder.calls) == 2


# --- Tool-calling fallback ------------------------------------------------------


def test_analyze_resume_retries_tool_call_after_tool_use_failed(monkeypatch):
    recorder = _install(monkeypatch, Recorder(_make_tool_use_failed_error(), _final()))

    assert ai_service.analyze_resume(RESUME, JOB_DESCRIPTION).summary.startswith("Solid")
    assert len(recorder.calls) == 2


def test_analyze_resume_falls_back_to_direct_retrieval_when_tool_calling_keeps_failing(
    monkeypatch,
):
    def fake_completion(**kwargs):
        if kwargs.get("tools"):
            raise _make_tool_use_failed_error()
        return _final()

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)
    monkeypatch.setattr(
        ai_service,
        "retrieve_interview_questions",
        lambda topics, profile=None: {"role_domains": ["backend"], "questions": [{"id": "be-canned", "question": "Canned question?"}]},
    )

    assert ai_service.analyze_resume(RESUME, JOB_DESCRIPTION).summary.startswith("Solid")


def test_analyze_resume_fallback_still_raises_clean_502_if_final_answer_fails(monkeypatch):
    def fake_completion(**kwargs):
        if kwargs.get("tools"):
            raise _make_tool_use_failed_error()
        return _final("not valid json")

    monkeypatch.setattr(ai_service.litellm, "completion", fake_completion)
    monkeypatch.setattr(
        ai_service,
        "retrieve_interview_questions",
        lambda topics, profile=None: {"role_domains": ["backend"], "questions": [{"id": "be-canned", "question": "Canned question?"}]},
    )

    with pytest.raises(HTTPException) as exc_info:
        ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert exc_info.value.status_code == 502
    assert "didn't return a properly formatted analysis" in exc_info.value.detail


# --- Grounding is applied to the final answer -------------------------------------


def test_fabricated_bullets_and_strengths_are_removed_from_final_result(monkeypatch):
    output = llm_output()
    output["tailored_bullet_points"] += [
        {"bullet": bullet, "evidence": "Containerized services with Docker and deployed them to AWS ECS"}
        for bullet in AUDIT_FABRICATED_BULLETS
    ]
    output["strengths"].append("Hands-on Kubernetes and Kafka experience")
    _install(monkeypatch, Recorder(_final(json.dumps(output))))

    result = ai_service.analyze_resume(RESUME, JOB_DESCRIPTION)

    assert len(result.tailored_bullet_points) == 2  # only the grounded ones
    assert result.tailored_bullet_points == [d.bullet for d in result.tailored_bullet_details]
    assert not any("Kubernetes" in s for s in result.strengths)
    assert result.removed_unsupported_items == len(AUDIT_FABRICATED_BULLETS) + 1


def test_logs_never_contain_resume_text(monkeypatch, caplog):
    """Parse/repair failures used to log (truncated) raw model output, which
    quotes the resume."""
    marker_resume = RESUME + "\nUNIQUE_PRIVATE_MARKER_123"
    leaky_output = f"Here you go: {marker_resume}"
    _install(monkeypatch, Recorder(_final(leaky_output)))

    with caplog.at_level("DEBUG"), pytest.raises(HTTPException):
        ai_service.analyze_resume(marker_resume, JOB_DESCRIPTION)

    assert "UNIQUE_PRIVATE_MARKER_123" not in caplog.text
    assert "Alex Morgan" not in caplog.text
