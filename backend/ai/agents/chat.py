"""Chat agent: the model decides whether a question needs the documents, and how.

There is no separate router. The model can search for a detail or read a whole document, and does
so only when it needs to, so greetings and follow-ups such as "translate that" are answered at once.
It can also start a mind map or a quiz, which a workflow then creates in the background.

If the user has selected no documents, there are no tools and the model answers from general
knowledge.

LangGraph runs the steps:

    START -> recall -> call_model -> END
                        ^      |
                        |      v
                       run_tools

A checkpointer saves `memory` after each question: which passages the last search or reading found.
The next question starts with them, so the model does not have to look them up again.
"""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, field
from itertools import accumulate
from typing import Annotated, TypedDict
from uuid import UUID

from langgraph.channels import UntrackedValue
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from backend.ai.agents.study import (
    Studies,
    Study,
    StudyRefused,
    describe_studies,
    describe_study,
    list_some,
)
from backend.ai.agents.suggestions import SuggestionFilter, split_suggestions
from backend.ai.agents.tools import (
    LIBRARY_TOOLS,
    LIST_STUDIES_TOOL,
    STUDY_TOOL,
    CreateCall,
    ListCall,
    ListStudiesCall,
    ReadCall,
    SearchCall,
    parse_call,
)
from backend.ai.prompts import load_prompt
from backend.ai.rag.citations import cited_numbers, clean_citations, remove_citations
from backend.ai.rag.context import build_context, build_memory, build_reading, quote
from backend.ai.rag.library import Library, LibraryDocument
from backend.ai.rag.retrieval import RetrievedChunk
from backend.infra.llm import LLMUnavailable, Thought, stream_message
from backend.infra.tracing import trace_step

logger = logging.getLogger(__name__)

_MAX_HISTORY_MESSAGES = 10
# Per question. They stop the model from working forever.
_MAX_TOOL_CALLS = 6
_MAX_READS = 2  # Two readings stay below 100,000 tokens, where the price of the model goes up
_MAX_LISTED = 100
# All passages in one prompt, about as much as two readings. Remembered ones have to make room.
_MAX_PASSAGE_CHARS = 150_000
_MEMORY_CALL_ID = "memory"
# Written right before the question, because further away the model overlooks it. It then says that
# something is not in the documents without having searched.
_MEMORY_NOTE = (
    "(Note from the app: the user has more documents than the passages above. If the question is "
    "about something else, call search_documents before you answer.)"
)

# The user sees a card of the study below the answer in all of these cases.
_STUDY_STARTED = (
    "Started. The card below your answer shows the progress and opens the result. Say so in one or "
    "two sentences, and do not write any of its content yourself."
)
_STUDY_RUNNING = (
    "Nothing new was started, because the same one is already on its way. The card below your "
    "answer shows its progress."
)
_STUDY_EXISTS = (
    "Nothing new was started, because the same one already exists. The user can open it from the "
    "card below your answer. Ask if they want another one."
)

SYSTEM_PROMPT = load_prompt("chat")
# Used when there are no documents to look in.
GENERAL_PROMPT = load_prompt("chat_general")


# The steps that the user can follow. Text sent before a step is not part of the answer.
@dataclass(frozen=True)
class Thinking:
    """What the model thought or said before its next step. Short questions often have none."""

    text: str


@dataclass(frozen=True)
class Recalling:
    """The passages of an earlier question are given to the model again."""


@dataclass(frozen=True)
class Searching:
    query: str


@dataclass(frozen=True)
class Listing:
    pass


@dataclass(frozen=True)
class Reading:
    filename: str


@dataclass(frozen=True)
class Creating:
    """Something to study with, made from these documents."""

    filenames: str


@dataclass(frozen=True)
class CheckingStudies:
    pass


@dataclass(frozen=True)
class StepResult:
    """What came out of the step that started last."""

    count: int  # Passages, or documents or studies in a list
    filenames: list[str] = field(default_factory=list)  # Where a search found them
    start: int | None = None  # The first passage of a reading
    total: int | None = None  # All passages of the document
    artifact_id: str | None = None  # What was asked for. Missing if it was refused.
    is_new: bool = True  # False if that already existed


@dataclass(frozen=True)
class Token:
    text: str


@dataclass(frozen=True)
class Answer:
    text: str  # [c1] refers to the first chunk
    chunks: list[RetrievedChunk]
    suggestions: list[str] = field(default_factory=list)  # Questions to ask next


class AgentState(TypedDict):
    """What the steps pass on to each other. A step returns only the fields that it changes.

    Only `memory` is saved for the next question. It has no text, so nothing of a document is left
    in it when the document is deleted.
    """

    memory: list[str]  # IDs of the passages that the last search or reading found
    messages: Annotated[list[dict], UntrackedValue]
    found: Annotated[list[RetrievedChunk], UntrackedValue]  # [c1] refers to the first one
    recalled: Annotated[int, UntrackedValue]  # How many of them come from the memory
    forgotten: Annotated[int, UntrackedValue]  # How many of them had to make room since
    looked_up: Annotated[list[UUID], UntrackedValue]  # Found for this question, new or not
    used: Annotated[int, UntrackedValue]  # Tool calls
    reads: Annotated[int, UntrackedValue]
    created: Annotated[bool, UntrackedValue]  # One for each question, because it costs money


@dataclass(frozen=True)
class AgentContext:
    """What the steps may use. The model never sees it, and it is not part of the state."""

    library: Library | None
    studies: Studies | None = None


async def recall(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    """Put what the model found for an earlier question back into the conversation."""
    library = runtime.context.library
    ids = [UUID(id) for id in state.get("memory", [])]
    if not library or not ids:
        return {}
    with trace_step("recall", "retriever") as step:
        chunks = _limit_chars(await library.load(ids))
        step.update(output=_list_passages(chunks), metadata={"passages": len(chunks)})
    if not chunks:
        return {}
    runtime.stream_writer(Recalling())
    runtime.stream_writer(StepResult(len(chunks), _list_filenames(chunks)))
    messages = list(state["messages"])
    # Where they were the last time: between the previous question and its answer.
    answers = [n for n, message in enumerate(messages) if message["role"] == "assistant"]
    place = answers[-1] if answers else len(messages) - 1
    while messages[place - 1]["role"] in ("assistant", "tool"):  # A study, see build_messages
        place -= 1
    arguments = {"query": messages[place - 1]["content"], "keywords": ""}
    question = messages.pop()
    messages.append(question | {"content": f"{_MEMORY_NOTE}\n\n{question['content']}"})
    messages[place:place] = _replay_call(
        _MEMORY_CALL_ID, "search_documents", arguments, build_memory(chunks)
    )
    return {"messages": messages, "found": chunks, "recalled": len(chunks)}


async def call_model(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    tools = _list_tools(runtime.context)
    write = runtime.stream_writer
    message: dict = {}
    thought = ""
    visible = SuggestionFilter()
    async for part in stream_message(
        state["messages"], tools, allow_tools=_may_use_tools(state, runtime)
    ):
        match part:
            case Thought(text):
                thought += text
            case str(text):
                if thought.strip():
                    write(Thinking(thought.strip()))
                thought = ""
                if text := visible.feed(text):
                    write(Token(text))
            case _:
                message = part
    if text := visible.finish():
        write(Token(text))
    if message.get("tool_calls"):
        for text in (thought, split_suggestions(message.get("content") or "")[0]):
            if text.strip():
                write(Thinking(text.strip()))
    return {"messages": [*state["messages"], message]}


def choose_next_step(state: AgentState, runtime: Runtime[AgentContext]) -> str:
    wants_tools = bool(state["messages"][-1].get("tool_calls"))
    return "run_tools" if wants_tools and _may_use_tools(state, runtime) else END


async def run_tools(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    library, write = runtime.context.library, runtime.stream_writer
    messages, found = list(state["messages"]), list(state["found"])
    looked_up, forgotten = list(state["looked_up"]), state["forgotten"]
    used, reads, created = state["used"], state["reads"], state["created"]
    studies = runtime.context.studies
    for call in state["messages"][-1]["tool_calls"]:
        used += 1
        action = parse_call(call) if used <= _MAX_TOOL_CALLS else None
        if library is None and not isinstance(action, ListStudiesCall):
            action = None
        match action:
            case SearchCall(query, keywords):
                write(Searching(query))
                words = {"query": query, "keywords": keywords}
                with trace_step("search_documents", "tool", input=words) as step:
                    chunks = await library.search(query, keywords)
                    step.update(output=_list_passages(chunks), metadata={"passages": len(chunks)})
                looked_up += [chunk.id for chunk in chunks]
                write(StepResult(len(chunks), _list_filenames(chunks)))
                if chunks:
                    result = _add_new_chunks(found, chunks, forgotten)
                else:
                    result = "No matching passages."
            case ListCall():
                write(Listing())
                with trace_step("list_documents", "tool") as step:
                    documents = await library.list_documents()
                    names = [document.filename for document in documents]
                    step.update(output=names, metadata={"documents": len(documents)})
                write(StepResult(len(documents)))
                result = _describe_documents(documents)
            case ReadCall(number, start):
                documents = await library.list_documents()
                if not 1 <= number <= len(documents):
                    result = f"Error: there is no document {number}. Call list_documents."
                elif reads == _MAX_READS:
                    result = "Error: no reads left for this question. Answer with what you have."
                else:
                    reads += 1
                    document = documents[number - 1]
                    write(Reading(document.filename))
                    with trace_step("read_document", "tool", input=document.filename) as step:
                        chunks = await library.read(document, start)
                        numbers = {"passages": len(chunks), "start": start}
                        step.update(output=_list_passages(chunks), metadata=numbers)
                    write(StepResult(len(chunks), start=start, total=document.passage_count))
                    looked_up += [chunk.id for chunk in chunks]
                    if _count_chars(found[forgotten:]) + _count_chars(chunks) > _MAX_PASSAGE_CHARS:
                        messages = [_forget(message) for message in messages]
                        forgotten = state["recalled"]
                    can_continue = reads < _MAX_READS and used < _MAX_TOOL_CALLS
                    result = _describe_reading(document, start, len(chunks), can_continue)
                    if chunks:
                        result += "\n" + _add_new_chunks(found, chunks, forgotten, is_reading=True)
            case CreateCall(kind, numbers, options, make_another) if studies:
                chosen = _choose_documents(await library.list_documents(), numbers)
                if created:
                    result = "Error: only one can be created for each question."
                elif not chosen:
                    result = "Error: there are no documents with these numbers."
                else:
                    write(Creating(list_some([document.filename for document in chosen])))
                    details = {"kind": kind, "documents": len(chosen)} | options
                    with trace_step("create_study", "tool", metadata=details):
                        try:
                            ids = [document.id for document in chosen]
                            study, is_new = await studies.create(kind, ids, options, make_another)
                        except StudyRefused as exc:
                            result = f"Error: {exc}"
                            write(StepResult(len(chosen)))
                        else:
                            # Also if it is not new: then only the user can ask for another one.
                            created = True
                            result = _describe_creation(study, is_new)
                            write(StepResult(len(chosen), artifact_id=str(study.id), is_new=is_new))
            case ListStudiesCall() if studies:
                write(CheckingStudies())
                with trace_step("list_studies", "tool") as step:
                    recent, total = await studies.list_recent()
                    step.update(metadata={"studies": total})
                write(StepResult(total))
                result = describe_studies(recent, total)
            case None if used > _MAX_TOOL_CALLS:
                result = "Error: tool limit reached. Answer with what you have."
            case _:
                result = "Error: unknown tool, or arguments that are missing or wrong."
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    update = {
        "messages": messages,
        "found": found,
        "looked_up": looked_up,
        "forgotten": forgotten,
        "used": used,
        "reads": reads,
        "created": created,
    }
    if len(found) > state["recalled"]:  # Otherwise the earlier passages were all that it needed
        update["memory"] = [str(id) for id in dict.fromkeys(looked_up)]
    return update


def _choose_documents(
    documents: list[LibraryDocument], numbers: list[int]
) -> list[LibraryDocument]:
    """No numbers mean every document. A wrong one means that the model did not look them up."""
    if not all(1 <= number <= len(documents) for number in numbers):
        return []
    return [documents[number - 1] for number in dict.fromkeys(numbers)] or documents


def _describe_creation(study: Study, is_new: bool) -> str:
    if is_new:
        return _STUDY_STARTED
    text = _STUDY_EXISTS if study.status == "done" else _STUDY_RUNNING
    return f"{text} {describe_study(study)}"


def _list_passages(chunks: list[RetrievedChunk]) -> list[dict]:
    return [{"filename": chunk.filename, "content": chunk.content} for chunk in chunks]


def _list_tools(context: AgentContext) -> list[dict]:
    tools = [*LIBRARY_TOOLS] if context.library else []
    if context.studies:
        # Creating needs documents, but everyone may ask what there is.
        tools += [STUDY_TOOL, LIST_STUDIES_TOOL] if context.library else [LIST_STUDIES_TOOL]
    return tools


def _may_use_tools(state: AgentState, runtime: Runtime[AgentContext]) -> bool:
    return bool(_list_tools(runtime.context)) and state["used"] < _MAX_TOOL_CALLS


def build_graph(checkpointer: BaseCheckpointSaver | None = None):
    graph = StateGraph(AgentState, context_schema=AgentContext)
    graph.add_node(recall)
    graph.add_node(call_model)
    graph.add_node(run_tools)
    graph.add_edge(START, "recall")
    graph.add_edge("recall", "call_model")
    graph.add_conditional_edges("call_model", choose_next_step, ["run_tools", END])
    graph.add_edge("run_tools", "call_model")
    return graph.compile(checkpointer=checkpointer)


async def run_chat_agent(
    question: str,
    history: list[dict],
    library: Library | None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    session_id: UUID | None = None,
    studies: Studies | None = None,
) -> AsyncIterator[
    Recalling
    | Thinking
    | Searching
    | Listing
    | Reading
    | Creating
    | CheckingStudies
    | StepResult
    | Token
    | Answer
]:
    """Yield progress while working, then one Answer. Without a library, it cannot look things up.

    With a checkpointer, the agent remembers what it found earlier in the same session.
    """
    messages = build_messages(question, history, SYSTEM_PROMPT if library else GENERAL_PROMPT)
    # Everything but the memory, which the checkpointer adds.
    state = {
        "messages": messages,
        "found": [],
        "recalled": 0,
        "forgotten": 0,
        "looked_up": [],
        "used": 0,
        "reads": 0,
        "created": False,
    }
    # "custom" is what the steps write, "values" is the whole state after each step.
    steps = build_graph(checkpointer).astream(
        state,
        {"configurable": {"thread_id": str(session_id)}},
        context=AgentContext(library, studies),
        stream_mode=["custom", "values"],
        durability="exit" if checkpointer else None,  # Save once, at the end
    )
    async with aclosing(steps):  # Stops the model at once when the user leaves
        async for mode, data in steps:
            if mode == "custom":
                yield data
            else:
                state = data

    text, suggestions = split_suggestions(state["messages"][-1].get("content") or "")
    if not text:
        logger.error("The model returned no text")
        raise LLMUnavailable
    text = clean_citations(text, len(state["found"]))
    if cited_numbers(text):
        yield Answer(text, state["found"], suggestions)
    else:  # Then the passages from the memory were not needed
        yield Answer(text, state["found"][state["recalled"] :], suggestions)


def build_messages(
    question: str, history: list[dict], system_prompt: str = SYSTEM_PROMPT
) -> list[dict]:
    """`study` in a message of the history says what was created for that answer.

    The model sees it as the result of a tool call. From its own text alone, it does not believe
    that it has created something, and does it again.
    """
    recent = history[-_MAX_HISTORY_MESSAGES:]
    # Models expect the conversation to open with the user.
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    # The numbers start again with every question, so old ones would point to the wrong passage.
    messages = [{"role": "system", "content": system_prompt}]
    for number, message in enumerate(recent):
        role, content = message["role"], message["content"]
        if study := message.get("study"):
            messages += _replay_call(f"study_{number}", "list_studies", {}, study)
        content = remove_citations(content) if role == "assistant" else content
        messages.append({"role": role, "content": content})
    return [*messages, {"role": "user", "content": question}]


def _replay_call(call_id: str, name: str, arguments: dict, result: str) -> list[dict]:
    """A tool call with its result, as if the model had just made it."""
    function = {"name": name, "arguments": json.dumps(arguments)}
    call = {"id": call_id, "type": "function", "function": function}
    return [
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {"role": "tool", "tool_call_id": call_id, "content": result},
    ]


def _describe_documents(documents: list[LibraryDocument]) -> str:
    if not documents:
        return "There are no documents."
    lines = [
        f"{number}. {quote(document.filename, 200)} ({document.passage_count} passages)"
        for number, document in enumerate(documents[:_MAX_LISTED], 1)
    ]
    if len(documents) > _MAX_LISTED:
        lines.append(f"{len(documents) - _MAX_LISTED} more documents are not listed.")
    return "\n".join(lines)


def _describe_reading(document: LibraryDocument, start: int, count: int, can_continue: bool) -> str:
    """Say which part this is, so the model never takes a part for the whole document."""
    name, total = quote(document.filename, 200), document.passage_count
    if count == 0:
        return f"Error: there is no passage {start}. {name} has passages 1 to {total}."
    last = start + count - 1
    text = f"Passages {start} to {last} of {total} from {name}."
    if last >= total:
        return f"{text} This is the end of the document."
    if can_continue:
        return f"{text} To continue, call read_document with start {last + 1}."
    return f"{text} The rest cannot be read for this question."


def _list_filenames(chunks: list[RetrievedChunk]) -> list[str]:
    return list(dict.fromkeys(chunk.filename for chunk in chunks))


def _count_chars(chunks: list[RetrievedChunk]) -> int:
    return sum(len(chunk.content) for chunk in chunks)


def _limit_chars(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    sizes = accumulate(len(chunk.content) for chunk in chunks)
    return chunks[: sum(size <= _MAX_PASSAGE_CHARS for size in sizes)]


def _forget(message: dict) -> dict:
    """Empty the message with the passages of an earlier question. Others stay as they are."""
    if message.get("tool_call_id") != _MEMORY_CALL_ID:
        return message
    return message | {"content": "Removed to make room. Look them up again if you need them."}


def _add_new_chunks(
    found: list[RetrievedChunk],
    results: list[RetrievedChunk],
    forgotten: int,
    *,
    is_reading: bool = False,
) -> str:
    """Remember chunks that the model does not have and describe them to it."""
    known = {chunk.id for chunk in found[forgotten:]}
    new = [chunk for chunk in results if chunk.id not in known]
    if not new:
        return "Only passages you have already seen."
    first_number = len(found) + 1
    found.extend(new)
    if is_reading:
        return build_reading(new, first_number)
    return build_context(new, first_number)
