import asyncio
import os
from functools import partial
from uuid import uuid4

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import SecretStr

from backend.core.config import get_settings
from backend.infra import tracing

# The app refuses to start without these. Unit tests never connect to a database.
os.environ["POSTGRES_PASSWORD"] = "unused"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-0000"
os.environ["COOKIE_SECURE"] = "false"  # The test client talks plain HTTP
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"  # Even if .env has the keys
os.environ["OPENROUTER_API_KEY"] = "unused"  # Tests never call the real service


@pytest.fixture
def traces(monkeypatch):
    """Connect the real Langfuse library, but keep what it would send. Returns a function that
    lists it."""
    exporter = InMemorySpanExporter()
    settings = get_settings()
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "true")
    monkeypatch.setattr(settings, "langfuse_public_key", f"test-{uuid4()}")
    monkeypatch.setattr(settings, "langfuse_secret_key", SecretStr("test"))
    monkeypatch.setattr(settings, "langfuse_send_content", False)
    monkeypatch.setattr(tracing, "Langfuse", partial(Langfuse, span_exporter=exporter))
    tracing.connect()
    client = tracing._client

    def list_steps():
        client.flush()
        return exporter.get_finished_spans()

    yield list_steps
    asyncio.run(tracing.disconnect())
