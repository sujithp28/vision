"""Security boundary tests for the HTTP API (migration step M3, defects S1–S9).

These call the real application and the real middleware; nothing security-
relevant is mocked. Only the model provider is replaced, by test providers.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from packages.ai_core.providers.mock import MockProvider, ScriptedProvider
from packages.shared.errors import GENERIC_MESSAGE
from packages.shared.security import SecurityMiddleware
from visionforgeai.main import app
from visionforgeai.services.llm_service import get_llm_service, reset_llm_service

TOKEN = "s" * 40
PUBLIC_DIR = Path(__file__).resolve().parents[2] / "public"


@pytest.fixture
def client() -> Iterator[TestClient]:
    reset_llm_service()
    with TestClient(app) as test_client:
        yield test_client
    reset_llm_service()


def _use_provider(provider: MockProvider | ScriptedProvider) -> None:
    """Make the running service use ``provider`` (registered as 'mock')."""
    service = get_llm_service()
    service._registry.register("mock", provider, replace=True)
    service._adapter = None


# ----- S9: Host header / DNS rebinding ----- #


def test_unknown_host_header_is_rejected(client: TestClient) -> None:
    response = client.get("/health", headers={"Host": "evil.example"})
    assert response.status_code == 400


def test_loopback_host_is_accepted(client: TestClient) -> None:
    assert client.get("/health", headers={"Host": "127.0.0.1"}).status_code == 200


# ----- Cross-site requests from a web page (CSRF) ----- #


def test_cross_site_post_is_refused_before_reaching_the_model(client: TestClient) -> None:
    scripted = ScriptedProvider([])
    _use_provider(scripted)
    response = client.post(
        "/api/v1/llm/generate",
        json={"prompt": "spend my tokens"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert scripted.calls == []


def test_same_origin_post_is_allowed(client: TestClient) -> None:
    response = client.post(
        "/api/v1/llm/generate",
        json={"prompt": "hi"},
        headers={"Origin": "http://127.0.0.1:8000"},
    )
    assert response.status_code == 200


def test_cors_preflight_from_other_site_gets_no_allow_header(client: TestClient) -> None:
    response = client.options(
        "/api/v1/llm/generate",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in response.headers


# ----- S6: no internal details in error responses ----- #


class _LeakyProvider(MockProvider):
    async def chat(self, *args: object, **kwargs: object):  # type: ignore[override]
        raise RuntimeError("C:\\secret\\path token=sk-live-123 connection refused")

    async def chat_stream(self, *args: object, **kwargs: object):  # type: ignore[override]
        raise RuntimeError("C:\\secret\\path token=sk-live-123 connection refused")
        yield  # pragma: no cover


@pytest.mark.parametrize(
    "path", ["/api/v1/llm/generate", "/api/v1/video/planner/"]
)
def test_errors_do_not_leak_exception_text(client: TestClient, path: str) -> None:
    _use_provider(_LeakyProvider())
    response = client.post(path, json={"prompt": "x"})
    assert response.status_code == 500
    assert "sk-live-123" not in response.text
    assert "secret" not in response.text
    assert response.json()["detail"]


def test_stream_errors_do_not_leak_exception_text(client: TestClient) -> None:
    _use_provider(_LeakyProvider())
    response = client.post("/api/v1/llm/generate/stream", json={"prompt": "x"})
    assert "sk-live-123" not in response.text
    assert '"error"' in response.text


def test_generic_message_is_used_by_default() -> None:
    from packages.shared.errors import public_error_message

    assert public_error_message(RuntimeError("anything")) == GENERIC_MESSAGE


# ----- Security headers and CSP (S3/S4 defence in depth) ----- #


def test_security_headers_present(client: TestClient) -> None:
    response = client.get("/")
    csp = response.headers["content-security-policy"]
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response.headers["x-content-type-options"] == "nosniff"


# ----- S3/S4: the planner page ----- #


def test_planner_page_loads_no_third_party_or_inline_script() -> None:
    html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    assert "cdn.jsdelivr.net" not in html
    assert "<script>" not in html  # inline scripts would be blocked by the CSP
    assert '<script src="/markdown.js"></script>' in html


def test_planner_scripts_never_assign_html() -> None:
    for name in ("planner.js", "markdown.js"):
        source = (PUBLIC_DIR / name).read_text(encoding="utf-8")
        assert ".innerHTML" not in source.replace("// ", "")
        assert "insertAdjacentHTML" not in source
        assert "eval(" not in source


# ----- Bearer token (required when exposed beyond loopback) ----- #


@pytest.fixture
def token_client() -> TestClient:
    small = FastAPI()

    @small.get("/api/v1/ping")
    async def ping() -> dict[str, bool]:
        return {"ok": True}

    @small.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "healthy"}

    small.add_middleware(SecurityMiddleware, allowed_origins=[], auth_token=TOKEN)
    return TestClient(small)


def test_api_requires_token_when_configured(token_client: TestClient) -> None:
    response = token_client.get("/api/v1/ping")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_wrong_token_is_rejected(token_client: TestClient) -> None:
    response = token_client.get("/api/v1/ping", headers={"Authorization": "Bearer " + "x" * 40})
    assert response.status_code == 401


def test_correct_token_is_accepted(token_client: TestClient) -> None:
    response = token_client.get("/api/v1/ping", headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 200


def test_health_stays_public_with_token(token_client: TestClient) -> None:
    assert token_client.get("/health").status_code == 200
