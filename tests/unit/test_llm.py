"""The canned streams copy the format of real OpenRouter answers."""

import json

import pytest
from pydantic import BaseModel

from backend.infra import llm
from backend.infra.usage import start_recording


def sse(*deltas, done=True):
    chunks = [{"choices": [{"index": 0, "delta": delta}]} for delta in deltas]
    lines = [": OPENROUTER PROCESSING", *(f"data: {json.dumps(chunk)}" for chunk in chunks)]
    return "\n\n".join([*lines, "data: [DONE]"] if done else lines) + "\n\n"


async def split_everywhere(text):
    """The worst case for a parser: one byte per network packet."""
    for byte in text.encode():
        yield bytes([byte])


async def read(tools=(), *, allow_tools=True):
    return [part async for part in llm.stream_message([], list(tools), allow_tools=allow_tools)]


async def test_text_arrives_in_pieces_and_then_as_a_whole(openrouter_api):
    openrouter_api(content=split_everywhere(sse({"content": "Xin "}, {"content": "chào\u2028"})))

    assert await read() == [
        "Xin ",
        "chào\u2028",
        {"role": "assistant", "content": "Xin chào\u2028"},
    ]


async def test_tool_calls_and_reasoning_are_put_back_together(openrouter_api):
    openrouter_api(
        text=sse(
            {"reasoning_details": [{"index": 0, "type": "reasoning.text", "text": "I "}]},
            {"reasoning_details": [{"index": 0, "type": "reasoning.text", "text": "think"}]},
            {"reasoning_details": [{"index": 0, "type": "reasoning.text", "signature": "s"}]},
            {"tool_calls": [{"index": 0, "id": "a", "function": {"name": "f", "arguments": ""}}]},
            {"tool_calls": [{"index": 0, "function": {"arguments": '{"x"'}}]},
            {"tool_calls": [{"index": 0, "function": {"arguments": ": 1}"}}]},
            {"tool_calls": [{"index": 1, "id": "b", "function": {"name": "g", "arguments": "{}"}}]},
        )
    )

    *thoughts, message = await read()

    assert thoughts == [llm.Thought("I "), llm.Thought("think")]
    assert message["reasoning_details"] == [
        {"index": 0, "type": "reasoning.text", "text": "I think", "signature": "s"}
    ]
    assert message["tool_calls"] == [
        {"id": "a", "type": "function", "function": {"name": "f", "arguments": '{"x": 1}'}},
        {"id": "b", "type": "function", "function": {"name": "g", "arguments": "{}"}},
    ]


async def test_tools_can_be_forbidden(openrouter_api):
    sent = openrouter_api(text=sse({"content": "Hi"}))

    await read([{"type": "function"}], allow_tools=False)

    assert sent[0]["tools"] == [{"type": "function"}]
    assert sent[0]["tool_choice"] == "none"


@pytest.mark.parametrize(
    "status, body",
    [
        (401, '{"error": {"message": "bad key"}}'),
        (200, 'data: {"error": {"code": 502, "message": "provider down"}, "choices": []}\n\n'),
        (200, sse({"content": "Half an ans"}, done=False)),
    ],
    ids=["bad key", "error inside the stream", "connection lost"],
)
async def test_failures_raise(openrouter_api, status, body):
    openrouter_api(status, text=body)

    with pytest.raises(llm.LLMUnavailable):
        await read()


async def test_a_request_without_tools_does_not_mention_them(openrouter_api):
    # Some providers reject an empty tool list.
    sent = openrouter_api(text=sse({"content": "ok"}))

    await read(allow_tools=False)

    assert not {"tools", "tool_choice"} & sent[0].keys()


@pytest.mark.parametrize("model, is_cached", [("anthropic/claude", True), ("other/model", False)])
async def test_only_the_instructions_are_cached(openrouter_api, monkeypatch, model, is_cached):
    monkeypatch.setattr(llm.get_settings(), "chat_model", model)
    sent = openrouter_api(text=sse({"content": "ok"}))
    messages = [{"role": "system", "content": "Rules"}, {"role": "user", "content": "Hi"}]

    _ = [part async for part in llm.stream_message(messages, [], allow_tools=False)]

    cached = {"type": "text", "text": "Rules", "cache_control": {"type": "ephemeral"}}
    system = {"role": "system", "content": [cached] if is_cached else "Rules"}
    assert sent[0]["messages"] == [system, messages[1]]


# Answers in a fixed format


class Animal(BaseModel):
    name: str


def whole_answer(content):
    usage = {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001}
    return {"choices": [{"message": {"content": content}}], "usage": usage}


async def test_an_answer_in_a_fixed_format(openrouter_api):
    sent = openrouter_api(json=whole_answer('{"name": "cat"}'))
    calls = start_recording()

    assert await llm.complete([{"role": "user", "content": "Hi"}], Animal) == Animal(name="cat")

    [payload] = sent
    assert payload["response_format"]["json_schema"]["schema"] == Animal.model_json_schema()
    assert [(call.kind, call.input_tokens, call.output_tokens) for call in calls] == [
        ("chat", 100, 20)
    ]


@pytest.mark.parametrize("content", ['{"name": "ca', '{"color": "red"}', None])
async def test_an_answer_in_the_wrong_format_is_refused_but_counted(openrouter_api, content):
    openrouter_api(json=whole_answer(content))
    calls = start_recording()

    with pytest.raises(llm.LLMUnavailable):
        await llm.complete([], Animal)
    assert len(calls) == 1


async def test_an_outage_during_a_whole_answer(openrouter_api):
    openrouter_api(status=500, text="down")

    with pytest.raises(llm.LLMUnavailable):
        await llm.complete([], Animal)
