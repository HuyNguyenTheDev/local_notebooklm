"""Every question leaves a complete trace, without the texts of the user."""

import asyncio
import json
from uuid import UUID, uuid4

import pytest

from backend.ai.rag.library import Library
from backend.ai.rag.retrieval import SearchUnavailable
from backend.core.config import get_settings
from backend.infra import openrouter
from backend.modules.chat.service import stream_answer
from tests.integration.conftest import ask, upload

ARGUMENTS = json.dumps({"query": "SECRET query", "keywords": "SECRET keywords"})
SEARCH = {"index": 0, "id": "1", "function": {"name": "search_documents", "arguments": ARGUMENTS}}


@pytest.fixture
def model(monkeypatch):
    """A model that thinks, searches and answers. Unlike `llm_calls`, it uses the real client."""
    monkeypatch.setattr(get_settings(), "openrouter_api_key", "test")

    async def stream(_path, payload):
        if payload["messages"][-1]["role"] == "user":
            yield {"choices": [{"delta": {"reasoning_details": [{"text": "SECRET thought"}]}}]}
            yield {"choices": [{"delta": {"tool_calls": [SEARCH]}}]}
        else:
            yield {"choices": [{"delta": {"content": "SECRET answer [c1]"}}]}
        yield {"usage": {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001}}

    monkeypatch.setattr(openrouter, "stream", stream)


def ask_twice(client, workspace):
    upload(client, workspace, ("SECRET name.txt", "SECRET passage"))
    session_id = ask(client, workspace, "SECRET question")[0]["session_id"]
    assert ask(client, workspace, "SECRET again", session_id=session_id)[-1] == {"type": "done"}
    return session_id


def test_a_question_has_all_its_steps(client, workspace, model, traces):
    session_id = ask_twice(client, workspace)
    user_id = client.get("/auth/me").json()["id"]

    steps = traces()
    first, second = (step for step in steps if step.name == "chat")
    names = ["call_model", "search_documents", "call_model"]
    for question, expected in ((first, names), (second, ["recall", *names])):
        children = [step for step in steps if step.parent and step.parent == question.context]
        assert [step.name for step in children] == expected
    for step in steps:
        assert step.attributes["user.id"] == user_id
        assert step.attributes["session.id"] == session_id
        assert "langfuse.observation.level" not in step.attributes
    assert sum(step.name == "call_model" for step in steps) == 4


def test_texts_are_sent_only_when_it_is_turned_on(client, workspace, model, traces, monkeypatch):
    ask_twice(client, workspace)
    assert not [step.name for step in traces() if "SECRET" in step.to_json()]

    monkeypatch.setattr(get_settings(), "langfuse_send_content", True)
    ask(client, workspace, "SECRET question")
    sent = "".join(step.to_json() for step in traces())
    for text in ("question", "query", "keywords", "name.txt", "passage", "answer"):
        assert f"SECRET {text}" in sent


def test_a_failed_question_is_marked(client, workspace, model, traces, monkeypatch):
    async def search(*_args):
        raise SearchUnavailable

    monkeypatch.setattr(Library, "search", search)
    events = ask(client, workspace, "Anything?")
    assert events[-1]["type"] == "error"

    search, question = (s for s in traces() if s.name in ("search_documents", "chat"))
    assert search.attributes["langfuse.observation.level"] == "ERROR"
    assert question.attributes["langfuse.observation.status_message"] == "search_unavailable"


def test_the_trace_is_closed_when_the_user_leaves(client, workspace, run, traces, monkeypatch):
    async def stream(_path, _payload):
        yield {"choices": [{"delta": {"content": "Half an"}}]}
        await asyncio.Event().wait()  # The rest never comes

    monkeypatch.setattr(openrouter, "stream", stream)

    async def leave():
        workspace_id = UUID(workspace.split("/")[-1])
        events = stream_answer(uuid4(), workspace_id, uuid4(), "Hello", [], "hybrid", None)
        async for event in events:
            if event["type"] == "token":
                break
        await events.aclose()
        await asyncio.sleep(0.2)

    run(leave)

    steps = traces()
    assert sorted(step.name for step in steps) == ["call_model", "chat"]
    for step in steps:
        assert step.attributes["langfuse.observation.status_message"] == "The user left"
