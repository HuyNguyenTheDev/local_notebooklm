"""OpenRouter HTTP client, shared by chat and embeddings. Every failure is an OpenRouterError."""

import json
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager

import httpx

from backend.core.config import get_settings

_BASE_URL = "https://openrouter.ai/api/v1"
_TIMEOUT = httpx.Timeout(90, connect=10)  # While streaming, this limits the wait between chunks


class OpenRouterError(Exception):
    pass


async def post(path: str, payload: dict) -> dict:
    """Send one request and return the whole JSON answer."""
    with _translate_errors():
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(f"{_BASE_URL}{path}", json=payload, headers=_headers())
        response.raise_for_status()
        return _reject_provider_error(response.json())


async def get_generation(generation_id: str) -> dict:
    """Look up what an earlier answer used and cost. This is free."""
    with _translate_errors():
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.get(
                f"{_BASE_URL}/generation", params={"id": generation_id}, headers=_headers()
            )
        response.raise_for_status()
        return _reject_provider_error(response.json())["data"]


async def stream(path: str, payload: dict) -> AsyncIterator[dict]:
    """Send one request and yield each JSON chunk of the answer as it arrives."""
    with _translate_errors():
        async with (
            httpx.AsyncClient(timeout=_TIMEOUT) as client,
            client.stream(
                "POST", f"{_BASE_URL}{path}", json=payload | {"stream": True}, headers=_headers()
            ) as response,
        ):
            if response.is_error:
                await response.aread()  # Load the error message
            response.raise_for_status()

            buffer = b""
            async for data in response.aiter_bytes():
                # A network packet can end in the middle of a line. Keep the rest for later.
                *lines, buffer = (buffer + data).split(b"\n")
                for line in lines:
                    if not line.startswith(b"data: "):
                        continue  # Blank separators and keep-alive comments
                    content = line.removeprefix(b"data: ").strip()
                    if content == b"[DONE]":
                        return
                    yield _reject_provider_error(json.loads(content))
    raise OpenRouterError("The stream ended before the answer was complete")


def _headers() -> dict[str, str]:
    settings = get_settings()
    if not settings.openrouter_api_key:
        raise OpenRouterError("OPENROUTER_API_KEY is not set")
    headers = {"Authorization": f"Bearer {settings.openrouter_api_key}"}
    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url
    if settings.openrouter_site_name:
        headers["X-OpenRouter-Title"] = settings.openrouter_site_name
    return headers


def _reject_provider_error(data: dict) -> dict:
    # A failure at the model provider can arrive with status 200.
    if "error" in data:
        raise OpenRouterError(f"Provider error: {data['error']}")
    return data


@contextmanager
def _translate_errors() -> Iterator[None]:
    try:
        yield
    except httpx.HTTPStatusError as exc:
        body = exc.response.text[:500]
        raise OpenRouterError(f"HTTP {exc.response.status_code}: {body}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise OpenRouterError(f"Request failed: {exc!r}") from exc
