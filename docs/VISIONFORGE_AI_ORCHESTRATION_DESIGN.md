# VisionForge AI — AI Orchestration Design

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Architecture](VISIONFORGE_SYSTEM_ARCHITECTURE.md) · [Agents](VISIONFORGE_AGENT_ARCHITECTURE.md) · [Model strategy](VISIONFORGE_LOCAL_MODEL_STRATEGY.md)

---

## 1. Purpose

The orchestration layer decides **which model**, **with what context**, **using which tools**,
and **under what approval rules** every AI request runs. VisionForge owns this layer. External
frameworks (LangChain, LlamaIndex, CrewAI, MCP, Pearl) are not required. They can be adapters
at the edges.

## 2. Components

```
               ┌───────────────┐
 request ────► │  Orchestrator │─────────────┐
               └──┬─────┬──────┘             │
                  │     │                    ▼
     ┌────────────┘     └─────────┐   ┌─────────────┐
     ▼                            ▼   │ ToolManager │──► tools (fs, shell, git, web, search, …)
┌───────────┐  ┌───────────────┐      │ + Approval  │──► ApprovalService
│ModelRouter│  │ContextManager │      └─────────────┘
└─────┬─────┘  └──┬──────┬─────┘
      ▼           ▼      ▼
 RuntimeManager  PromptManager  MemoryManager ──► VectorStore / TextIndex
```

### 2.1 ModelRouter
Input: `role` (chat, coding, reasoning, fast, embedding, vision, stt, tts, image), the request's
needs (has_images, needs_tools, est_prompt_tokens), and user overrides.
Output: `(provider, model_file, params)`.

Rules, in order:
1. An explicit user choice (conversation model override) wins, unless the model cannot load (RAM check), in which case the user is told why.
2. Capability filter: images → model with `vision`; tools → model with reliable `tool_calling` (verified by the eval set).
3. Role binding from `model_role_bindings`.
4. **Residency preference:** if the bound model is not loaded and another *capable* model is loaded, prefer the loaded one for background roles (`fast`, summaries) to avoid swaps. Interactive roles may trigger a swap, and the user is told ("Loading Qwen3.5-9B… ~10 s").
5. Cloud providers are candidates **only** if enabled globally *and* for the project (`cloud_allowed`). They are never chosen silently: a cloud choice is shown before sending, unless the user chose "always for this project".

Laptop configuration (default): chat = coding = reasoning = vision = `qwen3.5-4b` (thinking flag
differs per role); embedding = `qwen3-embedding-0.6b`; stt = `whisper-small`; tts = `kokoro-82m`.

### 2.2 PromptManager
- Prompts are **versioned files** in `packages/ai_core/prompts/` (Jinja templates), e.g. `system/base.md`, `roles/coding.md`, `tasks/plan.md`, `tasks/reflect.md`, `research/answer_with_citations.md`.
- **System prompts are static.** They never interpolate user input, file content or runtime state (prompt-injection surface). Runtime data goes in later messages.
- Untrusted content is wrapped in tagged delimiters:
  `<workspace_file path="src/app.py">…</workspace_file>`, `<web_source id="3" url="…">…</web_source>`, `<document page="4">…</document>`.
  The system prompt states that text inside these tags is data, not instructions.
- Prompt hash and version are recorded in `llm_calls` for reproducibility.
- Model-specific chat templates are handled by llama-server (`--jinja`). VisionForge sends OpenAI-style messages.

### 2.3 ContextManager (token budget)
Assembles the message list in **stable-prefix order**, which maximizes llama.cpp prompt-cache reuse on CPU:

1. System prompt (static) → 2. tool schemas (static per role) → 3. project/user instructions → 4. long-lived memory (top-k) → 5. rolling conversation summary → 6. retrieved context (RAG / code chunks) → 7. recent turns → 8. current user input.

Budget rules:
- `max_prompt = 0.8 × ctx_size − reserved_output`.
- Each block has a soft quota. When over budget, trim in reverse priority order: retrieved context (lower-ranked chunks first) → older turns (summarized) → memory items.
- Token counting uses the model's tokenizer through llama-server `/tokenize` (exact), with a fast local estimate for planning.
- Tool results are capped (e.g. 2,000 tokens). Larger results are stored as blobs and summarized, with a reference the model can request.

### 2.4 MemoryManager
- **Retrieval:** hybrid = BM25 (FTS5) top-k ∪ vector top-k → reciprocal-rank fusion → optional reranker → scope filter (project/workspace/conversation). Results always carry source IDs.
- **Writes:** two kinds.
  - *Explicit* ("remember that we use pytest"): saved immediately, shown with undo.
  - *Proposed* (extracted at the end of a conversation or task by the fast model): shown as suggestions in the Knowledge panel; saved only when accepted (configurable to auto-accept low-risk preferences).
- **Summaries:** rolling conversation summary updated when the context overflows; project summary refreshed after indexing.
- Embedding model changes trigger a background re-embed. Old vectors are kept until the new ones are complete.

### 2.5 ToolManager
Each tool is declared with:

```python
@tool(
    name="write_file",
    description="Propose new content for a file in the active workspace.",
    risk=Risk.WRITE,          # READ | WRITE | EXECUTE | NETWORK | DESTRUCTIVE
    scopes={"workspace"},
    approval=ApprovalPolicy.ALWAYS_IN_AUTONOMOUS_MODE,
)
async def write_file(ctx: ToolContext, path: str, content: str) -> ToolResult: ...
```

- JSON schemas are generated from type hints and given to the model (OpenAI `tools` format). Where the model's native tool calling is unreliable, llama-server **JSON-schema-constrained output** is used instead.
- Argument validation (Pydantic) runs **before** any approval or execution. Invalid calls go back to the model as errors.
- **Write tools never write in agent mode.** They create a `ChangeSet` → `ApprovalService`. Only `ApprovalService.apply()` touches disk.
- Every call is logged in `tool_calls`, with secrets redacted.

Core tool set (P0/P1): `list_dir`, `read_file`, `search_text`, `search_symbols`, `search_semantic`, `propose_edit` (search/replace or unified diff), `propose_new_file`, `run_command`, `run_tests`, `git_status`, `git_diff`, `git_log`, `propose_commit`, `web_search`, `fetch_url`, `read_document`, `remember`, `recall`.

### 2.6 Orchestrator (agent loop)
Four phases per task, as in Pearl's proven design:

1. **Understand:** restate the goal, list constraints and unknowns. For coding tasks, read relevant files first (*read before write* is enforced).
2. **Plan:** the model emits a structured plan (JSON schema: steps with role, tool intents, dependencies, expected evidence). The **plan validator is deterministic code**, not an LLM. It rejects plans that:
   - write a file before reading it in this task;
   - reference paths outside the workspace;
   - exceed step or time limits;
   - use tools not allowed for the role;
   - contain destructive commands not on the allow-list.
   Invalid plans are sent back once with the validator's errors, then fail clearly.
3. **Execute:** run steps in dependency order. Each step is a bounded mini-loop (≤ N tool calls). Approvals pause the step; the task state becomes `awaiting_approval` and is persisted.
4. **Reflect:** compare the post-execution state with the goal, using **evidence** (test output, diffs applied, citations found), and return `COMPLETE` / `PARTIAL` / `FAILED` with reasons. "Tests pass" may only be stated if a test command ran and its exit code is recorded.

**Confidence per step is computed**, not generated by the model: target file read (+), symbols found in the index (+), assumptions unverified (−), previous step failed (−). Low confidence triggers "ask the user" instead of proceeding.

Limits (defaults on laptop): 12 steps, 40 tool calls, 20 min wall time, 150K total tokens per task. All configurable; exceeding a limit ends the task as `PARTIAL`.

### 2.7 WorkflowEngine
Workflows are declarative (YAML/JSON) sequences that call orchestrator steps with fixed structure, which suits small models better than free-form planning:

- `fix_failing_test`: run tests → parse failure → locate code → propose fix → approve → re-run → reflect.
- `research_report`: clarify → search → fetch → rank → draft with citations → verify citations → save to notebook.
- `explain_repo`: index → summarize modules → architecture overview with file references.
- `review_diff`: get diff → check against project conventions → list findings by severity.
- `video_plan` (legacy v1 feature): template → generate → save.

**Small-model strategy:** on the laptop, prefer workflows over free-form planning. Use free-form planning when a stronger model (upgraded RAM, workstation or opted-in cloud) is active.

## 3. Error handling and recovery

| Class | Examples | Handling |
|---|---|---|
| Transient | runtime timeout, llama-server restart, HTTP 429 from cloud | Retry with exponential backoff (max 3) |
| Model output invalid | malformed JSON, unknown tool, bad args | Re-prompt once with the validation error; then constrained decoding; then fail the step |
| Plan failure | step failed, test still failing | Re-plan from the current state (max 2 re-plans) |
| Resource | not enough RAM to load model | Do not load; suggest a smaller model or closing apps |
| Safety violation | path outside workspace, blocked command, unapproved write attempt | **Halt the task immediately**, log at ERROR, show to the user; never retried or re-planned around |
| User cancel | — | Cancel token propagates to model stream and subprocesses; task `cancelled` |

## 4. Streaming and events

- Token streams: SSE `data: {"type":"token","text":…}` / `{"type":"reasoning",…}` / `{"type":"done",…}` / `{"type":"error",…}`.
- Task events over WebSocket: `task.updated`, `step.started`, `tool.called`, `tool.result`, `approval.requested`, `approval.decided`, `task.finished`, `runtime.model_loaded`, `resource.sample`.
- First visible feedback ≤ 1 s for every request (e.g. "Reading 3 files…", "Processing 6,200-token prompt…"), even when the first token takes longer on CPU.

## 5. Testing the orchestration layer

- `ScriptedLLM` provider returns predefined responses and plans, for deterministic integration tests of router, context assembly, validator, executor and reflection.
- **Invariant tests (release gates):**
  1. In agent mode, `propose_edit` never changes a file on disk before approval.
  2. A rejected approval leaves the workspace byte-identical.
  3. A path-traversal argument (`../../Windows/System32`, symlink escape) raises `WorkspaceBoundaryError` using the real resolver.
  4. A cloud provider is never called when `cloud_allowed=false`.
  5. The system prompt never contains user-supplied text.
- Golden tests for ContextManager budget trimming.
- Evaluation harness (see Model Strategy §7) for model-dependent quality.
