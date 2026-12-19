"""Tests for the single Settings class (M2 / security defects S1, S2, S5, S10)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from packages.shared.config import Settings, is_loopback_host

TOKEN = "t" * 40


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # No .env file from the developer's checkout, no variables from conftest.
    monkeypatch.chdir(tmp_path)
    for key in ("ENVIRONMENT", "LLM_PROVIDER", "LLM_API_KEY", "DATABASE_URL", "SECRET_KEY"):
        monkeypatch.delenv(key, raising=False)


def test_defaults_listen_on_loopback_only() -> None:
    settings = Settings()
    assert settings.api_host == "127.0.0.1"
    assert "*" not in settings.cors_origins
    assert settings.llm_provider == "llama_server"


def test_prefixed_variable_wins_over_legacy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("VISIONFORGE_LLM_PROVIDER", "mock")
    assert Settings().llm_provider == "mock"


def test_legacy_variable_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    assert Settings().llm_provider == "anthropic"


def test_legacy_dotenv_file_is_read(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("LLM_PROVIDER=mock\nAPI_PORT=9001\n", encoding="utf-8")
    settings = Settings()
    assert settings.llm_provider == "mock"
    assert settings.api_port == 9001


def test_wildcard_cors_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ValidationError, match="explicit origins"):
        Settings()


def test_cors_accepts_comma_separated_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIONFORGE_CORS_ORIGINS", "http://a.test, http://b.test")
    assert Settings().cors_origins == ["http://a.test", "http://b.test"]


def test_network_bind_without_token_is_rejected() -> None:
    with pytest.raises(ValidationError, match="AUTH_TOKEN"):
        Settings(api_host="0.0.0.0")


def test_network_bind_with_strong_token_is_allowed() -> None:
    settings = Settings(api_host="0.0.0.0", auth_token=TOKEN)
    assert settings.auth_token is not None


def test_short_token_is_rejected() -> None:
    with pytest.raises(ValidationError, match="32 characters"):
        Settings(auth_token="short")


def test_placeholder_secret_key_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "your-secret-key-here")
    assert Settings().secret_key is None


def test_secrets_are_hidden_in_repr() -> None:
    settings = Settings(openai_api_key="sk-very-secret-value")
    assert "sk-very-secret-value" not in repr(settings)


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ValidationError, match="llm_provider"):
        Settings(llm_provider="gpt-local")


def test_debug_is_refused_in_production() -> None:
    with pytest.raises(ValidationError, match="debug"):
        Settings(environment="production", debug=True)


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("127.0.0.53", True),
        ("::1", True),
        ("localhost", True),
        ("0.0.0.0", False),
        ("192.168.1.10", False),
        ("example.com", False),
    ],
)
def test_is_loopback_host(host: str, expected: bool) -> None:
    assert is_loopback_host(host) is expected
