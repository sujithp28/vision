# 05 — VisionForge AI: Model Router and Hardware Resource Manager

**Status:** Final draft for owner approval · **Date:** 2026-12-19

The Router decides **which model, backend and parameters** serve a request. The Hardware Resource
Manager (HRM) decides **whether it is safe** to load or run it. The Router never loads a model
itself; it asks the HRM, which owns admission. Both are deterministic code, not LLM calls.

---

## 1. Current state

`packages/ai_core/router.py` exists (migration step M2): it maps a *role* to one provider. This
design extends it; the public method `route(role)` keeps working.

## 2. Router inputs

| Input | Source | Example |
|---|---|---|
| Task category | Orchestrator role profile | chat, coding, reasoning, research-synthesis, embedding, vision, summarization |
| Required capabilities | Request | tools, json_schema, vision, fim, thinking |
| Estimated prompt tokens | ContextManager | 1,850 |
| Requested output tokens | Role profile | 600 |
| Latency class | Request | `interactive` (user waiting), `background` (indexing), `batch` (eval) |
| Privacy class | Project setting | `local_only` or `cloud_allowed` |
| Model capability and quality | Model Registry + stored eval scores | |
| Available RAM, VRAM/shared memory | HRM live snapshot | |
| Current resource usage | HRM: resident models, queue length, active requests | |
| Measured speeds | Registry `measured_benchmarks` for this machine | pp/tg per backend |

## 3. Routing algorithm

```mermaid
flowchart TD
  A["RouteRequest"] --> B["1. Candidates = models with all required capabilities"]
  B --> C["2. Drop models the privacy class forbids (cloud unless consented)"]
  C --> D["3. Drop models whose ctx_max < prompt + output"]
  D --> E["4. Ask HRM: fit verdict per candidate<br/>(resident / loadable / loadable-after-evict / unsafe)"]
  E --> F["5. Drop 'unsafe'"]
  F --> G["6. Score = quality(task) − latency_penalty − swap_penalty"]
  G --> H["7. Pick best; choose backend (CPU vs Vulkan) by predicted time"]
  H --> I["8. HRM.admit() → admitted / queued / refused"]
  I -- refused --> J["Fallback chain"]
  I -- admitted --> K["RouteDecision{model, backend, params, reason}"]
```

**Scoring details**

- `quality(task)`: the model's stored evaluation score for the task's dataset; models without scores get the family prior from the Registry and are flagged.
- `predicted_time = prompt_tokens / pp(backend) + output_tokens / tg(backend) + (load_s if not resident)`, using measured speeds for this machine.
- `latency_penalty`: zero for `background`/`batch`; for `interactive`, grows steeply past 30 s predicted time.
- `swap_penalty`: discourages unloading the resident model for a marginal quality gain (prevents thrash).
- **Backend choice on the laptop:** CPU when `prompt_tokens < 2,300`, Vulkan above (measured break-even). If the resident process is the other backend, the Router only switches when the predicted saving exceeds the ~6 s reload, and prefers to batch long-context work.

Every decision is logged with its reason string, so "why this model?" is answerable in the UI.

## 4. Fallback chain

```mermaid
flowchart LR
  P["Preferred model"] -->|load fails / unsafe / crash| S["Same model, smaller ctx (8K → 4K)"]
  S -->|still unsafe| Q["Smaller model in same family (4B → 2B)"]
  Q -->|unavailable| W["Queue until resources free<br/>(background tasks only)"]
  Q -->|interactive & cloud consented| C["Ask user: send this request to cloud model X?"]
  W --> F["Fail with explanation and suggested action"]
  C --> F
```

Rules: a fallback is **always visible** (badge on the answer: "answered by Qwen3.5-2B because 4B
could not load: 2.1 GB free, 3.8 GB needed"). Cloud is never an automatic fallback.

## 5. Hardware Resource Manager

### 5.1 What it tracks

| Metric | Windows source (P0) | Notes |
|---|---|---|
| Installed RAM | `Win32_ComputerSystem.TotalPhysicalMemory` / `psutil.virtual_memory().total` | |
| Available RAM | `psutil.virtual_memory().available` | Sampled every 2 s |
| CPU usage | `psutil.cpu_percent(percpu=True)` | |
| GPU usage | PDH counters `\GPU Engine(*)\Utilization Percentage` | Spike HW7 confirms reliability |
| Dedicated VRAM | `\GPU Adapter Memory(*)\Dedicated Usage`; DXGI for capacity | 0 on Iris Xe |
| Shared GPU memory | `\GPU Adapter Memory(*)\Shared Usage` | Counted against system RAM |
| Model memory | RSS/private bytes of each `llama-server` PID | |
| Context (KV) cache usage | llama-server `/slots` and `/metrics` (n_ctx, tokens used) | Enabled with `--metrics --slots` |
| Active inference requests | VisionForge request queue + `/slots` | |
| Power state | `psutil.sensors_battery()` | Battery costs ~15–20% speed (measured) |

NVIDIA (`nvidia-smi`/NVML) and other vendors are added as optional probes; their absence is normal.

### 5.2 Admission control

```
required   = weights_bytes + kv_bytes_per_token × ctx + runtime_overhead (0.4 GB)
reclaimable = memory of idle models the HRM may unload (embedding server, idle > N s)
headroom   = max(1.5 GB, 10% of installed RAM)

admit if  required ≤ available_ram + reclaimable − headroom
```

- On the laptop this gives: 4B @ 8K ≈ 3.8 GB required; admitted when ≥ 5.3 GB is available (today: 7.7 GB free → admitted).
- Estimates are replaced by **measured** RSS after the first load on this machine; the Registry keeps both, and the larger value wins.
- **One large model at a time** on machines with < 32 GB RAM (policy flag `max_resident_llms = 1`), independent of the arithmetic.
- During inference the HRM watches available RAM; below `headroom / 2` it pauses background jobs (indexing, embeddings) and warns the user. It never kills the user's other applications.

### 5.3 Request scheduling

- One active generation per resident model (`--parallel 1` on the laptop); a priority queue: interactive > agent step > background.
- Background jobs (embedding, indexing, evaluation) run only when the chat model is idle for ≥ 10 s and yield within one batch when an interactive request arrives.
- Cancellation propagates to llama-server by closing the HTTP stream.

### 5.4 Sequence: load with admission

```mermaid
sequenceDiagram
  participant R as Router
  participant H as HRM
  participant RT as Runtime Manager
  participant LS as llama-server
  R->>H: admit(qwen3.5-4b, backend=cpu, ctx=8192)
  H->>H: snapshot RAM, residents, queue
  alt safe
    H->>RT: ensure_loaded(model, backend, ctx)
    RT->>LS: spawn process (args from Registry)
    LS-->>RT: /health ok (≈5.4 s)
    RT-->>H: pid, measured RSS
    H-->>R: admitted
  else unsafe but reclaimable
    H->>RT: unload idle embedding server
    H-->>R: admitted after eviction
  else unsafe
    H-->>R: refused(reason, needed, available, fallback hint)
  end
```

## 6. Module responsibilities and dependencies

| Module | Depends on | Exposes |
|---|---|---|
| `resources.inventory` | psutil, PDH (Windows), optional NVML | `HardwareProfile` (static) |
| `resources.monitor` | inventory, Runtime Manager PIDs, llama-server `/metrics` | `ResourceSnapshot` (every 2 s), SSE `resource` events |
| `resources.admission` | monitor, Model Registry | `admit()`, `release()` |
| `resources.scheduler` | admission | `submit(request, priority)`, cancellation |
| `router` | Registry, admission, eval scores | `route(RouteRequest) → RouteDecision` |
| `runtime.manager` | Registry, OS processes | `ensure_loaded()`, `unload()`, health, restart |

## 7. Tests

- Router unit tests with a fake HRM snapshot (fits / tight / unsafe) and fake measured speeds; asserts backend choice at 2,000 vs 3,000 tokens.
- Admission tests: refusal when required > available − headroom; eviction of an idle embedding server; `max_resident_llms` respected.
- Fallback tests: crash of the runtime mid-request → visible fallback, no silent cloud call.
- An integration benchmark verifies that measured RSS replaces the estimate.
