import asyncio

import pytest

from backend.infra import embeddings, openrouter
from backend.infra.usage import start_recording


async def test_vectors_follow_the_order_of_the_texts(openrouter_api):
    items = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
    sent = openrouter_api(
        json={"data": items, "usage": {"prompt_tokens": 8, "total_tokens": 8, "cost": 5e-08}}
    )
    calls = start_recording()

    vectors, tokens = await embeddings.embed_texts(["a", "bbb"])

    assert vectors == [[1.0], [2.0]]
    assert tokens == [2, 6]
    assert sent[0]["input"] == ["a", "bbb"]
    assert sent[0]["dimensions"] == 1024
    assert [(call.input_tokens, str(call.cost_usd)) for call in calls] == [(8, "5E-8")]


async def test_many_texts_keep_their_order_when_batches_finish_out_of_order(monkeypatch):
    async def call(texts):
        await asyncio.sleep(0.01 if texts[0] == "0" else 0)  # The first batch is the slowest.
        return [[float(text)] for text in texts], len(texts)

    monkeypatch.setattr(embeddings, "_call_embed_api", call)

    vectors, tokens = await embeddings.embed_texts([str(number) for number in range(100)])

    assert vectors == [[float(number)] for number in range(100)]
    assert len(tokens) == 100


@pytest.mark.parametrize("status, body", [(401, {}), (200, {"error": {"message": "down"}})])
async def test_failures_raise(openrouter_api, status, body):
    openrouter_api(status, json=body)

    with pytest.raises(openrouter.OpenRouterError):
        await embeddings.embed_query("text")
