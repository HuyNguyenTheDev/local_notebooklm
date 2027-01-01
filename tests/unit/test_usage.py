"""The cost of answers that were cut off is looked up afterwards."""

from decimal import Decimal

import pytest

from backend.infra import llm, usage
from backend.infra.openrouter import OpenRouterError

CUT_OFF = usage.ModelCall("chat", 0, 0, Decimal(0), unfinished_id="gen-1")


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(usage, "_LOOKUP_DELAYS", (0, 0))


async def test_the_lookup_is_sent_and_read_like_the_api_describes(openrouter_lookup):
    requests = openrouter_lookup(
        {"data": {"native_tokens_prompt": 9, "native_tokens_completion": 2, "total_cost": 0.5}}
    )

    assert await usage.look_up_unfinished([CUT_OFF]) == [
        usage.ModelCall("chat", 9, 2, Decimal("0.5"))
    ]
    assert [(r.method, r.url.path, r.url.params["id"]) for r in requests] == [
        ("GET", "/api/v1/generation", "gen-1")
    ]


async def test_it_is_tried_again_and_then_given_up(monkeypatch):
    tries = []

    async def get_generation(generation_id):
        tries.append(generation_id)
        raise OpenRouterError("HTTP 404")

    monkeypatch.setattr("backend.infra.openrouter.get_generation", get_generation)
    finished = usage.ModelCall("chat", 1, 1, Decimal(1))

    assert await usage.look_up_unfinished([finished, CUT_OFF]) == [finished, CUT_OFF]
    assert tries == ["gen-1", "gen-1"]


@pytest.mark.parametrize("has_usage", [True, False])
async def test_an_answer_that_breaks_off_is_noted(monkeypatch, has_usage):
    async def stream(_path, _payload):
        yield {"id": "gen-1", "choices": [{"delta": {"content": "Half"}}]}
        if has_usage:
            yield {"id": "gen-1", "usage": {"prompt_tokens": 3, "cost": 0.1}}
        raise OpenRouterError("The stream ended before the answer was complete")

    monkeypatch.setattr("backend.infra.openrouter.stream", stream)
    calls = usage.start_recording()

    with pytest.raises(llm.LLMUnavailable):
        _ = [part async for part in llm.stream_message([], [], allow_tools=False)]

    assert calls == ([usage.ModelCall("chat", 3, 0, Decimal("0.1"))] if has_usage else [CUT_OFF])
