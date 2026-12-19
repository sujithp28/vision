# 12 — VisionForge AI: UI/UX Blueprint

**Status:** Final draft for owner approval · **Date:** 2026-12-19
**Builds on:** `docs/VISIONFORGE_UI_UX_DESIGN.md` (wireframes and journeys J1–J6, still valid)

---

## 1. Principles

1. **Show where intelligence comes from.** Every answer carries a badge: *Local · Qwen3.5-4B · CPU* or *Cloud · provider/model*, and the route reason on hover.
2. **One approval surface.** All proposals — diffs, commands, network fetches, memory saves — appear in the same Approval panel, with the same controls.
3. **Honest progress.** Show prefill ("reading 6,200 tokens… ~1m 50s") separately from generation; on this laptop reading long context is the slow part and the user should see why.
4. **Hardware is visible, not hidden.** A compact resource bar (RAM, model, queue) is always on screen; refusals explain numbers.
5. **Labels for truth.** Verified / Model knowledge / Measured have distinct, consistent styles everywhere.

## 2. Information architecture

```mermaid
flowchart LR
  SHELL["App shell<br/>left nav · resource bar · approval badge"] --> CHAT["Chat (P0)"]
  SHELL --> CODE["Coding workspace (P0)"]
  SHELL --> MODELS["Models (P0)"]
  SHELL --> EXEC["Activity: approvals + execution history (P0)"]
  SHELL --> EVAL["Evaluation (P0 basic)"]
  SHELL --> RES["Research Lab (P1)"]
  SHELL --> KNOW["Knowledge / Memory (P1)"]
  SHELL --> AGENTS["Tasks & Agents (P1)"]
  SHELL --> PROJ["Projects (P0 basic)"]
  SHELL --> SET["Settings: privacy, cloud consent, network log (P0)"]
```

## 3. Screens (P0 first)

| Screen | Key elements |
|---|---|
| **Chat** | Conversation list (search, pin, archive); message stream with stop/regenerate/edit-and-branch; model + thinking toggle; attach file; context meter (tokens used / budget); source chips under answers |
| **Coding workspace** | File tree; editor/viewer; diff viewer with per-hunk apply/reject; terminal pane (user commands run directly, AI commands appear as approval cards); test panel (last run, pass/fail counts, "explain failure"); index status (files, symbols, embeddings progress) |
| **Models** | Catalogue with fit verdict for *this* machine (fits / tight / won't fit with numbers); download with license and checksum; installed list with disk use; load/unload; per-role defaults; benchmark button and results |
| **Activity** | Pending approvals (oldest first); execution history filterable by task/workspace; checkpoints with restore (shown as diff) |
| **Evaluation** | Datasets, run button (background), results by model/backend over time, regressions highlighted |
| **Settings** | Privacy: cloud providers (off by default), per-project `local_only`, network log; security: sessions, tokens; runtime: threads, default context |
| **Research Lab** (P1) | Mode switch Offline/Online (online clearly marked); sources panel with fetch time; answer with labelled claims; report export |
| **Knowledge** (P1) | All memory items by scope; edit, move, delete; "forget this project"; provenance |
| **Tasks & Agents** (P1) | Role picker; plan view (optional plan approval); live steps; budgets; cancel |

## 4. Approval card (all kinds)

```
┌ Coding role wants to change 2 files ─────────────── task #41 ┐
│ Why: "Fix off-by-one in pagination (tests/test_page.py fails)"│
│ ▸ src/page.py   +3 −1   [view diff]  [apply] [reject]         │
│ ▸ tests/test_page.py +5  [view diff]  [apply] [reject]        │
│ Checkpoint will be created before applying.                   │
│                         [Reject all]  [Apply selected]        │
└───────────────────────────────────────────────────────────────┘
```

Command cards show the exact argument list, working directory, class (read-only / write /
network / destructive) and, for destructive commands, a type-to-confirm field.
Cloud cards show provider, model and a preview of what will be sent.

## 5. Key journeys (P0)

| Journey | Steps | Success signal |
|---|---|---|
| J1 First run | Hardware check → recommended model shown with fit verdict → approve download (license, size) → first chat | First answer offline within the session |
| J2 Ask about a file | Attach PDF/MD/code → ask → answer with page/line citations | Citations open the right page/line |
| J3 Fix a failing test | Open workspace → index → "run tests" (approve) → "explain failure" → proposed diff → approve hunks → re-run (approve) | Tests re-run and pass, with real counts |
| J5 Model won't fit | Pick 9B → "tight: needs 7.2 GB, 5.1 GB free — close apps or use 4B" | No crash, no swap storm |
| J6 Cancel | Cancel during an agent step | Process tree gone, rollback shown |

## 6. States and feedback

Loading model (with ETA from measured load time), prefill progress, generating (tok/s live),
queued (position), runtime restarted, fallback used (why), offline (online features disabled with
reason), on battery (speed hint).

## 7. Accessibility

Keyboard-first (approve/reject shortcuts with focus trapping on cards), visible focus, WCAG AA
contrast, `prefers-reduced-motion`, screen-reader labels on badges and diff hunks.

## 8. Technology

React + TypeScript SPA served by the API (no CDN at runtime); sanitized Markdown renderer
(allow-list) for model output; SSE for streams. Node.js is needed only at build time (not installed on
the laptop today; the CI builds the bundle, or the owner installs Node for front-end work). The legacy
planner page remains at `/legacy/planner` until the Chat template replaces it.
