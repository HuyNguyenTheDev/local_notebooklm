import json
from functools import partial

import httpx
import pytest

from backend.core.config import get_settings


@pytest.fixture
def openrouter_api(monkeypatch):
    """Answer OpenRouter requests with one canned response and record what was sent."""
    sent = []

    def respond_with(status=200, **content):
        def handler(request):
            sent.append(json.loads(request.content))
            return httpx.Response(status, **content)

        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        monkeypatch.setattr(httpx, "AsyncClient", client)
        return sent

    return respond_with


@pytest.fixture
def openrouter_lookup(monkeypatch):
    """Answer GET requests to OpenRouter and record them."""
    requests = []

    def respond_with(content):
        def handler(request):
            requests.append(request)
            return httpx.Response(200, json=content)

        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        monkeypatch.setattr(httpx, "AsyncClient", client)
        monkeypatch.setattr(get_settings(), "openrouter_api_key", "test")
        return requests

    return respond_with
