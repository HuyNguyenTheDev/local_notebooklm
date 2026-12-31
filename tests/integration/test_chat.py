import pytest

from tests.integration.conftest import create_workspace, upload

POSTGRES = "Postgres stores data in tables and rows."
CATS = "Cats sleep most of the day."


def ask(client, workspace, question, **extra):
    body = {"question": question, "workspace_id": workspace["id"], **extra}
    return client.post("/chat", json=body)


@pytest.fixture
def documents(client, workspace):
    return upload(client, workspace, ("db.txt", POSTGRES), ("cats.txt", CATS)).json()


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_answer_uses_the_matching_chunk(client, workspace, documents, llm_calls, mode):
    response = ask(client, workspace, "Postgres tables and rows", search_mode=mode)

    assert response.status_code == 200
    assert response.json()["answer"] == "fake answer"
    assert response.json()["sources"] == [POSTGRES]
    assert llm_calls[0]["context"] == f"[Chunk 1]: {POSTGRES}"


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_search_never_returns_chunks_from_another_workspace(
    client, workspace, documents, llm_calls, mode
):
    other = create_workspace(client)

    # The first check proves there is something to leak.
    assert ask(client, workspace, POSTGRES, search_mode=mode).json()["sources"] == [POSTGRES]
    assert ask(client, other, POSTGRES, search_mode=mode).json()["sources"] == []


def test_bm25_ranks_a_rare_word_above_a_common_one(client, workspace, llm_calls):
    upload(
        client,
        workspace,
        ("a.txt", "database guide"),
        ("b.txt", "database manual"),
        ("c.txt", "vacuum manual"),
    )

    sources = ask(client, workspace, "database vacuum", search_mode="bm25").json()["sources"]

    assert sources[0] == "vacuum manual"
    assert len(sources) == 3


def test_conversation_is_saved_and_sent_as_history(client, workspace, documents, llm_calls):
    session_id = ask(client, workspace, "First question?").json()["session_id"]
    ask(client, workspace, "Second question?", session_id=session_id)

    messages = client.get(f"/chat/sessions/{session_id}/messages").json()
    assert [(m["role"], m["content"]) for m in messages] == [
        ("user", "First question?"),
        ("assistant", "fake answer"),
        ("user", "Second question?"),
        ("assistant", "fake answer"),
    ]
    assert llm_calls[0]["history"] == []
    assert [m["content"] for m in llm_calls[1]["history"]] == ["First question?", "fake answer"]


def test_new_chat_is_named_after_its_first_question(client, workspace, llm_calls):
    created = client.post("/chat/sessions", json={"workspace_id": workspace["id"]}).json()
    assert created["title"] == "New chat"

    ask(client, workspace, "What is RAG?", session_id=created["id"])

    listed = client.get("/chat/sessions", params={"workspace_id": workspace["id"]}).json()
    assert [item["title"] for item in listed] == ["What is RAG?"]


def test_vector_search_reports_an_embedding_outage_and_saves_nothing(
    client, workspace, llm_calls, embedding_is_down
):
    assert ask(client, workspace, "hello", search_mode="vector").status_code == 503
    assert client.get("/chat/sessions", params={"workspace_id": workspace["id"]}).json() == []


def test_hybrid_search_falls_back_to_bm25(
    client, workspace, documents, llm_calls, embedding_is_down
):
    response = ask(client, workspace, "Postgres tables", search_mode="hybrid")

    assert response.json()["sources"] == [POSTGRES]


def test_chat_session_belongs_to_one_workspace(client, workspace, llm_calls):
    session_id = ask(client, workspace, "hello").json()["session_id"]
    other = create_workspace(client)

    assert ask(client, other, "hello", session_id=session_id).status_code == 404
    url = f"/chat/sessions/{session_id}"
    assert client.delete(url, params={"workspace_id": other["id"]}).status_code == 404
    renamed = client.patch(url, json={"workspace_id": workspace["id"], "title": " Notes "})
    assert renamed.json()["title"] == "Notes"
    assert client.delete(url, params={"workspace_id": workspace["id"]}).status_code == 200
