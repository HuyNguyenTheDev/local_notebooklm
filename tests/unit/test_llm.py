import json
from functools import partial

import httpx
import pytest

from backend.infra import llm


@pytest.fixture
def openrouter(monkeypatch):
    """Answer LLM requests with a canned response and record what was sent."""
    sent = []

    def respond_with(status=200, body=None):
        def handler(request):
            sent.append(json.loads(request.content))
            return httpx.Response(status, json=body)

        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        monkeypatch.setattr(httpx, "AsyncClient", client)
        return sent

    return respond_with


def answer(content, finish_reason="stop"):
    return {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}]}


async def test_answer_text_is_returned(openrouter):
    sent = openrouter(body=answer("Hi"))

    assert await llm.ask_llm("Q?", "Some context", []) == "Hi"
    assert sent[0]["messages"][-1]["content"] == "[Context]\nSome context\n\n[Question]\nQ?"


@pytest.mark.parametrize(
    "status, body",
    [
        (401, {"error": {"message": "bad key"}}),
        (200, {"error": {"message": "provider down"}}),
        (200, answer(None, "content_filter")),
        (200, answer("", "length")),
    ],
)
async def test_failures_are_never_returned_as_an_answer(openrouter, status, body):
    openrouter(status, body)

    with pytest.raises(llm.LLMUnavailable):
        await llm.ask_llm("Q?", "", [])


def test_history_is_trimmed_and_starts_with_the_user():
    roles = ["user", "assistant"] * 5
    history = [{"role": role, "content": str(i)} for i, role in enumerate(roles)]
    history.append({"role": "user", "content": "unanswered"})

    messages = llm.build_messages("Q?", "", history)

    assert messages[0]["role"] == "system"
    assert [message["content"] for message in messages[1:-1]] == ["6", "7", "8", "9", "unanswered"]
