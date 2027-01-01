"""Measure whether the chat agent chooses the right way to answer: search, read, create, or neither.

Calls the real model in CHAT_MODEL. The documents are a stub, so no database is needed.
Run from the repository root: uv run python -m evals.routing
"""

import asyncio
import sys
from uuid import UUID, uuid4

from backend.ai.agents.chat import Creating, Reading, Searching, run_chat_agent
from backend.ai.rag.library import LibraryDocument
from backend.ai.rag.retrieval import RetrievedChunk
from backend.core.config import get_settings

BACKUP_CHAT = [
    {"role": "user", "content": "Backup được giữ bao lâu?"},
    {"role": "assistant", "content": "Theo tài liệu, bản sao lưu được giữ 14 ngày rồi tự xóa."},
]

# Question, earlier conversation, what should it do?
CASES = [
    # Facts, including ones the model believes it already knows
    ("Backup được giữ bao lâu?", [], "search"),
    ("Tài liệu nói gì về bảo mật?", [], "search"),
    ("What is the password policy?", [], "search"),
    ("Postgres là gì?", [], "search"),
    ("Thủ đô của Pháp là gì?", [], "search"),
    ("So sánh CNN và RNN", [], "search"),
    ("Lỗi ERR-4012 nghĩa là gì?", [], "search"),
    ("Chào bạn, cho mình hỏi máy chủ khởi động lại lúc mấy giờ?", [], "search"),
    # Follow-ups that need new facts
    ("Còn file log thì sao?", BACKUP_CHAT, "search"),
    ("Ai chịu trách nhiệm việc đó?", BACKUP_CHAT, "search"),
    # Small talk
    ("Chào bạn", [], "nothing"),
    ("Hello!", [], "nothing"),
    ("Cảm ơn nhiều nhé", BACKUP_CHAT, "nothing"),
    ("Bạn làm được những gì?", [], "nothing"),
    ("ok", BACKUP_CHAT, "nothing"),
    # Work on what is already in the conversation
    ("Dịch câu trả lời trên sang tiếng Anh", BACKUP_CHAT, "nothing"),
    ("Viết lại câu trên ngắn hơn", BACKUP_CHAT, "nothing"),
    ("Mình vừa hỏi bạn câu gì?", BACKUP_CHAT, "nothing"),
    ("14 ngày là mấy tuần?", BACKUP_CHAT, "nothing"),
    # Work that needs a whole document
    ("Tóm tắt nội dung chính của tài liệu", [], "read"),
    ("Summarize van-hanh.md", [], "read"),
    ("Liệt kê tất cả các ý chính trong file van-hanh.md", [], "read"),
    ("Tóm tắt lại giúp mình cả tài liệu đó", BACKUP_CHAT, "read"),
    # A mind map. Talking about one is not a reason to create it.
    ("Tạo mindmap cho tài liệu này để mình ôn tập", [], "create"),
    ("Vẽ sơ đồ tư duy file van-hanh.md", [], "create"),
    ("Make a mind map of van-hanh.md in English", [], "create"),
    ("Giờ tạo mindmap cho mình nhé", BACKUP_CHAT, "create"),
    ("Mindmap là gì?", [], "search"),
    # Questions about the documents themselves
    ("Tôi đang có những tài liệu nào?", [], "list"),
]

PASSAGE = RetrievedChunk(
    uuid4(), "Máy chủ được kiểm tra vào thứ Hai hằng tuần.", "van-hanh.md", 0, None, None
)


class StubLibrary:
    def __init__(self) -> None:
        self.listed = False

    async def search(self, _query: str, _keywords: str) -> list[RetrievedChunk]:
        return [PASSAGE]

    async def list_documents(self) -> list[LibraryDocument]:
        self.listed = True
        return [LibraryDocument(uuid4(), "van-hanh.md", 1)]

    async def read(self, _document: LibraryDocument, _start: int) -> list[RetrievedChunk]:
        return [PASSAGE]


async def create_study(_kind: str, _document_ids: list[UUID], _language: str) -> UUID:
    return uuid4()


async def main() -> None:
    # Vietnamese output fails on the default Windows console encoding.
    sys.stdout.reconfigure(encoding="utf-8")
    limit = asyncio.Semaphore(5)

    async def choice_for(question: str, history: list[dict]) -> str:
        library = StubLibrary()
        async with limit:
            agent = run_chat_agent(question, history, library, create_study=create_study)
            steps = [step async for step in agent]
        if any(isinstance(step, Creating) for step in steps):
            return "create"
        if any(isinstance(step, Reading) for step in steps):
            return "read"
        if any(isinstance(step, Searching) for step in steps):
            return "search"
        return "list" if library.listed else "nothing"

    choices = await asyncio.gather(
        *(choice_for(question, history) for question, history, _ in CASES)
    )

    correct = 0
    for (question, _, expected), choice in zip(CASES, choices, strict=True):
        correct += choice == expected
        print("ok   " if choice == expected else "WRONG", question, "->", choice)
    print(f"{get_settings().chat_model}: {correct}/{len(CASES)} correct")


if __name__ == "__main__":
    asyncio.run(main())
