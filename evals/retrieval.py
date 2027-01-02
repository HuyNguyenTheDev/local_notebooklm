"""Measure how well the search finds the right pages, for each search mode.

`corpus/` has the sample documents and `golden.jsonl` the questions with the pages that answer them.
The query and keywords of each question were written once by the chat agent and then saved, so every
run searches for the same words. Starts its own Qdrant, so your documents are not touched. The
embeddings come from the real model and cost far less than a cent.

Run from the repository root (needs Docker): uv run python -m evals.retrieval
"""

import asyncio
import json
import sys
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, quantiles
from uuid import UUID, uuid4

from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from backend.ai.rag.chunking import searchable_text, split_pages
from backend.ai.rag.retrieval import RetrievedChunk
from backend.core.config import get_settings
from backend.infra import qdrant
from backend.infra.embeddings import embed_texts
from evals.metrics import Page, recall_at_k, reciprocal_rank

ROOT = Path(__file__).parent
# A real paper that only makes the search harder: no question is about it.
NOISE = ROOT.parent / "tests" / "fixtures" / "efficientnet_extract.txt"
TOP_K = 5
WORKSPACE = uuid4()

Search = Callable[[dict], Awaitable[list[UUID]]]


@dataclass(frozen=True)
class Score:
    recall_by_type: dict[str, float]
    recall_at_1: float
    recall: float
    mrr: float
    p95_ms: float
    missed: list[str]


def load_documents() -> dict[str, list[str]]:
    """Return the pages of every document."""
    documents = {
        path.name: path.read_text(encoding="utf-8").split("\n=== page ===\n")
        for path in sorted((ROOT / "corpus").iterdir())
    }
    documents[NOISE.name] = [NOISE.read_text(encoding="utf-8")]
    return documents


def load_questions() -> list[dict]:
    """Return the questions that have an answer. The others are for judging answers, not search."""
    lines = (ROOT / "golden.jsonl").read_text(encoding="utf-8").splitlines()
    return [question for line in lines if (question := json.loads(line))["pages"]]


def pages_of(chunk: RetrievedChunk) -> set[Page]:
    return {(chunk.filename, page) for page in range(chunk.page_start, chunk.page_end + 1)}


async def index_documents() -> dict[UUID, RetrievedChunk]:
    """Fill the index and return every chunk."""
    indexed: dict[UUID, RetrievedChunk] = {}
    collection = await qdrant.create_collection()
    for name, text in load_documents().items():
        chunks = split_pages(text, markdown=name.endswith(".md"))
        texts = [searchable_text(chunk.heading, chunk.content) for chunk in chunks]
        embeddings, _ = await embed_texts(texts)
        entries = []
        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            entry = qdrant.IndexEntry(uuid4(), texts[index], embedding)
            entries.append(entry)
            indexed[entry.chunk_id] = RetrievedChunk(
                entry.chunk_id, chunk.content, name, index, chunk.page_start, chunk.page_end
            )
        await qdrant.replace_document(WORKSPACE, uuid4(), entries, collection)
    await qdrant.switch_to(collection)
    return indexed


async def evaluate(search: Search, questions: list[dict], pages: dict[UUID, set[Page]]) -> Score:
    recalls, first, ranks, times, missed = defaultdict(list), [], [], [], []
    for question in questions:
        started = time.perf_counter()
        found = await search(question)
        times.append((time.perf_counter() - started) * 1000)
        results = [pages[chunk_id] for chunk_id in found]
        relevant = {(document, page) for document, page in question["pages"]}
        recall = recall_at_k(results, relevant, TOP_K)
        recalls[question["type"]].append(recall)
        first.append(recall_at_k(results, relevant, 1))
        ranks.append(reciprocal_rank(results, relevant))
        if recall < 1:
            missed.append(question["id"])
    return Score(
        recall_by_type={kind: mean(values) for kind, values in recalls.items()},
        recall_at_1=mean(first),
        recall=mean(recall for values in recalls.values() for recall in values),
        mrr=mean(ranks),
        p95_ms=quantiles(times, n=20)[-1],
        missed=missed,
    )


async def main() -> None:
    questions = load_questions()
    chunks = await index_documents()
    pages = {chunk_id: pages_of(chunk) for chunk_id, chunk in chunks.items()}
    embeddings, _ = await embed_texts([question["query"] for question in questions])
    for question, embedding in zip(questions, embeddings, strict=True):
        question["embedding"] = embedding

    def search_with(*, vector: bool, words: bool) -> Search:
        return lambda question: qdrant.search(
            WORKSPACE,
            embedding=question["embedding"] if vector else None,
            keywords=question["keywords"] if words else None,
            limit=TOP_K,
        )

    print(f"{len(pages)} chunks, {len(questions)} questions, {get_settings().embed_model}")
    print("The time is for Qdrant only, without the embedding of the question.")
    for mode, search in {
        "vector": search_with(vector=True, words=False),
        "bm25": search_with(vector=False, words=True),
        "hybrid": search_with(vector=True, words=True),
    }.items():
        print_score(mode, await evaluate(search, questions, pages))
    await qdrant.get_client().close()


def print_score(name: str, score: Score) -> None:
    print(
        f"{name:<8} recall@{TOP_K} {score.recall:.3f}  recall@1 {score.recall_at_1:.3f}  "
        f"MRR {score.mrr:.3f}  p95 {score.p95_ms:.0f} ms"
    )
    by_type = (f"{kind} {value:.2f}" for kind, value in score.recall_by_type.items())
    print("        ", "  ".join(by_type))
    print("         missed:", ", ".join(score.missed) or "none")


@contextmanager
def start_qdrant() -> Iterator[None]:
    """Use an empty Qdrant. `index_documents` replaces the whole index, so never run it without."""
    container = DockerContainer("qdrant/qdrant:v1.21.0").with_exposed_ports(6333)
    with container.waiting_for(HttpWaitStrategy(6333, "/readyz")) as server:
        address = f"http://{server.get_container_host_ip()}:{server.get_exposed_port(6333)}"
        get_settings().qdrant_url = address
        qdrant.get_client.cache_clear()
        yield


if __name__ == "__main__":
    # Vietnamese output fails on the default Windows console encoding.
    sys.stdout.reconfigure(encoding="utf-8")
    with start_qdrant():
        asyncio.run(main())
