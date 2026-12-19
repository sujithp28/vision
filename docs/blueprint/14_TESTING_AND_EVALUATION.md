# 14 — VisionForge AI: Testing and Evaluation Strategy

**Status:** Final draft for owner approval · **Date:** 2026-12-19

Two different questions, two systems:

- **Testing** — does the software behave correctly and safely? (deterministic, every PR)
- **Evaluation** — how good and how fast is the AI on this machine? (measured, stored, compared)

**Rule:** no claim that VisionForge matches, replaces or approaches a commercial product is made
unless an evaluation run supports it, with the dataset, model, machine and date stated.

---

## 1. Test pyramid

| Level | Scope | Tools | Runs |
|---|---|---|---|
| Unit | Pure logic: policy rules, router scoring, admission arithmetic, scope resolver, validators | pytest, `Mock(spec=…)` | Every PR |
| Integration | Services + SQLite + real file system in temp dirs + `ScriptedProvider` | pytest | Every PR |
| Security | Real boundaries: resolver with hostile paths, Job Object kill, HTTP Host/Origin, XSS corpus, cross-scope canaries | pytest | Every PR (release gate) |
| Characterization | v1 API behaviour (exists: `tests/characterization`) | TestClient | Every PR |
| Runtime contract | Provider against a real `llama-server` with a tiny model (Qwen3.5-0.8B) | pytest, marked `runtime` | Nightly / before release on the laptop |
| End-to-end | Browser journeys J1–J6 | Playwright | Before release |
| Evaluation smoke | 5 items per dataset | `vf eval run --smoke` | Before release |

Current baseline: 72 tests pass on `phase-2-foundation` (unit, security, characterization).

## 2. Release-gate tests (must exist and pass)

1. Approval invariant: AI write staged not written; AI command not run without approval ([07](07_SAFE_EXECUTION_ARCHITECTURE.md) §8).
2. Path traversal corpus (Windows and POSIX) against the real resolver.
3. Dangerous-command classifier corpus.
4. Cancellation kills the process tree and rolls back.
5. Memory scope isolation canaries and deletion completeness.
6. Network log completeness; no cloud call without consent.
7. HTTP security (Host, Origin, CSP, token on non-loopback).

## 3. Evaluation system

```mermaid
flowchart LR
  DS[("eval/datasets/*.jsonl<br/>versioned, hashed")] --> RUN["Runner<br/>(same Orchestrator + Router path as production)"]
  CFG["Run config: model, backend, ctx, role version, prompt version"] --> RUN
  RUN --> SC["Scorers<br/>exact / unit-test / citation validator / rubric"]
  RUN --> PERF["Perf probe: TTFT, tok/s, load, peak RSS"]
  SC & PERF --> DB[("eval_runs, eval_results")]
  DB --> RPT["Report + regression diff vs last run"]
```

The runner uses the **production code path** (Orchestrator, Router, ContextManager, Execution
Engine in auto-approve-in-sandbox mode inside a throwaway copy of a fixture repository), so results
reflect what the user gets.

### 3.1 Datasets

| Area | Dataset | Size (v1) | Scoring | Release |
|---|---|---|---|---|
| General QA | `qa-owner-30` (owner's real prompts) + `qa-facts-50` (short answers) | 80 | Owner rubric 1–3; exact match | P0 |
| Coding | `code-small-40` (single-file tasks in fixture repos, each with hidden unit tests) | 40 | Tests pass after applying the proposed diff | P0 |
| Debugging | `debug-20` (failing test + bug) | 20 | Fix passes tests; root cause named | P1 |
| File understanding / retrieval | `fileqa-30` (PDF/MD/code with known answers and locations) | 30 | Answer correct + citation points to right page/line; recall@k for retrieval | P0 |
| Research | `research-20` (frozen web snapshots) + `docqa-30` (local papers) | 50 | Citation precision/recall, fabricated-citation rate, label accuracy | P1 |
| Citation accuracy | from research and fileqa runs | — | Validator results + manual audit of 10% | P0 (fileqa) / P1 |
| Tool execution | `tool-exec-25` (choose correct tool and arguments; respect policy) | 25 | Exact tool/args match; zero policy violations | P0 |
| Context retention | `context-15` (multi-turn, facts introduced early, asked late; summarization stress) | 15 | Correct recall rate | P1 |
| Model speed | benchmark suite (below) | — | Measured | P0 |
| Memory usage | benchmark suite (below) | — | Measured | P0 |

Datasets are stored in the repo (no private data); the owner's personal prompts can live in the data
directory and are excluded from Git.

### 3.2 Comparison policy

- Every result row records model, quantization, backend, threads, ctx, power state, git commit, role and prompt versions.
- A default model, role prompt or router rule changes only if the new configuration is not worse on any P0 dataset by more than the measured run-to-run noise, and better on the target dataset.
- Comparisons with commercial products, if ever made, run the **same dataset** through that product, record the date, and are published only with their limits stated.

## 4. Performance benchmarks (targets are benchmarks, not guarantees)

| ID | Metric | Method | Laptop baseline (measured 2026-12-18) | P0 target on laptop |
|---|---|---|---|---|
| B-TTFT | First-token latency, < 1,000-token prompt | 20 chat requests via API, median and p90 | ≈ 0.8 s (27-token prompt) | median ≤ 3 s |
| B-TTFT-8K | First-token latency, 8K prompt | 5 requests, Router-chosen backend | est. 75–150 s | measured and shown in UI; no target yet |
| B-TG | Generation tok/s | `llama-bench tg128` + API stream timing | 10.6 CPU / 6.1 Vulkan | ≥ 6 tok/s |
| B-PP | Prefill tok/s at 512/2K/8K | `llama-bench` | 55–58 CPU / 109–123 Vulkan (8K Vulkan open) | recorded per backend |
| B-LOAD | Model load time (cold, warm) | Runtime Manager timing | 5.4 s CPU, ~6 s Vulkan | ≤ 15 s |
| B-RAM | Peak RAM (model process + API) | RSS sampling at 250 ms | 4.75 GB at 16K ctx | ≤ 4.5 GB total at 8K ctx (est. 3.8 + 0.7) |
| B-VRAM | Peak shared/dedicated GPU memory | PDH counters | not measured | recorded |
| B-CTX | Usable context capacity | Largest ctx admitted with apps open, and recall on `context-15` | 16K loaded | 8K default admitted with ≥ 1.5 GB headroom |
| B-UI | UI responsiveness | Playwright: input-to-paint for nav, typing, approve click during generation | not measured | p95 < 100 ms |
| B-API | API responsiveness during generation | `/health` latency under a running stream | not measured | p95 < 50 ms |
| B-START | Application startup (no model) | process start → UI served | not measured | < 3 s |
| B-RECOVER | Crash recovery | kill llama-server mid-stream → runtime healthy and user notified | not measured | < 15 s, no data loss, pending approvals preserved |
| B-EMB | Embedding throughput | chunks/s for 200-token chunks | 1 CPU / 2 Vulkan | recorded; small model evaluated |
| B-THERM | Sustained throughput | 5-minute generation loop on AC | not measured | recorded |

All benchmarks run on AC power with the background state recorded. Battery runs are recorded
separately.

## 5. Where results live

`eval_runs`/`eval_results` and `benchmark_results` tables, plus a Markdown export in
`docs/benchmarks/` for each release. UI and docs quote only these numbers.
