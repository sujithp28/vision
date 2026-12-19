# 10 — VisionForge AI: Security Architecture

**Status:** Final draft for owner approval · **Date:** 2026-12-19
**Builds on:** `docs/VISIONFORGE_SECURITY_DESIGN.md` (threat model and S1–S11 status)

---

## 1. Security principle for this release plan

**No agent execution capability is exposed until the security baseline is fixed, merged and
tested.** Concretely, the Safe Execution Engine ([07](07_SAFE_EXECUTION_ARCHITECTURE.md)) is not
connected to any model until gate G-SEC (§6) passes on `master`.

## 2. Threat model (summary)

| ID | Threat | Primary control |
|---|---|---|
| T1 | Prompt injection from files, web pages, repository content | Untrusted-content delimiters; tools only via Execution Engine; approval; role tool limits |
| T2 | A web page in the user's browser calling the local API (CSRF, DNS rebinding) | Loopback bind, Host allow-list, Origin check, CSP, token for non-loopback |
| T3 | AI writes or runs something harmful | Policy engine, staging, approval, checkpoints, command classifier |
| T4 | Path traversal / escape from workspace | Resolver at point of I/O; Windows path edge cases tested |
| T5 | XSS from model output | Sanitized rendering; no `innerHTML` with model output; CSP `script-src 'self'` |
| T6 | Secret leakage (API keys, `.env`, tokens in logs or prompts) | OS credential store; redaction filter; secret-file denylist; scrubbed command env |
| T7 | Data leaving the machine without consent | Cloud off by default; per-request consent; network log; `local_only` projects |
| T8 | Malicious or tampered model files | SHA-256 verification; license display; no auto-download |
| T9 | Supply-chain risk in dependencies and runtimes | Lockfile, `pip-audit`, pinned llama.cpp build with verified digest |
| T10 | Resource exhaustion (runaway generation, fork bombs) | HRM admission, Job Object limits, timeouts, budgets |
| T11 | Cross-project data leak via memory | Mandatory scope sets ([08](08_MEMORY_AND_RAG_ARCHITECTURE.md) §2) |

## 3. Status of the known defects (verified 2026-12-19 on the laptop)

The `vision` repository's `phase-2-foundation` branch contains the fixes below. **They are not yet
on `master`** (5 commits ahead, plus uncommitted edits in 18 files). On that working tree the test
suite reports **72 passed** (run for this blueprint).

| ID | Defect | Status on `phase-2-foundation` |
|---|---|---|
| S1 | Bind `0.0.0.0`, no auth | Fixed: loopback default; non-loopback refused without a 32+ char token |
| S2 | `CORS=*` with credentials | Fixed: explicit origins, credentials off, Origin check refuses cross-site POSTs |
| S3 | `innerHTML = marked.parse(...)` XSS | Fixed: DOM built with `textContent` |
| S4 | Unpinned CDN script | Fixed: served locally; CSP |
| S5 | Placeholder secret key | Fixed |
| S6 | Exception text in 500s | Fixed |
| S7 | Health check runs inference | Fixed |
| S8 | Sync llama.cpp in async generator | **Open** — removed with the out-of-process runtime (migration M4) |
| S9 | TrustedHost only in production | Fixed |
| S10 | Second settings class | Fixed |
| S11 | No lock, audit or CI | Fixed (lock, pip-audit, CI workflow) |

Remaining before agent execution: merge the branch, close S8, owner login sessions for the UI (P0),
and the Execution Engine controls in §4.

## 4. Controls by layer

| Layer | Controls |
|---|---|
| Network | Bind `127.0.0.1`; Host allow-list; Origin check on unsafe methods; bearer token mandatory for any non-loopback bind; TLS required for network mode (later) |
| Browser | CSP `default-src 'self'; script-src 'self'; frame-ancestors 'none'`; nosniff; no-referrer; sanitized Markdown renderer for chat (allow-listed tags, no raw HTML, `javascript:` links stripped) |
| Authentication | P0: single owner account, session cookie (`HttpOnly`, `SameSite=Strict`), loopback-only dev bypass flag |
| Authorization | Role profiles restrict tools; Execution Engine policy restricts paths and command classes; approvals bound to the session that made them |
| Execution | [07](07_SAFE_EXECUTION_ARCHITECTURE.md): staging, approval, Job Objects, scrubbed env, timeouts, dangerous-command classes, checkpoints, append-only history |
| Data | Data directory with user-only ACL; optional BitLocker recommendation; deletion that actually deletes; backups exclude secrets |
| Secrets | Windows Credential Manager (via `keyring`) for cloud and search API keys; never in the DB, logs, prompts or command env; log redaction filter for key-like strings |
| Models | Checksums, license allow-list, runtime binaries pinned to a verified build |
| LLM I/O | Static system prompts in version control; workspace and web content delimited as untrusted; tool calls only as structured `ProposedAction`s; output never executed directly |
| Egress | Network log for every outbound request: feature, destination, bytes, consent reference |

## 5. Prompt-injection posture

Prompt injection cannot be fully prevented with a small local model. The architecture limits its
**impact**: injected text can at most cause a *proposal*, which the policy engine filters and the
user reviews as a diff or command. Network tools are off unless the session is in online mode, so an
injected "send this file to URL" needs both online mode and approval, and the approval card shows
the destination.

## 6. Security gates

| Gate | Must pass | Before |
|---|---|---|
| **G-SEC** | S1–S11 closed on `master`; HTTP security tests; sanitizer XSS corpus; dependency audit clean | Connecting any model to the Execution Engine |
| **G-EXEC** | Approval invariant tests; path traversal tests (Windows corpus); command classifier tests; Job Object kill-tree test; cancellation rollback test | Releasing the coding workspace (P0) |
| **G-MEM** | Cross-scope canary tests; deletion completeness test | Releasing memory (P1) |
| **G-NET** | Network log completeness test (every outbound call recorded); cloud consent tests | Releasing online research / cloud adapters (P1) |

A failing gate blocks the release. Safety violations found in testing are P0 defects.

## 7. Security testing

Unit tests for every policy rule; integration tests against the real resolver, real subprocess
and real Job Object; a hostile-content corpus (prompt-injection files, XSS payloads, Windows path
tricks) run in CI; periodic manual review of the execution history.
