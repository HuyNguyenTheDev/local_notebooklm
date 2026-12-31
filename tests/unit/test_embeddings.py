import json
from functools import partial

import httpx
import pytest

from backend.infra import embeddings, openrouter


@pytest.fixture
def fake_openrouter(monkeypatch):
    """Answer with canned responses and record what was sent."""
    sent = []

    def respond_with(status, body):
        def handler(request):
            sent.append(json.loads(request.content))
            return httpx.Response(status, json=body)

        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        monkeypatch.setattr(httpx, "AsyncClient", client)
        return sent

    return respond_with


async def test_vectors_follow_the_order_of_the_texts(fake_openrouter):
    items = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
    sent = fake_openrouter(200, {"data": items, "usage": {"total_tokens": 8}})

    vectors, tokens = await embeddings.embed_texts(["a", "bbb"])

    assert vectors == [[1.0], [2.0]]
    assert tokens == [2, 6]
    assert sent[0]["input"] == ["a", "bbb"]
    assert sent[0]["dimensions"] == 1024


@pytest.mark.parametrize("status, body", [(401, {}), (200, {"error": {"message": "down"}})])
async def test_failures_raise(fake_openrouter, status, body):
    fake_openrouter(status, body)

    with pytest.raises(openrouter.OpenRouterError):
        await embeddings.embed_query("text")
