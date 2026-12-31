from tests.integration.conftest import create_workspace, upload


def test_uploaded_file_is_ingested_into_chunks(client, workspace, tmp_path):
    response = upload(client, workspace, ("note.md", "Alembic runs migrations."))

    assert response.status_code == 200
    document_id = response.json()[0]["id"]
    assert client.get(f"/documents/{document_id}/status").json()["parse_status"] == "done"
    assert client.get(f"/documents/{document_id}").json()["raw_text"] == "Alembic runs migrations."
    chunks = client.get(f"/documents/{document_id}/chunks").json()
    assert [chunk["content"] for chunk in chunks] == ["Alembic runs migrations."]
    assert chunks[0]["file_id"] == document_id
    assert list(tmp_path.iterdir()) == []  # The temporary upload is removed


def test_embedding_failure_marks_the_document_as_failed(
    client, workspace, embedding_is_down, tmp_path
):
    document_id = upload(client, workspace, ("a.txt", "text")).json()[0]["id"]

    assert client.get(f"/documents/{document_id}/status").json()["parse_status"] == "failed"
    assert client.get(f"/documents/{document_id}/chunks").json() == []
    assert list(tmp_path.iterdir()) == []


def test_failed_document_can_be_rechunked(client, workspace, monkeypatch):
    with monkeypatch.context() as patch:

        async def fail(_texts):
            raise RuntimeError("embedding service is down")

        patch.setattr("backend.infra.embeddings._call_embed_api", fail)
        document_id = upload(client, workspace, ("a.txt", "Some text.")).json()[0]["id"]

    client.post(f"/documents/{document_id}/rechunk")

    assert client.get(f"/documents/{document_id}/status").json()["parse_status"] == "done"
    assert len(client.get(f"/documents/{document_id}/chunks").json()) == 1


def test_one_unsupported_file_rejects_the_whole_upload(client, workspace):
    response = upload(client, workspace, ("good.txt", "text"), ("bad.exe", "MZ"))

    assert response.status_code == 400
    assert client.get("/documents", params={"workspace_id": workspace["id"]}).json() == []


def test_upload_to_an_unknown_workspace_is_rejected(client):
    assert upload(client, {"name": "does-not-exist"}, ("a.txt", "text")).status_code == 404


def test_rename_and_delete_only_work_from_the_owning_workspace(client, workspace):
    document_id = upload(client, workspace, ("a.txt", "text")).json()[0]["id"]
    other = {"workspace_id": create_workspace(client)["id"]}
    own = {"workspace_id": workspace["id"]}
    url = f"/documents/{document_id}"

    assert client.patch(url, params={**other, "new_filename": "b.txt"}).status_code == 404
    assert client.delete(url, params=other).status_code == 404
    assert client.patch(url, params={**own, "new_filename": "b.txt"}).status_code == 200
    assert client.get(url).json()["filename"] == "b.txt"
    assert client.delete(url, params=own).status_code == 200
    assert client.get(url).status_code == 404
