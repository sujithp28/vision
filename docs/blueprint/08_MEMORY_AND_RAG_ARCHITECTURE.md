# 08 — VisionForge AI: Memory and RAG Architecture

**Status:** Final draft for owner approval · **Date:** 2026-12-19

---

## 1. One memory infrastructure, strict scopes

All memory — conversation history, preferences, project facts, repository knowledge, research
sources and documents — lives in **one store** with one API. Isolation comes from **scopes**, not
from separate databases.

| Scope | Holds | Default visibility |
|---|---|---|
| `user` | Preferences, custom instructions, facts the user saved about themselves | All conversations, **except** projects marked "isolated" |
| `conversation` | Messages, rolling summaries, attached files | That conversation only |
| `project` | Decisions, conventions, "don't touch" paths, build/test commands | That project's conversations, tasks and workspaces |
| `repository` | Index: files, symbols, imports, chunks, embeddings | Workspaces of the owning project |
| `research` | Fetched sources, claim ledger, notes, reports | The research session; promoted to `project` only on request |
| `documents` | Uploaded files, parsed chunks, page maps | The conversation or project they were attached to |

## 2. Scope isolation rule

> Project information never enters another project's context unless the user has explicitly linked the two projects.

Enforcement:

1. **The caller computes the allowed scope set**, never the model:
   `allowed = {user (unless isolated), this conversation, this project, linked projects (explicit rows in project_links)}`.
2. Every retrieval query takes an `AllowedScopeSet` argument; the repository layer adds `WHERE scope_id IN (...)` to **both** the FTS query and the vector query. There is no code path that queries memory without a scope set.
3. Memory items carry `scope_type` + `scope_id` as NOT NULL columns.
4. Cross-scope tests (release gate): seed project A and B with distinct canary strings; every retrieval from A's context must never return B's canary, across FTS, vector and summary paths.
5. Cloud routing honours `local_only` projects: their memory is never placed in a cloud-bound prompt.

```mermaid
flowchart LR
  REQ["Request in Project A, Conversation 12"] --> SC["Scope resolver<br/>(user, conv:12, project:A, links: A↔C)"]
  SC --> Q["Hybrid retrieval with scope filter"]
  Q --> FTS["FTS5 BM25"]
  Q --> VEC["sqlite-vec kNN"]
  FTS & VEC --> FUSE["Reciprocal-rank fusion + recency + pins"]
  FUSE --> CTX["ContextManager: delimit as untrusted, cite sources, fit budget"]
  B["Project B data"] -. "never reachable" .-x Q
```

## 3. Storage

| Data | Store |
|---|---|
| Memory items, chunks, metadata | SQLite tables (see [11](11_DATABASE_DESIGN.md)) |
| Full-text index | SQLite FTS5 (external-content tables) |
| Vectors | `sqlite-vec` virtual table, 1,024-dim (Qwen3-Embedding-0.6B) |
| Original files | Content-addressed blob store in the data directory (`blobs/ab/cd…`) |
| Server mode (later) | PostgreSQL + pgvector + tsvector, same repository interface |

## 4. Ingestion pipeline

```mermaid
flowchart LR
  F["File / web page / repo file"] --> P["Parse (text, PDF text layer, CSV; DOCX/XLSX in P1; OCR in P2)"]
  P --> C["Chunk (structure-aware: headings, pages, code symbols)"]
  C --> K["Keyword index (FTS5) — immediately searchable"]
  C --> EQ["Embedding queue (background, idle-only)"]
  EQ --> E["Embedding server (on demand, Vulkan)"]
  E --> V["sqlite-vec"]
```

**Embedding is the measured bottleneck** (1–2 chunks/s). Therefore:

- keyword search and symbol search work instantly; vectors arrive later and the UI shows indexing progress;
- files the user opens or asks about are embedded first;
- embedding runs only when the chat model is idle and yields to interactive requests;
- a smaller code-embedding model will be evaluated (B-EMB) for repository chunks.

## 5. Retrieval-augmented generation

1. Query rewrite (optional, skipped on slow hardware).
2. Hybrid retrieval within the allowed scope set, top-k 20 → rerank by fusion score → top 6–10 within the token budget.
3. Each retrieved chunk is wrapped as untrusted data with its source ID:
   `<source id="S3" kind="document" path="report.pdf" page="4">…</source>`.
4. The model is instructed to cite `[S3]`; the citation checker verifies every cited ID was actually provided, and that quoted text appears in the source. Unverifiable citations are removed and the claim is relabelled "model knowledge".

## 6. Memory visibility, editing and deletion

| Requirement | Design |
|---|---|
| Visible | Knowledge screen lists every item: content, scope, source, created, last used, used-in-answer count |
| Editable | Edit text or scope (moving to a broader scope requires confirmation); edits re-embed |
| Deletable | Delete one item, a source, a conversation, a project, or everything |
| Deletion is real | Rows, FTS entries, vectors and orphaned blobs are removed in one transaction plus blob GC; a deletion test verifies nothing remains searchable |
| Memory writes are visible | When the assistant proposes to remember something, the UI shows it with **Keep / Undo**; automatic saving is off in P1 |
| Provenance | Every item records whether it was user-written, AI-proposed-and-accepted, or derived (index) |

## 7. Conversation context management

- Rolling summary when history exceeds the budget; the summary is itself a memory item in the conversation scope, visible and editable.
- Pinned messages are always kept.
- The ContextManager keeps the assembled prompt ≤ 80% of model context and records what was dropped.

## 8. Module responsibilities

| Module | Responsibility |
|---|---|
| `memory.store` | CRUD with mandatory scope, transactions, deletion |
| `memory.scopes` | Resolve allowed scope sets; project links |
| `memory.ingest` | Parsing, chunking, keyword indexing, embedding queue |
| `memory.retrieve` | Hybrid search, fusion, budget fitting |
| `memory.citations` | Source IDs, citation verification |

## 9. Phasing

P0: conversation history, file attachments with keyword retrieval and citations, repository BM25 +
symbols. P1: embeddings, hybrid retrieval, project memory, Knowledge screen. P2: automatic memory
proposals, consolidation, cross-project linking UI.
