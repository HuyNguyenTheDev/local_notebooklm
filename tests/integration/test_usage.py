import asyncio
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, update

from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra import openrouter, usage
from backend.modules.chat.service import stream_answer
from backend.modules.usage.models import UsageEvent
from tests.integration.conftest import ask, create_workspace, upload


def report(client, **query):
    response = client.get("/usage", params=query)
    assert response.status_code == 200
    return response.json()


def runs(client):
    return [
        (run["feature"], run["title"], run["status"], run["input_tokens"], run["output_tokens"])
        for run in client.get("/usage/runs").json()
    ]


async def make_older(time):
    async with open_session() as session, session.begin():
        await session.execute(update(UsageEvent).values(created_at=UsageEvent.created_at - time))


def status_of_a_question(client, workspace):
    return client.post(f"{workspace}/chat", json={"question": "Hello"}).status_code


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

    app_client.portal.call(make_older, timedelta(days=7))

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


@pytest.fixture
def budget(app_client, monkeypatch):
    """Every user may spend as much as one question costs in these tests."""
    monkeypatch.setattr(get_settings(), "daily_budget_usd", 0.001)


def test_there_is_no_limit_by_default(client, workspace, llm_calls):
    assert type(get_settings()).model_fields["daily_budget_usd"].default == 0
    assert [status_of_a_question(client, workspace) for _ in range(3)] == [200] * 3
    assert report(client)["budget"] is None


def test_the_model_is_not_called_when_the_budget_is_used_up(client, workspace, llm_calls, budget):
    session_id = ask(client, workspace, "Hello")[0]["session_id"]
    assert report(client)["budget"] == {"limit_usd": 0.001, "spent_usd": 0.001}
    llm_calls.clear()

    for question in ({"question": "More"}, {"question": "More", "session_id": session_id}):
        assert client.post(f"{workspace}/chat", json=question).status_code == 429

    assert llm_calls == []
    assert len(client.get(f"{workspace}/chat/sessions").json()) == 1
    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    assert [message["content"] for message in messages] == ["Hello", "fake answer"]


def test_every_user_has_their_own_budget(client, other_client, workspace, llm_calls, budget):
    other_workspace = create_workspace(other_client)

    assert status_of_a_question(client, workspace) == 200
    assert status_of_a_question(client, workspace) == 429
    assert status_of_a_question(other_client, other_workspace) == 200


def test_the_budget_covers_all_workspaces_even_deleted_ones(client, workspace, llm_calls, budget):
    ask(client, workspace, "Hello")
    client.delete(workspace)

    assert status_of_a_question(client, create_workspace(client)) == 429


def test_what_was_spent_a_day_ago_is_free_again(client, workspace, llm_calls, budget, run):
    ask(client, workspace, "Hello")
    run(make_older, timedelta(hours=23))
    assert status_of_a_question(client, workspace) == 429

    run(make_older, timedelta(hours=2))

    assert status_of_a_question(client, workspace) == 200


@pytest.mark.parametrize("how", ["cancel", "close"])
def test_an_answer_is_counted_when_the_user_leaves(client, workspace, run, monkeypatch, how):
    stopped = []

    async def stream(_path, _payload):
        try:
            yield {"id": "gen-1", "choices": [{"delta": {"content": "Half an"}}]}
            await asyncio.Event().wait()  # The rest never comes
        finally:
            stopped.append(True)

    async def get_generation(generation_id):
        assert generation_id == "gen-1" and stopped
        return {"native_tokens_prompt": 300, "native_tokens_completion": 7, "total_cost": 0.004}

    monkeypatch.setattr(openrouter, "stream", stream)
    monkeypatch.setattr(openrouter, "get_generation", get_generation)
    monkeypatch.setattr(usage, "_LOOKUP_DELAYS", (0,))

    async def leave():
        events = stream_answer(
            uuid4(), UUID(workspace.split("/")[-1]), uuid4(), "Hello", [], "hybrid", None
        )
        started = asyncio.Event()

        async def read():
            async for event in events:
                if event["type"] == "token":
                    started.set()
                    if how == "close":
                        return

        reading = asyncio.create_task(read())
        await started.wait()
        if how == "cancel":
            reading.cancel()
        await asyncio.wait([reading])
        await events.aclose()
        for _ in range(100):  # The cost is saved in the background
            await asyncio.sleep(0.02)
            async with open_session() as session:
                statement = select(UsageEvent).where(
                    UsageEvent.workspace_id == UUID(workspace.split("/")[-1])
                )
                if saved := (await session.scalars(statement)).all():
                    return saved
        return []

    [event] = run(leave)

    assert (event.status, event.input_tokens, event.output_tokens) == ("failed", 300, 7)
    assert float(event.cost_usd) == 0.004
