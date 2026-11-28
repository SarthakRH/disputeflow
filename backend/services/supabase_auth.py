"""Supabase Auth helpers for FastAPI. Secrets stay in environment variables."""

from __future__ import annotations

from typing import Any

import httpx
from loguru import logger

from backend.core.config import get_settings


class SupabaseAuthError(Exception):
    pass


def supabase_configured(settings: Any = None) -> bool:
    cfg = settings or get_settings()
    return bool((getattr(cfg, "supabase_url", "") or "").strip() and _apikey(cfg))


def _apikey(settings: Any) -> str:
    secret = (getattr(settings, "supabase_secret_key", None) or "").strip()
    publishable = (getattr(settings, "supabase_publishable_key", None) or "").strip()
    if secret and not secret.startswith("your_") and "…" not in secret and "•" not in secret:
        return secret
    if publishable and not publishable.startswith("your_"):
        return publishable
    return ""


def verify_access_token(token: str, settings: Any = None) -> dict[str, Any]:
    """Validate a Supabase user JWT via Auth /user. Raises SupabaseAuthError on failure."""
    cfg = settings or get_settings()
    base = (getattr(cfg, "supabase_url", None) or "").rstrip("/")
    api_key = _apikey(cfg)
    jwt = (token or "").strip()
    if not base or not api_key or not jwt:
        raise SupabaseAuthError("Supabase is not configured")
    url = f"{base}/auth/v1/user"
    headers = {
        "Authorization": f"Bearer {jwt}",
        "apikey": api_key,
    }
    try:
        response = httpx.get(url, headers=headers, timeout=10.0)
    except httpx.RequestError as exc:
        raise SupabaseAuthError("Could not reach Supabase Auth") from exc
    if response.status_code >= 400:
        raise SupabaseAuthError("Invalid Supabase session")
    payload = response.json()
    user_id = payload.get("id")
    if not user_id:
        raise SupabaseAuthError("Invalid Supabase session")
    logger.debug("Supabase user verified")
    return payload
