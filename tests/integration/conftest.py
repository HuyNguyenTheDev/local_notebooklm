"""Run the real app against a throwaway Postgres. Only external APIs are faked."""

import json
import re
import zlib
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

from backend.core.config import get_settings
from backend.core.db import get_engine
from backend.main import app

ROOT = Path(__file__).parents[2]
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def alembic_config():
    """Start an empty database and point the app settings at it."""
    with (
        PostgresContainer("pgvector/pgvector:0.8.7-pg17", password="p@ss/word") as postgres,
        pytest.MonkeyPatch.context() as env,
    ):
        env.setenv("POSTGRES_HOST", postgres.get_container_host_ip())
        env.setenv("POSTGRES_PORT", str(postgres.get_exposed_port(5432)))
        env.setenv("POSTGRES_DB", postgres.dbname)
        env.setenv("POSTGRES_USER", postgres.username)
        env.setenv("POSTGRES_PASSWORD", postgres.password)
        get_settings.cache_clear()
        get_engine.cache_clear()
        yield Config(toml_file=ROOT / "pyproject.toml")
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(scope="session")
def app_client(alembic_config):
    command.upgrade(alembic_config, "head")
    with TestClient(app) as client:
        yield client


@pytest.fixture
def new_browser(app_client):
    """Return a function that opens a browser with its own cookies, logged out."""

    def open_browser():
        browser = TestClient(app)
        browser.portal = app_client.portal  # Share the event loop that owns the database pool
        return browser

    return open_browser


@pytest.fixture
def client(new_browser, fake_services):
    """A browser logged in as a new user."""
    browser = new_browser()
    register(browser)
    return browser


@pytest.fixture
def other_client(new_browser, fake_services):
    """A browser logged in as a different user."""
    browser = new_browser()
    register(browser)
    return browser


@pytest.fixture
def fake_services(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.infra.embeddings._call_embed_api", fake_embed_api)
    monkeypatch.setattr("backend.modules.documents.router.UPLOADS_DIR", tmp_path)


@pytest.fixture
def llm_calls(monkeypatch):
    """Replace the model with one that searches for the question, then gives a fixed answer.

    Records the messages of every call. A question that starts with "Hello" is not searched.
    """
    calls = []

    async def stream_message(messages, _tools, *, allow_tools):
        calls.append(messages.copy())
        question = messages[-1]["content"]
        if messages[-1]["role"] == "user" and not question.startswith("Hello"):
            arguments = json.dumps({"query": question, "keywords": question})
            function = {"name": "search_documents", "arguments": arguments}
            yield {"role": "assistant", "tool_calls": [{"id": "call", "function": function}]}
            return
        yield "fake "
        yield "answer"
        yield {"role": "assistant", "content": "fake answer"}

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)
    return calls


@pytest.fixture
def embedding_is_down(monkeypatch):
    async def fail(_texts):
        raise RuntimeError("embedding service is down")

    monkeypatch.setattr("backend.infra.embeddings._call_embed_api", fail)


@pytest.fixture
def workspace(client):
    return create_workspace(client)


def register(client, email=None, password=PASSWORD):
    email = email or f"{uuid4()}@example.com"
    response = client.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201
    return response.json()


def create_workspace(client, name=None):
    """Create a workspace and return its URL."""
    response = client.post("/workspaces", json={"name": name or f"ws-{uuid4()}"})
    assert response.status_code == 201
    return f"/workspaces/{response.json()['id']}"


def upload(client, workspace, *files):
    return client.post(
        f"{workspace}/documents",
        files=[("files", (name, text.encode(), "text/plain")) for name, text in files],
    )


def ask(client, workspace, question, **extra):
    """Ask a question and return the events of the streamed answer."""
    response = client.post(f"{workspace}/chat", json={"question": question, **extra})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return [json.loads(event.removeprefix("data: ")) for event in response.text.split("\n\n")[:-1]]


async def fake_embed_api(texts):
    """Texts that share words get similar vectors."""
    vectors = []
    for text in texts:
        vector = [0.0] * 1024
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 1024] += 1.0
        vectors.append(vector)
    return vectors, 10 * len(texts)
