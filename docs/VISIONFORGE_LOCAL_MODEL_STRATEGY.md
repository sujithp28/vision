# VisionForge AI — Local Model Strategy

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Hardware](VISIONFORGE_HARDWARE_REQUIREMENTS.md) · [Orchestration](VISIONFORGE_AI_ORCHESTRATION_DESIGN.md)

> Licenses and parameter counts below were checked against the Hugging Face model cards on
> 2026-12-18. Speeds are **ESTIMATES** for the current laptop (see the hardware document) until
> the Phase 1 benchmark runs. Benchmark quality claims come from vendor model cards and public
> reports. VisionForge will run its own evaluation set before final selection (§7).

---

## 1. Principles

1. **One resident LLM on the current laptop.** Other models (embedding, speech, image) load on demand and unload when idle.
2. **Prefer hybrid "thinking" models.** One model can answer quickly (thinking off) or reason step by step (thinking on). This replaces a separate reasoning model on small hardware.
3. **Prefer natively multimodal models.** Avoids a second model for image understanding.
4. **Prefer permissive licenses** (Apache-2.0, MIT). Models with custom licenses are allowed only when the user accepts the license in the Model Manager.
5. **GGUF + llama.cpp is the default format and runtime** (CPU-friendly, quantized, single file). Everything is reached through an **OpenAI-compatible HTTP interface**, so the same code can later point at vLLM on a workstation or at a cloud API.
6. **Measure, then choose.** The catalogue ships with recommendations. The Model Manager benchmarks them on the user's machine and shows the real numbers.

## 2. Inference engine evaluation

| Engine | Strengths | Weaknesses on this laptop | Role in VisionForge |
|---|---|---|---|
| **llama.cpp (`llama-server`)** | Best CPU performance; AVX-512 support; Vulkan and SYCL backends for Intel iGPU; GGUF quantization; OpenAI-compatible API; embeddings, reranking, multimodal (mmproj), grammar/JSON-schema constrained output; prompt-cache reuse; prebuilt Windows binaries (no compiler needed) | Must manage the process and model files yourself | **Default runtime.** VisionForge's Runtime Manager starts/stops `llama-server` processes |
| **Ollama** | Easiest install, model library, automatic load/unload | Extra daemon; less control over llama.cpp flags; Intel iGPU support depends on its Vulkan path; its model storage is separate from VisionForge's | **Optional provider.** If the user already has Ollama, VisionForge can use it through its OpenAI-compatible endpoint |
| **Hugging Face Transformers (PyTorch)** | Widest model coverage; reference implementations | ~2–3 GB of PyTorch dependencies; slow on CPU without quantization; high RAM | **Not in core.** Allowed only in optional, isolated workers for models with no GGUF port |
| **vLLM** | Best multi-user GPU throughput (paged attention, continuous batching) | Needs an NVIDIA/AMD GPU; Linux-first; no benefit on a CPU laptop | **Workstation/server runtime later.** Same OpenAI-compatible contract, so no code change |
| `llama-cpp-python` (used by VisionForge v1 today) | In-process, simple | Blocks the API process; a model crash kills the API; needs a C++ compiler on Windows unless wheels exist; lags behind upstream llama.cpp | **Deprecate** in favour of an out-of-process `llama-server` |
| `whisper.cpp` | Fast CPU speech-to-text, GGUF-style models | Separate binary | **Speech-to-text runtime** |
| `stable-diffusion.cpp` | CPU/Vulkan image generation without PyTorch | Slow on CPU | **Optional image-generation runtime** (P3) |

## 3. Model family evaluation (verified licenses)

| Family | Representative checked | License (HF card) | Gated? | Assessment |
|---|---|---|---|---|
| **Qwen 3.5 / 3.6** (Alibaba) | Qwen3.5-0.8B/2B/4B/9B, Qwen3.6-35B-A3B | **Apache-2.0** | No | Strongest small open family as of late 2026; hybrid thinking; native vision; long context (model cards cite 262K). **Primary family.** |
| Qwen 3 Coder / Embedding | Qwen3-Coder-30B-A3B-Instruct, Qwen3-Embedding-0.6B | **Apache-2.0** | No | Coder MoE for upgraded RAM; best small embedding model choice |
| Qwen 2.5 Coder | Qwen2.5-Coder-7B-Instruct | Apache-2.0 | No | Older but trained for fill-in-the-middle (FIM); candidate for autocomplete |
| **Gemma 4** (Google) | gemma-4-E4B-it, gemma-4-26B-A4B-it | **Apache-2.0** (new for Gemma 4; earlier Gemma versions used custom terms) | No | Strong alternative; E4B accepts image + audio input. **Secondary family / fallback** |
| **Phi-4** (Microsoft) | Phi-4-mini-instruct (3.8B) | **MIT** | No | Good reasoning per parameter, text-only, shorter effective context. **Fallback chat model** |
| **Mistral** | Ministral-3-8B-Instruct-2512, Devstral-Small-2-24B | **Apache-2.0** | No | Ministral 8B is a viable mid-size option; Devstral 24B (agentic coding) needs ≥ 32 GB RAM and is slow on CPU (dense) |
| **DeepSeek** | DeepSeek-R1-Distill-Qwen-7B | **MIT** | No | Older reasoning distill; superseded by hybrid-thinking Qwen 3.5. Large DeepSeek V3/R1 models are far beyond laptop scale |
| **Llama** (Meta) | Llama-3.2-3B-Instruct, Llama-4-Scout | **Custom Llama license** (llama3.2 / llama4); **gated** | Yes | Not "open source" by OSI definition: acceptable-use policy, attribution requirements, and limits for very large companies. Llama 4 Scout (109B total) does not fit. **Not recommended as a default** |
| **gpt-oss** (OpenAI) | gpt-oss-20b | **Apache-2.0** | No | 21B MoE, 3.6B active, MXFP4 ≈ 13 GB. Good reasoning/tool use. **Candidate after RAM upgrade** |
| Embedding alternatives | BAAI/bge-m3 | MIT | No | Multilingual, hybrid dense+sparse. Fallback embedding |
| Speech | openai/whisper-large-v3-turbo; hexgrad/Kokoro-82M | MIT; Apache-2.0 | No | STT and TTS defaults |
| Image generation | black-forest-labs/FLUX.1-schnell | Apache-2.0 (gated download) | Yes | 12B: too slow for this laptop; workstation option |

> **License note:** "open-weight" ≠ "open source". VisionForge stores each model's license ID and
> card link in the model registry, shows it before download, and refuses to auto-download any model
> whose license is not in the user's allowed list (default allow-list: Apache-2.0, MIT, BSD, OpenRAIL
> variants after explicit acceptance).

## 4. Recommended model set

### 4.1 Current laptop (16 GB RAM, CPU / Iris Xe)

| Role | Model | Quant | RAM (weights) | Disk | Context to configure | ESTIMATED speed | Notes |
|---|---|---|---|---|---|---|---|
| **Default chat + coding + vision + light reasoning** | **Qwen3.5-4B** | Q4_K_M (+ mmproj F16) | ~2.9 GB + ~0.6 GB | ~3.5 GB | **8K default** (16K uses 4.75 GB RAM, measured) | **MEASURED 10.6 tok/s gen (CPU), 55 tok/s prefill CPU / 110–123 Iris Xe** | Thinking off by default; on for "Reason" mode |
| Quality mode (on demand, swap in) | **Qwen3.5-9B** | Q4_K_M | ~5.8 GB | ~6 GB | 8–16K | 4–6 tok/s | Requires closing heavy apps; Model Manager warns |
| Fast helper (routing, titles, summaries, query rewriting) | **Qwen3.5-0.8B** | Q8_0 | ~0.9 GB | ~0.9 GB | 8K | 30+ tok/s | Optional; only loaded if the RAM budget allows, otherwise the default model does these tasks |
| Embeddings | **Qwen3-Embedding-0.6B** | Q8_0 | ~0.6 GB | ~0.6 GB | 8K input | — | Fallback: bge-m3 |
| Reranker (optional, P2) | Qwen3-Reranker-0.6B *(license to verify at selection)* | Q8_0 | ~0.6 GB | ~0.6 GB | — | — | Improves RAG precision |
| Speech-to-text | **whisper small** (multilingual) via whisper.cpp; large-v3-turbo for offline file transcription | ggml | 0.5 / 1.6 GB | same | — | 2–4× / ~1× real time | MIT |
| Text-to-speech | **Kokoro-82M** | ONNX/fp32 | ~0.3 GB | ~0.3 GB | — | faster than real time | Apache-2.0; fallback Piper (MIT) |
| OCR | **Tesseract 5** (Apache-2.0) for fast plain OCR; the VLM for hard layouts | — | small | ~50 MB | — | — | |
| Document parsing | Docling (MIT) or pypdf + python-docx + openpyxl | — | — | — | — | — | Library choice made in Phase 4 |
| Image generation (P3) | SD-1.5-class or SDXL-class model via stable-diffusion.cpp | Q8/Q4 | 2–7 GB | 2–7 GB | — | ~1 min/image | **License varies per checkpoint (OpenRAIL, Stability community/non-commercial). Must be checked per model** |
| Video generation | — | — | — | — | — | — | Not supported on this hardware |

**Disk budget for the full laptop set:** ≈ 15 GB (without image generation).

### 4.2 After RAM upgrade to 32–64 GB

| Role | Model | Quant | RAM | Why |
|---|---|---|---|---|
| Default coding + reasoning | **Qwen3.6-35B-A3B** or **Qwen3-Coder-30B-A3B-Instruct** | Q4_K_M | ~19–21 GB | MoE with ~3B active parameters: much smarter, similar speed to a 4B dense model |
| Alternative reasoning | gpt-oss-20b | MXFP4 | ~13 GB | Strong tool use; Apache-2.0 |
| Chat/vision | Qwen3.5-9B resident alongside | Q4_K_M | ~6 GB | Fits together with an MoE on 64 GB |

### 4.3 Workstation (24–32 GB VRAM or 128 GB unified memory)

Qwen3.6-35B-A3B at higher precision (Q6/Q8) or a dense 27B on GPU via vLLM or llama.cpp CUDA; FIM coder for autocomplete; FLUX.1-schnell for images; Wan-family models for video. The exact choice will be re-evaluated when the hardware is bought.

## 5. Single-model vs. specialized multi-model architecture

| Criterion | Single model (Qwen3.5-4B does everything) | Specialized models (chat, coder, reasoner, VLM loaded per task) |
|---|---|---|
| RAM | ✅ ~4 GB total | ❌ 10–20 GB if co-resident; otherwise frequent swaps |
| Latency | ✅ No swap delays; prompt cache stays warm | ❌ 5–15 s to swap; cache lost on each swap |
| Quality per task | ⚠️ Good generalist, not the best at any one task | ✅ Best model per task |
| Complexity | ✅ Simple routing | ❌ Router, swap policy, per-model prompt formats |
| Fit for current laptop | ✅ **Best fit** | ❌ Only with on-demand swapping |
| Fit for workstation | ⚠️ Leaves capacity unused | ✅ **Best fit** |

**Decision:** design the **Model Router** for multi-model routing (role → model mapping), but
configure it on the laptop so that all LLM roles map to the **same resident model**. Only
embedding/speech/image models are separate, and they load on demand. Upgrading hardware then
means changing configuration, not code.

## 6. Context-length policy

Long context is expensive on CPU: prefill time grows roughly linearly with prompt length, and KV memory grows with it too.

| Use | Default context budget on laptop | Strategy |
|---|---|---|
| Chat | 16K | Rolling summary of older turns |
| Coding | 16K (32K max) | Retrieve top-k relevant chunks and symbol outlines, never whole repos |
| Research | 16K | Extract and rank passages; cite passage IDs |
| Agent steps | 8–12K per step | Step-local context + shared task summary |

The assembled prompt must stay ≤ 80% of the configured context. The rest is reserved for the answer.

## 7. Model evaluation plan (before finalizing defaults)

1. Build a 30–60 item **owner evaluation set**: 15 coding (explain, fix, write test, refactor) taken from real repos (VisionForge, Pearl), 10 chat/writing, 10 research questions with known answers, 5 document Q&A, 5 image questions, 5 tool-calling/JSON tasks.
2. Run each candidate (Qwen3.5-2B/4B/9B, Phi-4-mini, Gemma-4-E4B, Ministral-3-8B) through VisionForge's own harness, scoring correctness, JSON/tool-call validity, and speed.
3. Choose defaults per role from measured results. Re-run the evaluation whenever a model or quantization changes.
4. Store results in the database (`model_benchmarks`) and in `docs/benchmarks/`.

## 8. Optional cloud escalation

Cloud providers (OpenAI, Anthropic, OpenRouter, Gemini) remain available as **opt-in providers**
behind the same interface. Rules:

- Off by default; enabled per provider with a key stored in the OS credential store.
- Per-request badge showing "☁ sent to <provider>".
- Workspace content is never sent to a cloud provider unless that workspace has cloud use enabled.
- Monthly spend limit configurable.
