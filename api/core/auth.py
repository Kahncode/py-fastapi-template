"""Authentication dependency for API endpoints: `Authorization: Bearer <api key>`, with the keys of `api_keys`."""

from hmac import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api.core.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)


async def authorize_api_key(bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]) -> None:
    supplied = bearer.credentials.encode() if bearer else b""
    # Compare with every key, in constant time, so the response time tells nothing about them
    matches = [compare_digest(supplied, key.get_secret_value().encode()) for key in get_settings().api_keys]
    if not any(matches):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Missing or invalid API key", headers={"WWW-Authenticate": "Bearer"}
        )
