# 06 — VisionForge AI: Agent Orchestration Design

**Status:** Final draft for owner approval · **Date:** 2026-12-19

---

## 1. Design stance: one orchestrator, many role profiles

There is **one AI Orchestrator**. "Agents" are **role profiles**: data that configures the
orchestrator for a kind of work. There are no independent agent processes, no swarm, and no
agent-to-agent chat. On the laptop all roles share the one resident model.

```mermaid
flowchart LR
  T["Task (from Chat, Coding, Research or Agents screen)"] --> O["AI Orchestrator"]
  RP[("Role profiles<br/>coding · research · architecture · debugging · testing ·<br/>devops · security · documentation · project-management")] --> O
  O --> CTX["ContextManager"]
  O --> MEM["Memory Manager (scoped)"]
  O --> RT["Model Router"]
  O --> TOOLS["Tool catalogue (read-only tools run directly)"]
  O -- "ProposedAction (write, command, network, delete)" --> EE["Safe Execution Engine"]
  EE --> AP["Approval (user)"]
```

## 2. Role profile schema

Role profiles are version-controlled YAML in `packages/ai_core/roles/`, validated at start-up.

```yaml
id: debugging
version: 1
instructions: prompts/roles/debugging.md     # static template, never user-modified at runtime
preferred_model:
  task_category: coding
  thinking: on
  fallback: [same_model_thinking_off, smaller_model]
context_requirements:
  needs: [repository_index, failing_test_output, recent_changes]
  max_prompt_share: 0.8                         # of model context
  memory_scopes: [project, repository]          # never user-wide by default
permitted_tools:
  read: [read_file, search_code, list_files, git_status, git_diff]
  propose: [write_file, run_command]            # always via Execution Engine
  forbidden: [web_fetch, git_push, delete_path]
budgets: { max_steps: 12, max_minutes: 20, max_output_tokens: 6000 }
priority: P1
```

## 3. Role catalogue

| Role | Purpose | Permitted tools (read / propose) | Release |
|---|---|---|---|
| Coding | Implement small changes | read repo / write_file, run_command (tests) | P0 (single-step), P1 (multi-step) |
| Debugging | Reproduce → locate → hypothesize → fix | read repo, test output / write_file, run_command | P1 |
| Testing | Run, explain and write tests | read repo / run_command, write_file (tests/ only) | P0 (run + explain), P1 (generate) |
| Research | Answer with citations | research engine, memory / web_fetch (online mode, consent) | P1 |
| Architecture | Design review, ADR drafts | read repo, docs / write_file (docs/ only) | P2 |
| DevOps | CI, packaging, environment | read repo / write_file (config), run_command | P2 |
| Security | Review diffs, dependency audit | read repo / run_command (audit tools, read-only) | P2 |
| Documentation | Docstrings, READMEs | read repo / write_file (docs, comments) | P2 |
| Project Management | Plans, task lists, status from history | read tasks, memory / write project memory | P2 |

Path restrictions in a profile (e.g. "tests/ only") are enforced by the Execution Engine policy,
not trusted to the model.

## 4. The reasoning loop

Every task runs four phases: **Understand → Plan → Execute → Reflect**.

```mermaid
stateDiagram-v2
  [*] --> Understand
  Understand --> Plan: goal + constraints + facts read
  Plan --> Validate
  Validate --> Plan: invalid (rule violation) — max 2 retries
  Validate --> AwaitPlanApproval: plan approval enabled
  Validate --> Execute: valid
  AwaitPlanApproval --> Execute: approved
  AwaitPlanApproval --> [*]: rejected
  Execute --> Execute: next step
  Execute --> Replan: step failed (recoverable)
  Replan --> Validate
  Execute --> Halted: safety violation / budget exceeded / cancelled
  Execute --> Reflect: all steps done
  Reflect --> [*]: COMPLETE / PARTIAL / FAILED with evidence
  Halted --> [*]
```

- **Plan format:** JSON constrained by a schema (llama-server grammar). Small models follow constrained output far more reliably than free text.
- **Deterministic plan validator** (rules, not an LLM): every step uses a permitted tool; no write before a read of the same file in this task; writes stay inside allowed paths; budgets respected; no network step unless the role allows it and the task is in online mode.
- **Computed confidence** per step from observable facts (target file read? symbol exists in index? assumptions verified?). The model never rates its own confidence.
- **Reflection** compares the post-execution state with the goal using evidence (diff applied, tests ran with N passed). "Should pass" is never reported.
- **Workflows before free-form plans.** For P0/P1 the common tasks are fixed workflows (e.g. *fix failing test*: run tests → read failing file → propose diff → approve → re-run). Free-form planning is used only where no workflow fits. This compensates for the small model.

## 5. Delegation

A role may hand a sub-goal to another role (e.g. Coding → Testing to run tests). Delegation is a
nested task inside the same orchestrator, sharing the task context, executed sequentially on the
laptop. There is no concurrent execution of roles unless the HRM reports capacity for a second
active request (P3 hardware).

## 6. Shared task context

`TaskContext{goal, role, plan, steps[], facts_read{path→hash}, artifacts[], findings[], budgets_used, approvals[]}`
is stored in the database, so a task survives an API restart in a resumable `paused` state.

## 7. Failure recovery

| Error class | Action |
|---|---|
| Transient (runtime timeout, 503) | Retry with exponential backoff, max 3 |
| Model cannot load | Router fallback chain (visible) |
| Step failed (test still fails, tool error) | Replan, max 2 replans per task |
| Invalid plan | Regenerate plan with validator feedback, max 2 |
| Safety violation (policy refusal on a proposed action) | **Halt immediately**, never retried or replanned around; logged at ERROR |
| User rejection | Record, ask the model for an alternative only if the user asks |
| Budget exceeded / cancelled | Stop, report PARTIAL with what was done |

## 8. Progress and logs

The SSE channel emits `step`, `tool_proposed`, `approval_needed`, `token`, `resource`, `done`. The
execution log stores every prompt template version, model, route reason, tool call, proposal,
decision and result; it is viewable and exportable per task.

## 9. Pearl and MCP

- Pearl is an **independent product**. VisionForge may later offer a `pearl` *external coding engine* option that talks to Pearl over its existing MCP/JSON-RPC stdio interface, only in Pearl's autonomous mode where every Pearl write waits for approval. VisionForge never depends on Pearl, and Pearl never depends on VisionForge.
- MCP is an **optional interoperability adapter** for external tool servers. Tools reached over MCP are wrapped as `ProposedAction`s and pass through the same Execution Engine policy. MCP is not used inside VisionForge.

## 10. Testing

- `ScriptedProvider` returns predetermined plans → deterministic integration tests per workflow.
- Validator unit tests with hostile plans (write before read, forbidden tool, path outside allow-list).
- Safety-halt tests: a policy refusal mid-plan stops the task and never retries.
- Role profile schema tests: every profile loads, references existing tools and prompts.
