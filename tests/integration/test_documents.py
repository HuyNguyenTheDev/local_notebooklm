from tests.integration.conftest import upload


def upload_one(client, workspace, text):
    """Upload one file and return the document URL."""
    response = upload(client, workspace, ("note.md", text))
    assert response.status_code == 201
    return f"{workspace}/documents/{response.json()[0]['id']}"


def test_uploaded_file_is_ingested_into_chunks(client, workspace, tmp_path):
    document = upload_one(client, workspace, "Alembic runs migrations.")

    content = client.get(document).json()
    assert content["parse_status"] == "done"
    assert content["raw_text"] == "Alembic runs migrations."
    chunks = client.get(f"{document}/chunks").json()
    assert [chunk["content"] for chunk in chunks] == ["Alembic runs migrations."]
    assert list(tmp_path.iterdir()) == []  # The temporary upload is removed


def test_embedding_failure_marks_the_document_as_failed(
    client, workspace, embedding_is_down, tmp_path
):
    document = upload_one(client, workspace, "text")

    assert client.get(document).json()["parse_status"] == "failed"
    assert client.get(f"{document}/chunks").json() == []
    assert list(tmp_path.iterdir()) == []


def test_failed_document_can_be_rechunked(client, workspace, monkeypatch):
    with monkeypatch.context() as patch:

        async def fail(_texts):
            raise RuntimeError("embedding service is down")

        patch.setattr("backend.infra.embeddings._call_embed_api", fail)
        document = upload_one(client, workspace, "Some text.")

    assert client.post(f"{document}/rechunk").status_code == 202

    assert client.get(document).json()["parse_status"] == "done"
    assert len(client.get(f"{document}/chunks").json()) == 1


def test_one_unsupported_file_rejects_the_whole_upload(client, workspace):
    response = upload(client, workspace, ("good.txt", "text"), ("bad.exe", "MZ"))

    assert response.status_code == 400
    assert client.get(f"{workspace}/documents").json() == []


def test_rename_and_delete(client, workspace):
    document = upload_one(client, workspace, "text")

    assert client.patch(document, json={"filename": "b.md"}).json()["filename"] == "b.md"
    assert client.get(document).json()["filename"] == "b.md"
    assert client.delete(document).status_code == 204
    assert client.get(document).status_code == 404
