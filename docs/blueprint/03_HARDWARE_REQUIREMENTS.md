# 03 — VisionForge AI: Hardware Requirements

**Status:** Final draft for owner approval · **Date:** 2026-12-19

> **Evidence labels**
> - **MEASURED-TODAY**: read on the laptop on 2026-12-19 for this blueprint (Windows CIM queries).
> - **MEASURED-BASELINE**: from `docs/benchmarks/2026-12-laptop-baseline.md` (llama.cpp b13465, 2026-12-18).
> - **VENDOR**: Dell / Intel published specification.
> - **ESTIMATE**: calculated, not yet measured. Each estimate names the benchmark that will replace it.

---

## 1. Hardware inventory — owner's laptop

| Item | Value | Evidence |
|---|---|---|
| Machine | Dell Latitude 5420 | MEASURED-TODAY |
| CPU | Intel Core i7-1185G7 (Tiger Lake), 4 cores / 8 threads, L2 5 MB, L3 12 MB | MEASURED-TODAY |
| Instruction sets | AVX2, AVX-512, AVX-512 VNNI | VENDOR (llama.cpp CPU build runs; flag dump still to record) |
| RAM | 16 GB DDR4-3200, 2 × 8 GB SK hynix, dual channel, **both slots used** | MEASURED-TODAY |
| RAM visible / free | 15.39 GB visible; **7.7 GB free** at inspection (desktop apps open) | MEASURED-TODAY |
| Max RAM | 64 GB (2 × 32 GB) | VENDOR |
| GPU | Intel Iris Xe Graphics (integrated), driver 32.0.101.7088 | MEASURED-TODAY |
| Dedicated VRAM | **None** (WMI `AdapterRAM` reports 2 GB, which is a reserved aperture, not dedicated memory) | MEASURED-TODAY |
| Shared GPU memory | Vulkan reports 7,880 MiB (7,230 MiB free), taken from system RAM | MEASURED-BASELINE |
| NVIDIA / CUDA | Not present | MEASURED-TODAY |
| Storage | WD PC SN530 NVMe 512 GB; **414 GB free** on C: | MEASURED-TODAY |
| OS | Windows 11 Enterprise 10.0.26200 | MEASURED-TODAY |
| Software | Python 3.12.10, Git 2.56.1, WSL present, VS Code; no Node, Docker, Ollama, CMake | MEASURED-TODAY |
| Runtime installed | llama.cpp b13465 CPU + Vulkan builds in `C:\Users\Sujith\VisionForge\runtime` | MEASURED-TODAY (folder present) |
| Models on disk | Qwen3.5-4B Q4_K_M, Qwen3-Embedding-0.6B Q8_0 (3.2 GB total) | MEASURED-TODAY |

### 1.1 What the hardware means

1. **Generation is memory-bandwidth-bound.** Tokens/s ≈ effective bandwidth (≈ 35 GB/s) ÷ active weights. The iGPU shares the same DDR4 and generates *slower* than the CPU (6.1 vs 10.6 tok/s, MEASURED-BASELINE).
2. **Prefill is the hidden cost.** CPU reads prompts at 55–58 tok/s; Iris Xe at 109–123 tok/s. An 8,000-token coding context takes ~2–3 minutes before the first answer token. Context selection is therefore an architectural requirement, not an optimization.
3. **RAM is the hard ceiling.** Desktop apps use 6–8 GB. VisionForge's safe model budget is about **6 GB** with apps open, ~9 GB with the browser and Claude desktop closed.
4. **Storage is not a constraint.**

## 2. Inference benchmarks (MEASURED-BASELINE)

| Workload | CPU (8 threads, AC) | Iris Xe Vulkan (full offload, AC) |
|---|---|---|
| Qwen3.5-4B prefill, 512-token prompt | 58.3 tok/s | 123.5 tok/s |
| Qwen3.5-4B prefill, 2,048-token prompt | 55.5 tok/s | 109.3 tok/s |
| Qwen3.5-4B generation (128 tokens) | **10.65 tok/s** | 6.07 tok/s |
| On battery (4 threads) | generation 8.7 tok/s | not measured |
| Cold load to healthy | 5.4 s | ~6 s |
| Server RAM, ctx 16K | 4,753 MB (peak 4,815 MB) | — |
| First token, short prompt | ≈ 0.8 s | — |
| Embedding 0.6B Q8, 200-token chunks | 1.0 chunk/s (210 tok/s), 1.0 GB RAM | 2.0 chunks/s (407 tok/s), 1.6 GB RAM |

**Break-even:** prompts above ~2,300 tokens finish sooner on Vulkan; below that, CPU wins. The Router uses this ([05](05_MODEL_ROUTER_DESIGN.md)).

**Not yet measured** (blocking for some decisions): Vulkan prefill at 8K, 5-minute thermal run, Qwen3.5-9B, KV-cache quantization (q8_0), image input latency, smaller embedding models.

## 3. RAM and VRAM estimates

Memory for one model = weights + KV cache (grows with context) + runtime overhead (~0.3–0.5 GB).
VisionForge API + DB + UI ≈ 0.5–1 GB (ESTIMATE; to be measured in P0 benchmark B-MEM).

| Model (GGUF) | Weights | KV @ 8K ctx | Total @ 8K | Evidence |
|---|---|---|---|---|
| Qwen3.5-0.8B Q4 | ~0.6 GB | small | ~1.2 GB | ESTIMATE |
| Qwen3.5-2B Q4 | ~1.5 GB | ~0.4 GB | ~2.3 GB | ESTIMATE |
| **Qwen3.5-4B Q4_K_M** | 2.74 GB file | ~1.0 GB (16K: ~2 GB) | **~3.8 GB** (16K measured 4.75 GB) | 16K MEASURED; 8K ESTIMATE |
| Phi-4-mini Q4 | ~2.4 GB | ~0.7 GB | ~3.5 GB | ESTIMATE |
| Qwen3.5-9B Q4 | ~5.8 GB | ~1.0 GB | ~7.2 GB | ESTIMATE (benchmark B-9B) |
| Qwen2.5-Coder-7B Q4 | ~4.7 GB | ~0.5 GB | ~5.6 GB | ESTIMATE |
| Qwen3-Embedding-0.6B Q8 | 0.64 GB | n/a | 1.0–1.6 GB | MEASURED-BASELINE |
| whisper small / Kokoro-82M | ~0.5 / ~0.3 GB | n/a | < 1 GB | ESTIMATE |
| 20–35B MoE (gpt-oss-20b, Qwen3-Coder-30B-A3B) | 13–21 GB | ~0.8 GB | 14–22 GB | ESTIMATE — **does not fit 16 GB** |

VRAM: on this laptop "VRAM" is shared system RAM. Offloading to Iris Xe does **not** add memory; it moves the same bytes. The Resource Manager therefore counts Vulkan offload against system RAM.

## 4. Model compatibility matrix (this laptop)

| Model | Role | Fits? | Speed | Verdict |
|---|---|---|---|---|
| Qwen3.5-4B Q4_K_M | Chat, coding, reasoning (thinking), vision with mmproj | ✅ | 10.6 tok/s (measured) | **Default** |
| Qwen3.5-2B Q4 | Fast fallback, low-RAM mode, summarization | ✅ | ~15–25 tok/s (est.) | Fallback 1 |
| Phi-4-mini Q4 | Alternative text model | ✅ | ~9–13 (est.) | Evaluation candidate |
| Qwen3.5-9B Q4 | Higher quality on demand | ⚠️ tight; only with heavy apps closed | ~4–6 (est.) | On demand, after B-9B |
| Qwen2.5-Coder-7B Q4 | FIM autocomplete experiments | ⚠️ | ~5–7 (est.) | P3 only |
| Qwen3-Embedding-0.6B Q8 | Document embeddings | ✅ | 1–2 chunks/s | Default embedding (documents) |
| Small code embedding model (30–100M) | Code chunk embeddings | ✅ | to measure | Evaluate in P1 |
| whisper small + Kokoro | STT / TTS | ✅ | ~2–4× real time (est.) | P2 |
| ≥ 14B dense, ≥ 20B MoE | — | ❌ | — | Needs ≥ 32 GB RAM or a GPU |
| Image generation (SD 1.5 class) | — | ⚠️ | ~1 min/image (est.) | P3 |
| Video generation | — | ❌ | — | Workstation only |

## 5. Model storage requirements

| Set | Contents | Disk |
|---|---|---|
| P0 laptop set | Qwen3.5-4B Q4 + Qwen3-Embedding-0.6B Q8 + llama.cpp builds | **≈ 3.5 GB** (3.2 GB already on disk) |
| P1 laptop set | + Qwen3.5-2B + small code embedding + mmproj | ≈ 6 GB |
| P2 laptop set | + 9B on demand + whisper + Kokoro | ≈ 14 GB |
| Recommended config library | + 20–35B MoE models | ≈ 60 GB |
| Workstation library | several 20–60 GB models | 300 GB+ |

Checkpoints and indexes add ~1–5 GB per large repository (ESTIMATE).

## 6. Concurrent execution limits

| Resource | Limit on the 16 GB laptop | Why |
|---|---|---|
| Resident chat/LLM models | **1** | 4B at 8K ≈ 3.8 GB; a second LLM exhausts RAM |
| Embedding model | Loaded on demand, only while the chat model is idle; idle-unload after 5 min | Both resident left 1.2 GB free (measured) |
| Concurrent inference requests | **1 active**, others queued (llama-server `--parallel 1`) | Parallel decoding on 4 cores gives no throughput gain |
| Agents | Sequential steps on the one model | Same reason |
| Sandboxed commands | 1 at a time per workspace; tests may use their own process pool | CPU contention with inference |
| Backend switch (CPU ↔ Vulkan) | Reload ~5–6 s; router batches long-context work | Measured load time |

## 7. Configurations

| | **Minimum** (usable) | **Recommended** | **Ideal workstation** |
|---|---|---|---|
| Example | This laptop as is | This laptop with 32–64 GB RAM, *or* any 8-core machine with 32 GB | Desktop with 24–32 GB VRAM NVIDIA GPU, or 96–128 GB unified memory |
| CPU | 4 cores with AVX2 | 8+ cores | 12–16 cores |
| RAM | 16 GB | 32–64 GB | 64–128 GB |
| GPU | none (iGPU used for prefill/embeddings) | optional | 24–32 GB VRAM |
| Free disk | 20 GB | 100 GB | 1 TB+ |
| Default LLM | 4B Q4 | 20–35B MoE with ~3B active (ESTIMATE ~10–14 tok/s) | 27–35B dense or larger MoE on GPU |
| Features | P0–P2 except voice latency limits | + faster agents, larger contexts | + P3 (parallel, autocomplete, image/video generation) |

### 7.1 Upgrade recommendation: none yet

The original document called the 64 GB RAM upgrade "the best upgrade". This blueprint **does not
recommend buying anything yet**, because there is no evidence that model quality is the blocker.
Decision rule:

1. Run the P0 evaluation datasets ([14](14_TESTING_AND_EVALUATION.md)) with Qwen3.5-4B and with Qwen3.5-9B (closing heavy apps).
2. **If** 9B scores materially better on `code-small-40` (≥ 10 points) **and** the owner hits the RAM ceiling in daily use for 4 weeks, a RAM upgrade becomes the evidence-backed next step (it is the cheapest; the CPU and iGPU are soldered).
3. An eGPU or workstation is considered only if, after that, prefill latency on coding tasks remains the main complaint.
4. First confirm the laptop is personally owned (Windows 11 Enterprise).

## 8. Unresolved hardware dependencies

| ID | Dependency | Blocks | Resolution |
|---|---|---|---|
| HW1 | Device ownership / IT policy | Any further download or upgrade | Owner confirms |
| HW2 | Thermal throttling under sustained load | Agent and indexing time estimates | 5-minute sustained benchmark |
| HW3 | Vulkan prefill at 8K | Router break-even for long contexts | Benchmark B-PP8K |
| HW4 | KV-cache q8_0 quality and RAM | Default context 8K vs 16K | Benchmark B-KVQ |
| HW5 | 9B speed and RAM | "On demand" model choice | Benchmark B-9B |
| HW6 | Small embedding model throughput | Repository indexing time | Benchmark B-EMB |
| HW7 | Reliable GPU counters on Windows (PDH "GPU Engine" / "GPU Adapter Memory") | Resource monitor accuracy | Spike in P0 |
