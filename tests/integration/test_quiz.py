import re
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.ai.workflows.quiz import Question, Questions
from backend.infra.llm import LLMUnavailable
from backend.modules.study import run as job
from tests.integration.conftest import create_mindmap, create_quiz, create_workspace, upload

MODEL = "backend.ai.workflows.quiz.complete"


@pytest.fixture
def documents(client, workspace):
    return upload(client, workspace, ("cats.txt", "Cats sleep."), ("dogs.md", "Dogs bark."))


@pytest.fixture
def quiz(client, workspace, documents, quiz_calls):
    return create_quiz(client, workspace, question_count=5)


def write(*texts, **changes):
    fields = {"evidence": [1], "correct": "Right", "explanation": "Because."}
    fields |= {"wrong": ["Wrong 1", "Wrong 2", "Wrong 3"]} | changes
    return Questions(questions=[Question(question=text, **fields) for text in texts])


def start(client, quiz, questions=None):
    response = client.post(f"{quiz}/attempts", json={"questions": questions})
    assert response.status_code == 201
    return response.json()


def answer(client, quiz, attempt, question, choice):
    body = {"question": question, "choice": choice}
    return client.post(f"{quiz}/attempts/{attempt['id']}/answers", json=body)


# Creating


def test_a_quiz_of_two_documents(client, workspace, documents, quiz_calls):
    quiz = create_quiz(client, workspace, question_count=5, difficulty="hard", language="en")

    data = client.get(quiz).json()
    assert (data["status"], data["title"], data["progress"]) == ("done", "cats, dogs", None)
    content = data["content"]
    assert len(content["questions"]) == content["wanted_count"] == 5
    assert (content["read_count"], content["passage_count"]) == (2, 2)
    assert content["questions"][0]["question"] == "Question 1?"

    # Both documents are short, so they are read together.
    [text] = quiz_calls
    assert "Cats sleep." in text and "Dogs bark." in text
    assert "Write 5 questions. Difficulty: hard." in text
    assert text.endswith("Write everything in English.")
    [run] = [run for run in client.get("/usage/runs").json() if run["feature"] == "study"]
    assert (run["title"], run["status"]) == ("cats, dogs", "completed")
    [preview] = client.get(f"{workspace}/artifacts").json()
    assert (preview["kind"], preview["input"]["question_count"]) == ("quiz", 5)
    assert preview["input"]["difficulty"] == "hard"


def test_a_long_document_is_read_in_part(client, workspace, quiz_calls, monkeypatch):
    # The fake embedding API counts ten tokens in every passage.
    monkeypatch.setattr("backend.ai.workflows.sections._SECTION_TOKENS", 10)
    upload(client, workspace, ("long.txt", " ".join(f"word{n}" for n in range(9000))))

    content = client.get(create_quiz(client, workspace, question_count=5)).json()["content"]

    assert len(quiz_calls) == content["read_count"] == 3
    assert content["passage_count"] > 3
    counts = [int(re.search(r"Write (\d+)", text)[1]) for text in quiz_calls]
    assert sorted(counts) == [1, 2, 2]  # The sections are read at the same time


def test_bad_and_repeated_questions_are_replaced_once(client, workspace, documents, monkeypatch):
    requests = []

    async def complete(messages, _schema):
        requests.append(messages[1]["content"])
        if len(requests) == 1:
            good, bad = write("One?", "one", "Two?"), write("Three?", evidence=[9])
            return Questions(questions=good.questions + bad.questions)
        return write("Four?", "Two?", "Five?", "Too many?")

    monkeypatch.setattr(MODEL, complete)
    data = client.get(create_quiz(client, workspace, question_count=5)).json()

    assert len(requests) == 2  # Not a third time, although one is still missing
    assert "Write 3 questions." in requests[1]
    assert "- One?\n- Two?" in requests[1]
    questions = [item["question"] for item in data["content"]["questions"]]
    assert questions == ["One?", "Two?", "Four?", "Five?"]
    assert (data["status"], data["content"]["wanted_count"]) == ("done", 5)


@pytest.mark.parametrize("failing", [1, 2])
def test_a_failed_call_keeps_the_good_questions(client, workspace, documents, monkeypatch, failing):
    monkeypatch.setattr("backend.ai.workflows.sections._SECTION_TOKENS", 10)
    requests = []

    async def complete(_messages, _schema):
        requests.append(1)
        if len(requests) == failing:
            raise LLMUnavailable
        return write(*(f"Question {len(requests)}{letter}?" for letter in "ABCDE"))

    monkeypatch.setattr(MODEL, complete)
    data = client.get(create_quiz(client, workspace, question_count=5)).json()

    # One call for each document, and one that replaces the questions of the failed call.
    assert (data["status"], len(data["content"]["questions"]), len(requests)) == ("done", 5, 3)


def test_a_model_that_is_down_is_tried_again_later(client, workspace, documents, monkeypatch):
    async def complete(_messages, _schema):
        raise LLMUnavailable

    monkeypatch.setattr(MODEL, complete)
    quiz = create_quiz(client, workspace)

    assert client.get(quiz).json()["status"] == "pending"
    client.delete(quiz)  # Otherwise a later test that queues lost jobs again would run it


def test_documents_without_questions_fail_at_once(client, workspace, documents, monkeypatch):
    async def complete(_messages, _schema):
        return Questions(questions=[])

    monkeypatch.setattr(MODEL, complete)
    data = client.get(create_quiz(client, workspace)).json()

    assert (data["status"], data["error_code"]) == ("failed", "no_questions")


@pytest.mark.parametrize("input", [{"question_count": 15}, {"difficulty": "extreme"}])
def test_wrong_choices_are_refused(client, workspace, documents, input):
    body = {"kind": "quiz", "input": input}
    assert client.post(f"{workspace}/artifacts", json=body).status_code == 422


def test_progress_counts_questions(client, workspace, documents, quiz_calls, monkeypatch):
    original = job.ArtifactRepository.set_progress
    seen = []

    async def remember(self, artifact, progress):
        seen.append((progress["step"], progress["done"], progress["total"]))
        return await original(self, artifact, progress)

    monkeypatch.setattr(job.ArtifactRepository, "set_progress", remember)
    create_quiz(client, workspace, question_count=5)

    assert seen == [("writing", 0, 5), ("checking", 5, 5)]


# Taking it


def test_the_answers_stay_secret_until_the_user_has_chosen(client, quiz):
    data = client.get(quiz).json()
    assert data["sources"] == {}
    assert set(data["content"]["questions"][0]) == {"question", "options"}

    attempt = start(client, quiz)
    assert (attempt["questions"], attempt["answers"]) == ([0, 1, 2, 3, 4], {})

    right = data["content"]["questions"][1]["options"].index("Right 2")
    result = answer(client, quiz, attempt, 1, right).json()
    assert (result["choice"], result["correct"]) == (right, right)
    assert result["explanation"] == "Because of 2."
    [source] = result["sources"]
    assert (source["filename"], source["content"]) == ("dogs.md", "Dogs bark.")

    latest = client.get(f"{quiz}/attempts/latest").json()
    assert latest == {"id": attempt["id"], "questions": [0, 1, 2, 3, 4], "answers": {"1": result}}


def test_the_first_choice_counts(client, quiz):
    attempt = start(client, quiz)
    first = answer(client, quiz, attempt, 0, 3).json()

    assert answer(client, quiz, attempt, 0, 1).json() == first
    assert first["choice"] == 3


def test_answers_at_the_same_time_are_all_kept(client, quiz):
    attempt = start(client, quiz)
    clicks = [(question, choice) for question in range(5) for choice in (0, 1)]

    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(lambda click: answer(client, quiz, attempt, *click), clicks))

    answers = client.get(f"{quiz}/attempts/latest").json()["answers"]
    assert set(answers) == {"0", "1", "2", "3", "4"}
    for (question, _), result in zip(clicks, results, strict=True):
        assert result.json() == answers[str(question)]


def test_some_questions_can_be_repeated(client, quiz):
    assert client.get(f"{quiz}/attempts/latest").json() is None
    first = start(client, quiz)
    answer(client, quiz, first, 3, 0)

    again = start(client, quiz, [3, 1, 3])

    assert (again["questions"], again["answers"]) == ([1, 3], {})
    assert client.get(f"{quiz}/attempts/latest").json() == again
    assert answer(client, quiz, again, 0, 0).status_code == 422  # Not in this attempt


def test_unknown_questions_and_choices_are_refused(client, quiz):
    for questions in ([5], [-1], []):
        response = client.post(f"{quiz}/attempts", json={"questions": questions})
        assert response.status_code == 422
    attempt = start(client, quiz)
    for question, choice in ((5, 0), (-1, 0), (0, 4), (0, -1)):
        assert answer(client, quiz, attempt, question, choice).status_code == 422


def test_an_attempt_belongs_to_one_quiz(client, workspace, quiz):
    attempt = start(client, quiz)
    other = create_quiz(client, workspace, question_count=5)

    assert answer(client, other, attempt, 0, 0).status_code == 404


def test_only_a_finished_quiz_can_be_taken(
    client, documents, workspace, mindmap_calls, monkeypatch
):
    mindmap = create_mindmap(client, workspace)
    assert client.post(f"{mindmap}/attempts", json={}).status_code == 404

    async def lose(_artifact_id):
        pass

    monkeypatch.setattr("backend.modules.study.tasks.enqueue_run", lose)
    waiting = create_quiz(client, workspace)
    assert client.post(f"{waiting}/attempts", json={}).status_code == 409
    client.delete(waiting)  # Otherwise a later test that queues lost jobs again would run it


def test_a_source_disappears_with_its_document(client, workspace, quiz, documents):
    attempt = start(client, quiz)
    client.delete(f"{workspace}/documents/{documents[0]['id']}")

    assert answer(client, quiz, attempt, 0, 0).json()["sources"] == []
    assert len(answer(client, quiz, attempt, 1, 0).json()["sources"]) == 1


def test_attempts_are_deleted_with_the_quiz(client, quiz):
    start(client, quiz)

    assert client.delete(quiz).status_code == 204
    assert client.get(f"{quiz}/attempts/latest").status_code == 404


def test_a_quiz_cannot_be_reached_through_another_workspace(client, workspace, quiz):
    other = quiz.replace(workspace, create_workspace(client))

    assert client.post(f"{other}/attempts", json={}).status_code == 404
