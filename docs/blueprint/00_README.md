# VisionForge AI — Final Unified Blueprint

**Status:** Awaiting owner approval · **Date:** 2026-12-19
**Scope:** Architecture and requirements only. No product code was changed to produce this blueprint.

## 1. Documents

| # | Document | One-line summary |
|---|---|---|
| 01 | [Final Product Requirements](01_PRODUCT_REQUIREMENTS.md) | Ten capabilities, revised P0–P3, cloud consent rules, success metrics |
| 02 | [Final System Architecture](02_SYSTEM_ARCHITECTURE.md) | Layers, module responsibilities, process view, sequence diagrams |
| 03 | [Hardware Requirements](03_HARDWARE_REQUIREMENTS.md) | Measured laptop inventory, benchmarks, compatibility matrix, limits, configurations |
| 04 | [Local Model Strategy](04_LOCAL_MODEL_STRATEGY.md) | llama.cpp + GGUF only, unified provider interface, model set per tier |
| 05 | [Model Router and Resource Manager](05_MODEL_ROUTER_DESIGN.md) | Routing algorithm, fallback chain, admission control, scheduling |
| 06 | [Agent Orchestration Design](06_AGENT_ORCHESTRATION_DESIGN.md) | One orchestrator, nine role profiles, Understand → Plan → Execute → Reflect |
| 07 | [Safe Execution Architecture](07_SAFE_EXECUTION_ARCHITECTURE.md) | AI proposes, engine validates and executes after approval |
| 08 | [Memory and RAG Architecture](08_MEMORY_AND_RAG_ARCHITECTURE.md) | One store, six scopes, enforced isolation, hybrid retrieval |
| 09 | [Research Engine Design](09_RESEARCH_ENGINE_DESIGN.md) | Offline and online engines, claim ledger, citation validator |
| 10 | [Security Architecture](10_SECURITY_ARCHITECTURE.md) | Threat model, defect status, security gates |
| 11 | [Database Design](11_DATABASE_DESIGN.md) | SQLite schema, deletion semantics, migrations |
| 12 | [UI/UX Blueprint](12_UI_UX_BLUEPRINT.md) | Screens, one approval surface, honest progress |
| 13 | [Repository Migration Plan](13_REPOSITORY_MIGRATION_PLAN.md) | Current state, dependency order, Pearl kept independent |
| 14 | [Testing and Evaluation Strategy](14_TESTING_AND_EVALUATION.md) | Test pyramid, release gates, datasets, performance benchmarks |
| 15 | [Phased Implementation Roadmap](15_IMPLEMENTATION_ROADMAP.md) | P0 → P3 phases with gates |

## 2. Major changes from the original Product Requirements

The original is `docs/VISIONFORGE_PRODUCT_REQUIREMENTS.md` (2026-12-18). Several of the architect's
corrections were **already** in it (role profiles instead of separate agent processes, llama.cpp as
the default runtime, Transformers kept out of core, vLLM for workstations). Those are confirmed, not
changed. The real changes are:

| # | Area | Original | Final blueprint | Why |
|---|---|---|---|---|
| 1 | **Evaluation system** | One success-metrics table; benchmark only for models (G8, P1) | Mandatory Evaluation System with 10 measured areas, versioned datasets, stored runs; basic framework is **P0** | No capability or parity claim without measurement |
| 2 | **Safe Execution Engine** | Approval gate "built into the tool layer" | A separate engine and package; orchestrator cannot import executors; sandbox levels, command classes, Job Objects, shadow-git checkpoints, cancellation, append-only history | Separate AI reasoning from execution |
| 3 | **Hardware Resource Manager** | Resource monitor at P1 (G9); RAM check before load (G4) | First-class component at **P0** with admission control, headroom rule, one-large-model policy, request scheduler, KV and shared-GPU tracking | Prevent unsafe loads by design |
| 4 | **Model Router** | Simple role → model mapping | Deterministic multi-factor router using measured speeds (incl. CPU vs Vulkan break-even at ~2.3K tokens) and a visible fallback chain; cloud never an automatic fallback | Architect's section C |
| 5 | **Research Engine** | One research module | Separate offline and online engines, claim ledger, deterministic citation validator, three claim labels | Never fabricate citations |
| 6 | **Memory** | Six memory types | Same six as **strict scopes** with caller-computed scope sets, explicit project links, canary isolation tests, real deletion | No cross-project leakage |
| 7 | **Priorities** | Repository indexing P0, terminal P0, test execution P1, file upload P1, resource monitor P1, image understanding/OCR P1 | Test execution, basic file understanding, resource monitoring and evaluation move **up to P0**; image understanding and OCR move **down to P2**; model routing is P1 | Revised priorities from the review |
| 8 | **Backends** | G10 listed llama.cpp, Ollama, OpenAI-compatible, cloud as P0/P1 | **llama.cpp only** to start; Ollama "evaluate"; other backends P2; vLLM only on suitable GPU | One initial runtime |
| 9 | **Cloud consent** | "Explicit and optional" | Per-request consent cards, `local_only` projects, network log, Local/Cloud badge (CC1–CC5) | Explicit consent requirement |
| 10 | **Performance targets** | Fixed targets (≥ 6 tok/s, start < 3 s, switch < 15 s) | 14 named benchmarks with method and measured baseline; targets are benchmarks, not guarantees | Architect's section 6 |
| 11 | **Hardware upgrade** | 64 GB RAM called "the best upgrade" | **No purchase recommended**; an evidence rule decides (4B vs 9B evaluation + 4 weeks of use) | No expensive upgrades without evidence |
| 12 | **Pearl** | Re-opened "evaluate / integrate Pearl" options | Pearl is an **independent product**; at most an optional external engine over its own interface, never a dependency | Owner's instruction (2026-12-19) |
| 13 | **MCP** | Optional client in the integrations layer | Explicitly optional interoperability only; not used internally or for inference | Architect's section 3 |
| 14 | **Migration baseline** | Defects listed as open on `master` | Most defects are **already fixed on the local `phase-2-foundation` branch** (72 tests pass) but not merged; first step is to secure and merge that work | Laptop inspection |
| 15 | **Security sequencing** | Security baseline before coding (Phase 2) | Hard gates: G-SEC before any model is attached to execution; G-EXEC before the coding workspace; G-MEM, G-NET for P1 | Fix security before exposing agent execution |

## 3. Technical risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | A 4B model is too weak for multi-step coding and planning | High | High | Workflows before free-form plans; JSON-schema constrained output; evaluation shows the real level; evidence-based upgrade rule |
| R2 | Prefill latency (55 tok/s CPU) makes coding/research with large contexts feel slow (1–3 min) | High | Medium | Aggressive context selection; Vulkan for long prompts; prompt-cache reuse; honest progress UI |
| R3 | Embedding throughput (1–2 chunks/s) makes repository indexing slow | High | Medium | BM25 + symbols first; lazy, idle-time embedding; smaller code embedding model (B-EMB) |
| R4 | RAM pressure from desktop apps causes refusals or swapping | Medium | Medium | Admission with headroom; 8K default context; idle unload; one-model policy |
| R5 | Windows has no lightweight strong sandbox; commands can reach the network | Medium | High | Approval for every AI command, command classes, Job Objects, scrubbed env; optional WSL/container later; limitation shown in UI |
| R6 | Prompt injection via repository files or web pages | Medium | High | Proposals only; policy; approval with diffs and destinations; online mode off by default |
| R7 | Uncommitted Phase 2 work is lost before it is merged | Low–Medium | High | Step R0 first: commit, backup branch, push |
| R8 | Scope: ten capability areas for one part-time developer | High | High | Strict P0 gates; P1+ only after P0 is used daily |
| R9 | GPU counters on Windows are unreliable for Iris Xe | Medium | Low | Spike HW7; fall back to RAM-based accounting |
| R10 | Thermal throttling lowers sustained speed below measured short runs | Medium | Medium | B-THERM benchmark; scheduler pauses background jobs |
| R11 | Model and runtime churn (new GGUF formats, llama.cpp builds) | Medium | Low | Pinned build with verified digest; contract tests against a tiny model |
| R12 | Front-end build needs Node.js, which is not installed | Certain | Low | CI builds the bundle, or the owner installs Node only for front-end work |

## 4. Unresolved hardware dependencies

| ID | Question | Blocks |
|---|---|---|
| HW1 | Is the laptop personally owned (Windows 11 **Enterprise**)? | Further downloads, runtimes, any upgrade |
| HW2 | Sustained throughput under thermal load | Agent and indexing time estimates |
| HW3 | Vulkan prefill at 8K tokens | Router break-even for long contexts |
| HW4 | KV-cache q8_0 effect on RAM and quality | Default context 8K vs 16K |
| HW5 | Qwen3.5-9B speed and RAM on this laptop | "On demand" higher-quality option; upgrade rule |
| HW6 | Small embedding model throughput and quality | Indexing time for large repositories |
| HW7 | Reliable GPU usage and shared-memory counters on Windows | Resource monitor accuracy for the iGPU |

## 5. Final architecture assessment

**Verdict: sound and ready for P0 implementation, with two conditions.**

**Strengths**

- The architecture is coherent: one orchestrator, one runtime, one memory store and one execution engine serve every module, so VisionForge is one product rather than a collection of tools.
- It is grounded in measurement. The default model (Qwen3.5-4B Q4_K_M) has measured speeds on this laptop: 10.6 tok/s generation, 55–58 tok/s CPU prefill, 109–123 tok/s on Iris Xe, 5.4 s load and ~0.8 s first token. The design responds to the real bottlenecks (prefill and embedding), not imagined ones.
- Safety is structural. Separating reasoning from execution, and enforcing it with import rules and release-gate tests, makes "nothing runs without approval" a property of the code, not a convention.
- The migration is low-risk. Most of the review's defects are already fixed on a local branch with 72 passing tests, and the working planner is protected by characterization tests.

**Limits to state plainly**

- On the current laptop, VisionForge will be a capable private assistant for chat, documents and small coding tasks. It will **not** match ChatGPT, Claude, Cursor or Perplexity on hard reasoning, long autonomous coding, or research speed. The evaluation system exists to measure the real gap, not to hide it.
- Long-context work (large repositories, multi-source research) will take minutes per answer on this hardware.

**Conditions before large-scale implementation**

1. **Secure the existing work first (R0):** commit the uncommitted Phase 2 edits, push `phase-2-foundation`, and merge it to `master` after review, so G-SEC holds on `master`.
2. **Answer HW1:** confirm the laptop's ownership before more downloads or any hardware change.

Approval of this blueprint authorizes R0 (commit the Phase 2 edits, push `phase-2-foundation`, open a
pull request that the owner merges) and the start of R1/R4 only. No model downloads, runtime
installs or hardware changes happen without a separate explicit go-ahead.
