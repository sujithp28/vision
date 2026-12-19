# 11 — VisionForge AI: Database Design

**Status:** Final draft for owner approval · **Date:** 2026-12-19

---

## 1. Choices

| Decision | Value |
|---|---|
| Default engine | **SQLite** (WAL mode, `foreign_keys=ON`), one file in the data directory |
| Server engine (later) | PostgreSQL + pgvector; same SQLAlchemy models |
| ORM / migrations | SQLAlchemy 2.x, **Alembic** (initial migration already exists on `phase-2-foundation`) |
| Full-text | FTS5 external-content tables |
| Vectors | `sqlite-vec` virtual tables |
| IDs | Portable `Uuid` type (fixes the PostgreSQL-only UUID defect B7) |
| Engine creation | Lazy `get_engine(settings)`, never at import (fixes B3/B4) |
| Blobs | Content-addressed files on disk; DB stores hash, size, MIME |
| Time | UTC, timezone-aware |

## 2. Entity overview

```mermaid
erDiagram
  USERS ||--o{ PROJECTS : owns
  PROJECTS ||--o{ PROJECT_LINKS : "linked to"
  PROJECTS ||--o{ WORKSPACES : has
  PROJECTS ||--o{ CONVERSATIONS : groups
  CONVERSATIONS ||--o{ MESSAGES : contains
  MESSAGES ||--o{ MESSAGE_SOURCES : cites
  PROJECTS ||--o{ MEMORY_ITEMS : scopes
  DOCUMENTS ||--o{ CHUNKS : split_into
  CHUNKS ||--o| CHUNK_VECTORS : embedded_as
  WORKSPACES ||--o{ INDEX_FILES : indexes
  INDEX_FILES ||--o{ SYMBOLS : defines
  TASKS ||--o{ TASK_STEPS : runs
  TASKS ||--o{ PROPOSALS : makes
  PROPOSALS ||--o| APPROVALS : decided_by
  PROPOSALS ||--o{ EXECUTION_EVENTS : logs
  WORKSPACES ||--o{ CHECKPOINTS : snapshots
  MODELS ||--o{ MODEL_FILES : stored_as
  MODELS ||--o{ BENCHMARK_RESULTS : measured_by
  EVAL_RUNS ||--o{ EVAL_RESULTS : produces
  RESEARCH_SESSIONS ||--o{ SOURCES : collects
  RESEARCH_SESSIONS ||--o{ CLAIMS : records
```

## 3. Tables

### 3.1 Identity and settings
| Table | Key columns |
|---|---|
| `users` (exists) | id, username, password_hash, created_at |
| `sessions` | id, user_id, created_at, expires_at, last_seen_at |
| `settings` | key, value_json, scope_type, scope_id |
| `api_keys` (exists) | kept for token auth in network mode; secrets for cloud providers are **not** stored here (OS credential store) |
| `audit_logs` (exists) | security-relevant events (login, setting changes, cloud consent) |

### 3.2 Projects and workspaces
| Table | Key columns |
|---|---|
| `projects` | id, name, isolated (bool), privacy (`local_only` / `cloud_allowed`), created_at |
| `project_links` | project_a, project_b, created_by, created_at — explicit links only |
| `workspaces` | id, project_id, root_path, vcs (git/none), indexed_at |

### 3.3 Conversations
| Table | Key columns |
|---|---|
| `conversations` | id, project_id (nullable), title, model_pref, pinned, archived, created_at |
| `messages` | id, conversation_id, parent_id (branching), role, content, model_id, provider (local/cloud), route_reason, prompt_tokens, output_tokens, ttft_ms, tok_per_s, created_at |
| `message_sources` | message_id, source_kind, source_id, label (verified / model_knowledge / measured) |

### 3.4 Memory, documents and index
| Table | Key columns |
|---|---|
| `memory_items` | id, **scope_type NOT NULL**, **scope_id NOT NULL**, kind, content, provenance (user / ai_accepted / derived), pinned, created_at, last_used_at, use_count |
| `documents` | id, scope_type, scope_id, filename, mime, blob_hash, pages, parsed_at |
| `chunks` | id, document_id or index_file_id, scope_type, scope_id, ordinal, text, page, line_start, line_end, token_count |
| `chunks_fts` | FTS5 over chunks.text |
| `chunk_vectors` | sqlite-vec (chunk_id, embedding float[1024]), embedding_model_id |
| `index_files` | id, workspace_id, path, language, sha256, size, mtime |
| `symbols` | id, index_file_id, name, kind, line, parent_symbol_id |
| `imports` | from_file_id, to_module, to_file_id |

### 3.5 Tasks, approvals and execution
| Table | Key columns |
|---|---|
| `tasks` | id, project_id, role_id, role_version, goal, status, outcome (COMPLETE/PARTIAL/FAILED/cancelled), budgets_json, created_at |
| `task_steps` | id, task_id, ordinal, tool, args_json, status, confidence_factors_json, started_at, ended_at |
| `proposals` | id, task_id, kind (write_file / run_command / delete / network), target, payload_ref, base_hash, policy_verdict, policy_reason, status |
| `change_set_hunks` | proposal_id, file_path, hunk_index, diff_text, decision |
| `approvals` | proposal_id, decision, decided_by_session, decided_at, confirmation_text |
| `execution_events` | **append-only**: id, proposal_id, event, exit_code, duration_ms, output_hash, files_changed_json, created_at |
| `checkpoints` | id, workspace_id, shadow_commit, reason, created_at |
| `network_log` | id, feature, destination_host, method, bytes_out, bytes_in, consent_ref, created_at |

### 3.6 Models and resources
| Table | Key columns |
|---|---|
| `models` | id, family, params_total, params_active, quant, license_id, capabilities_json, ctx_max, kv_bytes_per_token, kv_evidence |
| `model_files` | model_id, path, sha256, size_bytes, verified_at |
| `machine_profiles` | id, cpu, cores, threads, ram_bytes, gpu_json, captured_at |
| `benchmark_results` | model_id, machine_id, backend, threads, ctx, pp_tps, tg_tps, load_s, peak_rss_bytes, power_state, runtime_build, created_at |
| `resource_samples` | ts, ram_avail, cpu_pct, gpu_pct, shared_gpu_bytes, model_rss_json (ring buffer, 24 h) |

### 3.7 Research and evaluation
| Table | Key columns |
|---|---|
| `research_sessions` | id, project_id, mode (offline/online), question, created_at |
| `sources` | id, session_id, url_or_path, final_url, fetched_at, content_hash, blob_hash, source_type |
| `claims` | id, session_id, message_id, text, label, source_ids_json, support_span_json, validator_result |
| `eval_datasets` | id, name, version, category, item_count, path_hash |
| `eval_runs` | id, dataset_id, model_id, backend, machine_id, git_commit, started_at, settings_json |
| `eval_results` | run_id, item_id, score, passed, latency_ms, tokens, peak_rss, notes |

### 3.8 Legacy
`video_results` (exists) is kept, with `metadata` renamed to `extra` (B5) and `__repr__` fixed (B6).

## 4. Deletion semantics

Deleting a scope (conversation, project, research session) runs one transaction that deletes its
rows, FTS entries and vectors, then a blob garbage-collection pass removes unreferenced files.
`execution_events` and `audit_logs` keep only IDs and hashes, not content, so deleting user data does
not require editing the append-only history.

## 5. Indexes (essential)

`memory_items(scope_type, scope_id)`, `chunks(scope_type, scope_id)`, `messages(conversation_id, created_at)`,
`proposals(task_id, status)`, `execution_events(proposal_id)`, `index_files(workspace_id, path)` unique,
`benchmark_results(model_id, machine_id, backend)`.

## 6. Migrations

Alembic revisions per migration step; every revision has an upgrade-from-empty and an
upgrade-from-previous test on SQLite. PostgreSQL compatibility is tested in CI only when server mode
is started (not before).
