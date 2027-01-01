"""Chat agent: the model decides whether a question needs the documents, and how.

There is no separate router. The model can search for a detail or read a whole document, and does
so only when it needs to, so greetings and follow-ups such as "translate that" are answered at once.

If the user has selected no documents, there are no tools and the model answers from general
knowledge.

LangGraph runs the steps:

    START -> call_model -> END
              ^      |
              |      v
             run_tools
"""

import logging
import operator
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from backend.ai.agents.tools import LIBRARY_TOOLS, ListCall, ReadCall, SearchCall, parse_call
from backend.ai.prompts import load_prompt
from backend.ai.rag.citations import clean_citations, remove_citations
from backend.ai.rag.context import build_context, build_reading, quote
from backend.ai.rag.library import Library, LibraryDocument
from backend.ai.rag.retrieval import RetrievedChunk
from backend.infra.llm import LLMUnavailable, Thought, stream_message

logger = logging.getLogger(__name__)

_MAX_HISTORY_MESSAGES = 10
# Per question. They stop the model from working forever.
_MAX_TOOL_CALLS = 6
_MAX_READS = 2  # Two readings stay below 100,000 tokens, where the price of the model goes up
_MAX_LISTED = 100

SYSTEM_PROMPT = load_prompt("chat")
# Used when there are no documents to look in.
GENERAL_PROMPT = load_prompt("chat_general")


# The steps that the user can follow. Text sent before a step is not part of the answer.
@dataclass(frozen=True)
class Thinking:
    """What the model thought or said before its next step. Short questions often have none."""

    text: str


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
class StepResult:
    """What came out of the search, list or reading that started last."""

    count: int  # Passages, or documents in a list
    filenames: list[str] = field(default_factory=list)  # Where a search found them
    start: int | None = None  # The first passage of a reading
    total: int | None = None  # All passages of the document


@dataclass(frozen=True)
class Token:
    text: str


@dataclass(frozen=True)
class Answer:
    text: str  # [c1] refers to the first chunk
    chunks: list[RetrievedChunk]


class AgentState(TypedDict):
    """What the steps pass on to each other. A step returns only the fields that it changes."""

    messages: Annotated[list[dict], operator.add]  # New messages are added to the earlier ones
    found: list[RetrievedChunk]  # [c1] refers to the first one
    used: int  # Tool calls
    reads: int


@dataclass(frozen=True)
class AgentContext:
    """What the steps may use. The model never sees it, and it is not part of the state."""

    library: Library | None


async def call_model(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    tools = LIBRARY_TOOLS if runtime.context.library else []
    write = runtime.stream_writer
    message: dict = {}
    thought = ""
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
                write(Token(text))
            case _:
                message = part
    if message.get("tool_calls"):
        for text in (thought, message.get("content") or ""):
            if text.strip():
                write(Thinking(text.strip()))
    return {"messages": [message]}


def choose_next_step(state: AgentState, runtime: Runtime[AgentContext]) -> str:
    wants_tools = bool(state["messages"][-1].get("tool_calls"))
    return "run_tools" if wants_tools and _may_use_tools(state, runtime) else END


async def run_tools(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    library, write = runtime.context.library, runtime.stream_writer
    found, used, reads = list(state["found"]), state["used"], state["reads"]
    answers = []
    for call in state["messages"][-1]["tool_calls"]:
        used += 1
        action = parse_call(call) if used <= _MAX_TOOL_CALLS else None
        match action:
            case SearchCall(query, keywords):
                write(Searching(query))
                chunks = await library.search(query, keywords)
                filenames = list(dict.fromkeys(chunk.filename for chunk in chunks))
                write(StepResult(len(chunks), filenames))
                result = _add_new_chunks(found, chunks) if chunks else "No matching passages."
            case ListCall():
                write(Listing())
                documents = await library.list_documents()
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
                    chunks = await library.read(document, start)
                    write(StepResult(len(chunks), start=start, total=document.passage_count))
                    can_continue = reads < _MAX_READS and used < _MAX_TOOL_CALLS
                    result = _describe_reading(document, start, len(chunks), can_continue)
                    if chunks:
                        result += "\n" + _add_new_chunks(found, chunks, is_reading=True)
            case None if used > _MAX_TOOL_CALLS:
                result = "Error: tool limit reached. Answer with what you have."
            case None:
                result = "Error: unknown tool, or arguments that are missing or wrong."
        answers.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return {"messages": answers, "found": found, "used": used, "reads": reads}


def _may_use_tools(state: AgentState, runtime: Runtime[AgentContext]) -> bool:
    return runtime.context.library is not None and state["used"] < _MAX_TOOL_CALLS


def build_graph():
    graph = StateGraph(AgentState, context_schema=AgentContext)
    graph.add_node(call_model)
    graph.add_node(run_tools)
    graph.add_edge(START, "call_model")
    graph.add_conditional_edges("call_model", choose_next_step, ["run_tools", END])
    graph.add_edge("run_tools", "call_model")
    return graph.compile()


_graph = build_graph()


async def run_chat_agent(
    question: str, history: list[dict], library: Library | None
) -> AsyncIterator[Thinking | Searching | Listing | Reading | StepResult | Token | Answer]:
    """Yield progress while working, then one Answer. Without a library, there are no tools."""
    messages = build_messages(question, history, SYSTEM_PROMPT if library else GENERAL_PROMPT)
    state = AgentState(messages=messages, found=[], used=0, reads=0)
    # "custom" is what the steps write, "values" is the whole state after each step.
    async for mode, data in _graph.astream(
        state, context=AgentContext(library), stream_mode=["custom", "values"]
    ):
        if mode == "custom":
            yield data
        else:
            state = data

    text = state["messages"][-1].get("content")
    if not text:
        logger.error("The model returned no text")
        raise LLMUnavailable
    yield Answer(clean_citations(text, len(state["found"])), state["found"])


def build_messages(
    question: str, history: list[dict], system_prompt: str = SYSTEM_PROMPT
) -> list[dict]:
    recent = history[-_MAX_HISTORY_MESSAGES:]
    # Models expect the conversation to open with the user.
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    # The numbers start again with every question, so old ones would point to the wrong passage.
    recent = [
        message | {"content": remove_citations(message["content"])}
        if message["role"] == "assistant"
        else message
        for message in recent
    ]
    return [
        {"role": "system", "content": system_prompt},
        *recent,
        {"role": "user", "content": question},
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


def _add_new_chunks(
    found: list[RetrievedChunk], results: list[RetrievedChunk], *, is_reading: bool = False
) -> str:
    """Remember chunks not seen before and describe them to the model."""
    known = {chunk.id for chunk in found}
    new = [chunk for chunk in results if chunk.id not in known]
    if not new:
        return "Only passages you have already seen."
    first_number = len(found) + 1
    found.extend(new)
    if is_reading:
        return build_reading(new, first_number)
    return build_context(new, first_number)
