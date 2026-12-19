# 04 — VisionForge AI: Local Model Strategy

**Status:** Final draft for owner approval · **Date:** 2026-12-19

---

## 1. Decisions

| # | Decision | Rationale |
|---|---|---|
| M1 | **llama.cpp (`llama-server`) is the one initial inference runtime.** | Best CPU performance on this laptop, Vulkan backend for Iris Xe, GGUF, OpenAI-compatible API, embeddings, JSON-schema constrained output, prompt-cache reuse, prebuilt Windows binaries. Already installed and benchmarked. |
| M2 | **GGUF is the model format.** | One format, checksummed files the Registry owns, quantization choice per machine. |
| M3 | **A unified `Provider` interface** (exists since migration step M2) hides the runtime. | New backends are adapters, not rewrites. |
| M4 | **Ollama: evaluate, do not install by default.** | Useful only if it beats llama-server on a measured criterion (setup friction for new users, model-library convenience). It would bring a second model store and a daemon. |
| M5 | **vLLM: reserved for suitable GPU hardware** (Linux, NVIDIA/AMD, ≥ 16 GB VRAM). | No benefit on a CPU laptop. Same OpenAI-compatible contract, so no code change later. |
| M6 | **Transformers: not in core.** Allowed only in an isolated optional worker for a model with no GGUF port, with a demonstrated requirement. | 2–3 GB of dependencies; slow on CPU. |
| M7 | **In-process `llama-cpp-python` is deprecated.** | Blocks the event loop (S8), crashes take the API down. Removed once the Runtime Manager lands (M4 of migration). |
| M8 | **Cloud providers are optional adapters**, consent-gated ([01](01_PRODUCT_REQUIREMENTS.md) §5). | Local is primary. |

```mermaid
flowchart LR
  ROUTER["Model Router"] --> IF["Provider interface<br/>chat · chat_stream · embed · list_models · health"]
  IF --> LS["LlamaServerProvider (P0, default)"]
  IF --> OAI["OpenAICompatibleProvider<br/>(LM Studio, vLLM, Ollama's /v1) — P2"]
  IF --> CLOUD["Cloud adapters: OpenAI, Anthropic, OpenRouter — optional, consent-gated"]
  IF --> MOCK["Mock / Scripted providers (tests)"]
  LS --> CPU["llama-server CPU build"]
  LS --> VK["llama-server Vulkan build"]
```

## 2. Model set by hardware tier

### 2.1 Laptop (16 GB, CPU + Iris Xe) — P0/P1

| Role | Model | Quant | Backend | Status |
|---|---|---|---|---|
| Chat, coding, reasoning (thinking on/off) | Qwen3.5-4B | Q4_K_M | CPU for prompts < 2.3K tokens, Vulkan above | Downloaded, benchmarked |
| Low-RAM fallback | Qwen3.5-2B | Q4_K_M | CPU | Download in P1 after approval |
| Document embeddings | Qwen3-Embedding-0.6B | Q8_0 | Vulkan when chat is idle | Downloaded, benchmarked |
| Code embeddings | small 30–100M model (candidate list in P1) | — | CPU/Vulkan | To evaluate (B-EMB) |
| Vision | Qwen3.5-4B + mmproj | F16 projector | CPU/Vulkan | P2 |
| Speech | whisper.cpp small; Kokoro-82M | — | CPU | P2 |

### 2.2 Recommended tier (32–64 GB RAM) — after evidence

A 20–35B mixture-of-experts model with ~3B active parameters as the default coding/reasoning
model (candidates: Qwen3-Coder-30B-A3B, gpt-oss-20b, Qwen3.6-35B-A3B). Speed should stay near the
4B model because speed tracks active parameters (ESTIMATE until measured).

### 2.3 Workstation (≥ 24 GB VRAM)

27–35B dense or larger MoE on GPU via llama-server CUDA or vLLM; FIM autocomplete model;
image and video generation runtimes.

## 3. Single model with modes, not many models

On the laptop, "Coding", "Reasoning" and "Chat" use **the same resident model** with different
parameters (thinking on/off, temperature, max tokens, grammar). Switching models costs ~5–6 s and
RAM; switching modes costs nothing. Specialized models are added only when the evaluation system
shows a measured gain that outweighs the swap cost.

## 4. Context-length policy

| Tier | Default ctx | Max ctx offered | Rule |
|---|---|---|---|
| Laptop | **8K** | 16K (with apps closed, or q8_0 KV after B-KVQ) | ContextManager keeps the assembled prompt ≤ 80% of ctx |
| Recommended | 16K | 32K | Same |
| Workstation | 32K | model max | Same |

Long contexts are expensive in *time* as well as RAM (55 tok/s CPU prefill). Retrieval and
summarization are preferred to filling the window.

## 5. Registry metadata per model

`id, family, params_total, params_active, quant, file, sha256, size_bytes, license_id, license_url,
gated, capabilities[chat, tools, vision, embed, fim, thinking], ctx_max, kv_bytes_per_token
(measured or estimated, with evidence flag), measured_benchmarks[machine_id → pp, tg, load_s, rss]`.

Models whose license is not on the user's allow-list (default: Apache-2.0, MIT, BSD) are not
auto-downloaded; the license is shown before every download.

## 6. Download and import policy

1. Downloads only after explicit user approval of model, size and license.
2. Resume support; SHA-256 verification against the Registry; mismatches are deleted and refused.
3. Imported local GGUF files are hashed and read for metadata; their RAM estimate is marked ESTIMATE until benchmarked.
4. No model is ever loaded without a Resource Manager admission ([05](05_MODEL_ROUTER_DESIGN.md) §4).

## 7. Model evaluation before changing a default

A default model changes only when the candidate beats the current default on the evaluation
datasets ([14](14_TESTING_AND_EVALUATION.md)) for that role **and** stays within the resource
budget on the target tier. The comparison report is stored.
