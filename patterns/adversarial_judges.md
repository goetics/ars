# Pattern: Adversarial Judges, Override Guards & Decision Ledgers

Distilled from `magicbeans/src/magic_beans/judge`, `compa-engine/engine/{editor,reviewer,verdict}.go`, and `im-evals`. Use these mechanics whenever an LLM gates high-stakes actions, audits factual grounding, or proposes parameter overrides.

## 1. Choose the Right Adversarial Judge Topology

| Topology | Context Shown to Judge | Latency / Cost | Best Fit |
|---|---|---|---|
| **1. Dual-Persona Single Call** (`magicbeans` Advocate-vs-Critic) | Playbook rules + frozen `state.json` + causal `chart.png` | `1` call (prescriptive `low` effort) | Event-triggered trade/action gating & multimodal setup vetoes |
| **2. Context-Stripped Editor** (`compa-engine` `editor.go`) | Numbered claims `s1..sN` + deterministic flags + cited items whole `<=64 KiB` (else cited lines `±5`, `<=50 lines/8 KiB`) — **zero chat history** | `<=2` calls, `<=45s`, `<=256 KiB` | Per-turn factual grounding, citation verification & certainty scrubbing |
| **3. Reviewer Profile** (`compa-engine` `reviewer.go`, `im-evals`) | Target output + exposed evidence on the configured `reviewer` profile (**configure cross-family yourself**; engine does not enforce) | `<=2` calls, `<=180s` (`medium`/`high` effort) | Competing-hypothesis generation (`/review`) & two-pass omission detection |

### Mechanics by Topology
1. **Advocate-vs-Critic (`judge/evaluator.py` + `schemas.py`):**
   - Order schema fields `bull_advocate_case`, `htf_critic_case`, and `invalidation_thesis` *before* `action` (`TAKE | SKIP`) and `confidence_0_to_100` (`magicbeans` currently orders them after — reorder when porting).
   - Explicitly instruct *"Never invent numeric coordinates outside `state.json`"* and add a deterministic coordinate-membership check (`magicbeans` currently enforces this in prompt text only).
2. **Context-Stripped Statement Editor (`engine/editor.go`):**
   - Strip conversational momentum so the editor cannot rationalize unsupported leaps from prior turns.
   - Classify every statement into `supported`, `skipped` (`request | procedure | question`), or typed `findings` (`unsupported`, `overstated`, `misattributed`, `listing_as_state`, `unestablished_link`, `qualifier_dropped`, `citation_mismatch`, `certainty`).
   - Drive a 6-state outcome machine: `clean` -> display; `corrected` -> append `KindCorrection` while keeping original `KindModel` row immutable; `flagged` -> attach warnings; `revised` -> allow **one** tool-less `KindRevise` turn on `anchor: true` findings while flagging newly invented citations (`revisionAdded`); `revision_failed` -> fallback if revision errors; `unchecked` -> fail-open with explicit badge on `>45s` timeout.
3. **Cross-Family Omission & Alternative Audit (`reviewer.go`, `part5-evaluation.md`):**
   - For causal leads, configure a distinct model family (`cross_family_preferred = true`; `compa-engine` does not enforce family automatically) and demand `{alternative, discriminator, suggested_max_wording}`.
   - For recall/omission audits, run Pass 1 (cross-family reader listing missed source items) followed by Pass 2 (independent atomic verification `"Is this item stated by the target speaker under codebook rules in lines X–Y?"`); surface only intersection hits to the human.

## 2. Deterministic Post-Judge Override & Grounding Guards

Never wire a judge's structured JSON directly into an execution simulator, shell runner, or user terminal without deterministic post-validation:

1. **Directional & Finite Bracket Invariants (`_validate_bracket_levels`):**
   - Verify `math.isfinite` on every numeric field and strict domain ordering (`entry - stop >= tick_size` and `target > entry` for `LONG`; `stop - entry >= tick_size` and `target < entry` for `SHORT`).
   - *Failure mode prevented:* In `magicbeans`, clamping `risk_pts = max(tick_size, entry - stop)` without rejecting `stop_override > entry_override` allowed a hallucinated judge override to exit immediately on `STOP_LOSS` for an impossible `+R` profit. Reject invalid overrides (`0` execution) while charging full token cost.
2. **Exposure-Bounded Citation & Command Checks (`engine/companionchat.go`, `check.go`):**
   - Flag (never drop) any citation `[eN:A-B]` outside line ranges recorded for the conversation or its consults in `companion_exposures`, evaluate inline arithmetic spans deterministically, and flag any suggested CLI binary or `-flag` absent from exposed evidence or loaded packs.

## 3. Append-Only Decision Ledgers, Cost Drag & Human Falsification

1. **Log Both `TAKE` and `SKIP` Immutably (`backtest/ledger.py`):**
   - Persist every evaluated trigger—approvals, vetoes, and rejected overrides alike—using pure `INSERT INTO judge_decisions` (`PRIMARY KEY (run_id, event_id)`, banning `INSERT OR REPLACE` / `UPSERT`) plus append-only `judge_decisions.jsonl`.
2. **Full-Funnel Token Cost & Calibration Accounting (`backtest/stats.py`):**
   - Deduct LLM token spend across **all** `TAKE` + `SKIP` calls when comparing gated performance against the pure deterministic baseline (`LLM_EXPENSIVE_NOISE` unless Track 2 has `>=3` fills and beats Track 1 on both net PnL and Sharpe).
   - Compute Brier-score calibration (`confidence_0_to_100 / 100` vs. Track 1 realized net-win on filled `TAKE`+`SKIP` setups) across 3 confidence buckets (`<50`, `50-69`, `70-100`) to detect miscalibrated confidence clustering.
3. **Human Verdict Feedback Loop (`engine/verdict.go`):**
   - When an operator marks a flagged model span `unsupported` or `incorrect`, append a `KindVerdict` falsification message (`incorrect` quotes stored source lines `<=4 KiB`; `unsupported` quotes none) into the active conversation so subsequent turns must retract the falsified premise.
