# Prompt Domain: Structured Extraction, Eval Rubrics & LLM Judges

Use when drafting prompts that emit typed JSON/Pydantic payloads, classify text against a codebook, or act as LLM-as-a-judge / adversarial auditors. For transport/provider guards, calibration math, and post-judge ledger rules, follow [../../../patterns/structured_extraction.md](../../../patterns/structured_extraction.md), [../../../patterns/rating_and_eval_design.md](../../../patterns/rating_and_eval_design.md), and [../../../patterns/adversarial_judges.md](../../../patterns/adversarial_judges.md).

## 1. Structured Extraction Prompt Rules

1. **Schema Carries Structure, Prompt Carries Semantics:** Do not repeat JSON field names and types in prose when a strict `json_schema` is attached. Use prompt text for boundary definitions, edge-case disambiguation, and abstention (`null` / `unknown`) rules.
2. **Delete Unconsumed Fields:** Remove any output field nothing branches on downstream; extra fields add noise and token drag.
3. **12-Keyword Portable Schema Discipline:** When schemas span providers, keep them flat and portable (avoid recursive `$defs`, `oneOf`/`anyOf`, and unvalidated `minItems`/`maxItems`).
4. **Explicit Abstention & Tri-State:** Define exact criteria for `unknown` / `null` so the extractor never fabricates values to satisfy required fields.
5. **No Degenerate Few-Shots:** If using few-shot exemplars, verify none collapse distinct fields (e.g., identical quote/summary/gist) and pair each class with `1` clear prototype + `1` near-boundary contrast.

## 2. Rubric & Codebook Prompt Rules

1. **Kill Brittle Integer Likert & Verbalized Confidence:** Replace bare `1..5` scales and `confidence: 0..100` prose prompts with either:
   - **Atomic binary questions** (`true`/`false` with explicit `criteria.true` and `criteria.false`) combined in deterministic code, or
   - **Prototype-anchored tiers** with concrete surface-level anchor statements for every tier.
2. **Surface-Anchored Over Intent-Inference:** Anchor every label to observable text cues (syntax, quotes, explicit claims), never inferred author intent or vague generality.
3. **Pairwise Boundary Rules:** Where two classes compete, write an explicit tie-break rule stating what observable cue puts a borderline case in Class A vs. Class B.

## 3. Judge & Adversarial Evaluator Prompt Rules

1. **Factored, Context-Stripped Inputs:** Pass verification judges **only** `(atomic_question, cited_evidence, candidate_claim)`—strip conversational momentum and builder rationales.
2. **Reasoning Before Verdict in Schema Order:** Order evidence/critique fields (`advocate_case`, `critic_case`, `invalidation_thesis`, `cited_spans`) *before* the final `verdict` / `action` field so the verdict conditions on the analysis.
3. **Ground-Truth Boundary Lock:** Explicitly forbid inventing numeric coordinates, line ranges, or citations absent from the supplied state/evidence, and enforce the same check deterministically after generation.
4. **Debiasing Pairwise & Cross-Family Evals:** For pairwise comparisons, design prompts to run symmetrically in both orders `(A, B)` and `(B, A)`. Never use a generator's own model family as sole judge.

## 4. Compact Judge / Extractor Prompt Skeleton

```markdown
Task: <Classify | Extract | Verify> <target unit> against the rules below.
Inputs: <exact named fields, e.g., cited_lines, candidate_claim, state_json>

Boundary Rules:
- <Class/Criterion A>: <observable surface cue> (NOT <near-boundary contrast>).
- Abstention: Return `unknown` / `null` when evidence is missing or ambiguous; never invent values outside supplied inputs.

Output Contract:
- Emit schema-valid JSON only (order: evidence/analysis fields first, verdict/action last).
```

## 5. Domain Pre-Emission Check

- Zero unanchored integer Likert scales or verbalized self-confidence prompts.
- Surface-anchored criteria with explicit pairwise boundaries and abstention rules.
- Context stripped to factored inputs; reasoning fields ordered before verdict; deterministic post-check paired with prompt.
