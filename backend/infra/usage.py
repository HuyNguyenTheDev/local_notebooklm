"""Collect how many tokens the AI calls of one piece of work use, and what they cost.

The clients in this folder report every call here. Whoever starts the work calls
`start_recording` and reads the list at the end, so nothing in between has to pass it along.
"""

import asyncio
import logging
from contextvars import ContextVar
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

from backend.infra import openrouter

logger = logging.getLogger(__name__)

CallKind = Literal["chat", "embedding"]

# OpenRouter needs a moment to add up an answer that was cut off.
_LOOKUP_DELAYS = (2, 10, 60)  # Seconds before each try


@dataclass(frozen=True)
class ModelCall:
    kind: CallKind
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    unfinished_id: str | None = None  # Set if the answer was cut off, so the cost is unknown


# Every request and every job has its own value, so users never see each other's calls.
_calls: ContextVar[list[ModelCall] | None] = ContextVar("model_calls", default=None)


def start_recording() -> list[ModelCall]:
    """Return a list that fills up with the calls made from now on in this request or job."""
    calls: list[ModelCall] = []
    _calls.set(calls)
    return calls


def record(kind: CallKind, usage: dict, unfinished_id: str | None = None) -> None:
    """Note one call. `usage` is what OpenRouter returns, including the real price in dollars."""
    calls = _calls.get()
    if calls is not None:
        calls.append(
            ModelCall(
                kind=kind,
                input_tokens=usage.get("prompt_tokens") or 0,
                output_tokens=usage.get("completion_tokens") or 0,
                cost_usd=Decimal(str(usage.get("cost") or 0)),
                unfinished_id=unfinished_id,
            )
        )


async def look_up_unfinished(calls: list[ModelCall]) -> list[ModelCall]:
    """Ask OpenRouter what the answers that were cut off have cost. This can take a minute."""
    return [await _look_up(call) if call.unfinished_id else call for call in calls]


async def _look_up(call: ModelCall) -> ModelCall:
    for delay in _LOOKUP_DELAYS:
        await asyncio.sleep(delay)
        try:
            found = await openrouter.get_generation(call.unfinished_id)
        except openrouter.OpenRouterError as exc:
            logger.info("The cost of %s is not known yet: %s", call.unfinished_id, exc)
            continue
        return replace(
            call,
            input_tokens=found.get("native_tokens_prompt") or 0,
            output_tokens=found.get("native_tokens_completion") or 0,
            cost_usd=Decimal(str(found.get("total_cost") or 0)),
            unfinished_id=None,
        )
    logger.warning("The cost of %s stays unknown, so it is not counted", call.unfinished_id)
    return call
