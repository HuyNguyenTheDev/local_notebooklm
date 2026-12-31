"""Queries for documents.

Postgres is the source of truth for ingest. A document moves through these states:

    uploading -> pending -> processing -> done or failed

`next_check_at` says when a document counts as stuck if its state has not changed. Losing a job,
the worker or even all of Redis is therefore harmless: `requeue_stuck` finds the document later.
"""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import undefer

from backend.core.db import SessionDep
from backend.modules.documents.models import Chunk, Document, FileDeletion

MAX_ATTEMPTS = 4

_UPLOAD_LIMIT = timedelta(hours=1)
_QUEUE_LIMIT = timedelta(minutes=10)
_HEARTBEAT_LIMIT = timedelta(minutes=2)
_RETRY_DELAY = timedelta(minutes=1)  # Doubles with every attempt
# Upload URLs stay valid for five minutes, so a file can still arrive after its deletion.
_DELETION_PERIOD = timedelta(minutes=10)


def workspace_folder(workspace_id: UUID) -> str:
    return f"workspaces/{workspace_id}/"


def document_folder(document: Document) -> str:
    return f"{workspace_folder(document.workspace_id)}documents/{document.id}/"


def file_key(document: Document) -> str:
    # Built from IDs only. The file name comes from the user and is not safe in a path.
    return f"{document_folder(document)}original"


class DocumentRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add(
        self, workspace_id: UUID, filename: str, file_type: str, size_bytes: int
    ) -> Document:
        document = Document(
            workspace_id=workspace_id,
            filename=filename,
            file_type=file_type,
            size_bytes=size_bytes,
            next_check_at=func.now() + _UPLOAD_LIMIT,
        )
        self.session.add(document)
        await self.session.flush()
        return document

    async def get(self, document_id: UUID, workspace_id: UUID) -> Document | None:
        """Load a document together with its full text."""
        return await self.session.scalar(
            select(Document)
            .where(Document.id == document_id, Document.workspace_id == workspace_id)
            .options(undefer(Document.raw_text))
        )

    async def list_by_workspace(self, workspace_id: UUID) -> Sequence[Document]:
        statement = (
            select(Document)
            .where(Document.workspace_id == workspace_id)
            .order_by(Document.created_at.desc())
        )
        return (await self.session.scalars(statement)).all()

    async def get_raw_text(self, document_id: UUID) -> str | None:
        return await self.session.scalar(
            select(Document.raw_text).where(Document.id == document_id)
        )

    async def delete(self, document: Document) -> None:
        await self.delete_files_later(document_folder(document))
        await self.session.execute(delete(Document).where(Document.id == document.id))

    async def list_chunks(self, document_id: UUID) -> Sequence[Chunk]:
        statement = (
            select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index)
        )
        return (await self.session.scalars(statement)).all()

    # Ingest

    async def queue(self, document_id: UUID, *from_statuses: str) -> bool:
        """Mark a document as waiting for the worker. Return False if its state has changed."""
        return await self._change(
            document_id,
            Document.parse_status.in_(from_statuses),
            parse_status="pending",
            attempts=0,
            error_code=None,
            next_check_at=func.now() + _QUEUE_LIMIT,
        )

    async def claim(self, document_id: UUID) -> Document | None:
        """Start processing. Only one worker can win, so a duplicate job does nothing."""
        return await self.session.scalar(
            update(Document)
            .where(Document.id == document_id, Document.parse_status == "pending")
            .values(
                parse_status="processing",
                attempts=Document.attempts + 1,
                next_check_at=func.now() + _HEARTBEAT_LIMIT,
            )
            .returning(Document)
        )

    async def heartbeat(self, document: Document) -> None:
        """Show that the worker is still alive."""
        await self._change_claimed(document, next_check_at=func.now() + _HEARTBEAT_LIMIT)

    async def finish(self, document: Document, raw_text: str, chunks: list[Chunk]) -> bool:
        """Store the result. Return False if the document was deleted or taken over."""
        # Changing the document first locks its row until the chunks are written.
        if not await self._change_claimed(
            document, parse_status="done", raw_text=raw_text, next_check_at=None
        ):
            return False
        await self.session.execute(delete(Chunk).where(Chunk.document_id == document.id))
        self.session.add_all(chunks)
        await self.session.flush()
        return True

    async def fail(self, document: Document, error_code: str) -> None:
        await self._change_claimed(
            document, parse_status="failed", error_code=error_code, next_check_at=None
        )

    async def retry_later(self, document: Document) -> None:
        """Wait for `requeue_stuck` to queue the document again, longer after each attempt."""
        delay = _RETRY_DELAY * 2 ** (document.attempts - 1)
        await self._change_claimed(
            document, parse_status="pending", next_check_at=func.now() + delay
        )

    async def requeue_stuck(self) -> list[UUID]:
        """Return documents that need a new job."""
        is_late = Document.next_check_at < func.now()
        # For example a file that crashes the worker every time.
        await self.session.execute(
            update(Document)
            .where(
                is_late, Document.parse_status == "processing", Document.attempts >= MAX_ATTEMPTS
            )
            .values(parse_status="failed", error_code="processing_failed", next_check_at=None)
        )
        late = await self.session.scalars(
            update(Document)
            .where(is_late, Document.parse_status.in_(["pending", "processing"]))
            .values(parse_status="pending", next_check_at=func.now() + _QUEUE_LIMIT)
            .returning(Document.id)
        )
        return list(late)

    async def delete_abandoned_uploads(self) -> None:
        """The browser asked for an upload URL but never confirmed the upload."""
        abandoned = await self.session.scalars(
            select(Document)
            .where(Document.parse_status == "uploading", Document.next_check_at < func.now())
            .with_for_update(skip_locked=True)
        )
        for document in abandoned.all():
            await self.delete(document)

    async def _change_claimed(self, document: Document, **values: object) -> bool:
        """Change a document only while this attempt still owns it."""
        return await self._change(
            document.id,
            Document.parse_status == "processing",
            Document.attempts == document.attempts,
            **values,
        )

    async def _change(self, document_id: UUID, *conditions, **values: object) -> bool:
        changed = await self.session.scalar(
            update(Document)
            .where(Document.id == document_id, *conditions)
            .values(**values)
            .returning(Document.id)
        )
        return changed is not None

    # Stored files

    async def delete_files_later(self, prefix: str) -> None:
        """Note which files to delete, in the same transaction that deletes their documents."""
        await self.session.execute(
            insert(FileDeletion).values(prefix=prefix).on_conflict_do_nothing()
        )

    async def list_file_deletions(self) -> Sequence[str]:
        return (await self.session.scalars(select(FileDeletion.prefix))).all()

    async def forget_old_file_deletion(self, prefix: str) -> None:
        await self.session.execute(
            delete(FileDeletion).where(
                FileDeletion.prefix == prefix,
                FileDeletion.created_at < func.now() - _DELETION_PERIOD,
            )
        )
