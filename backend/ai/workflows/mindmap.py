"""Create a mind map from documents.

    divide -+-> find ideas in section 1 -+
            +-> find ideas in section 2 -+-> arrange the ideas in a tree
            +-> find ideas in section N -+

This is a workflow and not an agent: the steps are always the same, so the code decides them and
the model only fills in the content.

The step that arranges the tree sees only a numbered list of ideas, and answers with numbers. So
it cannot add an idea that has no source.
"""

import operator
from collections import Counter
from collections.abc import Sequence
from contextlib import aclosing
from dataclasses import dataclass
from typing import Annotated, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy, Send
from pydantic import BaseModel, ConfigDict

from backend.ai.prompts import load_prompt
from backend.ai.rag.context import quote
from backend.ai.workflows.sections import Passage, describe_section, divide, list_passages
from backend.ai.workflows.skill import Progress, ReportProgress, StudyFailed, StudyInput, View
from backend.infra.llm import LLMUnavailable, complete

_MAX_TOKENS = 40_000  # Of all documents together
_MAX_IDEAS_PER_SECTION = 8
_MAX_BOXES = 40  # More do not fit on a screen
_MAX_TITLE_CHARS = 120
_MAX_PARALLEL_CALLS = 4

_LANGUAGES = {"vi": "Vietnamese", "en": "English"}


# What the model returns. OpenRouter needs "additionalProperties": false in the JSON schema.


class _Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Idea(_Answer):
    title: str
    evidence: list[int]  # Numbers of passages


class Ideas(_Answer):
    ideas: list[Idea]


class Group(_Answer):
    title: str
    ideas: list[int]  # Numbers of ideas


class Branch(_Answer):
    title: str
    ideas: list[int]
    groups: list[Group]


class Tree(_Answer):
    title: str
    branches: list[Branch]


# The result


class Node(BaseModel):
    title: str
    passage_ids: list[UUID] = []  # Only ideas have sources
    children: list["Node"] = []


class Mindmap(BaseModel):
    title: str
    branches: list[Node]
    passages_read: int
    passages_total: int


# The graph


@dataclass(frozen=True)
class MindmapContext:
    workspace_id: UUID
    language: str


@dataclass(frozen=True)
class FoundIdea:
    title: str
    filename: str
    passage_ids: list[UUID]


class MindmapState(TypedDict):
    sections: list[list[Passage]]
    ideas: Annotated[list[FoundIdea], operator.add]  # Every section adds its own
    title: str
    branches: list[Node]


class SectionState(TypedDict):
    """One section, which is all that one `find_ideas` sees."""

    section: list[Passage]


def start_sections(state: MindmapState) -> list[Send]:
    return [Send("find_ideas", {"section": section}) for section in state["sections"]]


async def find_ideas(state: SectionState, runtime: Runtime[MindmapContext]) -> dict:
    context = runtime.context
    text, chunks = await describe_section(context.workspace_id, state["section"])
    if not chunks:
        return {"ideas": []}  # Deleted in the meantime
    answer = await complete(_ask("mindmap_ideas", text, context.language), Ideas)
    ideas = []
    for idea in answer.ideas[:_MAX_IDEAS_PER_SECTION]:
        # A set could change the order.
        numbers = [n for n in dict.fromkeys(idea.evidence) if 1 <= n <= len(chunks)]
        title = quote(idea.title, _MAX_TITLE_CHARS)
        if title and numbers:
            sources = [chunks[n - 1] for n in numbers]
            ideas.append(FoundIdea(title, sources[0].filename, [chunk.id for chunk in sources]))
    return {"ideas": ideas}


async def arrange(state: MindmapState, runtime: Runtime[MindmapContext]) -> dict:
    ideas = state["ideas"]
    if not ideas:
        raise StudyFailed("no_ideas")
    lines = [
        f"{number}. {idea.title} (from {quote(idea.filename, 200)})"
        for number, idea in enumerate(ideas, start=1)
    ]
    messages = _ask("mindmap_tree", "\n".join(lines), runtime.context.language)
    tree = await complete(messages, Tree)
    if problems := find_problems(tree, len(ideas)):
        messages += [
            {"role": "assistant", "content": tree.model_dump_json()},
            {"role": "user", "content": f"Arrange them again. Problems: {'; '.join(problems)}"},
        ]
        tree = await complete(messages, Tree)
    # Small mistakes that are still there are left out instead of asking a third time.
    branches = build_branches(tree, ideas)
    if not branches:
        raise LLMUnavailable("The tree has no ideas")
    title = quote(tree.title, _MAX_TITLE_CHARS) or branches[0].title
    return {"title": title, "branches": branches}


def find_problems(tree: Tree, idea_count: int) -> list[str]:
    groups = [group for branch in tree.branches for group in branch.groups]
    used = Counter(number for part in [*tree.branches, *groups] for number in part.ideas)
    problems = []
    if unknown := sorted(number for number in used if not 1 <= number <= idea_count):
        problems.append(f"these numbers do not exist: {unknown}")
    if repeated := sorted(number for number, count in used.items() if count > 1):
        problems.append(f"these numbers are used more than once: {repeated}")
    if not used:
        problems.append("no idea is used")
    boxes = len(tree.branches) + len(groups) + used.total()
    if boxes > _MAX_BOXES:
        problems.append(f"{boxes} boxes, but at most {_MAX_BOXES} are allowed")
    return problems


def build_branches(tree: Tree, ideas: Sequence[FoundIdea]) -> list[Node]:
    """Replace the numbers with ideas. Wrong or repeated numbers and empty boxes are left out."""
    unused = dict(enumerate(ideas, start=1))

    def place(numbers: list[int]) -> list[Node]:
        found = [unused.pop(number, None) for number in numbers]
        return [Node(title=idea.title, passage_ids=idea.passage_ids) for idea in found if idea]

    branches = []
    for branch in tree.branches:
        children = place(branch.ideas)
        for group in branch.groups:
            if members := place(group.ideas):
                children.append(Node(title=_clean(group.title), children=members))
        if children:
            branches.append(Node(title=_clean(branch.title), children=children))
    return branches


def build_graph():
    # A short failure of one section must not throw away what the others have found.
    retry = RetryPolicy(max_attempts=2, retry_on=LLMUnavailable)
    graph = StateGraph(MindmapState, context_schema=MindmapContext)
    graph.add_node(find_ideas, retry_policy=retry)
    graph.add_node(arrange, retry_policy=retry)
    graph.add_conditional_edges(START, start_sections, ["find_ideas"])
    graph.add_edge("find_ideas", "arrange")  # Waits for all sections
    graph.add_edge("arrange", END)
    return graph.compile()


async def create_mindmap(
    workspace_id: UUID, options: StudyInput, report: ReportProgress
) -> Mindmap:
    documents = await list_passages(workspace_id, options.document_ids)
    sections = divide(documents, _MAX_TOKENS)
    if not sections:
        raise StudyFailed("no_documents")

    await report(Progress(step="reading", total=len(sections)))
    done = 0
    result: dict = {}
    updates = build_graph().astream(
        {"sections": sections},
        {"max_concurrency": _MAX_PARALLEL_CALLS},
        context=MindmapContext(workspace_id, options.language),
        stream_mode="updates",  # One for each node that has finished
    )
    async with aclosing(updates):  # Stops the sections that still run if `report` raises
        async for update in updates:
            if "arrange" in update:
                result = update["arrange"]
                continue
            done += 1
            if done < len(sections):
                await report(Progress(step="reading", done=done, total=len(sections)))
            else:
                await report(Progress(step="arranging"))
    return Mindmap(
        **result,
        passages_read=sum(len(section) for section in sections),
        passages_total=sum(len(document) for document in documents),
    )


def show_mindmap(mindmap: Mindmap) -> View:
    """Nothing in a mind map is secret."""
    passage_ids: dict[UUID, None] = {}
    nodes = list(mindmap.branches)
    for node in nodes:  # Grows while it runs
        passage_ids |= dict.fromkeys(node.passage_ids)
        nodes += node.children
    return View(mindmap, list(passage_ids))


def _ask(prompt: str, content: str, language: str) -> list[dict]:
    return [
        {"role": "system", "content": load_prompt(prompt)},
        {"role": "user", "content": f"{content}\n\nWrite all titles in {_LANGUAGES[language]}."},
    ]


def _clean(title: str) -> str:
    return quote(title, _MAX_TITLE_CHARS) or "..."
