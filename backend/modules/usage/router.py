"""Token use and cost of the current user, over all workspaces."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Row

from backend.core.config import get_settings
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.usage.dependencies import BudgetDep
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.schemas import DailyUsage, UsageReport, UsageRun

router = APIRouter(prefix="/usage", tags=["usage"])

UsageRepositoryDep = Annotated[UsageRepository, Depends()]


@dataclass(frozen=True)
class Period:
    """The last `days` calendar days of the user, today included."""

    days: int
    utc_offset: timedelta
    start: datetime
    end: datetime


def get_period(
    days: Annotated[int, Query(ge=1, le=90)] = 30,
    utc_offset: Annotated[int, Query(ge=-840, le=840, description="Minutes east of UTC")] = 0,
) -> Period:
    offset = timedelta(minutes=utc_offset)
    now = datetime.now(UTC)
    first_day = (now + offset).date() - timedelta(days=days - 1)
    start = datetime.combine(first_day, time(), UTC) - offset
    return Period(days, offset, start, now)


PeriodDep = Annotated[Period, Depends(get_period)]


@router.get("", response_model=UsageReport)
async def get_usage(
    user: CurrentUser, usage: UsageRepositoryDep, period: PeriodDep, budget: BudgetDep
) -> dict:
    start, end = period.start, period.end
    daily = await usage.daily(user.id, start, end, period.utc_offset)
    first_day = (start + period.utc_offset).date()
    days = [first_day + timedelta(days=number) for number in range(period.days)]
    return {
        "chat_model": get_settings().chat_model,
        "budget": budget,
        "totals": await usage.totals(user.id, start, end),
        "previous": await usage.totals(user.id, start - timedelta(days=period.days), start),
        "daily": [
            DailyUsage(
                day=day,
                input_tokens=daily[day].input_tokens if day in daily else 0,
                output_tokens=daily[day].output_tokens if day in daily else 0,
            )
            for day in days
        ],
        "by_model": await usage.by_model(user.id, start, end),
    }


@router.get("/runs", response_model=list[UsageRun])
async def list_runs(
    user: CurrentUser,
    usage: UsageRepositoryDep,
    period: PeriodDep,
    limit: Annotated[int, Query(ge=1, le=1000)] = 10,
) -> Sequence[Row]:
    return await usage.list_runs(user.id, period.start, period.end, limit)
