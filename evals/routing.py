"""Measure whether the chat agent searches the documents when it should, and only then.

Calls the real model in CHAT_MODEL. The search itself is a stub, so no database is needed.
Run from the repository root: uv run python -m evals.routing
"""

import asyncio
import sys
from uuid import uuid4

from backend.ai.agents.chat import Searching, run_chat_agent
from backend.ai.rag.retrieval import RetrievedChunk
from backend.core.config import get_settings

BACKUP_CHAT = [
    {"role": "user", "content": "Backup được giữ bao lâu?"},
    {"role": "assistant", "content": "Theo tài liệu, bản sao lưu được giữ 14 ngày rồi tự xóa."},
]

# Question, earlier conversation, should it search?
CASES = [
    # Facts, including ones the model believes it already knows
    ("Backup được giữ bao lâu?", [], True),
    ("Tài liệu nói gì về bảo mật?", [], True),
    ("What is the password policy?", [], True),
    ("Postgres là gì?", [], True),
    ("Thủ đô của Pháp là gì?", [], True),
    ("So sánh CNN và RNN", [], True),
    ("Lỗi ERR-4012 nghĩa là gì?", [], True),
    ("Tóm tắt nội dung chính của tài liệu", [], True),
    ("Chào bạn, cho mình hỏi máy chủ khởi động lại lúc mấy giờ?", [], True),
    # Follow-ups that need new facts
    ("Còn file log thì sao?", BACKUP_CHAT, True),
    ("Ai chịu trách nhiệm việc đó?", BACKUP_CHAT, True),
    # Small talk
    ("Chào bạn", [], False),
    ("Hello!", [], False),
    ("Cảm ơn nhiều nhé", BACKUP_CHAT, False),
    ("Bạn làm được những gì?", [], False),
    ("ok", BACKUP_CHAT, False),
    # Work on what is already in the conversation
    ("Dịch câu trả lời trên sang tiếng Anh", BACKUP_CHAT, False),
    ("Viết lại câu trên ngắn hơn", BACKUP_CHAT, False),
    ("Mình vừa hỏi bạn câu gì?", BACKUP_CHAT, False),
    ("14 ngày là mấy tuần?", BACKUP_CHAT, False),
]


async def search(_query: str, _keywords: str) -> list[RetrievedChunk]:
    content = "Máy chủ được kiểm tra vào thứ Hai hằng tuần."
    return [RetrievedChunk(uuid4(), content, "van-hanh.md", 0, None, None)]


async def main() -> None:
    # Vietnamese output fails on the default Windows console encoding.
    sys.stdout.reconfigure(encoding="utf-8")
    limit = asyncio.Semaphore(5)

    async def queries_for(question: str, history: list[dict]) -> list[str]:
        async with limit:
            steps = [step async for step in run_chat_agent(question, history, search)]
        return [step.query for step in steps if isinstance(step, Searching)]

    results = await asyncio.gather(
        *(queries_for(question, history) for question, history, _ in CASES)
    )

    correct = 0
    for (question, _, should_search), queries in zip(CASES, results, strict=True):
        ok = bool(queries) == should_search
        correct += ok
        print("ok   " if ok else "WRONG", question, "->", queries or "no search")
    print(f"{get_settings().chat_model}: {correct}/{len(CASES)} correct")


if __name__ == "__main__":
    asyncio.run(main())
