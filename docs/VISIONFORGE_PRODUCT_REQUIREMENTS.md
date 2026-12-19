# VisionForge AI — Product Requirements

**Status:** Draft for approval · **Date:** 2026-12-18 · **Owner:** VisionForge founder
**Related:** [Hardware](VISIONFORGE_HARDWARE_REQUIREMENTS.md) · [Models](VISIONFORGE_LOCAL_MODEL_STRATEGY.md) · [Architecture](VISIONFORGE_SYSTEM_ARCHITECTURE.md) · [Feature matrix](VISIONFORGE_FEATURE_MATRIX.md) · [Roadmap](VISIONFORGE_IMPLEMENTATION_ROADMAP.md)

---

## 1. Product vision

VisionForge AI is a **local-first AI workspace**. In one application it combines the
practical value people get today from four separate subscriptions:

| People use… | For… | VisionForge equivalent |
|---|---|---|
| ChatGPT | general assistance, documents, images, voice | **Chat** |
| Claude / Claude Code | long reasoning, careful coding | **Chat (reasoning mode)** + **Coding** |
| Cursor | editing a real repository with AI | **Coding workspace** |
| Perplexity | cited answers from the web | **Research lab** |

The defining product decisions:

1. **Local inference is the default.** Open-weight models run on the user's own machine. No account, no API key and no internet connection are needed for the core experience.
2. **External APIs are optional and explicit.** Users can add a cloud provider (OpenAI, Anthropic, OpenRouter, etc.) for tasks where a local model is not good enough. VisionForge always shows where a request is going. Nothing is sent off-device unless the user has turned that on.
3. **One memory, one orchestrator, one model manager** serve every module. A document uploaded in Chat can be found in Research. A decision made in a Coding session is remembered in that project.
4. **The user stays in control.** Every change to files, every shell command and every destructive action is shown as a proposal and applied only after approval.
5. **The platform is owned, not rented.** The code, prompts, data, memory and model choices all belong to the user, and the system runs the same on a laptop, a workstation or a private server.

### 1.1 Honest positioning

A laptop running a 4–9-billion-parameter open model **will not match frontier cloud models**
(GPT-5-class, Claude Opus-class) on hard reasoning, long autonomous coding tasks or breadth of
knowledge. VisionForge competes on **privacy, cost, ownership, offline availability and
integration**, not on raw model intelligence. The product must:

- set expectations in the UI (model size, speed, and "local" vs "cloud" badges on every answer);
- degrade gracefully (smaller context, slower answers) instead of failing;
- make it one click to escalate a single task to a stronger model (a bigger local model on a workstation, or an opt-in cloud provider).

## 2. Target users and personas

| Persona | Need | Primary modules |
|---|---|---|
| **Solo developer / founder** (primary: the owner) | Code, research and planning without four subscriptions; full control of data | Coding, Research, Chat |
| **Privacy-sensitive professional** | Analyze contracts, reports and spreadsheets without uploading them | Chat (documents), Knowledge |
| **Researcher / R&D engineer** | Compare papers, frameworks and repos; run small experiments; keep notebooks | Research, Knowledge, Coding |
| **Educator / content creator** (existing VisionForge v1 users) | Plan lessons and videos | Chat templates (the video planner becomes a template) |

## 3. Product principles (in priority order)

1. **Safety and consent before speed.** No silent writes, no silent shell commands, no silent network calls.
2. **Truthfulness over fluency.** Verified facts, assumptions and experimental results are labelled differently. Citations are required for research claims. "Tests pass" is only shown when tests actually ran.
3. **Works offline.** Every module has a defined offline mode (see §6).
4. **Hardware-aware.** The product knows what the machine can run and does not offer configurations that will fail or swap the machine to death.
5. **Simple before clever.** One model loaded at a time on small hardware. Agents are role profiles, not a swarm of concurrent processes.
6. **Portable.** The same code runs on a laptop (SQLite, CPU inference) and a server (PostgreSQL, GPU inference).

## 4. Functional requirements by module

Priority key: **P0** = required for first usable release (MVP) · **P1** = next release · **P2** = later · **P3** = needs better hardware or is exploratory.
Network key: 🟢 fully offline · 🟡 offline core, internet optional · 🔴 needs internet.

### Module A — AI Chat Assistant

| ID | Requirement | Pri | Net |
|---|---|---|---|
| A1 | Create, rename, pin, archive and delete conversations; multiple conversations | P0 | 🟢 |
| A2 | Persistent conversation history; resume any conversation | P0 | 🟢 |
| A3 | Token-by-token streaming; first token visible ≤ 3 s after send for prompts < 1,000 tokens on the current laptop with the default model | P0 | 🟢 |
| A4 | Stop generation; regenerate; edit a previous user message and branch | P0 | 🟢 |
| A5 | Markdown rendering with **sanitized** HTML, syntax-highlighted code blocks, copy button per block | P0 | 🟢 |
| A6 | Model selection per conversation; "thinking" (reasoning) toggle for hybrid-reasoning models | P0 | 🟢 |
| A7 | Custom instructions: global, per-project and per-conversation | P0 | 🟢 |
| A8 | Context retention across turns with automatic summarization when the context budget is exceeded | P0 | 🟢 |
| A9 | File upload: PDF, DOCX, XLSX/CSV, TXT/MD, source code; documents are parsed, chunked and attached with page/sheet references | P1 | 🟢 |
| A10 | Image understanding (attach image, ask questions) using a local vision-language model | P1 | 🟢 |
| A11 | Conversation search: full-text and semantic | P1 | 🟢 |
| A12 | Export conversation to Markdown, HTML and JSON | P1 | 🟢 |
| A13 | Follow-up question suggestions (optional, off by default on slow hardware) | P2 | 🟢 |
| A14 | Prompt templates library (includes the existing **video planner** templates) | P1 | 🟢 |
| A15 | Voice input/output (see Module E) | P2 | 🟢 |

### Module B — AI Coding Workspace

| ID | Requirement | Pri | Net |
|---|---|---|---|
| B1 | Open a local folder or Git repository as a **workspace**; all file access confined to it | P0 | 🟢 |
| B2 | File tree, file viewer, diff viewer | P0 | 🟢 |
| B3 | Repository indexing: file inventory, language detection, symbol extraction, import graph; incremental re-index on change | P0 | 🟢 |
| B4 | Code search: exact (ripgrep-style), symbol and semantic (embeddings) | P0 / P1 (semantic) | 🟢 |
| B5 | "Ask about this codebase": explain a file, function, or flow with references to file:line | P0 | 🟢 |
| B6 | Proposed edits shown as unified diffs; **apply / reject per file and per hunk**; nothing reaches disk before approval | P0 | 🟢 |
| B7 | Multi-file edit proposals in one reviewable change set | P1 | 🟢 |
| B8 | Terminal: run commands in the workspace; commands proposed by AI require approval; dangerous commands blocked or double-confirmed | P0 | 🟢 |
| B9 | Test execution and test-failure analysis ("run tests → explain failure → propose fix → re-run") | P1 | 🟢 |
| B10 | Test generation for a selected file or function | P1 | 🟢 |
| B11 | Refactoring (rename, extract) with diff review | P1 | 🟢 |
| B12 | Debugging assistant: paste/capture error and stack trace, locate code, hypothesize, propose fix | P1 | 🟢 |
| B13 | Git: status, diff, stage, commit-message drafting, branch create/switch; push only on explicit user action | P1 | 🟡 |
| B14 | Pull request assistance: summarize branch diff, draft PR description, AI code review of a diff | P2 | 🟡 (GitHub API needs internet) |
| B15 | Documentation generation (docstrings, README sections) via diff review | P2 | 🟢 |
| B16 | Project memory: conventions, decisions, "don't touch" paths, build/test commands | P1 | 🟢 |
| B17 | Checkpoints: snapshot before applying an AI change set; one-click restore | P1 | 🟢 |
| B18 | IDE integration (VS Code extension talking to the local VisionForge API) | P2 | 🟢 |
| B19 | Inline AI autocomplete (fill-in-the-middle) | P3 on current laptop (latency), P2 on upgraded hardware | 🟢 |

### Module C — AI Research Lab

| ID | Requirement | Pri | Net |
|---|---|---|---|
| C1 | Web search → fetch → extract → rank → answer **with numbered citations** to the fetched sources | P1 | 🔴 |
| C2 | Every research answer separates **Verified (cited)**, **Assumption / model knowledge (uncited)** and **Experimental result (measured here)** | P1 | 🟡 |
| C3 | Local document research: ask across uploaded PDFs/papers with page-level citations | P1 | 🟢 |
| C4 | Technical documentation search (fetch and cache docs sites the user adds) | P2 | 🔴 fetch / 🟢 cached |
| C5 | Research paper analysis: structured summary (problem, method, results, limitations), comparison table across papers | P2 | 🟢 for local PDFs |
| C6 | Technology and repository comparison reports (feature matrix with sources) | P2 | 🟡 |
| C7 | Research notebooks: Markdown notes + saved sources + AI summaries in one place | P2 | 🟢 |
| C8 | Experiment design → run a script in a sandboxed workspace → record measured results into the notebook | P2 | 🟢 |
| C9 | Benchmark comparisons (models, libraries) with measured numbers and environment recorded | P2 | 🟢 |
| C10 | Technical report generation (Markdown/HTML/PDF export) from notebook contents | P2 | 🟢 |
| C11 | Research history and reusable knowledge base (all fetched sources stored, deduplicated, searchable) | P1 | 🟢 |
| C12 | Search provider is pluggable: self-hosted SearXNG (recommended), or a keyed API (Brave, Tavily); DuckDuckGo HTML as a no-key fallback | P1 | 🔴 |

### Module D — AI Agent System

| ID | Requirement | Pri | Net |
|---|---|---|---|
| D1 | Central orchestrator that plans, decomposes and runs tasks step by step | P1 | 🟢 |
| D2 | Agent **roles**: Coding, Research, Architecture, Debugging, Testing, DevOps, Security, Documentation, Project Manager. Each role is a profile (instructions + allowed tools + preferred model), not a separate process | P1 (Coding, Research, Debugging, Testing) / P2 (others) | 🟢 |
| D3 | Shared task context: plan, artifacts, findings visible to every step | P1 | 🟢 |
| D4 | Progress tracking: live step list, current tool call, elapsed time, tokens | P1 | 🟢 |
| D5 | Approval workflow: plan approval (optional), and mandatory approval for writes, commands, network calls to new domains and any destructive action | P0 (for any agent that writes) | 🟢 |
| D6 | Failure recovery: retry transient errors, re-plan on failed steps, stop on safety violations, budget limits (steps, time, tokens) | P1 | 🟢 |
| D7 | Execution log: every prompt, model, tool call, result, approval decision; viewable and exportable | P1 | 🟢 |
| D8 | Cancel any running task at any time | P0 | 🟢 |
| D9 | Parallel agents | P3 on current laptop (one model, CPU-bound); P2 on workstation | 🟢 |

### Module E — Multimodal AI

| ID | Requirement | Pri on current laptop | Net |
|---|---|---|---|
| E1 | Image understanding (VLM) | P1 | 🟢 |
| E2 | OCR of images and scanned PDFs | P1 | 🟢 |
| E3 | Document intelligence: layout-aware parsing of PDF/DOCX/XLSX, tables | P1 | 🟢 |
| E4 | Speech-to-text (dictation, file transcription) | P2 | 🟢 |
| E5 | Text-to-speech | P2 | 🟢 |
| E6 | Voice conversation (STT → LLM → TTS loop) | P2 (expect 3–8 s turn latency) | 🟢 |
| E7 | Audio analysis (transcribe + summarize + speaker turns) | P2 | 🟢 |
| E8 | Image generation | P3 (≈1 min per small image on CPU) | 🟢 |
| E9 | Video understanding (sample frames + transcript → VLM summary) | P3 | 🟢 |
| E10 | Video generation | **Not feasible on current laptop.** Workstation-only or optional cloud | 🟢 on workstation / 🔴 cloud |

### Module F — Memory and Personal Knowledge

| ID | Requirement | Pri | Net |
|---|---|---|---|
| F1 | Memory types: conversation, user preferences, project, repository, research, document | P1 | 🟢 |
| F2 | Embeddings with a local embedding model; hybrid retrieval (keyword BM25 + vector) | P1 | 🟢 |
| F3 | Vector storage local by default (SQLite + sqlite-vec); pluggable for server (pgvector) | P1 | 🟢 |
| F4 | Retrieval-augmented generation with source attribution in answers | P1 | 🟢 |
| F5 | **Transparent memory**: a Knowledge screen lists every memory item, its source, scope and when it was created/used | P1 | 🟢 |
| F6 | **Editable and deletable**: delete one item, a whole scope (project, conversation) or everything; deletion removes rows, vectors and stored files | P1 | 🟢 |
| F7 | Memory writes are visible: when the assistant saves a memory, the UI shows it and offers undo | P1 | 🟢 |
| F8 | Memory is scoped: project memory never leaks into another project's context unless the user links them | P1 | 🟢 |

### Module G — Model Management

| ID | Requirement | Pri | Net |
|---|---|---|---|
| G1 | Model catalogue: curated list with size, quantization, license, capabilities, hardware fit (fits / tight / won't fit) for *this* machine | P0 | 🟢 (catalogue ships with app) |
| G2 | Download models (Hugging Face GGUF) with progress, resume, checksum verification and license display before download | P0 | 🔴 |
| G3 | Import local GGUF files | P0 | 🟢 |
| G4 | Compatibility check before load: RAM needed (weights + KV cache at chosen context) vs. currently free RAM | P0 | 🟢 |
| G5 | Storage management: disk usage per model, delete model | P0 | 🟢 |
| G6 | Load / unload / switch models; default model per role (chat, coding, embedding, vision, speech) | P0 | 🟢 |
| G7 | Health checks that do **not** run a full inference on every request | P0 | 🟢 |
| G8 | Built-in benchmark: prompt-processing tok/s, generation tok/s, load time, peak RAM; results stored per machine | P1 | 🟢 |
| G9 | Resource monitor: CPU, RAM, iGPU/GPU, VRAM where available, active model, queue | P1 | 🟢 |
| G10 | Multiple backends: llama.cpp server (default), Ollama, any OpenAI-compatible endpoint (LM Studio, vLLM on a workstation), optional cloud providers | P0 (llama.cpp) / P1 (others) | 🟢 / 🔴 for cloud |

## 5. Non-functional requirements

| Area | Requirement |
|---|---|
| Privacy | No telemetry. No outbound network call unless initiated by a feature the user enabled (download, web search, cloud provider). Outbound calls are logged. |
| Security | See [Security design](VISIONFORGE_SECURITY_DESIGN.md). Bind to `127.0.0.1` by default; authentication required for any non-loopback binding. |
| Performance (current laptop) | Default chat model ≥ 6 generated tok/s; UI interactions < 100 ms; app start (without model) < 3 s; model switch < 15 s. Targets are validated by the Phase 1 benchmark. |
| Reliability | A model crash never takes down the API; the runtime supervisor restarts it and the UI reports it. |
| Portability | Windows 11 first (the owner's machine); Linux and macOS supported by design (no Windows-only dependencies in core). |
| Data | All user data under one data directory; one-command backup/export; schema migrations via Alembic. |
| Observability | Structured logs, per-request IDs, execution log for agents, local metrics. |
| Accessibility | Keyboard navigation, visible focus, WCAG AA contrast, respects reduced-motion. |

## 6. Offline vs online capability summary

| Works fully offline 🟢 | Needs internet 🔴 |
|---|---|
| Chat, reasoning, document Q&A, image understanding, OCR | Web search and fetching web pages (Research C1, C4) |
| Coding workspace: index, search, explain, edit, test, local git | Model downloads |
| Memory, knowledge base, semantic search | GitHub API (PRs, issues), `git push/pull` |
| Speech-to-text, text-to-speech, voice chat | Optional cloud LLM providers |
| Agents (with local tools) | Video generation (unless run on a workstation) |
| Model management for already-downloaded models | Fetching documentation sites not yet cached |

## 7. Out of scope (for now)

- Multi-tenant SaaS hosting and billing (the old v1 `PROGRESS_SUMMARY.md` "ready for monetization" claim is withdrawn until auth, quotas and security are implemented).
- Training or fine-tuning models (LoRA fine-tuning may be revisited on workstation hardware).
- Mobile apps.
- Running multiple large models simultaneously on the current laptop.

## 8. Success metrics

| Metric | Target (first usable release) |
|---|---|
| Daily use replaces at least one paid subscription for the owner | Self-reported after 4 weeks |
| Chat answer helpfulness on owner's own 30-prompt evaluation set | ≥ 70% rated "useful" with default local model |
| Coding: proposed diffs accepted without manual fix | ≥ 50% on small, single-file tasks |
| Research: answers where every factual claim has a valid citation | ≥ 90% |
| Zero unapproved writes or commands | 100% (release gate) |
| Crash-free sessions | ≥ 99% |

## 9. Open questions for the owner

1. **Is this laptop personally owned?** It runs Windows 11 *Enterprise*. If it is an employer device, hardware upgrades and model downloads may need approval.
2. Is a cloud provider acceptable as an *opt-in* escalation path for hard coding tasks, or must the product be strictly local-only?
3. Should VisionForge v1's video planner remain a first-class feature or become a Chat template (recommended)?
4. Desktop app (Tauri/Electron wrapper) or browser at `http://127.0.0.1:<port>` for the first release? (Recommended: browser first.)
