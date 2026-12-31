"""Entry point of the worker and scheduler containers. Importing the tasks registers them."""

import backend.models
import backend.modules.documents.tasks  # noqa: F401
from backend.infra.queue import broker, scheduler

__all__ = ["broker", "scheduler"]
