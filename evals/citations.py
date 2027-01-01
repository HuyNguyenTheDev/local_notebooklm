"""Measure whether the answers cite their sources, and whether the cited pages are the right ones.

Calls the real CHAT_MODEL and EMBED_MODEL for every question in `golden.jsonl` that has an answer.
Starts its own Qdrant, so your documents are not touched.

Run from the repository root (needs Docker): uv run python -m evals.citations
"""

import asyncio
import re
import sys
from uuid import UUID, uuid4

from backend.ai.agents.chat import Answer, Reading, Searching, Token, run_chat_agent
from backend.ai.rag.library import LibraryDocument
from backend.ai.rag.reading import count_passages_to_read
from backend.ai.rag.retrieval import RetrievedChunk
from backend.core.config import get_settings
from backend.infra import qdrant
from backend.infra.embeddings import embed_query
from backend.infra.usage import start_recording
from evals.retrieval import (
    TOP_K,
    WORKSPACE,
    index_documents,
    load_questions,
    pages_of,
    start_qdrant,
)

_PARALLEL_QUESTIONS = 8


class CorpusLibrary:
    """Like `Library`, but without Postgres."""

    def __init__(self, chunks: dict[UUID, RetrievedChunk]) -> None:
        self.chunks = chunks
        self.by_name: dict[str, list[RetrievedChunk]] = {}
        for chunk in chunks.values():
            self.by_name.setdefault(chunk.filename, []).append(chunk)

    async def search(self, query: str, keywords: str) -> list[RetrievedChunk]:
        embedding = await embed_query(query)
        found = await qdrant.search(WORKSPACE, embedding=embedding, keywords=keywords, limit=TOP_K)
        return [self.chunks[chunk_id] for chunk_id in found]

    async def list_documents(self) -> list[LibraryDocument]:
        return [LibraryDocument(uuid4(), name, len(part)) for name, part in self.by_name.items()]

    async def read(self, document: LibraryDocument, start: int) -> list[RetrievedChunk]:
        part = self.by_name[document.filename]
        tokens = [len(chunk.content) // 4 for chunk in part]
        return part[start - 1 :][: count_passages_to_read(tokens, start, 25_000)]


def cited_numbers(text: str) -> set[int]:
    brackets = " ".join(re.findall(r"\[.*?\]", text))
    return {int(number) for number in re.findall(r"\bc(\d+)\b", brackets)}


async def main() -> None:
    calls = start_recording()
    chunks = await index_documents()
    limit = asyncio.Semaphore(_PARALLEL_QUESTIONS)

    library = CorpusLibrary(chunks)

    async def ask(question: str) -> tuple[str, Answer]:
        """Return the answer as the model wrote it, and the one that the user gets."""
        written = ""
        async with limit:
            async for step in run_chat_agent(question, [], library):
                match step:
                    case Searching() | Reading():
                        written = ""
                    case Token(text):
                        written += text
                    case Answer():
                        return written, step
        raise AssertionError("The agent always ends with an answer")

    questions = load_questions()
    results = await asyncio.gather(*(ask(question["question"]) for question in questions))

    cited = right = complete = invented = precise = total = 0
    for question, (written, answer) in zip(questions, results, strict=True):
        relevant = {(document, page) for document, page in question["pages"]}
        sources = [answer.chunks[number - 1] for number in sorted(cited_numbers(answer.text))]
        pages = set().union(*(pages_of(source) for source in sources))
        cited += bool(sources)
        right += bool(pages & relevant)
        complete += relevant <= pages
        invented += max(cited_numbers(written), default=0) > len(answer.chunks)
        precise += sum(bool(pages_of(source) & relevant) for source in sources)
        total += len(sources)
        if not relevant <= pages:
            print(question["id"], question["question"], "->", sorted(pages) or "no citation")

    count = len(questions)
    print(f"{get_settings().chat_model}, {count} questions")
    print(f"answers with a citation          {cited}/{count}")
    print(f"answers that cite a right page   {right}/{count}")
    print(f"answers that cite all of them    {complete}/{count}")
    print(f"citations of a right page        {precise}/{total}")
    print(f"answers with an invented number  {invented}/{count}")
    print(f"cost ${sum(call.cost_usd for call in calls):.3f}")
    await qdrant.get_client().close()


if __name__ == "__main__":
    # Vietnamese output fails on the default Windows console encoding.
    sys.stdout.reconfigure(encoding="utf-8")
    with start_qdrant() as container:
        port = container.get_exposed_port(6333)
        get_settings().qdrant_url = f"http://{container.get_container_host_ip()}:{port}"
        asyncio.run(main())
