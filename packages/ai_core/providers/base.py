"""The provider protocol every model backend implements (migration step M2).

A provider turns a list of chat messages into a reply, either all at once
(:meth:`LLMProvider.chat`) or as a stream of events
(:meth:`LLMProvider.chat_stream`). Providers know nothing about routing,
prompts, tools execution or approval; those belong to the orchestration
layer.

This replaces two incompatible interfaces (defect B8): the v1
``generate(prompt, max_tokens, temperature) -> LLMResponse`` and the v2
``generate(prompt) -> str``. Callers that still think in single prompts use
:class:`packages.ai_core.providers.legacy.LegacyPromptAdapter`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]
StreamEventType = Literal["token", "reasoning", "tool_call", "done", "error"]


class ProviderError(Exception):
    """A provider failed to produce a result (network, HTTP or protocol error)."""


class ProviderCapabilityError(ProviderError):
    """The request needs a capability this provider does not offer."""


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str

    @classmethod
    def user(cls, content: str) -> ChatMessage:
        return cls("user", content)

    @classmethod
    def system(cls, content: str) -> ChatMessage:
        return cls("system", content)


@dataclass(frozen=True)
class GenerationParams:
    """Sampling parameters. ``None`` means "use the provider's default"."""

    model: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    extra: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True)
class ChatResult:
    content: str
    model: str
    finish_reason: str | None = None
    usage: Usage | None = None
    reasoning: str | None = None
    tool_calls: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class StreamEvent:
    """One streamed item.

    * ``token``: a piece of the visible answer, in ``text``.
    * ``reasoning``: a piece of the model's thinking, in ``text`` (models such
      as Qwen3.5 in thinking mode). Never shown as part of the answer.
    * ``tool_call``: a tool-call fragment, in ``data``.
    * ``done``: the end of the stream; ``data`` may hold ``finish_reason``.
    * ``error``: the provider failed mid-stream; ``text`` is a safe message.
    """

    type: StreamEventType
    text: str = ""
    data: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class ProviderHealth:
    healthy: bool
    detail: str | None = None


class LLMProvider(ABC):
    """Base class for model backends.

    ``health()`` must be cheap: it may contact the backend's status or
    model-list endpoint, but must never run inference (security defect S7).
    """

    name: str = "unknown"
    default_model: str = "unknown"
    supports_embeddings: bool = False

    @abstractmethod
    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> ChatResult:
        """Return the complete reply."""

    @abstractmethod
    def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
        response_format: Mapping[str, Any] | None = None,
        params: GenerationParams | None = None,
    ) -> AsyncIterator[StreamEvent]:
        """Yield events as they arrive, ending with exactly one ``done`` event."""

    @abstractmethod
    async def list_models(self) -> list[str]:
        """Return the model identifiers this provider can serve."""

    @abstractmethod
    async def health(self) -> ProviderHealth:
        """Report whether the backend is reachable, without running inference."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one embedding vector per text (optional capability)."""
        raise ProviderCapabilityError(f"provider {self.name!r} does not offer embeddings")

    async def aclose(self) -> None:  # noqa: B027 - optional hook, default no-op
        """Release network clients or other resources."""


def last_user_message(messages: Sequence[ChatMessage]) -> str:
    """Return the content of the most recent user message ('' if none)."""
    for message in reversed(messages):
        if message.role == "user":
            return message.content
    return ""


__all__ = [
    "ChatMessage",
    "ChatResult",
    "GenerationParams",
    "LLMProvider",
    "ProviderCapabilityError",
    "ProviderError",
    "ProviderHealth",
    "Role",
    "StreamEvent",
    "StreamEventType",
    "Usage",
    "last_user_message",
]
