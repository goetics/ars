# Pattern: Calibrated Rating, Rubric & Evaluation Design

Distilled from `im-evals` (`models.md`, `reviews/review3/teardown.md`, `reviews/reviewer2/part5-evaluation.md`, `reports/*lens-bars*`) and `ideamachine/src/im/jev.py`. Use this pattern to design evaluation harnesses, scoring prompts, and model benchmarks that survive contact with noisy real-world inputs.

## 1. Kill Brittle Integer Likert & Verbalized Self-Confidence

Unanchored integer Likert scales (`1..5`) and verbalized confidence scores (`confidence: 0..100`) collapse onto central modes, flip under minor prompt edits, and reward verbose phrasing (`im-evals` teardown §7). Replace them with two calibrated mechanisms:

1. **Atomic Binary Nouls Combined in Code (`ideamachine/src/im/jev.py`):**
   - Decompose multi-criteria judgments into atomic yes/no questions over structured state fields (`{a, b}` or `{lines, summary}`) with explicit `criteria: {"true": "...", "false": "..."}`.
   - Query a calibrated probability engine: for new `legion` / multi-primitive (`noul`, `choice`, `score`) workflows, use `legion_decision_client` (`google/gemini-decision-2` via `legion decide` / `legion calibrate`, `/api/v1/decisions`, with mandatory calibration lockfiles); legacy `ideamachine` binary screening uses `calibrated_atomic_screener` (`jev-1.14.0` via `/api/v1/systemone`). Use [models/roles.toml](../models/roles.toml) for prices.
   - Combine atomic probabilities in deterministic code, never inside a prompt:
     - *Correlated multi-wording mean (`pulls4`)*: averaging 4 phrasings of tension stabilized AUC at `0.79–0.81` across unseen sheets where single phrasings overfit known examples (`0.84` vs `0.77`).
     - *Conjunctive `min`*: analogies require `min(P(different_subjects), P(same_structure))`.
     - *Disjunctive `max`*: summary faithfulness fails on `max(P(adds), P(misstates))`.
   - Keep experimental candidate wordings in a sidecar `PROBES` dict scored against human marks without mutating production `p`, and version-hash `(nouls_json, model_id)` so cached answers invalidate automatically on wording edits.
2. **Semantic Similarity Rating (SSR) / Prototype-Anchored Tiers:**
   - When an ordinal score is required without a Noul endpoint, define concrete surface-anchored prototype statements for every tier (or compute cosine similarity of a free-text rationale against pre-registered anchor exemplars) rather than asking an LLM to emit a bare integer.

## 2. Rubric & Codebook Engineering Rules (`im-evals` Teardown)

1. **Surface-Anchored Over Intent-Inference Labels:** Labels requiring intent or generality inference (`insight`, `principle`, `"meaning reaches beyond this occasion"`) score F1 `< 0.30` (separate epistemic-category baseline $\kappa \approx 0.43\text{–}0.46$) and broke unanimous items when tested (`0.861 -> 0.797` $\alpha$). Anchor every rule to observable surface cues in the text.
2. **Pairwise Separation Rules Beat Structural Tricks:** Rewriting definitions (with explicit pairwise boundary rules; psy-qm practice pairs `1` prototype + `1` near-boundary example per class) moved Krippendorff's $\alpha$ from `0.844` to `0.934` (outperforming 16 structural prompt redesigns at `±0.05`). Plain single-choice beats priority-chained boolean gates (`0.877` vs `0.785` $\alpha$) unless multi-label output has a real consumer.
3. **Delete Unconsumed Labels & Degenerate Few-Shots:** Remove any schema field nothing branches on downstream. Never include a degenerate few-shot example (e.g., identical `quote == reading == gist`), which shifts $\kappa$ by up to `0.19`.
4. **Factored Context & Both-Orders Pairwise Debiasing:** Pass verification judges **only** `(atomic_question, cited_lines, candidate_claim)` — omit full episode context (`~70%` vs `17%` error catch). Position bias flips `17–22%` of pairwise calls; evaluate `(A, B)` and `(B, A)` or use symmetric state fields.

## 3. Pre-Registered Splits, Cross-Family Judges & Blind Stratified Sheets

1. **Step-0 Deterministic Checks First (`part5-evaluation.md`):** Run zero-cost code checks (`C1` exact after whitespace normalization only, `C3` speaker containment, `C4` boilerplate hygiene, `C7` captures per 10 min by position) on 100% of outputs *before* spending judge tokens.
2. **Three-Part Dataset Partition:**
   - *Random sample (`N=150`)*: realistic volume, cost/episode (including cache-read discounts!), and archive join/split rates.
   - *Hard-set goldens (`N=15` across adversarial categories: irony, fragments, relayed claims, acknowledgments)*: scored **per case** (never pooled) on `must` recall, `optional` neutral precision, and `must-not` violation counts.
   - *Held-out hard set (`N=41`, label-free)*: tracks gate fail rates and replicate stability; if golden scores rise while held-out metrics degrade, the prompt is overfitting the goldens.
3. **Measure the Replicate Ceiling & Ban Same-Family Judges:**
   - Run two independent reads on the reference model (`anthropic/claude-opus-5.5` second read: `0.88` exact on v4, `0.939` same-point on v5) to establish the true ceiling.
   - Never grade a generator with its own model family (measures determinism/self-preference), and remember cross-model agreement $\ne$ correctness (`4` frontier models agreed `96%` on sarcasm while missing `75%`). Pair `jev` with a cross-family judge; human-review the `10–20%` disagreement band and spot-check `10%` of consensus passes.
4. **Pre-Registered Blind Stratified Human Sheets (`reports/*lens-bars*`):**
   - Freeze prompt/question SHA-256 on `dev` half, then draw a shuffled blind `sheet.md` strictly from `held` half across three strata: `members` (`20`, `10` in bars-1), `baseline-only` (`10`, nearest by `BAAI/bge-small-en-v1.5`), and `near-misses` (`10`).
   - Human marks `in | out | ?` alone (`0` model marks allowed; `?` excluded from rates and reported beside them). Require passing **both** point precision `>= 0.80` (Wilson 95% CI reported beside, not gated) and strictly beating the weighted embedding baseline (`>` tie fails).

## 4. Experimental Rigor, Manifest Corpora & Supervision Cost

Distilled from `experimental-research-infrastructure` (`SPECIFICATIONS.md`, `FINAL-REPORT.md`).

1. **Task-Level vs. Run-Level Inference (No Pseudoreplication):**
   - Never pool $K$ repeated runs on $N$ tasks as $N \times K$ independent observations. Task correlation ($\rho > 0$) severely inflates null Type I error (synthetic check: `36.45%` naive run-level vs. `4.55%` task-level at `10 × 6` runs).
   - Always aggregate or cluster at the **task level** ($df = N - 1$, paired task deltas, or task-cluster bootstrap; include treatment random slopes in mixed models). Use $K = 3\text{–}5$ only in small Tier 1 pilots to gauge variance; spend Tier 2/3 run budgets on **more independent tasks ($N$)** over extra repeats ($K = 1\text{–}2$).
2. **Proportionate 3-Tier Standard & Rule-of-2+ Zero-Infrastructure Baseline:**
   - **Tier 1 (Exploratory Pilot):** 1-paragraph question/contrast/kill rule, paired $N \ge 8\text{–}10$ tasks, task-level means + permutation/bootstrap CI; no "wins" claims.
   - **Tier 2 (Controlled Comparison):** Preregistered Git SHA `PROTOCOL.md` + manifest, concurrent interleaved ABBA arms, one primary OEC (Holm/BH only across predeclared primary families), SRM check, no autonomous agent peeking.
   - **Tier 3 (Consequential Adoption):** Untouched hidden holdout, deterministic or human-calibrated cross-family oracle, cohort `CPIAO`, and mandatory Gate G2 cold review.
   - **Zero-Infra Baseline + Rule-of-2+:** Start with Git, SHA-256 manifests, append-only JSONL, `pytest`, `uv`, and existing CLIs. Promote helpers to shared tooling only after clearing multi-topic Rule-of-2+ reuse thresholds; avoid standalone tracking platforms unless sustained experiment cadence justifies amortization.
3. **SHA-256 Manifest Corpora, Hidden Holdouts & Human Supervision Cost (`HAMPE`):**
   - Keep sanitized task cards and SHA-256 manifests in Git, raw/private material in gitignored local storage with per-directory `manifest.json`, and **hidden holdout answers/oracles strictly outside the Git working tree** (Git records only holdout SHA-256 and split membership hash; pin 40-char `starting_commit_sha` and full instruction-bundle SHA-256).
   - Log human supervision minutes (`HAMPE`) alongside cohort Cost per Independently Accepted Outcome (`CPIAO`, counting all failed retries, timeouts, and judge/review calls) so attention-heavy setups cannot hide behind low token spend.
4. **Empirical Pilot Guardrails (Distilled from Pilots 1, 1B & 2):**
   - **Isolate primary-agent prompt evals from ambient CLI rules:** Never use `agy --print` (leaks ambient `RULE[user_global]` and installed skills even with `--disable-slash-commands`) or delegation-prohibited `legion worker run --provider prime` for primary-agent routing experiments; call direct APIs with explicit pinned system prompts and zero ambient history.
   - **Empirical task clustering (`ICC = 0.94–0.97`):** Pilot 1 observed >94% of inference cost variance between tasks rather than across repeats, confirming $N$-heavy allocation ($K = 1\text{–}2$) once dev variance is calibrated.
   - **Gate on `CPIAO`, not raw spend or input tokens:** Thinning constraint/sensitivity rules can shift cheap input tokens into expensive reasoning tokens (`+16.1%` thoughts in Pilot 1), and raw spend cuts (`-16.8%` in Pilot 1B) can mask edge-case acceptance drops (`-4.17 pp`) that keep `CPIAO` (`-12.93%`) below threshold.
   - **Reserve narrow AST checks for `$0` CI gates, not advisory LLM review attachments:** Pilot 2 showed narrow advisory AST alerts attached to `gpt-6.2-sol` added `0.0 pp` severe-defect recall and `+13.8%` cost/latency, while cold review caught both library-default nuances (`httpx` 5s timeout) and out-of-scope `NaN`-poisoning bugs missed by class-name AST heuristics.
