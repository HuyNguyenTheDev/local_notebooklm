"""Chat model client: streams messages, including tool calls, through OpenRouter."""

import logging
from collections.abc import AsyncIterator

from backend.core.config import get_settings
from backend.infra import openrouter
from backend.infra.usage import record

logger = logging.getLogger(__name__)

_MAX_OUTPUT_TOKENS = 8000  # Includes the tokens the model spends on thinking


class LLMUnavailable(Exception):
    pass


async def stream_message(
    messages: list[dict], tools: list[dict], *, allow_tools: bool
) -> AsyncIterator[str | dict]:
    """Yield text as the model writes it, then the complete assistant message as a dict."""
    model = get_settings().chat_model
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": _MAX_OUTPUT_TOKENS,
        # The answer comes from the documents, so long reasoning only adds cost and waiting.
        "reasoning": {"effort": "low"},
    }
    if tools:
        # After a tool call, OpenRouter needs the list even when the model may not call another one.
        payload |= {"tools": tools, "tool_choice": "auto" if allow_tools else "none"}
    text = ""
    tool_calls: dict[int, dict] = {}
    reasoning: dict[int, dict] = {}
    usage: dict = {}
    try:
        async for chunk in openrouter.stream("/chat/completions", payload):
            usage = chunk.get("usage") or usage
            delta = chunk["choices"][0]["delta"] if chunk.get("choices") else {}
            if piece := delta.get("content"):
                text += piece
                yield piece
            for part in delta.get("tool_calls") or []:
                _add_tool_call_part(tool_calls, part)
            for part in delta.get("reasoning_details") or []:
                _add_reasoning_part(reasoning, part)
    except (openrouter.OpenRouterError, LookupError, TypeError) as exc:
        logger.exception("LLM request failed")
        raise LLMUnavailable from exc

    record("chat", usage)
    logger.info(
        "LLM %s used %s input and %s output tokens",
        model,
        usage.get("prompt_tokens"),
        usage.get("completion_tokens"),
    )
    message: dict = {"role": "assistant", "content": text or None}
    if tool_calls:
        message["tool_calls"] = list(tool_calls.values())
    if reasoning:
        # The model needs its own reasoning back to continue after a tool call.
        message["reasoning_details"] = list(reasoning.values())
    yield message


def _add_tool_call_part(tool_calls: dict[int, dict], part: dict) -> None:
    """The first part has the ID and name. Later parts only add to the JSON arguments."""
    call = tool_calls.setdefault(
        part["index"], {"id": "", "type": "function", "function": {"name": "", "arguments": ""}}
    )
    call["id"] = part.get("id") or call["id"]
    for key, value in part.get("function", {}).items():
        call["function"][key] += value or ""


def _add_reasoning_part(reasoning: dict[int, dict], part: dict) -> None:
    detail = reasoning.setdefault(part.get("index", 0), {})
    for key, value in part.items():
        if key in ("text", "summary", "data"):
            detail[key] = (detail.get(key) or "") + (value or "")
        elif value is not None:
            detail[key] = value
