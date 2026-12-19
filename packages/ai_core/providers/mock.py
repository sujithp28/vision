"""Test providers: a deterministic echo provider and a scripted provider.

Neither makes network calls. ``MockProvider`` reproduces the behaviour of the
v1 mock (``[MOCK] <prompt>``) so the v1 API keeps the responses recorded by the
characterization tests. ``ScriptedProvider`` returns pre-defined replies in
order and records every request, for orchestration tests.
"""

from __future__ import annotations

from collections import deque
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .base import (
    ChatMessage,
    ChatResult,
    GenerationParams,
    LLMProvider,
    ProviderError,
    ProviderHealth,
    StreamEvent,
    last_user_message,
)

MOCK_PREFIX = "[MOCK] "
_MOCK_TRUNCATE_AT = 50


class MockProvider(LLMProvider):
    """Echoes the last user message."""

    name = "mock"
    default_model = "mock-model"

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        prompt = last_user_message(messages)
        truncated = prompt[:_MOCK_TRUNCATE_AT] + ("..." if len(prompt) > _MOCK_TRUNCATE_AT else "")
        return ChatResult(
            content=MOCK_PREFIX + truncated, model=self.default_model, finish_reason="stop"
        )

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        for char in MOCK_PREFIX + last_user_message(messages):
            yield StreamEvent("token", char)
        yield StreamEvent("done", data={"finish_reason": "stop"})

    async def list_models(self) -> list[str]:
        return [self.default_model]

    async def health(self) -> ProviderHealth:
        return ProviderHealth(healthy=True)


@dataclass(frozen=True)
class ScriptedCall:
    """A request received by :class:`ScriptedProvider`."""

    messages: tuple[ChatMessage, ...]
    params: GenerationParams | None
    tools: tuple[Mapping[str, Any], ...] | None
    stream: bool


class ScriptedProvider(LLMProvider):
    """Returns scripted replies in order and records each request.

    A reply is either a string (the answer) or a :class:`ChatResult`.
    Running out of replies raises :class:`ProviderError`, so a test that
    makes more model calls than it expects fails loudly.
    """

    name = "scripted"
    default_model = "scripted-model"

    def __init__(self, replies: Iterable[str | ChatResult] = ()) -> None:
        self._replies: deque[str | ChatResult] = deque(replies)
        self.calls: list[ScriptedCall] = []

    def add_reply(self, reply: str | ChatResult) -> None:
        self._replies.append(reply)

    def _next(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[Mapping[str, Any]] | None,
        params: GenerationParams | None,
        *,
        stream: bool,
    ) -> ChatResult:
        self.calls.append(
            ScriptedCall(
                messages=tuple(messages),
                params=params,
                tools=tuple(tools) if tools is not None else None,
                stream=stream,
            )
        )
        if not self._replies:
            raise ProviderError("ScriptedProvider has no scripted reply left")
        reply = self._replies.popleft()
        if isinstance(reply, ChatResult):
            return reply
        return ChatResult(content=reply, model=self.default_model, finish_reason="stop")

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        return self._next(messages, tools, params, stream=False)

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        result = self._next(messages, tools, params, stream=True)
        if result.reasoning:
            yield StreamEvent("reasoning", result.reasoning)
        words = result.content.split(" ")
        for index, word in enumerate(words):
            yield StreamEvent("token", word if index == len(words) - 1 else word + " ")
        yield StreamEvent("done", data={"finish_reason": result.finish_reason})

    async def list_models(self) -> list[str]:
        return [self.default_model]

    async def health(self) -> ProviderHealth:
        return ProviderHealth(healthy=True)


__all__ = ["MOCK_PREFIX", "MockProvider", "ScriptedCall", "ScriptedProvider"]
