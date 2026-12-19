"""Build the configured provider from :class:`packages.shared.config.Settings`."""

from __future__ import annotations

from packages.shared.config import Settings, secret_value

from .base import LLMProvider
from .mock import MockProvider
from .openai_compatible import LLAMA_SERVER_DEFAULT_URL, OpenAICompatibleProvider

DEFAULT_MODELS = {
    "llama_server": "local-model",  # llama-server serves whatever model it loaded
    "openai": "gpt-4o-mini",
}


class ProviderConfigurationError(ValueError):
    """The settings do not describe a usable provider (for example, a missing key)."""


def build_provider(settings: Settings) -> LLMProvider:
    """Create the provider selected by ``settings.llm_provider``."""
    name = settings.llm_provider

    if name == "mock":
        return MockProvider()

    if name == "llama_server":
        return OpenAICompatibleProvider(
            name=name,
            base_url=settings.llm_base_url or LLAMA_SERVER_DEFAULT_URL,
            api_key=secret_value(settings.llm_api_key),
            default_model=settings.llm_model or DEFAULT_MODELS[name],
            timeout_seconds=settings.llm_timeout_seconds,
            default_max_tokens=settings.llm_max_tokens,
            default_temperature=settings.llm_temperature,
        )

    if name == "openai":
        api_key = secret_value(settings.openai_api_key) or secret_value(settings.llm_api_key)
        if not api_key:
            raise ProviderConfigurationError("openai needs OPENAI_API_KEY or LLM_API_KEY")
        return OpenAICompatibleProvider(
            name=name,
            base_url=settings.llm_base_url,
            api_key=api_key,
            default_model=settings.llm_model or DEFAULT_MODELS[name],
            timeout_seconds=settings.llm_timeout_seconds,
            default_max_tokens=settings.llm_max_tokens,
            default_temperature=settings.llm_temperature,
        )

    if name == "anthropic":
        api_key = secret_value(settings.anthropic_api_key) or secret_value(settings.llm_api_key)
        if not api_key:
            raise ProviderConfigurationError("anthropic needs ANTHROPIC_API_KEY or LLM_API_KEY")
        from .anthropic import DEFAULT_ANTHROPIC_MODEL, AnthropicProvider

        return AnthropicProvider(
            api_key=api_key,
            default_model=settings.llm_model or DEFAULT_ANTHROPIC_MODEL,
            timeout_seconds=settings.llm_timeout_seconds,
            default_max_tokens=settings.llm_max_tokens,
            default_temperature=settings.llm_temperature,
        )

    if name == "local":
        # Deprecated in-process llama-cpp-python provider; replaced by
        # llama_server in migration step M4. Imported lazily because
        # llama-cpp-python is optional.
        from visionforgeai.providers.llm.local import LocalLLMProvider

        from .legacy import V1ProviderAdapter

        return V1ProviderAdapter(
            LocalLLMProvider(
                settings.local_model_path,
                max_tokens=settings.llm_max_tokens,
                temperature=settings.llm_temperature,
            ),
            name=name,
        )

    raise ProviderConfigurationError(f"unsupported provider: {name!r}")


__all__ = ["DEFAULT_MODELS", "ProviderConfigurationError", "build_provider"]
