"""Background jobs for skills."""

import logging
from uuid import UUID

from backend.core.db import open_session
from backend.infra.queue import broker
from backend.modules.study.repository import ArtifactRepository
from backend.modules.study.run import run_artifact

logger = logging.getLogger(__name__)


@broker.task(task_name="study.run")
async def run_task(artifact_id: UUID) -> None:
    await run_artifact(artifact_id)


@broker.task(task_name="study.requeue", schedule=[{"cron": "* * * * *"}])
async def requeue() -> None:
    """Every minute: queue artifacts again whose job was lost or failed."""
    async with open_session() as session, session.begin():
        stuck = await ArtifactRepository(session).requeue_stuck()
    for artifact_id in stuck:
        logger.info("Queueing artifact %s again", artifact_id)
        await enqueue_run(artifact_id)


async def enqueue_run(artifact_id: UUID) -> None:
    """Tell the worker about an artifact that is already marked as pending in the database."""
    try:
        await run_task.kiq(artifact_id)
    except Exception:
        # The artifact is safe in the database. `requeue` queues it again later.
        logger.exception("Could not queue artifact %s", artifact_id)
