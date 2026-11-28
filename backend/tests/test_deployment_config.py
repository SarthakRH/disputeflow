from sqlalchemy.engine import make_url
import pytest

from backend.core.config import Settings


def test_production_heuristic_requires_explicit_demo_mode():
    values = dict(_env_file=None, app_env="production", database_url="postgresql://example:example@db.example.com/postgres", secret_key="s" * 32, api_key="k" * 32, allow_heuristic_model=True)
    with pytest.raises(ValueError):
        Settings(**values, demo_mode=False)
    settings = Settings(**values, demo_mode=True)
    assert settings.demo_mode
    assert not settings.auto_approve_human_review


def test_environment_line_breaks_are_removed():
    settings = Settings(_env_file=None, app_env="test\r\n", llm_provider="openrouter\r\n", allow_heuristic_model="false\r\n", dispute_source="github\r\n")
    assert settings.app_env == "test"
    assert not settings.allow_heuristic_model


def test_database_password_is_encoded_without_changing_it():
    password = "example@pass#word"
    settings = Settings(_env_file=None, app_env="test", database_url=f"postgresql://postgres.project:{password}@db.example.com:6543/postgres")
    url = make_url(settings.async_database_url)
    assert url.password == password
    assert url.host == "db.example.com"
    # Existing URL encoding must not be encoded a second time.
    again = Settings(_env_file=None, app_env="test", database_url=settings.database_url)
    assert again.database_url == settings.database_url
