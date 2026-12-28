---
name: ars
description: >-
  Select models, design harnesses or ETL, plan research, evaluate judges, run cold audits, set up
  repositories or design project assets. Before assigning dependent changes, migrations or independent
  tests and review, consult section 7 for Legion. Skip routine fixes. Use Praxis only on explicit eligible requests.
---

# Ars Task Router

Read 1–2 files for **optional guidance** only. Avoid bulk loading.
Independently verify complete mandatory coverage per effect and revision, including any enforcing guard.
Required reads are uncapped. Hold the effect on missing, unknown or truncated coverage. A lookup alone is insufficient.

## 1. Model Selection & Provider Routing (Mandatory Before Emitting Any Model Slug)

| Current Agent Task | Read Only |
|---|---|
| Resolve the role, effort, fallback or provider guard | [models/roles.toml](models/roles.toml) |
| Check every selected slug against the banlist before use | [models/banlist.toml](models/banlist.toml) |

Before effects, independently verify the complete mandatory set per effect/revision — including roles AND banlist AND Legion gates — and block unknown, overflow, or missing entries; a routing-table lookup alone is insufficient.

## 2. System & Harness Blueprints

| Current Agent Task | Read Only |
|---|---|
| Build a diagnostic/investigative agent harness, bounded evidence store, or redaction gate | [blueprints/bounded_diagnostic_harness.md](blueprints/bounded_diagnostic_harness.md) |
| Design Git-diffable domain knowledge packs, deterministic check pipelines, or citation digests | [blueprints/knowledge_pack_spec.md](blueprints/knowledge_pack_spec.md) |
| Build an audio/utterance -> atomic observation -> clustering -> graph pipeline or job queue | [blueprints/observation_association_etl.md](blueprints/observation_association_etl.md) |
| Combine causal deterministic math/geometry with rendered PNG/JSON state and an event-triggered LLM judge | [blueprints/deterministic_plus_llm.md](blueprints/deterministic_plus_llm.md) |
| Choose graph storage, constraint DAGs, code or passage retrieval, or agent control | [blueprints/graphs_and_constraint_dags.md](blueprints/graphs_and_constraint_dags.md) |

## 3. Prompting, Extraction & Evaluation Mechanics

| Current Agent Task | Read Only |
|---|---|
| Enforce Pydantic/JSON schemas across providers, prevent reasoning truncation, or bound retries/spend | [patterns/structured_extraction.md](patterns/structured_extraction.md) |
| Design evals, rubrics, calibrated atomic Noul / SSR-anchor scoring, or pre-registered blind sheets | [patterns/rating_and_eval_design.md](patterns/rating_and_eval_design.md) |
| Implement Advocate-vs-Critic judges, cross-family statement editors, override checks, or decision ledgers | [patterns/adversarial_judges.md](patterns/adversarial_judges.md) |

## 4. Coding Harness & Execution Workflows

| Current Agent Task | Read Only |
|---|---|
| Protect prefix KV-caches across effort switches, Orchestrator handoffs, TTL windows, and org lint rules | [harnesses/cache_and_effort.md](harnesses/cache_and_effort.md) |
| Split Builder vs. cold-context Auditor sessions with read-only mounts and zero-secret scan boundaries | [harnesses/cold_context_workflows.md](harnesses/cold_context_workflows.md) |

## 5. Cold-Context Adversarial Audit Checklists

| Current Agent Task | Read Only |
|---|---|
| Audit quantitative backtests, MTF bar-close causality, DST buckets, execution fills, or DSR trial math | [audits/quant_causality_and_dsr.md](audits/quant_causality_and_dsr.md) |
| Audit extraction pipelines, eval splits, `0 == 0` vacuous tests, silent fallbacks, or judge self-preference | [audits/extraction_and_eval_honesty.md](audits/extraction_and_eval_honesty.md) |
| Audit egress boundaries, line-preserving secret scrubbing, read-only sandboxes, or `.gitignore` traps | [audits/bounded_security_and_egress.md](audits/bounded_security_and_egress.md) |

## 6. Repo Initialization, Visual Assets & Research Methodology

| Current Agent Task | Read Only |
|---|---|
| Initialize a new repo across `goetics`, `lowmagic`, or `nathancurry` | [skills/init/SKILL.md](skills/init/SKILL.md) |
| Produce or audit repo visual assets (`assets/` bundle) from any org `BRAND.md` | [skills/assets/SKILL.md](skills/assets/SKILL.md) |
| Run evidence-based LLM research, epistemic tagging, disconfirmation, or cold review | [skills/research/SKILL.md](skills/research/SKILL.md) |

## 7. Autonomous Multi-Agent Development (`legion`)

| Current Agent Task | Read Only |
|---|---|
| Run or design a `legion` campaign, pick assurance tier, or check DoD/mitigations | [legion/workflow.md](legion/workflow.md) |
| Route via `legion` CLI (`quota`/`route`/`lease`), tests, gates, or worktrees | [legion/routing_and_gates.md](legion/routing_and_gates.md) |
| Scaffold `/.state/legion/<cid>/` (`SPEC.md`, `PLAN.md`, `STATE.json`, `legion record`/`report`) | [legion/state_and_templates.md](legion/state_and_templates.md) |
| Load trunk Orchestrator, Architect, ADR escalation, Resume, or Release prompts | [legion/prompts_orchestrator.md](legion/prompts_orchestrator.md) |
| Load isolated Worktree Worker, Blind Test, Cold/Adversarial Review, or Patch prompts | [legion/prompts_workers.md](legion/prompts_workers.md) |

## Non-Negotiable Baseline Rules
1. **Bind to role slots, never raw slugs:** Resolve models via [models/roles.toml](models/roles.toml) and verify zero matches in [models/banlist.toml](models/banlist.toml).
2. **Require OpenRouter parameter enforcement:** Every OpenRouter call sends `provider.data_collection = "deny"`; any call sending `response_format` also sends `provider.require_parameters = true`. See [request boundaries](patterns/structured_extraction.md#request-boundaries).
3. **Never route OCR or JSON judgment to `image_gen_assets`:** `google/gemini-nano-banana-*` is an asset generator (`-3` lacks `structured_outputs`); use `dense_chart_vision`.
4. **All reviews and audits:** Apply [review independence](legion/workflow.md#2-assurance-tiers-scale-process-to-blast-radius), including outside Legion.
5. **Legion:** Follow the [workflow](legion/workflow.md) for tier and review requirements and [routing and gates](legion/routing_and_gates.md) for dispatch and verification. Satisfy both before the relevant effects.
