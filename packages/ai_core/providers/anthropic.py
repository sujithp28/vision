"""Optional cloud adapter for Anthropic's Messages API.

Cloud providers are opt-in; nothing in VisionForge requires them. Tool use
and structured output are not wired up yet (they arrive with the tool
system in Phase 4), so requests that need them fail with
:class:`ProviderCapabilityError` instead of silently ignoring them.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

import anthropic
from anthropic import AsyncAnthropic

from .base import (
    ChatMessage,
    ChatResult,
    GenerationParams,
    LLMProvider,
    ProviderCapabilityError,
    ProviderError,
    ProviderHealth,
    StreamEvent,
    Usage,
)

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
_DEFAULT_MAX_TOKENS = 2000
_HEALTH_TIMEOUT_SECONDS = 5.0


def _safe_error(exc: Exception) -> ProviderError:
    status = getattr(exc, "status_code", None)
    suffix = f" (HTTP {status})" if status else ""
    return ProviderError(f"anthropic request failed: {type(exc).__name__}{suffix}")


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = DEFAULT_ANTHROPIC_MODEL,
        timeout_seconds: float = 300.0,
        default_max_tokens: int = _DEFAULT_MAX_TOKENS,
        default_temperature: float | None = None,
        http_client: Any = None,  # an httpx2.AsyncClient, the SDK's HTTP library
    ) -> None:
        self.default_model = default_model
        self._default_max_tokens = default_max_tokens
        self._default_temperature = default_temperature
        self._client = AsyncAnthropic(
            api_key=api_key, timeout=timeout_seconds, http_client=http_client
        )

    def _request(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[Mapping[str, Any]] | None,
        response_format: Mapping[str, Any] | None,
        params: GenerationParams | None,
    ) -> dict[str, Any]:
        if tools or response_format:
            raise ProviderCapabilityError(
                "tools and response_format are not supported by the anthropic adapter yet"
            )
        params = params or GenerationParams()
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        request: dict[str, Any] = {
            "model": params.model or self.default_model,
            "max_tokens": params.max_tokens or self._default_max_tokens,
            "messages": [
                {"role": m.role, "content": m.content}
                for m in messages
                if m.role in ("user", "assistant")
            ],
        }
        temperature = (
            params.temperature if params.temperature is not None else self._default_temperature
        )
        if temperature is not None:
            request["temperature"] = temperature
        if system:
            request["system"] = system
        if params.extra:
            request["extra_body"] = dict(params.extra)
        return request

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        request = self._request(messages, tools, response_format, params)
        try:
            response = await self._client.messages.create(**request)
        except anthropic.AnthropicError as exc:
            raise _safe_error(exc) from exc
        text = "".join(block.text for block in response.content if block.type == "text")
        return ChatResult(
            content=text,
            model=response.model,
            finish_reason=response.stop_reason,
            usage=Usage(response.usage.input_tokens, response.usage.output_tokens),
        )

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        request = self._request(messages, tools, response_format, params)
        finish_reason: str | None = None
        try:
            async with self._client.messages.stream(**request) as stream:
                async for text in stream.text_stream:
                    yield StreamEvent("token", text)
                final = await stream.get_final_message()
                finish_reason = final.stop_reason
        except anthropic.AnthropicError as exc:
            raise _safe_error(exc) from exc
        yield StreamEvent("done", data={"finish_reason": finish_reason})

    async def list_models(self) -> list[str]:
        try:
            page = await self._client.models.list()
        except anthropic.AnthropicError as exc:
            raise _safe_error(exc) from exc
        return [model.id for model in page.data]

    async def health(self) -> ProviderHealth:
        try:
            await self._client.with_options(
                timeout=_HEALTH_TIMEOUT_SECONDS, max_retries=0
            ).models.list(limit=1)
        except anthropic.AnthropicError as exc:
            return ProviderHealth(False, str(_safe_error(exc)))
        return ProviderHealth(True)

    async def aclose(self) -> None:
        await self._client.close()


__all__ = ["DEFAULT_ANTHROPIC_MODEL", "AnthropicProvider"]
