"""Show in Langfuse what the AI did for each question: every step, how long it took and its cost.

This is for whoever runs the app. Without Langfuse keys nothing is recorded, and a problem with
Langfuse never stops an answer.

Questions, answers and passages stay here unless LANGFUSE_SEND_CONTENT is on. They may only be
passed as `input` and `output`, because everything else is always sent.
"""

import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Literal
from uuid import UUID

from langfuse import Langfuse, propagate_attributes
from opentelemetry.sdk.trace import TracerProvider

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

StepKind = Literal["agent", "chain", "generation", "retriever", "tool"]

_client: Langfuse | None = None


class Step:
    """One line in a trace. Langfuse calls it an observation."""

    def __init__(self, observation: Any = None, owner: dict | None = None) -> None:
        self._observation = observation  # None if nothing is recorded
        self._owner = owner or {}

    def start_step(self, name: str, kind: StepKind, *, input: Any = None, **details: Any) -> "Step":
        """Start a step inside this one. `details` are fields of Langfuse such as `metadata`."""
        if self._observation is None:
            return Step()
        return _start(self._observation, name, kind, self._owner, input, details)

    def update(self, *, output: Any = None, **details: Any) -> None:
        if self._observation is not None:
            with _ignore_problems():
                self._observation.update(**_allowed(output=output), **details)

    def end(self, problem: str | None = None, level: str = "ERROR") -> None:
        """Only the first call counts, so a later one cannot turn a finished step into a failure."""
        observation, self._observation = self._observation, None
        if observation is not None:
            with _ignore_problems():
                if problem:
                    observation.update(level=level, status_message=problem)
                observation.end()


# Every request has its own value, so the steps of two users never end up in the same trace.
_trace: ContextVar[Step | None] = ContextVar("trace", default=None)


def connect() -> None:
    global _client
    settings = get_settings()
    secret_key = settings.langfuse_secret_key.get_secret_value()
    if not settings.langfuse_public_key or not secret_key:
        return
    with _ignore_problems():
        _client = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=secret_key,
            base_url=settings.langfuse_base_url,
            tracer_provider=TracerProvider(),  # Our own, so no other library can add to the traces
        )


async def disconnect() -> None:
    """Send what is still waiting."""
    global _client
    client, _client = _client, None
    if client:
        with _ignore_problems():
            await asyncio.to_thread(client.shutdown)


def start_trace(
    name: str, *, user_id: UUID, session_id: UUID, input: Any = None, **details: Any
) -> Step:
    """Start the trace that all further steps of this request belong to. The caller must end it."""
    trace = Step()
    if _client:
        owner = {"user_id": str(user_id), "session_id": str(session_id)}
        trace = _start(_client, name, "agent", owner, input, details)
    _trace.set(trace)
    return trace


@contextmanager
def trace_step(name: str, kind: StepKind, **details: Any) -> Iterator[Step]:
    """Record the code inside as a step of the current trace, if there is one."""
    step = (_trace.get() or Step()).start_step(name, kind, **details)
    try:
        yield step
    except (asyncio.CancelledError, GeneratorExit):
        step.end("The user left", level="WARNING")
        raise
    except Exception as exc:
        step.end(type(exc).__name__)  # Not its text, which could quote a document
        raise
    finally:
        step.end()


@contextmanager
def trace_group(name: str, **details: Any) -> Iterator[Step]:
    """Like `trace_step`, but the steps inside it belong to it instead of the whole trace.

    Not for generators: another task may close them, and the trace could then not be put back.
    """
    with trace_step(name, "chain", **details) as step:
        token = _trace.set(step)
        try:
            yield step
        finally:
            _trace.reset(token)


def _start(parent: Any, name: str, kind: StepKind, owner: dict, input: Any, details: dict) -> Step:
    with _ignore_problems(), propagate_attributes(**owner):
        observation = parent.start_observation(
            name=name, as_type=kind, **_allowed(input=input), **details
        )
        return Step(observation, owner)
    return Step()


def _allowed(**content: Any) -> dict:
    return content if get_settings().langfuse_send_content else {}


@contextmanager
def _ignore_problems() -> Iterator[None]:
    try:
        yield
    except Exception:
        logger.warning("Langfuse failed, so a part of the trace is missing", exc_info=True)
