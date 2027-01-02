import json
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, update

from backend.ai.workflows.mindmap import Branch, Idea, Ideas, Tree
from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra.llm import LLMUnavailable
from backend.infra.usage import record
from backend.modules.study import run as job
from backend.modules.study import tasks
from backend.modules.study.models import Artifact
from backend.modules.usage.schemas import Budget
from tests.integration.conftest import ask, create_mindmap, create_workspace, upload

MODEL = "backend.ai.workflows.mindmap.complete"


def status(client, mindmap):
    data = client.get(mindmap).json()
    return data["status"], data["error_code"]


def study_runs(client):
    runs = client.get("/usage/runs").json()
    return [(run["title"], run["status"]) for run in runs if run["feature"] == "study"]


@pytest.fixture
def documents(client, workspace):
    return upload(client, workspace, ("cats.txt", "Cats sleep."), ("dogs.md", "Dogs bark."))


@pytest.fixture
def time_passes(run):
    """Pretend that every artifact has been in its current state for a while."""

    async def change(delta):
        async with open_session() as session, session.begin():
            await session.execute(
                update(Artifact).values(next_check_at=Artifact.next_check_at - delta)
            )

    return lambda **delta: run(change, timedelta(**delta))


@pytest.fixture
def queue_is_down(monkeypatch):
    with monkeypatch.context() as patch:

        async def lose(_artifact_id):
            pass

        patch.setattr(tasks, "enqueue_run", lose)
        yield patch


@pytest.fixture
def model_is_down(monkeypatch):
    with monkeypatch.context() as patch:

        async def fail(_messages, _schema):
            raise LLMUnavailable

        patch.setattr(MODEL, fail)
        yield patch


def test_a_mind_map_of_two_documents(client, workspace, documents, mindmap_calls):
    mindmap = create_mindmap(client, workspace, language="en")

    data = client.get(mindmap).json()
    assert (data["status"], data["title"], data["progress"]) == ("done", "Animals", None)
    content = data["content"]
    assert (content["passage_count"], content["idea_count"], content["repeated_count"]) == (2, 2, 0)
    [branch] = content["branches"]
    assert [idea["title"] for idea in branch["children"]] == ["Idea 1", "Idea 2"]
    sources = [data["sources"][idea["passage_ids"][0]] for idea in branch["children"]]
    assert [(source["filename"], source["content"]) for source in sources] == [
        ("cats.txt", "Cats sleep."),
        ("dogs.md", "Dogs bark."),
    ]

    # Both documents are short, so they are read together.
    assert [schema for schema, _ in mindmap_calls] == ["Ideas", "Tree"]
    assert "Write all titles in English." in mindmap_calls[0][1]
    assert study_runs(client) == [("Animals", "completed")]
    [preview] = client.get(f"{workspace}/artifacts").json()
    assert (preview["id"], preview["kind"]) == (data["id"], "mindmap")


def test_long_documents_are_read_in_sections(client, workspace, mindmap_calls, monkeypatch):
    # The fake embedding API counts ten tokens in every passage.
    monkeypatch.setattr("backend.ai.workflows.sections._SECTION_TOKENS", 20)
    upload(client, workspace, *((f"{n}.txt", f"{n} " + "word " * 5000) for n in range(2)))

    mindmap = create_mindmap(client, workspace)

    ideas = [text for schema, text in mindmap_calls if schema == "Ideas"]
    assert len(ideas) > 1
    tree = mindmap_calls[-1][1]
    assert tree.index("from 0.txt") < tree.rindex("from 1.txt")  # In reading order
    assert status(client, mindmap) == ("done", None)


def test_only_the_chosen_documents_are_used(client, workspace, documents, mindmap_calls):
    create_mindmap(client, workspace, document_ids=[documents[1]["id"]])

    assert "Dogs bark." in mindmap_calls[0][1]
    assert "Cats" not in mindmap_calls[0][1]


def test_a_source_disappears_with_its_document(client, workspace, documents, mindmap_calls):
    mindmap = create_mindmap(client, workspace)
    client.delete(f"{workspace}/documents/{documents[0]['id']}")

    data = client.get(mindmap).json()
    assert len(data["content"]["branches"][0]["children"]) == 2
    assert [source["filename"] for source in data["sources"].values()] == ["dogs.md"]


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "poem"},
        {"kind": "mindmap", "input": {"language": "xx"}},
        {"kind": "mindmap", "input": {"document_ids": []}},
    ],
)
def test_wrong_choices_are_refused(client, workspace, documents, body):
    assert client.post(f"{workspace}/artifacts", json=body).status_code == 422


def test_without_a_document_nothing_is_created(client, workspace, documents):
    empty = create_workspace(client)
    for input in ({}, {"document_ids": [documents[0]["id"]]}):  # Of another workspace
        response = client.post(f"{empty}/artifacts", json={"kind": "mindmap", "input": input})
        assert response.status_code == 409
    assert client.get(f"{empty}/artifacts").json() == []


def test_a_user_without_budget_cannot_create(
    client, workspace, documents, mindmap_calls, monkeypatch
):
    mindmap = create_mindmap(client, workspace)
    monkeypatch.setattr(get_settings(), "daily_budget_usd", 0.001)
    mindmap_calls.clear()

    body = {"kind": "mindmap"}
    assert client.post(f"{workspace}/artifacts", json=body).status_code == 429
    assert client.post(f"{mindmap}/retry").status_code == 429
    assert mindmap_calls == []


def test_deleting_keeps_the_cost(client, workspace, documents, mindmap_calls):
    mindmap = create_mindmap(client, workspace)

    assert client.delete(mindmap).status_code == 204

    assert client.get(mindmap).status_code == 404
    assert study_runs(client) == [(None, "completed")]


# Mistakes of the model


def test_a_wrong_tree_is_arranged_again(client, workspace, documents, monkeypatch):
    sent = []

    async def complete(messages, schema):
        if schema is Ideas:
            # Passage 9 does not exist, so only the first idea has a source.
            good, bad = Idea(title="Good", evidence=[1, 9]), Idea(title="Bad", evidence=[9])
            return Ideas(ideas=[good, bad], skipped=[2])
        sent.append(messages.copy())
        numbers = [1, 1, 5] if len(sent) == 1 else [1]
        branches = [Branch(title="B", ideas=numbers, groups=[])]
        return Tree(title="T", branches=branches, repeated=[])

    monkeypatch.setattr(MODEL, complete)
    mindmap = create_mindmap(client, workspace)

    [branch] = client.get(mindmap).json()["content"]["branches"]
    assert [(idea["title"], len(idea["passage_ids"])) for idea in branch["children"]] == [
        ("Good", 1)
    ]
    assert len(sent) == 2
    assert "do not exist: [5]" in sent[1][-1]["content"]


def test_a_forgotten_idea_is_still_in_the_tree(client, workspace, documents, monkeypatch):
    async def complete(_messages, schema):
        if schema is Ideas:
            ideas = [Idea(title=f"Idea {n}", evidence=[1]) for n in (1, 2, 3)]
            return Ideas(ideas=ideas, skipped=[2])
        branches = [Branch(title="B", ideas=[1], groups=[])]
        return Tree(title="T", branches=branches, repeated=[3])  # Idea 2 is missing both times

    monkeypatch.setattr(MODEL, complete)
    content = client.get(create_mindmap(client, workspace, language="vi")).json()["content"]

    assert [
        (branch["title"], [idea["title"] for idea in branch["children"]])
        for branch in content["branches"]
    ] == [("B", ["Idea 1"]), ("Ý khác", ["Idea 2"])]
    assert (content["idea_count"], content["repeated_count"]) == (2, 1)


def test_ideas_cannot_all_be_repeated(client, workspace, documents, monkeypatch):
    async def complete(_messages, schema):
        if schema is Ideas:
            return Ideas(ideas=[Idea(title="Idea", evidence=[1])], skipped=[2])
        return Tree(title="", branches=[], repeated=[1])

    monkeypatch.setattr(MODEL, complete)
    data = client.get(create_mindmap(client, workspace, language="en")).json()

    assert data["title"] == "Other ideas"
    assert [idea["title"] for idea in data["content"]["branches"][0]["children"]] == ["Idea"]


def test_the_model_is_asked_once_more_about_forgotten_passages(
    client, workspace, documents, monkeypatch
):
    requests = []

    async def complete(messages, schema):
        if schema is Tree:
            return Tree(
                title="T", branches=[Branch(title="All", ideas=[1, 2], groups=[])], repeated=[]
            )
        requests.append(messages[-1]["content"])
        number = len(requests)  # The first answer forgets the second passage
        return Ideas(ideas=[Idea(title=f"Idea {number}", evidence=[number])], skipped=[])

    monkeypatch.setattr(MODEL, complete)
    data = client.get(create_mindmap(client, workspace)).json()

    assert len(requests) == 2
    assert requests[1].startswith("These passages are neither in an idea nor in skipped: [2].")
    assert [box["title"] for box in data["content"]["branches"][0]["children"]] == [
        "Idea 1",
        "Idea 2",
    ]


def test_documents_without_ideas_fail_at_once(client, workspace, documents, monkeypatch):
    async def complete(_messages, _schema):
        return Ideas(ideas=[], skipped=[1, 2])

    monkeypatch.setattr(MODEL, complete)

    assert status(client, create_mindmap(client, workspace)) == ("failed", "no_ideas")


# Failures and recovery


def test_a_failure_is_tried_again_and_then_given_up(
    client, workspace, run, documents, time_passes, model_is_down, mindmap_calls, monkeypatch
):
    async def fail(_messages, _schema):
        raise LLMUnavailable

    with monkeypatch.context() as patch:
        patch.setattr(MODEL, fail)
        mindmap = create_mindmap(client, workspace)
        run(tasks.requeue)
        assert status(client, mindmap) == ("pending", None)  # Too early to try again
        assert client.post(f"{mindmap}/retry").status_code == 409

        time_passes(minutes=2)
        run(tasks.requeue)
        assert status(client, mindmap) == ("failed", "processing_failed")

    assert client.post(f"{mindmap}/retry").status_code == 202
    assert status(client, mindmap) == ("done", None)


def test_a_lost_job_is_queued_again(
    client, workspace, run, documents, time_passes, queue_is_down, mindmap_calls
):
    mindmap = create_mindmap(client, workspace)
    assert status(client, mindmap) == ("pending", None)
    queue_is_down.undo()

    time_passes(minutes=11)
    run(tasks.requeue)

    assert status(client, mindmap) == ("done", None)


def test_a_duplicate_job_does_nothing(client, workspace, run, documents, mindmap_calls):
    mindmap = create_mindmap(client, workspace)
    mindmap_calls.clear()

    run(job.run_artifact, client.get(mindmap).json()["id"])
    run(job.run_artifact, uuid4())

    assert mindmap_calls == []


@pytest.mark.parametrize(
    "attempts, expected", [(1, ("done", None)), (2, ("failed", "processing_failed"))]
)
def test_a_worker_that_died_is_replaced(
    client, workspace, run, documents, time_passes, mindmap_calls, queue_is_down, attempts, expected
):
    mindmap = create_mindmap(client, workspace)
    queue_is_down.undo()

    async def die():
        async with open_session() as session, session.begin():
            await session.execute(
                update(Artifact)  # Only this one, so that those of other tests do not run again
                .where(Artifact.id == UUID(mindmap.rsplit("/", 1)[1]))
                .values(status="processing", attempts=attempts, next_check_at=func.now())
            )

    run(die)
    time_passes(minutes=1)
    run(tasks.requeue)

    assert status(client, mindmap) == expected


def test_deleting_while_processing_stops_the_model(
    client, workspace, documents, mindmap_calls, monkeypatch
):
    original = job.ArtifactRepository.set_progress
    steps = []

    async def delete_first(self, artifact, progress):
        steps.append(progress["step"])
        if progress["step"] == "arranging":
            async with open_session() as session, session.begin():
                await job.ArtifactRepository(session).delete(artifact)
        return await original(self, artifact, progress)

    monkeypatch.setattr(job.ArtifactRepository, "set_progress", delete_first)
    mindmap = create_mindmap(client, workspace)

    assert steps == ["reading", "arranging"]
    assert client.get(mindmap).status_code == 404
    assert study_runs(client) == [(None, "failed")]  # The first call was already paid for


def test_a_trace_has_no_text_of_the_documents(client, workspace, documents, mindmap_calls, traces):
    mindmap = create_mindmap(client, workspace)

    [trace] = [step for step in traces() if step.name == "create_mindmap"]
    assert trace.attributes["session.id"] == mindmap.rsplit("/", 1)[1]
    children = [step.name for step in traces() if step.parent and step.parent == trace.context]
    assert children == ["find_ideas", "arrange"]
    assert "Cats" not in str([dict(step.attributes) for step in traces()])


@pytest.fixture
def asks_for_mindmap(monkeypatch):
    """A model that starts a mind map of the first document, whatever the question is.

    Keeps the messages that it gets for each question, and what the tool tells it.
    """
    model = SimpleNamespace(
        arguments={"kind": "mindmap", "documents": [1], "language": "en"}, questions=[], results=[]
    )

    async def stream_message(messages, tools, *, allow_tools):
        record("chat", {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.001})
        if messages[-1]["role"] == "tool":
            model.results.append(messages[-1]["content"])
            yield {"role": "assistant", "content": "Started."}
            return
        model.questions.append(messages)
        function = {"name": "create_study", "arguments": json.dumps(model.arguments)}
        yield {"role": "assistant", "tool_calls": [{"id": "call", "function": function}]}

    monkeypatch.setattr("backend.ai.agents.chat.stream_message", stream_message)
    return model


def last_step(client, workspace, session_id):
    messages = client.get(f"{workspace}/chat/sessions/{session_id}/messages").json()
    return messages[-1]["steps"][-1]


def test_the_chat_can_create_a_mind_map(
    client, workspace, documents, mindmap_calls, asks_for_mindmap
):
    dogs = documents[1]["id"]  # The only one that is chosen in the chat, so it is number 1 there
    events = ask(client, workspace, "Make a mind map", document_ids=[dogs])

    [artifact] = client.get(f"{workspace}/artifacts").json()
    assert artifact["status"] == "done"
    step = last_step(client, workspace, events[0]["session_id"])
    assert (step["kind"], step["text"], step["count"]) == ("creating", "dogs.md", 1)
    assert step["artifact_id"] == artifact["id"]
    saved = client.get(f"{workspace}/artifacts/{artifact['id']}").json()["input"]
    assert saved == {"language": "en", "document_ids": [dogs]}
    # The chat pays for the question, and the mind map for itself.
    features = [run["feature"] for run in client.get("/usage/runs").json()]
    assert sorted(features) == ["chat", "ingest", "ingest", "study"]


def test_the_chat_cannot_create_when_the_budget_is_used_up_in_between(
    client, workspace, documents, mindmap_calls, asks_for_mindmap, monkeypatch
):
    async def no_money(*_args):
        return Budget(limit_usd=1, spent_usd=1)

    monkeypatch.setattr("backend.modules.chat.studies.load_budget", no_money)
    events = ask(client, workspace, "Make a mind map")

    assert client.get(f"{workspace}/artifacts").json() == []
    assert last_step(client, workspace, events[0]["session_id"])["artifact_id"] is None
    assert "budget" in asks_for_mindmap.results[0]


@pytest.fixture
def ask_for_dogs(client, workspace, documents, asks_for_mindmap):
    """Ask in one session. Returns the step of the mind map, and what the tool told the model."""
    session = {}

    def send(**arguments):
        asks_for_mindmap.arguments |= arguments
        body = {"document_ids": [documents[1]["id"]]} | session
        events = ask(client, workspace, "How is it going?", **body)
        session["session_id"] = events[0]["session_id"]
        return last_step(client, workspace, session["session_id"]), asks_for_mindmap.results[-1]

    return send


def count_mindmaps(client, workspace):
    return len(client.get(f"{workspace}/artifacts").json())


def test_the_chat_does_not_create_the_same_mind_map_twice(
    client, workspace, mindmap_calls, ask_for_dogs
):
    first, _ = ask_for_dogs()
    second, result = ask_for_dogs()

    assert count_mindmaps(client, workspace) == 1
    assert "already exists" in result
    assert (first["is_new"], second["is_new"]) == (True, False)
    assert first["artifact_id"] == second["artifact_id"]  # So the user can open it from there too

    assert ask_for_dogs(make_another=True)[0]["is_new"]
    assert ask_for_dogs(language="vi", make_another=False)[0]["is_new"]
    assert count_mindmaps(client, workspace) == 3


def test_the_chat_can_create_a_quiz(client, workspace, quiz_calls, ask_for_dogs, asks_for_mindmap):
    first, _ = ask_for_dogs(kind="quiz", question_count=5)

    [artifact] = client.get(f"{workspace}/artifacts").json()
    assert (artifact["kind"], artifact["status"]) == ("quiz", "done")
    assert (artifact["input"]["question_count"], artifact["input"]["difficulty"]) == (5, "medium")
    assert first["artifact_id"] == artifact["id"]

    second, result = ask_for_dogs()
    assert not second["is_new"] and "quiz of dogs.md, 5 questions, medium" in result
    # Neither the tool nor the history tells the answers.
    assert "Right" not in str(asks_for_mindmap.questions) + str(asks_for_mindmap.results)

    assert ask_for_dogs(difficulty="hard")[0]["is_new"]
    assert ask_for_dogs(question_count=10)[0]["is_new"]


def test_a_mind_map_from_the_study_tab_counts_too(
    client, workspace, documents, mindmap_calls, asks_for_mindmap
):
    body = {"kind": "mindmap", "input": {"language": "en"}}  # Of all documents
    artifact = client.post(f"{workspace}/artifacts", json=body).json()
    asks_for_mindmap.arguments["documents"] = []

    events = ask(client, workspace, "Make a mind map")

    step = last_step(client, workspace, events[0]["session_id"])
    assert (step["artifact_id"], step["is_new"]) == (artifact["id"], False)
    assert count_mindmaps(client, workspace) == 1


def test_the_chat_never_starts_a_second_one_while_the_first_is_waiting(
    client, workspace, queue_is_down, ask_for_dogs
):
    ask_for_dogs()
    step, result = ask_for_dogs(make_another=True)

    assert not step["is_new"] and "already on its way" in result
    assert count_mindmaps(client, workspace) == 1


def test_the_chat_starts_a_failed_mind_map_again(
    client, workspace, documents, mindmap_calls, ask_for_dogs, run
):
    first, _ = ask_for_dogs()

    async def fail():
        async with open_session() as session, session.begin():
            await session.execute(update(Artifact).values(status="failed"))

    run(fail)
    second, result = ask_for_dogs()

    assert result.startswith("Started.") and second["is_new"]
    assert first["artifact_id"] == second["artifact_id"]
    assert status(client, f"{workspace}/artifacts/{first['artifact_id']}")[0] == "done"


def test_the_model_knows_what_has_become_of_its_mind_map(
    client, workspace, mindmap_calls, ask_for_dogs, asks_for_mindmap
):
    step, _ = ask_for_dogs()
    ask_for_dogs()
    client.delete(f"{workspace}/artifacts/{step['artifact_id']}")
    ask_for_dogs()

    _, after_done, after_delete = asks_for_mindmap.questions
    notes = [
        [m["content"] for m in messages if m["role"] == "tool" and "above" in m["content"]]
        for messages in (after_done, after_delete)
    ]
    assert len(notes[0]) == 1 and len(notes[1]) == 2
    assert notes[0][0].startswith("You created this") and notes[0][0].endswith(": done")
    assert notes[1][0].endswith("of dogs.md: deleted by the user")
    assert notes[1][1].startswith("This already existed")
    assert count_mindmaps(client, workspace) == 1  # Nothing stands in the way of a new one
