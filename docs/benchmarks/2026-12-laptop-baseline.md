# Benchmark — Laptop baseline (Phase 1)

**Date:** 2026-12-18, 23:00–23:40 local · **Status:** MEASURED
**Related:** [Hardware requirements](../VISIONFORGE_HARDWARE_REQUIREMENTS.md) · [Model strategy](../VISIONFORGE_LOCAL_MODEL_STRATEGY.md)

## 1. Environment

| Item | Value |
|---|---|
| Machine | Dell Latitude 5420, Intel Core i7-1185G7 (4C/8T), 16 GB DDR4-3200 dual channel, Intel Iris Xe (driver 32.0.101.7088) |
| OS | Windows 11 Enterprise build 26200, power plan "Balanced" |
| Power | First CPU run on **battery (55%)**; all other runs on **AC**, as noted per table |
| Background load | Claude desktop app, Chrome, Defender running (≈ 6.4 GB RAM free before tests) |
| Runtime | llama.cpp build **b13465** (commit 42d85ab2d, `1.2.0-dev`), official prebuilt `win-cpu-x64` and `win-vulkan-x64` packages, SHA-256 verified against the GitHub release digests |
| Vulkan device | `Vulkan0: Intel(R) Iris(R) Xe Graphics (7880 MiB, 7230 MiB free)` (shared system memory) |
| Chat model | `unsloth/Qwen3.5-4B-GGUF` @ `e87f176` → `Qwen3.5-4B-Q4_K_M.gguf`, 2,740,937,888 bytes, SHA-256 `00fe7986…a4` ✔ (llama.cpp reports 2.54 GiB, 4.21 B params) |
| Embedding model | `Qwen/Qwen3-Embedding-0.6B-GGUF` @ `370f27d` → `Qwen3-Embedding-0.6B-Q8_0.gguf`, 639,150,592 bytes, SHA-256 `06507c7b…39` ✔, dimension 1024 |
| Files | runtime `C:\Users\Sujith\VisionForge\runtime\llama.cpp\b13465\{cpu,vulkan}`, models `C:\Users\Sujith\VisionForge\models`, raw output `C:\Users\Sujith\VisionForge\bench` |
| Prerequisite found | Microsoft Visual C++ Redistributable 2015+ (x64) was **missing**; llama.cpp binaries fail with `0xC0000135` without it. Installed 14.52.37029.0 via winget |

`pp` = prompt processing (reading input), `tg` = token generation (writing output). Values are tokens/second, mean ± std of 2 repetitions (`llama-bench -r 2`), unless noted.

## 2. Chat model — Qwen3.5-4B Q4_K_M

### 2.1 CPU backend

| Power | Threads | pp512 | pp2048 | pp8192 | tg128 |
|---|---|---|---|---|---|
| Battery | 4 | 49.01 ± 0.23 | 45.45 ± 0.09 | 47.35 (1 rep) | 8.66 ± 1.30 |
| Battery→AC (switched during run) | 8 | 50.99 ± 8.11 | 52.53 ± 4.79 | — | 11.12 ± 0.09 |
| **AC** | 4 | 56.88 ± 0.84 | 54.11 ± 0.23 | — | 10.60 ± 0.10 |
| **AC** | 6 | 55.13 ± 2.06 | 49.04 ± 1.57 | — | 10.75 ± 0.07 |
| **AC** | 8 | **58.27 ± 0.85** | **55.52 ± 1.62** | — | **10.65 ± 0.10** |

### 2.2 Vulkan backend (Iris Xe), AC

| Mode | Threads | pp512 | pp2048 | tg128 |
|---|---|---|---|---|
| Full offload (`-ngl 99`) | 8 | **123.46 ± 1.40** | **109.32 ± 5.55** | 6.07 ± 0.27 |
| Weights on CPU, iGPU for large batches (`-ngl 0`) | 4 | 85.57 ± 7.30 | 93.03 ± 1.10 | 7.40 ± 0.11 |
| Weights on CPU, iGPU for large batches (`-ngl 0`) | 8 | 99.85 ± 1.48 | 94.85 ± 0.11 | 7.28 ± 1.29 |

### 2.3 Real server request (`llama-server`, CPU, 8 threads, ctx 16,384, `--jinja`, thinking off), AC

| Metric | Value |
|---|---|
| Cold load to `/health` = ok | **5.4 s** |
| Process RAM after load (ctx 16K) | **4,753 MB** |
| Process RAM after request (peak) | 4,815 MB |
| Request: 27-token prompt, 79-token answer | total 8.6 s; prompt 33.7 tok/s (small batch); generation **10.08 tok/s** |
| Time to first token (short prompt) | ≈ 0.8 s |
| Answer quality (spot check) | Correct, well-formed 3-bullet explanation of Python virtual environments |

## 3. Embedding model — Qwen3-Embedding-0.6B Q8_0 (`llama-server --embedding --pooling last`), AC

Workload: 32 code-like chunks, ≈ 205 tokens each (6,551 tokens total), one request.

| Backend | Load | Time | Throughput | RAM |
|---|---|---|---|---|
| CPU, 8 threads, `-c 8192 -b 8192` | 1.9 s | (not recorded: script formatting error) | — | 1,489 MB |
| CPU, 8 threads, `-c 4096 -b 2048` | — | 31.2 s | **1.0 chunk/s · 210 tok/s** | 1,033 MB |
| Vulkan full offload, `-c 4096 -b 2048` | 6.1 s | 16.1 s | **2.0 chunks/s · 407 tok/s** | 1,602 MB |

With the chat server (ctx 16K) **and** the embedding server loaded, plus the normal desktop apps, system free RAM fell to **1.17 GB**.

## 4. What this means: estimates vs measurements

| Design-doc estimate | Measured | Verdict |
|---|---|---|
| Qwen3.5-4B generation 8–12 tok/s | **10.6 tok/s CPU (AC)**, 8.7 on battery | ✅ confirmed |
| Prefill "tens of tok/s" on CPU | **55–58 tok/s CPU**, flat up to 8K tokens; **109–123 tok/s on Iris Xe** | ✅ confirmed; iGPU doubles it |
| iGPU would not help generation | **Correct:** generation is *slower* on Iris Xe (6.1 vs 10.6) | ✅ confirmed |
| `--threads` = physical cores (4) | 4, 6 and 8 threads within noise for generation; 8 slightly best for prefill | ➖ use 8 by default, configurable |
| Chat + embedding RAM ≈ 4–5 GB | **≈ 5.8 GB** (4.75 GB chat at 16K ctx + ~1.0 GB embedding) | ⚠️ higher than estimated |
| Embedding 50–150 chunks/s | **1–2 chunks/s** (200-token chunks) | ❌ **estimate was wrong by ~50×** |
| First token ≤ 3 s for short prompts | ≈ 0.8 s | ✅ requirement A3 met |

### 4.1 Expected end-to-end latency (300-token answer, calculated from the measured rates)

| Prompt size | CPU (AC) | Iris Xe full offload | Faster |
|---|---|---|---|
| 500 tokens (chat) | 9 s + 28 s ≈ **37 s** | 4 s + 49 s ≈ 53 s | CPU |
| 2,000 tokens (doc Q&A, small code context) | 36 s + 28 s ≈ **64 s** | 18 s + 49 s ≈ 67 s | tie |
| 8,000 tokens (coding / research context) | 170 s + 28 s ≈ 198 s | ~75 s + 49 s ≈ **124 s** (pp8192 on Vulkan not measured; pp2048 rate used) | Iris Xe |

Break-even is roughly a **2,300-token prompt**. Below it, CPU wins because it writes faster; above it, Iris Xe wins because it reads faster.

## 5. Decisions (Phase 1 gate)

1. **Gate passed:** Qwen3.5-4B Q4_K_M generation 10.6 tok/s ≥ 6 and prefill 55 tok/s ≥ 30. **Qwen3.5-4B stays the default model.** The fallback to Qwen3.5-2B is not needed.
2. **Backend per workload:**
   - **Interactive chat:** CPU build (faster answers for short prompts).
   - **Long-context jobs** (coding agent, research synthesis, large documents, ≳ 2.3K-token prompts): Vulkan full offload.
   - **Embeddings/indexing:** Vulkan (2× faster).
   The RuntimeManager must support selecting the backend per role. Only one chat model stays resident; switching backend means a ~5–6 s reload, so the router should batch long-context work.
3. **Default context 8K, not 16K**, on this laptop to save RAM (the 16K KV cache pushed the server to 4.75 GB). Evaluate `--cache-type-k q8_0 --cache-type-v q8_0` before raising it.
4. **Embedding is the new bottleneck.** Repository indexing must:
   - index symbols, file outlines and BM25 first (instant), and embed lazily, prioritizing the files the user touches;
   - run embedding in the background only when the chat model is idle, on the Vulkan backend;
   - evaluate a **smaller embedding model** (e.g. a ~30–100M-parameter model) for code chunks, keeping Qwen3-Embedding-0.6B for documents. At 2 chunks/s, a repository with 10,000 chunks needs ~1.4 hours.
5. **Run on AC power.** Battery costs ~15–20% throughput. The UI should show a hint when on battery.
6. **Windows prerequisite:** the installer must check for, or bundle, the Visual C++ Redistributable.

## 6. Not yet measured (follow-ups)

- Vulkan `pp8192` and sustained 5-minute thermal run.
- Qwen3.5-9B (≈ 6 GB download) to confirm the "tight but feasible" verdict.
- Image input (mmproj) latency.
- KV-cache quantization effect on RAM and quality.
- Smaller embedding model candidates.
