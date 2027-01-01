import json
from uuid import uuid4

import pytest

from backend.ai.agents import chat
from backend.ai.agents.chat import Answer, Searching, Token
from backend.ai.rag.retrieval import RetrievedChunk
from backend.infra.llm import LLMUnavailable

CATS = RetrievedChunk(uuid4(), "Cats sleep.", "cats.pdf", 0, 3, 4)
DOGS = RetrievedChunk(uuid4(), "Dogs bark.", "dogs.md", 2, None, None)


def call(query="q", name="search_documents", arguments=None):
    arguments = arguments or json.dumps({"query": query, "keywords": "k"})
    return {"id": f"call-{query}", "function": {"name": name, "arguments": arguments}}


@pytest.fixture
def run(monkeypatch):
    """Run the agent with scripted model turns: a string is text, a list is tool calls."""

    async def run(turns, results=(), history=()):
        turns, results = iter(turns), iter(results)
        requests, searches = [], []

        async def stream_message(messages, _tools, *, allow_tools):
            requests.append((list(messages), allow_tools))
            turn = next(turns)
            if isinstance(turn, str):
                yield turn
                yield {"role": "assistant", "content": turn}
            else:
                yield {"role": "assistant", "content": None, "tool_calls": turn}

        async def search(query, keywords):
            searches.append((query, keywords))
            return next(results)

        monkeypatch.setattr(chat, "stream_message", stream_message)
        steps = [step async for step in chat.run_chat_agent("Q?", list(history), search)]
        return steps, requests, searches

    return run


async def test_the_model_can_answer_without_searching(run):
    steps, _, searches = await run(["Hello!"])

    assert steps == [Token("Hello!"), Answer("Hello!", [])]
    assert searches == []


async def test_without_a_search_the_model_gets_no_tool(monkeypatch):
    requests = []

    async def stream_message(messages, tools, *, allow_tools):
        requests.append((messages[0]["content"], tools, allow_tools))
        yield {"role": "assistant", "content": "A database."}

    monkeypatch.setattr(chat, "stream_message", stream_message)
    steps = [step async for step in chat.run_chat_agent("What is Postgres?", [], None)]

    assert steps == [Answer("A database.", [])]
    assert requests == [(chat.GENERAL_PROMPT, [], False)]


async def test_search_results_are_given_to_the_model(run):
    steps, requests, searches = await run([[call("cats?")], "They sleep."], [[CATS]])

    assert steps == [Searching("cats?"), Token("They sleep."), Answer("They sleep.", [CATS])]
    assert searches == [("cats?", "k")]
    tool_message = requests[1][0][-1]
    assert tool_message["tool_call_id"] == "call-cats?"
    assert tool_message["content"] == "[c1] (cats.pdf, pages 3-4): Cats sleep."


async def test_chunks_from_several_searches_are_numbered_once(run):
    steps, requests, _ = await run([[call("a"), call("b")], "ok"], [[CATS], [CATS, DOGS]])

    assert steps[-1].chunks == [CATS, DOGS]
    assert [m["content"] for m in requests[1][0][-2:]] == [
        "[c1] (cats.pdf, pages 3-4): Cats sleep.",
        "[c2] (dogs.md): Dogs bark.",
    ]


async def test_citations_without_a_source_are_removed(run):
    steps, _, _ = await run([[call()], "They sleep [c1][c2]."], [[CATS]])

    assert steps[-1] == Answer("They sleep [c1].", [CATS])


async def test_old_citations_are_hidden_from_the_model(run):
    history = [
        {"role": "user", "content": "What is [c1]?"},
        {"role": "assistant", "content": "Dogs bark [c1]."},
    ]

    _, requests, _ = await run(["Hi."], history=history)

    contents = [message["content"] for message in requests[0][0][1:]]
    assert contents == ["What is [c1]?", "Dogs bark.", "Q?"]


async def test_searching_stops_at_the_limit(run):
    turns = [[call(str(n)) for n in range(3)], [call(str(n)) for n in range(3, 6)], "Done."]

    steps, requests, searches = await run(turns, [[]] * 6)

    assert len(searches) == 4
    assert [allow_tools for _, allow_tools in requests] == [True, True, False]
    assert steps[-1] == Answer("Done.", [])


@pytest.mark.parametrize(
    "bad",
    [
        call(name="delete_everything"),
        call(arguments='{"query": "cut o'),
        call(arguments='{"query": "no keywords"}'),
        call(arguments='["list"]'),
        call(arguments='{"query": 1, "keywords": "k"}'),
    ],
)
async def test_a_bad_tool_call_is_reported_back_to_the_model(run, bad):
    steps, requests, searches = await run([[bad], "Sorry."])

    assert searches == []
    assert requests[1][0][-1]["content"].startswith("Error:")
    assert steps[-1] == Answer("Sorry.", [])


async def test_an_empty_answer_is_a_failure(run):
    with pytest.raises(LLMUnavailable):
        await run([""])


def test_history_is_trimmed_and_starts_with_the_user():
    roles = ["user", "assistant"] * 5
    history = [{"role": role, "content": str(i)} for i, role in enumerate(roles)]
    history.append({"role": "user", "content": "unanswered"})

    messages = chat.build_messages("Q?", history)

    assert messages[0]["role"] == "system"
    assert [m["content"] for m in messages[1:]] == [*"23456789", "unanswered", "Q?"]
