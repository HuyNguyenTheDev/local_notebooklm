import pytest

from backend.infra import embeddings, openrouter


async def test_vectors_follow_the_order_of_the_texts(openrouter_api):
    items = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
    sent = openrouter_api(json={"data": items, "usage": {"total_tokens": 8}})

    vectors, tokens = await embeddings.embed_texts(["a", "bbb"])

    assert vectors == [[1.0], [2.0]]
    assert tokens == [2, 6]
    assert sent[0]["input"] == ["a", "bbb"]
    assert sent[0]["dimensions"] == 1024


@pytest.mark.parametrize("status, body", [(401, {}), (200, {"error": {"message": "down"}})])
async def test_failures_raise(openrouter_api, status, body):
    openrouter_api(status, json=body)

    with pytest.raises(openrouter.OpenRouterError):
        await embeddings.embed_query("text")
