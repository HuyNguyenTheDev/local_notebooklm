"""Entry point of the worker and scheduler containers. Importing the tasks registers them."""

from taskiq import TaskiqEvents, TaskiqState

import backend.models
import backend.modules.documents.tasks
import backend.modules.study.tasks  # noqa: F401
from backend.infra import tracing
from backend.infra.queue import broker, scheduler

__all__ = ["broker", "scheduler"]


@broker.on_event(TaskiqEvents.WORKER_STARTUP)
async def start(_state: TaskiqState) -> None:
    tracing.connect()


@broker.on_event(TaskiqEvents.WORKER_SHUTDOWN)
async def stop(_state: TaskiqState) -> None:
    await tracing.disconnect()
