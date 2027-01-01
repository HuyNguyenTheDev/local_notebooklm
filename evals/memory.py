"""Measure whether the chat agent uses what it remembers, and looks up what it does not.

Calls the real CHAT_MODEL and EMBED_MODEL. Starts its own Qdrant, so your documents are not touched.

Every chat has four questions: a summary of a document, a detail from the same document, a thank
you, and a detail from another document.

Run from the repository root (needs Docker): uv run python -m evals.memory
"""

import asyncio
import sys
from dataclasses import dataclass
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from backend.ai.agents.chat import Answer, Reading, Searching, run_chat_agent
from backend.ai.rag.citations import cited_numbers
from backend.core.config import get_settings
from backend.infra import qdrant
from backend.infra.usage import start_recording
from evals.citations import CorpusLibrary
from evals.retrieval import index_documents, load_questions, pages_of, start_qdrant

_PARALLEL_CHATS = 5
_CHATS_PER_DOCUMENT = 3


@dataclass
class Turn:
    question: str
    answer: str
    looked_up: bool
    sources: set  # The cited pages
    cost: float


async def main() -> None:
    start_recording()
    library = CorpusLibrary(await index_documents())
    limit = asyncio.Semaphore(_PARALLEL_CHATS)

    async def chat(filename: str, detail: dict, other: dict) -> list[Turn]:
        checkpointer, session_id = InMemorySaver(), uuid4()
        history, turns = [], []
        questions = [f"Tóm tắt {filename}", detail["question"], "Cảm ơn bạn", other["question"]]
        async with limit:
            for question in questions:
                calls = start_recording()
                agent = run_chat_agent(
                    question, history, library, checkpointer=checkpointer, session_id=session_id
                )
                steps = [step async for step in agent]
                answer: Answer = steps[-1]
                cited = [answer.chunks[number - 1] for number in cited_numbers(answer.text)]
                looked_up = any(isinstance(step, Searching | Reading) for step in steps)
                pages = set().union(*(pages_of(chunk) for chunk in cited))
                turns.append(
                    Turn(
                        question,
                        answer.text,
                        looked_up,
                        pages,
                        sum(call.cost_usd for call in calls),
                    )
                )
                history += [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer.text},
                ]
        return turns

    by_document: dict[str, list[dict]] = {}
    for question in load_questions():
        if len(question["pages"]) == 1:
            by_document.setdefault(question["pages"][0][0], []).append(question)
    names = list(by_document)
    cases = [
        (name, by_document[name][n], by_document[names[(i + 1) % len(names)]][n])
        for i, name in enumerate(names)
        for n in range(_CHATS_PER_DOCUMENT)
    ]
    chats = await asyncio.gather(*(chat(*case) for case in cases))

    from_memory = same_right = thanks_quiet = other_found = other_right = 0
    for (_, detail, other), (_, same, thanks, new) in zip(cases, chats, strict=True):
        from_memory += not same.looked_up
        same_right += tuple(detail["pages"][0]) in same.sources
        quiet = not thanks.looked_up and not thanks.sources
        thanks_quiet += quiet
        other_found += new.looked_up
        other_right += tuple(other["pages"][0]) in new.sources
        if same.looked_up or tuple(detail["pages"][0]) not in same.sources:
            print("SAME ", same)
        if not new.looked_up or tuple(other["pages"][0]) not in new.sources:
            print("OTHER", new)
        if not quiet:
            print("THANKS", thanks)

    count = len(chats)
    print(f"{get_settings().chat_model}, {count} chats")
    print(f"same document: answered from memory      {from_memory}/{count}")
    print(f"same document: cites the right page      {same_right}/{count}")
    print(f"thank you: no lookup, no sources         {thanks_quiet}/{count}")
    print(f"other document: looked up                {other_found}/{count}")
    print(f"other document: cites the right page     {other_right}/{count}")
    for place, name in enumerate(["summary", "same document", "thank you", "other document"]):
        average = sum(turns[place].cost for turns in chats) / count
        print(f"average cost, {name:<26} ${average:.5f}")
    await qdrant.get_client().close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with start_qdrant():
        asyncio.run(main())
