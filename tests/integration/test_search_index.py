"""Postgres and Qdrant have to agree, also when one of them fails."""

from uuid import UUID

import pytest
from qdrant_client import models
from sqlalchemy import select

from backend.ai.agents.chat import GENERAL_PROMPT
from backend.core.db import open_session
from backend.infra import qdrant
from backend.infra.qdrant import SearchIndexError
from backend.modules.documents import tasks
from backend.modules.documents.models import Chunk, Document
from backend.modules.documents.reindex import rebuild_index
from tests.integration.conftest import ask, create_workspace, upload

TEXT = "Alembic runs migrations."


def sources(events):
    found = next(event["sources"] for event in events if event["type"] == "sources")
    return [source["content"] for source in found]


def found(client, workspace, question=TEXT, mode="hybrid"):
    return sources(ask(client, workspace, question, search_mode=mode))


@pytest.fixture
def indexed_ids(run):
    """Return the chunk IDs that Qdrant has for one workspace."""

    async def scroll(workspace):
        points, _ = await qdrant.get_client().scroll(
            qdrant.ALIAS,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="workspace_id",
                        match=models.MatchValue(value=workspace.rsplit("/", 1)[1]),
                    )
                ]
            ),
            with_payload=False,
        )
        return {point.id for point in points}

    return lambda workspace: run(scroll, workspace)


def chunk_ids(client, workspace, document):
    chunks = client.get(f"{workspace}/documents/{document['id']}/chunks").json()
    return {chunk["id"] for chunk in chunks}


def test_postgres_and_qdrant_use_the_same_ids(client, workspace, indexed_ids):
    [document] = upload(client, workspace, ("a.md", TEXT))

    assert indexed_ids(workspace) == chunk_ids(client, workspace, document) != set()


def test_processing_a_document_again_leaves_no_old_vectors(client, workspace, indexed_ids, run):
    [document] = upload(client, workspace, ("a.md", TEXT * 100))
    before = indexed_ids(workspace)
    [key] = client.stored_files
    client.stored_files[key] = b"Now it is short."

    client.post(f"{workspace}/documents/{document['id']}/retry")

    after = indexed_ids(workspace)
    assert after == chunk_ids(client, workspace, document)
    assert len(after) == 1 < len(before)


def test_a_document_is_not_done_while_qdrant_is_down(client, workspace, monkeypatch):
    async def fail(*_args):
        raise SearchIndexError("down")

    monkeypatch.setattr("backend.infra.qdrant.replace_document", fail)
    [document] = upload(client, workspace, ("a.md", TEXT))

    url = f"{workspace}/documents/{document['id']}"
    assert client.get(url).json()["parse_status"] == "pending"  # It will be tried again
    assert client.get(f"{url}/chunks").json() == []


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_chat_reports_that_qdrant_is_down(client, workspace, llm_calls, monkeypatch, mode):
    async def fail(*_args, **_kwargs):
        raise SearchIndexError("down")

    monkeypatch.setattr("backend.infra.qdrant.search", fail)

    events = ask(client, workspace, "question", search_mode=mode)

    assert events[-1] == {"type": "error", "code": "search_unavailable"}


# Deleting


def test_a_deleted_document_is_not_found_even_before_its_vectors_are_deleted(
    client, workspace, llm_calls, indexed_ids
):
    [document] = upload(client, workspace, ("a.md", TEXT))
    assert found(client, workspace) == [TEXT]

    client.delete(f"{workspace}/documents/{document['id']}")

    assert indexed_ids(workspace) != set()
    assert found(client, workspace) == []


def test_deleting_a_document_deletes_only_its_own_vectors(client, workspace, run, indexed_ids):
    first, second = upload(client, workspace, ("a.md", TEXT), ("b.md", "Keep me."))

    client.delete(f"{workspace}/documents/{first['id']}")
    run(tasks.finish_deletions)

    assert indexed_ids(workspace) == chunk_ids(client, workspace, second)


def test_deleting_a_workspace_deletes_its_vectors(client, workspace, run, indexed_ids):
    other = create_workspace(client)
    upload(client, workspace, ("a.md", TEXT))
    upload(client, other, ("a.md", TEXT))

    client.delete(workspace)
    run(tasks.finish_deletions)

    assert indexed_ids(workspace) == set()
    assert len(indexed_ids(other)) == 1


def test_vectors_are_deleted_later_if_qdrant_is_down(
    client, workspace, run, indexed_ids, monkeypatch
):
    [document] = upload(client, workspace, ("a.md", TEXT))
    client.delete(f"{workspace}/documents/{document['id']}")
    with monkeypatch.context() as patch:

        async def fail(*_args):
            raise SearchIndexError("down")

        patch.setattr("backend.infra.qdrant.delete_vectors", fail)
        run(tasks.finish_deletions)
    assert len(indexed_ids(workspace)) == 1

    run(tasks.finish_deletions)
    assert indexed_ids(workspace) == set()


# Searching


def test_a_chunk_from_another_workspace_is_dropped_even_if_the_index_returns_it(
    client, workspace, llm_calls, run, monkeypatch
):
    upload(client, workspace, ("a.md", TEXT))
    other = create_workspace(client)

    async def every_chunk():
        async with open_session() as session:
            return list(await session.scalars(select(Chunk.id)))

    leaked = run(every_chunk)

    async def search(*_args, **_kwargs):
        return leaked

    monkeypatch.setattr("backend.infra.qdrant.search", search)

    assert TEXT in found(client, workspace)  # The first check proves there is something to leak.
    assert found(client, other) == []


@pytest.mark.parametrize(
    "text, question", [("Lỗi ERR-4012 là gì", "ERR-4012"), ("Nghỉ phép năm", "NGHỈ PHÉP")]
)
def test_bm25_finds_codes_and_vietnamese_words(client, workspace, llm_calls, text, question):
    upload(client, workspace, ("a.md", text), ("b.md", "Something else."))

    assert found(client, workspace, question, mode="bm25") == [text]


def test_keywords_without_any_word_find_nothing(client, workspace, llm_calls):
    upload(client, workspace, ("a.md", TEXT))

    assert found(client, workspace, "???", mode="bm25") == []


# Rebuilding


def test_a_lost_index_is_rebuilt_from_postgres(client, workspace, llm_calls, run, indexed_ids):
    upload(client, workspace, ("a.md", TEXT))
    before = indexed_ids(workspace)

    async def lose_index():
        client = qdrant.get_client()
        for collection in (await client.get_collections()).collections:
            await client.delete_collection(collection.name)
        assert not await qdrant.index_exists()

    run(lose_index)
    run(rebuild_index)

    assert indexed_ids(workspace) == before
    assert found(client, workspace) == [TEXT]


def test_a_rebuild_includes_documents_that_finish_meanwhile(
    client, workspace, run, indexed_ids, monkeypatch
):
    original = qdrant.switch_to

    async def upload_first(collection):
        # The new document goes to the old collection, because the switch has not happened yet.
        document = Document(
            workspace_id=UUID(workspace.rsplit("/", 1)[1]),
            filename="late.md",
            file_type="md",
            parse_status="done",
        )
        async with open_session() as session, session.begin():
            session.add(document)
            await session.flush()
            session.add(
                Chunk(
                    document_id=document.id,
                    workspace_id=document.workspace_id,
                    chunk_index=0,
                    content="late",
                    embed_model="x",
                )
            )
        await original(collection)

    monkeypatch.setattr("backend.infra.qdrant.switch_to", upload_first)
    run(rebuild_index)

    assert len(indexed_ids(workspace)) == 1


def test_a_failed_rebuild_keeps_the_old_index(
    client, workspace, run, indexed_ids, embedding_can_fail
):
    upload(client, workspace, ("a.md", TEXT))
    before = indexed_ids(workspace)

    embedding_can_fail()
    with pytest.raises(RuntimeError):
        run(rebuild_index)

    async def count_collections():
        return len((await qdrant.get_client().get_collections()).collections)

    assert indexed_ids(workspace) == before
    assert run(count_collections) == 1


@pytest.fixture
def embedding_can_fail(monkeypatch):
    async def fail(_texts):
        raise RuntimeError("embedding service is down")

    return lambda: monkeypatch.setattr("backend.infra.embeddings._call_embed_api", fail)


# Searching in selected documents


@pytest.fixture
def many_better_matches(client, workspace, llm_calls):
    """One document that fits a little, and another one with many chunks that fit much better."""
    rules = [f"Annual leave rule {number}. " + "Annual leave. " * 60 for number in range(30)]
    best = "\n\n".join(rules)
    chosen, _ = upload(client, workspace, ("chosen.md", "Leave the key here."), ("other.md", best))
    return chosen["id"]


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_only_selected_documents_are_searched(client, workspace, many_better_matches, mode):
    question = {"question": "Annual leave", "search_mode": mode}

    everything = ask(client, workspace, **question)
    selected = ask(client, workspace, **question, document_ids=[many_better_matches])

    # Without a selection, the other document takes every place.
    assert "Leave the key here." not in sources(everything)
    assert sources(selected) == ["Leave the key here."]


def test_several_documents_can_be_selected(client, workspace, llm_calls):
    files = [("a.md", "Red apple."), ("b.md", "Green apple."), ("c.md", "Old apple.")]
    first, second, _ = upload(client, workspace, *files)

    events = ask(client, workspace, "apple", document_ids=[first["id"], second["id"]])

    assert sorted(sources(events)) == ["Green apple.", "Red apple."]


def test_selecting_a_document_of_another_workspace_finds_nothing(client, workspace, llm_calls):
    [document] = upload(client, workspace, ("a.md", TEXT))
    other = create_workspace(client)

    assert sources(ask(client, workspace, TEXT, document_ids=[document["id"]])) == [TEXT]
    assert sources(ask(client, other, TEXT, document_ids=[document["id"]])) == []


def test_without_a_selection_the_model_answers_without_the_documents(
    client, workspace, llm_calls, embedding_is_down
):
    events = ask(client, workspace, "What is Postgres?", document_ids=[])

    assert [event["type"] for event in events] == ["session", "token", "token", "sources", "done"]
    assert sources(events) == []
    assert llm_calls[0][0]["content"] == GENERAL_PROMPT
