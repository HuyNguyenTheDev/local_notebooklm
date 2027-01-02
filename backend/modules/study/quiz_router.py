"""Take a quiz. Creating, listing and deleting one works like for every skill, see router.py."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend.ai.workflows.quiz import Quiz
from backend.core.db import SessionDep
from backend.modules.study.dependencies import ArtifactDep
from backend.modules.study.models import QuizAttempt
from backend.modules.study.quiz_repository import QuizAttemptRepository
from backend.modules.study.quiz_service import choose_questions, show_answers, show_attempt
from backend.modules.study.schemas import AnswerCreate, AnswerRecord, AttemptCreate, AttemptRecord

router = APIRouter(
    prefix="/workspaces/{workspace_id}/artifacts/{artifact_id}/attempts", tags=["study"]
)

AttemptRepositoryDep = Annotated[QuizAttemptRepository, Depends()]


async def get_quiz(artifact: ArtifactDep) -> Quiz:
    if artifact.kind != "quiz":
        raise HTTPException(status_code=404, detail="Quiz not found")
    if artifact.output is None:
        raise HTTPException(status_code=409, detail="The quiz is not ready")
    return Quiz.model_validate(artifact.output)


QuizDep = Annotated[Quiz, Depends(get_quiz)]


async def get_attempt(
    attempt_id: UUID, artifact: ArtifactDep, attempts: AttemptRepositoryDep
) -> QuizAttempt:
    attempt = await attempts.get(attempt_id, artifact.id)
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return attempt


@router.post("", response_model=AttemptRecord, status_code=201)
async def start_attempt(
    artifact: ArtifactDep,
    quiz: QuizDep,
    body: AttemptCreate,
    attempts: AttemptRepositoryDep,
    session: SessionDep,
) -> AttemptRecord:
    questions = choose_questions(quiz, body.questions)
    if questions is None:
        raise HTTPException(status_code=422, detail="Unknown question")
    attempt = await attempts.add(artifact.id, questions)
    await session.commit()
    return await show_attempt(session, artifact, quiz, attempt)


@router.get("/latest", response_model=AttemptRecord | None)
async def get_latest_attempt(
    artifact: ArtifactDep, quiz: QuizDep, attempts: AttemptRepositoryDep, session: SessionDep
) -> AttemptRecord | None:
    """Continue after a reload. Empty if the user has never started."""
    attempt = await attempts.get_latest(artifact.id)
    return attempt and await show_attempt(session, artifact, quiz, attempt)


@router.post("/{attempt_id}/answers", response_model=AnswerRecord)
async def answer_question(
    artifact: ArtifactDep,
    quiz: QuizDep,
    attempt: Annotated[QuizAttempt, Depends(get_attempt)],
    body: AnswerCreate,
    attempts: AttemptRepositoryDep,
    session: SessionDep,
) -> AnswerRecord:
    """Store the choice, then tell whether it is right. The first choice of a question counts."""
    if body.question not in attempt.questions:
        raise HTTPException(status_code=422, detail="Unknown question")
    choice = await attempts.answer(attempt.id, body.question, body.choice)
    await session.commit()
    answers = await show_answers(session, artifact.workspace_id, quiz, {body.question: choice})
    return answers[body.question]
