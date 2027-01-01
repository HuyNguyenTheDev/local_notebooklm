"""Run a skill and store its result. Runs in the worker."""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from backend.ai.workflows.skill import Progress, StudyFailed
from backend.core.db import open_session
from backend.infra.heartbeat import keep_alive
from backend.infra.tracing import start_trace
from backend.infra.usage import start_recording
from backend.modules.study.models import Artifact
from backend.modules.study.repository import MAX_ATTEMPTS, ArtifactRepository
from backend.modules.study.skills import SKILLS
from backend.modules.usage.service import save_study_usage

logger = logging.getLogger(__name__)


class _NotNeeded(Exception):
    """The artifact was deleted, or another worker has taken over."""


@asynccontextmanager
async def _artifacts() -> AsyncIterator[ArtifactRepository]:
    """One short transaction."""
    async with open_session() as session, session.begin():
        yield ArtifactRepository(session)


async def run_artifact(artifact_id: UUID) -> None:
    async with _artifacts() as artifacts:
        artifact = await artifacts.claim(artifact_id)
        owner_id = artifact and await artifacts.get_owner_id(artifact.workspace_id)
    if artifact is None:
        logger.info("Skipped artifact %s: it is not waiting", artifact_id)
        return

    async def beat() -> None:
        async with _artifacts() as artifacts:
            await artifacts.heartbeat(artifact)

    calls = start_recording()
    trace = start_trace(
        f"create_{artifact.kind}",
        user_id=owner_id,
        session_id=artifact_id,
        metadata={"workspace_id": str(artifact.workspace_id), "attempt": artifact.attempts},
    )
    started = time.monotonic()
    usage_status = "failed"
    try:
        async with keep_alive(beat):
            await _create(artifact)
    except _NotNeeded:
        logger.info("Stopped: artifact %s was deleted or restarted", artifact_id)
        trace.end("No longer needed", level="WARNING")
    except StudyFailed as exc:
        logger.warning("Artifact %s cannot be created: %s", artifact_id, exc.code)
        trace.end(exc.code)
        async with _artifacts() as artifacts:
            await artifacts.fail(artifact, exc.code)
    except Exception as exc:
        # Most likely temporary, such as a network failure.
        logger.exception("Attempt %d failed for artifact %s", artifact.attempts, artifact_id)
        trace.end(type(exc).__name__)
        async with _artifacts() as artifacts:
            if artifact.attempts < MAX_ATTEMPTS:
                await artifacts.retry_later(artifact)
            else:
                await artifacts.fail(artifact, "processing_failed")
    else:
        usage_status = "completed"
    finally:
        trace.end()

    if calls:
        latency_ms = round((time.monotonic() - started) * 1000)
        await save_study_usage(artifact.workspace_id, artifact_id, calls, latency_ms, usage_status)


async def _create(artifact: Artifact) -> None:
    skill = SKILLS[artifact.kind]

    async def report(progress: Progress) -> None:
        async with _artifacts() as artifacts:
            if not await artifacts.set_progress(artifact, progress.model_dump()):
                raise _NotNeeded  # The remaining calls would cost money for nothing

    options = skill.input_schema.model_validate(artifact.input)
    result = await skill.run(artifact.workspace_id, options, report)
    async with _artifacts() as artifacts:
        if not await artifacts.finish(artifact, result.title, result.model_dump(mode="json")):
            raise _NotNeeded
    logger.info("Created the %s %s", artifact.kind, artifact.id)
