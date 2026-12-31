"""
services/llm_client.py - LLM client for RAG chat.

POST {LLM_API_URL} with JSON: {"prompt": "...", "systemPrompt": "..."}
"""

from __future__ import annotations

from collections.abc import Iterable

import httpx

from backend.config import LLM_API_KEY, LLM_API_URL

# ==========================================
# LLAMA 3.1 SYSTEM PROMPT (OPTIMIZED)
# ==========================================
# LLaMA 3.1 is optimized for multilingual dialogue and instruction-following
# This prompt is tuned for RAG scenarios with 128k context support
SYSTEM_PROMPT = """Bạn là một trợ lý AI hỏi đáp về IT hỗ trợ các cuộc trò chuyện với tài liệu tham khảo.
Hướng dẫn:
1. Luôn dựa vào Context được cung cấp để trả lời. Context chứa các đoạn văn bản liên quan nhất.
2. Nếu câu trả lời có trong Context: Hãy trích dẫn chi tiết, Nếu câu trả lời không có trong Context: Hãy nói rõ "Tôi không tìm thấy thông tin này trong tài liệu của bạn".
3. Hỗ trợ các ngôn ngữ: Tiếng Việt, Tiếng Anh.
4. Không bao giờ bịa đặt thông tin. Chỉ sử dụng Context + Lịch sử hội thoại.
5. Từ chối các câu hỏi nhạy cảm hoặc không liên quan đến chủ đề IT.
"""


def _build_rag_prompt(question: str, context: str, history: Iterable[dict]) -> str:
    """Build optimized prompt for LLaMA 3.1 (128k context support)."""
    history_text = _build_history(history)
    safe_context = context.strip() if context.strip() else "Không có tài liệu liên quan."

    # LLaMA 3.1 performs better with structured, clear formatting
    return f"""[Context]
{safe_context}
[History]
{history_text}
[Current Question]
{question}
"""


def _build_history(history: Iterable[dict]) -> str:
    """Build conversation history with clear role labels (LLaMA 3.1 format)."""
    lines: list[str] = []
    for message in history:
        role = message.get("role", "")
        content = str(message.get("content", "")).strip()
        if not content:
            continue
        # LLaMA 3.1 responds well to clear role markers
        if role == "user":
            lines.append(f"User: {content}")
        elif role == "assistant":
            lines.append(f"Assistant: {content}")
        else:
            lines.append(f"[{role}]: {content}")

    # Keep the last 3 user-assistant turns to avoid bloating the prompt.
    if lines:
        return "\n".join(lines[-6:])
    return "(Chưa có lịch sử)"


# ==========================================
# CLOUDFLARE LLMs / OPENROUTER / WORKER API
# ==========================================

async def ask_llm(
    question: str,
    context: str,
    history: Iterable[dict] | None = None,
) -> str:
    """Send a RAG prompt to the configured Worker LLM API (Cloudflare/OpenRouter)."""
    if not LLM_API_URL:
        return "Chưa cấu hình LLM_API_URL trong .env."

    prompt = _build_rag_prompt(question=question, context=context, history=history or [])
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = f"Bearer {LLM_API_KEY}"

    try:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                LLM_API_URL,
                headers=headers,
                json={
                    "prompt": prompt,
                    "systemPrompt": SYSTEM_PROMPT,
                },
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        body = exc.response.text[:500] if exc.response is not None else ""
        print(
            "[ERROR] ask_llm worker HTTP error: "
            f"status={exc.response.status_code if exc.response else 'unknown'} body={body}"
        )
        return f"Không thể kết nối tới LLM API: HTTP {exc.response.status_code if exc.response else 'unknown'}"
    except Exception as exc:
        print(f"[ERROR] ask_llm worker request failed: {exc}")
        return f"Không thể kết nối tới LLM API: {exc}"

    return _extract_response(response)


def _extract_response(response: httpx.Response) -> str:
    """Extract response from LLM API."""
    try:
        data = response.json()
    except ValueError:
        return response.text

    if isinstance(data, dict):
        for key in ("response", "answer", "result", "content"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value
        return str(data)

    if isinstance(data, str):
        return data

    return str(data)
