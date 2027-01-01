from uuid import UUID

import pytest
from sqlalchemy import update

from backend.ai.rag import library
from backend.ai.rag.library import Library
from backend.core.db import open_session
from backend.modules.documents.models import Chunk, Document
from tests.integration.conftest import create_workspace, upload

LONG_TEXT = "\n\n".join(f"Chapter {n}. " + f"Sentence about topic {n}. " * 60 for n in range(1, 5))


@pytest.fixture
def open_library():
    def open_library(workspace, document_ids=None):
        return Library(UUID(workspace.split("/")[-1]), "hybrid", document_ids)

    return open_library


def names(run, library):
    return [document.filename for document in run(library.list_documents)]


def change(run, statement):
    async def execute():
        async with open_session() as session, session.begin():
            await session.execute(statement)

    run(execute)


def test_lists_the_documents_in_a_fixed_order(client, workspace, run, open_library):
    upload(client, workspace, ("b.md", "Red."), ("a.md", LONG_TEXT))

    first, second = run(open_library(workspace).list_documents)

    assert (first.filename, first.passage_count) == ("b.md", 1)
    assert second.filename == "a.md" and second.passage_count > 4


def test_a_whole_document_is_read_in_order(client, workspace, run, open_library):
    upload(client, workspace, ("a.md", LONG_TEXT))
    books = open_library(workspace)
    [document] = run(books.list_documents)

    passages = run(books.read, document, 1)

    assert [passage.chunk_index for passage in passages] == list(range(document.passage_count))
    assert "Chapter 1." in passages[0].content and "topic 4" in passages[-1].content


@pytest.mark.parametrize("tokens", [100, None])
def test_a_long_document_is_read_in_parts(
    client, workspace, run, open_library, monkeypatch, tokens
):
    # Old chunks have no token count. Theirs is estimated from the length of the text.
    upload(client, workspace, ("a.md", LONG_TEXT))
    books = open_library(workspace)
    [document] = run(books.list_documents)
    change(run, update(Chunk).where(Chunk.document_id == document.id).values(token_count=tokens))
    monkeypatch.setattr(library, "_MAX_READ_TOKENS", 500)

    start, seen = 1, []
    while passages := run(books.read, document, start):
        assert len(passages) < document.passage_count
        seen += [passage.chunk_index for passage in passages]
        start += len(passages)

    assert seen == list(range(document.passage_count))


def test_only_selected_documents_are_in_the_library(client, workspace, run, open_library):
    first, _ = upload(client, workspace, ("a.md", "Red."), ("b.md", "Blue."))

    assert names(run, open_library(workspace, [UUID(first["id"])])) == ["a.md"]
    assert names(run, open_library(workspace, [])) == []


def test_a_document_that_is_not_ready_is_left_out(client, workspace, run, open_library):
    first, _ = upload(client, workspace, ("a.md", "Red."), ("b.md", "Blue."))
    statement = update(Document).where(Document.id == UUID(first["id"]))
    change(run, statement.values(parse_status="processing"))

    assert names(run, open_library(workspace)) == ["b.md"]


def test_a_document_of_another_workspace_cannot_be_listed_or_read(
    client, workspace, run, open_library
):
    [secret] = upload(client, workspace, ("secret.md", "Secret."))
    [stolen] = run(open_library(workspace).list_documents)
    other = create_workspace(client)

    assert names(run, open_library(other)) == []
    assert names(run, open_library(other, [UUID(secret["id"])])) == []
    # Even with the right ID, the library returns nothing.
    assert run(open_library(other).read, stolen, 1) == []
