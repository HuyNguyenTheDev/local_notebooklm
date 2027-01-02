from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.ai.rag.retrieval import RetrievedChunk
from backend.ai.workflows.quiz import (
    Question,
    Quiz,
    QuizQuestion,
    check_question,
    choose_sections,
    describe_sources,
    fill_up,
    share,
    show_quiz,
)
from backend.ai.workflows.sections import Passage, divide


def question(**changes):
    fields = {
        "evidence": [1],
        "question": "How long do cats sleep?",
        "correct": "16 hours",
        "wrong": ["2 hours", "5 hours", "24 hours"],
        "explanation": "They need it to hunt.",
    }
    return Question(**fields | changes)


@pytest.fixture
def chunks():
    return [RetrievedChunk(uuid4(), "text", f"{n}.txt", n, None, None, "") for n in range(1, 4)]


@pytest.mark.parametrize("seed", range(5))
def test_sections_are_spread_over_the_documents(monkeypatch, seed):
    monkeypatch.setattr("random.randrange", lambda start, end: start + seed % (end - start))
    sections = [[number] for number in range(23)]

    chosen = [number for [number] in choose_sections(sections, 10)]

    assert len(chosen) == 5
    # One of each fifth
    assert [number * 5 // 23 for number in chosen] == pytest.approx([0, 1, 2, 3, 4], abs=1)
    assert chosen == sorted(set(chosen))


@pytest.mark.parametrize("sections, questions, expected", [(1, 20, 1), (3, 5, 3), (9, 5, 3)])
def test_short_documents_give_fewer_sections(sections, questions, expected):
    assert len(choose_sections([[]] * sections, questions)) == expected


def test_sections_of_a_quiz_stay_short():
    document = [Passage(uuid4(), 1_000) for _ in range(1_000)]

    assert {len(section) for section in divide([document])} == {20}
    assert {len(section) for section in divide([document], max_sections=None)} == {4}


def test_questions_are_shared_equally():
    assert share(5, 3) == [2, 2, 1]
    assert share(2, 3) == [1, 1, 0]


def test_a_good_question_keeps_its_answer_and_its_sources(chunks):
    places = set()
    for _ in range(100):
        filename, checked = check_question(question(evidence=[2, 9, 2, 3]), chunks)
        places.add(checked.correct)
        assert checked.options[checked.correct] == "16 hours"
        assert sorted(checked.options) == ["16 hours", "2 hours", "24 hours", "5 hours"]
    assert places == {0, 1, 2, 3}  # The right answer has no favourite place
    assert filename == "2.txt"
    assert checked.passage_ids == [chunks[1].id, chunks[2].id]


@pytest.mark.parametrize(
    "changes",
    [
        {"evidence": []},
        {"evidence": [0, 4]},
        {"question": "  "},
        {"correct": ""},
        {"explanation": ""},
        {"wrong": ["2 hours", "5 hours"]},
        {"wrong": ["2 hours", "5 hours", "6 hours", "7 hours"]},
        {"wrong": ["2 hours", "2  hours", "5 hours"]},
        {"wrong": ["16 hours", "2 hours", "5 hours"]},
        {"wrong": ["2 hours", "5 hours", "[c1]"]},  # Nothing is left of it without the code
    ],
)
def test_a_question_that_cannot_be_used_is_left_out(chunks, changes):
    assert check_question(question(**changes), chunks) is None


def test_case_can_make_the_difference(chunks):
    options = {"correct": "CO", "wrong": ["Co", "C", "O"]}
    assert check_question(question(**options), chunks) is not None


def written(section, text):
    return SimpleNamespace(section=section, content=SimpleNamespace(question=text))


def test_missing_questions_are_asked_where_there_was_something_to_ask():
    runtime = SimpleNamespace(context=SimpleNamespace(options=SimpleNamespace(question_count=5)))
    questions = [written(0, "A?"), written(2, "B?")]
    state = {"sections": [["a"], ["b"], ["c"]], "questions": questions, "rounds": 1}

    sends = fill_up(state, runtime)

    asked = [(send.arg["number"], send.arg["count"], send.arg["existing"]) for send in sends]
    assert asked == [(0, 2, ["A?"]), (2, 1, ["B?"])]
    assert len(fill_up(state | {"questions": []}, runtime)) == 3  # Try all of them again
    assert fill_up(state | {"rounds": 2}, runtime) == "__end__"
    assert fill_up(state | {"questions": questions * 3}, runtime) == "__end__"


def test_the_title_names_the_documents():
    assert describe_sources(["a.b.pdf", "a.b.pdf"]) == "a.b"
    assert describe_sources(["a.pdf", "b.txt", "a.pdf", "c.md", "d.md"]) == "a, b, +2"


def test_the_answers_are_not_shown():
    secret = QuizQuestion(
        question="Q?", options=["a", "b"], correct=1, explanation="Secret", passage_ids=[uuid4()]
    )
    quiz = Quiz(title="T", questions=[secret], wanted_count=5, read_count=1, passage_count=2)

    view = show_quiz(quiz)

    assert view.passage_ids == []
    assert view.content.model_dump() == {
        "questions": [{"question": "Q?", "options": ["a", "b"]}],
        "wanted_count": 5,
        "read_count": 1,
        "passage_count": 2,
    }
