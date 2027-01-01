"""Stop users who have spent their budget."""

from typing import Annotated

from fastapi import Depends, HTTPException

from backend.modules.auth.dependencies import CurrentUser
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.schemas import Budget
from backend.modules.usage.service import load_budget


async def get_budget(
    user: CurrentUser, usage: Annotated[UsageRepository, Depends()]
) -> Budget | None:
    return await load_budget(usage, user.id)


BudgetDep = Annotated[Budget | None, Depends(get_budget)]


async def check_budget(budget: BudgetDep) -> None:
    """Refuse the request before it costs anything.

    The cost of a question is known only when it is answered. So the last question, or several at
    the same time, can go a little over the limit.
    """
    if budget and budget.is_used_up:
        raise HTTPException(status_code=429, detail="The AI budget for 24 hours is used up")
