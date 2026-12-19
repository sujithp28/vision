"""Adapter for any server speaking the OpenAI Chat Completions API.

Used for the local llama.cpp ``llama-server`` (VisionForge's default runtime)
and for OpenAI itself, and works with other compatible servers (Ollama, vLLM,
LM Studio). Thinking models served by llama-server send their reasoning in a
non-standard ``reasoning_content`` field; it is surfaced as ``reasoning``
events and kept out of the answer text.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

import openai
from openai import AsyncOpenAI

from .base import (
    ChatMessage,
    ChatResult,
    GenerationParams,
    LLMProvider,
    ProviderError,
    ProviderHealth,
    StreamEvent,
    Usage,
)

logger = logging.getLogger(__name__)

LLAMA_SERVER_DEFAULT_URL = "http://127.0.0.1:8080/v1"
# llama-server does not check the key unless started with --api-key, but the
# OpenAI client refuses to start without one.
_NO_KEY = "no-key-required"
_HEALTH_TIMEOUT_SECONDS = 3.0


def _safe_error(provider: str, exc: Exception) -> ProviderError:
    """Describe a client error without echoing response bodies or secrets."""
    status = getattr(exc, "status_code", None)
    suffix = f" (HTTP {status})" if status else ""
    return ProviderError(f"{provider} request failed: {type(exc).__name__}{suffix}")


def _extra_field(obj: Any, name: str) -> Any:
    """Read a non-standard field the OpenAI SDK keeps in ``model_extra``."""
    value = getattr(obj, name, None)
    if value is None:
        extra = getattr(obj, "model_extra", None) or {}
        value = extra.get(name)
    return value


class OpenAICompatibleProvider(LLMProvider):
    """Chat over the OpenAI-compatible HTTP API."""

    def __init__(
        self,
        *,
        name: str,
        base_url: str | None,
        api_key: str | None,
        default_model: str,
        timeout_seconds: float = 300.0,
        max_retries: int = 2,
        default_max_tokens: int | None = None,
        default_temperature: float | None = None,
        http_client: Any = None,  # an httpx2.AsyncClient, the SDK's HTTP library
    ) -> None:
        self.name = name
        self.default_model = default_model
        self._default_max_tokens = default_max_tokens
        self._default_temperature = default_temperature
        self._client = AsyncOpenAI(
            api_key=api_key or _NO_KEY,
            base_url=base_url,
            timeout=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
        )

    # ----- request building ----- #

    def _request(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[Mapping[str, Any]] | None,
        response_format: Mapping[str, Any] | None,
        params: GenerationParams | None,
    ) -> dict[str, Any]:
        params = params or GenerationParams()
        request: dict[str, Any] = {
            "model": params.model or self.default_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        max_tokens = params.max_tokens if params.max_tokens is not None else self._default_max_tokens
        temperature = (
            params.temperature if params.temperature is not None else self._default_temperature
        )
        if max_tokens is not None:
            request["max_tokens"] = max_tokens
        if temperature is not None:
            request["temperature"] = temperature
        if tools:
            request["tools"] = list(tools)
        if response_format:
            request["response_format"] = dict(response_format)
        # Provider-specific options (top_p, stop, ...) that the SDK does not
        # model go through extra_body so unknown names are not rejected.
        if params.extra:
            request["extra_body"] = dict(params.extra)
        return request

    # ----- protocol ----- #

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        try:
            response = await self._client.chat.completions.create(
                **self._request(messages, tools, response_format, params)
            )
        except openai.OpenAIError as exc:
            raise _safe_error(self.name, exc) from exc

        if not response.choices:
            raise ProviderError(f"{self.name} returned no choices")
        choice = response.choices[0]
        message = choice.message
        tool_calls = tuple(call.model_dump() for call in (message.tool_calls or ()))
        usage = (
            Usage(response.usage.prompt_tokens, response.usage.completion_tokens)
            if response.usage
            else None
        )
        return ChatResult(
            content=message.content or "",
            model=response.model or self.default_model,
            finish_reason=choice.finish_reason,
            usage=usage,
            reasoning=_extra_field(message, "reasoning_content"),
            tool_calls=tool_calls,
        )

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        finish_reason: str | None = None
        try:
            stream = await self._client.chat.completions.create(
                stream=True, **self._request(messages, tools, response_format, params)
            )
            async for chunk in stream:
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                delta = choice.delta
                reasoning = _extra_field(delta, "reasoning_content")
                if reasoning:
                    yield StreamEvent("reasoning", reasoning)
                if delta.content:
                    yield StreamEvent("token", delta.content)
                for call in delta.tool_calls or ():
                    yield StreamEvent("tool_call", data=call.model_dump())
                if choice.finish_reason:
                    finish_reason = choice.finish_reason
        except openai.OpenAIError as exc:
            raise _safe_error(self.name, exc) from exc
        yield StreamEvent("done", data={"finish_reason": finish_reason})

    async def list_models(self) -> list[str]:
        try:
            page = await self._client.models.list()
        except openai.OpenAIError as exc:
            raise _safe_error(self.name, exc) from exc
        return [model.id for model in page.data]

    async def health(self) -> ProviderHealth:
        try:
            await self._client.with_options(
                timeout=_HEALTH_TIMEOUT_SECONDS, max_retries=0
            ).models.list()
        except openai.OpenAIError as exc:
            return ProviderHealth(False, str(_safe_error(self.name, exc)))
        return ProviderHealth(True)

    async def aclose(self) -> None:
        await self._client.close()


__all__ = ["LLAMA_SERVER_DEFAULT_URL", "OpenAICompatibleProvider"]
