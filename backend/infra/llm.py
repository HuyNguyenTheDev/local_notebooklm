"""Chat model client, through OpenRouter.

`stream_message` is for the chat, where the user reads along. `complete` is for workflows, where
the code needs an answer in a fixed format.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from backend.core.config import get_settings
from backend.infra import openrouter
from backend.infra.tracing import trace_step
from backend.infra.usage import record

logger = logging.getLogger(__name__)

_MAX_OUTPUT_TOKENS = 8000  # Includes the tokens the model spends on thinking


class LLMUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Thought:
    """A piece of the thinking of the model, which is not part of its answer."""

    text: str


async def stream_message(
    messages: list[dict], tools: list[dict], *, allow_tools: bool
) -> AsyncIterator[str | Thought | dict]:
    """Yield text and thoughts as they arrive, then the complete assistant message as a dict."""
    model = get_settings().chat_model
    payload = {
        "model": model,
        "messages": _cache_instructions(messages, model),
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
    generation_id = None
    with trace_step("call_model", "generation", model=model, input=messages) as step:
        try:
            async for chunk in openrouter.stream("/chat/completions", payload):
                usage = chunk.get("usage") or usage
                generation_id = chunk.get("id") or generation_id
                delta = chunk["choices"][0]["delta"] if chunk.get("choices") else {}
                if piece := delta.get("content"):
                    text += piece
                    yield piece
                for part in delta.get("tool_calls") or []:
                    _add_tool_call_part(tool_calls, part)
                for part in delta.get("reasoning_details") or []:
                    _add_reasoning_part(reasoning, part)
                    # Some models only send thoughts that are encrypted. Those have neither field.
                    if piece := part.get("text") or part.get("summary"):
                        yield Thought(piece)
        except (openrouter.OpenRouterError, LookupError, TypeError) as exc:
            logger.exception("LLM request failed")
            raise LLMUnavailable from exc
        finally:
            # Also when the user leaves. The usage comes last, so then only the ID is known.
            if usage or generation_id:
                record("chat", usage, unfinished_id=None if usage else generation_id)
            answer = {"content": text, "tool_calls": list(tool_calls.values())}
            step.update(output=answer, **_describe_usage(usage))

    logger.info(
        "LLM %s used %s input tokens (%s from the cache) and %s output tokens",
        model,
        usage.get("prompt_tokens"),
        (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
        usage.get("completion_tokens"),
    )
    message: dict = {"role": "assistant", "content": text or None}
    if tool_calls:
        message["tool_calls"] = list(tool_calls.values())
    if reasoning:
        # The model needs its own reasoning back to continue after a tool call.
        message["reasoning_details"] = list(reasoning.values())
    yield message


async def complete[T: BaseModel](messages: list[dict], schema: type[T]) -> T:
    """Return the whole answer, in the format of `schema`.

    Only the format is certain. Whether the content makes sense is for the caller to check.
    """
    model = get_settings().chat_model
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": _MAX_OUTPUT_TOKENS,
        "reasoning": {"effort": "low"},
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": schema.__name__,
                "strict": True,
                "schema": schema.model_json_schema(),
            },
        },
        # Some providers of the same model would ignore the format.
        "provider": {"require_parameters": True},
    }
    with trace_step("call_model", "generation", model=model, input=messages) as step:
        try:
            response = await openrouter.post("/chat/completions", payload)
            usage = response.get("usage") or {}
            record("chat", usage)
            content = response["choices"][0]["message"]["content"] or ""
            step.update(output=content, **_describe_usage(usage))
            return schema.model_validate_json(content)
        except (openrouter.OpenRouterError, LookupError, TypeError) as exc:
            logger.exception("LLM request failed")
            raise LLMUnavailable from exc
        except ValidationError as exc:
            # For example an answer that was cut off. The error would quote the documents.
            logger.warning("The model did not answer in the format %s", schema.__name__)
            raise LLMUnavailable from exc


def _cache_instructions(messages: list[dict], model: str) -> list[dict]:
    """Ask the provider to keep the tools and the system prompt for five minutes.

    They are the same in every request, and reading them from the cache costs a tenth. Everything
    after them changes, and writing to the cache costs a quarter more, so the rest is not kept.
    """
    # Other providers cache by themselves or use other settings.
    if not model.startswith("anthropic/") or not messages or messages[0]["role"] != "system":
        return messages
    text = {"type": "text", "text": messages[0]["content"]}
    system = {"role": "system", "content": [text | {"cache_control": {"type": "ephemeral"}}]}
    return [system, *messages[1:]]


def _describe_usage(usage: dict) -> dict:
    """Langfuse adds the numbers up, so each token may be part of only one of them."""
    if not usage:
        return {}
    details = usage.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens") or 0
    written = details.get("cache_write_tokens") or 0
    tokens = {
        "input": (usage.get("prompt_tokens") or 0) - cached - written,
        "cache_read_input_tokens": cached,
        "cache_creation_input_tokens": written,
        "output": usage.get("completion_tokens") or 0,
    }
    return {"usage_details": tokens, "cost_details": {"total": float(usage.get("cost") or 0)}}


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
