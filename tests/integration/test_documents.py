from datetime import timedelta
from io import BytesIO

import pytest
from pypdf import PdfWriter
from sqlalchemy import func, select, update

from backend.ai.rag.parsing import MAX_TEXT_LENGTH
from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra.storage import StorageError
from backend.modules.documents import ingest, tasks
from backend.modules.documents.models import Deletion, Document
from backend.modules.documents.repository import MAX_ATTEMPTS, DocumentRepository
from tests.integration.conftest import start_upload, upload


def upload_one(client, workspace, text="Some text.", name="note.md"):
    """Upload one file and return the document URL."""
    [document] = upload(client, workspace, (name, text))
    return f"{workspace}/documents/{document['id']}"


def status(client, document):
    return client.get(document).json()["parse_status"]


@pytest.fixture
def time_passes(run):
    """Pretend that every document has been in its current state for a while."""

    async def change(delta):
        async with open_session() as session, session.begin():
            await session.execute(
                update(Document).values(next_check_at=Document.next_check_at - delta)
            )

    return lambda **delta: run(change, timedelta(**delta))


@pytest.fixture
def queue_is_down(monkeypatch):
    """Jobs get lost, as if Redis had been restarted without its data."""
    with monkeypatch.context() as patch:

        async def lose(_document_id):
            pass

        patch.setattr(tasks, "enqueue_ingest", lose)
        yield patch


@pytest.fixture
def embeddings_called(monkeypatch):
    calls = []
    original = ingest.embed_texts

    async def record(texts):
        calls.append(texts)
        return await original(texts)

    monkeypatch.setattr(ingest, "embed_texts", record)
    return calls


# Upload


def test_uploaded_file_is_ingested_into_chunks(client, workspace):
    document = upload_one(client, workspace, "Alembic runs migrations.")

    content = client.get(document).json()
    assert content["parse_status"] == "done"
    assert content["raw_text"] == "Alembic runs migrations."
    [chunk] = client.get(f"{document}/chunks").json()
    assert chunk["content"] == "Alembic runs migrations."
    assert chunk["page_start"] is None  # Only PDF files have pages
    assert chunk["heading"] is None


def test_a_chunk_knows_its_headings_and_can_be_found_by_them(client, workspace, embeddings_called):
    text = "# Handbook\n\n## Parking\n\nAsk the front desk."
    document = upload_one(client, workspace, text)

    [chunk] = client.get(f"{document}/chunks").json()
    assert chunk["heading"] == "Handbook > Parking"
    assert embeddings_called == [[f"Handbook > Parking\n{text}"]]


def test_a_source_is_missing_rather_than_wrong_after_a_different_split(
    client, workspace, monkeypatch
):
    document = upload_one(client, workspace, "One.\n\n" + "Two words. " * 60)
    before = {chunk["id"] for chunk in client.get(f"{document}/chunks").json()}
    monkeypatch.setattr(get_settings(), "chunk_size", 300)

    assert client.post(f"{document}/retry").status_code == 202

    after = client.get(f"{document}/chunks").json()
    assert len(after) > 1
    assert before.isdisjoint(chunk["id"] for chunk in after)


@pytest.mark.parametrize(
    "filename, size, code",
    [("bad.exe", 10, 400), ("no-extension", 10, 400), ("a.pdf", 50 * 1024**2 + 1, 413)],
)
def test_a_file_that_is_not_allowed_gets_no_upload_url(client, workspace, filename, size, code):
    response = start_upload(client, workspace, filename, size)

    assert response.status_code == code
    assert client.get(f"{workspace}/documents").json() == []


@pytest.mark.parametrize("stored", [None, b"too short"])
def test_an_incomplete_upload_cannot_be_confirmed(client, workspace, stored_files, stored):
    ticket = start_upload(client, workspace, "a.txt", 100).json()
    if stored:
        stored_files[ticket["upload_url"]] = stored
    document = f"{workspace}/documents/{ticket['document']['id']}"

    assert client.post(f"{document}/complete").status_code == 409
    assert status(client, document) == "uploading"


def test_confirming_twice_processes_the_file_once(client, workspace, embeddings_called):
    document = upload_one(client, workspace)

    assert client.post(f"{document}/complete").status_code == 202
    assert len(embeddings_called) == 1


def test_storage_outage_is_reported(client, workspace, monkeypatch):
    def fail(*_args):
        raise StorageError("down")

    monkeypatch.setattr("backend.infra.storage.create_upload_url", fail)

    assert start_upload(client, workspace, "a.txt", 5).status_code == 503
    assert client.get(f"{workspace}/documents").json() == []


# Failures and recovery


def encrypted_pdf():
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.encrypt("secret", algorithm="AES-256")
    writer.write(buffer := BytesIO())
    return buffer.getvalue()


def empty_pdf():
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(buffer := BytesIO())
    return buffer.getvalue()


@pytest.mark.parametrize(
    "name, content, code",
    [
        ("program.pdf", b"MZ not a pdf", "unreadable"),
        ("broken.pdf", b"%PDF-1.7 broken", "unreadable"),
        ("locked.pdf", encrypted_pdf(), "encrypted"),
        ("scan.pdf", empty_pdf(), "no_text"),
        ("blank.txt", b" \n ", "no_text"),
        ("huge.txt", b"a" * (MAX_TEXT_LENGTH + 1), "too_long"),
    ],
)
def test_a_bad_file_fails_at_once_with_a_reason(client, workspace, name, content, code):
    document = upload_one(client, workspace, content, name)

    result = client.get(document).json()
    assert (result["parse_status"], result["error_code"]) == ("failed", code)


def test_a_temporary_failure_is_retried_until_it_works(
    client, workspace, run, time_passes, monkeypatch
):
    with monkeypatch.context() as patch:

        async def fail(_texts):
            raise RuntimeError("embedding service is down")

        patch.setattr("backend.infra.embeddings._call_embed_api", fail)
        document = upload_one(client, workspace)
        assert status(client, document) == "pending"

    run(tasks.clean_up)
    assert status(client, document) == "pending"  # Too early to try again

    time_passes(minutes=1)
    run(tasks.clean_up)
    assert status(client, document) == "done"


def test_retries_stop_after_the_last_attempt(
    client, workspace, run, time_passes, embedding_is_down
):
    document = upload_one(client, workspace)
    for _ in range(MAX_ATTEMPTS - 1):
        assert status(client, document) == "pending"
        time_passes(hours=1)
        run(tasks.clean_up)

    result = client.get(document).json()
    assert (result["parse_status"], result["error_code"]) == ("failed", "processing_failed")
    assert client.get(f"{document}/chunks").json() == []


def test_a_lost_job_is_queued_again(client, workspace, run, time_passes, queue_is_down):
    document = upload_one(client, workspace)
    assert status(client, document) == "pending"
    queue_is_down.undo()

    time_passes(minutes=10)
    run(tasks.clean_up)

    assert status(client, document) == "done"


def test_a_document_is_recovered_when_its_worker_dies(
    client, workspace, run, time_passes, queue_is_down
):
    document = upload_one(client, workspace)
    queue_is_down.undo()
    document_id = document.rsplit("/", 1)[1]

    async def claim_and_die():
        async with open_session() as session, session.begin():
            assert await DocumentRepository(session).claim(document_id)

    run(claim_and_die)
    run(tasks.clean_up)
    assert status(client, document) == "processing"  # It may still be alive

    time_passes(minutes=2)
    run(tasks.clean_up)
    assert status(client, document) == "done"


def test_a_file_that_kills_every_worker_is_given_up(
    client, workspace, run, time_passes, queue_is_down
):
    document = upload_one(client, workspace)
    document_id = document.rsplit("/", 1)[1]

    async def claim_and_die():
        async with open_session() as session, session.begin():
            assert await DocumentRepository(session).claim(document_id)

    for _ in range(MAX_ATTEMPTS):
        assert status(client, document) == "pending"
        run(claim_and_die)
        time_passes(minutes=2)
        run(tasks.clean_up)

    assert client.get(document).json()["error_code"] == "processing_failed"


def test_a_duplicate_job_does_nothing(client, workspace, run, embeddings_called):
    document = upload_one(client, workspace)

    run(ingest.ingest_document, document.rsplit("/", 1)[1])

    assert len(embeddings_called) == 1


def test_a_worker_that_was_replaced_cannot_store_its_result(client, workspace, monkeypatch):
    original = ingest.embed_texts

    async def another_worker_takes_over(texts):
        async with open_session() as session, session.begin():
            documents = DocumentRepository(session)
            await session.execute(update(Document).values(next_check_at=func.now() - timedelta(1)))
            [document_id] = await documents.requeue_stuck()
            await documents.claim(document_id)
        return await original(texts)

    monkeypatch.setattr(ingest, "embed_texts", another_worker_takes_over)
    document = upload_one(client, workspace)

    assert status(client, document) == "processing"
    assert client.get(f"{document}/chunks").json() == []


def test_a_document_deleted_while_processing_stays_deleted(client, workspace, monkeypatch):
    original = ingest.embed_texts

    async def delete_meanwhile(texts):
        async with open_session() as session, session.begin():
            for document in await session.scalars(select(Document)):
                await DocumentRepository(session).delete(document)
        return await original(texts)

    monkeypatch.setattr(ingest, "embed_texts", delete_meanwhile)
    document = upload_one(client, workspace)

    assert client.get(document).status_code == 404


def test_retry_uses_the_stored_file_and_keeps_the_chunk_ids(client, workspace):
    document = upload_one(client, workspace)
    before = client.get(f"{document}/chunks").json()

    assert client.post(f"{document}/retry").status_code == 202

    assert status(client, document) == "done"
    assert client.get(f"{document}/chunks").json() == before


def test_a_document_in_progress_cannot_be_retried(client, workspace, embedding_is_down):
    document = upload_one(client, workspace)

    assert client.post(f"{document}/retry").status_code == 409


def test_an_old_document_without_a_stored_file_uses_its_text(client, workspace, run, stored_files):
    document = upload_one(client, workspace, "Old text.")
    stored_files.clear()

    async def forget_file():
        async with open_session() as session, session.begin():
            await session.execute(update(Document).values(size_bytes=None))

    run(forget_file)

    assert client.post(f"{document}/retry").status_code == 202
    assert client.get(document).json()["raw_text"] == "Old text."
    assert status(client, document) == "done"


# Deleting


def test_rename_and_delete(client, workspace):
    document = upload_one(client, workspace)

    assert client.patch(document, json={"filename": "b.md"}).json()["filename"] == "b.md"
    assert client.get(document).json()["filename"] == "b.md"
    assert client.delete(document).status_code == 204
    assert client.get(document).status_code == 404


def test_deleting_a_document_deletes_only_its_own_file(client, workspace, run, stored_files):
    document = upload_one(client, workspace, "delete me")
    upload_one(client, workspace, "keep me")

    client.delete(document)
    run(tasks.finish_deletions)

    assert list(stored_files.values()) == [b"keep me"]


def test_deleting_a_workspace_deletes_its_files(client, workspace, run, stored_files):
    upload_one(client, workspace)

    client.delete(workspace)
    run(tasks.finish_deletions)

    assert stored_files == {}


def test_a_failed_file_deletion_is_tried_again(client, workspace, run, stored_files, monkeypatch):
    document = upload_one(client, workspace)
    client.delete(document)
    with monkeypatch.context() as patch:

        async def fail(_prefix):
            raise StorageError("down")

        patch.setattr("backend.infra.storage.delete_folder", fail)
        run(tasks.finish_deletions)
    assert len(stored_files) == 1

    run(tasks.finish_deletions)
    assert stored_files == {}


def test_a_file_that_arrives_after_its_deletion_is_deleted_too(
    client, workspace, run, stored_files
):
    ticket = start_upload(client, workspace, "a.txt", 4).json()
    client.delete(f"{workspace}/documents/{ticket['document']['id']}")
    run(tasks.finish_deletions)
    stored_files[ticket["upload_url"]] = b"late"  # The upload URL is still valid

    run(tasks.finish_deletions)
    assert stored_files == {}

    async def age_and_count():
        async with open_session() as session, session.begin():
            await session.execute(
                update(Deletion).values(created_at=func.now() - timedelta(minutes=11))
            )
        await tasks.finish_deletions()
        async with open_session() as session:
            return await session.scalar(select(func.count()).select_from(Deletion))

    assert run(age_and_count) == 0


def test_an_abandoned_upload_is_removed(client, workspace, run, time_passes, stored_files):
    ticket = start_upload(client, workspace, "a.txt", 4).json()
    stored_files[ticket["upload_url"]] = b"text"  # Uploaded, but never confirmed

    time_passes(minutes=59)
    run(tasks.clean_up)
    assert len(client.get(f"{workspace}/documents").json()) == 1

    time_passes(minutes=2)
    run(tasks.clean_up)
    assert client.get(f"{workspace}/documents").json() == []
    assert stored_files == {}
