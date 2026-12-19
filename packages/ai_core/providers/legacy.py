"""Bridges between the single-prompt v1 world and the chat protocol.

* :class:`LegacyPromptAdapter` lets callers that pass one prompt string
  (the v1 ``LLMService`` and its routes) use any new-protocol provider.
* :class:`V1ProviderAdapter` wraps a v1 provider object (one with
  ``generate(prompt, ...)``) so it can be registered as a new-protocol
  provider. Used only for the deprecated in-process ``local`` provider until
  the llama-server runtime replaces it (migration step M4).

Both are removed with the compatibility layer (migration step M8).
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from .base import (
    ChatMessage,
    ChatResult,
    GenerationParams,
    LLMProvider,
    ProviderCapabilityError,
    ProviderError,
    ProviderHealth,
    StreamEvent,
)


class LegacyPromptAdapter:
    """``generate(prompt)`` on top of a chat provider."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    @staticmethod
    def _params(
        max_tokens: int | None, temperature: float | None, extra: Mapping[str, Any]
    ) -> GenerationParams:
        extra = dict(extra)
        model = extra.pop("model", None)
        return GenerationParams(
            model=model, max_tokens=max_tokens, temperature=temperature, extra=extra
        )

    async def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        **extra: Any,
    ) -> ChatResult:
        return await self.provider.chat(
            [ChatMessage.user(prompt)], params=self._params(max_tokens, temperature, extra)
        )

    async def generate_stream(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        **extra: Any,
    ) -> AsyncIterator[str]:
        """Yield answer text only; reasoning and tool-call events are dropped."""
        async for event in self.provider.chat_stream(
            [ChatMessage.user(prompt)], params=self._params(max_tokens, temperature, extra)
        ):
            if event.type == "token":
                yield event.text
            elif event.type == "error":
                raise ProviderError(event.text or "stream failed")


def _flatten(messages: Sequence[ChatMessage]) -> str:
    """Turn a conversation into one prompt for prompt-only v1 providers."""
    if len(messages) == 1 and messages[0].role == "user":
        return messages[0].content
    return "\n\n".join(f"{m.role.upper()}: {m.content}" for m in messages) + "\n\nASSISTANT:"


class V1ProviderAdapter(LLMProvider):
    """Expose a v1 provider (``generate(prompt, max_tokens, temperature)``) as a chat provider."""

    def __init__(self, v1_provider: Any, *, name: str) -> None:
        self._v1 = v1_provider
        self.name = name
        self.default_model = str(
            getattr(v1_provider, "default_model_name", None)
            or getattr(v1_provider, "default_model", "unknown")
        )

    @staticmethod
    def _kwargs(params: GenerationParams | None) -> dict[str, Any]:
        params = params or GenerationParams()
        kwargs: dict[str, Any] = dict(params.extra)
        if params.max_tokens is not None:
            kwargs["max_tokens"] = params.max_tokens
        if params.temperature is not None:
            kwargs["temperature"] = params.temperature
        return kwargs

    @staticmethod
    def _reject_unsupported(
        tools: Sequence[Mapping[str, Any]] | None, response_format: Mapping[str, Any] | None
    ) -> None:
        if tools or response_format:
            raise ProviderCapabilityError("legacy providers support plain prompts only")

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        self._reject_unsupported(tools, response_format)
        response = await self._v1.generate(_flatten(messages), **self._kwargs(params))
        return ChatResult(
            content=response.content,
            model=response.model,
            finish_reason=getattr(response, "finish_reason", None),
        )

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        self._reject_unsupported(tools, response_format)
        async for chunk in self._v1.generate_stream(_flatten(messages), **self._kwargs(params)):
            yield StreamEvent("token", chunk)
        yield StreamEvent("done")

    async def list_models(self) -> list[str]:
        return list(await self._v1.get_available_models())

    async def health(self) -> ProviderHealth:
        # The v1 local provider's health_check runs inference (defect S7),
        # so report readiness from the loaded model instead of calling it.
        loaded = getattr(self._v1, "model", None) is not None
        return ProviderHealth(loaded, None if loaded else "model not loaded")


__all__ = ["LegacyPromptAdapter", "V1ProviderAdapter"]
