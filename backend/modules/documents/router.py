import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile

from backend.ai.rag.parsing import SUPPORTED_EXTENSIONS
from backend.core.db import SessionDep
from backend.modules.documents.ingest import ingest_file, rechunk_file
from backend.modules.documents.models import Chunk, Document
from backend.modules.documents.repository import DocumentRepository
from backend.modules.documents.schemas import ChunkRecord, DocumentPreview
from backend.modules.workspaces.dependencies import (
    QueryWorkspace,
    WorkspaceRepositoryDep,
    require_workspace,
)

UPLOADS_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"

router = APIRouter(tags=["documents"])

DocumentRepositoryDep = Annotated[DocumentRepository, Depends()]


async def get_document(file_id: UUID, documents: DocumentRepositoryDep) -> Document:
    document = await documents.get(file_id)
    if document is None:
        raise HTTPException(status_code=404, detail="File not found")
    return document


DocumentDep = Annotated[Document, Depends(get_document)]


@router.post("/upload", response_model=list[DocumentPreview])
async def upload_files(
    background_tasks: BackgroundTasks,
    files: Annotated[list[UploadFile], File()],
    workspace_id: Annotated[str, Form()],
    workspaces: WorkspaceRepositoryDep,
    documents: DocumentRepositoryDep,
    session: SessionDep,
) -> list[Document]:
    """Store the files and return at once. Ingest runs in the background."""
    # Check every file first, so one bad file cannot leave the others half processed.
    extensions = [Path(file.filename or "").suffix.lower() for file in files]
    for file, extension in zip(files, extensions, strict=True):
        if extension not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{extension}' for {file.filename}. "
                "Allowed: pdf, txt, md",
            )

    workspace = await require_workspace(workspace_id, workspaces)

    await asyncio.to_thread(UPLOADS_DIR.mkdir, parents=True, exist_ok=True)
    created = []
    for file, extension in zip(files, extensions, strict=True):
        stored_path = UPLOADS_DIR / f"{uuid4()}{extension}"
        await asyncio.to_thread(stored_path.write_bytes, await file.read())
        document = await documents.add(workspace.id, file.filename, extension.lstrip("."))
        background_tasks.add_task(ingest_file, document.id, workspace.id, stored_path)
        created.append(document)

    await session.commit()
    return created


@router.get("/documents", response_model=list[DocumentPreview])
async def list_documents(
    workspace: QueryWorkspace, documents: DocumentRepositoryDep
) -> Sequence[Document]:
    return await documents.list_by_workspace(workspace.id)


@router.get("/documents/{file_id}/status")
async def get_document_status(document: DocumentDep) -> dict:
    return {
        "file_id": str(document.id),
        "filename": document.filename,
        "parse_status": document.parse_status,
    }


@router.get("/documents/{file_id}")
async def get_document_content(document: DocumentDep) -> dict:
    return {
        "id": str(document.id),
        "filename": document.filename,
        "file_type": document.file_type,
        "parse_status": document.parse_status,
        "raw_text": document.raw_text or "",
    }


@router.get("/documents/{file_id}/chunks", response_model=list[ChunkRecord])
async def list_document_chunks(
    document: DocumentDep, documents: DocumentRepositoryDep
) -> Sequence[Chunk]:
    return await documents.list_chunks(document.id)


@router.post("/documents/{file_id}/rechunk")
async def rechunk_document(document: DocumentDep, background_tasks: BackgroundTasks) -> dict:
    text = (document.raw_text or "").strip()
    if not text:
        raise HTTPException(
            status_code=400,
            detail="Document has no parsed text to rechunk. Please upload it again.",
        )
    if document.parse_status == "processing":
        raise HTTPException(status_code=409, detail="Document is already processing")

    background_tasks.add_task(rechunk_file, document.id, document.workspace_id, text)
    return {"status": "processing", "id": str(document.id)}


@router.delete("/documents/{file_id}")
async def delete_document(
    file_id: UUID,
    workspace: QueryWorkspace,
    documents: DocumentRepositoryDep,
    session: SessionDep,
) -> dict:
    if not await documents.delete(file_id, workspace.id):
        raise HTTPException(status_code=404, detail="File not found")
    await session.commit()
    return {"status": "deleted", "id": str(file_id)}


@router.patch("/documents/{file_id}")
async def rename_document(
    file_id: UUID,
    new_filename: str,
    workspace: QueryWorkspace,
    documents: DocumentRepositoryDep,
    session: SessionDep,
) -> dict:
    if not await documents.rename(file_id, workspace.id, new_filename):
        raise HTTPException(status_code=404, detail="File not found")
    await session.commit()
    return {"status": "renamed", "id": str(file_id), "new_filename": new_filename}
