"""What goes to Langfuse, and that the app does not need it."""

import asyncio
import json
import time
from uuid import uuid4

import pytest
from pydantic import SecretStr

from backend.core.config import get_settings
from backend.infra import llm, openrouter, tracing
from backend.infra.llm import LLMUnavailable


def start_trace(name="chat"):
    return tracing.start_trace(name, user_id=uuid4(), session_id=uuid4())


async def test_tokens_and_the_real_cost_are_recorded_once(monkeypatch, traces):
    async def stream(_path, _payload):
        yield {"id": "gen-1", "choices": [{"delta": {"content": "Hi"}}]}
        yield {
            "usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 20,
                "cost": 0.0015,
                "prompt_tokens_details": {"cached_tokens": 700, "cache_write_tokens": 100},
            }
        }

    monkeypatch.setattr(openrouter, "stream", stream)
    trace = start_trace()
    _ = [part async for part in llm.stream_message([], [], allow_tools=False)]
    trace.end()

    step = traces()[0].attributes
    assert step["langfuse.observation.type"] == "generation"
    assert step["langfuse.observation.model.name"] == get_settings().chat_model
    assert json.loads(step["langfuse.observation.cost_details"]) == {"total": 0.0015}
    assert json.loads(step["langfuse.observation.usage_details"]) == {
        "input": 200,
        "cache_read_input_tokens": 700,
        "cache_creation_input_tokens": 100,
        "output": 20,
    }


async def test_a_failed_call_is_marked_without_the_text_of_the_error(monkeypatch, traces):
    async def stream(_path, _payload):
        raise openrouter.OpenRouterError("SECRET")
        yield

    monkeypatch.setattr(openrouter, "stream", stream)
    trace = start_trace()
    with pytest.raises(LLMUnavailable):
        _ = [part async for part in llm.stream_message([], [], allow_tools=False)]
    trace.end("model_unavailable")

    call, question = traces()
    assert call.attributes["langfuse.observation.level"] == "ERROR"
    assert call.attributes["langfuse.observation.status_message"] == "LLMUnavailable"
    assert question.attributes["langfuse.observation.status_message"] == "model_unavailable"
    assert "SECRET" not in call.to_json() + question.to_json()


async def test_steps_inside_a_group_belong_to_it(traces):
    trace = start_trace()
    with tracing.trace_group("group"):
        with tracing.trace_step("inside", "tool"):
            pass
    with tracing.trace_step("after", "tool"):
        pass
    trace.end()

    steps = {step.name: step for step in traces()}
    assert steps["inside"].parent.span_id == steps["group"].context.span_id
    assert steps["group"].parent.span_id == steps["chat"].context.span_id
    assert steps["after"].parent.span_id == steps["chat"].context.span_id


async def test_questions_at_the_same_time_do_not_mix(traces):
    async def ask(name):
        trace = start_trace(name)
        await asyncio.sleep(0)
        with tracing.trace_step(f"step of {name}", "tool"):
            await asyncio.sleep(0)
        trace.end()

    await asyncio.gather(ask("first"), ask("second"))

    steps = {step.name: step for step in traces()}
    for name in ("first", "second"):
        assert steps[f"step of {name}"].parent.span_id == steps[name].context.span_id


def test_without_keys_nothing_is_recorded(monkeypatch):
    monkeypatch.setattr(get_settings(), "langfuse_public_key", "")
    tracing.connect()
    assert tracing._client is None

    trace = start_trace()
    with tracing.trace_step("search", "tool", input="q") as step:
        step.update(output="found")
    trace.end()


def test_a_problem_in_langfuse_does_not_reach_the_app(monkeypatch, traces):
    def fail(*_args, **_kwargs):
        raise RuntimeError("Langfuse is broken")

    trace = start_trace()
    monkeypatch.setattr(trace._observation, "start_observation", fail)
    monkeypatch.setattr(trace._observation, "update", fail)

    with tracing.trace_step("search", "tool") as step:
        step.update(metadata={"passages": 1})
    trace.update(output="text")
    trace.end("internal")


async def test_a_server_that_does_not_answer_costs_no_time(monkeypatch):
    settings = get_settings()
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "true")
    monkeypatch.setattr(settings, "langfuse_public_key", f"test-{uuid4()}")
    monkeypatch.setattr(settings, "langfuse_secret_key", SecretStr("test"))
    monkeypatch.setattr(settings, "langfuse_base_url", "http://127.0.0.1:9")
    tracing.connect()

    started = time.monotonic()
    trace = start_trace()
    with tracing.trace_step("search", "tool"):
        pass
    trace.end()
    assert time.monotonic() - started < 0.5

    await tracing.disconnect()
    assert time.monotonic() - started < 15
