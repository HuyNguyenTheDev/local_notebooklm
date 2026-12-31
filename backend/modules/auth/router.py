from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response

from backend.core.config import get_settings
from backend.core.security import ACCESS_TOKEN_LIFETIME, REFRESH_TOKEN_LIFETIME
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.auth.models import User
from backend.modules.auth.schemas import LoginRequest, RegisterRequest, UserPublic
from backend.modules.auth.service import (
    AuthService,
    EmailTaken,
    InvalidCredentials,
    InvalidRefreshToken,
    TokenPair,
)

router = APIRouter(prefix="/auth", tags=["auth"])

AuthServiceDep = Annotated[AuthService, Depends()]
RefreshCookie = Annotated[str | None, Cookie(include_in_schema=False)]

# The browser sends the refresh token only to these endpoints.
_REFRESH_PATH = "/auth"


@router.post("/register", response_model=UserPublic, status_code=201)
async def register(body: RegisterRequest, response: Response, auth: AuthServiceDep) -> User:
    try:
        user, tokens = await auth.register(body.email, body.password)
    except EmailTaken as exc:
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    _set_cookies(response, tokens)
    return user


@router.post("/login", response_model=UserPublic)
async def login(body: LoginRequest, response: Response, auth: AuthServiceDep) -> User:
    try:
        user, tokens = await auth.login(body.email, body.password)
    except InvalidCredentials as exc:
        # The same answer for a wrong email and a wrong password.
        raise HTTPException(status_code=401, detail="Incorrect email or password") from exc
    _set_cookies(response, tokens)
    return user


@router.post("/refresh", status_code=204)
async def refresh(
    response: Response, auth: AuthServiceDep, refresh_token: RefreshCookie = None
) -> None:
    try:
        tokens = await auth.refresh(refresh_token or "")
    except InvalidRefreshToken as exc:
        raise HTTPException(status_code=401, detail="Please log in again") from exc
    _set_cookies(response, tokens)


@router.post("/logout", status_code=204)
async def logout(
    response: Response, auth: AuthServiceDep, refresh_token: RefreshCookie = None
) -> None:
    if refresh_token:
        await auth.logout(refresh_token)
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token", path=_REFRESH_PATH)


@router.get("/me", response_model=UserPublic)
async def get_me(user: CurrentUser) -> User:
    return user


def _set_cookies(response: Response, tokens: TokenPair) -> None:
    # httponly: JavaScript cannot read the tokens, so injected scripts cannot steal them.
    options = {"httponly": True, "samesite": "lax", "secure": get_settings().cookie_secure}
    response.set_cookie(
        "access_token",
        tokens.access,
        max_age=int(ACCESS_TOKEN_LIFETIME.total_seconds()),
        **options,
    )
    response.set_cookie(
        "refresh_token",
        tokens.refresh,
        max_age=int(REFRESH_TOKEN_LIFETIME.total_seconds()),
        path=_REFRESH_PATH,
        **options,
    )
