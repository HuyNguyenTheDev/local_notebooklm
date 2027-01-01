"""Create a mind map from documents.

    divide -+-> find ideas in section 1 -+
            +-> find ideas in section 2 -+-> arrange the ideas in a tree
            +-> find ideas in section N -+

This is a workflow and not an agent: the steps are always the same, so the code decides them and
the model only fills in the content.

A model that reads a section must account for every passage: an idea covers it, or it has nothing to
learn. The code asks once more about those that were forgotten.

The step that arranges the tree sees only a numbered list of ideas, and answers with numbers. So
it cannot add an idea that has no source, and the code notices every idea that it forgets.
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
from backend.infra.tracing import trace_group

_MAX_IDEAS = 200  # Of all sections together, so that they can still be arranged
_MAX_IDEAS_PER_SECTION = 16  # About one for each passage
_MIN_IDEAS_PER_SECTION = 2
_MAX_CHILDREN = 8  # Of one box. The user opens one box after the other, so the tree stays clear.
_MAX_TITLE_CHARS = 120
_MAX_PARALLEL_CALLS = 4

_LANGUAGES = {"vi": "Vietnamese", "en": "English"}
_OTHER_IDEAS = {"vi": "Ý khác", "en": "Other ideas"}


# What the model returns. OpenRouter needs "additionalProperties": false in the JSON schema.


class _Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Idea(_Answer):
    evidence: list[int]  # Numbers of passages. First, so the model looks before it writes.
    title: str


class Ideas(_Answer):
    ideas: list[Idea]
    skipped: list[int]  # Passages with nothing to learn, such as a table of contents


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
    repeated: list[int]  # Ideas that say the same as another one


# The result


class Node(BaseModel):
    title: str
    passage_ids: list[UUID] = []  # Only ideas have sources
    children: list["Node"] = []


class Mindmap(BaseModel):
    title: str
    branches: list[Node]
    passage_count: int  # All of them were read
    idea_count: int  # In the tree
    repeated_count: int  # Found, but left out because another idea says the same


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
    idea_count: int
    repeated_count: int


class SectionState(TypedDict):
    """One section, which is all that one `find_ideas` sees."""

    number: int
    section: list[Passage]
    max_ideas: int


def start_sections(state: MindmapState) -> list[Send]:
    sections = state["sections"]
    share = _MAX_IDEAS // len(sections)
    max_ideas = max(_MIN_IDEAS_PER_SECTION, min(share, _MAX_IDEAS_PER_SECTION))
    return [
        Send("find_ideas", {"number": number, "section": section, "max_ideas": max_ideas})
        for number, section in enumerate(sections, start=1)
    ]


async def find_ideas(state: SectionState, runtime: Runtime[MindmapContext]) -> dict:
    context = runtime.context
    text, chunks = await describe_section(context.workspace_id, state["section"])
    if not chunks:
        return {"ideas": []}  # Deleted in the meantime
    text += f"\n\nFind at most {state['max_ideas']} ideas."
    messages = _ask("mindmap_ideas", text, context.language)
    details = {"section": state["number"], "passages": len(chunks)}
    with trace_group("find_ideas", metadata=details) as step:
        answer = await complete(messages, Ideas)
        found = answer.ideas[: state["max_ideas"]]
        forgotten = find_forgotten(found, answer.skipped, len(chunks))
        space = state["max_ideas"] - len(found)
        if forgotten and space:
            messages += [
                {"role": "assistant", "content": answer.model_dump_json()},
                {"role": "user", "content": _ask_again(forgotten, space, context.language)},
            ]
            found += (await complete(messages, Ideas)).ideas[:space]
        step.update(metadata=details | {"ideas": len(found), "forgotten": len(forgotten)})
    ideas = []
    for idea in found:
        # A set could change the order.
        numbers = [n for n in dict.fromkeys(idea.evidence) if 1 <= n <= len(chunks)]
        title = quote(idea.title, _MAX_TITLE_CHARS)
        if title and numbers:
            sources = [chunks[n - 1] for n in numbers]
            ideas.append(FoundIdea(title, sources[0].filename, [chunk.id for chunk in sources]))
    return {"ideas": ideas}


def find_forgotten(ideas: Sequence[Idea], skipped: Sequence[int], passage_count: int) -> list[int]:
    """Return the passages that no idea covers and that were not skipped on purpose."""
    seen = {number for idea in ideas for number in idea.evidence}
    return sorted(set(range(1, passage_count + 1)) - seen - set(skipped))


async def arrange(state: MindmapState, runtime: Runtime[MindmapContext]) -> dict:
    ideas = state["ideas"]
    if not ideas:
        raise StudyFailed("no_ideas")
    lines = [
        f"{number}. {idea.title} (from {quote(idea.filename, 200)})"
        for number, idea in enumerate(ideas, start=1)
    ]
    messages = _ask("mindmap_tree", "\n".join(lines), runtime.context.language)
    with trace_group("arrange", metadata={"ideas": len(ideas)}):
        tree = await complete(messages, Tree)
        if problems := find_problems(tree, len(ideas)):
            messages += [
                {"role": "assistant", "content": tree.model_dump_json()},
                {"role": "user", "content": f"Arrange them again. Problems: {'; '.join(problems)}"},
            ]
            tree = await complete(messages, Tree)
    # Mistakes that are still there are repaired instead of asking a third time.
    branches, forgotten = build_branches(tree, ideas)
    # Not every idea can repeat another one, so an empty tree means that the model was wrong.
    repeated = {number for number in tree.repeated if number in forgotten and branches}
    if rest := [idea for number, idea in forgotten.items() if number not in repeated]:
        branches.append(Node(title=_OTHER_IDEAS[runtime.context.language], children=_boxes(rest)))
    return {
        "title": quote(tree.title, _MAX_TITLE_CHARS) or branches[0].title,
        "branches": branches,
        "idea_count": len(ideas) - len(repeated),
        "repeated_count": len(repeated),
    }


def find_problems(tree: Tree, idea_count: int) -> list[str]:
    groups = [group for branch in tree.branches for group in branch.groups]
    used = Counter(number for part in [*tree.branches, *groups] for number in part.ideas)
    expected = set(range(1, idea_count + 1))
    problems = []
    if unknown := sorted({*used, *tree.repeated} - expected):
        problems.append(f"these numbers do not exist: {unknown}")
    if missing := sorted(expected - {*used, *tree.repeated}):
        problems.append(f"these numbers are missing: {missing}")
    if twice := sorted(number for number, count in used.items() if count > 1):
        problems.append(f"these numbers are used more than once: {twice}")
    if expected <= set(tree.repeated):
        problems.append("no idea is left in the tree")
    sizes = [
        len(tree.branches),
        *(len(branch.ideas) + len(branch.groups) for branch in tree.branches),
        *(len(group.ideas) for group in groups),
    ]
    if max(sizes) > _MAX_CHILDREN:
        problems.append(f"one box has {max(sizes)} boxes below it, at most {_MAX_CHILDREN} fit")
    return problems


def build_branches(
    tree: Tree, ideas: Sequence[FoundIdea]
) -> tuple[list[Node], dict[int, FoundIdea]]:
    """Replace the numbers with ideas. Return the branches, and the ideas that are not in them.

    Wrong numbers, numbers that were already used and empty boxes are left out.
    """
    unused = dict(enumerate(ideas, start=1))

    def place(numbers: list[int]) -> list[Node]:
        return _boxes([unused.pop(number) for number in numbers if number in unused])

    branches = []
    for branch in tree.branches:
        children = place(branch.ideas)
        for group in branch.groups:
            if members := place(group.ideas):
                children.append(Node(title=_clean(group.title), children=members))
        if children:
            branches.append(Node(title=_clean(branch.title), children=children))
    return branches, unused


def _boxes(ideas: Sequence[FoundIdea]) -> list[Node]:
    return [Node(title=idea.title, passage_ids=idea.passage_ids) for idea in ideas]


def build_graph():
    # A short failure of one section must not throw away what the others have found.
    retry = RetryPolicy(max_attempts=3, retry_on=LLMUnavailable)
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
    sections = divide(documents)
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
    return Mindmap(**result, passage_count=sum(len(section) for section in sections))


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


def _ask_again(forgotten: list[int], max_ideas: int, language: str) -> str:
    return (
        f"These passages are neither in an idea nor in skipped: {forgotten}. Read them again. "
        f"Return only new ideas for them, at most {max_ideas}, and do not repeat earlier ideas. "
        "If a passage has nothing new, put it in skipped. "
        f"Write all titles in {_LANGUAGES[language]}."
    )


def _clean(title: str) -> str:
    return quote(title, _MAX_TITLE_CHARS) or "..."
