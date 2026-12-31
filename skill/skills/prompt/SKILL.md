---
name: prompt
description: >-
  Draft, tighten, or audit prompts across everyday tasks, bounded research, coding and delegation
  packets, cold-review briefs, persistent system/skill instructions, structured extraction/evals,
  and trade-off decisions. Do not use to execute the underlying research (use skills/research/SKILL.md)
  or for reader-facing prose/voice styling (use lexis).
---

# Prompt Engineering Router

Emit the smallest prompt that binds what the target environment does not already supply.
Use this file directly for everyday ad-hoc prompts; load **at most one** domain reference below when a specialized contract applies. Never bulk-load all references.

## 1. Choose Mode by Target Environment

| Target Environment | Mode | What to Include |
|---|---|---|
| **In-Repo** (target repo already supplies `AGENTS.md` / skills / schemas) | **Delta-only** | Task-specific objective, inputs/pointers, exclusions, invariants, and done condition. Omit resident policy. |
| **Standalone** (external chat, deep-research tool, or bare API call) | **Self-contained** | Delta fields **plus** the minimum domain contract and output shape the environment lacks. |

## 2. Progressive Domain Router (Load At Most One)

| Target Prompt Archetype | Read Only | Forbidden Cross-Domain Bleed |
|---|---|---|
| Everyday / ad-hoc single-turn prompt | *Stay here (§4–§5)* | No campaign firewalls, Legion fields, or schema boilerplate |
| Research investigation, multi-track campaign, or benchmark | [references/research.md](references/research.md) | No coding diff rules or style/voice guides |
| Coding task, isolated worker packet, or cold-review brief | [references/coding-and-delegation.md](references/coding-and-delegation.md) | No research epistemic tags or Phase 0 architecture debates |
| Persistent `AGENTS.md`, global bootstrap, or `SKILL.md` router | [references/system-and-skills.md](references/system-and-skills.md) | No one-shot task skeletons or ad-hoc output formats |
| Structured extraction, rubric, or LLM-as-a-judge prompt | [references/extraction-and-eval.md](references/extraction-and-eval.md) | No unanchored Likert scales or conversational history |
| Non-research trade-off, strategy, or operator decision | [references/decision-analysis.md](references/decision-analysis.md) | No multi-track research machinery or unanchored 0–10 matrices |

## 3. Peer-Skill Handoffs (Do Not Duplicate)

- **Reader-facing writing, voice, or audience adaptation:** route to `lexis`.
- **Charts, slides, diagrams, or interactive UI:** route to [../infovis-peer/SKILL.md](../infovis-peer/SKILL.md) or [../../blueprints/web_interface_gates.md](../../blueprints/web_interface_gates.md).
- **Phase 0 software architecture, ADRs, or contested refactors:** route to `praxis`.

## 4. Universal Thin-Prompting Hygiene

1. **No duplication:** Never restate rules already enforced by resident `AGENTS.md`, skills, or tool schemas.
2. **No prompting folklore:** Drop expert personas, politeness/urgency framing, generic "think step by step" CoT scaffolds (generation-inverted on reasoning models), and "be rigorous / double-check" filler.
3. **No rival signals:** Remove competing directives (e.g., "be exhaustive" vs. "be concise") unless precedence is explicit.
4. **Outcomes + near-miss exclusions + minimal rationale:** Pair desired behavior with explicit exclusions where omission would expand scope. Add at most **one** causal sentence per rule, and only when it changes edge-case handling.
5. **Externalize checkable invariants:** If a rule has observable inputs and a deterministic check (schema, lint, test, budget cap), move it to tooling instead of prompt prose.
6. **Observable stop condition:** Name what "done" looks like, what to return, and what to do when blocked or uncertain.

## 5. Normal Ad-Hoc Prompt Skeleton

Use directly when no domain module applies; delete any bracketed line that does not earn its tokens:

```markdown
Goal: <single concrete outcome>
Context / Inputs: <minimal facts or file pointers; omit resident policy>
Constraints & Exclusions: <hard bounds + explicit out-of-scope near misses>
[Assumptions / Uncertainty: If key inputs are missing, state them and stop rather than guessing.]
Output: <exact shape, length ceiling, and done condition>
```

## 6. Pre-Emission Check

- Matched mode (`In-Repo` delta vs. `Standalone` self-contained) and loaded at most one domain reference.
- Zero duplicated resident policy, personas, tone filler, generic CoT, or rival directives.
- Clear goal, explicit exclusions, and an observable done/stop condition.
