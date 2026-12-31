from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from backend.core.db import SessionDep
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.documents.repository import DocumentRepository, workspace_folder
from backend.modules.workspaces.dependencies import CurrentWorkspace, WorkspaceRepositoryDep
from backend.modules.workspaces.models import Workspace
from backend.modules.workspaces.schemas import WorkspaceCreate, WorkspacePreview

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspacePreview])
async def list_workspaces(
    user: CurrentUser, workspaces: WorkspaceRepositoryDep, q: str = ""
) -> Sequence[Workspace]:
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
        raise HTTPException(status_code=409, detail="You already have a workspace with this name")
    await session.commit()
    return workspace


@router.get("/{workspace_id}", response_model=WorkspacePreview)
async def get_workspace(workspace: CurrentWorkspace) -> Workspace:
    return workspace


@router.delete("/{workspace_id}", status_code=204)
async def delete_workspace(
    workspace: CurrentWorkspace,
    workspaces: WorkspaceRepositoryDep,
    documents: Annotated[DocumentRepository, Depends()],
    session: SessionDep,
) -> None:
    await documents.delete_files_later(workspace_folder(workspace.id))
    await workspaces.delete(workspace.id)
    await session.commit()
