"""Run the real app against a throwaway Postgres and Qdrant. Only external APIs are faked."""

import asyncio
import itertools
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
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from backend.ai.workflows.mindmap import Branch, Idea, Ideas, Tree
from backend.ai.workflows.quiz import Question, Questions
from backend.core.config import get_settings
from backend.core.db import get_engine
from backend.infra import checkpoints, qdrant
from backend.infra.usage import record
from backend.main import app
from backend.modules.documents.ingest import ingest_document
from backend.modules.documents.reindex import rebuild_index
from backend.modules.study.run import run_artifact

ROOT = Path(__file__).parents[2]
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def alembic_config():
    """Start an empty database and point the app settings at it."""
    with (
        PostgresContainer("postgres:17-bookworm", password="p@ss/word") as postgres,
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
def search_index(alembic_config):
    """Start an empty Qdrant and point the app settings at it."""
    container = DockerContainer("qdrant/qdrant:v1.21.0").with_exposed_ports(6333)
    with container.waiting_for(HttpWaitStrategy(6333, "/readyz")) as server:
        address = f"http://{server.get_container_host_ip()}:{server.get_exposed_port(6333)}"
        get_settings().qdrant_url = address
        qdrant.get_client.cache_clear()
        yield
    qdrant.get_client.cache_clear()


@pytest.fixture(scope="session")
def app_client(alembic_config, search_index):
    command.upgrade(alembic_config, "head")
    checkpoints.create_tables()
    # On Windows, psycopg does not work with the default event loop.
    with TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as client:
        client.portal.call(rebuild_index)  # Like the `migrate` container does
        yield client


@pytest.fixture
def run(app_client):
    """Run a coroutine in the event loop of the app."""
    return app_client.portal.call


@pytest.fixture
def new_browser(app_client):
    """Return a function that opens a browser with its own cookies, logged out."""

    def open_browser():
        browser = TestClient(app)
        browser.portal = app_client.portal  # Share the event loop that owns the database pool
        return browser

    return open_browser


@pytest.fixture
def client(new_browser, fake_services, stored_files):
    """A browser logged in as a new user."""
    browser = new_browser()
    browser.stored_files = stored_files
    register(browser)
    return browser


@pytest.fixture
def other_client(new_browser, fake_services):
    """A browser logged in as a different user."""
    browser = new_browser()
    register(browser)
    return browser


@pytest.fixture
def stored_files():
    """The content of the fake file storage. An upload URL is simply the key of the file."""
    return {}


@pytest.fixture
def fake_services(monkeypatch, stored_files):
    async def get_size(key):
        return len(stored_files[key]) if key in stored_files else None

    async def download(key, path):
        path.write_bytes(stored_files[key])

    async def delete_folder(prefix):
        for key in [key for key in stored_files if key.startswith(prefix)]:
            del stored_files[key]

    monkeypatch.setattr("backend.infra.storage.create_upload_url", lambda key, *_: key)
    monkeypatch.setattr("backend.infra.storage.get_size", get_size)
    monkeypatch.setattr("backend.infra.storage.download", download)
    monkeypatch.setattr("backend.infra.storage.delete_folder", delete_folder)
    monkeypatch.setattr("backend.infra.embeddings._call_embed_api", fake_embed_api)
    # Without a worker, run each job at once.
    monkeypatch.setattr("backend.modules.documents.tasks.enqueue_ingest", ingest_document)
    monkeypatch.setattr("backend.modules.study.tasks.enqueue_run", run_artifact)


@pytest.fixture
def llm_calls(monkeypatch):
    """Replace the model with one that searches for the question, then gives a fixed answer.

    Records the messages of every call. A question that starts with "Hello" is not searched.
    """
    calls = []

    async def stream_message(messages, tools, *, allow_tools):
        calls.append(messages.copy())
        record("chat", {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001})
        question = messages[-1]["content"].split("\n\n")[-1]  # Without the note about the memory
        if tools and messages[-1]["role"] == "user" and not question.startswith("Hello"):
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
def mindmap_calls(monkeypatch):
    """Replace the model with one that finds one idea in every passage and puts all in one branch.

    Records the name of the format and the text of every call.
    """
    calls = []

    async def complete(messages, schema):
        text = messages[1]["content"]
        calls.append((schema.__name__, text))
        record("chat", {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001})
        if schema is Ideas:
            codes = [int(code) for code in re.findall(r"^\[c(\d+)\]", text, re.MULTILINE)]
            ideas = [Idea(title=f"Idea {code}", evidence=[code]) for code in codes]
            return Ideas(ideas=ideas, skipped=[])
        numbers = [int(number) for number in re.findall(r"^(\d+)\. ", text, re.MULTILINE)]
        branches = [Branch(title="All", ideas=numbers, groups=[])]
        return Tree(title="Animals", branches=branches, repeated=[])

    monkeypatch.setattr("backend.ai.workflows.mindmap.complete", complete)
    return calls


@pytest.fixture
def quiz_calls(monkeypatch):
    """Replace the model with one that writes as many questions as it should, about each passage in
    turn. Records the text of every call.
    """
    calls = []
    numbers = itertools.count(1)

    async def complete(messages, _schema):
        text = messages[1]["content"]
        calls.append(text)
        record("chat", {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001})
        codes = [int(code) for code in re.findall(r"^\[c(\d+)\]", text, re.MULTILINE)]
        count = int(re.search(r"^Write (\d+) questions", text, re.MULTILINE)[1])
        questions = []
        for code, number in zip(itertools.cycle(codes), itertools.islice(numbers, count)):
            questions.append(
                Question(
                    evidence=[code],
                    question=f"Question {number}?",
                    correct=f"Right {number}",
                    wrong=["Wrong 1", "Wrong 2", "Wrong 3"],
                    explanation=f"Because of {number}.",
                )
            )
        return Questions(questions=questions)

    monkeypatch.setattr("backend.ai.workflows.quiz.complete", complete)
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


def start_upload(client, workspace, filename, size):
    return client.post(f"{workspace}/documents", json={"filename": filename, "size_bytes": size})


def upload(client, workspace, *files):
    """Upload files like the browser does. The worker has finished when this returns."""
    documents = []
    for name, content in files:
        content = content if isinstance(content, bytes) else content.encode()
        ticket = start_upload(client, workspace, name, len(content)).json()
        client.stored_files[ticket["upload_url"]] = content
        documents.append(ticket["document"])
        document = f"{workspace}/documents/{ticket['document']['id']}"
        assert client.post(f"{document}/complete").status_code == 202
    return documents


def create_mindmap(client, workspace, **input):
    return create_study(client, workspace, "mindmap", input)


def create_quiz(client, workspace, **input):
    return create_study(client, workspace, "quiz", input)


def create_study(client, workspace, kind, input):
    """Create something to study with and return its URL. The worker has finished then."""
    response = client.post(f"{workspace}/artifacts", json={"kind": kind, "input": input})
    assert response.status_code == 202
    return f"{workspace}/artifacts/{response.json()['id']}"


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
    record("embedding", {"prompt_tokens": 10 * len(texts), "cost": 0.0000001})
    return vectors, 10 * len(texts)
