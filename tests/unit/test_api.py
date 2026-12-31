import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client():
    # These requests are answered without a database.
    return TestClient(app)


def test_health_check(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.parametrize(
    "origin, status",
    [
        ("http://localhost:3000", 204),  # The web app
        ("http://testserver", 204),  # The API's own /docs page
        (None, 204),  # Not a browser
        ("https://evil.example", 403),
        ("null", 403),  # Sandboxed iframe
    ],
)
def test_writes_are_accepted_only_from_known_origins(client, origin, status):
    headers = {"Origin": origin} if origin else {}

    assert client.post("/auth/logout", headers=headers).status_code == status
