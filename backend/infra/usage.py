"""Collect how many tokens the AI calls of one piece of work use, and what they cost.

The clients in this folder report every call here. Whoever starts the work calls
`start_recording` and reads the list at the end, so nothing in between has to pass it along.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

CallKind = Literal["chat", "embedding"]


@dataclass(frozen=True)
class ModelCall:
    kind: CallKind
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


# Every request and every job has its own value, so users never see each other's calls.
_calls: ContextVar[list[ModelCall] | None] = ContextVar("model_calls", default=None)


def start_recording() -> list[ModelCall]:
    """Return a list that fills up with the calls made from now on in this request or job."""
    calls: list[ModelCall] = []
    _calls.set(calls)
    return calls


def record(kind: CallKind, usage: dict) -> None:
    """Note one call. `usage` is what OpenRouter returns, including the real price in dollars."""
    calls = _calls.get()
    if calls is not None:
        calls.append(
            ModelCall(
                kind=kind,
                input_tokens=usage.get("prompt_tokens") or 0,
                output_tokens=usage.get("completion_tokens") or 0,
                cost_usd=Decimal(str(usage.get("cost") or 0)),
            )
        )
