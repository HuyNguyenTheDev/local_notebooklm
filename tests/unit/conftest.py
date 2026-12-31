import json
from functools import partial

import httpx
import pytest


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
