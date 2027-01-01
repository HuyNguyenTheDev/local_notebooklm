"""What the chat agent remembers between questions, in a real Postgres."""

import pytest
from sqlalchemy import text

from backend.core.db import open_session
from backend.infra import checkpoints
from backend.infra.llm import LLMUnavailable
from tests.integration.conftest import ask, create_workspace, upload

CATS = "Cats sleep most of the day."
DOGS = "Dogs bark at the mailman."
TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


@pytest.fixture
def documents(client, workspace):
    return upload(client, workspace, ("cats.txt", CATS), ("dogs.txt", DOGS))


@pytest.fixture
def session_id(client, workspace, documents, llm_calls):
    """A chat that has found both documents. Questions that start with "Hello" search nothing."""
    events = ask(client, workspace, "Cats and dogs")
    llm_calls.clear()
    return events[0]["session_id"]


def recalled(llm_calls):
    messages = [m["content"] for m in llm_calls[-1] if m.get("tool_call_id") == "memory"]
    return [name for name, content in (("cats", CATS), ("dogs", DOGS)) if content in str(messages)]


def stored(run, session_id):
    """Everything that LangGraph has about a chat, as text."""

    async def read():
        async with open_session() as session:
            rows = []
            for table in TABLES:
                found = await session.execute(
                    text(f"SELECT t::text FROM {table} t WHERE thread_id = :id"), {"id": session_id}
                )
                rows += found.scalars().all()
            return rows

    return run(read)


def test_a_follow_up_gets_the_passages_again(client, workspace, session_id, llm_calls):
    events = ask(client, workspace, "Hello again", session_id=session_id)

    assert recalled(llm_calls) == ["cats", "dogs"]
    step = next(event for event in events if event["type"] == "steps")["steps"][0]
    assert step["kind"] == "recalling"
    # The answer cites nothing, so there is nothing to show.
    assert next(event for event in events if event["type"] == "sources")["sources"] == []


def test_the_memory_survives_a_restart(client, workspace, session_id, llm_calls, run):
    async def restart():
        await checkpoints.get_pool().close()
        checkpoints.get_pool.cache_clear()
        checkpoints.get_checkpointer.cache_clear()
        await checkpoints.get_pool().open()

    run(restart)
    ask(client, workspace, "Hello again", session_id=session_id)

    assert recalled(llm_calls) == ["cats", "dogs"]


def test_a_deleted_document_is_forgotten(client, workspace, documents, session_id, llm_calls):
    assert client.delete(f"{workspace}/documents/{documents[0]['id']}").status_code == 204

    ask(client, workspace, "Hello again", session_id=session_id)

    assert recalled(llm_calls) == ["dogs"]


def test_a_document_that_is_not_selected_is_not_used(
    client, workspace, documents, session_id, llm_calls
):
    def ask_with(*selected):
        ids = [document["id"] for document in selected]
        ask(client, workspace, "Hello again", session_id=session_id, document_ids=ids)
        return recalled(llm_calls)

    assert ask_with(documents[1]) == ["dogs"]
    assert ask_with() == []
    assert ask_with(*documents) == ["cats", "dogs"]


def test_chats_do_not_share_a_memory(client, workspace, session_id, llm_calls):
    ask(client, workspace, "Hello again")

    assert recalled(llm_calls) == []


def test_a_question_that_fails_does_not_break_the_chat(
    client, workspace, session_id, llm_calls, monkeypatch
):
    async def fail(*_args, **_options):
        raise LLMUnavailable
        yield

    with monkeypatch.context() as broken:
        broken.setattr("backend.ai.agents.chat.stream_message", fail)
        events = ask(client, workspace, "Hello again", session_id=session_id)
        assert events[-1]["type"] == "error"

    events = ask(client, workspace, "Hello again", session_id=session_id)

    assert events[-1]["type"] == "done"
    assert recalled(llm_calls) == ["cats", "dogs"]


def test_only_ids_are_stored_and_they_go_with_the_chat(client, workspace, session_id, run):
    rows = stored(run, session_id)
    assert rows != []
    # Postgres shows the stored bytes as hexadecimal digits.
    for secret in ("Cats", "cats.txt", "Cats and dogs"):
        assert not any(secret in row or secret.encode().hex() in row for row in rows)

    assert client.delete(f"{workspace}/chat/sessions/{session_id}").status_code == 204

    assert stored(run, session_id) == []


def test_the_memory_goes_with_the_workspace(client, run, llm_calls):
    workspace = create_workspace(client)
    upload(client, workspace, ("cats.txt", CATS))
    session_id = ask(client, workspace, "Cats")[0]["session_id"]
    assert stored(run, session_id) != []

    assert client.delete(workspace).status_code == 204

    assert stored(run, session_id) == []
