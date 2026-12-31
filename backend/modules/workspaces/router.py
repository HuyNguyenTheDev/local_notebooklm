from collections.abc import Sequence

from fastapi import APIRouter, HTTPException

from backend.core.db import SessionDep
from backend.modules.workspaces.dependencies import WorkspaceRepositoryDep, require_workspace
from backend.modules.workspaces.models import Workspace
from backend.modules.workspaces.schemas import WorkspaceCreate, WorkspacePreview

router = APIRouter(prefix="/documents", tags=["workspaces"])


@router.get("/workspaces", response_model=list[WorkspacePreview])
async def list_workspaces(workspaces: WorkspaceRepositoryDep) -> Sequence[Workspace]:
    return await workspaces.search()


@router.post("/workspaces", response_model=WorkspacePreview, status_code=201)
async def create_workspace(
    body: WorkspaceCreate, workspaces: WorkspaceRepositoryDep, session: SessionDep
) -> Workspace:
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Workspace name cannot be empty")
    workspace = await workspaces.get_or_create(name)
    await session.commit()
    return workspace


@router.get("/workspaces/search", response_model=list[WorkspacePreview])
async def search_workspaces(
    workspaces: WorkspaceRepositoryDep, q: str = ""
) -> Sequence[Workspace]:
    return await workspaces.search(q.strip())


@router.delete("/workspace/{workspace_id}")
async def delete_workspace(
    workspace_id: str, workspaces: WorkspaceRepositoryDep, session: SessionDep
) -> dict:
    workspace = await require_workspace(workspace_id, workspaces)
    deleted_files = await workspaces.delete(workspace.id)
    await session.commit()
    return {
        "status": "deleted",
        "workspace_id": str(workspace.id),
        "deleted_files": deleted_files,
    }
