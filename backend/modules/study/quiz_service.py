"""Take a quiz. The answer of a question leaves the server only after the user has chosen one."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.rag.retrieval import load_chunks
from backend.ai.workflows.quiz import Quiz
from backend.modules.study.models import Artifact, QuizAttempt
from backend.modules.study.schemas import AnswerRecord, AttemptRecord, SourcePassage


def choose_questions(quiz: Quiz, wanted: list[int] | None) -> list[int] | None:
    """Return the numbers of the questions in their usual order, or None if one does not exist."""
    every = range(len(quiz.questions))
    if wanted is None:
        return list(every)
    return sorted(set(wanted)) if set(wanted) <= set(every) else None


async def show_attempt(
    session: AsyncSession, artifact: Artifact, quiz: Quiz, attempt: QuizAttempt
) -> AttemptRecord:
    choices = {int(number): choice for number, choice in attempt.answers.items()}
    return AttemptRecord(
        id=attempt.id,
        questions=attempt.questions,
        answers=await show_answers(session, artifact.workspace_id, quiz, choices),
    )


async def show_answers(
    session: AsyncSession, workspace_id: UUID, quiz: Quiz, choices: dict[int, int]
) -> dict[int, AnswerRecord]:
    """Return the answers of these questions, with what the user has chosen."""
    chosen = {number: quiz.questions[number] for number in choices}
    ids = {id for question in chosen.values() for id in question.passage_ids}
    passages = await load_chunks(session, workspace_id, ids) if ids else {}
    return {
        number: AnswerRecord(
            choice=choices[number],
            correct=question.correct,
            explanation=question.explanation,
            sources=[
                SourcePassage.model_validate(passages[id])
                for id in question.passage_ids
                if id in passages
            ],
        )
        for number, question in chosen.items()
    }
