# VisionForge AI — Agent Architecture

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Orchestration](VISIONFORGE_AI_ORCHESTRATION_DESIGN.md) · [Security](VISIONFORGE_SECURITY_DESIGN.md)

---

## 1. Design stance: roles, not a swarm

On the current laptop only one LLM can be resident, and the CPU decodes one sequence at a
useful speed. Running nine concurrent agents would multiply prompt processing (the slowest part
on CPU) for no gain. Therefore:

- An **agent is a role profile**: instructions + allowed tools + preferred model role + limits + output contract.
- **One orchestrator** executes plan steps **sequentially**. Each step is assigned a role.
- **Shared context** is the task record (goal, plan, findings, artifacts), not chat between agents.
- **Parallelism** (P3) is enabled only when the runtime reports more than one decode slot with real throughput (workstation/GPU). The orchestrator design already allows independent steps to run concurrently.

This keeps the system debuggable: one execution log, one approval queue, one source of truth.

## 2. Role catalogue

| Role | Purpose | Allowed tools | Approval-required tools | Model role | Priority |
|---|---|---|---|---|---|
| **Coding** | Implement changes | read/search/symbols/semantic search, `propose_edit`, `propose_new_file`, `run_tests` | edits, commands | coding | P1 |
| **Debugging** | Reproduce, localize and fix defects | Coding tools + `run_command` (read-only diagnostics auto-allowed: e.g. `python --version`, `pip list`) | edits, non-allow-listed commands | coding (thinking on) | P1 |
| **Testing** | Write and run tests, analyze failures | read/search, `propose_new_file`/`propose_edit` limited to test paths, `run_tests` | edits, test commands outside configured test command | coding | P1 |
| **Research** | Find, read and cite sources | `web_search`, `fetch_url`, `read_document`, `search_semantic`, `notebook_append` | fetching new domains (configurable), saving to the knowledge base (auto) | reasoning | P1 |
| **Architecture** | Analyze structure, propose designs, write ADR drafts | read/search/symbols, repository graph, `propose_new_file` limited to `docs/` | doc writes | reasoning | P2 |
| **Documentation** | Docstrings, README, guides | read/search, `propose_edit` limited to docs/comments | edits | coding | P2 |
| **Security** | Review diffs and code for vulnerabilities and secrets | read/search, secret scanner, dependency audit (`pip-audit`, `npm audit` when present) | none (read-only role) | reasoning | P2 |
| **DevOps** | CI, Docker, scripts, environment diagnosis | read/search, `propose_edit` limited to CI/Docker/script files, `run_command` | all edits and commands | coding | P2 |
| **Project Manager** | Decompose a goal into a plan of role-assigned steps, track progress, write the summary | task/plan tools only; no file or shell tools | plan approval (optional) | reasoning | P1 (built into the orchestrator's Plan phase) |

Tool restrictions are enforced by ToolManager (deny by default), **not** by prompt text.

## 3. Execution model

```
User goal
   │
   ▼
Project Manager role ── produces plan (JSON) ──► deterministic Plan Validator
   │                                               │ invalid → one retry → fail clearly
   ▼                                               ▼
Plan shown to user (auto-approve for read-only plans; approval for plans with writes/commands)
   │
   ▼
for step in topological_order(plan):
    role = step.role
    context = shared_task_context + step-local context (≤ budget)
    loop ≤ max_tool_calls:
        model proposes tool call → validate args → policy check
          READ    → execute → result (truncated) → continue
          WRITE / EXECUTE / NETWORK / DESTRUCTIVE → ApprovalService (task pauses)
              approved → execute exactly what was approved
              rejected → feedback to model ("user rejected: <reason>") → continue or end step
    step result + evidence → shared context
   │
   ▼
Reflection (evidence-based) → COMPLETE | PARTIAL | FAILED → summary + execution log
```

### 3.1 Shared context object
```json
{
  "task_id": "…", "goal": "…", "constraints": ["…"],
  "plan": [{"id": 1, "role": "Debugging", "desc": "…", "depends_on": [], "status": "done"}],
  "findings": [{"step": 1, "fact": "TypeError in models/video_result.py:31", "evidence": "tool_call:…"}],
  "artifacts": [{"kind": "changeset", "approval_id": "…", "status": "approved"}],
  "open_questions": ["…"],
  "budget": {"steps_left": 7, "tokens_used": 41200, "deadline": "…"}
}
```
Each step receives this object (summarized if large) plus only the files and results it needs.

### 3.2 Delegation
"Delegation" means the Project Manager assigns a role to each step. A step may emit a
`request_followup` result (e.g. the Coding role asks Testing to add a regression test). The
orchestrator appends a new step **through the validator**. Roles cannot invoke each other directly.

### 3.3 Failure recovery
- Step failure → the orchestrator re-plans the remaining steps once with the failure evidence.
- The same error twice → stop and ask the user.
- Safety violation → immediate halt (no re-plan).
- Every partial result is preserved; `PARTIAL` tasks list what was done and what remains.

### 3.4 Progress tracking and logs
- The UI's Agents screen shows plan steps with status, current tool call, elapsed time, token usage and pending approvals.
- The execution log (`tasks`, `task_steps`, `tool_calls`, `llm_calls`, `approvals`) can be exported as Markdown/JSON for any task.

## 4. Approval workflow

| Action type | Interactive chat (user asked directly) | Agent task |
|---|---|---|
| Read files in workspace | auto | auto |
| Propose file change | shown as diff; user applies | **approval required** (per hunk) |
| Run allow-listed read-only command (`git status`, test runner configured for the project) | auto (logged) | configurable: auto or approve |
| Run any other command | approval | approval |
| Destructive command (`rm -rf`, `git reset --hard`, `git push --force`, `del /s`, `format`, registry edits, package uninstalls) | blocked by default; explicit double confirmation to unblock | **blocked** |
| Network fetch to new domain | auto (logged) | approval or allow-list |
| Cloud LLM call | per settings | per settings; never if project `cloud_allowed=false` |
| Git commit | approval (message editable) | approval |
| Git push / PR creation | explicit user button only | **not available to agents** |

Approvals expire if the underlying file changed (hash mismatch). The user must re-review.

## 5. Why not existing agent frameworks?

| Option | Reason not used in core |
|---|---|
| LangChain / LangGraph | Heavy abstraction and dependency surface; approval gate and context budget are core IP and need tight control |
| CrewAI / AutoGen-style multi-agent chat | Agent-to-agent chat multiplies tokens; poor fit for CPU inference; harder to audit |
| MCP as orchestration | MCP is a tool interoperability protocol, not an orchestrator. VisionForge can *consume* MCP tools through the ToolManager (each wrapped with risk level and approval policy) |
| Pearl as the agent core | Pearl is a strong coding agent, but VisionForge must own orchestration across chat/research/coding. Pearl stays an optional coding engine (see System Architecture §6) |

## 6. Phased delivery

1. **Phase 5:** Coding-only tasks with the native coding path: read/search/propose/approve/test. Single role.
2. **Phase 8:** Full orchestrator with Project Manager planning, role profiles (Coding, Debugging, Testing, Research), workflows, execution log UI.
3. **Phase 8+:** Architecture, Documentation, Security and DevOps roles.
4. **Workstation:** parallel independent steps; a stronger model for planning.
