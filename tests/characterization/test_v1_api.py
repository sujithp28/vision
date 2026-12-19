"""Characterization tests for the v1 HTTP API.

These tests record how the existing endpoints behave today, using the mock
LLM provider, so that the Phase 2 refactoring can prove it preserved them.
They describe current behaviour, not necessarily desired behaviour.
"""

import json

import pytest
from fastapi.testclient import TestClient

from visionforgeai.api.routes.videos.planner import VideoPlannerRequest, build_prompt
from visionforgeai.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def _sse_events(body: str) -> list[dict]:
    return [
        json.loads(line[len("data: "):])
        for line in body.splitlines()
        if line.startswith("data: ")
    ]


def test_health_reports_mock_provider(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["llm_provider"] == "mock"


def test_generate_returns_mock_text(client: TestClient) -> None:
    response = client.post("/api/v1/llm/generate", json={"prompt": "hello world"})
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "[MOCK] hello world"
    assert body["provider"] == "mock"


def test_generate_rejects_empty_prompt(client: TestClient) -> None:
    response = client.post("/api/v1/llm/generate", json={"prompt": ""})
    assert response.status_code == 422


def test_generate_stream_uses_server_sent_events(client: TestClient) -> None:
    response = client.post("/api/v1/llm/generate/stream", json={"prompt": "hi"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _sse_events(response.text)
    assert events[-1] == {"done": True}
    assert "".join(e["text"] for e in events[:-1]) == "[MOCK] hi"


def test_models_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/llm/models")
    assert response.status_code == 200
    assert response.json() == {"provider": "mock", "models": ["mock-model"]}


def test_planner_templates_listed(client: TestClient) -> None:
    response = client.get("/api/v1/video/planner/templates")
    assert response.status_code == 200
    assert response.json()["templates"] == [
        "educational_kids",
        "educational_general",
        "general",
    ]


def test_planner_uses_kids_template_for_children(client: TestClient) -> None:
    response = client.post(
        "/api/v1/video/planner/",
        json={"prompt": "photosynthesis", "target_audience": "children aged 8-12"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "children aged children aged 8-12" in body["prompt_used"]
    assert "photosynthesis" in body["prompt_used"]
    assert body["video_plan"].startswith("[MOCK]")


def test_planner_unknown_template_is_404(client: TestClient) -> None:
    response = client.post(
        "/api/v1/video/planner/templates/does-not-exist", json={"prompt": "x"}
    )
    assert response.status_code == 404


def test_build_prompt_general_template_includes_context() -> None:
    prompt = build_prompt(
        VideoPlannerRequest(prompt="volcanoes", video_length=7, include_activities=True)
    )
    assert "volcanoes" in prompt
    assert "Desired length: 7 minutes" in prompt
    assert "hands-on activities" in prompt


def test_build_prompt_general_audience_uses_general_education_template() -> None:
    prompt = build_prompt(
        VideoPlannerRequest(prompt="taxes", target_audience="adults", video_length=3)
    )
    assert "Target audience: adults" in prompt
    assert "Video length: 3 minutes" in prompt


def test_static_planner_page_is_served(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "<html" in response.text.lower()
