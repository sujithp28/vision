"""Tests for the provider protocol, adapters, registry, router and LLMService (M2)."""

import json
from collections.abc import Callable

import httpx2
import pytest

from packages.ai_core.providers.anthropic import AnthropicProvider
from packages.ai_core.providers.base import (
    ChatMessage,
    ChatResult,
    GenerationParams,
    ProviderCapabilityError,
    ProviderError,
    ProviderHealth,
)
from packages.ai_core.providers.factory import ProviderConfigurationError, build_provider
from packages.ai_core.providers.legacy import LegacyPromptAdapter, V1ProviderAdapter
from packages.ai_core.providers.mock import MockProvider, ScriptedProvider
from packages.ai_core.providers.openai_compatible import OpenAICompatibleProvider
from packages.ai_core.providers.provider_registry import (
    InvalidProviderError,
    ProviderRegistry,
)
from packages.ai_core.router import ModelRouter
from packages.shared.config import Settings
from visionforgeai.services.llm_service import LLMService

Handler = Callable[[httpx2.Request], httpx2.Response]


def _openai(handler: Handler) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        name="llama_server",
        base_url="http://llm.test/v1",
        api_key=None,
        default_model="local-model",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )


def _sse(*chunks: dict) -> bytes:
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return body.encode()


def _chunk(delta: dict, finish: str | None = None) -> dict:
    return {
        "id": "c1",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": "qwen",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
    }


# ----- Mock and scripted providers ----- #


async def test_mock_provider_echoes_like_v1() -> None:
    result = await MockProvider().chat([ChatMessage.user("hello")])
    assert result.content == "[MOCK] hello"
    long = await MockProvider().chat([ChatMessage.user("x" * 60)])
    assert long.content == "[MOCK] " + "x" * 50 + "..."


async def test_mock_stream_ends_with_one_done_event() -> None:
    events = [e async for e in MockProvider().chat_stream([ChatMessage.user("hi")])]
    assert "".join(e.text for e in events if e.type == "token") == "[MOCK] hi"
    assert [e.type for e in events].count("done") == 1
    assert events[-1].type == "done"


async def test_scripted_provider_replays_and_records() -> None:
    provider = ScriptedProvider(["first", "second answer"])
    assert (await provider.chat([ChatMessage.user("a")])).content == "first"
    events = [e async for e in provider.chat_stream([ChatMessage.user("b")])]
    assert "".join(e.text for e in events if e.type == "token") == "second answer"
    assert [c.messages[0].content for c in provider.calls] == ["a", "b"]
    assert provider.calls[1].stream is True
    with pytest.raises(ProviderError, match="no scripted reply"):
        await provider.chat([ChatMessage.user("c")])


# ----- OpenAI-compatible adapter (llama-server wire format) ----- #


async def test_openai_chat_parses_reply_reasoning_and_params() -> None:
    seen: dict = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.update(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "qwen3.5-4b",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": "Paris",
                            "reasoning_content": "The capital of France is Paris.",
                        },
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
            },
        )

    provider = _openai(handler)
    result = await provider.chat(
        [ChatMessage.system("Be brief."), ChatMessage.user("Capital of France?")],
        params=GenerationParams(max_tokens=50, temperature=0.0, extra={"top_p": 0.9}),
    )
    assert result.content == "Paris"
    assert result.reasoning == "The capital of France is Paris."
    assert result.usage is not None and result.usage.completion_tokens == 3
    assert seen["temperature"] == 0.0  # zero is sent, not replaced by a default
    assert seen["max_tokens"] == 50
    assert seen["top_p"] == 0.9
    assert seen["messages"][0] == {"role": "system", "content": "Be brief."}


async def test_openai_stream_separates_reasoning_from_answer() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        body = _sse(
            _chunk({"role": "assistant", "reasoning_content": "thinking..."}),
            _chunk({"content": "Hel"}),
            _chunk({"content": "lo"}),
            _chunk({}, finish="stop"),
        )
        return httpx2.Response(200, content=body, headers={"content-type": "text/event-stream"})

    events = [e async for e in _openai(handler).chat_stream([ChatMessage.user("hi")])]
    assert [e.text for e in events if e.type == "reasoning"] == ["thinking..."]
    assert "".join(e.text for e in events if e.type == "token") == "Hello"
    assert events[-1].type == "done"
    assert events[-1].data == {"finish_reason": "stop"}


async def test_openai_http_error_becomes_safe_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(500, json={"error": {"message": "secret internal detail"}})

    with pytest.raises(ProviderError) as info:
        await _openai(handler).chat([ChatMessage.user("hi")])
    assert "HTTP 500" in str(info.value)
    assert "secret internal detail" not in str(info.value)


async def test_openai_health_uses_model_list_not_inference() -> None:
    paths: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        paths.append(request.url.path)
        return httpx2.Response(200, json={"object": "list", "data": [
            {"id": "qwen3.5-4b", "object": "model", "created": 0, "owned_by": "me"}
        ]})

    provider = _openai(handler)
    assert await provider.health() == ProviderHealth(True)
    assert await provider.list_models() == ["qwen3.5-4b"]
    assert paths == ["/v1/models", "/v1/models"]


async def test_openai_health_reports_unreachable_server() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused")

    health = await _openai(handler).health()
    assert health.healthy is False
    assert health.detail and "APIConnectionError" in health.detail


# ----- Anthropic adapter ----- #


async def test_anthropic_moves_system_messages_and_parses_text() -> None:
    seen: dict = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.update(json.loads(request.content))
        return httpx2.Response(200, json={
            "id": "m1", "type": "message", "role": "assistant", "model": "claude-test",
            "content": [{"type": "text", "text": "Hi there"}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 5, "output_tokens": 2},
        })

    provider = AnthropicProvider(
        api_key="test",
        default_model="claude-test",
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    result = await provider.chat([ChatMessage.system("Be kind."), ChatMessage.user("Hello")])
    assert result.content == "Hi there"
    assert seen["system"] == "Be kind."
    assert seen["messages"] == [{"role": "user", "content": "Hello"}]


async def test_anthropic_refuses_tools_instead_of_ignoring_them() -> None:
    provider = AnthropicProvider(api_key="test")
    with pytest.raises(ProviderCapabilityError):
        await provider.chat([ChatMessage.user("x")], tools=[{"name": "t"}])


# ----- Legacy bridges ----- #


async def test_legacy_prompt_adapter_passes_params_and_drops_reasoning() -> None:
    provider = ScriptedProvider([ChatResult(content="answer", model="m", reasoning="secret")])
    adapter = LegacyPromptAdapter(provider)
    chunks = [
        c async for c in adapter.generate_stream("q", temperature=0.0, model="m2", top_p=0.5)
    ]
    assert "".join(chunks) == "answer"
    params = provider.calls[0].params
    assert params == GenerationParams(model="m2", max_tokens=None, temperature=0.0,
                                      extra={"top_p": 0.5})


class _FakeV1Response:
    def __init__(self, content: str) -> None:
        self.content = content
        self.model = "v1-model"


class _FakeV1Provider:
    default_model_name = "v1.gguf"
    model = object()  # a loaded llama.cpp model

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def generate(self, prompt: str, **kwargs: object) -> _FakeV1Response:
        self.prompts.append(prompt)
        return _FakeV1Response("ok")

    async def health_check(self) -> bool:  # pragma: no cover - must not be called
        raise AssertionError("health_check runs inference and must not be used")


async def test_v1_adapter_flattens_conversation_and_skips_inference_health() -> None:
    v1 = _FakeV1Provider()
    adapter = V1ProviderAdapter(v1, name="local")
    result = await adapter.chat([ChatMessage.system("S"), ChatMessage.user("U")])
    assert result.content == "ok"
    assert v1.prompts == ["SYSTEM: S\n\nUSER: U\n\nASSISTANT:"]
    assert adapter.default_model == "v1.gguf"
    assert (await adapter.health()).healthy is True


# ----- Registry, router, factory ----- #


async def test_registry_health_uses_new_protocol() -> None:
    registry = ProviderRegistry()
    registry.register("mock", MockProvider())
    report = await registry.health_report()
    assert report.healthy
    with pytest.raises(InvalidProviderError):
        registry.register("bad", object())


def test_router_maps_role_to_registered_provider() -> None:
    registry = ProviderRegistry()
    mock = registry.register("mock", MockProvider())
    router = ModelRouter(registry, {"chat": "mock"})
    assert router.route("chat") is mock
    assert router.route("CHAT") is mock
    with pytest.raises(LookupError):
        router.route("coding")


def test_factory_builds_llama_server_with_local_default_url() -> None:
    provider = build_provider(Settings(llm_provider="llama_server", _env_file=None))
    assert isinstance(provider, OpenAICompatibleProvider)
    assert str(provider._client.base_url) == "http://127.0.0.1:8080/v1/"


def test_factory_requires_cloud_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("LLM_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ProviderConfigurationError, match="OPENAI_API_KEY"):
        build_provider(Settings(llm_provider="openai", llm_api_key=None, _env_file=None))


# ----- LLMService (v1 facade) ----- #


async def test_service_keeps_zero_temperature() -> None:
    service = LLMService(Settings(llm_provider="mock", llm_temperature=0.7, _env_file=None))
    scripted = ScriptedProvider(["x"])
    service._registry.register("mock", scripted)
    await service.generate_text("p", temperature=0.0)
    assert scripted.calls[0].params is not None
    assert scripted.calls[0].params.temperature == 0.0


async def test_service_reports_provider_info() -> None:
    service = LLMService(Settings(llm_provider="mock", _env_file=None))
    assert service.get_provider_info()["status"] == "not_initialized"
    assert await service.health_check() is True
    assert service.get_provider_info() == {
        "provider": "mock", "model": "mock-model", "status": "initialized"
    }
