"""Create and show artifacts. The worker does the real work, see run.py."""

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.rag.retrieval import load_chunks
from backend.modules.study import tasks
from backend.modules.study.models import Artifact
from backend.modules.study.repository import ArtifactRepository
from backend.modules.study.schemas import ArtifactPreview, ArtifactRecord, SourcePassage
from backend.modules.study.skills import SKILLS
from backend.modules.workspaces.models import Workspace


class InvalidInput(Exception):
    pass


class NoDocuments(Exception):
    pass


async def create_artifact(
    session: AsyncSession, workspace: Workspace, kind: str, input: dict
) -> Artifact:
    """Save an artifact and give it to the worker. The caller checks the budget before."""
    skill = SKILLS.get(kind)
    if skill is None:
        raise InvalidInput(f"Unknown kind. Use one of: {', '.join(SKILLS)}")
    try:
        options = skill.input_schema.model_validate(input)
    except ValidationError as exc:
        fields = {".".join(map(str, error["loc"])) for error in exc.errors()}
        raise InvalidInput(f"Invalid input: {', '.join(sorted(fields))}") from exc

    artifacts = ArtifactRepository(session)
    documents = await artifacts.list_ready_documents(workspace.id, options.document_ids)
    if not documents:
        raise NoDocuments
    # Always a list, so that later it is clear which documents "all" were.
    options = options.model_copy(update={"document_ids": list(documents)})
    filenames = list(documents.values())
    # Until the skill has found a better one.
    title = filenames[0] if len(filenames) == 1 else workspace.name
    artifact = await artifacts.add(workspace.id, kind, title, options.model_dump(mode="json"))
    await session.commit()
    await tasks.enqueue_run(artifact.id)
    return artifact


async def show_artifact(session: AsyncSession, artifact: Artifact) -> ArtifactRecord:
    """Return the artifact with its sources, as far as the user may see them already."""
    content, sources = None, {}
    if artifact.output is not None:
        skill = SKILLS[artifact.kind]
        view = skill.show(skill.output_schema.model_validate(artifact.output))
        content = view.content.model_dump(mode="json")
        sources = await load_chunks(session, artifact.workspace_id, view.passage_ids)
    return ArtifactRecord(
        **ArtifactPreview.model_validate(artifact).model_dump(),
        input=artifact.input,
        content=content,
        sources={id: SourcePassage.model_validate(chunk) for id, chunk in sources.items()},
    )
