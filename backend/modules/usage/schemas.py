from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Totals(BaseModel):
    """Runs are answered questions, processed documents and created study material."""

    model_config = ConfigDict(from_attributes=True)

    input_tokens: int
    output_tokens: int
    cost_usd: float
    runs: int
    failed_runs: int
    workspaces: int
    chat_latency_ms: float | None


class DailyUsage(BaseModel):
    day: date
    input_tokens: int
    output_tokens: int


class ModelUsage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feature: str
    model: str
    tokens: int
    cost_usd: float


class Budget(BaseModel):
    """For the last 24 hours, whatever the period of the report is."""

    limit_usd: float
    spent_usd: float

    @property
    def is_used_up(self) -> bool:
        return self.spent_usd >= self.limit_usd


class UsageReport(BaseModel):
    chat_model: str
    budget: Budget | None  # Empty if there is no limit
    totals: Totals
    previous: Totals  # The same number of days just before
    daily: list[DailyUsage]
    by_model: list[ModelUsage]


class UsageRun(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    feature: str
    title: str | None  # Empty if it was deleted
    model: str
    status: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    created_at: datetime
