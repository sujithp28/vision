# VisionForge AI — Feature Comparison Matrix

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Product requirements](VISIONFORGE_PRODUCT_REQUIREMENTS.md) · [Hardware](VISIONFORGE_HARDWARE_REQUIREMENTS.md) · [Models](VISIONFORGE_LOCAL_MODEL_STRATEGY.md) · [Roadmap](VISIONFORGE_IMPLEMENTATION_ROADMAP.md)

> **Reading this matrix**
> - Competitor columns describe the *kind* of capability those products offer in general. Their exact features, limits and plans change often and are not re-verified here.
> - **VisionForge status today: nothing below is implemented in the new architecture.** The existing v1 code has only basic text generation, SSE streaming and the video planner.
> - **HW:** L = current laptop (16 GB, CPU) · U = after 64 GB RAM upgrade · W = GPU workstation.
> - **Complexity:** S (days) · M (1–2 weeks) · L (3–6 weeks) · XL (> 6 weeks).
> - **Priority:** P0 (MVP) · P1 · P2 · P3 (hardware-limited / exploratory).
> - **Net:** 🟢 offline · 🟡 offline core, internet optional · 🔴 internet required.

---

## 1. Conversation (ChatGPT / Claude-style)

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | Local model | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|---|
| Multi-conversation chat + history | ✔ | ✔ | ✔ (chat panel) | ✔ | Persistent threads, pin/archive, branching edits | Qwen3.5-4B | L | M | P0 | 🟢 |
| Streaming responses | ✔ | ✔ | ✔ | ✔ | SSE token stream + phase indicators | any | L | S | P0 | 🟢 |
| Reasoning mode | ✔ | ✔ | ✔ | ✔ | Thinking toggle on hybrid models | Qwen3.5-4B/9B (thinking) | L (slow) / U | S | P0 | 🟢 |
| Model selection | ✔ | ✔ | ✔ | ✔ | Any installed local model + opt-in cloud | — | L | S | P0 | 🟢 |
| Custom instructions | ✔ | ✔ (projects) | ✔ (rules) | ✔ (spaces) | Global / project / conversation | — | L | S | P0 | 🟢 |
| Markdown, code blocks, copy | ✔ | ✔ | ✔ | ✔ | Sanitized rendering, highlighted code | — | L | S | P0 | 🟢 |
| PDF / Word / spreadsheet analysis | ✔ | ✔ | partial | ✔ | Parse → chunk → page/sheet-cited answers | Qwen3.5-4B + embeddings | L | M | P1 | 🟢 |
| Image understanding | ✔ | ✔ | ✔ | ✔ | Attach image → VLM answer | Qwen3.5-4B (native vision) | L | M | P1 | 🟢 |
| Conversation search | ✔ | ✔ | — | ✔ | FTS + semantic | Qwen3-Embedding-0.6B | L | M | P1 | 🟢 |
| Export | ✔ | ✔ | — | ✔ | Markdown / HTML / JSON | — | L | S | P1 | 🟢 |
| Long context (100K+) | ✔ | ✔ | ✔ | ✔ | 16–32K on laptop with summaries + RAG; longer on W | — | L limited / W | M | P1 | 🟢 |
| Voice conversation | ✔ | ✔ | — | ✔ | whisper.cpp → LLM → Kokoro | whisper small, Kokoro-82M | L (3–8 s turns) | M | P2 | 🟢 |
| Image generation | ✔ | — | — | ✔ | stable-diffusion.cpp | SD-class checkpoint (license per model) | L (~1 min) / W | M | P3 | 🟢 |
| Memory across chats | ✔ | ✔ | ✔ (rules/memories) | ✔ | Transparent, scoped, deletable memory | embeddings | L | M | P1 | 🟢 |
| Works offline | ✖ | ✖ | ✖ | ✖ | **✔ core features** | local models | L | — | P0 | 🟢 |
| Data stays on device | ✖ | ✖ | ✖ (cloud models) | ✖ | **✔ by default** | — | L | — | P0 | 🟢 |

## 2. Coding (Claude Code / Cursor-style)

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | Local model | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|---|
| Open local repository | partial | ✔ (Claude Code) | ✔ | — | Registered workspace, confined access | — | L | S | P0 | 🟢 |
| Repository indexing + symbols | — | ✔ | ✔ | — | Files, symbols, import graph, incremental | — (parsers) | L | L | P0 | 🟢 |
| Semantic code search | — | partial | ✔ | — | Hybrid BM25 + vectors | Qwen3-Embedding-0.6B | L | M | P1 | 🟢 |
| Code explanation | ✔ | ✔ | ✔ | ✔ | Explanations with file:line references | Qwen3.5-4B | L | M | P0 | 🟢 |
| Code generation | ✔ | ✔ | ✔ | ✔ | Generated as reviewable diffs | Qwen3.5-4B / 9B; MoE coder on U | L / U better | M | P0 | 🟢 |
| Inline / multi-file editing | — | ✔ | ✔ | — | ChangeSets, per-hunk approval, checkpoints | same | L (single-file good; multi-file weak) / U | L | P0 single / P1 multi | 🟢 |
| Refactoring | ✔ (advice) | ✔ | ✔ | — | Rename/extract via diffs | same | L / U | M | P1 | 🟢 |
| Debugging + error analysis | ✔ | ✔ | ✔ | ✔ | Run → capture → localize → fix proposal | same (thinking on) | L slow / U | M | P1 | 🟢 |
| Terminal execution | — | ✔ | ✔ | — | Approved commands, policy tiers | — | L | M | P0 | 🟢 |
| Test generation / execution / failure analysis | partial | ✔ | ✔ | — | Workflow `fix_failing_test` | same | L / U | M | P1 | 🟢 |
| Git integration, branches, commit drafting | — | ✔ | ✔ | — | Local git; push only by explicit user action | Qwen3.5-4B | L | M | P1 | 🟡 |
| Pull request assistance + code review | ✔ (paste) | ✔ | ✔ | — | Diff summary, PR description, review findings | same | L / U | M | P2 | 🟡 / 🔴 GitHub |
| Documentation generation | ✔ | ✔ | ✔ | — | Docstrings/README via diffs | same | L | S | P2 | 🟢 |
| IDE integration | — | ✔ (extensions) | ✔ (is the IDE) | — | VS Code extension → local API | — | L | L | P2 | 🟢 |
| AI autocomplete (FIM) | — | — | ✔ | — | Fill-in-the-middle completion | Qwen2.5-Coder-1.5B/7B FIM | **W** (latency on L too high) | L | P3 | 🟢 |
| Autonomous multi-step coding agent | partial | ✔ | ✔ | — | Orchestrator + workflows + approvals | MoE coder (U) or stronger (W) | L weak / U / W | XL | P1 | 🟢 |
| Project-specific memory | ✔ (projects) | ✔ (CLAUDE.md) | ✔ (rules) | — | Project memory + conventions | embeddings | L | M | P1 | 🟢 |
| Review before apply | n/a | ✔ | ✔ | n/a | **Mandatory for all AI writes** | — | L | M | P0 | 🟢 |

## 3. Research (Perplexity-style)

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | Local model | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|---|
| Web search with citations | ✔ | ✔ | ✔ (docs/web) | ✔ | Search → fetch → rank → cited answer | Qwen3.5-4B + embeddings | L | L | P1 | 🔴 |
| Verified / assumption / experimental labelling | — | — | — | partial | **First-class** | same | L | M | P1 | 🟡 |
| Technical documentation search | ✔ | ✔ | ✔ | ✔ | Cached doc sets per project | same | L | M | P2 | 🔴 fetch / 🟢 cached |
| Research paper / PDF analysis | ✔ | ✔ | — | ✔ | Structured summaries, comparison tables | same | L | M | P2 | 🟢 |
| Multi-source comparison | ✔ | ✔ | — | ✔ | Matrix with per-cell citations | same | L | M | P2 | 🟡 |
| Repository / technology comparison | partial | partial | — | partial | Clone/read + feature matrix | same | L | M | P2 | 🔴 clone |
| Experiment design + execution | partial (code interpreter) | partial | — | — | Run scripts in workspace; record measured results | same | L | L | P2 | 🟢 |
| Benchmark comparisons | — | — | — | — | Model/library benchmarks stored with environment | — | L | M | P2 | 🟢 |
| Research notebooks | partial (canvas) | partial (artifacts) | — | ✔ (pages/spaces) | Notes + sources + results | — | L | M | P2 | 🟢 |
| Report generation | ✔ | ✔ | — | ✔ | Markdown/HTML/PDF export | same | L | S | P2 | 🟢 |
| Research history + knowledge base | ✔ | ✔ | — | ✔ | Deduplicated source library | embeddings | L | M | P1 | 🟢 |

## 4. Agents

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | Local model | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|---|
| Task planning + decomposition | ✔ (agent) | ✔ | ✔ | ✔ (deep research) | Orchestrator with deterministic validator | reasoning role | L / U | L | P1 | 🟢 |
| Specialized roles (9) | — | ✔ (subagents) | partial | — | Role profiles with tool allow-lists | same model | L | M | P1/P2 | 🟢 |
| Approval workflows | ✔ | ✔ | ✔ | — | Unified approval inbox | — | L | M | P0 | 🟢 |
| Progress tracking + execution logs | partial | ✔ | ✔ | partial | Live steps + exportable log | — | L | M | P1 | 🟢 |
| Failure recovery | ✔ | ✔ | ✔ | ✔ | Retry / re-plan / halt on safety | — | L | M | P1 | 🟢 |
| Parallel agents | ✔ (cloud) | ✔ | ✔ | ✔ | Independent steps in parallel | needs multiple decode slots | **W** | M | P3 | 🟢 |

## 5. Multimodal

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | Local model | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|---|
| OCR | ✔ | ✔ | — | ✔ | Tesseract + VLM for hard layouts | Tesseract 5; Qwen3.5-4B | L | S | P1 | 🟢 |
| Document intelligence (layout, tables) | ✔ | ✔ | — | ✔ | Docling-class parser + VLM | same | L | M | P1 | 🟢 |
| Speech-to-text | ✔ | ✔ | — | ✔ | whisper.cpp | whisper small / large-v3-turbo | L | S | P2 | 🟢 |
| Text-to-speech | ✔ | ✔ | — | ✔ | Kokoro / Piper | Kokoro-82M | L | S | P2 | 🟢 |
| Audio analysis | ✔ | partial | — | partial | Transcribe + summarize + speaker turns | whisper + LLM | L | M | P2 | 🟢 |
| Video understanding | ✔ | partial | — | partial | Frame sampling + transcript → VLM | Qwen3.5-4B + whisper | L (slow) / W | L | P3 | 🟢 |
| Video generation | ✔ (Sora) | — | — | — | Wan-family models | — | **W only** (or opt-in cloud) | XL | P3 | 🟢 on W |

## 6. Platform and model management

| Capability | ChatGPT | Claude | Cursor | Perplexity | VisionForge target | HW | Cx | Pri | Net |
|---|---|---|---|---|---|---|---|---|---|
| Browse / download / import models | — | — | — | — | Catalogue with license + fit check; HF download with checksum; GGUF import | L | M | P0 | 🔴 download / 🟢 import |
| Compatibility check vs. this machine | — | — | — | — | RAM/VRAM estimate incl. KV cache | L | S | P0 | 🟢 |
| Benchmarking + health + resource monitor | — | — | — | — | Measured pp/tg tok/s, load time, RAM | L | M | P1 | 🟢 |
| Load / unload / switch | — | — | — | — | RuntimeManager with RAM budget | L | M | P0 | 🟢 |
| Multiple backends | — | — | ✔ (BYO keys) | — | llama.cpp, Ollama, OpenAI-compatible, optional cloud | L | M | P0/P1 | 🟢/🔴 |
| No subscription cost | ✖ | ✖ | ✖ | ✖ | ✔ (hardware + electricity only) | L | — | — | — |
| Model intelligence ceiling | Frontier | Frontier | Frontier (via providers) | Frontier | **Small open models on L; mid-size MoE on U; strong open models on W** | — | — | — | — |

## 7. Summary: what the current laptop can deliver

| Tier | Capabilities |
|---|---|
| **Good on laptop (L)** | Private chat, document Q&A with citations, image questions, OCR, code explanation, single-file edits with approval, test runs, git assistance, cited web research, memory, speech in/out |
| **Usable but slow on L, good after RAM upgrade (U)** | Reasoning mode, multi-file coding changes, autonomous agent workflows, larger document sets |
| **Needs workstation (W)** | Inline autocomplete, parallel agents, fast image generation, video generation, 100K+ contexts at interactive speed |
