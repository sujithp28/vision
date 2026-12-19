"""The single VisionForge configuration (migration step M2, defect B9).

Settings are read, highest priority first, from:

1. arguments passed to ``Settings(...)``;
2. ``VISIONFORGE_*`` environment variables, then the same keys in ``.env``;
3. legacy unprefixed variables (``LLM_PROVIDER``, ``API_HOST``...), then the
   same keys in ``.env``. Deprecated; kept so existing setups keep working
   until the compatibility layer is removed (migration step M8).

Defaults are safe for a single-user local install: the API listens on the
loopback interface only, and binding to any other interface requires an
access token.
"""

from __future__ import annotations

import ipaddress
import logging
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    EnvSettingsSource,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

logger = logging.getLogger(__name__)

ENV_PREFIX = "VISIONFORGE_"
ENVIRONMENTS = ("development", "staging", "production", "test")
LLM_PROVIDERS = ("llama_server", "openai", "anthropic", "mock", "local")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

# Value shipped in the old .env.example. Never a real secret.
_PLACEHOLDER_SECRETS = frozenset({"your-secret-key-here", "changeme", ""})


def is_loopback_host(host: str) -> bool:
    """Return True if ``host`` only accepts connections from this machine."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "VisionForge AI"
    app_version: str = "0.2.0.dev0"
    debug: bool = False
    environment: str = "development"

    # Data
    data_dir: Path = Field(
        default_factory=lambda: Path.home() / ".visionforge",
        description="Where VisionForge keeps its database, models and logs.",
    )
    database_url: str = "sqlite:///./visionforge.db"
    database_echo: bool = False

    # HTTP API
    api_host: str = Field(
        default="127.0.0.1",
        description="Interface to listen on. Non-loopback values require auth_token.",
    )
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_reload: bool = False
    api_workers: int = Field(default=1, ge=1)
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://127.0.0.1:8000", "http://localhost:8000"],
        description="Browser origins allowed to call the API. '*' is rejected.",
    )
    allowed_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost"],
        description="Accepted Host headers (protects against DNS rebinding).",
    )
    auth_token: SecretStr | None = Field(
        default=None,
        description="Bearer token required on /api/ routes. Mandatory when "
        "api_host is not a loopback address.",
    )
    secret_key: SecretStr | None = None

    # LLM
    llm_provider: str = Field(
        default="llama_server",
        description="One of: " + ", ".join(LLM_PROVIDERS),
    )
    llm_model: str | None = Field(
        default=None, description="Model name; each provider has its own default."
    )
    llm_base_url: str | None = Field(
        default=None,
        description="OpenAI-compatible endpoint. Default for llama_server: "
        "http://127.0.0.1:8080/v1",
    )
    llm_api_key: SecretStr | None = None
    llm_max_tokens: int = Field(default=2000, ge=1)
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    llm_timeout_seconds: float = Field(default=300.0, gt=0)
    local_model_path: str = Field(
        default="./models/model.gguf",
        description="GGUF file for the deprecated in-process 'local' provider.",
    )
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    # Logging
    log_level: str = "INFO"
    log_format: str = Field(default="text", description="'text' or 'json'")

    # ----- Sources ----- #

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        legacy_env = EnvSettingsSource(settings_cls, env_prefix="")
        legacy_dotenv = DotEnvSettingsSource(settings_cls, env_prefix="")
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            legacy_env,
            legacy_dotenv,
            file_secret_settings,
        )

    # ----- Field validation ----- #

    @field_validator("environment")
    @classmethod
    def _check_environment(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in ENVIRONMENTS:
            raise ValueError(f"environment must be one of {ENVIRONMENTS}")
        return value

    @field_validator("llm_provider")
    @classmethod
    def _check_provider(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in LLM_PROVIDERS:
            raise ValueError(f"llm_provider must be one of {LLM_PROVIDERS}")
        return value

    @field_validator("log_level")
    @classmethod
    def _check_log_level(cls, value: str) -> str:
        value = value.strip().upper()
        if value not in LOG_LEVELS:
            raise ValueError(f"log_level must be one of {LOG_LEVELS}")
        return value

    @field_validator("cors_origins", "allowed_hosts", mode="before")
    @classmethod
    def _split_csv(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard_origin(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError(
                "cors_origins must list explicit origins; '*' would let any "
                "website call this API from a visitor's browser"
            )
        return value

    @field_validator("secret_key", "auth_token", mode="before")
    @classmethod
    def _drop_placeholder_secret(cls, value: Any) -> Any:
        raw = value.get_secret_value() if isinstance(value, SecretStr) else value
        if raw is None or (isinstance(raw, str) and raw.strip() in _PLACEHOLDER_SECRETS):
            if raw:
                logger.warning("Ignoring placeholder secret value from configuration")
            return None
        return value

    @field_validator("auth_token")
    @classmethod
    def _check_token_strength(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("auth_token must be at least 32 characters")
        return value

    @model_validator(mode="after")
    def _check_exposure(self) -> Settings:
        if not is_loopback_host(self.api_host) and self.auth_token is None:
            raise ValueError(
                f"api_host={self.api_host!r} accepts connections from other "
                "machines; set VISIONFORGE_AUTH_TOKEN (32+ characters) or use "
                "127.0.0.1"
            )
        if self.is_production and self.debug:
            raise ValueError("debug must be off in production")
        return self

    # ----- Derived values ----- #

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_test(self) -> bool:
        return self.environment == "test"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached; call ``cache_clear`` in tests)."""
    return Settings()


def secret_value(secret: SecretStr | None) -> str | None:
    """Unwrap an optional secret."""
    return secret.get_secret_value() if secret is not None else None


__all__ = [
    "ENVIRONMENTS",
    "LLM_PROVIDERS",
    "Settings",
    "get_settings",
    "is_loopback_host",
    "secret_value",
]
