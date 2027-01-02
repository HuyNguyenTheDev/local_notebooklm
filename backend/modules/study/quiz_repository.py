"""Queries for what a user has answered in a quiz."""

from uuid import UUID

from sqlalchemy import select, update

from backend.core.db import SessionDep
from backend.modules.study.models import QuizAttempt


class QuizAttemptRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add(self, artifact_id: UUID, questions: list[int]) -> QuizAttempt:
        attempt = QuizAttempt(artifact_id=artifact_id, questions=questions, answers={})
        self.session.add(attempt)
        await self.session.flush()
        return attempt

    async def get(self, attempt_id: UUID, artifact_id: UUID) -> QuizAttempt | None:
        return await self.session.scalar(
            select(QuizAttempt).where(
                QuizAttempt.id == attempt_id, QuizAttempt.artifact_id == artifact_id
            )
        )

    async def get_latest(self, artifact_id: UUID) -> QuizAttempt | None:
        return await self.session.scalar(
            select(QuizAttempt)
            .where(QuizAttempt.artifact_id == artifact_id)
            .order_by(QuizAttempt.created_at.desc())
            .limit(1)
        )

    async def answer(self, attempt_id: UUID, question: int, choice: int) -> int:
        """Store the choice, unless there is one already. Return the one that counts.

        One statement does both, so two requests at the same time cannot overwrite each other.
        """
        key = str(question)
        await self.session.execute(
            update(QuizAttempt)
            .where(QuizAttempt.id == attempt_id, ~QuizAttempt.answers.has_key(key))
            .values(answers=QuizAttempt.answers.concat({key: choice}))
            .execution_options(synchronize_session=False)
        )
        return await self.session.scalar(
            select(QuizAttempt.answers[key].as_integer()).where(QuizAttempt.id == attempt_id)
        )
