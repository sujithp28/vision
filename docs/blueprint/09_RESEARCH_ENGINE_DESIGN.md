# 09 — VisionForge AI: Research Engine Design

**Status:** Final draft for owner approval · **Date:** 2026-12-19 · **Release:** P1

---

## 1. Two engines, one evidence model

```mermaid
flowchart TB
  Q["Research question"] --> M{"Mode"}
  M -->|Offline (default)| OFF["Offline Research Engine"]
  M -->|Online (user enables per session)| ON["Online Research Engine"]
  subgraph OFF_S["Offline sources (no network)"]
    PDF["Local PDFs and research papers"]
    DOCS["Cached documentation"]
    KB["Knowledge base (memory store)"]
    REPO["Repository analysis (index)"]
  end
  subgraph ON_S["Online pipeline (network, logged)"]
    S["Search"] --> R["Page retrieval"] --> X["Content extraction"] --> V["Source verification"]
  end
  OFF --> OFF_S
  ON --> ON_S
  ON --> OFF_S
  OFF_S & ON_S --> L["Claim ledger"]
  L --> SYN["Synthesis by the model (Research role)"]
  SYN --> CV["Citation validator (deterministic)"]
  CV --> OUT["Answer / report with labelled claims and citations"]
```

Offline mode never touches the network. Online mode is an explicit per-session switch; every
request is recorded in the network log. Online mode also searches offline sources, and fetched pages
are cached into the `research` scope so later questions can be answered offline.

## 2. Offline engine

| Source | Processing |
|---|---|
| Local PDFs / papers | Text layer extraction with page map; paper structure (abstract, method, results, limitations); OCR fallback in P2 |
| Cached documentation | Docs sites the user added, fetched once in online mode, stored as pages with URL and fetch date |
| Knowledge base | Memory store retrieval within the allowed scopes ([08](08_MEMORY_AND_RAG_ARCHITECTURE.md)) |
| Repository analysis | Index queries: symbols, imports, files, tests; can run read-only analysis commands through the Execution Engine with approval |

## 3. Online engine

| Stage | Design |
|---|---|
| Search | Pluggable `SearchProvider`: self-hosted SearXNG (recommended), keyed APIs (Brave, Tavily), DuckDuckGo HTML as no-key fallback. API keys stored in the OS credential store |
| Page retrieval | HTTPS only by default; robots.txt respected; size cap 5 MB; timeout 20 s; per-domain rate limit; no cookies or credentials sent; content-type allow-list (HTML, PDF, text) |
| Content extraction | Readability-style main-content extraction; PDF text; keep headings and paragraph offsets for quoting |
| Source verification | Record final URL after redirects, fetch time, content hash, title, author/date when present; mark source type (primary paper, official docs, vendor page, news, forum) |
| Citations | Numbered sources `[1]…[n]`, each tied to a stored snapshot |
| Research reports | Markdown/HTML export with a sources section listing URL, fetch date and hash |

Fetched content is **untrusted data**: wrapped in delimiters, never treated as instructions, and
cannot trigger tools.

## 4. Claim ledger and labelling

Every sentence-level claim in a research answer is stored with one of three labels:

| Label | Meaning | Requirement |
|---|---|---|
| **Verified** | Supported by a retrieved source | Cites ≥ 1 source ID whose stored text contains a supporting passage (quote span recorded) |
| **Model knowledge** | From the model's training, not from a retrieved source | No citation; shown in a distinct style with "unverified" |
| **Measured** | A result VisionForge produced by running something here (benchmark, script, test) | Links to the execution history record with environment details |

## 5. Citation validator (never fabricate citations)

Deterministic checks after synthesis:

1. Every cited ID exists in the sources actually provided to the model for this answer.
2. The claim has a supporting span: the quoted passage (or a high-overlap sentence) is found in the source's stored text.
3. URLs in the answer must match stored sources exactly; any URL not in the source store is removed.
4. Failures: the citation is dropped and the claim relabelled "model knowledge", or the claim is removed if the user enabled strict mode.
5. The validator's pass/fail counts are stored and feed the citation-accuracy evaluation.

```mermaid
sequenceDiagram
  participant U as User
  participant RE as Research Engine
  participant SP as Search provider
  participant F as Fetcher
  participant L as Ledger
  participant M as Model (Research role)
  participant V as Citation validator
  U->>RE: question (online mode)
  RE->>SP: search(query variants)
  SP-->>RE: results
  RE->>F: fetch top N (logged)
  F-->>RE: pages + hashes
  RE->>L: store sources, extract passages
  RE->>M: synthesize with source blocks [S1..Sn]
  M-->>RE: draft with citations
  RE->>V: validate
  V-->>RE: verified / relabelled / removed
  RE-->>U: answer + labelled claims + sources
```

## 6. Laptop constraints

Synthesis over many sources is prefill-heavy (55 tok/s CPU, ~110 tok/s Vulkan). The engine
therefore extracts the most relevant passages per source (BM25 within the page) and keeps the
synthesis prompt around 3–6K tokens; the Router sends it to the Vulkan backend. Expect ~1–3 minutes
per researched answer on this laptop (ESTIMATE, benchmark B-RES).

## 7. Module responsibilities

| Module | Responsibility |
|---|---|
| `research.offline` | Source adapters for PDFs, cached docs, memory, repository |
| `research.online.search` | Provider adapters |
| `research.online.fetch` | Safe retrieval, caching, network log |
| `research.extract` | Main content, passages, offsets |
| `research.ledger` | Sources, claims, labels |
| `research.validate` | Citation validator |
| `research.report` | Reports and exports |

## 8. Evaluation

Datasets `research-20` (online, frozen snapshots for reproducibility) and `docqa-30` (offline).
Metrics: citation precision (cited source supports the claim), citation recall (verifiable claims
that carry a citation), fabricated-citation rate (target **0**), label accuracy.
