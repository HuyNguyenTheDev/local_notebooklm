from typing import Annotated

from fastapi import Depends, HTTPException, Query

from backend.modules.workspaces.models import Workspace
from backend.modules.workspaces.repository import WorkspaceRepository

WorkspaceRepositoryDep = Annotated[WorkspaceRepository, Depends()]


async def require_workspace(key: str, workspaces: WorkspaceRepository) -> Workspace:
    workspace = await workspaces.resolve(key)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


async def workspace_from_query(
    workspace_id: Annotated[str, Query()], workspaces: WorkspaceRepositoryDep
) -> Workspace:
    return await require_workspace(workspace_id, workspaces)


QueryWorkspace = Annotated[Workspace, Depends(workspace_from_query)]
