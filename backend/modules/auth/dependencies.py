from typing import Annotated

from fastapi import Cookie, Depends, HTTPException

from backend.core.security import read_access_token
from backend.modules.auth.models import User
from backend.modules.auth.repository import AuthRepository


async def get_current_user(
    auth: Annotated[AuthRepository, Depends()],
    access_token: Annotated[str | None, Cookie(include_in_schema=False)] = None,
) -> User:
    user_id = read_access_token(access_token) if access_token else None
    # Loading the user also locks out accounts deleted after the token was issued.
    user = await auth.get_user(user_id) if user_id else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
