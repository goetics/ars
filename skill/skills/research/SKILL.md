---
name: research
description: >-
  Run evidence-based LLM research. Tag claims, cite sources during drafting, test rival
  explanations, and reconcile cold reviews before closing a research campaign.
---

# Research Methodology

Apply evidence rules to every claim. For campaigns, follow Charter → Gate G1 → Gate G2.

## Phase 0 — Charter

- Lock the core question, scope, disjoint track paths, and observable completion criteria in `RESEARCH-CHARTER.md`.
- For comparative or actionable work, predeclare the Null baseline and kill criteria before collecting results.
- Initialize `STATE.json` as the sole live authority for status, phase, and review count.
- Record explicit paths to completed review reports there. Keep mutable status banners out of prose.

## Tag each atomic claim

Split sentences that mix findings, reports, and interpretations. Assign one epistemic tag per claim.

| Tag | Use |
|---|---|
| `[EMPIRICAL]` | Direct observations or independently verified measurements within the stated sample and conditions. |
| `[SYNTHETIC-MODEL]` | Outputs of local synthetic simulations, toy models, or ablations. |
| `[THEORETICAL]` | Deductions from explicit premises, with the argument and limits of applicability. |
| `[VENDOR]` | Marketing blogs, unverified vendor benchmarks, and maintainer anecdotes. |
| `[INFERENCE]` | Researcher interpretations or extrapolations. Identify the supporting claims and assumptions. |
| `[OPEN]` | Unanswered questions, missing evidence, or unresolved conflicts. State what would settle them. |

- Give `[SYNTHETIC-MODEL]` precedence over `[EMPIRICAL]` even when a local run is reproducible.
- State simplifying assumptions. Isolate mechanisms by ablating one factor at a time against a fixed baseline.
- Never generalize synthetic results as proof of production reliability.
- Preserve `[VENDOR]` through synthesis. Repetition and agreement never upgrade it to `[EMPIRICAL]`.
- If independent measurements exist, cite and tag them separately from the original report.

## Track fan-out and inline provenance

- Give each track its own path and the same extraction fields for claim, tag, locator, access, scope, and limitations.
- Cite while drafting with `(Author, Year)` or repo-relative `path:line`. Never draft closed-book and backfill citations.
- Resolve each citation to a precise passage, table, dataset slice, or versioned source location.
- Record source access as plain metadata using `full` | `snippet` | `unavailable`.
- Use `full` for the inspected source in context, `snippet` for partial access, and `unavailable` for inaccessible material.
- Never call a snippet or an unverified page “verified”. Check that the cited evidence supports the exact wording.
- Require a `full` primary locator for each consequential or decision-blocking claim.
- Otherwise mark a blocking `[OPEN]` gap, name the pre-action check, and hold the affected decision until it passes.
- Attribute reports to their authors and preserve their stated certainty. Keep researcher inferences explicit.
- Match wording to the evidence. Give the denominator, observation window, and uncertainty for measured rates.

### Preserve absence and disagreement

Record each queried fact as `observed` | `known_absent` | `unknown`.

- Use `observed` for a positive finding with a locator.
- Use `known_absent` (`[EMPIRICAL]`) only after a complete check of the defined scope with adequate detection coverage.
- Treat missing collection, truncated search output, and uninspected files as `unknown` (`[OPEN]`).
- Preserve credible unresolved conflicts under `[OPEN]` with locators for each position and a resolving check.
- Check source genealogy and shared upstream origin before counting repeated accounts as independent corroboration.
- Separate attempt disposition (timeout, crash, budget stop) from evidence verdict (falsification); a failed run is never disproof.
- Compare versions, populations, and methods. Never settle factual conflicts by agent vote or synthetic consensus.
- When findings change, add explicit supersession notices to affected historical drafts with the replacement locator.

## Inspect dependencies before designing

- Inspect referenced external CLIs, APIs, and schemas directly at the target version.
- Check CLI help, API definitions, and schema constraints. Never infer flags or contracts from prose.
- Trace mandatory transitive runtime backends, including databases, brokers, and graph stores.
- Audit licenses for each required backend and top-level client. Record versions, license text locators, and obligations.

## Apply conditional checks

### Major causal or architectural claims

- State the strongest competing explanation and a concrete discriminator that would falsify the preferred thesis.
- Specify the observation each explanation predicts. Seek evidence that distinguishes those predictions.
- Reject ceremonial full Analysis of Competing Hypotheses (ACH) matrices. Their scoring lacks empirical validation for this use and invites LLM score fabrication.
- Where numeric ranges are warranted, bound estimates with units, assumptions, and a time window.
- Avoid unbounded “likely” or “rarely”. Leave unsupported estimates `[OPEN]` rather than inventing precision.

### Comparative or actionable recommendations

- Compare against Null (continue current practice) and Lean (smallest viable change) on the same outcome.
- Estimate outside-view bounds from comparable cases or derive Fermi bounds from explicit inputs.
- Verify arithmetic and sensitivity to assumptions in code. Retain inputs and a reproducible calculation.
- Set bounded kill criteria with an explicit outcome threshold and a cost or time cap.
- Stop at the cap and reject the proposal if it misses the threshold. Record the decision against the baseline.

### Numeric scoring or ranking

- Apply binary hard eligibility gates before weighted scoring. Exclude failures and hold unknown eligibility open.
- Anchor every score to observable behavior. Avoid unanchored `0-10` Likert compression.
- Flag missing scores explicitly. Never silently impute values or rank incomplete totals as comparable.
- Vary weights over defensible ranges and report rank reversals.
- Write a per-candidate override rationale whenever a final pick bypasses a higher-scoring option.
- See [../../patterns/rating_and_eval_design.md](../../patterns/rating_and_eval_design.md).

### Mixed or grey evidence

- Tier sources by default priority and explain departures based on relevance and methods.
- Tier-1 includes peer-reviewed work with code, RFCs, and audited source.
- Tier-2 includes official documentation and post-mortems. Tier-3 includes blogs and forums.
- Assess certainty of evidence separately from strength of recommendation.
- Document GRADE downgrades for bias, inconsistency, indirectness, imprecision, and publication bias.
- Justify recommendation strength against expected benefits, harms, costs, and remaining uncertainty.

## Gate G1 — Triggered local checks

- Add topic-local deterministic scripts or tests when reproducibility, relationship validation, or drift warrants them.
- Use `pytest` for invariants, schema checks for JSON, and code to regenerate math and tables from inputs.
- Check that inputs are populated and that broken relationships fail. Record commands and results.
- For extraction or evaluation, use [../../audits/extraction_and_eval_honesty.md](../../audits/extraction_and_eval_honesty.md).
- Resolve failures before review. Record why local checks were unnecessary if no trigger applies.

## Gate G2 — Cold-context adversarial review

- Limit canonical synthesis to 1–3 files. Snapshot the review target and write a stripped Cold Audit Brief.
- Include the target revision, charter criteria, evidence paths, authorized checks, and output path.
- Strip builder rationales and prior verdicts. Use a fresh zero-history session, preferably cross-family when available.
- For audits of LLM prompts, extractions, or judge decisions, require a different vendor family; record a blocker if none is available.
- Match verification depth to risk and operator authorization. Record unchecked claims and their consequences.
- Follow [../../harnesses/cold_context_workflows.md](../../harnesses/cold_context_workflows.md).
- Persist the review and reconciliation matrix in `handoffs/`. Map each finding to its locator, disposition,
  rationale, correction or residual gap, and verification result.
- Recheck material corrections and update review paths and count in `STATE.json`.
- Verify archived review report files in `handoffs/` match the declared `review_count` in `STATE.json`.
- Set `status: complete` there only after reconciliation, satisfied charter criteria, and closure of blocking gaps.

## Keep the method small

- Add no overlapping provenance tags such as `[PRIMARY-VERIFIED]`.
- Defer shared research linters until cross-topic reuse is demonstrated.
- Avoid universal wording bans and fixed numeric anchor scales.
- Keep mutable status banners out of multiple files.
- Leave repo-specific portal and publishing schemas to the consuming repo.

These rules address observed failure modes. Keep prospective longitudinal calibration gains `[OPEN]`
until measured against realized outcomes, for example by comparing Brier scores over time.
