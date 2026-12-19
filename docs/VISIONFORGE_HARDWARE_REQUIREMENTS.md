# VisionForge AI — Hardware Requirements

**Status:** Draft for approval · **Date:** 2026-12-18
**Related:** [Model strategy](VISIONFORGE_LOCAL_MODEL_STRATEGY.md) · [Roadmap](VISIONFORGE_IMPLEMENTATION_ROADMAP.md)

> **Evidence levels used in this document**
> - **MEASURED**: read from this laptop on 2026-12-18 with Windows CIM/WMI queries.
> - **VENDOR SPEC**: from Dell or Intel published specifications.
> - **ESTIMATE**: calculated from memory bandwidth and model size. Not yet benchmarked on this machine. Phase 1 of the roadmap replaces every estimate with a measured number.
>
> **Update 2026-12-18 (Phase 1):** Qwen3.5-4B and Qwen3-Embedding-0.6B have been benchmarked.
> See [benchmarks/2026-12-laptop-baseline.md](benchmarks/2026-12-laptop-baseline.md). Measured values
> below are marked **MEASURED**. The embedding-speed estimate was wrong by ~50× and has been corrected.

---

## 1. Current laptop: measured inventory

| Item | Value | Source |
|---|---|---|
| Manufacturer | Dell Inc. | MEASURED |
| Model | **Latitude 5420** (SKU 0A20) | MEASURED |
| CPU | **Intel Core i7-1185G7** (11th gen "Tiger Lake"), 3.0 GHz base | MEASURED |
| Cores / threads | **4 cores / 8 threads** | MEASURED |
| CPU cache | L2 5 MB, L3 12 MB | MEASURED |
| CPU instruction sets relevant to inference | AVX2, AVX-512, AVX-512 VNNI (Tiger Lake) | VENDOR SPEC; confirm in Phase 1 from llama.cpp `system_info` |
| RAM installed | **16 GB** (2 × 8 GB SK hynix HMAA1GS6CJR6N-XN SO-DIMM) | MEASURED |
| RAM visible to OS | 15.39 GB | MEASURED |
| RAM free at inspection | **5.73 GB** (Claude desktop app ~3 GB, Chrome, Defender, etc. running) | MEASURED |
| RAM type / speed | **DDR4-3200, dual channel**, configured at 3200 MT/s | MEASURED |
| RAM slots | 2, both occupied | MEASURED |
| Max supported RAM | **64 GB (2 × 32 GB)** | VENDOR SPEC (Dell Latitude 5420 Setup and Specifications) |
| Theoretical memory bandwidth | 51.2 GB/s (≈ 35–40 GB/s achievable) | Calculated / ESTIMATE |
| GPU | **Intel Iris Xe Graphics** (integrated, 96 EU, device 9A49) | MEASURED |
| GPU driver | 32.0.101.7088 (dated 2026-06-17) | MEASURED |
| Dedicated VRAM | **None.** The iGPU shares system RAM | MEASURED |
| NVIDIA GPU / CUDA | **Not present.** No `nvidia-smi`, no CUDA toolkit, `CUDA_PATH` unset | MEASURED |
| NPU | None detected | MEASURED |
| Storage | **WD PC SN530 NVMe, 512 GB** (476.9 GB usable) | MEASURED |
| Free storage | **417.6 GB** on C: | MEASURED |
| OS | **Windows 11 Enterprise**, build 26200, 64-bit | MEASURED |
| Page file | 2.9 GB allocated | MEASURED |
| Domain-joined | No | MEASURED |
| Python | 3.12.10 (Microsoft Store) | MEASURED |
| Git | 2.56.1 | MEASURED |
| Node.js / Docker / Ollama | Not installed | MEASURED |
| WSL | Present | MEASURED |
| Expansion | Thunderbolt 4 / USB-C on i7 models (external GPU possible) | VENDOR SPEC; verify port label |

### 1.1 What this hardware means

1. **Inference is CPU-bound and memory-bandwidth-bound.** With no discrete GPU, every generated token streams the model's active weights from DDR4 RAM. Rule of thumb: *generation tok/s ≈ effective bandwidth (≈ 35 GB/s) ÷ size of active weights (GB)*.
2. **Prompt processing (prefill) is the hidden bottleneck.** Four Tiger Lake cores can process roughly tens of tokens per second for a 4–9B model (ESTIMATE). A coding request with 8,000 tokens of repository context can therefore take **1–5 minutes before the first answer token appears**. This shapes the whole architecture: aggressive context selection, prompt caching (KV reuse) and small models for agent loops.
3. **RAM is the hard ceiling.** About 6–8 GB is realistically available for models with normal apps open. Closing Chrome and the Claude desktop app frees roughly 4 GB more.
4. **The iGPU may help with prefill.** llama.cpp has Vulkan and SYCL backends that run on Intel Iris Xe. Gains on a 96-EU Tiger Lake iGPU are uncertain (the iGPU shares the same memory bandwidth, so generation speed will not improve much). Phase 1 measures CPU vs. Vulkan and picks the faster one.
5. **Storage and disk speed are not constraints.** 417 GB free easily holds a 50–100 GB model library. NVMe loads a 3–6 GB model in seconds.

## 2. Workload sizing

Memory needed = **model weights** (quantized file size) + **KV cache** (grows with context length) + **runtime overhead** (~0.3–0.5 GB) + **VisionForge itself** (API + DB + UI ≈ 0.5–1 GB).

Reference sizes (Q4_K_M GGUF unless noted; weight sizes are approximate):

| Model | Params (total / active) | Q4 weights | Typical KV cache @ 8K ctx | ESTIMATED gen tok/s on this laptop |
|---|---|---|---|---|
| Qwen3.5-0.8B | 0.8B | ~0.6 GB | small | 30–45 |
| Qwen3.5-2B | 2.3B | ~1.5 GB | small | 15–25 |
| Qwen3.5-4B | 4.7B | 2.54 GiB (MEASURED) | server RSS 4.75 GB at 16K ctx (MEASURED) | **MEASURED: 10.6 CPU / 6.1 Iris Xe; prefill 55–58 CPU / 109–123 Iris Xe** |
| Phi-4-mini (3.8B) | 3.8B | ~2.4 GB | ~0.5–1 GB | 9–13 |
| Qwen3.5-9B | 9.7B | ~5.8 GB | ~0.5–1 GB | 4–6 |
| Qwen2.5-Coder-7B | 7.6B | ~4.7 GB | ~0.5 GB | 5–7 |
| gpt-oss-20b (MXFP4) | 21B / 3.6B | ~13 GB | ~0.5 GB | 8–12 (**only with ≥ 32 GB RAM**) |
| Qwen3-Coder-30B-A3B | 30.5B / 3.3B | ~18.5 GB | ~0.8 GB | 10–14 (**only with ≥ 32 GB RAM**) |
| Qwen3.6-35B-A3B | 36B / 3B | ~21 GB | ~0.8 GB | 10–14 (**only with ≥ 32 GB RAM**) |
| Qwen3-Embedding-0.6B | 0.6B | 0.64 GB (Q8), server RSS 1.0–1.6 GB (MEASURED) | n/a | **MEASURED: 1 chunk/s CPU, 2 chunks/s Iris Xe** (200-token chunks; 210 / 407 tok/s) |
| Whisper small / large-v3-turbo (whisper.cpp) | 0.24B / 0.8B | ~0.5 / ~1.6 GB | n/a | ~2–4× / ~0.5–1× real time |
| Kokoro-82M TTS | 0.08B | ~0.3 GB | n/a | faster than real time |

KV-cache figures depend on architecture (grouped-query attention, hybrid linear attention) and cache quantization. They are ESTIMATES until Phase 1.

### 2.1 The seven required scenarios, evaluated for the current laptop

| # | Scenario | RAM needed | Fits in 16 GB? | Verdict |
|---|---|---|---|---|
| 1 | One local coding model | 4B: ~4 GB · 9B: ~7.5 GB | ✅ 4B comfortable · ⚠️ 9B only with other apps closed | **Run Qwen3.5-4B by default; 9B on demand** |
| 2 | Coding model + embedding model | **MEASURED ≈ 5.8 GB** (4.75 GB chat at 16K ctx + ~1.0 GB embed); 1.17 GB system RAM left with desktop apps open | ⚠️ tight | **Supported with 8K context.** Embedding is slow (1–2 chunks/s), so index lazily and in the background |
| 3 | Coding + separate reasoning model | 4B + 9B ≈ 11 GB | ❌ not concurrently | **Swap, don't stack.** Use the *same* hybrid-thinking model with thinking on/off, or unload/reload (≈ 5–15 s) |
| 4 | Multiple agents simultaneously | n × context on one model | ⚠️ | **Agents run sequentially on one model.** Parallel decoding on 4 CPU cores gives no throughput gain |
| 5 | Vision model | Qwen3.5-4B is natively multimodal (+ ~0.6 GB vision projector) | ✅ | **Supported with the same default model**; image encoding adds several seconds per image |
| 6 | Speech models | whisper small (~0.5 GB) + Kokoro (~0.3 GB) | ✅ | **Supported.** Voice chat turn latency ~3–8 s (ESTIMATE) |
| 7 | Complete local workspace (chat + coding + embeddings + vision + speech + DB + UI) | ~7–9 GB if loaded at once | ⚠️ | **Works only with on-demand loading**: one LLM resident, embedding/speech loaded when used, idle unload after N minutes |

## 3. Hardware configurations

### Configuration 1 — Current laptop (Latitude 5420, 16 GB, Iris Xe)

**What runs well**
- Chat, Q&A, summarization, writing: **Qwen3.5-4B** (thinking off) at ~8–12 tok/s.
- Short reasoning tasks: Qwen3.5-4B with thinking on (slower: thinking tokens add 10–60 s).
- Coding help on a file or two: explanation, small edits, test generation, commit messages.
- Embeddings + semantic search over a repository of a few thousand files (initial index of a medium repo: roughly 10–40 minutes, then incremental).
- Document Q&A (PDF/DOCX/XLSX), OCR, image questions.
- Speech-to-text with whisper small/base; TTS with Kokoro or Piper.

**What runs, but slowly**
- Qwen3.5-9B (best quality that fits): ~4–6 tok/s, and only after closing heavy apps.
- Agent loops with many tool calls: each step re-processes context, so a 10-step coding task may take 5–20 minutes.
- Image generation with Stable Diffusion 1.5-class models on CPU: roughly 1 minute per 512×512 image (ESTIMATE).

**What does not run**
- Any dense model ≥ 14B at usable speed; any 30B+ model at all.
- Two LLMs loaded at once alongside a browser.
- Video generation.
- Real-time inline autocomplete with acceptable latency (needs < 300 ms; prefill alone exceeds that).

**Expected experience:** a private, offline assistant roughly comparable to a 2024-era mid-tier cloud model for everyday chat and document work. Clearly weaker than frontier models for complex multi-file coding and deep reasoning.

### Configuration 2 — Recommended upgrade (assess *after* Phase 1 benchmarks)

Upgrades ranked by **value per cost** for this specific laptop:

| Upgrade | Approx. cost (verify current prices) | Impact | Recommendation |
|---|---|---|---|
| **RAM 16 → 64 GB** (2 × 32 GB DDR4-3200 SO-DIMM; replaces both sticks) | Low–moderate | **Large.** Unlocks mixture-of-experts models with ~3B active parameters (Qwen3.6-35B-A3B, Qwen3-Coder-30B-A3B, gpt-oss-20b). These are far smarter than 4–9B dense models but run at a similar ~10–14 tok/s, because speed depends on *active* parameters. Also allows chat + embedding + speech resident together | **Best upgrade.** 32 GB is the minimum useful step; 64 GB is the sweet spot (the laptop's maximum) |
| Second SSD / larger SSD | Low | Small. 417 GB free is enough for now | Not needed |
| **External GPU over Thunderbolt 4** (enclosure + used RTX 3060 12 GB / RTX 4060 Ti 16 GB class) | Moderate–high | Large for models that fit in VRAM: 30–80 tok/s for 7–14B, fast prefill (makes coding agents practical). Thunderbolt bandwidth slows model loading but not generation | **Only if** after the RAM upgrade coding-agent latency is still the main pain point. Confirm the port supports eGPU first |
| CPU / iGPU | — | Not upgradeable (soldered) | — |

**Expected experience after the 64 GB upgrade (ESTIMATE):** Qwen3.6-35B-A3B or Qwen3-Coder-30B-A3B as the default coding/reasoning model at ~10–14 tok/s. Noticeably better multi-file coding and reasoning. Prefill is still CPU-bound (first token after large contexts still takes tens of seconds), so the context-selection design remains essential.

### Configuration 3 — Ideal local AI workstation (target for later, not a purchase recommendation today)

| Component | Comfortable spec | Why |
|---|---|---|
| GPU | 1 × 24–32 GB VRAM NVIDIA (e.g. RTX 4090 24 GB / RTX 5090 32 GB), or 2 × 24 GB | Runs 30B-class MoE or 27–32B dense coding models fully on GPU at 40–150 tok/s; fast prefill for 64K+ contexts; parallel agents; image and video generation |
| Alternative | Unified-memory system with 96–128 GB (AMD Ryzen AI Max+ 395 "Strix Halo" mini-PC, or Apple Mac Studio M-series) | Fits 70–120B-class MoE models; quieter and lower power; slower prefill than a high-end NVIDIA GPU |
| CPU | 8–16 modern cores | Tokenization, indexing, document parsing, embeddings, parallel tool execution |
| RAM | 64–128 GB | KV caches, CPU offload, vector DB, several services resident |
| Storage | 2–4 TB NVMe Gen4 | Model library (multiple 20–60 GB models), datasets, indexes |
| OS | Linux (Ubuntu LTS) for the server role | vLLM / SGLang support, containerization, CUDA stability |
| Network | Laptop connects to the workstation over LAN/VPN | VisionForge architecture already treats the model runtime as a network service |

**Expected experience:** concurrent agents, near-instant chat, practical inline autocomplete, local image generation in seconds, short local video generation (e.g. Wan-family models) in minutes. Still below frontier cloud models on the hardest tasks, but close enough for most daily work.

## 4. Minimum / recommended / ideal summary

| Resource | Minimum (usable) | Recommended | Ideal |
|---|---|---|---|
| CPU | 4 cores with AVX2 (this laptop qualifies) | 8+ cores | 12–16 cores |
| RAM | 16 GB (this laptop) | **32–64 GB** | 64–128 GB |
| GPU / VRAM | None (CPU inference) | Optional 12–16 GB VRAM eGPU | 24–32 GB VRAM, or 96–128 GB unified memory |
| Storage free | 50 GB | 150 GB | 1 TB+ |
| Default LLM | Qwen3.5-4B Q4 | 30–35B MoE (~3B active) Q4 | 27–35B dense or 30–120B MoE on GPU |

## 5. Phase 1 benchmark protocol (to replace estimates with measurements)

Run before any architecture code depends on performance numbers:

1. Install the **llama.cpp prebuilt Windows binaries** (CPU/AVX-512 build and Vulkan build) into a tools folder. No system-wide installs.
2. Download only **two small models** first: Qwen3.5-4B (Q4_K_M) and Qwen3-Embedding-0.6B (Q8_0). Total download ≈ 3.5 GB.
3. Run `llama-bench` for prompt sizes 512 / 2,048 / 8,192 and generation of 128 tokens, with thread counts 4 and 8, on CPU and on Vulkan.
4. Record load time, peak RAM (Task Manager / `Get-Process`), prefill tok/s, generation tok/s, and thermal throttling over a 5-minute sustained run on AC power.
5. Optionally repeat with Qwen3.5-9B (≈ 6 GB download) to confirm the "tight but feasible" verdict.
6. Store results in `docs/benchmarks/2026-12-laptop-baseline.md` and in the Models screen's benchmark table.

**Decision gate:** if Qwen3.5-4B generation is below 6 tok/s or prefill below 30 tok/s, the default becomes Qwen3.5-2B and the RAM upgrade is prioritized.

**Result (2026-12-18): gate passed.** Generation 10.6 tok/s, prefill 55 tok/s on CPU. Qwen3.5-4B remains the default. Backend choice: CPU for interactive chat; Iris Xe (Vulkan) for prompts ≳ 2.3K tokens and for embeddings. Steps 5 (9B) and the sustained thermal run are still open. Details: [benchmarks/2026-12-laptop-baseline.md](benchmarks/2026-12-laptop-baseline.md).
