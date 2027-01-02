from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from backend.modules.study.models import Artifact
from backend.modules.study.repository import ArtifactRepository
from backend.modules.workspaces.dependencies import CurrentWorkspace

ArtifactRepositoryDep = Annotated[ArtifactRepository, Depends()]


async def get_artifact(
    artifact_id: UUID, workspace: CurrentWorkspace, artifacts: ArtifactRepositoryDep
) -> Artifact:
    artifact = await artifacts.get(artifact_id, workspace.id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return artifact


ArtifactDep = Annotated[Artifact, Depends(get_artifact)]
