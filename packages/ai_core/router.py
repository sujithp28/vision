"""ModelRouter: decides which provider serves a role (minimal M2 version).

Today every role maps to one configured provider. Later phases add per-role
choices (e.g. CPU backend for chat, Vulkan backend for long-context work, as
measured in Phase 1), fallbacks and resource checks behind this same API.
"""

from __future__ import annotations

from collections.abc import Mapping

from .providers.base import LLMProvider
from .providers.provider_registry import ProviderRegistry

DEFAULT_ROLE = "chat"


class ModelRouter:
    def __init__(
        self,
        registry: ProviderRegistry,
        routes: Mapping[str, str],
        *,
        default_provider: str | None = None,
    ) -> None:
        self._registry = registry
        self._routes = {role.lower(): name for role, name in routes.items()}
        self._default = default_provider

    def provider_name(self, role: str = DEFAULT_ROLE) -> str:
        name = self._routes.get(role.lower(), self._default)
        if name is None:
            raise LookupError(f"no provider configured for role {role!r}")
        return name

    def route(self, role: str = DEFAULT_ROLE) -> LLMProvider:
        """Return the provider for ``role`` (raises ProviderNotFoundError if unregistered)."""
        provider: LLMProvider = self._registry.get(self.provider_name(role))
        return provider


__all__ = ["DEFAULT_ROLE", "ModelRouter"]
