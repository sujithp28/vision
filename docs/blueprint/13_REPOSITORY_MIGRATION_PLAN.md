# 13 — VisionForge AI: Repository Migration Plan

**Status:** Final draft for owner approval · **Date:** 2026-12-19
**Builds on:** `docs/VISIONFORGE_MIGRATION_PLAN.md` (steps M0–M8)

---

## 1. Current state (inspected on the laptop, 2026-12-19)

| Item | Finding |
|---|---|
| Repository | `C:\Users\Sujith\Documents\GitHub\vision` (GitHub `sujithp28/vision`) |
| `master` (= `origin/master`, `9713855`) | The state the architect reviewed: working v1 video planner; disconnected `packages/ai-core` and Model Registry; DB engine created at import with Postgres placeholders; broken imports; test collection fails; security defects S1–S11 |
| Local branch `phase-2-foundation` | **5 commits ahead of `master`, not pushed:** docs + Phase 1 benchmark, characterization tests (M0), importable packages and DB fixes (M1), unified settings and provider interface (M2), security baseline (M3) |
| Working tree | **18 files with uncommitted edits** (ai_core, database models, migration, shared, planner, main, local provider, pyproject, validator) |
| Tests on the working tree | **72 passed** in 5.4 s (`.venv`, run for this blueprint) |
| Runtime and models | llama.cpp b13465 (CPU + Vulkan) and two GGUF models outside the repo in `C:\Users\Sujith\VisionForge` |

So the defects listed in the review are **already fixed locally but not yet merged**. The first
migration action is to secure that work, not to redo it.

## 2. Principles

1. **Never discard the working v1 application.** The video planner endpoint, its templates and the planner page keep working through every step; characterization tests lock this in.
2. **Security before capability.** Gate G-SEC ([10](10_SECURITY_ARCHITECTURE.md) §6) passes on `master` before any execution capability is connected to a model.
3. **One PR per step**, green tests, no big-bang rewrite, compatibility shims for v1 imports.
4. **No destructive Git operations.** No `reset --hard`, no force-push; backups before merges; nothing pushed without the owner's approval.
5. **Pearl stays independent; MCP stays optional.**

## 3. Target layout

```
vision/
  apps/api/                    # FastAPI app factory and routers only
  apps/web/                    # React SPA (P0 UI)
  packages/
    shared/                    # Settings, errors, DI, logging, security middleware (exists)
    database/                  # models, lazy engine, Alembic (exists)
    ai_core/
      providers/               # Provider protocol + adapters (exists)
      model_registry.py        # (exists) → models/ catalogue, downloads, benchmarks
      router.py                # (exists, minimal) → full Router
      runtime/                 # Runtime Manager (llama-server)            NEW
      resources/               # Hardware Resource Manager                 NEW
      orchestration/           # Orchestrator, ContextManager, workflows   NEW
      roles/                   # Role profiles (YAML) + prompts            NEW
      memory/  research/  indexing/                                        NEW
    execution/                 # Safe Execution Engine                     NEW
    evaluation/                # Datasets, runners, scorers                NEW
    app_services/              # Conversation, Workspace, Task, Approval   NEW
  visionforgeai/               # v1 package → thin shims; removed last
  public/                      # legacy planner page → /legacy/planner
  eval/datasets/               # versioned evaluation data                 NEW
  tests/ unit · integration · security · characterization · eval-smoke
```

## 4. Dependency order

```mermaid
flowchart TD
  S0["S0 Secure existing local work<br/>(commit, backup branch, push branch, PR, owner merges)"] --> G1{"G-SEC on master"}
  G1 --> M4["M4 Runtime Manager + llama-server provider<br/>(closes S8)"]
  G1 --> HRM["Hardware Resource Manager + admission"]
  M4 --> REG["Model Registry: downloads, checksums, fit checks, benchmarks"]
  HRM --> REG
  REG --> EV0["Evaluation framework v0 + first datasets"]
  REG --> CHAT["App services + Chat API + UI shell"]
  CHAT --> FILES["Basic file understanding (keyword RAG)"]
  G1 --> EXE["Safe Execution Engine (no model attached)"]
  EXE --> G2{"G-EXEC"}
  CHAT --> CODE["Coding workspace: index, diffs, terminal, tests"]
  G2 --> CODE
  CODE --> P1["P1: memory/RAG, router, orchestrator roles, research, git, checkpoints UI"]
  EV0 --> P1
```

## 5. Steps

| Step | Content | Exit criterion |
|---|---|---|
| **S0** | Owner reviews the 18 uncommitted edits; commit them on `phase-2-foundation`; create `backup/pre-merge-2026-12-19`; push the branch; open a PR; owner merges after CI | `master` contains M0–M3; CI green on Windows + Linux; 72+ tests pass |
| **M4** | `runtime/` RuntimeManager (spawn, health, restart, backend CPU/Vulkan), `LlamaServerProvider` as default; in-process `llama-cpp-python` behind a deprecation flag | S8 closed; API responsive during generation (`/health` < 50 ms under load); kill runtime → auto-restart |
| **M4b** | `resources/`: inventory, monitor, admission, scheduler | Admission tests; monitor matches OS counters within 10% |
| **M4c** | Registry: catalogue, downloads with checksum + license, import, delete, fit verdict, benchmark command storing `benchmark_results` | Benchmark reproduces the Phase 1 numbers within ±15% |
| **E0** | `evaluation/` harness + datasets `qa-owner-30`, `code-small-40`, `fileqa-30`, `tool-exec-25`; speed/memory benchmarks | `vf eval run` stores a report |
| **M5** | App services, Alembic revisions for conversations/messages/projects, SSE chat API, React shell (Chat, Models, Settings, Activity); planner → Chat template + `/legacy/planner` | Chat acceptance tests; characterization tests unchanged |
| **M5b** | Basic file understanding: parse TXT/MD/code/PDF text/CSV, FTS5 chunks, citations | `fileqa-30` scored |
| **X0** | `execution/`: gateway, policy, staging, approvals, Job Object runner, shadow-git checkpoints, history, cancellation — tested **without** any model attached | G-EXEC passes |
| **M6** | Coding workspace: index (files, symbols, imports, BM25), ask-about-repo, proposed edits through X0, terminal, test execution | J3 journey works; `code-small-40` scored |
| **P1 steps** | Memory/RAG (G-MEM), Router (full), Orchestrator + roles, Research (G-NET), multi-file edits, Git, checkpoints UI, reports | Per-feature acceptance + eval |
| **M8** | Remove `visionforgeai/` shims when nothing imports them; keep v1 URLs if needed | Import-linter shows no v1 imports |

## 6. Pearl evaluation (optional, independent)

Pearl AI is an **independent product** with its own repository, roadmap and users. VisionForge does
not vendor, fork or import Pearl code, and Pearl gains no dependency on VisionForge.

| Option | Description | When considered |
|---|---|---|
| A (default) | VisionForge's native coding path (M6) | Always built |
| B | Optional external engine: VisionForge launches Pearl as a separate process over Pearl's MCP/JSON-RPC stdio interface, autonomous mode only, with every Pearl write routed into VisionForge's approval queue | After M6, only if Pearl scores better on `code-small-40` with the same local model, and the single-approval-surface rule ([07](07_SAFE_EXECUTION_ARCHITECTURE.md) §11) holds |
| C | No integration | If B fails its criterion |

MCP: VisionForge may offer an MCP **client** adapter for external tool servers in P2. It is not used
for local inference or internal communication.

## 7. Risks specific to migration

| Risk | Mitigation |
|---|---|
| Uncommitted local work is lost or conflicts | S0 first: commit, backup branch, push before anything else |
| Refactor breaks the planner | Characterization tests on every PR |
| Windows-specific process and path bugs | CI on `windows-latest`; Windows path corpus; Job Object tests |
| Two Python layouts (v1 and packages) coexist too long | M8 tracked with an import-linter budget that only decreases |
