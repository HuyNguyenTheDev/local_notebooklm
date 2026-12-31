"""Documents in a workspace.

Uploading takes three steps, so large files never pass through the API:
1. The browser asks for an upload URL.
2. The browser sends the file directly to storage.
3. The browser confirms, and the worker starts processing.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend.ai.rag.parsing import CONTENT_TYPES
from backend.core.config import get_settings
from backend.core.db import SessionDep
from backend.infra import storage
from backend.modules.documents import tasks
from backend.modules.documents.models import Chunk, Document
from backend.modules.documents.repository import DocumentRepository, file_key
from backend.modules.documents.schemas import (
    ChunkRecord,
    DocumentContent,
    DocumentPreview,
    DocumentRename,
    UploadRequest,
    UploadTicket,
)
from backend.modules.workspaces.dependencies import CurrentWorkspace

router = APIRouter(prefix="/workspaces/{workspace_id}/documents", tags=["documents"])

DocumentRepositoryDep = Annotated[DocumentRepository, Depends()]


async def get_document(
    document_id: UUID, workspace: CurrentWorkspace, documents: DocumentRepositoryDep
) -> Document:
    document = await documents.get(document_id, workspace.id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


DocumentDep = Annotated[Document, Depends(get_document)]


@router.post("", response_model=UploadTicket, status_code=201)
async def start_upload(
    workspace: CurrentWorkspace,
    body: UploadRequest,
    documents: DocumentRepositoryDep,
    session: SessionDep,
) -> dict:
    file_type = Path(body.filename).suffix.lower().lstrip(".")
    if file_type not in CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF, TXT and MD files are supported")
    max_mb = get_settings().max_upload_mb
    if body.size_bytes > max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"The file is larger than {max_mb} MB")

    document = await documents.add(workspace.id, body.filename, file_type, body.size_bytes)
    content_type = CONTENT_TYPES[file_type]
    upload_url = storage.create_upload_url(file_key(document), content_type, body.size_bytes)
    await session.commit()
    return {"document": document, "upload_url": upload_url, "content_type": content_type}


@router.post("/{document_id}/complete", status_code=202)
async def complete_upload(
    document: DocumentDep, documents: DocumentRepositoryDep, session: SessionDep
) -> None:
    """Check that the file has arrived and hand it to the worker."""
    if await storage.get_size(file_key(document)) != document.size_bytes:
        raise HTTPException(status_code=409, detail="The file has not been uploaded completely")
    # Confirming twice is harmless: the second time, the document is no longer "uploading".
    if await documents.queue(document.id, "uploading"):
        await session.commit()
        await tasks.enqueue_ingest(document.id)


@router.get("", response_model=list[DocumentPreview])
async def list_documents(
    workspace: CurrentWorkspace, documents: DocumentRepositoryDep
) -> Sequence[Document]:
    return await documents.list_by_workspace(workspace.id)


@router.get("/{document_id}", response_model=DocumentContent)
async def get_document_content(document: DocumentDep) -> Document:
    return document


@router.get("/{document_id}/chunks", response_model=list[ChunkRecord])
async def list_document_chunks(
    document: DocumentDep, documents: DocumentRepositoryDep
) -> Sequence[Chunk]:
    return await documents.list_chunks(document.id)


@router.post("/{document_id}/retry", status_code=202)
async def retry_document(
    document: DocumentDep, documents: DocumentRepositoryDep, session: SessionDep
) -> None:
    """Process the original file again, without a new upload."""
    if not await documents.queue(document.id, "done", "failed"):
        raise HTTPException(status_code=409, detail="The document is not finished yet")
    await session.commit()
    await tasks.enqueue_ingest(document.id)


@router.patch("/{document_id}", response_model=DocumentPreview)
async def rename_document(
    document: DocumentDep, body: DocumentRename, session: SessionDep
) -> Document:
    document.filename = body.filename
    await session.commit()
    return document


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document: DocumentDep, documents: DocumentRepositoryDep, session: SessionDep
) -> None:
    await documents.delete(document)
    await session.commit()
