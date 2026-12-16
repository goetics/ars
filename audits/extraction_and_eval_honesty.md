# Cold-Context Audit: Extraction Pipelines, Eval Splits & Test Honesty

Distilled from `im-evals` (`reviews/review3/teardown*.md`, `reviews/reviewer2/part5-evaluation.md`), `ideamachine`, `compa-engine`, and `magicbeans`. Run in a **fresh cold-context session** (`adversarial_auditor`, `high`/`xhigh` effort).

## Drop-In Auditor Prompt

> Act as an adversarial evaluation and data-pipeline auditor in a cold session. Inspect every test, LLM client call, schema parser, clustering rule, and evaluation report for vacuous `0 == 0` assertions, silent fallback masking, sub-provider schema drift, moving retrieval anchors, same-family judge bias, and dev/holdout contamination. Cite exact file/line evidence and write failing tests for every gap.

## Gate 1 — Hunting `0 == 0` Trivial Tests & Mock Towers

- [ ] **Non-Empty Signal Assertions:** Every invariance, deduplication, or regression test asserts positive counts (`len(extracted) >= N`) before checking equality (`[] == []` and `0 == 0` are automatic audit failures).
- [ ] **Real Scratch Stores & Protocol Fakes:** Verify zero `unittest.mock` towers hiding broken SQL constraints or serialization seams; DB tests run against real scratch SQLite/Postgres/DuckDB instances and typed `Protocol` fakes.
- [ ] **Strict vs. Loose Substring Accounting (`C1`):** Quote-verification tests check exact containment after whitespace normalization only first and report case/punctuation-stripped matches separately rather than hiding drift inside a `100%` loose pass rate.

## Gate 2 — Silent Fallbacks, Sub-Provider Drift & Truncation Masking

- [ ] **OpenRouter Parameter & Modality Guards:** Every OpenRouter `/chat/completions` client sends `provider.data_collection = "deny"` and `usage.include = true`, sends `provider.require_parameters = true` whenever `response_format` is set (dropped only on an explicit schema-in-prompt fallback), avoids schema-less `:batch` or `gemini-nano-banana-*` image-gen slugs, and omits `temperature` on reasoning models (`claude-opus-5.5`, `gpt-6.1-terra`, `gpt-6.2-sol`).
- [ ] **Reasoning Budget & Body-Error Checks:** OpenRouter `max_tokens` leaves headroom for thinking (`>= 32000` for medium-effort extraction) and inspects `HTTP 200` JSON bodies lacking `"choices"` for upstream `5xx/429` provider failures.
- [ ] **No Silent Field or Paid-Retry Swallowing:** Flag code that silently substitutes an empty synthesized `statement` with `gist` (unless documented and counted), clamps invalid numbers via `max(1.0, x)` instead of raising `ValueError`, or retries failed JSON responses without accumulating `spent += usage.cost` (`err.cost_usd`) against budget caps.

## Gate 3 — Condensation Drift, Moving Anchors & Attribution Laundering

- [ ] **Single Condensation & Speaker Containment (`C3`):** Flag multi-hop model-text chains (`quote -> reading -> gist -> statement`) where intermediate paraphrases strip hedges (`"sort of"`, `"might"`) or rewrite an interlocutor's statement into a first-person user claim. Verify quotes lie strictly inside contiguous target-speaker lines.
- [ ] **Frozen Retrieval Anchors:** Verify cluster canonical statements are written once (or updated only by human edits) rather than rewritten and re-embedded on every new member (which creates a moving retrieval anchor and spawns duplicate clusters).
- [ ] **Bounded Graph Nomination:** Verify pairwise LLM judging is bounded (`cosine >= floor` **and** top-$K$ per node, optionally behind a calibrated Noul screen), never $O(N^2)$, and routes `same` verdicts to human merge review rather than destructive auto-merging.

## Gate 4 — Evaluation Split Hygiene & Judge Independence

- [ ] **Pre-Registered Bars & Dev/Held Separation:** Pass thresholds, frozen prompt/question SHA-256 digests, and dataset splits (`random volume` + `per-case goldens` + `label-free overfitting holdout`, or `dev` vs `held` halves) are committed *before* scoring. Any prompt reworded after inspecting `held` cards invalidates that split.
- [ ] **Zero Same-Family Self-Judging:** Confirm generator outputs are never graded solely by the same model family, and blind human evaluation sheets (`sheet.md`) contain **zero** model-drafted or pre-filled marks, shuffle `members / baseline-only / near-misses`, report **per-case** metrics + **Wilson 95% intervals**, and require strictly beating the embedding baseline (`>` tie fails).
- [ ] **Calibrated Elicitation & Position Debiasing:** Flag bare `1..5` Likert integers or uncalibrated verbalized `confidence` used as decision gates; verify factored context `(question, cited_lines, claim)` and both-orders `(A, B)` / `(B, A)` evaluation on asymmetric pairwise prompts.

## Gate 5 — Version Keys & Tombstone Completeness

- [ ] **Complete Version Inputs:** Every parameter altering boundaries or semantics (`prompt`, `schema`, `model`, `effort`, `question_set`, segmentation thresholds) enters `stage_version` / `prompt_version`; attribution annotations stay excluded from segment identity (`uuid5`).
- [ ] **100% Tombstone Cascade:** Every derived table carries `segment_ids` (or source lineage IDs) and is covered by `_purge_tombstoned`, including recursive cluster merges and `egress_log.payload = NULL` scrubbing.
