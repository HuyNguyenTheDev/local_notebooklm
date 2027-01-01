"""Stop users who have spent their budget."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException

from backend.core.config import get_settings
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.schemas import Budget


async def get_budget(
    user: CurrentUser, usage: Annotated[UsageRepository, Depends()]
) -> Budget | None:
    """Return what the user may spend and has spent, or None if there is no limit."""
    limit = get_settings().daily_budget_usd
    if not limit:
        return None
    spent = await usage.cost_since(user.id, datetime.now(UTC) - timedelta(days=1))
    return Budget(limit_usd=limit, spent_usd=spent)


BudgetDep = Annotated[Budget | None, Depends(get_budget)]


async def check_budget(budget: BudgetDep) -> None:
    """Refuse the request before it costs anything.

    The cost of a question is known only when it is answered. So the last question, or several at
    the same time, can go a little over the limit.
    """
    if budget and budget.spent_usd >= budget.limit_usd:
        raise HTTPException(status_code=429, detail="The AI budget for 24 hours is used up")
