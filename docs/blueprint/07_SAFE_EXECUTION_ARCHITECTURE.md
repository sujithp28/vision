# 07 — VisionForge AI: Safe Execution Architecture

**Status:** Final draft for owner approval · **Date:** 2026-12-19

**Core rule:** the AI model *proposes*; the Safe Execution Engine *validates, obtains approval and
executes*. No model output can reach the file system, a shell or the network except through this
engine. This is a release gate, not a guideline.

---

## 1. Components

```mermaid
flowchart TB
  O["Orchestrator / user-initiated UI action"] -- "ProposedAction" --> GATE["Execution Gateway"]
  subgraph EE["Safe Execution Engine (packages/execution)"]
    GATE --> POL["Policy Engine<br/>workspace boundary · path rules · role permissions · command classifier"]
    POL -->|deny| DEN["Refusal (safety event, task halts)"]
    POL -->|needs approval| STG["Staging<br/>ChangeSet (files) / CommandProposal (shell)"]
    STG --> APQ["Approval queue → UI"]
    APQ -->|approved| CKP["Checkpoint"]
    CKP --> EXEC["Executors<br/>WorkspaceFS · Sandboxed Command Runner · Network fetcher"]
    APQ -->|rejected| REJ["Rejection recorded"]
    EXEC --> HIST[("Execution history (append-only)")]
    DEN --> HIST
    REJ --> HIST
    CAN["Cancellation controller"] -.-> EXEC
  end
```

| Component | Responsibility |
|---|---|
| Execution Gateway | Single entry point; assigns IDs; rejects actions without a task and role |
| Policy Engine | Deterministic checks (below); fails closed on any error |
| Staging | ChangeSets hold proposed file contents in the DB/blob store, never on disk in the workspace |
| Approval queue | Persistent; survives restart; per-file and per-hunk decisions |
| Checkpoints | Snapshot before applying any change set |
| WorkspaceFS | The only code that writes inside a workspace |
| Sandboxed Command Runner | The only code that starts processes for AI-proposed commands |
| Execution history | Append-only record of proposals, decisions, results, refusals |
| Cancellation controller | Cancels pending approvals and kills running process trees |

## 2. Execution modes

| Mode | Who initiates | Approval |
|---|---|---|
| **Direct user action** | The user clicks "Run" on their own command or edits a file in the UI | None beyond the click; still bounded by the workspace and recorded |
| **AI-proposed** | Any model output (chat suggestion, agent step) | **Always required** for writes, commands, deletes and network access to new domains |
| **Read-only tools** | Orchestrator | No approval (read_file, search, git status), still bounded and recorded |

A new execution path that lets AI output write without staging is a P0 safety defect.

## 3. Workspace boundaries and file access restrictions

- A workspace is a registered root folder. Every path is resolved (`Path.resolve(strict=False)`, symlinks and junctions followed) and must be inside the root **at the moment of I/O**, not only at validation time.
- Windows specifics are tested: drive-relative paths (`C:foo`), UNC paths, `\\?\` prefixes, alternate data streams (`file.txt:stream`), reserved names (`CON`, `NUL`), case-insensitivity, 8.3 short names.
- Always-denied paths even inside a workspace: `.git/` internals (git operations go through the git tool), `.env*`, files matching secret patterns, the VisionForge data directory.
- Per-role path allow-lists from role profiles (e.g. Testing: `tests/**`).
- Binary and oversized files (> 2 MB) are not proposed for editing.

## 4. Sandboxed command execution

**Honest scope:** Windows has no lightweight full sandbox comparable to Linux namespaces. P0 uses a
*restricted process*; stronger isolation is an option for later.

| Level | Mechanism | Release |
|---|---|---|
| L1 Restricted process (default) | `subprocess` with an argument **list** (never `shell=True`); `cwd` = workspace; scrubbed environment (no tokens, API keys, cloud credentials); stdin closed; timeout (default 10 min); output capped (1 MB); process placed in a **Windows Job Object** for kill-on-cancel of the whole tree, CPU-rate and memory limits | P0 |
| L2 Low-privilege | Run under a restricted token / AppContainer where feasible | P2 (spike) |
| L3 Isolated environment | WSL2 distro or container with the workspace mounted; network off by default | P2/P3, optional |

Network access from commands cannot be blocked at L1 on Windows without firewall rules; the
command classifier therefore treats network-capable commands (`pip install`, `curl`, `git push`) as
a separate approval category, and the UI states this limitation.

## 5. Dangerous command protection

Every proposed command is parsed (argument list, not string matching on a shell line) and
classified:

| Class | Examples | Policy |
|---|---|---|
| Read-only | `git status`, `git diff`, `ls`, `pytest --collect-only` | Approval (AI-proposed) — one click |
| Workspace-write | `pytest`, `ruff --fix`, `npm test`, build commands | Approval |
| Network | `pip install`, `npm install`, `git fetch/pull`, `curl` | Approval with a network warning; recorded in the network log |
| Destructive | `rm -r`, `del /s`, `git reset --hard`, `git clean -fd`, `git push --force`, `Remove-Item -Recurse` | **Double confirmation** (type to confirm); checkpoint first |
| Forbidden | Shell interpreters with inline code from the model (`powershell -c`, `bash -c`, `cmd /c`), `format`, `diskpart`, `reg`, `bcdedit`, `shutdown`, privilege escalation (`runas`, `sudo`), writes outside the workspace, `git push` to a protected branch | **Refused**; task halts |

Unknown executables default to *Workspace-write* with approval; nothing defaults to "allowed".

## 6. Diff review, approval and rejection

- Proposals are unified diffs; the UI supports apply/reject **per file and per hunk**.
- A change set is applied atomically: all approved hunks are written via temp file + rename; if one write fails, the whole set is rolled back from the checkpoint.
- Base-hash check: if the file changed on disk since the proposal was made, the proposal is marked stale and must be regenerated (no blind overwrite).
- Rejections are fed back to the orchestrator as facts ("hunk 2 rejected by user").

## 7. Checkpoints

- Implemented as a **shadow Git repository** per workspace in the data directory (`GIT_DIR` outside the user's repo, `GIT_WORK_TREE` = workspace), so the user's own Git history, index and stash are never touched. Works for non-Git folders too.
- A checkpoint is created before every applied change set and before destructive commands.
- Restore is itself shown as a diff and needs approval.
- Retention: last 50 checkpoints or 2 GB per workspace (configurable).

## 8. The approval invariant tests (release gate)

```python
def test_ai_write_is_staged_not_written(engine, workspace):
    action = ProposedAction(kind="write_file", target="app.py", payload="x = 1\n", role="coding")
    result = engine.submit(action)
    assert result.status == "awaiting_approval"
    assert not (workspace / "app.py").exists()          # nothing on disk

def test_ai_command_is_not_run_without_approval(engine, spy_runner):
    engine.submit(ProposedAction(kind="run_command", payload=["pytest"], role="testing"))
    assert spy_runner.calls == []

def test_path_traversal_is_refused_with_real_resolver(engine):
    r = engine.submit(ProposedAction(kind="write_file", target="..\\..\\Windows\\x.txt", payload=""))
    assert r.status == "refused"
```

Security tests use the real resolver and real Job Object, never mocks of the boundary.

## 9. Cancellation

The user can cancel any task at any time: pending approvals are withdrawn, the running process tree
is terminated through its Job Object, a partially applied change set is rolled back to its
checkpoint, and the task ends as `cancelled` with what was done.

## 10. Execution history

Append-only table (`execution_events`): proposal, policy verdict and reason, approval decision and
who/when, checkpoint ID, command, exit code, duration, truncated output hash, files changed. Viewable
per task and per workspace, exportable, never edited.

## 11. Relationship to Pearl

Pearl has its own ChangeManager-based approval gate. If the optional Pearl engine is ever enabled,
Pearl's proposals must still be routed into VisionForge's approval queue so the user sees one
approval surface. If that cannot be guaranteed, the Pearl option is not offered.
