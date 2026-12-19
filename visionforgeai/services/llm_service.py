"""LLM service used by the v1 routes.

Since migration step M2 this is a thin layer over the new stack:
``build_provider`` (from settings) -> ``ProviderRegistry`` -> ``ModelRouter``
-> ``LegacyPromptAdapter``. The public methods keep their v1 signatures so
the v1 endpoints and their characterization tests are unchanged.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import Any

from packages.ai_core.providers.factory import build_provider
from packages.ai_core.providers.legacy import LegacyPromptAdapter
from packages.ai_core.providers.provider_registry import ProviderRegistry
from packages.ai_core.router import DEFAULT_ROLE, ModelRouter
from packages.shared.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMService:
    """Generate text with the configured provider."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._registry = ProviderRegistry()
        self._router = ModelRouter(self._registry, {DEFAULT_ROLE: self.settings.llm_provider})
        self._adapter: LegacyPromptAdapter | None = None

    def _get_adapter(self) -> LegacyPromptAdapter:
        """Create and register the provider on first use."""
        if self._adapter is None:
            name = self.settings.llm_provider
            if name not in self._registry:
                self._registry.register(name, build_provider(self.settings))
                logger.info("Initialized LLM provider: %s", name)
            self._adapter = LegacyPromptAdapter(self._router.route(DEFAULT_ROLE))
        return self._adapter

    def _defaults(
        self, max_tokens: int | None, temperature: float | None
    ) -> tuple[int, float]:
        # `is None`, not `or`: a requested temperature of 0.0 is valid and
        # must not be replaced by the default.
        return (
            self.settings.llm_max_tokens if max_tokens is None else max_tokens,
            self.settings.llm_temperature if temperature is None else temperature,
        )

    async def generate_text(
        self,
        prompt: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
        **kwargs: Any,
    ) -> str:
        max_tokens, temperature = self._defaults(max_tokens, temperature)
        result = await self._get_adapter().generate(
            prompt, max_tokens=max_tokens, temperature=temperature, **kwargs
        )
        return result.content

    async def generate_text_stream(
        self,
        prompt: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        max_tokens, temperature = self._defaults(max_tokens, temperature)
        async for chunk in self._get_adapter().generate_stream(
            prompt, max_tokens=max_tokens, temperature=temperature, **kwargs
        ):
            yield chunk

    async def get_available_models(self) -> list[str]:
        return await self._get_adapter().provider.list_models()

    async def health_check(self) -> bool:
        """Cheap readiness check; never runs inference."""
        try:
            health = await self._get_adapter().provider.health()
        except Exception:
            logger.exception("LLM provider health check failed")
            return False
        if not health.healthy:
            logger.warning("LLM provider unhealthy: %s", health.detail)
        return health.healthy

    def get_provider_info(self) -> dict[str, Any]:
        if self._adapter is None:
            return {"provider": None, "status": "not_initialized"}
        provider = self._adapter.provider
        return {
            "provider": provider.name,
            "model": provider.default_model,
            "status": "initialized",
        }

    async def aclose(self) -> None:
        for provider in self._registry.all():
            await provider.aclose()


_llm_service: LLMService | None = None


def get_llm_service() -> LLMService:
    """Return the process-wide service (FastAPI dependency)."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


def reset_llm_service() -> None:
    """Forget the process-wide service (tests and settings reloads)."""
    global _llm_service
    _llm_service = None
