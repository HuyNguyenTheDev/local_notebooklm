"""Chat agent: the model decides whether a question needs a document search.

There is no separate router. The model gets a search tool and calls it only when it needs to,
so greetings and follow-ups such as "translate that" are answered without a search.

If the user has selected no documents, there is no search tool and the model answers from general
knowledge.
"""

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass

from backend.ai.agents.tools import SEARCH_TOOL
from backend.ai.prompts import load_prompt
from backend.ai.rag.citations import clean_citations, remove_citations
from backend.ai.rag.context import build_context
from backend.ai.rag.retrieval import RetrievedChunk
from backend.infra.llm import LLMUnavailable, stream_message

logger = logging.getLogger(__name__)

_MAX_HISTORY_MESSAGES = 10
_MAX_SEARCHES = 4  # Per question. Stops the model from searching forever.

SYSTEM_PROMPT = load_prompt("chat")
# Used when there is nothing to search in.
GENERAL_PROMPT = load_prompt("chat_general")

# Takes the query and the keywords. The caller fixes the workspace, so the model cannot choose it.
Search = Callable[[str, str], Awaitable[list[RetrievedChunk]]]


@dataclass(frozen=True)
class Searching:
    """A search has started. Text sent before this was a preamble, not part of the answer."""

    query: str


@dataclass(frozen=True)
class Token:
    text: str


@dataclass(frozen=True)
class Answer:
    text: str  # [c1] refers to the first chunk
    chunks: list[RetrievedChunk]


async def run_chat_agent(
    question: str, history: list[dict], search: Search | None
) -> AsyncIterator[Searching | Token | Answer]:
    """Yield progress while working, then one Answer. Without `search`, there is no search tool."""
    messages = build_messages(question, history, SYSTEM_PROMPT if search else GENERAL_PROMPT)
    tools = [SEARCH_TOOL] if search else []
    found: list[RetrievedChunk] = []
    searches = 0
    while True:
        allow_tools = search is not None and searches < _MAX_SEARCHES
        message: dict = {}
        async for part in stream_message(messages, tools, allow_tools=allow_tools):
            if isinstance(part, str):
                yield Token(part)
            else:
                message = part

        calls = message.get("tool_calls", [])
        if not calls or not allow_tools:
            break
        messages.append(message)
        for call in calls:
            searches += 1
            arguments = _parse_arguments(call)
            if arguments is None:
                result = "Error: call search_documents with the text fields query and keywords."
            elif searches > _MAX_SEARCHES:
                result = "Error: search limit reached. Answer with what you have."
            else:
                yield Searching(arguments[0])
                result = _add_new_chunks(found, await search(*arguments))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    if not message.get("content"):
        logger.error("The model returned no text")
        raise LLMUnavailable
    yield Answer(clean_citations(message["content"], len(found)), found)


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


def _parse_arguments(call: dict) -> tuple[str, str] | None:
    """The model writes the arguments, so they can be wrong in any way."""
    if call["function"]["name"] != "search_documents":
        return None
    try:
        arguments = json.loads(call["function"]["arguments"])
        query, keywords = arguments["query"], arguments["keywords"]
    except (ValueError, LookupError, TypeError):
        return None
    if not isinstance(query, str) or not isinstance(keywords, str) or not query.strip():
        return None
    return query, keywords


def _add_new_chunks(found: list[RetrievedChunk], results: list[RetrievedChunk]) -> str:
    """Remember chunks not seen before and describe them to the model."""
    if not results:
        return "No matching passages."
    known = {chunk.id for chunk in found}
    new = [chunk for chunk in results if chunk.id not in known]
    if not new:
        return "Only passages you have already seen."
    first_number = len(found) + 1
    found.extend(new)
    return build_context(new, first_number)
