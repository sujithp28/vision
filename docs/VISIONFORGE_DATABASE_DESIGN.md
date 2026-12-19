# VisionForge AI — Database Design

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Architecture](VISIONFORGE_SYSTEM_ARCHITECTURE.md) · [Migration](VISIONFORGE_MIGRATION_PLAN.md)

---

## 1. Choices

| Store | Laptop default | Server option | Notes |
|---|---|---|---|
| Relational | **SQLite 3 (WAL mode)** in `<data_dir>/visionforge.db` | PostgreSQL 16+ | SQLAlchemy 2.x models use portable types only (`Uuid`, `JSON`, `DateTime(timezone=True)`); no `sqlalchemy.dialects.postgresql` imports in models |
| Full-text | SQLite **FTS5** virtual tables | PostgreSQL `tsvector` | Behind a `TextIndex` interface |
| Vectors | **sqlite-vec** virtual table | **pgvector** | Behind a `VectorStore` interface; dimension stored per embedding model |
| Blobs | Content-addressed files `blobs/<sha256>` | Same, or S3-compatible | DB stores metadata + hash only |
| Models | `models/` directory | Same or shared NFS | DB stores registry rows + checksum |
| Migrations | **Alembic** | Alembic | Required from Phase 2 onward; no `create_all` in production paths |

**Why SQLite first:** zero setup, single-file backup, fast enough for one user (thousands of
writes per second in WAL mode), and runs everywhere. PostgreSQL is reserved for multi-user or
server deployment.

## 2. Conventions

- Primary keys: UUIDv7 (time-ordered) stored with SQLAlchemy `Uuid` type.
- Every table has `created_at`, `updated_at` (UTC, timezone-aware).
- Soft delete is **not** used for user content. Deletion is real (privacy requirement F6). Audit log rows record *that* something was deleted, not its content.
- JSON columns are used only for genuinely open-ended metadata (never for fields that need to be queried).
- Reserved name fix: the existing `VideoResult.metadata` column is renamed `extra` (SQLAlchemy reserves `metadata` on declarative classes).

## 3. Entity overview

```
users ─┬─< api_tokens
       ├─< projects ─┬─< workspaces ─< index_files ─< code_symbols
       │             ├─< conversations ─< messages ─< message_attachments >─ files
       │             ├─< notebooks ─< notebook_entries
       │             └─< memory_items
       ├─< tasks ─< task_steps ─< tool_calls
       │        └─< approvals
       ├─< documents ─< chunks ─(vector)─ chunk_embeddings
       │      └── sources (web pages, papers, files)
       ├── preferences
       └─< audit_log
models_catalog ─< model_files ─< model_benchmarks
providers
```

## 4. Tables

### 4.1 Identity and access
| Table | Key columns | Purpose |
|---|---|---|
| `users` | id, email (nullable for local single-user), username, password_hash (argon2id), is_admin, is_active | Local single-user mode creates one owner account at first run |
| `api_tokens` | id, user_id, name, token_hash (SHA-256), scopes (JSON list), last_used_at, expires_at, revoked_at | For IDE extension / scripts. Replaces existing `api_keys` (adds scopes + expiry) |
| `sessions` | id, user_id, created_at, expires_at, user_agent | Browser sessions (HTTP-only cookie) |

### 4.2 Projects and workspaces
| Table | Key columns | Purpose |
|---|---|---|
| `projects` | id, user_id, name, description, instructions (text), cloud_allowed (bool, default false) | Scope for memory, conversations and workspaces |
| `workspaces` | id, project_id, root_path (absolute, normalized), kind (`folder`/`git`), index_status, last_indexed_at, write_policy (JSON: deny globs) | A folder the AI may access |
| `index_files` | id, workspace_id, rel_path, language, size, sha256, mtime, indexed_at | Incremental index bookkeeping |
| `code_symbols` | id, file_id, name, kind, start_line, end_line, parent_id, signature | Symbol intelligence |
| `code_edges` | id, from_symbol_id / from_file_id, to_symbol_id / to_file_id, kind (`import`, `call`, `inherit`) | Dependency graph |

### 4.3 Conversations
| Table | Key columns | Purpose |
|---|---|---|
| `conversations` | id, user_id, project_id (nullable), title, pinned, archived, model_role, model_id_override, system_instructions, summary (rolling), summary_upto_message_id | Chat threads |
| `messages` | id, conversation_id, parent_id (for branches), role (`user`/`assistant`/`tool`/`system`), content, reasoning_content (nullable), model_id, provider, prompt_tokens, completion_tokens, latency_ms, finish_reason, citations (JSON), status | Messages incl. branching edits |
| `message_attachments` | id, message_id, file_id | Uploaded files attached to a message |
| `messages_fts` | FTS5 over messages.content | Conversation search |

### 4.4 Files, documents, knowledge
| Table | Key columns | Purpose |
|---|---|---|
| `files` | id, user_id, sha256, original_name, mime_type, size, storage_path, parse_status | Uploaded or generated files |
| `sources` | id, kind (`web`,`file`,`paper`,`repo`), url, title, author, published_at, fetched_at, content_sha256, file_id | Provenance for every piece of knowledge |
| `documents` | id, source_id, project_id (nullable), title, page_count, parser | Parsed document |
| `chunks` | id, document_id (or file_id for code), ordinal, text, page, start_line, end_line, token_count | Retrieval units |
| `chunk_embeddings` | chunk_id, embedding_model_id, vector (sqlite-vec / pgvector) | Vectors (one per model; re-embed on model change) |
| `chunks_fts` | FTS5 over chunks.text | Keyword half of hybrid retrieval |
| `memory_items` | id, user_id, scope (`user`,`project`,`conversation`,`repository`,`research`), scope_id, kind (`preference`,`fact`,`decision`,`convention`), content, source_message_id, confidence (`user_stated`/`inferred`), last_used_at, pinned | Transparent, deletable memory |
| `notebooks` / `notebook_entries` | id, project_id, title / id, notebook_id, kind (`note`,`source`,`experiment`,`result`,`summary`), content, data (JSON), evidence_level (`verified`,`assumption`,`experimental`) | Research notebooks |

### 4.5 Tasks, agents and approvals
| Table | Key columns | Purpose |
|---|---|---|
| `tasks` | id, user_id, project_id, kind (`agent`,`index`,`download`,`benchmark`,`workflow`), title, status (`queued`,`planning`,`awaiting_approval`,`running`,`succeeded`,`failed`,`cancelled`), agent_role, goal, plan (JSON), result_summary, outcome (`COMPLETE`/`PARTIAL`/`FAILED`), limits (JSON), started_at, finished_at | Durable task queue + agent runs |
| `task_steps` | id, task_id, ordinal, agent_role, description, status, depends_on (JSON ids), confidence, started_at, finished_at, error | Plan steps |
| `tool_calls` | id, step_id, tool_name, arguments (JSON, secrets redacted), risk_level, result_excerpt, result_blob_id, duration_ms, status | Execution log |
| `llm_calls` | id, task_id / message_id, model_id, provider, prompt_hash, prompt_tokens, completion_tokens, latency_ms, cached_tokens | Cost/latency observability; prompts stored only if logging level permits |
| `approvals` | id, task_id, kind (`file_change`,`command`,`network`,`git_write`,`delete`), payload (JSON: diff/command/url), payload_sha256, base_file_hashes (JSON), status (`pending`,`approved`,`partially_approved`,`rejected`,`expired`), decided_by, decided_at, decision_detail (JSON: approved hunks) | Approval gate records |
| `checkpoints` | id, workspace_id, task_id, created_at, manifest (JSON: path → blob sha) | Restore points before applying changes |

### 4.6 Models and runtime
| Table | Key columns | Purpose |
|---|---|---|
| `providers` | id, name, kind (`llama_server`,`ollama`,`openai_compatible`,`openai`,`anthropic`,`whisper_cpp`,...), base_url, is_local, enabled, credential_ref (keyring id, never the secret) | Provider configuration |
| `models_catalog` | id, name, family, publisher, hf_repo, license_id, license_url, gated, params_total, params_active, capabilities (JSON flags), context_window, recommended_roles (JSON) | Catalogue (shipped + user-added) |
| `model_files` | id, catalog_id, provider_id, path, quantization, size_bytes, sha256, mmproj_path, status (`downloading`,`ready`,`corrupt`), downloaded_at | Installed files |
| `model_role_bindings` | role, model_file_id, provider_id, params (JSON: ctx, temperature, thinking) | Router configuration |
| `model_benchmarks` | id, model_file_id, machine_fingerprint, backend (`cpu`,`vulkan`,`cuda`), threads, ctx, pp_tok_s, tg_tok_s, load_ms, peak_rss_mb, created_at | Measured performance |
| `eval_results` | id, model_file_id, eval_set_version, item_id, score, latency_ms | Quality evaluation |

### 4.7 Settings and audit
| Table | Key columns | Purpose |
|---|---|---|
| `preferences` | user_id, key, value (JSON) | UI and behaviour settings |
| `audit_log` | id, ts, user_id, actor (`user`,`agent:<role>`,`system`), action, resource_type, resource_id, status, ip, details (JSON, redacted) | Append-only security log (existing model extended with `actor`) |

## 5. Indexes (non-exhaustive)

- `messages(conversation_id, created_at)`, `messages(parent_id)`
- `conversations(user_id, updated_at DESC)`, `conversations(project_id)`
- `index_files(workspace_id, rel_path) UNIQUE`, `code_symbols(file_id)`, `code_symbols(name)`
- `chunks(document_id, ordinal)`, `memory_items(scope, scope_id)`
- `tasks(status, created_at)`, `approvals(status)`, `tool_calls(step_id)`
- `model_files(sha256) UNIQUE`, `audit_log(ts)`, `audit_log(action)`

## 6. Deletion semantics (privacy)

| User action | Deletes |
|---|---|
| Delete conversation | conversation, messages, FTS rows, attachments not referenced elsewhere, memory items scoped to it, derived chunks/embeddings |
| Delete memory item | the row (and its embedding) |
| Delete project | everything scoped to it (conversations, notebooks, memory, workspace metadata, index); never the user's source folder |
| Delete document/source | document, chunks, embeddings, blob if unreferenced |
| "Forget everything" | all user content tables + blobs; keeps models and settings unless also selected; runs `VACUUM` |

Each deletion writes one `audit_log` row (`action=delete`, resource type and count, no content).

## 7. Migration from the current schema

| Current (packages/database) | Target |
|---|---|
| `users` (postgresql UUID, quota fields) | `users` with portable `Uuid`; quotas moved to optional `usage_limits` table (server mode only) |
| `api_keys` | `api_tokens` (+ scopes, expiry, revoked_at) |
| `audit_logs` | `audit_log` (+ actor) |
| `video_results` (`metadata` column — reserved name; `__repr__` slices a UUID → TypeError) | Kept for the video planner as `video_results` with `extra` JSON column; fixed `__repr__` |
| `session.py` creates a PostgreSQL engine with pool args **at import time** (breaks tests without `psycopg`; breaks SQLite) | Engine created lazily from settings in an app factory; SQLite-aware arguments; `PRAGMA journal_mode=WAL; foreign_keys=ON` |
