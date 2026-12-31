"""OpenRouter HTTP client, shared by chat and embeddings."""

import httpx

from backend.core.config import get_settings

_BASE_URL = "https://openrouter.ai/api/v1"


class OpenRouterError(Exception):
    pass


async def post(path: str, payload: dict, timeout: float) -> dict:  # noqa: ASYNC109
    """Send one request and return the JSON answer. Every failure raises OpenRouterError."""
    settings = get_settings()
    if not settings.openrouter_api_key:
        raise OpenRouterError("OPENROUTER_API_KEY is not set")

    headers = {"Authorization": f"Bearer {settings.openrouter_api_key}"}
    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url
    if settings.openrouter_site_name:
        headers["X-OpenRouter-Title"] = settings.openrouter_site_name

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"{_BASE_URL}{path}", json=payload, headers=headers)
            response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as exc:
        body = exc.response.text[:500]
        raise OpenRouterError(f"HTTP {exc.response.status_code}: {body}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise OpenRouterError(f"Request failed: {exc!r}") from exc

    # A failure at the model provider can arrive with status 200.
    if "error" in data:
        raise OpenRouterError(f"Provider error: {data['error']}")
    return data
