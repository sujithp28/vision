# 15 — VisionForge AI: Phased Implementation Roadmap

**Status:** Final draft for owner approval · **Date:** 2026-12-19

> Durations assume one developer working part-time with an AI coding assistant. They are planning
> estimates, not commitments. **Nothing beyond the existing Phase 1 benchmarks and migration steps
> M0–M3 (on a local branch) is implemented.** Large-scale implementation starts only after the owner
> approves this blueprint.

---

## 1. Overview

```mermaid
gantt
  dateFormat  YYYY-MM-DD
  title VisionForge roadmap (indicative)
  section P0 First usable release
  R0 Merge existing work, G-SEC            :r0, 2027-01-04, 7d
  R1 Runtime, Resource Manager, Registry   :r1, after r0, 21d
  R2 Evaluation framework v0               :r2, after r1, 7d
  R3 Chat + file understanding + UI shell  :r3, after r1, 28d
  R4 Safe Execution Engine (G-EXEC)        :r4, after r0, 21d
  R5 Coding workspace                      :r5, after r3, 35d
  section P1 Second release
  P1 Memory/RAG, routing, agents, research, git, checkpoints :p1, after r5, 70d
  section P2 Advanced
  P2 Vision, OCR, voice, VS Code, plugins, backends :p2, after p1, 70d
  section P3 Hardware-dependent
  P3 Only when hardware evidence allows :p3, after p2, 30d
```

## 2. P0 — First usable release (~4 months)

| Phase | Scope | Depends on | Gate |
|---|---|---|---|
| **R0 Foundation merge** | Commit the uncommitted Phase 2 edits, backup branch, push, PR, merge M0–M3 to `master`; CI green on Windows + Linux | Owner approval | **G-SEC** on `master` |
| **R1 Local runtime** | Runtime Manager (llama-server CPU/Vulkan, health, restart), Hardware Resource Manager (inventory, monitor, admission, queue), Model Registry (catalogue, download + checksum + license, import, delete, fit verdict, benchmark command) | R0 | S8 closed; benchmarks reproduce Phase 1 ±15%; unsafe load refused |
| **R2 Evaluation v0** | Harness, `qa-owner-30`, `qa-facts-50`, `code-small-40`, `fileqa-30`, `tool-exec-25`, speed/memory suite | R1 | Baseline report stored for Qwen3.5-4B |
| **R3 Chat** | Conversations, history, streaming, stop/regenerate/branch, thinking toggle, custom instructions, summarization, sanitized Markdown, resource bar, basic file understanding with citations, planner template | R1 | A1–A8, N6 acceptance; B-TTFT target met |
| **R4 Execution Engine** | Gateway, policy, staging, approvals, Job Object runner, command classifier, shadow-git checkpoints (engine-level), history, cancellation — no model attached | R0 | **G-EXEC** |
| **R5 Coding workspace** | Workspaces, file tree, viewer, diff UI, indexing (files, symbols, imports, BM25), code search, ask-about-repo, proposed edits, approval-controlled terminal, test execution and explanation | R3, R4 | J3 works; `code-small-40` baseline; zero unapproved writes |

**P0 release gate:** all release-gate tests green; evaluation report published with honest numbers;
owner uses it daily for one week.

## 3. P1 — Second release (~2–3 months)

Order chosen by dependency and value:

1. Local document RAG and project memory (embeddings, hybrid retrieval, Knowledge screen) — **G-MEM**.
2. Full Model Router (task category, capability, RAM, context, latency, fallback chain).
3. Orchestrator with role profiles: Coding, Debugging, Testing, Research; workflows first.
4. Research Lab: offline engine, then online engine with citation validator — **G-NET**.
5. Multi-file editing, Git integration (no push without explicit action), checkpoints UI.
6. Research reports; DOCX/XLSX parsing; semantic code and conversation search.
7. Evaluation datasets `debug-20`, `research-20`, `docqa-30`, `context-15`.

**Gate:** each feature's acceptance tests + evaluation scores stored; fabricated-citation rate 0 on
`research-20`.

## 4. P2 — Advanced release

Image understanding (mmproj), OCR, voice (whisper.cpp, Kokoro), advanced reasoning workflows,
remaining roles (Architecture, DevOps, Security, Documentation, Project Management), VS Code
extension over the local API, advanced memory, plugin ecosystem (plugins = tools that go through the
Execution Engine), additional backends (OpenAI-compatible, Ollama after evaluation), optional MCP
client adapter, optional Pearl engine evaluation, L2/L3 sandbox spikes.

## 5. P3 — Hardware-dependent

Parallel large-model inference, inline autocomplete, image generation, video understanding, video
generation, larger agent workloads. Each is unlocked by measured hardware capability, not by date.

## 6. Parallel tracks

| Track | Trigger |
|---|---|
| Hardware decision | After R2 + 4 weeks of use: compare 4B vs 9B on evaluation; follow the rule in [03](03_HARDWARE_REQUIREMENTS.md) §7.1 |
| Open benchmarks | Vulkan 8K prefill, thermal run, KV q8_0, 9B, small embedding model — during R1 |
| Device policy | Owner confirms laptop ownership before more downloads |

## 7. What the owner approves now

1. This blueprint as the basis for implementation.
2. R0: committing the uncommitted Phase 2 edits, pushing `phase-2-foundation` and opening a PR to `master` (owner merges).
3. Starting R1 and R4 after R0 merges.

No model downloads, runtime installs or hardware purchases are part of this approval.
