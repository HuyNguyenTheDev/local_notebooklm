"""Create a quiz from documents.

    choose sections -+-> write questions about section 1 -+
                     +-> write questions about section 2 -+-> check -> enough questions
                     +-> write questions about section N -+     |
                                      ^                         | some are missing
                                      +------- only once -------+

A quiz does not read everything, unlike a mind map. Its sections are spread over the documents, and
chosen by chance, so that another quiz of the same documents has other questions.

The model writes the right answer and the wrong ones in separate fields. The code mixes them, so
the model cannot point at the wrong one, and the right answer has no favourite place.
"""

import operator
import random
import re
from collections.abc import Sequence
from contextlib import aclosing
from dataclasses import dataclass
from itertools import pairwise
from pathlib import PurePath
from typing import Annotated, Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Send
from pydantic import BaseModel

from backend.ai.prompts import load_prompt
from backend.ai.rag.context import quote
from backend.ai.rag.retrieval import RetrievedChunk
from backend.ai.workflows.sections import Passage, describe_section, divide, list_passages
from backend.ai.workflows.skill import (
    LANGUAGES,
    ModelAnswer,
    Progress,
    ReportProgress,
    StudyFailed,
    StudyInput,
    View,
)
from backend.infra.llm import LLMUnavailable, complete
from backend.infra.tracing import trace_group

_QUESTIONS_PER_SECTION = 2
_MAX_QUESTIONS_PER_CALL = 10  # More could be cut off at the output limit of the model
_MAX_ROUNDS = 2  # The second one replaces what was missing or wrong in the first
_WRONG_OPTIONS = 3
_MAX_PARALLEL_CALLS = 4
_MAX_TITLE_NAMES = 2

_MAX_QUESTION_CHARS = 500
_MAX_OPTION_CHARS = 300
_MAX_EXPLANATION_CHARS = 800


class QuizInput(StudyInput):
    question_count: Literal[5, 10, 20] = 10
    difficulty: Literal["easy", "medium", "hard"] = "medium"


# What the model returns


class Question(ModelAnswer):
    evidence: list[int]  # Numbers of passages. First, so the model looks before it writes.
    question: str
    correct: str
    wrong: list[str]
    explanation: str


class Questions(ModelAnswer):
    questions: list[Question]


# The result


class QuizQuestion(BaseModel):
    question: str
    options: list[str]
    correct: int  # Its place in `options`
    explanation: str
    passage_ids: list[UUID]


class Quiz(BaseModel):
    title: str
    questions: list[QuizQuestion]
    wanted_count: int  # There can be fewer questions than the user wanted
    read_count: int  # Passages
    passage_count: int


class OpenQuestion(BaseModel):
    question: str
    options: list[str]


class OpenQuiz(BaseModel):
    """What the user may see before answering."""

    questions: list[OpenQuestion]
    wanted_count: int
    read_count: int
    passage_count: int


# The graph


@dataclass(frozen=True)
class QuizContext:
    workspace_id: UUID
    options: QuizInput


@dataclass(frozen=True)
class WrittenQuestion:
    section: int
    filename: str
    content: QuizQuestion


class QuizState(TypedDict):
    sections: list[list[Passage]]
    written: Annotated[list[WrittenQuestion], operator.add]  # Every section adds its own
    questions: list[WrittenQuestion]  # Without repeated ones
    rounds: Annotated[int, operator.add]
    failures: Annotated[int, operator.add]  # Calls of the model


class SectionState(TypedDict):
    """One section, which is all that one `write_questions` sees."""

    number: int
    section: list[Passage]
    count: int
    existing: list[str]  # Questions about this section that must not be asked again


def choose_sections(sections: Sequence[list[Passage]], question_count: int) -> list[list[Passage]]:
    """Cut the sections into equal ranges, and take any one section of each range."""
    count = min(len(sections), -(-question_count // _QUESTIONS_PER_SECTION))
    edges = [len(sections) * number // count for number in range(count + 1)]
    return [sections[random.randrange(start, end)] for start, end in pairwise(edges)]


def share(total: int, parts: int) -> list[int]:
    """Divide a number as equally as possible. The first parts get one more."""
    size, rest = divmod(total, parts)
    return [size + (number < rest) for number in range(parts)]


def start_sections(state: QuizState, runtime: Runtime[QuizContext]) -> list[Send]:
    numbers = range(len(state["sections"]))
    return _ask_sections(state, numbers, runtime.context.options.question_count)


def fill_up(state: QuizState, runtime: Runtime[QuizContext]) -> list[Send] | str:
    """Ask once more for what is missing, where there was something to ask about."""
    missing = runtime.context.options.question_count - len(state["questions"])
    if missing <= 0 or state["rounds"] >= _MAX_ROUNDS:
        return END
    useful = sorted({question.section for question in state["questions"]})
    return _ask_sections(state, useful or range(len(state["sections"])), missing)


def _ask_sections(state: QuizState, numbers: Sequence[int], total: int) -> list[Send]:
    return [
        Send(
            "write_questions",
            {
                "number": number,
                "section": state["sections"][number],
                "count": min(count, _MAX_QUESTIONS_PER_CALL),
                "existing": [
                    question.content.question
                    for question in state.get("questions", [])
                    if question.section == number
                ],
            },
        )
        for number, count in zip(numbers, share(total, len(numbers)), strict=True)
        if count
    ]


async def write_questions(state: SectionState, runtime: Runtime[QuizContext]) -> dict:
    context = runtime.context
    text, chunks = await describe_section(context.workspace_id, state["section"])
    if not chunks:
        return {"written": []}  # Deleted in the meantime
    messages = [
        {"role": "system", "content": load_prompt("quiz")},
        {"role": "user", "content": f"{text}\n\n{_describe_task(state, context.options)}"},
    ]
    details = {"section": state["number"] + 1, "passages": len(chunks), "wanted": state["count"]}
    with trace_group("write_questions", metadata=details) as step:
        try:
            answer = await complete(messages, Questions)
        except LLMUnavailable:
            # Its questions are missing now. That must not throw away those of other sections.
            return {"written": [], "failures": 1}
        found = [checked for item in answer.questions if (checked := check_question(item, chunks))]
        found = found[: state["count"]]
        step.update(metadata=details | {"written": len(answer.questions), "usable": len(found)})
    return {"written": [WrittenQuestion(state["number"], name, content) for name, content in found]}


def check_question(
    question: Question, chunks: Sequence[RetrievedChunk]
) -> tuple[str, QuizQuestion] | None:
    """Return the question and the file it is about, or None if it cannot be used."""
    # A set could change the order.
    numbers = [n for n in dict.fromkeys(question.evidence) if 1 <= n <= len(chunks)]
    text = quote(question.question, _MAX_QUESTION_CHARS)
    explanation = quote(question.explanation, _MAX_EXPLANATION_CHARS)
    correct, *wrong = (
        quote(option, _MAX_OPTION_CHARS) for option in [question.correct, *question.wrong]
    )
    options = [correct, *wrong]
    if not (numbers and text and explanation and all(options)):
        return None
    # Upper and lower case can make the difference, as in CO and Co.
    if len(wrong) != _WRONG_OPTIONS or len(set(options)) != len(options):
        return None
    random.shuffle(options)
    sources = [chunks[n - 1] for n in numbers]
    return sources[0].filename, QuizQuestion(
        question=text,
        options=options,
        correct=options.index(correct),
        explanation=explanation,
        passage_ids=[chunk.id for chunk in sources],
    )


async def check(state: QuizState) -> dict:
    """Put the questions in reading order, and leave out those that were asked before."""
    unique: dict[str, WrittenQuestion] = {}
    for question in sorted(state["written"], key=lambda question: question.section):
        key = re.sub(r"\W+", " ", question.content.question.casefold()).strip()
        unique.setdefault(key, question)
    return {"questions": list(unique.values()), "rounds": 1}


def build_graph():
    graph = StateGraph(QuizState, context_schema=QuizContext)
    graph.add_node(write_questions)
    graph.add_node(check)
    graph.add_conditional_edges(START, start_sections, ["write_questions"])
    graph.add_edge("write_questions", "check")  # Waits for all sections
    graph.add_conditional_edges("check", fill_up, ["write_questions", END])
    return graph.compile()


async def create_quiz(workspace_id: UUID, options: QuizInput, report: ReportProgress) -> Quiz:
    documents = await list_passages(workspace_id, options.document_ids)
    # Long sections would only make the quiz more expensive, because it does not read all of them.
    sections = divide(documents, max_sections=None)
    if not sections:
        raise StudyFailed("no_documents")
    chosen = choose_sections(sections, options.question_count)

    total = options.question_count
    await report(Progress(step="writing", total=total))
    sections_left, done, failures = len(chosen), 0, 0
    questions: list[WrittenQuestion] = []
    updates = build_graph().astream(
        {"sections": chosen, "written": [], "questions": [], "rounds": 0, "failures": 0},
        {"max_concurrency": _MAX_PARALLEL_CALLS},
        context=QuizContext(workspace_id, options),
        stream_mode="updates",  # One for each node that has finished
    )
    async with aclosing(updates):  # Stops the sections that still run if `report` raises
        async for update in updates:
            if "check" in update:
                questions = update["check"]["questions"]
                continue
            failures += update["write_questions"].get("failures", 0)
            if sections_left == 0:
                continue  # Filling up is a part of checking
            sections_left -= 1
            done += len(update["write_questions"]["written"])
            if sections_left:
                await report(Progress(step="writing", done=done, total=total))
            else:
                await report(Progress(step="checking", done=done, total=total))
    if not questions and failures:
        raise LLMUnavailable  # The job can try again later
    if not questions:
        raise StudyFailed("no_questions")
    return Quiz(
        title=describe_sources([question.filename for question in questions]),
        questions=[question.content for question in questions],
        wanted_count=total,
        read_count=sum(len(section) for section in chosen),
        passage_count=sum(len(passages) for passages in documents),
    )


def describe_sources(filenames: Sequence[str]) -> str:
    """The title of a quiz. Its questions have no topic in common, so the files must do."""
    names = [PurePath(name).stem for name in dict.fromkeys(filenames)]
    rest = len(names) - _MAX_TITLE_NAMES
    return ", ".join([*names[:_MAX_TITLE_NAMES], *([f"+{rest}"] if rest > 0 else [])])


def show_quiz(quiz: Quiz) -> View:
    """Without the answers, and without the sources, because those give the answers away."""
    return View(OpenQuiz.model_validate(quiz.model_dump()), [])


def _describe_task(state: SectionState, options: QuizInput) -> str:
    lines = [f"Write {state['count']} questions. Difficulty: {options.difficulty}."]
    if state["existing"]:
        lines.append("These questions already exist. Ask about something else:")
        lines += [f"- {question}" for question in state["existing"]]
    lines.append(f"Write everything in {LANGUAGES[options.language]}.")
    return "\n".join(lines)
