"""LLM Provider Implementations.

This module contains concrete implementations of the LLMProvider interface
for various LLM providers.
"""

from typing import Any

from .base import LLMProvider
from .openai import OpenAIProvider
from .anthropic import AnthropicProvider


def get_provider(provider_name: str, api_key: str, **kwargs: Any) -> LLMProvider:
    """Factory function to get an LLM provider instance.

    Args:
        provider_name: Name of the provider ("openai", "anthropic", "mock", "local")
        api_key: API key for the provider (ignored for local provider)
        **kwargs: Additional provider-specific configuration

    Returns:
        LLMProvider: An instance of the requested provider

    Raises:
        ValueError: If the provider name is not supported
    """
    provider_name = provider_name.lower()
    if provider_name == "openai":
        return OpenAIProvider(api_key, **kwargs)
    elif provider_name == "anthropic":
        return AnthropicProvider(api_key, **kwargs)
    elif provider_name == "mock":
        from visionforgeai.providers.llm_mock import get_provider as get_mock_provider

        return get_mock_provider(provider_name, api_key, **kwargs)
    elif provider_name == "local":
        # For local provider, we expect model_path in kwargs
        model_path = kwargs.pop("model_path", None)
        if model_path is None:
            raise ValueError("model_path must be provided for local provider")
        # Imported lazily: llama-cpp-python is optional and needs a C++ toolchain
        # on Windows, so it must not be required just to start the application.
        from .local import LocalLLMProvider

        return LocalLLMProvider(model_path, **kwargs)
    else:
        raise ValueError(f"Unsupported provider: {provider_name}")


__all__ = ["LLMProvider", "OpenAIProvider", "AnthropicProvider", "get_provider"]
