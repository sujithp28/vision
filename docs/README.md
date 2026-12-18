# VisionForge AI — Design Documents

Status: **Draft for owner approval** (2026-12-18). The architecture and hardware design are
complete. **No implementation has started.**

| # | Document | What it answers |
|---|---|---|
| 1 | [Product requirements](VISIONFORGE_PRODUCT_REQUIREMENTS.md) | What VisionForge is, modules A–G, priorities, offline vs online |
| 2 | [Hardware requirements](VISIONFORGE_HARDWARE_REQUIREMENTS.md) | Measured laptop specs, what runs, upgrade options, benchmark protocol |
| 3 | [Local model strategy](VISIONFORGE_LOCAL_MODEL_STRATEGY.md) | Engines, model families, licenses, recommended model per role |
| 4 | [System architecture](VISIONFORGE_SYSTEM_ARCHITECTURE.md) | Layers, processes, components, flows, Pearl evaluation |
| 5 | [Feature matrix](VISIONFORGE_FEATURE_MATRIX.md) | ChatGPT / Claude / Cursor / Perplexity vs VisionForge |
| 6 | [Database design](VISIONFORGE_DATABASE_DESIGN.md) | Schema, storage choices, deletion semantics |
| 7 | [AI orchestration design](VISIONFORGE_AI_ORCHESTRATION_DESIGN.md) | Router, context, memory, tools, agent loop |
| 8 | [Agent architecture](VISIONFORGE_AGENT_ARCHITECTURE.md) | Role profiles, execution model, approvals |
| 9 | [UI/UX design](VISIONFORGE_UI_UX_DESIGN.md) | Navigation, wireframes, user journeys |
| 10 | [Security design](VISIONFORGE_SECURITY_DESIGN.md) | Threat model, controls, current defects |
| 11 | [Migration plan](VISIONFORGE_MIGRATION_PLAN.md) | Verified repo findings, step-by-step migration |
| 12 | [Implementation roadmap](VISIONFORGE_IMPLEMENTATION_ROADMAP.md) | Phases 1–10 with gates |

Suggested reading order for approval: 1 → 2 → 3 → 4 → 11 → 12. The others are reference.
