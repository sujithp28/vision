# VisionForge AI — Migration Plan

**Status:** Draft for approval · **Date:** 2026-12-18
**Repository:** https://github.com/sujithp28/vision (cloned and inspected at commit `9713855`, branch `master`)
**Related:** [Architecture](VISIONFORGE_SYSTEM_ARCHITECTURE.md) · [Roadmap](VISIONFORGE_IMPLEMENTATION_ROADMAP.md) · [Security](VISIONFORGE_SECURITY_DESIGN.md)

---

## 1. Current state: verified findings

The repository was cloned and run in an isolated scratch virtualenv on 2026-12-18 (fastapi 0.168,
SQLAlchemy 2.1, pydantic 2.14, pytest). The findings of the earlier inspection report were
checked against the code:

| Earlier finding | Verified? | Evidence |
|---|---|---|
| Original FastAPI application | ✅ | `visionforgeai/` (main.py, LLM routes, video planner, providers openai/anthropic/local/mock, services, schemas, settings, logging) |
| Newer disconnected AI Core | ✅ | `packages/ai-core/` is not imported by `visionforgeai/` or `apps/api/` |
| Provider Registry | ✅ | `packages/ai-core/providers/provider_registry.py`: good quality, typed errors, async health report |
| Model Registry | ✅ | `packages/ai-core/model_registry.py`: good quality, capabilities, aliases, defaults |
| Database layer | ✅ | `packages/database/` (SQLAlchemy models: users, api_keys, audit_logs, video_results; session) |
| Broken imports | ✅ | See B1–B4 below |
| Failing test collection | ✅ | `pytest apps/api/tests --collect-only` → `ImportError while loading conftest … No module named 'psycopg'` |
| Security defects | ✅ | S1–S11 in [Security design §3](VISIONFORGE_SECURITY_DESIGN.md#3-current-code-security-defects-found-verified-2026-12-18) |
| Missing Docker configuration | ✅ | No Dockerfile / compose file in repo |
| Missing CI/CD | ✅ | No `.github/workflows` |

### 1.1 Defects found (with reproduction)

| ID | Defect | Reproduction / location |
|---|---|---|
| B1 | `packages/ai-core` has a hyphen, so `packages.ai_core` cannot be imported. Tests and `validate_phase1.py` import `packages.ai_core…` | `python -c "import packages.ai_core"` → `ModuleNotFoundError` |
| B2 | `packages/ai-core/__init__.py` imports `.provider_registry`, but the file lives in `providers/provider_registry.py` | `importlib.import_module('packages.ai-core')` → `No module named 'packages.ai-core.provider_registry'` |
| B3 | `packages/database/session.py` creates a PostgreSQL engine **at import time** with `pool_size`/`max_overflow`. It fails without `psycopg`, and also fails for `sqlite:///:memory:` (invalid pool args) | `DATABASE_URL=sqlite:///:memory:` → `TypeError: Invalid argument(s) 'max_overflow'` |
| B4 | Importing `packages.database` triggers B3 because `__init__` imports `session` | conftest import chain |
| B5 | `VideoResult.metadata` is a reserved name on declarative classes | SAWarning on import; shadows `MetaData` |
| B6 | `VideoResult.__repr__` slices a UUID (`self.id[:8]`) | `TypeError` when repr is called |
| B7 | Models use `sqlalchemy.dialects.postgresql.UUID`, while the default DB is SQLite | Portability issue |
| B8 | Two incompatible `LLMProvider` interfaces: v1 `generate(prompt, max_tokens, temperature) → LLMResponse`, async `get_available_models`; v2 `generate(prompt) → str`, sync `get_available_models` | `visionforgeai/providers/llm/base.py` vs `packages/ai-core/providers/base.py` |
| B9 | Two settings classes (`visionforgeai/config/settings.py`, `apps/api/src/config/settings.py`) with different names and defaults | — |
| B10 | `validate_phase1.py` requires folders that don't exist (`apps/web`, `apps/worker`, `apps/mcp`, `packages/auth`, `packages/sdk`, `packages/plugins`, `tests`, `docs`, `infrastructure`) | Script output: *Folder Structure: FAIL* |
| B11 | Tool config targets Python 3.8 (black/ruff) while code uses `datetime.UTC` (3.11+) and mypy targets 3.12 | `pyproject.toml` |
| B12 | `LocalLLMProvider` defaults: `n_threads=os.cpu_count()` (8 logical on a 4-core CPU; usually slower), `n_ctx=2048` | `visionforgeai/providers/llm/local.py` |
| B13 | Static files mounted from `"public"` relative to the current working directory | `main.py` |
| B14 | `PROGRESS_SUMMARY.md` claims "ready for monetization" and "tested with target users"; the testing note itself says real user testing did not happen | Documentation accuracy |

### 1.2 What works and must be preserved

| Feature | Location | Plan |
|---|---|---|
| LLM generate + SSE stream + models + health + info endpoints | `visionforgeai/api/routes/llm.py` | Keep the URLs as compatibility routes; re-implement over the new runtime |
| Video planner endpoint + prompt templates | `visionforgeai/api/routes/videos/planner.py` | Keep the endpoint; templates move to PromptManager; also exposed as a Chat template |
| Planner web page | `public/index.html` | Keep at `/legacy/planner` (with XSS fix) until the new UI replaces it |
| Provider adapters (OpenAI, Anthropic, Local, Mock) | `visionforgeai/providers/llm/` | OpenAI adapter becomes the generic OpenAI-compatible adapter (local + cloud); Anthropic kept as an optional cloud adapter; Local (in-process llama-cpp-python) deprecated after the llama-server adapter is proven |
| ProviderRegistry, ModelRegistry | `packages/ai-core/` | **Keep and extend**; they become the core of the Model Runtime layer |
| DI container, shared exceptions, schemas | `packages/shared/` | Keep; consolidate exceptions with `visionforgeai/exceptions.py` |
| DB models | `packages/database/models/` | Keep, fix B5–B7, move to Alembic migrations |
| Structured logging | `visionforgeai/utils/logging.py` | Keep; add redaction filter |

## 2. Target code layout

**Decision:** keep the monorepo direction started in commit `930796a`. It is the right shape for
the target architecture. Fix it, then move the working v1 code into it **incrementally**, behind
compatibility shims. No big-bang rewrite.

```
vision/
  pyproject.toml              # single installable project "visionforge" (Python ≥ 3.11), uv-managed
  apps/
    api/src/visionforge_api/  # FastAPI app factory, routers (API layer only)
    web/                      # React SPA (Phase 4+)
  packages/
    ai_core/                  # renamed from ai-core: orchestration + runtime + intelligence
      providers/              # ProviderRegistry, adapters (openai_compatible, llama_server, ollama, anthropic, mock, scripted)
      models/                 # ModelRegistry, catalogue, downloader, benchmark
      runtime/                # RuntimeManager, ResourceMonitor
      orchestration/          # router, context, memory, tools, orchestrator, workflows
      prompts/                # versioned templates (incl. video planner)
    app_services/             # conversation, project, workspace, task, approval, file, knowledge services
    database/                 # models, lazy engine/session, alembic/
    integrations/             # workspace_fs, command_runner, git, github, web, mcp_client, pearl_adapter
    shared/                   # config (single Settings), exceptions, DI, logging, security utils
  visionforgeai/              # v1 package → thin compatibility shims re-exporting new code; removed in Phase 10
  public/                     # legacy planner page (until replaced)
  tests/                      # unit/, integration/, security/, e2e/
  docs/
  .github/workflows/ci.yml
```

## 3. Migration steps

Each step is a separate PR. It must leave `pytest` green, and must not break the existing
endpoints unless the step says so.

### M0 — Baseline and safety net (Phase 2, day 1)
1. Add `uv` project config; pin dependencies (`uv lock`); set Python 3.12; fix ruff/black targets (B11).
2. Add `tests/` with **characterization tests** for the current v1 API using FastAPI `TestClient` and the mock provider: `/health`, `/api/v1/llm/generate`, `/api/v1/llm/generate/stream` (SSE framing), `/api/v1/video/planner/` (with templates). These lock in behaviour before refactoring.
3. Add GitHub Actions CI: ruff, mypy, pytest on `windows-latest` and `ubuntu-latest`.
4. Correct `PROGRESS_SUMMARY.md` claims (B14) and add `docs/` index.

**Done when:** CI runs; characterization tests pass against current behaviour.

### M1 — Fix imports and test collection (Phase 2)
1. `git mv packages/ai-core packages/ai_core` (B1); fix `__init__` import path (B2).
2. Make `packages/database` engine creation lazy (`get_engine(settings)`), SQLite-aware (no pool args for SQLite; `check_same_thread=False`; WAL + foreign keys pragmas), and stop importing `session` from `packages/database/__init__` (B3, B4).
3. Fix models: `metadata` → `extra` (B5), `__repr__` (B6), portable `Uuid` (B7).
4. Add `alembic/` with an initial migration generated from the fixed models.
5. Update `validate_phase1.py` to check only what exists, or retire it in favour of CI (B10).

**Done when:** `pytest --collect-only` succeeds without PostgreSQL; all existing tests pass.

### M2 — Unify configuration and provider interface (Phase 2)
1. Single `Settings` in `packages/shared/config.py` (merge B9), with `VISIONFORGE_` env prefix, data directory, runtime endpoints, security settings; `visionforgeai.config` re-exports it.
2. New provider protocol in `packages/ai_core/providers/base.py`:
   - `chat(messages, *, tools=None, response_format=None, params) -> ChatResult`
   - `chat_stream(...) -> AsyncIterator[StreamEvent]` (token / reasoning / tool_call / done / error)
   - `list_models() -> list[ModelInfo]` (async), `health() -> HealthStatus` (cheap)
   - `embed(texts) -> list[list[float]]` (optional capability)
3. Adapters: wrap the v1 `OpenAIProvider` and `AnthropicProvider` into the new protocol; `MockProvider`/`ScriptedProvider` for tests. Keep a `LegacyPromptAdapter` so `generate(prompt)` callers still work (B8).
4. `LLMService` (v1) delegates to `ProviderRegistry` + `ModelRouter` (minimal: one role → one provider).

**Done when:** v1 endpoints run on the new interface; characterization tests unchanged and green.

**Status (2026-12-19): done.** As built, with two deviations from the text above:
`list_models()` returns `list[str]` (model metadata stays in `ModelRegistry`), and the provider
health type is named `ProviderHealth` (the registry already had a `HealthStatus`). A
`llama_server` provider (OpenAI-compatible, default `http://127.0.0.1:8080/v1`) is the default,
so the local model works before the RuntimeManager of M4 exists; llama-server is started manually
until then. Verified live against Qwen3.5-4B: first streamed token 0.86 s.

### M3 — Security baseline (Phase 2)
Fix S1–S11 (bind 127.0.0.1, CORS/Host allow-lists, generated secret key, sanitized markdown in the legacy page and SRI/local copy of the script, no exception text in prod errors, cheap health checks). Add security tests (§4 of the Security design). Introduce owner account + session auth with a "local dev" bypass flag that only works on loopback.

**Done when:** security tests pass; the API is unreachable from another machine by default.

### M4 — Local runtime (Phase 3)
1. `RuntimeManager` + `LlamaServerProvider` (OpenAI-compatible) + catalogue entries for the Phase 1 models; download with checksum; RAM budget check.
2. Replace the in-process `LocalLLMProvider` for the `local` setting. Keep the old class one release behind a flag (B12, S7, S8 resolved by moving out-of-process).
3. Model endpoints `/api/v1/models/*` and `/api/v1/runtime/*`.

**Done when:** chat streaming works from Qwen3.5-4B via llama-server; the API stays responsive during generation (concurrent `/health` < 50 ms); a runtime crash is auto-restarted.

### M5 — Application services and new API (Phase 4)
Conversations/messages/projects persisted, SSE chat endpoint, ContextManager, PromptManager (video planner templates migrated), new React UI shell with Chat. `public/index.html` moves to `/legacy/planner`.

### M6 — Coding (Phase 5)
WorkspaceFS, CommandRunner, ApprovalService + ChangeSets + checkpoints, indexing, native coding path; Pearl evaluation per System Architecture §6.

### M7 — Research, memory, agents, multimodal (Phases 6–9)
As per the roadmap; no further structural migration required.

### M8 — Remove compatibility layer (Phase 10)
Delete `visionforgeai/` shims once nothing imports them; keep the v1 URL routes only if external users depend on them (announce deprecation first).

## 4. Pearl integration decision path

| Phase | Action | Exit criterion |
|---|---|---|
| 5a | Build the native minimal coding path (required regardless) | J3 journey works end to end |
| 5b | Evaluate reuse of Pearl `repository/` (scanner, parsers, graph) as a library dependency | Better symbol/graph quality than the native indexer on the VisionForge + Pearl repos, with no layering violations |
| 5c | Prototype `PearlCodingEngine` sidecar behind feature flag `coding.engine=pearl` | Scores better than the native path on the coding evaluation set **with the local model**, and every Pearl write is routed through VisionForge's ApprovalService |
| — | If 5c fails its criterion | Keep Pearl as an optional external tool; no dependency |

## 5. Risks

| Risk | Mitigation |
|---|---|
| Refactor breaks the working planner | Characterization tests first (M0); compatibility shims |
| Small local model too weak for agent planning | Workflows over free-form plans; constrained JSON decoding; escalation option; RAM upgrade path |
| Scope creep (12 modules) | Roadmap gates; each phase ships something usable |
| Windows-specific issues (paths, process management) | CI on Windows; path resolver tests with Windows cases |
| Laptop is an employer device (Windows 11 Enterprise) | Confirm policy before installing runtimes/models or upgrading RAM |
