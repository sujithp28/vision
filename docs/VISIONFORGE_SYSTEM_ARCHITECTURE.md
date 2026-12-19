# VisionForge AI — System Architecture

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Orchestration](VISIONFORGE_AI_ORCHESTRATION_DESIGN.md) · [Database](VISIONFORGE_DATABASE_DESIGN.md) · [Security](VISIONFORGE_SECURITY_DESIGN.md) · [Migration](VISIONFORGE_MIGRATION_PLAN.md)

---

## 1. Architecture goals

1. **Local-first, single machine by default.** One command starts everything on the laptop.
2. **Model runtime is a network service.** The orchestration layer talks to models over an OpenAI-compatible HTTP API on localhost, so the runtime can move to a workstation or server with only a configuration change.
3. **VisionForge owns orchestration.** No third-party agent framework, MCP server or Pearl is required for any core feature. They plug in behind VisionForge interfaces.
4. **Strict layering**, so features grow without tangling.
5. **Approval gate built into the tool layer**, not bolted onto the UI.

## 2. High-level view

```
┌──────────────────────────────── Presentation ─────────────────────────────────┐
│  Web app (React + TypeScript SPA, served by the API at http://127.0.0.1:8000)  │
│  Dashboard · Chat · Coding · Research · Agents · Projects · Knowledge ·        │
│  Models · Settings          (later: VS Code extension, optional desktop shell) │
└───────────────▲───────────────────────────────────────────▲────────────────────┘
                │ REST (JSON)                               │ SSE / WebSocket (streams, events)
┌───────────────┴───────────────────────────────────────────┴────────────────────┐
│ API layer (FastAPI) — auth, validation, routing, rate limits. No business logic │
├────────────────────────────────── Application ─────────────────────────────────┤
│ ConversationService · ProjectService · WorkspaceService · TaskService ·         │
│ FileService · PreferenceService · KnowledgeService · ApprovalService            │
├──────────────────────────────── AI Orchestration ──────────────────────────────┤
│ ModelRouter · Orchestrator (planner/executor/reflector) · PromptManager ·      │
│ ContextManager (token budget) · MemoryManager (RAG) · ToolManager ·             │
│ WorkflowEngine · AgentProfiles                                                  │
├───────────────────────────────── Intelligence ─────────────────────────────────┤
│ Capabilities: Chat · Coding · Reasoning · Research · Vision · Speech ·          │
│ Embeddings · ImageGen   (each = interface + one or more provider adapters)      │
├───────────────────────────────── Model Runtime ────────────────────────────────┤
│ RuntimeManager (start/stop/health of model processes) · ModelRegistry ·        │
│ ProviderRegistry · ResourceMonitor · Downloader · Benchmark                     │
│ Providers: llama-server (default) · Ollama · OpenAI-compatible · whisper.cpp ·  │
│ Kokoro · stable-diffusion.cpp · optional cloud (OpenAI/Anthropic/OpenRouter)    │
├─────────────────────────────────── Storage ────────────────────────────────────┤
│ Relational DB (SQLite WAL default · PostgreSQL optional) · Vector store          │
│ (sqlite-vec default · pgvector optional) · Full-text (SQLite FTS5) ·             │
│ Blob/document store (data dir) · Model store (models dir)                       │
├────────────────────────────────── Integration ─────────────────────────────────┤
│ Filesystem (workspace-confined) · Terminal (approved commands) · Git ·          │
│ GitHub API · Web search/fetch · Optional MCP client · Optional Pearl adapter    │
└────────────────────────────────────────────────────────────────────────────────┘
```

**Dependency rule:** each layer may import only from layers below it. The Integration layer's
tools are invoked only through the ToolManager (orchestration) or Application services, never
directly from the API layer.

## 3. Process model (current laptop)

```
┌─────────────────────────────┐        ┌──────────────────────────────┐
│ visionforge-api (Python)    │ HTTP   │ llama-server  (LLM, 1 proc)  │
│  FastAPI + services +       │◄──────►│  127.0.0.1:8081              │
│  orchestrator + workers     │        └──────────────────────────────┘
│  (asyncio; background tasks │        ┌──────────────────────────────┐
│   via in-process queue)     │◄──────►│ llama-server --embedding     │ on demand
│                             │        │  127.0.0.1:8082              │
│  SQLite (WAL) + sqlite-vec  │        └──────────────────────────────┘
│  data dir: %LOCALAPPDATA%\  │        ┌──────────────────────────────┐
│   VisionForge\ (or config)  │◄──────►│ whisper.cpp / Kokoro worker  │ on demand
└──────────────▲──────────────┘        └──────────────────────────────┘
               │ http://127.0.0.1:8000 (UI + API)
           Browser
```

- **Why separate model processes:** the current v1 code loads `llama-cpp-python` inside the API process. One crash or out-of-memory kills the API, and synchronous streaming blocks the event loop. Out-of-process `llama-server` is supervised (restart on crash), can be swapped for Ollama/vLLM, and keeps the API responsive.
- **No Redis, Celery or Docker required on the laptop.** Background work (indexing, downloads, agent tasks) runs in an asyncio task queue persisted in the `tasks` table, so it survives restarts. A Docker Compose profile exists for server deployment (Phase 10).
- **Scaling path:** move model processes to the workstation (change `runtime.endpoints`), then PostgreSQL + pgvector, then a separate worker process with a durable queue. Each step is configuration plus an adapter, not a rewrite.

## 4. Component responsibilities

### 4.1 Presentation
- React + TypeScript + Vite SPA; component library (shadcn/ui on Radix) for accessible primitives; Monaco editor and diff viewer for Coding; `react-markdown` with **rehype-sanitize** (no raw HTML) for rendering.
- All model output is treated as **untrusted** and rendered sanitized.
- Built assets are served by FastAPI. Node.js is a **development-only** dependency; users don't need it.

### 4.2 API layer
- FastAPI routers per domain: `/api/v1/{conversations,messages,projects,workspaces,files,tasks,approvals,knowledge,models,runtime,research,settings,auth}`.
- Streaming: Server-Sent Events for token streams; a WebSocket `/api/v1/events` for task progress, approvals and resource updates.
- Versioned OpenAPI schema; the existing v1 routes (`/api/v1/llm/*`, `/api/v1/video/planner/*`) are kept as compatibility routes (see Migration).

### 4.3 Application services
| Service | Owns |
|---|---|
| ConversationService | conversations, messages, branches, attachments, export |
| ProjectService | projects (a container for workspaces, conversations, notebooks and memory scope) |
| WorkspaceService | registered folders/repos, index status, workspace-confined path resolution |
| TaskService | long-running tasks (agent runs, indexing, downloads) and their state machine |
| ApprovalService | pending proposals (diffs, commands, network calls), decisions, audit |
| FileService | uploads, parsing, blob storage, checksums |
| KnowledgeService | memory items, documents, sources, deletion |
| PreferenceService | user/project settings, custom instructions |

### 4.4 AI orchestration
Detailed in [AI Orchestration Design](VISIONFORGE_AI_ORCHESTRATION_DESIGN.md). Summary:
- **ModelRouter** maps *role* (chat, coding, reasoning, fast, embedding, vision, stt, tts, image) → model + provider, taking hardware state into account.
- **Orchestrator** runs the Understand → Plan → Execute → Reflect loop for agent tasks, with a deterministic plan validator.
- **ContextManager** assembles prompts within a token budget (≤ 80% of context).
- **MemoryManager** handles retrieval (hybrid BM25 + vector), memory writes and summaries.
- **ToolManager** is the registry of tools with JSON schemas, risk levels and approval policies.
- **PromptManager** holds versioned prompt templates in the repo (static system prompts; untrusted content wrapped in delimiters).
- **WorkflowEngine** runs predefined multi-step workflows (e.g. "fix failing test", "research report") as data, reusing the orchestrator.

### 4.5 Intelligence layer
Each capability is a small interface (`ChatModel`, `EmbeddingModel`, `VisionModel`, `SpeechToText`, `TextToSpeech`, `ImageGenerator`) with adapters. Most text, vision and embedding adapters share one OpenAI-compatible client.

### 4.6 Model runtime
- **ModelRegistry** (evolved from `packages/ai-core/model_registry.py`): catalogue entries with capabilities, context window, license, file path, quantization and checksum.
- **ProviderRegistry** (evolved from `packages/ai-core/providers/provider_registry.py`): live provider instances and health.
- **RuntimeManager:** starts `llama-server` with the chosen model and flags (`--threads 4`, `--ctx-size`, `--mmproj`, `--cache-reuse`, `--jinja`), waits for `/health`, supervises it, unloads after idle timeout, and enforces the **RAM budget** (refuses to load if free RAM < required + safety margin).
- **ResourceMonitor:** CPU, RAM and GPU usage via `psutil` (+ NVML when an NVIDIA GPU is present).
- **Downloader:** Hugging Face file download with resume, SHA-256 verification against the hub's LFS hash, and license display.
- **Benchmark:** runs `llama-bench`-style measurements and stores them.

### 4.7 Storage
See [Database Design](VISIONFORGE_DATABASE_DESIGN.md). Data directory layout:

```
<data_dir>/
  visionforge.db           # SQLite (WAL) – relational + FTS5 + sqlite-vec
  blobs/<sha256[:2]>/<sha256>   # uploaded files, fetched pages, generated media
  models/<publisher>/<repo>/<file>.gguf
  workspaces/              # metadata only; user code stays where it is
  logs/                    # rotating structured logs + audit log
  checkpoints/             # pre-change snapshots for coding approvals
```

### 4.8 Integration
| Integration | Mechanism | Notes |
|---|---|---|
| Filesystem | `WorkspaceFS`: resolve + verify path inside workspace root at point of use | Symlink-escape safe; deny list (`.git/` internals, `.env`, keys) for AI writes |
| Terminal | `CommandRunner`: `subprocess` with argv list (never `shell=True` for AI-proposed commands), cwd = workspace, timeout, output cap, env scrubbed of secrets | Approval required in AI mode |
| Git | Git CLI via `CommandRunner` (read operations auto-approved; writes approved) | Push is always explicit user action |
| GitHub | REST API with a fine-grained token from the OS keyring | Optional |
| Web | Search adapter (SearXNG / Brave / Tavily / DuckDuckGo) + fetcher (httpx, robots-aware, size/time limits) + HTML→text extraction | Outbound calls logged |
| MCP | **Optional MCP client**: lets VisionForge call external MCP tool servers as extra tools (each gets a risk level and approval policy) | Not the runtime; never required |
| Pearl | **Optional CodingEngine adapter** (see §6) | Not required |

## 5. Key flows

### 5.1 Chat message (streaming)
1. UI `POST /conversations/{id}/messages` → returns `message_id` → UI opens SSE stream.
2. ConversationService stores the user message → ContextManager builds the prompt (system prompt + instructions + rolling summary + retrieved memory + recent turns + attachments) within budget.
3. ModelRouter selects the `chat` role model → RuntimeManager ensures it is loaded → OpenAI-compatible streaming call.
4. Tokens are relayed over SSE; the final message is stored with model, tokens, latency and citations.
5. MemoryManager may *propose* a memory item (shown to the user, undoable).

### 5.2 Coding change with approval
1. User asks "add input validation to `planner.py`".
2. Orchestrator plans: read file → search for usages → propose edit → (optional) run tests.
3. Write tool produces a **ChangeSet** (unified diff), not a disk write; a checkpoint is recorded.
4. ApprovalService emits `approval.requested`; UI shows the diff with per-hunk accept/reject.
5. On approval, FileService applies exactly the approved hunks after verifying the file hash has not changed since proposal (prevents stale overwrites). On reject, nothing is written.
6. If tests were planned, the command is proposed → approved → run; output goes to the reflection step.

### 5.3 Research answer with citations
1. Query → (optional) query rewrite by the fast model → web search (top N) → fetch pages (parallel, limited) → extract main text → chunk → rank by embedding similarity + BM25.
2. Prompt contains only numbered passages wrapped as untrusted content; the model must cite `[n]`.
3. Post-processor validates that every `[n]` exists; uncited sentences are labelled "model knowledge / assumption".
4. Sources are saved to the knowledge base (deduplicated by URL + content hash).

## 6. Pearl evaluation: optional coding engine

Pearl (sibling repository, MIT, Python) already implements: planner + deterministic plan
validator, executor with reflection, an approval gate (`ChangeManager`/patch manager, command
approval), checkpoints, repository intelligence (scanner, symbol index, dependency graph,
parsers for Python, JS/TS, Go, Rust, Java, C-family, Ruby, PHP, Swift/Kotlin), git tools, web
search/fetch, an OpenAI-compatible LLM provider, a FastAPI HTTP API (`/api/run`, `/api/plan`,
`/api/approve`, `/api/reject`, `/api/checkpoints`, `/api/sessions` …) and a VS Code extension.

| Option | Description | Pros | Cons |
|---|---|---|---|
| A. No Pearl | Build the coding engine natively in VisionForge | One codebase; full control | Re-implements months of tested work |
| **B. Pearl as optional sidecar (recommended to evaluate in Phase 5)** | VisionForge defines a `CodingEngine` interface. `PearlCodingEngine` talks to Pearl's HTTP API on localhost; Pearl is configured to use VisionForge's `llama-server` through its OpenAI-compatible provider. VisionForge maps Pearl's approval requests into its own ApprovalService/UI | Fast path to repo intelligence and an agent loop; Pearl remains independent | Two Python processes; two approval models to reconcile; Pearl's prompts and plan formats are tuned for stronger models, so small local models may fail its JSON plans |
| C. Vendor Pearl modules as a library | Import `repository/` (scanner, parsers, graph) as a dependency | Reuses the strongest, least model-dependent part | Couples release cycles; must respect Pearl's layering |

**Recommendation:**
1. VisionForge implements a **native minimal coding path** (read/search/explain/propose-diff/apply-with-approval) in Phase 5. This keeps Pearl optional.
2. Evaluate **Option C for repository intelligence** first (parsers/graph are model-independent and high value).
3. Prototype **Option B** behind a feature flag, and keep it only if Pearl's agent loop scores better than the native path on the evaluation set *with the local model*.
4. Under every option, the **VisionForge ApprovalService remains the single source of truth** for what reaches disk.

## 7. Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic | Already used by VisionForge; mature async ecosystem |
| LLM client | `httpx`-based OpenAI-compatible client (or the `openai` SDK pointed at local base_url) | One client for llama-server, Ollama, vLLM and cloud |
| Local runtime | llama.cpp `llama-server` prebuilt binaries | CPU + Vulkan on Windows, no compiler needed |
| DB | SQLite (WAL) + FTS5 + sqlite-vec; PostgreSQL + pgvector optional | Zero-ops locally; scalable path |
| Frontend | React, TypeScript, Vite, TanStack Query, Monaco | Mainstream, rich editor support |
| Packaging | `uv` for Python env (dev); later a single installer (PyInstaller or desktop shell) | Fast, reproducible |
| Testing | pytest, pytest-asyncio, a scripted fake LLM, Playwright for UI later | Deterministic tests without models |
| Lint/type | ruff, mypy (target py312) | Already configured (fix target version mismatch) |
| CI | GitHub Actions: lint, type-check, unit tests on Windows + Linux | Missing today |

## 8. Performance design (laptop)

| Concern | Design response |
|---|---|
| Model loading time | Keep one LLM resident; load at startup in background; idle-unload configurable (default 30 min); mmap GGUF |
| Inference latency / prefill | Small default model; context budgets; llama-server prompt-cache reuse (`--cache-reuse`) so stable prefixes (system prompt, tool schemas, repo summary) are not re-processed; put stable content first in prompts |
| Token generation speed | Q4_K_M quantization; `--threads 8` (Phase 1: 4/6/8 within noise). **Backend per workload** (Phase 1 measured): CPU for interactive chat (10.6 tok/s generation), Vulkan/Iris Xe for long prompts and embeddings (2× faster prefill, but 6.1 tok/s generation) |
| Context memory | KV-cache quantization (q8_0) if quality holds; max context capped per hardware profile |
| Concurrent requests | Single LLM slot on the laptop; request queue with priorities (interactive chat > agent step > background summarization); UI shows queue position |
| CPU utilization | Background indexing/embedding pauses while an interactive generation runs |
| RAM consumption | RuntimeManager RAM budget check before load; warn when free RAM < 1.5 GB |
| Model switching | Explicit; ~5–15 s; router avoids switching mid-task |
| Database | SQLite WAL, indexed foreign keys, FTS5; vectors in sqlite-vec; batch inserts for indexing |
| Agent overhead | Step limits; tool results truncated/summarized; reuse of cached context between steps |
