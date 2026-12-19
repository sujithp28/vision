# 02 — VisionForge AI: Final System Architecture

**Status:** Final draft for owner approval · **Date:** 2026-12-19

---

## 1. Architecture goals

1. **One product, one core.** A single AI Orchestrator, a single Model Runtime layer, a single Memory store and a single Safe Execution Engine serve every module (Chat, Coding, Research, Agents).
2. **Reasoning is separated from execution.** Models only *propose*. The Execution Engine validates, asks for approval and acts.
3. **Hardware-aware by construction.** The Resource Manager admits or refuses every model load and every inference request.
4. **The runtime is a process, not a library.** `llama-server` runs out-of-process behind an OpenAI-compatible HTTP API on `127.0.0.1`, so a model crash never kills the API and the runtime can later move to a workstation by configuration.
5. **Optional things stay optional.** Cloud providers, Ollama, vLLM, MCP and Pearl plug in behind VisionForge interfaces. None is needed for any P0 feature.

## 2. Layered view

```mermaid
flowchart TB
  subgraph L6["Presentation"]
    UI["Web UI (React SPA, served at 127.0.0.1)"]
    LEG["Legacy planner page /legacy/planner"]
    VSC["VS Code extension (P2)"]
  end
  subgraph L5["API layer — FastAPI"]
    REST["REST routers"]
    SSE["SSE event stream"]
    SEC["Security middleware: Host, Origin, token, CSP"]
  end
  subgraph L4["Application services"]
    CONV["ConversationService"]
    WS["WorkspaceService"]
    TASK["TaskService"]
    KNOW["KnowledgeService"]
    APPR["ApprovalService"]
  end
  subgraph L3["Intelligence"]
    ORCH["AI Orchestrator + Role Profiles"]
    CTX["ContextManager (token budget)"]
    MEM["Memory Manager (scoped)"]
    RES["Research Engine (offline / online)"]
    IDX["Repository Indexer"]
    EVAL["Evaluation System"]
  end
  subgraph L2["Model runtime and resources"]
    ROUTER["Model Router"]
    REG["Model Registry"]
    PROV["Provider Registry + unified Provider interface"]
    RTM["Runtime Manager (llama-server processes)"]
    HRM["Hardware Resource Manager"]
  end
  subgraph L2b["Safe Execution Engine"]
    POL["Policy + permissions"]
    FS["WorkspaceFS (diff, change sets)"]
    CMD["Command Runner (sandboxed)"]
    CKP["Checkpoints"]
    HIST["Execution history"]
  end
  subgraph L1["Foundation"]
    CFG["Settings"]
    DB["SQLite (+FTS5, sqlite-vec) via SQLAlchemy/Alembic"]
    LOG["Structured logging + redaction"]
    PROMPTS["Versioned prompt templates"]
  end
  EXT["External, optional: cloud LLM APIs · search APIs · Ollama · vLLM · Pearl (MCP stdio) · MCP servers"]

  UI --> REST & SSE
  REST --> L4
  L4 --> ORCH & KNOW & APPR
  ORCH --> CTX & MEM & RES & IDX & ROUTER
  ORCH -- "proposed actions" --> POL
  APPR --> POL
  ROUTER --> REG & HRM & PROV
  PROV --> RTM
  RTM --> HRM
  L3 & L2 & L2b --> L1
  PROV -. consent-gated .-> EXT
  RES -. online mode .-> EXT
  CMD -. optional adapter .-> EXT
```

**Dependency rule:** arrows point downward only. The Orchestrator cannot import the Command Runner or
WorkspaceFS; it can only submit a `ProposedAction` to the Execution Engine. This is enforced by an
import-linter contract in CI.

## 3. Module responsibilities

| Module | Package (target) | Owns | Must not |
|---|---|---|---|
| API layer | `apps/api` | Routing, validation, auth, SSE framing | Contain business logic |
| ConversationService | `packages/app_services` | Conversations, messages, branches | Call a provider directly |
| WorkspaceService | `packages/app_services` | Workspace registration, file tree, index triggers | Write files (Execution Engine does) |
| ApprovalService | `packages/app_services` | Presenting proposals, recording decisions | Execute anything |
| AI Orchestrator | `packages/ai_core/orchestration` | Understand → Plan → Execute → Reflect loop, role profiles | Touch disk or shell |
| ContextManager | `packages/ai_core/orchestration` | Token budget (≤ 80% of context), summarization, delimiting untrusted content | Exceed the budget |
| Memory Manager | `packages/ai_core/memory` | Scoped storage and retrieval, embeddings queue | Return items outside the allowed scope set |
| Research Engine | `packages/ai_core/research` | Offline and online pipelines, claim ledger, citation validation | Emit an uncited claim labelled "verified" |
| Repository Indexer | `packages/ai_core/indexing` | Files, symbols, imports, BM25, lazy embeddings | Block chat (runs when the model is idle) |
| Model Router | `packages/ai_core/router.py` (exists, minimal) | Choosing model + backend + parameters per request | Load models (asks Runtime Manager) |
| Model Registry | `packages/ai_core/model_registry.py` (exists) | Catalogue, capabilities, licenses, files, checksums | Know about live processes |
| Provider Registry | `packages/ai_core/providers` (exists) | One `Provider` protocol; adapters | Hold hardware state |
| Runtime Manager | `packages/ai_core/runtime` | Starting/stopping `llama-server`, health, restart, backend selection (CPU / Vulkan) | Load without Resource Manager admission |
| Hardware Resource Manager | `packages/ai_core/resources` | Inventory, live sampling, admission control, request queue | Be bypassed |
| Safe Execution Engine | `packages/execution` | Policies, change sets, command sandbox, checkpoints, history, cancellation | Accept actions without a recorded decision |
| Evaluation System | `packages/evaluation` | Datasets, runners, scorers, benchmark reports | Use a different model path than production |

## 4. Process view (laptop)

```mermaid
flowchart LR
  B["Browser tab"] -- "HTTP/SSE 127.0.0.1:8000" --> API["visionforge API process (Python, uvicorn)"]
  API -- "HTTP 127.0.0.1:8080 /v1" --> LS1["llama-server: chat model (CPU or Vulkan build)"]
  API -- "HTTP 127.0.0.1:8081 /v1/embeddings (on demand)" --> LS2["llama-server: embedding model"]
  API -- "subprocess, Job Object" --> SB["Sandboxed command (pytest, git …)"]
  API --> DBF[("data dir: visionforge.db, blobs/, checkpoints/")]
```

At most **one chat model process** is resident on the 16 GB laptop. The embedding server is loaded
on demand and unloaded when idle (measured: both together leave ~1.2 GB free with desktop apps
open — see [03](03_HARDWARE_REQUIREMENTS.md)).

## 5. Key sequences

### 5.1 Chat message (streaming)

```mermaid
sequenceDiagram
  autonumber
  participant U as UI
  participant A as API
  participant C as ConversationService
  participant O as Orchestrator
  participant X as ContextManager
  participant R as Model Router
  participant H as Resource Manager
  participant P as Provider (llama-server)
  U->>A: POST /api/v2/conversations/{id}/messages
  A->>C: append user message
  C->>O: run(role=chat, conversation)
  O->>X: build context (history, memory in scope, files)
  X-->>O: messages within budget
  O->>R: route(task=chat, tokens, latency=interactive)
  R->>H: admit(model, ctx)?
  H-->>R: admitted (or fallback / queued)
  R-->>O: provider + params
  O->>P: chat_stream()
  loop tokens
    P-->>O: token
    O-->>A: event(token)
    A-->>U: SSE token
  end
  O->>C: store assistant message + model + timings
  A-->>U: SSE done
```

### 5.2 Proposed code edit with approval

```mermaid
sequenceDiagram
  autonumber
  participant U as UI
  participant O as Orchestrator (Coding role)
  participant E as Execution Engine
  participant P as Policy
  participant AP as ApprovalService
  participant FS as WorkspaceFS
  participant CK as Checkpoints
  O->>E: ProposedAction(write_file, path, new_content)
  E->>P: validate (workspace boundary, path rules, role permissions)
  P-->>E: allowed, requires approval
  E->>FS: stage into ChangeSet (nothing on disk)
  E->>AP: request decision (diff)
  AP-->>U: show diff, per-hunk apply/reject
  U->>AP: approve hunks 1,3; reject 2
  AP->>E: decision recorded
  E->>CK: create checkpoint
  E->>FS: apply approved hunks
  E-->>O: result (applied hunks, rejected hunks)
  O->>O: reflect (re-read file, run tests if planned)
```

## 6. Interfaces that matter

| Interface | Shape | Notes |
|---|---|---|
| `Provider` | `chat`, `chat_stream`, `list_models`, `health`, optional `embed` | Exists since M2; all backends implement it |
| `ProposedAction` | `{kind, target, payload, role, task_id, rationale}` | The only way the AI asks for side effects |
| `AdmissionRequest` | `{model_id, backend, ctx, purpose, priority}` → `admitted / queued / refused(reason, fallback)` | Resource Manager |
| `RouteRequest` | `{task_category, role, est_prompt_tokens, needs: [vision, tools, json], latency_class, privacy}` | Model Router |
| `MemoryQuery` | `{text, scopes: AllowedScopeSet, k}` | Scope set is computed by the caller's context, never by the model |
| Event stream | `token`, `reasoning`, `tool_proposed`, `approval_needed`, `step`, `resource`, `error`, `done` | One SSE channel per task |

## 7. Deployment modes

| Mode | Runtime | DB | When |
|---|---|---|---|
| Laptop (default) | llama-server local, CPU + Vulkan builds | SQLite | Now |
| Laptop + remote runtime | llama-server or vLLM on a LAN workstation | SQLite | When a GPU machine exists |
| Server | vLLM / llama-server on GPU, API behind TLS with token | PostgreSQL + pgvector | Later, not P0–P2 |

## 8. What is deliberately not in the architecture

- Nine independent agent processes (replaced by role profiles in one orchestrator).
- Four inference runtimes installed at once (llama.cpp only, until a measured need for another).
- MCP as an internal bus (internal calls are plain Python interfaces; MCP is an optional adapter).
- Pearl as a required component (Pearl is an independent product; see [13](13_REPOSITORY_MIGRATION_PLAN.md) §6).
