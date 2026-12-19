"""v1 configuration module: compatibility shim.

The settings now live in :mod:`packages.shared.config`. This module
re-exports them so existing imports keep working; it is removed in
migration step M8.
"""

from __future__ import annotations

import os

from packages.shared.config import Settings, get_settings, secret_value

__all__ = ["Settings", "get_settings", "validate_required_settings"]


def validate_required_settings() -> list[str]:
    """Return human-readable descriptions of missing required settings."""
    settings = get_settings()
    missing: list[str] = []
    provider = settings.llm_provider

    if provider == "openai" and not (
        secret_value(settings.openai_api_key) or secret_value(settings.llm_api_key)
    ):
        missing.append("OPENAI_API_KEY or LLM_API_KEY")
    elif provider == "anthropic" and not (
        secret_value(settings.anthropic_api_key) or secret_value(settings.llm_api_key)
    ):
        missing.append("ANTHROPIC_API_KEY or LLM_API_KEY")
    elif provider == "local" and not os.path.isfile(settings.local_model_path):
        missing.append(f"Local model file not found: {settings.local_model_path}")

    return missing
