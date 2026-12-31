from uuid import uuid4

import pytest

from backend.services import ingest


@pytest.fixture
def statuses(monkeypatch):
    """Replace every database call with an in-memory recorder."""
    recorded = []

    async def record_status(_file_id, status):
        recorded.append(status)

    async def record_text(_file_id, _text, parse_status):
        recorded.append(parse_status)

    async def do_nothing(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ingest, "update_file_status", record_status)
    monkeypatch.setattr(ingest, "update_file_text", record_text)
    for name in ("delete_chunks_by_file", "insert_chunks", "refresh_bm25_for_file"):
        monkeypatch.setattr(ingest, name, do_nothing)
    return recorded


async def test_successful_ingest_ends_as_done_and_removes_the_temp_file(
    statuses, monkeypatch, tmp_path
):
    async def embed(chunks):
        return [[0.0]] * len(chunks), [1] * len(chunks)

    monkeypatch.setattr(ingest, "embed_texts", embed)
    path = tmp_path / "doc.txt"
    path.write_text("Some content.", encoding="utf-8")

    await ingest.ingest_file(uuid4(), uuid4(), path)

    assert statuses[0] == "processing"
    assert statuses[-1] == "done"
    assert not path.exists()


async def test_embedding_failure_marks_the_file_as_failed(statuses, monkeypatch, tmp_path):
    async def embed(_chunks):
        raise RuntimeError("embedding service is down")

    monkeypatch.setattr(ingest, "embed_texts", embed)
    path = tmp_path / "doc.txt"
    path.write_text("Some content.", encoding="utf-8")

    await ingest.ingest_file(uuid4(), uuid4(), path)

    assert statuses[-1] == "failed"
