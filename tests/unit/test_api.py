import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client():
    # Not used as a context manager, so the database startup hook does not run.
    return TestClient(app)


def test_health_check(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_rejects_blank_question(client):
    response = client.post("/chat", json={"question": "  ", "workspace_id": "demo"})

    assert response.status_code == 400


def test_upload_rejects_unsupported_file_type(client):
    response = client.post(
        "/upload",
        data={"workspace_id": "00000000-0000-0000-0000-000000000001"},
        files=[("files", ("virus.exe", b"MZ", "application/octet-stream"))],
    )

    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]
