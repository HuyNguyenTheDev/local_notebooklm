from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from backend.core.config import get_settings


async def check_origin(request: Request) -> None:
    """Stop other websites from sending requests with the user's login cookies (CSRF)."""
    origin = request.headers.get("origin")
    # Reads change nothing, and clients that are not browsers send no Origin header.
    if request.method in {"GET", "HEAD", "OPTIONS"} or origin is None:
        return
    is_same_site = urlsplit(origin).netloc == request.headers.get("host")  # The /docs page
    if not is_same_site and origin not in get_settings().cors_origins:
        raise HTTPException(status_code=403, detail="Origin not allowed")
