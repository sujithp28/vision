# VisionForge AI — UI/UX Design

**Status:** Draft for approval (no UI implementation until the architecture is approved) · **Date:** 2026-12-18
**Related:** [Product requirements](VISIONFORGE_PRODUCT_REQUIREMENTS.md)

---

## 1. Design principles

1. **One app, many modes.** A persistent left navigation switches between Chat, Coding, Research and the rest. Context (project, model, memory) carries across modes.
2. **Always show where the AI runs.** Every answer has a model badge: `● Local · Qwen3.5-4B · 9.8 tok/s` or `☁ Cloud · <provider>`.
3. **Make waiting legible.** CPU inference is slow; show phases ("Reading 4 files", "Processing 6.2K-token prompt ~40 s", "Generating"), a queue position, and a Stop button.
4. **Review before apply.** Diffs, commands and destructive actions use one consistent Approval card.
5. **Evidence is visible.** Citations are clickable chips; research text is styled as *Verified*, *Assumption* or *Experimental*.
6. **Calm, professional, dense where needed.** Neutral palette, a single accent color, system font stack, monospace for code. Light and dark themes.

## 2. Information architecture

```
┌─────┬─────────────────────────────────────────────────────────────────────┐
│ VF  │  Top bar: Project ▾ · Search (Ctrl+K) · Model: Qwen3.5-4B ● · RAM 9.1/15.4 GB │
├─────┼─────────────────────────────────────────────────────────────────────┤
│ 🏠  │ Dashboard                                                            │
│ 💬  │ Chat                                                                 │
│ </> │ Coding                                                               │
│ 🔎  │ Research                                                             │
│ 🤖  │ Agents        (badge: 1 awaiting approval)                           │
│ 📁  │ Projects                                                             │
│ 🧠  │ Knowledge                                                            │
│ 🧩  │ Models                                                               │
│ ⚙   │ Settings                                                             │
└─────┴─────────────────────────────────────────────────────────────────────┘
```

Global elements: command palette (Ctrl+K: jump to conversation/file/setting/action), approvals
inbox (bell icon), runtime status pill (model loaded / loading / unloaded / error), offline indicator.

## 3. Wireframes

### 3.1 Dashboard
```
┌ Dashboard ───────────────────────────────────────────────────────────────┐
│  Good morning.                          Runtime: ● Qwen3.5-4B loaded      │
│  ┌ Continue ──────────────┐ ┌ Pending approvals ─┐ ┌ System ───────────┐  │
│  │ 💬 Pricing research     │ │ 🤖 Fix test (2 diffs)│ │ CPU  ███░░ 38%   │  │
│  │ </> vision repo · main  │ │ [Review]            │ │ RAM  █████░ 9.1GB │  │
│  │ 🔎 Local LLM benchmarks │ └─────────────────────┘ │ Disk 417 GB free  │  │
│  └────────────────────────┘                          └───────────────────┘  │
│  ┌ Quick start ───────────────────────────────────────────────────────┐    │
│  │ [Ask anything…                                        ] [Send]      │    │
│  │ Chat · Open repository · Research a topic · Upload a document       │    │
│  └─────────────────────────────────────────────────────────────────────┘   │
│  Recent tasks: ✔ Index vision repo (12 min) · ◐ Research report (step 3/6) │
└──────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Chat
```
┌ Conversations ─────┐┌ Pricing research ─────────────── Model: Qwen3.5-4B ▾  Think ◻ ┐
│ + New chat          ││                                                               │
│ 🔍 Search…          ││  You: Summarize this PDF and list the payment terms.   📎 contract.pdf │
│ ★ Pinned            ││                                                               │
│   Product ideas     ││  VisionForge  ● Local · Qwen3.5-4B · 9.4 tok/s · 1.2K tokens  │
│ Today               ││  ## Summary                                                   │
│   Pricing research  ││  The agreement covers… [p.2] [p.5]                            │
│   Lesson plan (tmpl)││  | Term | Value | Page |                                      │
│ Yesterday           ││  ```python  ⧉ copy                                            │
│   …                 ││  …                                                            │
│                     ││  ↻ Regenerate · ✎ Edit · ⤓ Export · 🧠 Saved 1 memory (undo)   │
│                     ││ ┌───────────────────────────────────────────────────────────┐ │
│                     ││ │ Message…                          📎 🎤  [Stop ■]/[Send ➤]│ │
│                     ││ └───────────────────────────────────────────────────────────┘ │
└─────────────────────┘└───────────────────────────────────────────────────────────────┘
```
Right drawer (toggle): conversation instructions, attached files, memory used in this answer
(with "why was this used?"), token budget meter.

### 3.3 Coding workspace
```
┌ vision ▾ (main) ─────┬ planner.py ──────────────────────────────┬ AI ───────────────────┐
│ 🔍 Search files/symb. │  45 PROMPT_TEMPLATES = {                  │ Ask about this repo…  │
│ ▾ visionforgeai       │  46     "educational_kids": """           │                       │
│   ▾ api/routes        │  …                                        │ Plan (validated ✔)    │
│     llm.py            │                                           │ 1 ✔ Read planner.py   │
│     ▾ videos          │                                           │ 2 ✔ Find callers      │
│       planner.py  ●   │                                           │ 3 ◐ Propose edit      │
│ ▸ packages            │                                           │ 4 ○ Run tests         │
│ Index: ✔ 54 files     ├─────────── Terminal ── Problems ── Git ───┤                       │
│ Git: 2 changed        │ $ pytest apps/api/tests -q                │ ┌ Approval ─────────┐ │
│                       │ 4 passed in 0.8s                          │ │ planner.py +12 −3 │ │
│                       │                                           │ │ [View diff]       │ │
│                       │                                           │ │ [Apply] [Reject]  │ │
└───────────────────────┴───────────────────────────────────────────┴─└───────────────────┘─┘
```
Diff review modal: side-by-side or unified, per-hunk checkboxes, "Apply selected", the file
hash-check warning if the file changed since the proposal, and a checkpoint link to undo.

### 3.4 Research lab
```
┌ Research: "Local LLM runtimes for Intel iGPU" ───────────── Sources: Web ☑ Docs ☑ Files ☐ ┐
│ ┌ Answer ─────────────────────────────────────────┐ ┌ Sources (8) ──────────────────────┐ │
│ │ ✅ Verified: llama.cpp supports Vulkan… [1][3]   │ │ [1] github.com/ggml-org/… ★ used  │ │
│ │ ⚠ Assumption: Iris Xe gains are modest (model   │ │ [2] intel.com/…            ★ used │ │
│ │    knowledge, not cited)                        │ │ [3] …                              │ │
│ │ 🧪 Experimental: measured 11.2 tok/s on this    │ │ [4] … (fetched, not used)          │ │
│ │    laptop (benchmark #12)                       │ └────────────────────────────────────┘ │
│ └─────────────────────────────────────────────────┘ ┌ Notebook ─────────────────────────┐ │
│ Follow-up: [Compare with Ollama Vulkan…        ]    │ + Note  + Experiment  ⤓ Report    │ │
└─────────────────────────────────────────────────────└────────────────────────────────────┘ ┘
```

### 3.5 Agents
```
┌ Agents ─────────────────────────────────────────────────────────────────────────────┐
│ ◐ Fix failing collection in vision repo     Coding·Testing   step 3/5   04:12  [Stop]│
│   1 ✔ Debugging  Ran pytest --collect-only → ImportError psycopg (evidence)          │
│   2 ✔ Coding     Read packages/database/session.py                                   │
│   3 ⏸ Coding     Awaiting approval: session.py +18 −9   [Review]                     │
│   4 ○ Testing    Run pytest                                                          │
│   5 ○ Reflect                                                                        │
│   Log ▸ 14 tool calls · 23.1K tokens · model Qwen3.5-4B (local)  [Export log]        │
│ ✔ Research report: runtimes        COMPLETE   6 steps   11:40                        │
│ ✖ Refactor providers               FAILED (limit: 12 steps) — see reasons            │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.6 Models
```
┌ Models ─────────────────── This machine: i7-1185G7 · 16 GB · Iris Xe · no CUDA ─────┐
│ Installed                                                                           │
│  ● Qwen3.5-4B Q4_K_M   3.5 GB  Apache-2.0  chat·code·vision  ✔ fits   9.8 / 52 tok/s │
│    [Unload] [Benchmark] [Set as default for…] [Delete]                              │
│  ○ Qwen3-Embedding-0.6B Q8  0.6 GB  Apache-2.0  embeddings          [Load]          │
│ Catalogue                          filter: fits this machine ☑   license: permissive ☑│
│  Qwen3.5-9B Q4_K_M   5.8 GB  ⚠ tight (close apps)   [Download]                      │
│  Qwen3.6-35B-A3B Q4  21 GB   ✖ needs 32 GB RAM      [Details]                       │
│ Runtime: llama-server b####  backend: CPU (AVX-512) · Vulkan available [Compare]     │
│ Resources: CPU ▁▃▅▇▅▃  RAM ▅▅▆▆  iGPU ▁▁▂▁                                            │
└─────────────────────────────────────────────────────────────────────────────────────┘
```
Download dialog shows: file size, disk after download, license name and link, gated status,
checksum. Download only starts after the user confirms.

### 3.7 Projects, Knowledge, Settings
- **Projects:** cards with linked workspaces, conversations, notebooks and memory count; project instructions editor; "cloud allowed" switch (off by default).
- **Knowledge:** a table of memory items and documents with scope, source, created/last used, and actions (edit, delete, pin). Filters by scope. A "Forget…" menu offers conversation, project or everything, with a confirmation that states exactly what will be deleted.
- **Settings:** General, Appearance, Models and runtime (threads, context, idle unload), Privacy (cloud providers, outbound log, telemetry: none), Security (tokens, allowed domains, command allow-list), Data (location, backup/export, delete all), About (versions, licenses).

## 4. Key user journeys

### J1 — First run (offline-capable after setup)
1. Launch → hardware check screen ("16 GB RAM, no GPU: we recommend Qwen3.5-4B, 3.5 GB download").
2. User accepts license → download with progress → automatic quick benchmark (≈ 1 min).
3. Create owner account (local) → Dashboard. Success: first chat answer within 5 minutes of first launch (excluding download time).

### J2 — Ask about a private document
Chat → attach PDF → parse progress → ask → answer with page citations → "Save to Knowledge?" → later found in Research with *Files* enabled.

### J3 — Fix a failing test in a repo
Coding → Open folder → indexing in background (progress in sidebar) → "Tests fail on collection — fix it" → Agent plan shown → Debugging runs `pytest --collect-only` (allow-listed) → proposes diff → user reviews per hunk → Apply → checkpoint created → tests re-run → Reflection: COMPLETE with evidence (exit code 0).

### J4 — Research with citations
Research → question → sources stream in → answer with Verified/Assumption/Experimental sections → user adds an experiment ("benchmark on my machine") → result recorded → export report (Markdown/PDF).

### J5 — Switch to a stronger model for one task
Answer is weak → "Retry with…" menu → Qwen3.5-9B (⚠ needs ~7 GB; close Chrome?) or a cloud provider (if enabled; shows "will send 3.2K tokens to <provider>") → result shown with the new model badge.

### J6 — Delete what the AI knows
Knowledge → filter project "vision" → select all → Delete → confirmation lists counts (23 memories, 4 documents, 1,203 chunks) → done; audit entry recorded without content.

## 5. States and feedback

| State | Treatment |
|---|---|
| Model loading | Status pill "Loading Qwen3.5-4B (~6 s)"; send button queues the message |
| Long prefill | Progress text with estimated seconds from measured pp tok/s |
| Generation | Streaming tokens; tok/s live; Stop |
| Awaiting approval | Amber badge on Agents + approvals inbox; task paused, never times out silently |
| Offline | Grey "Offline" pill; web research controls disabled with explanation; everything else works |
| Low RAM | Warning toast with the actionable fix |
| Errors | Plain language + what to do + "details" disclosure; never raw stack traces in production |

## 6. Accessibility and quality bar

Keyboard-first (all actions reachable; shortcuts listed in the palette), ARIA live regions for
streaming text (polite), focus management in dialogs, WCAG AA contrast in both themes,
`prefers-reduced-motion` respected, responsive down to 1,280 px wide (laptop) with collapsible panels.

## 7. Implementation notes (for later phases)

- React + TypeScript + Vite; TanStack Query for server state; Zustand for UI state; Monaco for editor/diff; react-markdown + remark-gfm + rehype-highlight + **rehype-sanitize**; no `dangerouslySetInnerHTML` for model output.
- The existing `public/index.html` video-planner page stays available at `/legacy/planner` until the template replaces it.
