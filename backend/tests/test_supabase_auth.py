from types import SimpleNamespace

from backend.services.supabase_auth import supabase_configured, verify_access_token, SupabaseAuthError


def test_supabase_unconfigured_without_url():
    settings = SimpleNamespace(
        supabase_url="",
        supabase_publishable_key="",
        supabase_secret_key="",
    )
    assert supabase_configured(settings) is False


def test_verify_access_token_requires_config():
    settings = SimpleNamespace(
        supabase_url="",
        supabase_publishable_key="",
        supabase_secret_key="",
    )
    try:
        verify_access_token("token", settings)
        raise AssertionError("expected SupabaseAuthError")
    except SupabaseAuthError:
        pass
