import asyncio
import json
from dataclasses import replace
from datetime import date
from typing import get_args
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from backend.ai.agents import chat
from backend.ai.agents.chat import (
    Answer,
    CheckingStudies,
    Creating,
    Listing,
    Reading,
    Recalling,
    Searching,
    StepResult,
    Thinking,
    Token,
)
from backend.ai.agents.study import Study, StudyRefused, describe_earlier_study
from backend.ai.agents.tools import DIFFICULTIES, QUESTION_COUNTS, STUDY_KINDS
from backend.ai.rag.library import LibraryDocument
from backend.ai.rag.retrieval import RetrievedChunk
from backend.ai.workflows.quiz import QuizInput
from backend.infra.llm import LLMUnavailable, Thought
from backend.modules.study.skills import SKILLS

CATS = RetrievedChunk(uuid4(), "Cats sleep.", "cats.pdf", 0, 3, 4)
DOGS = RetrievedChunk(uuid4(), "Dogs bark.", "dogs.md", 2, None, None)


def call(query="q", name="search_documents", arguments=None):
    arguments = arguments or json.dumps({"query": query, "keywords": "k"})
    return {"id": f"call-{query}", "function": {"name": name, "arguments": arguments}}


def read(document=1, start=1):
    return call(name="read_document", arguments=json.dumps({"document": document, "start": start}))


def create(*documents, kind="mindmap", language="vi", **more):
    arguments = {"kind": kind, "documents": documents, "language": language} | more
    return call(name="create_study", arguments=json.dumps(arguments))


class FakeLibrary:
    def __init__(self, results, documents):
        self.results, self.documents = iter(results), documents
        self.ids = [uuid4() for _ in documents]
        self.searches, self.readings = [], []

    async def search(self, query, keywords):
        self.searches.append((query, keywords))
        return next(self.results)

    async def list_documents(self):
        return [
            LibraryDocument(id, name, len(chunks))
            for id, (name, chunks) in zip(self.ids, self.documents, strict=True)
        ]

    async def load(self, passage_ids):
        chunks = [chunk for _, chunks in self.documents for chunk in chunks]
        return [chunk for chunk in chunks if chunk.id in passage_ids]

    async def read(self, document, start):
        """Two passages fit in one reading."""
        self.readings.append((document.filename, start))
        return dict(self.documents)[document.filename][start - 1 : start + 1]


@pytest.fixture
def run(monkeypatch):
    """Run the agent with scripted model turns: a string is text, a list is tool calls."""

    async def run(turns, results=(), history=(), documents=(), studies=None):
        turns, requests = iter(turns), []
        library = FakeLibrary(results, documents)

        async def stream_message(messages, _tools, *, allow_tools):
            requests.append((list(messages), allow_tools))
            turn = next(turns)
            if isinstance(turn, str):
                yield turn
                yield {"role": "assistant", "content": turn}
            else:
                yield {"role": "assistant", "content": None, "tool_calls": turn}

        monkeypatch.setattr(chat, "stream_message", stream_message)
        agent = chat.run_chat_agent("Q?", list(history), library, studies=studies)
        return [step async for step in agent], requests, library

    return run


async def test_the_model_can_answer_without_searching(run):
    steps, _, library = await run(["Hello!"])

    assert steps == [Token("Hello!"), Answer("Hello!", [])]
    assert library.searches == []


async def test_without_a_library_the_model_gets_no_tools(monkeypatch):
    requests = []

    async def stream_message(messages, tools, *, allow_tools):
        requests.append((messages[0]["content"], tools, allow_tools))
        yield {"role": "assistant", "content": "A database."}

    monkeypatch.setattr(chat, "stream_message", stream_message)
    steps = [step async for step in chat.run_chat_agent("What is Postgres?", [], None)]

    assert steps == [Answer("A database.", [])]
    assert requests == [(chat.GENERAL_PROMPT, [], False)]


async def test_search_results_are_given_to_the_model(run):
    steps, requests, library = await run([[call("cats?")], "They sleep."], [[CATS]])

    assert steps == [
        Searching("cats?"),
        StepResult(1, ["cats.pdf"]),
        Token("They sleep."),
        Answer("They sleep.", [CATS]),
    ]
    assert library.searches == [("cats?", "k")]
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


async def test_suggested_questions_are_separate_from_the_answer(run):
    text = "They sleep [c1].\n\n<next_questions>\nWhy do they sleep?\n</next_questions>"

    steps, _, _ = await run([[call()], text], [[CATS]])

    assert steps[-2:] == [
        Token("They sleep [c1].\n\n"),
        Answer("They sleep [c1].", [CATS], ["Why do they sleep?"]),
    ]


async def test_suggestions_alone_are_not_an_answer(run):
    with pytest.raises(LLMUnavailable):
        await run(["<next_questions>\nWhy?\n</next_questions>"])


async def test_old_citations_are_hidden_from_the_model(run):
    history = [
        {"role": "user", "content": "What is [c1]?"},
        {"role": "assistant", "content": "Dogs bark [c1]."},
    ]

    _, requests, _ = await run(["Hi."], history=history)

    contents = [message["content"] for message in requests[0][0][1:]]
    assert contents == ["What is [c1]?", "Dogs bark.", "Q?"]


async def test_a_document_is_read_in_parts_and_can_be_cited(run):
    birds = RetrievedChunk(uuid4(), "Birds sing.", "zoo.pdf", 2, 5, 5)
    listing = call(name="list_documents", arguments="")
    turns = [[listing], [read(2)], [read(2, start=3)], "All of them [c1][c3]."]

    steps, requests, _ = await run(
        turns, documents=[("a.md", []), ("zoo.pdf", [CATS, DOGS, birds])]
    )

    assert steps[:6] == [
        Listing(),
        StepResult(2),
        Reading("zoo.pdf"),
        StepResult(2, start=1, total=3),
        Reading("zoo.pdf"),
        StepResult(1, start=3, total=3),
    ]
    assert steps[-1] == Answer("All of them [c1][c3].", [CATS, DOGS, birds])
    assert [messages[-1]["content"] for messages, _ in requests[1:]] == [
        "1. a.md (0 passages)\n2. zoo.pdf (3 passages)",
        "Passages 1 to 2 of 3 from zoo.pdf. To continue, call read_document with start 3.\n"
        "[c1] (pages 3-4): Cats sleep.\n[c2]: Dogs bark.",
        "Passages 3 to 3 of 3 from zoo.pdf. This is the end of the document.\n"
        "[c3] (page 5): Birds sing.",
    ]


async def test_a_workspace_chosen_by_the_model_is_ignored(run):
    extra = {"workspace_id": str(uuid4()), "document_id": str(uuid4())}
    search = {"query": "q", "keywords": "k", **extra}
    reading = {"document": 1, "start": 1, **extra}
    turns = [
        [
            call(arguments=json.dumps(search)),
            call(name="read_document", arguments=json.dumps(reading)),
        ],
        "ok",
    ]

    _, _, library = await run(turns, [[]], documents=[("cats.pdf", [CATS])])

    assert library.searches == [("q", "k")]
    assert library.readings == [("cats.pdf", 1)]


async def test_reading_stops_at_the_limit_and_the_model_knows_what_is_missing(run):
    chunks = [RetrievedChunk(uuid4(), str(n), "long.md", n, None, None) for n in range(9)]
    turns = [[read(start=1)], [read(start=3)], [read(start=5)], "Half of it."]

    _, requests, library = await run(turns, documents=[("long.md", chunks)])

    assert library.readings == [("long.md", 1), ("long.md", 3)]
    second, third = (messages[-1]["content"] for messages, _ in requests[2:])
    assert second.startswith("Passages 3 to 4 of 9 from long.md. The rest cannot be read")
    assert third.startswith("Error: no reads left")


@pytest.mark.parametrize(
    "bad, error",
    [
        (read(document=0), "Error: there is no document 0."),
        (read(document=2), "Error: there is no document 2."),
        (read(start=7), "Error: there is no passage 7. cats.pdf has passages 1 to 1."),
    ],
)
async def test_the_model_cannot_read_what_is_not_there(run, bad, error):
    steps, requests, _ = await run([[bad], "Sorry."], documents=[("cats.pdf", [CATS])])

    assert requests[1][0][-1]["content"].startswith(error)
    assert steps[-1] == Answer("Sorry.", [])


async def test_working_stops_at_the_limit(run):
    turns = [[call(str(n)) for n in range(4)], [call(str(n)) for n in range(4, 8)], "Done."]

    steps, requests, library = await run(turns, [[]] * 8)

    assert len(library.searches) == 6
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
        call(name="read_document", arguments='{"document": "1", "start": 1}'),
        call(name="read_document", arguments='{"document": true, "start": 1}'),
        call(name="read_document", arguments='{"document": 1}'),
    ],
)
async def test_a_bad_tool_call_is_reported_back_to_the_model(run, bad):
    steps, requests, library = await run([[bad], "Sorry."], documents=[("cats.pdf", [CATS])])

    assert library.searches == library.readings == []
    assert requests[1][0][-1]["content"].startswith("Error:")
    assert steps[-1] == Answer("Sorry.", [])


async def test_thoughts_are_passed_on_before_what_they_lead_to(monkeypatch):
    turns = iter(
        [
            [
                Thought("I need "),
                Thought("the list.\n\n"),
                "Let me look.",
                {
                    "role": "assistant",
                    "content": "Let me look.",
                    "tool_calls": [call(name="list_documents", arguments="{}")],
                },
            ],
            [Thought("Nothing there."), "No files.", {"role": "assistant", "content": "No files."}],
        ]
    )

    async def stream_message(_messages, _tools, *, allow_tools):
        for part in next(turns):
            yield part

    monkeypatch.setattr(chat, "stream_message", stream_message)
    library = FakeLibrary([], [])
    steps = [step async for step in chat.run_chat_agent("Q?", [], library)]

    assert steps == [
        Thinking("I need the list."),
        Token("Let me look."),
        Thinking("Let me look."),  # It turned out to be a preamble
        Listing(),
        StepResult(0),
        Thinking("Nothing there."),
        Token("No files."),
        Answer("No files.", []),
    ]


async def test_an_empty_answer_is_a_failure(run):
    with pytest.raises(LLMUnavailable):
        await run([""])


async def test_text_is_passed_on_at_once_and_leaving_stops_the_model(monkeypatch):
    stopped = asyncio.Event()

    async def stream_message(_messages, _tools, *, allow_tools):
        try:
            yield "First"
            await asyncio.Event().wait()  # The rest never comes
        finally:
            stopped.set()

    monkeypatch.setattr(chat, "stream_message", stream_message)
    steps = chat.run_chat_agent("Q?", [], None)

    assert await asyncio.wait_for(anext(steps), 5) == Token("First")
    await steps.aclose()
    await asyncio.wait_for(stopped.wait(), 5)


async def test_questions_at_the_same_time_do_not_mix(monkeypatch):
    async def stream_message(messages, _tools, *, allow_tools):
        await asyncio.sleep(0)
        text = f"About {messages[-1]['content']}"
        yield text
        yield {"role": "assistant", "content": text}

    monkeypatch.setattr(chat, "stream_message", stream_message)

    async def answer(question):
        return [step async for step in chat.run_chat_agent(question, [], None)]

    answers = await asyncio.gather(*(answer(str(number)) for number in range(20)))

    for number, steps in enumerate(answers):
        assert steps == [Token(f"About {number}"), Answer(f"About {number}", [])]


@pytest.fixture
def talk(monkeypatch):
    """Ask several questions in one session. Turns are written like in `run`."""
    checkpointer = InMemorySaver()

    async def ask(turns, results=(), documents=(("cats.pdf", [CATS]), ("dogs.md", [DOGS]))):
        turns, requests = iter(turns), []
        library = FakeLibrary(results, documents)

        async def stream_message(messages, _tools, *, allow_tools):
            requests.append(list(messages))
            turn = next(turns)
            is_text = isinstance(turn, str)
            yield {
                "role": "assistant",
                "content": turn if is_text else None,
                "tool_calls": [] if is_text else turn,
            }

        monkeypatch.setattr(chat, "stream_message", stream_message)
        agent = chat.run_chat_agent(
            "Q?", ask.history, library, checkpointer=checkpointer, session_id=ask.session_id
        )
        return [step async for step in agent], requests

    ask.session_id = uuid4()
    ask.history = []
    ask.checkpointer = checkpointer
    return ask


def recalled(requests):
    """The passages from earlier questions that the first request gives to the model."""
    return [m["content"] for m in requests[0] if m.get("tool_call_id") == "memory"]


CATS_RECALLED = "Passages 1 from cats.pdf:\n[c1] (pages 3-4): Cats sleep."


async def test_the_next_question_starts_with_the_passages_of_the_last_lookup(talk):
    await talk([[call()], "They sleep [c1]."], [[CATS]])

    steps, requests = await talk(["All day [c1]."])
    assert steps == [Recalling(), StepResult(1, ["cats.pdf"]), Answer("All day [c1].", [CATS])]
    assert recalled(requests) == [CATS_RECALLED]
    assert requests[0][-1]["content"] == f"{chat._MEMORY_NOTE}\n\nQ?"

    # It remembers them for longer than one question, but does not show them as sources.
    steps, requests = await talk(["You are welcome."])
    assert steps[-1] == Answer("You are welcome.", [])
    assert recalled(requests) == [CATS_RECALLED]


async def test_remembered_passages_stand_before_the_previous_answer(talk):
    await talk([[call()], "ok"], [[CATS]])
    talk.history = [
        {"role": "user", "content": "First?"},
        {"role": "assistant", "content": "One."},
        {"role": "user", "content": "Second?"},
        {"role": "assistant", "content": "Two."},
    ]

    _, requests = await talk(["ok"])

    roles = [message["role"] for message in requests[0]]
    assert roles == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]
    assert "Second?" in requests[0][4]["tool_calls"][0]["function"]["arguments"]


async def test_a_new_lookup_replaces_the_memory(talk):
    await talk([[call()], "ok"], [[CATS]])

    steps, _ = await talk([[call()], "They bark [c2]."], [[DOGS]])
    assert steps[-1] == Answer("They bark [c2].", [CATS, DOGS])

    _, requests = await talk(["ok"])
    assert recalled(requests) == ["Passages 3 from dogs.md:\n[c1]: Dogs bark."]


@pytest.mark.parametrize("results", [[], [CATS]])
async def test_a_lookup_that_finds_nothing_new_keeps_the_memory(talk, results):
    await talk([[call()], "ok"], [[CATS, DOGS]])

    await talk([[call()], "ok"], [results])

    _, requests = await talk(["ok"])
    assert "Cats sleep." in recalled(requests)[0] and "Dogs bark." in recalled(requests)[0]


async def test_all_lookups_of_a_question_are_remembered(talk):
    await talk([[call("a")], [call("b")], "ok"], [[CATS], [DOGS]])

    _, requests = await talk(["ok"])
    assert "Cats sleep." in recalled(requests)[0] and "Dogs bark." in recalled(requests)[0]


async def test_the_memory_makes_room_for_a_document_that_does_not_fit(talk, monkeypatch):
    await talk([[call()], "ok"], [[CATS]])
    monkeypatch.setattr(chat, "_MAX_PASSAGE_CHARS", 15)

    steps, requests = await talk([[read(2)], [read(1)], "Both [c2][c3]."])

    assert recalled(requests) == [CATS_RECALLED]
    assert recalled(requests[1:]) == ["Removed to make room. Look them up again if you need them."]
    # The passage is given again, because the model no longer has it.
    assert requests[2][-1]["content"].endswith("[c3] (pages 3-4): Cats sleep.")
    assert steps[-1].chunks == [CATS, DOGS, CATS]


async def test_sessions_do_not_share_a_memory(talk):
    await talk([[call()], "ok"], [[CATS]])
    talk.session_id = uuid4()

    _, requests = await talk(["ok"])

    assert recalled(requests) == []


async def test_a_deleted_document_is_forgotten(talk):
    await talk([[call()], "ok"], [[CATS, DOGS]])

    _, requests = await talk(["ok"], documents=[("dogs.md", [DOGS])])

    assert recalled(requests) == ["Passages 3 from dogs.md:\n[c1]: Dogs bark."]


async def test_the_checkpointer_gets_no_text(talk):
    await talk([[call()], "They sleep [c1]."], [[CATS]])

    saved = talk.checkpointer
    everything = repr([dict(saved.storage), dict(saved.blobs), dict(saved.writes)])
    assert str(CATS.id) in everything
    for text in ("sleep", "cats.pdf", "Q?", chat.SYSTEM_PROMPT[:20]):
        assert text not in everything


def test_history_is_trimmed_and_starts_with_the_user():
    roles = ["user", "assistant"] * 5
    history = [{"role": role, "content": str(i)} for i, role in enumerate(roles)]
    history.append({"role": "user", "content": "unanswered"})

    messages = chat.build_messages("Q?", history)

    assert messages[0]["role"] == "system"
    assert [m["content"] for m in messages[1:]] == [*"23456789", "unanswered", "Q?"]


NAMES = ["a.md", "b.md", "c.md", "d.md", "e.md"]
MINDMAP = Study(uuid4(), "mindmap", "Cats", "processing", ["a.md"], date(2027, 1, 2))


class FakeStudies:
    def __init__(self, study=MINDMAP, is_new=True, error=None):
        self.answer, self.error, self.created = (study, is_new), error, []

    async def create(self, *arguments):
        self.created.append(arguments)
        if self.error:
            raise self.error
        return self.answer

    async def list_recent(self):
        return [self.answer[0]], 12


@pytest.mark.parametrize(
    "numbers, chosen, shown",
    [([2], [1], "b.md"), ([3, 3, 1], [2, 0], "c.md, a.md"), ([], range(5), "a.md, b.md, c.md, +2")],
)
async def test_a_mind_map_is_started_for_the_chosen_documents(run, numbers, chosen, shown):
    studies, documents = FakeStudies(), [(name, [CATS]) for name in NAMES]

    steps, requests, library = await run(
        [[create(*numbers, language="en")], "Started."], documents=documents, studies=studies
    )

    assert studies.created == [
        ("mindmap", [library.ids[n] for n in chosen], {"language": "en"}, False)
    ]
    assert steps[:2] == [Creating(shown), StepResult(len(chosen), artifact_id=str(MINDMAP.id))]
    assert requests[1][0][-1]["content"].startswith("Started.")


@pytest.mark.parametrize(
    "more, count, difficulty",
    [
        ({}, 10, "medium"),
        ({"question_count": 20, "difficulty": "hard"}, 20, "hard"),
        ({"question_count": None, "difficulty": None}, 10, "medium"),
    ],
)
async def test_a_quiz_is_started_with_its_choices(run, more, count, difficulty):
    studies = FakeStudies()

    await run(
        [[create(1, kind="quiz", **more)], "Started."],
        documents=[("a.md", [CATS])],
        studies=studies,
    )

    options = {"language": "vi", "question_count": count, "difficulty": difficulty}
    assert [(kind, chosen) for kind, _, chosen, _ in studies.created] == [("quiz", options)]


def test_the_tool_offers_the_choices_of_the_skill():
    fields = QuizInput.model_fields
    assert get_args(fields["question_count"].annotation) == QUESTION_COUNTS
    assert get_args(fields["difficulty"].annotation) == DIFFICULTIES
    assert set(STUDY_KINDS) == set(SKILLS)


@pytest.mark.parametrize("is_new", [True, False])
async def test_each_question_can_create_only_one(run, is_new):
    """Also after it was refused as a duplicate, or the model could insist at once."""
    studies = FakeStudies(is_new=is_new)
    turns = [[create(1), create(1)], [create(1, make_another=True)], "Started."]

    _, requests, _ = await run(turns, documents=[("a.md", [CATS])], studies=studies)

    assert len(studies.created) == 1
    for messages, _ in requests[1:]:
        assert messages[-1]["content"] == "Error: only one can be created for each question."


@pytest.mark.parametrize(
    "status, expected", [("processing", "already on its way"), ("done", "Ask if they want another")]
)
async def test_the_model_learns_that_it_already_exists(run, status, expected):
    studies = FakeStudies(replace(MINDMAP, status=status), is_new=False)

    steps, requests, _ = await run(
        [[create(1)], "It is there."], documents=[("a.md", [CATS])], studies=studies
    )

    assert steps[1] == StepResult(1, artifact_id=str(MINDMAP.id), is_new=False)
    result = requests[1][0][-1]["content"]
    assert result.startswith("Nothing new was started") and expected in result


@pytest.mark.parametrize("value, expected", [(True, True), (False, False), ("yes", False)])
async def test_only_a_clear_yes_makes_another_one(run, value, expected):
    studies = FakeStudies()

    await run(
        [[create(1, make_another=value)], "ok"], documents=[("a.md", [CATS])], studies=studies
    )

    assert studies.created[0][-1] is expected


@pytest.mark.parametrize(
    "bad",
    [
        create(0),
        create(2),
        create(1, kind="poem"),
        create("1"),
        create(1, kind="quiz", question_count=7),
        create(1, kind="quiz", difficulty="extreme"),
    ],
)
async def test_a_wrong_request_creates_nothing(run, bad):
    studies = FakeStudies()

    steps, requests, _ = await run([[bad], "Sorry."], documents=[("a.md", [CATS])], studies=studies)

    assert studies.created == []
    assert not any(isinstance(step, Creating) for step in steps)
    assert requests[1][0][-1]["content"].startswith("Error: ")


async def test_the_model_learns_why_nothing_was_created(run):
    studies = FakeStudies(error=StudyRefused("no money left."))

    steps, requests, _ = await run(
        [[create(1)], "Sorry."], documents=[("a.md", [CATS])], studies=studies
    )

    assert steps[:2] == [Creating("a.md"), StepResult(1)]
    assert requests[1][0][-1]["content"] == "Error: no money left."


async def test_the_model_can_look_at_the_mind_maps(run):
    steps, requests, _ = await run([[call(name="list_studies")], "One."], studies=FakeStudies())

    assert steps[:2] == [CheckingStudies(), StepResult(12)]
    assert requests[1][0][-1]["content"] == (
        '1. "Cats" (mindmap of a.md, 2027-01-02): being created\n11 older ones are not listed.'
    )


async def test_without_documents_the_model_can_only_look_at_the_mind_maps(monkeypatch):
    offered, studies = [], FakeStudies()
    turns = iter([[create()], [call("cats?")], [call(name="list_studies")], None])

    async def stream_message(messages, tools, *, allow_tools):
        offered.append(([tool["function"]["name"] for tool in tools], allow_tools))
        calls = next(turns)
        yield {"role": "assistant", "content": "One."} | ({"tool_calls": calls} if calls else {})

    monkeypatch.setattr(chat, "stream_message", stream_message)
    steps = [step async for step in chat.run_chat_agent("Is it done?", [], None, studies=studies)]

    assert offered == [(["list_studies"], True)] * 4
    assert studies.created == []
    assert [step for step in steps if not isinstance(step, Thinking)][:2] == [
        CheckingStudies(),
        StepResult(12),
    ]


def test_the_history_says_what_was_created():
    done = replace(MINDMAP, status="done")
    history = [
        {"role": "user", "content": "Make a mind map", "study": None},
        {
            "role": "assistant",
            "content": "I have started.",
            "study": describe_earlier_study(done, "a.md", is_new=True),
        },
    ]

    _, question, request, result, answer, _ = chat.build_messages("Is it done?", history)

    assert question == {"role": "user", "content": "Make a mind map"}
    assert request["tool_calls"][0]["id"] == result["tool_call_id"]
    assert result["content"].startswith("You created this for the question above.")
    assert result["content"].endswith('"Cats" (mindmap of a.md, 2027-01-02): done')
    assert answer == {"role": "assistant", "content": "I have started."}


def test_a_quiz_is_described_with_its_choices():
    quiz = replace(MINDMAP, kind="quiz", status="done", details="10 questions, hard")

    text = describe_earlier_study(quiz, "a.md", is_new=True)

    assert text.endswith('"Cats" (quiz of a.md, 10 questions, hard, 2027-01-02): done')


def test_a_deleted_mind_map_is_known_to_be_gone():
    text = describe_earlier_study(None, "a.md, b.md", is_new=True)

    assert text.startswith("You created this for the question above.")
    assert text.endswith("of a.md, b.md: deleted by the user")


async def test_passages_and_mind_maps_of_earlier_questions_fit_together(talk):
    """Both are given as tool calls after the question that they belong to."""
    await talk([[call("cats?")], "They sleep."], [[CATS]])
    note = describe_earlier_study(MINDMAP, "a.md", is_new=True)
    talk.history = [
        {"role": "user", "content": "Map?"},
        {"role": "assistant", "content": "I have started.", "study": note},
    ]

    _, requests = await talk(["Yes."])

    messages = requests[0]
    assert [m["role"] for m in messages[1:]] == [
        "user",
        "assistant",
        "tool",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]
    assert messages[1]["content"] == "Map?"
    assert json.loads(messages[2]["tool_calls"][0]["function"]["arguments"])["query"] == "Map?"
    assert messages[5]["content"] == note
