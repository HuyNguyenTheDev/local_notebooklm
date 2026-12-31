from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from backend.modules.auth.dependencies import CurrentUser
from backend.modules.workspaces.models import Workspace
from backend.modules.workspaces.repository import WorkspaceRepository

WorkspaceRepositoryDep = Annotated[WorkspaceRepository, Depends()]


async def get_current_workspace(
    workspace_id: UUID, user: CurrentUser, workspaces: WorkspaceRepositoryDep
) -> Workspace:
    """Load the workspace in the URL and check that the user owns it.

    Every endpoint under /workspaces/{workspace_id} goes through here.
    """
    workspace = await workspaces.get(workspace_id, user.id)
    if workspace is None:
        # 404 instead of 403, so outsiders cannot learn which workspaces exist.
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


CurrentWorkspace = Annotated[Workspace, Depends(get_current_workspace)]
