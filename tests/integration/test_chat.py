import pytest
from sqlalchemy import update

from backend.core.db import open_session
from backend.infra.llm import LLMUnavailable
from backend.modules.documents.models import Chunk
from tests.integration.conftest import ask, create_workspace, upload

POSTGRES = "Postgres stores data in tables and rows."
CATS = "Cats sleep most of the day."


def step(kind, text="", **result):
    empty = {
        "count": None,
        "filenames": [],
        "start": None,
        "total": None,
        "artifact_id": None,
        "is_new": True,
    }
    return {"kind": kind, "text": text, **empty, **result}


RECALLED = step("recalling", count=1, filenames=["db.txt"])
SEARCHED = step("searching", "Postgres tables and rows", count=1, filenames=["db.txt"])


def sources(events):
    found = next(event["sources"] for event in events if event["type"] == "sources")
    return [source["content"] for source in found]


def stored_messages(client, workspace, session_id):
    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    return [(message["role"], message["content"]) for message in messages]


@pytest.fixture
def documents(client, workspace):
    return upload(client, workspace, ("db.txt", POSTGRES), ("cats.txt", CATS))


def test_events_arrive_in_order(client, workspace, documents, llm_calls):
    events = ask(client, workspace, "Postgres tables and rows")

    session_id = client.get(f"{workspace}/chat/sessions").json()[0]["id"]
    assert events == [
        {"type": "session", "session_id": session_id},
        {"type": "steps", "steps": [step("searching", "Postgres tables and rows")]},
        {"type": "steps", "steps": [SEARCHED]},
        {"type": "token", "text": "fake "},
        {"type": "token", "text": "answer"},
        {
            "type": "sources",
            "sources": [
                {
                    "number": 1,
                    "filename": "db.txt",
                    "chunk_index": 0,
                    "page_start": None,
                    "page_end": None,
                    "content": POSTGRES,
                }
            ],
        },
        {"type": "done"},
    ]


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_the_model_gets_the_matching_chunk(client, workspace, documents, llm_calls, mode):
    events = ask(client, workspace, "Postgres tables and rows", search_mode=mode)

    assert sources(events) == [POSTGRES]
    assert llm_calls[1][-1]["content"] == f"[c1] (db.txt): {POSTGRES}"


def test_a_greeting_is_answered_without_a_search(
    client, workspace, documents, llm_calls, embedding_is_down
):
    events = ask(client, workspace, "Hello there")

    assert [event["type"] for event in events] == ["session", "token", "token", "sources", "done"]
    assert sources(events) == []


def test_suggested_questions_are_sent_and_saved(client, workspace, monkeypatch):
    histories = []

    async def stream_message(messages, _tools, *, allow_tools):
        histories.append([message["content"] for message in messages[1:]])
        text = "Hi.\n\n<next_questions>\nWhat next?\n</next_questions>"
        yield text
        yield {"role": "assistant", "content": text}

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)

    events = ask(client, workspace, "Hello")
    session_id = events[0]["session_id"]
    ask(client, workspace, "Hello again", session_id=session_id)

    assert events[-2:] == [{"type": "suggestions", "suggestions": ["What next?"]}, {"type": "done"}]
    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    assert [message["suggestions"] for message in messages[:2]] == [[], ["What next?"]]
    assert messages[1]["content"] == "Hi."
    assert histories[1] == ["Hello", "Hi.", "Hello again"]


def test_a_document_can_be_read_as_a_whole(client, workspace, documents, monkeypatch):
    async def stream_message(messages, _tools, *, allow_tools):
        if messages[-1]["role"] == "tool":
            yield {"role": "assistant", "content": "About cats [c1]."}
            return
        function = {"name": "read_document", "arguments": '{"document": 2, "start": 1}'}
        yield {"role": "assistant", "tool_calls": [{"id": "call", "function": function}]}

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)

    events = ask(client, workspace, "Summarize cats.txt")

    assert events[1] == {"type": "steps", "steps": [step("reading", "cats.txt")]}
    done = step("reading", "cats.txt", count=1, start=1, total=1)
    assert events[2] == {"type": "steps", "steps": [done]}
    assert sources(events) == [CATS]


def test_only_cited_sources_are_shown_with_their_own_numbers(
    client, workspace, documents, monkeypatch
):
    upload(client, workspace, ("dogs.txt", "Dogs bark."))

    async def stream_message(messages, _tools, *, allow_tools):
        if messages[-1]["role"] == "tool":
            yield {"role": "assistant", "content": "Cats [c2], and something made up [c9]."}
            return
        arguments = [f'{{"document": {number}, "start": 1}}' for number in (1, 2)]
        yield {
            "role": "assistant",
            "tool_calls": [
                {"id": text, "function": {"name": "read_document", "arguments": text}}
                for text in arguments
            ],
        }

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)

    events = ask(client, workspace, "Summarize both")

    shown = next(event["sources"] for event in events if event["type"] == "sources")
    assert [(source["number"], source["content"]) for source in shown] == [(2, CATS)]
    assert stored_sources(client, workspace, events[0]["session_id"]) == [[], shown]


def test_the_model_cannot_reach_another_workspace(client, workspace, documents, monkeypatch):
    other = create_workspace(client)
    upload(client, other, ("own.txt", "My own text."))
    results = []

    async def stream_message(messages, _tools, *, allow_tools):
        if messages[-1]["role"] == "tool":
            results.extend(message["content"] for message in messages if message["role"] == "tool")
            yield {"role": "assistant", "content": "ok"}
            return
        target = f'"workspace_id": "{workspace.split("/")[-1]}"'
        calls = [
            ("list_documents", f"{{{target}}}"),
            ("search_documents", f'{{"query": "{CATS}", "keywords": "cats", {target}}}'),
            ("read_document", f'{{"document": 1, "start": 1, {target}}}'),
            ("read_document", f'{{"document": 2, "start": 1, {target}}}'),
        ]
        yield {
            "role": "assistant",
            "tool_calls": [
                {"id": str(number), "function": {"name": name, "arguments": arguments}}
                for number, (name, arguments) in enumerate(calls)
            ],
        }

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)

    events = ask(client, other, "Read the other workspace")

    assert sources(events) == ["My own text."]
    assert results[0] == "1. own.txt (1 passages)"
    assert results[3].startswith("Error: there is no document 2.")
    assert not any(secret in result for result in results for secret in (CATS, POSTGRES))


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_search_never_returns_chunks_from_another_workspace(
    client, workspace, documents, llm_calls, mode
):
    other = create_workspace(client)

    # The first check proves there is something to leak.
    assert sources(ask(client, workspace, POSTGRES, search_mode=mode)) == [POSTGRES]
    assert sources(ask(client, other, POSTGRES, search_mode=mode)) == []


def test_bm25_ranks_a_rare_word_above_a_common_one(client, workspace, llm_calls):
    upload(
        client,
        workspace,
        ("a.txt", "database guide"),
        ("b.txt", "database manual"),
        ("c.txt", "vacuum manual"),
    )

    found = sources(ask(client, workspace, "database vacuum", search_mode="bm25"))

    assert found[0] == "vacuum manual"
    assert len(found) == 3


def test_conversation_is_saved_and_sent_as_history(client, workspace, documents, llm_calls):
    session_id = ask(client, workspace, "Hello first")[0]["session_id"]
    ask(client, workspace, "Hello second", session_id=session_id)

    assert stored_messages(client, workspace, session_id) == [
        ("user", "Hello first"),
        ("assistant", "fake answer"),
        ("user", "Hello second"),
        ("assistant", "fake answer"),
    ]
    # The first message is the system prompt.
    assert [m["content"] for m in llm_calls[0][1:]] == ["Hello first"]
    assert [m["content"] for m in llm_calls[1][1:]] == [
        "Hello first",
        "fake answer",
        "Hello second",
    ]


def stored_sources(client, workspace, session_id):
    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    return [message["sources"] for message in messages]


def test_sources_are_still_there_after_a_reload(client, workspace, documents, llm_calls):
    events = ask(client, workspace, "Postgres tables and rows")

    shown = next(event["sources"] for event in events if event["type"] == "sources")
    assert shown != []
    assert stored_sources(client, workspace, events[0]["session_id"]) == [[], shown]


def test_steps_are_still_there_after_a_reload(client, workspace, documents, llm_calls):
    session_id = ask(client, workspace, "Postgres tables and rows")[0]["session_id"]
    ask(client, workspace, "Hello", session_id=session_id)

    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    assert [message["steps"] for message in messages] == [[], [SEARCHED], [], [RECALLED]]


def test_the_other_sources_keep_their_numbers_when_a_document_is_deleted(
    client, workspace, llm_calls
):
    upload(client, workspace, ("a.txt", "Red apple."), ("b.txt", "Green apple."))
    session_id = ask(client, workspace, "apple")[0]["session_id"]
    _, [first, second] = stored_sources(client, workspace, session_id)
    assert (first["number"], second["number"]) == (1, 2)

    for document in client.get(f"{workspace}/documents").json():
        if document["filename"] == first["filename"]:
            client.delete(f"{workspace}/documents/{document['id']}")

    assert stored_sources(client, workspace, session_id) == [[], [second]]


def test_sources_show_the_current_name_and_the_pages(client, workspace, documents, llm_calls, run):
    async def add_pages():
        async with open_session() as session, session.begin():
            await session.execute(update(Chunk).values(page_start=4, page_end=8))

    run(add_pages)
    session_id = ask(client, workspace, POSTGRES)[0]["session_id"]
    client.patch(f"{workspace}/documents/{documents[0]['id']}", json={"filename": "new.txt"})

    _, [source] = stored_sources(client, workspace, session_id)
    assert (source["filename"], source["page_start"], source["page_end"]) == ("new.txt", 4, 8)


def test_new_chat_is_named_after_its_first_question(client, workspace, llm_calls):
    ask(client, workspace, f"  {'x' * 100}")

    listed = client.get(f"{workspace}/chat/sessions").json()
    assert [item["title"] for item in listed] == ["x" * 80]


@pytest.mark.parametrize("question", ["  ", "x" * 20_001])
def test_blank_or_too_long_question_is_rejected(client, workspace, llm_calls, question):
    assert client.post(f"{workspace}/chat", json={"question": question}).status_code == 422
    assert llm_calls == []


def test_vector_search_reports_an_embedding_outage(client, workspace, llm_calls, embedding_is_down):
    events = ask(client, workspace, "question", search_mode="vector")

    assert events[-1] == {"type": "error", "code": "search_unavailable"}
    assert stored_messages(client, workspace, events[0]["session_id"]) == [("user", "question")]


@pytest.mark.parametrize(
    "error, code", [(LLMUnavailable(), "model_unavailable"), (RuntimeError("bug"), "internal")]
)
def test_a_failure_halfway_keeps_the_question_but_saves_no_answer(
    client, workspace, monkeypatch, error, code
):
    async def fail(*_args, **_kwargs):
        yield "Half an ans"
        raise error

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", fail)

    events = ask(client, workspace, "question")

    assert events[-2:] == [
        {"type": "token", "text": "Half an ans"},
        {"type": "error", "code": code},
    ]
    assert stored_messages(client, workspace, events[0]["session_id"]) == [("user", "question")]


def test_hybrid_search_falls_back_to_bm25(
    client, workspace, documents, llm_calls, embedding_is_down
):
    events = ask(client, workspace, "Postgres tables", search_mode="hybrid")

    assert sources(events) == [POSTGRES]


def test_rename_and_delete_a_chat(client, workspace, llm_calls):
    session_id = ask(client, workspace, "question")[0]["session_id"]
    url = f"{workspace}/chat/sessions/{session_id}"

    assert client.patch(url, json={"title": " Notes "}).json()["title"] == "Notes"
    assert client.delete(url).status_code == 204
    assert client.get(f"{url}/messages").status_code == 404
