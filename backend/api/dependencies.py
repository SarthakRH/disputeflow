"""Auth and request dependencies."""

from __future__ import annotations

import hmac
import time
from collections import defaultdict

from fastapi import Header, HTTPException, WebSocket, status

from backend.core.config import get_settings
from backend.services.supabase_auth import SupabaseAuthError, supabase_configured, verify_access_token


_hits: dict[str, list[float]] = defaultdict(list)


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> str:
    settings = get_settings()
    if x_api_key:
        expected = settings.api_key
        if len(x_api_key) == len(expected) and hmac.compare_digest(x_api_key, expected):
            _enforce_rate_limit(x_api_key)
            return x_api_key
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    bearer = _bearer_token(authorization)
    if bearer and supabase_configured(settings):
        try:
            user = verify_access_token(bearer, settings)
        except SupabaseAuthError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key") from exc
        subject = str(user.get("id") or "supabase")
        _enforce_rate_limit(subject)
        return subject
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")


def _enforce_rate_limit(key: str) -> None:
    now = time.time()
    window = 60
    limit = get_settings().rate_limit_per_minute
    recent = [ts for ts in _hits[key] if now - ts < window]
    if len(recent) >= limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    recent.append(now)
    _hits[key] = recent


async def authenticate_websocket(websocket: WebSocket) -> str:
    settings = get_settings()
    token = websocket.query_params.get("api_key") or websocket.headers.get("x-api-key")
    if token and hmac.compare_digest(token, settings.api_key):
        await websocket.accept()
        return token
    bearer = websocket.query_params.get("access_token") or _bearer_token(websocket.headers.get("authorization"))
    if bearer and supabase_configured(settings):
        try:
            user = verify_access_token(bearer, settings)
        except SupabaseAuthError:
            await websocket.close(code=4401)
            raise HTTPException(status_code=401, detail="Invalid API key")
        await websocket.accept()
        return str(user.get("id") or "supabase")
    await websocket.close(code=4401)
    raise HTTPException(status_code=401, detail="Invalid API key")


def _bearer_token(header: str | None) -> str:
    if not header:
        return ""
    scheme, _, remainder = header.partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return remainder.strip()
