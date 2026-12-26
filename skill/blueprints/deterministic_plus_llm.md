# Blueprint: Hybrid Deterministic + Multimodal LLM Judge

Distilled from `magicbeans`, `beanmachine`, and `beanmachine-reports`. Use this architecture when domain signals depend on exact numerical/temporal geometry (financial bars, telemetry series, engineering tolerances) where raw-series LLM prompting hallucinates coordinates, leaks future state, or burns unbounded tokens.

## 1. Two-Stage Division of Labor

**Rule:** Deterministic code owns 100% of arithmetic, timestamp alignment, indicator geometry, and execution accounting. The LLM wakes **only** on discrete deterministic setup triggers to evaluate contextual confluence or veto structurally weak setups.

```mermaid
flowchart LR
  B["Monotonic Bar/Event Stream<br/>bar_utc > prev_ts_utc"] --> D["Causal State Machines<br/>HTF label='right' + delayed pivots + session locks"]
  D -- "Discrete OOS trigger @ bar t" --> R["Leak-Free Bundle Renderer<br/>chart.png (<=t) + frozen state.json"]
  R --> J["Adversarial LLM Judge<br/>Advocate vs. Critic (dense_chart_vision)"]
  J --> V["Deterministic Bracket Validator<br/>& Append-Only Decision Ledger"]
  V --> G["3-Track Grader<br/>Track 0 Null vs Track 1 Code vs Track 2 +LLM"]
```

## 2. Causal State & Leak-Free Bundle Rendering (`render_setup_bundle`)

1. **Bar-by-Bar Causal State Machines (`magicbeans primitives/` & `data/provider.py`):**
   - Reject non-monotonic or duplicate timestamps (`bar_utc <= prev_ts_utc` raises `ValueError`, `engine.py`) and assign contiguous `index = len(bars)` after filtering non-finite rows (`data/provider.py`).
   - Stamp higher-timeframe (HTF) resampled bars strictly at causal bucket close (`label="right"`, final-minute `close_utc = max(bucket_end_utc, bar_utc + 1m)`, gap rollover `max(prev_end_utc, bar_utc)`) using UTC elapsed seconds from NY calendar midnight in UTC (never local wall-clock `timedelta`, which explodes on DST `fold=1`).
   - Confirm $N$-bar pivots strictly at `pivot_pos + right_bars` (`swings.py`), evaluate sweeps against *prior* pools before registering current-bar pivots (`structure.py`), and hold session extremes (`asia_high`, `london_high`) at `None` until the session closes (`killzones.py`).
   - Pre-compute equity-curve excursion episodes, quantiles, and drawdown dates in Python (`beanmachine lab.py:compute_curve_excursion_profile`) before any Q&A or review prompt.
2. **Hard Right-Edge Visual & JSON Slicing (`render/chart.py`):**
   - Slice LTF candles (`causal_1m`) strictly `b.index <= setup.bar_index` (`[-window_1m:]`).
   - Slice HTF candles strictly `b.ts_utc <= setup_close_utc` (`causal_1m[-1].ts_utc + 1m`, `[-window_htf:]`). At `10:04`, an in-progress `10:00–10:15` candle (emitted at `10:14`, stamped `10:15`) is excluded.
   - Compute 1m panel `ylim` bounds exclusively from `causal_1m` and setup `stop`/`target` levels, and autoscale the HTF panel from causal HTF bars (substituting `causal_1m` when `<2` closed HTF bars exist) so future spikes never rescale axes.
   - Serialize a frozen Pydantic `SetupStateBundle` (`extra="forbid", frozen=True`) with tick-rounded `entry_price`, `stop_price`, `target_price`, `rr_ratio`, and active structures. Assert bit-for-bit byte equality of both `chart.png` and `state.json` when future bars `> t` are mutated (`+1,800 pt` spike; separately `±50%` corruption).

## 3. Event-Triggered Judge, Override Validation & Append-Only Ledgers

1. **Advocate-vs-Critic Single-Call Evaluation (`judge/evaluator.py`):**
   - Route `(playbook_excerpt, state.json, chart.png)` to `dense_chart_vision` (`openai/gpt-6.1-terra`, prescriptive `effort = "low"`, `provider.require_parameters = true`, omitting `temperature`; note `magicbeans` currently sends `temperature=0.1` without `response_format`).
   - Require `bull_advocate_case`, `htf_critic_case`, `invalidation_thesis` *before* `action: TAKE | SKIP` and `confidence_0_to_100` in strict JSON (`response_format` + Pydantic `extra="forbid"`; note `magicbeans` currently orders reasoning after `action` and parses prompt-instructed JSON — reorder and add a deterministic coordinate-membership check against `state.json` when porting).
   - Provide a deterministic Protocol fake (`MockSignalJudge`) scoring ex-ante `state.json` fields for zero-API CI tests.
2. **Hard Bracket & Sleeve Validation (`magicbeans backtest/simulator.py`, `beanmachine safety.py`):**
   - Charge LLM token cost (`usage.prompt_tokens`, `usage.completion_tokens`) across **every** `TAKE` and `SKIP` evaluation.
   - Before simulating any `TAKE` override, enforce directional bracket ordering (`entry - stop >= tick_size` and `target > entry` on `LONG`; mirror on `SHORT`), setup-direction match, and finiteness. Reject inverted or zero-risk overrides (which otherwise book fake `+R` profits on `STOP_LOSS`) while still deducting token drag.
   - In live/paper execution sleeves, permit automated adjustments only when `beanmachine safety.py:assert_strictly_risk_reducing` holds.
3. **Immutable Decision & Trial Ledgers (`backtest/ledger.py`):**
   - Separate `family_id` (hypothesis umbrella) from `spec_id` (SHA-256 of canonical sorted-key parameters excluding prose `description`) and `dataset_hash`.
   - Embargo in-sample entries and cap trade lifecycles at `split_bar_id` so zero IS positions bleed into chronological holdout.
   - Persist trials and `TAKE`+`SKIP` judge decisions via `INSERT INTO` and `holdout_chronology` peeks via `INSERT OR IGNORE` (unique `peek_id`; never `INSERT OR REPLACE`) alongside `judge_decisions.jsonl` and `runs.json`.

## 4. Three-Track Ablation Grader & Study Bundle Ergonomics

- **Three-Track Proof of Value:** Grade every OOS holdout across **Track 0** (matched time-of-day random-direction baseline, 2 slippage legs + 200-seed Monte Carlo permutation p-value), **Track 1** (pure deterministic geometry, 1 limit leg), and **Track 2** (Track 1 gated by the LLM judge, net of all token costs). Track 1 must clear `min_trades`, beat Track 0 on Sharpe and net PnL (note: permutation p-value is reported in `magicbeans`, not gated — wire it in when porting), pass Pearson moment-bounded DSR (`>= 0.95`), and stay within `max_trials_per_family` (`n_trials = max(1, distinct_specs, holdout_peeks)`). Track 2 must reach `>=3` fills and beat Track 1 on both net PnL and Sharpe after token drag or receive `LLM_EXPENSIVE_NOISE`.
- **Self-Contained Study Bundles (`beanmachine-reports` + `beanmachine store.py`):** Emit `(README.md, runs.json, algorithm.py)` listing **every** tested variant (winners and losers), standardized IS/OOS tables, and separated **Evidence**, **Inference**, **Caveats and unknowns**, and **Reproducing** sections (plus `beanmachine` `$10,000` plain-currency `MoneyScorecard` views with triggered `reality_notes` for non-specialist operators).
