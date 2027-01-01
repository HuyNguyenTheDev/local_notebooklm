"""Show that a long job is still running, so that no other worker takes it over."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

_SECONDS = 30


@asynccontextmanager
async def keep_alive(beat: Callable[[], Awaitable[None]]) -> AsyncIterator[None]:
    """Call `beat` regularly while the code inside runs, however long it takes."""

    async def repeat() -> None:
        while True:
            await asyncio.sleep(_SECONDS)
            try:
                await beat()
            except Exception:
                logger.warning("Heartbeat failed", exc_info=True)

    task = asyncio.create_task(repeat())
    try:
        yield
    finally:
        task.cancel()
