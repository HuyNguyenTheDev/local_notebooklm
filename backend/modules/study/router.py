"""Mind maps and other things to study with. The same endpoints serve every skill.

Creating one takes a while, so the worker does it. The browser asks for the status until it is
"done" or "failed".
"""

from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend.core.db import SessionDep
from backend.modules.study import tasks
from backend.modules.study.models import Artifact
from backend.modules.study.repository import ArtifactRepository
from backend.modules.study.schemas import ArtifactCreate, ArtifactPreview, ArtifactRecord
from backend.modules.study.service import (
    InvalidInput,
    NoDocuments,
    create_artifact,
    show_artifact,
)
from backend.modules.usage.dependencies import check_budget
from backend.modules.workspaces.dependencies import CurrentWorkspace

router = APIRouter(prefix="/workspaces/{workspace_id}/artifacts", tags=["study"])

ArtifactRepositoryDep = Annotated[ArtifactRepository, Depends()]


async def get_artifact(
    artifact_id: UUID, workspace: CurrentWorkspace, artifacts: ArtifactRepositoryDep
) -> Artifact:
    artifact = await artifacts.get(artifact_id, workspace.id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return artifact


ArtifactDep = Annotated[Artifact, Depends(get_artifact)]


@router.post(
    "", response_model=ArtifactPreview, status_code=202, dependencies=[Depends(check_budget)]
)
async def start_artifact(
    workspace: CurrentWorkspace, body: ArtifactCreate, session: SessionDep
) -> Artifact:
    try:
        return await create_artifact(session, workspace, body.kind, body.input)
    except InvalidInput as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except NoDocuments as exc:
        raise HTTPException(status_code=409, detail="No document is ready") from exc


@router.get("", response_model=list[ArtifactPreview])
async def list_artifacts(
    workspace: CurrentWorkspace, artifacts: ArtifactRepositoryDep
) -> Sequence[Artifact]:
    return await artifacts.list_by_workspace(workspace.id)


@router.get("/{artifact_id}", response_model=ArtifactRecord)
async def get_artifact_content(artifact: ArtifactDep, session: SessionDep) -> ArtifactRecord:
    return await show_artifact(session, artifact)


@router.post("/{artifact_id}/retry", status_code=202, dependencies=[Depends(check_budget)])
async def retry_artifact(
    artifact: ArtifactDep, artifacts: ArtifactRepositoryDep, session: SessionDep
) -> None:
    """Try again after a failure, with the same input."""
    if not await artifacts.queue_again(artifact.id):
        raise HTTPException(status_code=409, detail="Only a failed artifact can be tried again")
    await session.commit()
    await tasks.enqueue_run(artifact.id)


@router.delete("/{artifact_id}", status_code=204)
async def delete_artifact(
    artifact: ArtifactDep, artifacts: ArtifactRepositoryDep, session: SessionDep
) -> None:
    await artifacts.delete(artifact)
    await session.commit()
