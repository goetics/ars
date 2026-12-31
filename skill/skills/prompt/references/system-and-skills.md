# Prompt Domain: Persistent System Prompts, `AGENTS.md` & Skill Routers

Use when authoring or tightening persistent instructions (`AGENTS.md`, global bootstraps, `SKILL.md` routers, or skill trigger descriptions). Persistent prompts run on **every turn** and compound token, interference, refusal, and maintenance costs—treat them differently from one-shot task prompts.

## 1. Core Invariants for Persistent Instructions

1. **O(1) Resident Authority, Knowledge Behind Pointers:** Keep only five things resident before the first consequential action: authority, applicable scope, conflict precedence, discovery path (router), and completion/verification duties. Move procedures and examples into on-demand modules.
2. **Solve the Bootstrap Paradox:** A worker cannot query an unnamed rule. Put visible task-language cues in the resident router linking user intent to the governing skill, and back mandatory effects with deterministic runtime/CI guards rather than prose alone.
3. **Instruction vs. Knowledge Separation:** Write an *instruction* only when an authorized owner requires specific behavior under a condition; store *knowledge* behind pointers for facts the agent reads to choose. Add at most one causal sentence, and only when it changes nearby edge-case handling.
4. **Prevent Refusal Amplification & Interference:** Avoid generic safety/caution boilerplate (empirically amplifies unfaithful refusals) and audit every new rule against existing rules for impossible or rival pairs.
5. **Separate Mandatory Controls from Model Workarounds:** Mandatory obligations (privacy, authorization, independent review) retire only by owner approval or verified equivalent coverage; model-specific workarounds carry an explicit revalidation/retirement trigger.
6. **Externalize Before Adding Prose:** If a rule has observable inputs and a reliable failure signal, enforce it in a linter, schema, hook, or test instead of adding permanent tokens.

## 2. Writing High-Signal `SKILL.md` Descriptions

Trigger descriptions govern whether a skill activates on the right tasks without hijacking near misses:

- **Pair outcomes with near-miss exclusions:** State concrete user tasks/artifacts that *should* trigger the skill, followed immediately by explicit `Do not use for ...` exclusions for adjacent tasks.
- **Use task vocabulary, not internal jargon:** Name the artifacts and verbs the user actually says (e.g., "draft a cold-review brief", "audit a chart") rather than internal codenames alone.
- **Verify host exposure:** Some harnesses default to names/locations or truncate long catalogs; keep descriptions compact (`<= 45` words) with the primary trigger in the first clause.

## 3. Router & Bootstrap Skeleton

```markdown
---
name: <short-lowercase-slug>
description: >-
  <Primary verb + concrete outcomes/artifacts>. Use when <trigger conditions>;
  do not use for <near-miss exclusions> (use <other-skill>).
---

# <Skill> Task Router

Load **only** the 1–2 files matching the active task. Do not bulk-load this skill.

| Active Task | Read Only | Forbidden Bleed / Exclusion |
|---|---|---|
| <Task A> | `<references/a.md>` | <What must not leak here> |
| <Task B> | `<references/b.md>` | <What must not leak here> |

## Non-Negotiable Baseline Rules
1. **<Rule name>:** <Observable condition -> required action>. <Optional 1-sentence edge-case rationale>.
```

## 4. Instruction-Debt Gate (Before Adding Any Persistent Rule)

Before adding a clause to a global or repo `AGENTS.md`, verify all four:
- **Owner & Trigger:** Who owns this rule, and what concrete recurring failure did it prevent?
- **No Existing Substitute:** Does a linter, schema, or linked skill already cover it?
- **Non-Interference:** Does it conflict with or weaken any existing rule or permission ceiling?
- **Retirement Condition:** Under what condition (tooling replacement, model upgrade, deprecation) should it be removed?

## 5. Domain Pre-Emission Check

- Resident text stays O(1) with procedures behind progressive-disclosure pointers.
- Trigger description pairs concrete outcomes with explicit near-miss exclusions.
- Zero safety boilerplate, zero rival directives, and every persistent rule passes the §4 debt gate.
