from datetime import timedelta

import pytest
from sqlalchemy import update

from backend.core.db import open_session
from backend.modules.usage.models import UsageEvent
from tests.integration.conftest import ask, upload


def report(client, **query):
    response = client.get("/usage", params=query)
    assert response.status_code == 200
    return response.json()


def runs(client):
    return [
        (run["feature"], run["title"], run["status"], run["input_tokens"], run["output_tokens"])
        for run in client.get("/usage/runs").json()
    ]


def test_questions_and_documents_are_counted(client, workspace, llm_calls):
    upload(client, workspace, ("a.txt", "Cats sleep."))
    ask(client, workspace, "Cats?")

    # The model is called twice: once to choose the search, once to answer.
    assert runs(client) == [
        ("chat", "Cats?", "completed", 200, 40),
        ("ingest", "a.txt", "completed", 10, 0),
    ]
    data = report(client)
    totals = data["totals"]
    assert (totals["input_tokens"], totals["output_tokens"]) == (220, 40)
    assert totals["cost_usd"] == pytest.approx(0.0020002)
    assert (totals["runs"], totals["failed_runs"], totals["workspaces"]) == (2, 0, 1)
    assert {item["feature"]: item["tokens"] for item in data["by_model"]} == {
        "chat": 240,
        "search": 10,
        "ingest": 10,
    }
    assert len(data["daily"]) == 30
    assert data["daily"][-1]["input_tokens"] == 220


def test_failures_are_counted(client, workspace, llm_calls, embedding_is_down):
    upload(client, workspace, ("a.txt", "Cats sleep."))
    ask(client, workspace, "Cats?", search_mode="vector")

    # The first model call was already paid for when the search failed.
    assert runs(client) == [
        ("chat", "Cats?", "failed", 100, 20),
        ("ingest", "a.txt", "failed", 0, 0),
    ]
    assert report(client)["totals"]["failed_runs"] == 2


def test_users_see_only_their_own_usage(client, other_client, workspace, llm_calls):
    ask(client, workspace, "Hello")

    assert report(client)["totals"]["runs"] == 1
    assert report(other_client)["totals"]["runs"] == 0
    assert runs(other_client) == []


def test_usage_remains_after_the_workspace_is_deleted(client, workspace, llm_calls):
    ask(client, workspace, "Hello")
    client.delete(workspace)

    assert runs(client) == [("chat", None, "completed", 100, 20)]


def test_older_usage_belongs_to_the_previous_period(client, app_client, workspace, llm_calls):
    ask(client, workspace, "Hello")

    async def make_older():
        async with open_session() as session, session.begin():
            await session.execute(
                update(UsageEvent).values(created_at=UsageEvent.created_at - timedelta(days=7))
            )

    app_client.portal.call(make_older)

    week = report(client, days=7)
    assert (week["totals"]["runs"], week["previous"]["runs"]) == (0, 1)
    assert report(client, days=8)["daily"][0]["input_tokens"] == 100


def test_a_problem_with_the_statistics_does_not_break_the_answer(
    client, workspace, llm_calls, monkeypatch
):
    def fail():
        raise RuntimeError("database is down")

    monkeypatch.setattr("backend.modules.usage.service.open_session", fail)

    assert ask(client, workspace, "Hello")[-1] == {"type": "done"}


@pytest.mark.parametrize("query", [{"days": 0}, {"days": 91}, {"utc_offset": 900}])
def test_impossible_periods_are_rejected(client, query):
    assert client.get("/usage", params=query).status_code == 422
