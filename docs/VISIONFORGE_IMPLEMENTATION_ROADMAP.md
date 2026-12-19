# VisionForge AI — Implementation Roadmap

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Migration plan](VISIONFORGE_MIGRATION_PLAN.md) · [Feature matrix](VISIONFORGE_FEATURE_MATRIX.md)

> Durations assume **one developer working with an AI coding assistant, part-time**. They are
> planning estimates, not commitments. Each phase ends with a **gate**: it ships only when its exit
> criteria are met. **Nothing in this roadmap has been implemented yet.** As of this document, only
> the design and the hardware inspection are complete.

---

## 0. Prioritization

Score = value × feasibility on the current laptop. Video generation, parallel agents and inline
autocomplete score low because the hardware cannot deliver them well. Chat, document Q&A, coding
with approval, and cited research score highest.

## Phase 1 — Hardware and environment (≈ 2–3 days)

| Item | Status |
|---|---|
| Laptop inventory (CPU, RAM, GPU, storage, OS, CUDA) | ✅ Done 2026-12-18 ([Hardware](VISIONFORGE_HARDWARE_REQUIREMENTS.md)) |
| Python 3.12 + Git verified on PATH | ✅ Done 2026-12-18 |
| Confirm device ownership / policy (Windows 11 Enterprise) | ☐ Owner |
| Install Microsoft Visual C++ Redistributable (required by llama.cpp on Windows) | ✅ Done 2026-12-18 |
| Download llama.cpp prebuilt binaries b13465 (CPU + Vulkan), SHA-256 verified | ✅ Done 2026-12-18 |
| Download Qwen3.5-4B Q4_K_M + Qwen3-Embedding-0.6B Q8_0 (3.38 GB), SHA-256 verified | ✅ Done 2026-12-18 |
| Run benchmark protocol (Hardware §5); record results | ✅ Done ([baseline](benchmarks/2026-12-laptop-baseline.md)); 9B run and thermal run still open |
| Decide default model and CPU-vs-Vulkan backend from data | ✅ Qwen3.5-4B; CPU for chat, Vulkan for long prompts and embeddings |

**Gate:** measured tok/s and RAM recorded in `docs/benchmarks/`; default model confirmed.

## Phase 2 — Foundation recovery (≈ 1–2 weeks)

Migration steps **M0–M3**: characterization tests, CI, fixing imports (ai-core rename, lazy DB engine, model fixes), Alembic, unified Settings and provider interface, security baseline (S1–S11).

**Gate:** CI green on Windows + Linux; `pytest` collects and passes without PostgreSQL; security tests pass; v1 endpoints unchanged.

**Status (2026-12-19): done locally; CI not yet run on GitHub** (branch `phase-2-foundation` is not pushed).

| Gate item | Result |
|---|---|
| `pytest` without PostgreSQL | ✅ 72 tests pass (11 characterization, 45 unit, 16 security) |
| v1 endpoints unchanged | ✅ characterization tests untouched and green |
| Security tests | ✅ S1–S7, S9–S11 fixed; S8 moves to Phase 3 with the in-process provider |
| CI on Windows + Linux | ⏳ workflow written and its steps verified from a clean install of `requirements.lock` on Windows/Python 3.12; the Linux/Python 3.11 job runs for the first time on push |
| Live check | ✅ v1 API answered through llama-server + Qwen3.5-4B (first token 0.86 s) |

Deferred, by decision: owner account with login sessions (Phase 4, with the UI); `uv` was not
adopted (pip + `requirements.lock` covers reproducibility without a new tool).

## Phase 3 — Local AI runtime (≈ 1–2 weeks)

Migration step **M4**: RuntimeManager, llama-server provider, model catalogue, downloader with checksums and license display, RAM-budget check, model/runtime API, cheap health checks, basic benchmark command.

**Gate:** streaming chat via llama-server; API responsive during generation; crash auto-restart; benchmark stored.

## Phase 4 — AI Chat (≈ 3–4 weeks)

Conversations, history, branching edits, SSE streaming, stop/regenerate, model selector, thinking toggle, custom instructions, ContextManager with rolling summaries, sanitized Markdown, code blocks, export, full-text search; React UI shell (Dashboard, Chat, Models, Settings); document upload (PDF/DOCX/XLSX/CSV) with page-cited answers; image understanding via Qwen3.5-4B + mmproj; video-planner template.

**Gate:** product requirements A1–A12 and A14 pass acceptance tests; first token ≤ 3 s for short prompts on the laptop; the owner uses it daily for one week.

## Phase 5 — Coding workspace (≈ 4–6 weeks)

Workspaces, WorkspaceFS, file tree/viewer, indexing (files, symbols, graph), text and symbol search, Ask-about-repo, ChangeSets with per-hunk approval, checkpoints, terminal with command policy, test run + failure analysis, git status/diff/commit drafting, project memory; Pearl evaluation (Migration §4).

**Gate:** journey J3 works end to end; approval invariant tests pass; ≥ 50% of small-task diffs accepted without manual fix on the evaluation set.

## Phase 6 — Research workspace (≈ 3–4 weeks)

Search providers (SearXNG/Brave/Tavily/DDG), fetch + extract + rank, cited answers with Verified/Assumption/Experimental labelling, citation validator, local document research, notebooks, report export, research history.

**Gate:** ≥ 90% of factual claims cited correctly on a 20-question set; offline mode degrades cleanly.

## Phase 7 — Memory and knowledge (≈ 2–3 weeks)

Embedding pipeline, sqlite-vec + FTS5 hybrid retrieval, memory items with scopes, proposals with undo, Knowledge screen (view/edit/delete/forget), semantic conversation and code search.

**Gate:** deletion tests prove that rows, vectors and blobs are removed; memory never crosses project scope in tests.

## Phase 8 — Agent orchestration (≈ 4–5 weeks)

Orchestrator (Understand/Plan/Execute/Reflect), deterministic plan validator, computed confidence, role profiles (Coding, Debugging, Testing, Research; then Architecture, Documentation, Security, DevOps), workflows, Agents screen, execution log export, limits and recovery.

**Gate:** scripted-LLM integration tests for each workflow; safety-violation halt tests; three real tasks completed on the owner's repos with logs.

## Phase 9 — Multimodal (≈ 3–4 weeks, hardware-dependent)

OCR (Tesseract + VLM), speech-to-text (whisper.cpp), TTS (Kokoro), voice conversation, audio transcription/summary. Image generation and video understanding only if benchmarks are acceptable; video generation only on workstation hardware.

**Gate:** voice turn latency measured and documented; features hidden when hardware is insufficient.

## Phase 10 — Production hardening and packaging (≈ 2–3 weeks)

Installer for Windows (and Linux), auto-start of runtimes, backup/export, optional Docker Compose for server mode (API + PostgreSQL/pgvector + vLLM/llama-server), TLS for network mode, dependency audit, performance benchmarks as release gate, documentation, removal of v1 shims (M8).

**Gate:** clean install on a fresh Windows machine; all release gates green.

## Parallel track — Hardware decision

After Phase 1 benchmarks and ~4 weeks of daily use: decide on the **RAM upgrade to 64 GB** (Hardware §3, Configuration 2). Revisit an eGPU or workstation only if coding-agent latency remains the main blocker after that.

## Release gates (every phase)

1. Unit + integration tests green on Windows and Linux.
2. Approval invariant tests green (no unapproved write/command).
3. Security boundary tests green (path, command policy, CORS/Host, sanitizer).
4. No capability is marked "done" in docs or UI unless its acceptance test passes.
5. Performance numbers quoted in docs come from `docs/benchmarks/`, not estimates.

## Indicative timeline

| Month | Phases |
|---|---|
| 1 | 1, 2, 3 |
| 2 | 4 |
| 3 | 5 |
| 4 | 6, 7 |
| 5 | 8 |
| 6 | 9, 10 |

The first useful local product (Phases 1–4: private chat with documents and images) arrives in about two months.
