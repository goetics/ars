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

1. **Bar-by-Bar Causal State Machines (`primitives/engine.py`):**
   - Reject non-monotonic or duplicate timestamps (`bar_utc <= prev_ts_utc` raises `ValueError`) and assign contiguous `index = len(bars)` after filtering non-finite rows.
   - Stamp higher-timeframe (HTF) resampled bars strictly at causal bucket close (`label="right"`, `close_utc = max(bucket_end_utc, bar_utc + 1m)`) using UTC elapsed seconds from session midnight (never local wall-clock `timedelta`, which explodes on DST `fold=1`).
   - Confirm $N$-bar pivots strictly at `pivot_pos + right_bars`, evaluate sweeps against *prior* pools before registering current-bar pivots (preventing same-bar self-sweeps), and hold session extremes (`asia_high`, `london_high`) at `None` until the session closes.
   - Pre-compute excursion episodes, quantiles, and drawdown dates in Python (`compute_curve_excursion_profile`) before any Q&A or review prompt.
2. **Hard Right-Edge Visual & JSON Slicing (`render/chart.py`):**
   - Slice LTF candles strictly `b.index <= setup.bar_index` (`[-window_ltf:]`).
   - Slice HTF candles strictly `b.ts_utc <= causal_ltf[-1].ts_utc + 1m` (`[-window_htf:]`). At `10:04`, an in-progress `10:00–10:15` candle (stamped `10:15`) is excluded.
   - Compute panel `ylim` bounds exclusively from `causal_ltf`, `causal_htf` (falling back to `causal_ltf` when `<2` closed HTF bars exist), and setup `stop`/`target` levels so future spikes never rescale axes.
   - Serialize a frozen Pydantic `SetupStateBundle` (`extra="forbid", frozen=True`) with tick-rounded `entry`, `stop`, `target`, `rr_ratio`, and active structures. Assert bit-for-bit byte equality of both `chart.png` and `state.json` when future bars `> t` are mutated by `±50%`.

## 3. Event-Triggered Judge, Override Validation & Append-Only Ledgers

1. **Advocate-vs-Critic Single-Call Evaluation (`judge/evaluator.py`):**
   - Route `(playbook_excerpt, state.json, chart.png)` to `dense_chart_vision` (`openai/gpt-6.1-terra`, `effort = "low"`, `provider.require_parameters = true`).
   - Require both `bull_advocate_case` and `htf_critic_case` plus `invalidation_thesis` inside one strict JSON schema (`action: TAKE | SKIP`), forbidding price coordinates absent from `state.json`.
   - Provide a deterministic Protocol fake (`MockSignalJudge`) scoring ex-ante `state.json` fields for zero-API CI tests.
2. **Hard Bracket & Sleeve Validation (`backtest/simulator.py`, `safety.py`):**
   - Charge LLM token cost (`usage.prompt_tokens`, `usage.completion_tokens`) across **every** `TAKE` and `SKIP` evaluation.
   - Before simulating any `TAKE` override, enforce directional bracket ordering (`entry - stop >= tick_size` and `target > entry` on `LONG`; mirror on `SHORT`) and finiteness. Reject inverted or zero-risk overrides (which otherwise book fake `+R` profits on `STOP_LOSS`) while still deducting token drag.
   - In live/paper execution sleeves, permit automated adjustments only when `assert_strictly_risk_reducing` holds.
3. **Immutable Decision & Trial Ledgers (`backtest/ledger.py`):**
   - Separate `family_id` (hypothesis umbrella) from `spec_id` (SHA-256 of canonical sorted-key parameters excluding prose `description`) and `dataset_hash`.
   - Embargo in-sample entries and cap trade lifecycles at `split_bar_id` so zero IS positions bleed into chronological holdout.
   - Persist all trials, holdout peeks (`holdout_chronology`), and `TAKE`+`SKIP` judge decisions via pure `INSERT INTO` (never `INSERT OR REPLACE`) alongside `judge_decisions.jsonl` and `runs.json`.

## 4. Three-Track Ablation Grader & Study Bundle Ergonomics

- **Three-Track Proof of Value:** Grade every OOS holdout across **Track 0** (matched time-of-day random-direction baseline + 200-seed Monte Carlo permutation p-value), **Track 1** (pure deterministic geometry), and **Track 2** (Track 1 gated by the LLM judge, net of all token costs). Track 1 must clear `min_trades`, beat Track 0 on Sharpe and net PnL, pass Pearson moment-bounded DSR (`>= 0.95`), and stay within `max_trials_per_family` (`n_trials = max(1, distinct_specs, holdout_peeks)`). Track 2 must beat Track 1 on both net PnL and Sharpe after token drag or receive `LLM_EXPENSIVE_NOISE`.
- **Self-Contained Study Bundles (`beanmachine-reports`):** Emit `(README.md, runs.json, algorithm.py)` listing **every** tested variant (winners and losers), standardized IS/OOS tables, Brier confidence calibration, and separated **Evidence**, **Inference**, **Caveats and unknowns**, and **Reproducing** sections (or `$10,000` plain-currency `MoneyScorecard` views with triggered `reality_notes` for non-specialist operators).
