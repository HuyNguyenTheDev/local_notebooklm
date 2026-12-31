"""Background jobs for documents."""

import logging
from uuid import UUID

from backend.core.db import open_session
from backend.infra import storage
from backend.infra.queue import broker
from backend.modules.documents.ingest import ingest_document
from backend.modules.documents.repository import DocumentRepository

logger = logging.getLogger(__name__)


@broker.task(task_name="documents.ingest")
async def ingest_task(document_id: UUID) -> None:
    await ingest_document(document_id)


@broker.task(task_name="documents.clean_up", schedule=[{"cron": "* * * * *"}])
async def clean_up() -> None:
    """Every minute: queue stuck documents again and delete files that are no longer needed."""
    async with open_session() as session, session.begin():
        documents = DocumentRepository(session)
        stuck = await documents.requeue_stuck()
        await documents.delete_abandoned_uploads()
    for document_id in stuck:
        logger.info("Queueing document %s again", document_id)
        await enqueue_ingest(document_id)
    await delete_files()


async def delete_files() -> None:
    async with open_session() as session:
        prefixes = await DocumentRepository(session).list_file_deletions()
    for prefix in prefixes:
        try:
            await storage.delete_folder(prefix)
        except storage.StorageError as exc:
            logger.warning("Could not delete the files in %s: %s", prefix, exc)
            continue
        async with open_session() as session, session.begin():
            await DocumentRepository(session).forget_old_file_deletion(prefix)


async def enqueue_ingest(document_id: UUID) -> None:
    """Tell the worker about a document that is already marked as pending in the database."""
    try:
        await ingest_task.kiq(document_id)
    except Exception:
        # The document is safe in the database. `clean_up` queues it again later.
        logger.exception("Could not queue document %s", document_id)
