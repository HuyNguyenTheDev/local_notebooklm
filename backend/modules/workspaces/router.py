from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Row
from sqlalchemy.exc import IntegrityError

from backend.core.db import SessionDep
from backend.infra.checkpoints import forget_chats
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.chat.repository import ChatRepository
from backend.modules.documents.repository import DocumentRepository
from backend.modules.workspaces.dependencies import CurrentWorkspace, WorkspaceRepositoryDep
from backend.modules.workspaces.models import Workspace
from backend.modules.workspaces.schemas import (
    WorkspaceCreate,
    WorkspacePreview,
    WorkspaceRename,
    WorkspaceSummary,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])

_NAME_TAKEN = HTTPException(status_code=409, detail="You already have a workspace with this name")


@router.get("", response_model=list[WorkspaceSummary])
async def list_workspaces(
    user: CurrentUser, workspaces: WorkspaceRepositoryDep, q: str = ""
) -> Sequence[Row]:
    return await workspaces.list_by_owner(user.id, q.strip())


@router.post("", response_model=WorkspacePreview, status_code=201)
async def create_workspace(
    body: WorkspaceCreate,
    user: CurrentUser,
    workspaces: WorkspaceRepositoryDep,
    session: SessionDep,
) -> Workspace:
    workspace = await workspaces.add(user.id, body.name)
    if workspace is None:
        raise _NAME_TAKEN
    await session.commit()
    return workspace


@router.get("/{workspace_id}", response_model=WorkspacePreview)
async def get_workspace(workspace: CurrentWorkspace) -> Workspace:
    return workspace


@router.patch("/{workspace_id}", response_model=WorkspacePreview)
async def rename_workspace(
    workspace: CurrentWorkspace, body: WorkspaceRename, session: SessionDep
) -> Workspace:
    workspace.name = body.name
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise _NAME_TAKEN from None
    return workspace


@router.delete("/{workspace_id}", status_code=204)
async def delete_workspace(
    workspace: CurrentWorkspace,
    workspaces: WorkspaceRepositoryDep,
    documents: Annotated[DocumentRepository, Depends()],
    chats: Annotated[ChatRepository, Depends()],
    session: SessionDep,
) -> None:
    await forget_chats([chat.id for chat in await chats.list_sessions(workspace.id)])
    await documents.clean_up_later(workspace.id)
    await workspaces.delete(workspace.id)
    await session.commit()
