"""Chat model client: answers questions through OpenRouter."""

import logging

from backend.core.config import get_settings
from backend.infra import openrouter

logger = logging.getLogger(__name__)

_MAX_HISTORY_MESSAGES = 10
_MAX_OUTPUT_TOKENS = 8000  # Includes the tokens the model spends on thinking

SYSTEM_PROMPT = """Bạn là một trợ lý AI hỏi đáp về IT hỗ trợ các cuộc trò chuyện với tài liệu tham khảo.
Hướng dẫn:
1. Luôn dựa vào Context được cung cấp để trả lời. Context chứa các đoạn văn bản liên quan nhất.
2. Nếu câu trả lời có trong Context: Hãy trích dẫn chi tiết, Nếu câu trả lời không có trong Context: Hãy nói rõ "Tôi không tìm thấy thông tin này trong tài liệu của bạn".
3. Hỗ trợ các ngôn ngữ: Tiếng Việt, Tiếng Anh.
4. Không bao giờ bịa đặt thông tin. Chỉ sử dụng Context + Lịch sử hội thoại.
5. Từ chối các câu hỏi nhạy cảm hoặc không liên quan đến chủ đề IT.
"""


class LLMUnavailable(Exception):
    pass


async def ask_llm(question: str, context: str, history: list[dict]) -> str:
    """Answer a question from the given context and the recent conversation."""
    settings = get_settings()
    payload = {
        "model": settings.chat_model,
        "messages": build_messages(question, context, history),
        "max_tokens": _MAX_OUTPUT_TOKENS,
        # The answer is already in the context, so long reasoning only adds cost and waiting.
        "reasoning": {"effort": "low"},
    }
    try:
        data = await openrouter.post("/chat/completions", payload, timeout=90)
        answer = data["choices"][0]["message"]["content"]
    except (openrouter.OpenRouterError, LookupError, TypeError) as exc:
        logger.exception("LLM request failed")
        raise LLMUnavailable from exc
    if not answer:
        logger.error("LLM returned no text: %s", data["choices"][0].get("finish_reason"))
        raise LLMUnavailable

    usage = data.get("usage") or {}
    logger.info(
        "LLM %s used %s input and %s output tokens",
        settings.chat_model,
        usage.get("prompt_tokens"),
        usage.get("completion_tokens"),
    )
    return answer


def build_messages(question: str, context: str, history: list[dict]) -> list[dict]:
    recent = history[-_MAX_HISTORY_MESSAGES:]
    # Models expect the conversation to open with the user.
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        *recent,
        {"role": "user", "content": f"[Context]\n{context}\n\n[Question]\n{question}"},
    ]
