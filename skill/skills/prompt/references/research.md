# Prompt Domain: Research Campaigns & Benchmarks

Use when drafting or tightening prompts for bounded investigations, multi-track research campaigns, or controlled empirical benchmarks. For executing research itself, use [../../research/SKILL.md](../../research/SKILL.md). For independent cold-review briefs, use [coding-and-delegation.md](coding-and-delegation.md#3-cold-review-brief-template) and [../../../harnesses/cold_context_workflows.md](../../../harnesses/cold_context_workflows.md).

## 1. Pick the Lightest Archetype

| Archetype | Use When | Required Fields |
|---|---|---|
| **Bounded Investigation** | Single-agent lookup, survey, or technical decision note | Decision question, prior-work pointers, exclusions, competing explanation, stop cap, output format |
| **Multi-Track Campaign** | Parallel topic tracks feeding a synthesis | Decision, non-presupposition, prior-work delta, disjoint `owned_paths`, firewalls, kill criteria |
| **Empirical Benchmark** | Comparing tools, skills, prompts, or architectures | Frozen `BENCHMARK-SPEC.md` (commit SHA), `Null` vs `Lean` vs `Comparator` arms, blinded cross-family scoring, Phase 2 kill gate |

## 2. In-Repo Delta Template (Default Inside a Research Repo)

Rely on resident `AGENTS.md` and [../../research/SKILL.md](../../research/SKILL.md); never duplicate epistemic tags, provenance rules, sanitization, or standard `G2` boilerplate. Delete any bracketed line that does not apply:

```markdown
## Decision & Non-Presupposition
Answer: <single concrete decision question>
Non-presupposition: Do not presuppose <favored option>. Default to Null (<status quo>) or Lean (<smallest viable change>) unless evidence clears the kill criteria below.

## Prior-Work Delta & Campaign Boundaries
- Output root: <topics/<slug>/>
- Read-only inputs (build on without duplicating): <topics/<prior-1>/, topics/<prior-2>/>
- Campaign-specific exclusions: <e.g., do not modify site/, stage proposals only, no global installs>

## [Tracks / Benchmark Arms & Firewalls]
- Disjoint tracks: <Track A -> path>, <Track B -> path>, ...
- [Firewall: Rubric/criteria tracks must not inspect candidate implementations before freezing the rubric.]
- [Benchmark: Freeze `BENCHMARK-SPEC.md` (commit SHA) before runs; compare `Null` vs `Lean` vs `Comparator` with blinded cross-family scoring.]

## Kill Criteria & Stricter Gates
- Kill/stop gate: <threshold + cap; Path A (withhold/keep incumbent) vs Path B (build/escalate)>
- [Extra gate: e.g., positive + plausible-wrong negative controls for new checkers; multimodal panel]
```

## 3. Standalone Addendum (Append Only When No Research `AGENTS.md` Applies)

```markdown
## Evidence & Disconfirmation Rules
- Prioritize external primary sources (papers, specs, source code, official docs); inspect CLIs, schemas, and transitive runtime licenses directly.
- Cite inline while drafting; record source access as `full | snippet | unavailable` (decision-blocking claims require `full` or a blocking `[OPEN]` gap; never call a snippet verified).
- Tag major claims: `[EMPIRICAL]`, `[SYNTHETIC-MODEL]` (overrides `[EMPIRICAL]` for local runs), `[THEORETICAL]`, `[VENDOR]`, `[INFERENCE]`, `[OPEN]`.
- Treat missing or truncated coverage as `unknown` (`[OPEN]`), never `known_absent`. Preserve conflicting credible sources under `[OPEN]` with locators for both sides.
- State the strongest competing explanation + a falsifying discriminator; reject ceremonial ACH matrices and unanchored 0–10 scales. Separate attempt failures (timeouts, blocked access) from disproof.

## Output Format
1. Direct answer (3–5 sentences, tagged).
2. Evidence table: Claim | Tag | Primary locator | Access | Limit/assumption.
3. Competing explanation & discriminator (if decision brief).
4. Blocking `[OPEN]` gaps and smallest next check.
```

## 4. Domain Pre-Emission Check

- One clear decision question paired with an explicit `Null` or `Lean` counterweight.
- Disjoint output paths, explicit campaign exclusions, and a concrete kill/stop criterion.
- Zero duplicated repo policy in `In-Repo` mode; full §3 addendum attached in `Standalone` mode.
