# 01 — VisionForge AI: Final Product Requirements

**Status:** Final draft for owner approval · **Date:** 2026-12-19
**Supersedes:** `docs/VISIONFORGE_PRODUCT_REQUIREMENTS.md` (2026-12-18). Changes are listed in [00_README.md §2](00_README.md#2-major-changes-from-the-original-product-requirements).

---

## 1. Product definition

VisionForge AI is **one local-first AI product**. It gives one person, on their own machine, the
practical capabilities they would otherwise get from ChatGPT, Claude / Claude Code, Cursor and
Perplexity:

| Capability | What VisionForge provides |
|---|---|
| 1. Conversational AI | Chat with history, streaming, branching, custom instructions |
| 2. Reasoning and complex tasks | Thinking mode, planned multi-step tasks, reflection |
| 3. AI-powered software development | Coding workspace, proposed diffs, approval-controlled terminal, tests |
| 4. Repository intelligence | Indexing, symbol graph, code search, "ask about this repo" |
| 5. Research and R&D | Offline research over local sources, online research with verified citations |
| 6. Multimodal | File understanding (P0), images and OCR (P2), voice (P2) |
| 7. AI agents | One orchestrator with role profiles |
| 8. Memory and knowledge | One scoped memory store; visible, editable, deletable |
| 9. Model management | Registry, downloads, compatibility checks, routing, monitoring |
| 10. Controlled execution | A separate Safe Execution Engine; nothing runs without policy and approval |

**Local open-weight models are the primary intelligence.** Cloud providers are optional, off by
default, and every cloud call requires explicit user consent (§5).

### 1.1 Honest positioning

On the owner's laptop the default model is a 4-billion-parameter open model (measured 10.6 tok/s,
see [03](03_HARDWARE_REQUIREMENTS.md)). That model **does not match** frontier cloud models on hard
reasoning, long autonomous coding or breadth of knowledge. VisionForge competes on privacy,
cost, ownership, offline availability and integration. No document, UI string or release note may
claim parity with a commercial product unless the evaluation system ([14](14_TESTING_AND_EVALUATION.md))
has measured it on a stated dataset.

## 2. Users

| Persona | Primary need |
|---|---|
| Solo developer / founder (the owner, primary) | Code, research and planning without four subscriptions, with full control of data |
| Privacy-sensitive professional | Ask questions about private documents without uploading them |
| Researcher / R&D engineer | Compare papers and repositories, run small measured experiments |
| Existing VisionForge v1 users | Keep the video planner working (it becomes a Chat template, and its endpoint stays) |

## 3. Principles (in priority order)

1. **Safety and consent before speed.** AI proposes; the Execution Engine decides; the user approves.
2. **Truthfulness.** Verified (cited), model knowledge (uncited) and measured results are always labelled differently. "Tests pass" only after tests ran.
3. **Hardware-aware.** The product never offers a configuration the Resource Manager has measured as unsafe.
4. **One of everything.** One orchestrator, one inference runtime to start, one memory store, one execution engine.
5. **Offline by default.** Every module has a defined offline behaviour.
6. **Evidence over claims.** Every performance or quality statement comes from the evaluation system.

## 4. Requirements by release

Priority: **P0** first usable release · **P1** second release · **P2** advanced release · **P3** hardware-dependent.
IDs from the original document are kept where the requirement survived; new IDs start with `N`.

### 4.1 P0 — First usable release

| ID | Requirement | Acceptance test (summary) |
|---|---|---|
| N1 | **Secure foundation**: loopback bind, Host/Origin checks, no wildcard CORS, sanitized rendering, no secret placeholders, cheap health checks | Security test suite green ([10](10_SECURITY_ARCHITECTURE.md) §6) |
| N2 | **Recovered AI Core**: one provider interface, one Settings, importable packages, tests collected and green without PostgreSQL | `pytest` green on Windows; v1 characterization tests unchanged |
| N3 | **Local model runtime**: llama.cpp `llama-server` managed out-of-process; start, stop, health, crash restart | Kill the runtime during a request → API stays up, error shown, auto-restart |
| G1–G7 | **Model Registry**: catalogue with size, quantization, license, capabilities, hardware fit; download with checksum and license display; import local GGUF; delete; default model per role | Registry round-trip tests; checksum mismatch refused |
| N4 | **Hardware compatibility checks**: fit verdict (fits / tight / won't fit) before load, from measured free RAM and estimated weights + KV cache | Loading a model whose estimate exceeds the budget is refused with an explanation |
| N5 | **Model resource monitoring**: RAM, CPU, iGPU, shared GPU memory, model RSS, KV cache use, active requests | Monitor values match OS counters within 10% |
| A1–A8 | **AI Chat**: conversations, persistent history, token streaming, stop/regenerate, sanitized Markdown, model per conversation, thinking toggle, custom instructions, context summarization | Chat acceptance suite; first token ≤ 3 s for a < 1,000-token prompt on the laptop |
| N6 | **Basic file understanding**: attach TXT, MD, source code, PDF (text layer) and CSV; answers cite file and page/line | Evaluation set "file-QA" scored |
| B1–B3, B5 | **Coding workspace**: open folder confined to workspace, file tree, viewer, diff viewer, repository indexing (files, languages, symbols, imports; BM25), ask-about-repo with `file:line` references | Index of the `vision` repo completes; answers cite real lines |
| B4 | Code search: exact and symbol (semantic search is P1) | Search tests |
| B6 | **Proposed code edits**: unified diff, apply/reject per file and per hunk, nothing on disk before approval | Approval invariant test ([07](07_SAFE_EXECUTION_ARCHITECTURE.md) §8) |
| B8 | **Approval-controlled terminal**: AI-proposed commands need approval; dangerous commands blocked or double-confirmed | Command policy tests |
| B9a | **Test execution**: run the project's test command through the terminal, capture results, explain failures | Runs `pytest` on the `vision` repo and reports real counts |
| D5, D8 | Approval workflow for every write and command; cancel any running task | Cancellation test |
| N7 | **Basic evaluation framework**: harness, first datasets (QA, coding, file-QA, tool execution), speed/memory benchmarks, stored results | `vf eval run` produces a stored report |

### 4.2 P1 — Second release

| ID | Requirement |
|---|---|
| C1–C3, C11, C12 | **Research Lab**: offline research over local sources; online search → fetch → extract → verify → cite; claim labelling |
| F2–F4 | **Local document RAG**: embeddings (local), hybrid BM25 + vector retrieval, source attribution |
| F1, F5–F8, B16 | **Project memory** and scoped memory with the Knowledge screen (view, edit, delete) |
| N8 | **Model routing**: task category, capability, RAM, context, latency ([05](05_MODEL_ROUTER_DESIGN.md)) |
| D1–D4, D6, D7 | **Agent orchestration**: one orchestrator with role profiles ([06](06_AGENT_ORCHESTRATION_DESIGN.md)) |
| C1, C2 | **Web research and citations** with a citation validator |
| B7 | **Multi-file editing** in one change set |
| B13 | **Git integration**: status, diff, stage, commit drafting, branch; push only on explicit user action |
| B17 | **Checkpoints** before every applied change set, one-click restore |
| C10 | **Research reports** (Markdown/HTML export) |
| B4b, A11 | Semantic code and conversation search |
| B10–B12 | Test generation, refactoring, debugging assistant |
| A9, A12, A14 | Full document upload (DOCX, XLSX), export, prompt templates (video planner) |

### 4.3 P2 — Advanced release

Image understanding (E1), OCR (E2), document layout intelligence (E3), voice: STT, TTS and voice chat
(E4–E7), advanced reasoning workflows, VS Code integration (B18), advanced memory (automatic
memory proposals, consolidation), plugin ecosystem, additional inference backends (Ollama,
OpenAI-compatible endpoints, vLLM on suitable GPU hardware), PR assistance (B14), documentation
generation (B15), research notebooks and experiments (C4–C9).

### 4.4 P3 — Hardware-dependent

Parallel large-model inference (D9), inline autocomplete (B19), image generation (E8), video
understanding (E9), video generation (E10), larger agent workloads. Each P3 feature is hidden in the
UI unless the Resource Manager's measured profile meets that feature's minimum
([03](03_HARDWARE_REQUIREMENTS.md) §6).

## 5. Cloud consent requirements

| ID | Requirement |
|---|---|
| CC1 | No cloud provider is configured at install. Adding one is an explicit settings action. |
| CC2 | Each cloud request shows the provider, model and what is being sent, and needs approval. The user can grant "allow for this conversation" but never a global silent default. |
| CC3 | Project content marked "local only" can never be routed to a cloud provider, even with consent. |
| CC4 | Every outbound call (cloud model, web search, download) is recorded in the network log. |
| CC5 | Answers show a **Local** or **Cloud** badge with the model name. |

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Privacy | No telemetry. No outbound call unless started by a feature the user enabled. |
| Security | [10](10_SECURITY_ARCHITECTURE.md). Loopback by default; token required for any non-loopback bind. |
| Performance | Targets are **benchmarks, not guarantees** ([14](14_TESTING_AND_EVALUATION.md) §5). Measured baseline on the laptop is in [03](03_HARDWARE_REQUIREMENTS.md). |
| Reliability | A runtime crash never takes down the API. Unfinished change sets survive an app restart. |
| Portability | Windows 11 first; no Windows-only dependency in core logic. |
| Data | One data directory; export and delete; Alembic migrations. |
| Accessibility | Keyboard navigation, visible focus, WCAG AA contrast. |

## 7. Out of scope

Multi-tenant SaaS and billing; model training and fine-tuning; mobile apps; running more than one
large model at once on the current laptop; making Pearl or MCP a required dependency.

## 8. Success metrics (first usable release)

| Metric | Target | Measured by |
|---|---|---|
| Unapproved writes or commands | **0** (release gate) | Approval invariant tests + execution history audit |
| Chat usefulness on the owner's 30-prompt set | ≥ 70% "useful" | Eval dataset `qa-owner-30` |
| Small single-file coding tasks accepted without manual fix | ≥ 50% | Eval dataset `code-small-40` |
| File-QA answers with a correct file/page citation | ≥ 90% | Eval dataset `fileqa-30` |
| Crash-free sessions | ≥ 99% | Local crash log |
| Owner replaces at least one paid subscription | Self-reported after 4 weeks | — |

## 9. Open questions for the owner

1. **Is the laptop personally owned?** It runs Windows 11 *Enterprise*. Model downloads, runtimes and any RAM upgrade may need the employer's approval.
2. Is cloud escalation acceptable at all, under the consent rules in §5? (The design works with it permanently off.)
3. Browser UI at `http://127.0.0.1` for P0, with a desktop shell later? (Recommended.)
