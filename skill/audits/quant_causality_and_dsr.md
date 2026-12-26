# Cold-Context Audit: Quantitative Causality, Execution Realism & DSR

Distilled from `magicbeans/reports/adversarial_audit.md`, `magicbeans/tests/test_adversarial_audit.py`, and `beanmachine`. Run in a **fresh cold-context session** (`adversarial_auditor`, `high`/`xhigh` effort, zero builder history).

## Drop-In Auditor Prompt

> Act as an independent adversarial quantitative systems auditor in a cold session. Assume every timestamp filter, resampler, fill rule, statistical moment, and prefix test contains subtle look-ahead or optimism until proven otherwise by code and tests. Audit the repository across the 5 gates below, build deterministic failing-then-passing regression tests (`PYTHONHASHSEED=0 pytest`), and report exact before/after Sharpe, PnL, fill-rate, and DSR deltas.

## Gate 1 — Bar-Close Causality, `label="right"` MTF & UTC DST Math

- [ ] **HTF `label="right"` Close Stamping:** Resampled higher-timeframe bars (e.g., 15m from 1m) are stamped at causal bucket **close** (final-minute `close_utc = max(bucket_end_utc, bar_utc + 1m)`, gap rollover `max(prev_end_utc, bar_utc)`), never bucket open (`label="left"` `10:00`, which leaks `10:05..10:14` into `10:04` `ts <= setup.ts` queries).
- [ ] **UTC Elapsed-Second Bucket Math Across DST:** Bucket starts compute `(ts_utc - midnight_utc).total_seconds()` from NY calendar midnight in UTC and final-minute checks measure `(ts_utc - bucket_start_utc)`, never local wall-clock `midnight + timedelta(minutes=...)` (which retains `fold=0` during November DST `fold=1` fall-back and emits 60 bogus 1m HTF bars in one hour). Verify both 25h fall-back and 23h spring-forward sessions.
- [ ] **Strict UTC Monotonicity & Contiguous Bar Indexing:** Reject `bar_utc <= prev_ts_utc` with `ValueError` (catches weekend time-rewind bugs that emit duplicate Mondays) and assign `Bar(index=len(bars))` *after* skipping `NaN`/`Inf` rows so indices have zero gaps.
- [ ] **Delayed Pivots, Self-Sweep Prevention & Session Locks:** Confirm $N$-bar swings at `pivot_pos + right_bars` without centered windows; evaluate sweeps against *prior* liquidity pools before registering current-bar swings; hold cumulative session extremes (`asia_high`, `london_high`) at `None` until session close; explicitly reject setups when `require_discount_premium=True` and `dealing_range is None`.

## Gate 2 — Pessimistic Intrabar Execution Realism

- [ ] **`t+1` Entry & Slice-Safe Indexing:** Signal on bar `t` close cannot enter before `t+1`; resolve bar positions safely on sliced sequences (`bars[offset:]`), never via raw `bars[setup.bar_index + 1]`.
- [ ] **Strict Trade-Through Limit Fills:** Resting `LONG` buy limits require `bar.low < entry_price` and `TAKE_PROFIT` requires `bar.high > target_price` (mirror for `SHORT`). Exact 0-tick touches (`Low == entry_price`) must **not** fill.
- [ ] **Stop-First Tie-Breaking & Same-Bar Pullback TP Ban:** Dual-spanned bars always hit `STOP_LOSS` first. On `fill_bar`, mid-bar pullback limit fills (`bar.open > entry_price` on `LONG`) cannot book a same-bar `TAKE_PROFIT` (`can_take_profit = (not is_entry_bar) or filled_at_open`).
- [ ] **Zero Gap Forgiveness & Gap-Through Stop Pricing:** A gap-down across a resting `LONG` buy limit straight below `stop_price` must fill and take `STOP_LOSS` (never forgive as `$0` `UNFILLED_INVALIDATED`). Open positions gapping past `stop_price` must exit at `min(stop_price, bar.open)` (`LONG`) / `max(stop_price, bar.open)` (`SHORT`) with full adverse MAE and non-zero slippage/commission defaults.
- [ ] **Window & Session Expiry:** Pending limit orders expire (`UNFILLED_EXPIRED`) immediately at `kill_zone_end` or trading-session rollover.

## Gate 3 — Multimodal Bundle & Judge Override Safety

- [ ] **Bit-for-Bit PNG & JSON Right-Edge Invariance:** Mutating bars `> t` (`+1,800 pt` spike; separately `±50%` corruption) alters **zero bytes** of `chart.png` or `state.json` at bar `t` (both HTF candles `b.ts_utc <= setup_close_utc` and `ylim` bounds come strictly from causal slices, with `<2` closed HTF bars substituting `causal_1m`).
- [ ] **Bracket Override Rejection & Full Token Drag:** Validate `entry - stop >= tick_size` and `target > entry` (`LONG`) before simulating any judge `TAKE` override (blocking inverted `stop > entry` `+R` exploits). Persist all `TAKE` and `SKIP` decisions append-only and deduct token costs across `TAKE` + `SKIP`.

## Gate 4 — Holdout Embargo, Append-Only Trial Ledger & Pearson DSR

- [ ] **Family vs. Spec Identity & Holdout Lifecycle Embargo:** Separate `family_id` from content-addressed `spec_id` (SHA-256 of canonical parameters excluding prose `description`) and `dataset_hash`. Embargo IS signals and hard-cap IS trade lifecycles at `split_bar_id` (or enforce static AST `set_end_date` bounds) so zero IS trades bleed into OOS.
- [ ] **Append-Only Trial & Peek Accounting:** Use `INSERT INTO` on `eval_trials`/`judge_decisions` and `INSERT OR IGNORE` (unique `peek_id`) on `holdout_chronology` (ban `INSERT OR REPLACE`). Compute `n_trials = max(1, distinct_specs, holdout_peeks)` and return `OVERFIT_DSR_FAIL` when `n_trials` or `holdout_peeks > max_trials_per_family` or DSR `< 0.95` (checked after `min_trades` and Null gates).
- [ ] **Session Return Bucketing & Pearson Moment-Bounded DSR:** Bucket trade PnL by trading session rollover (`globex_trading_date` at `18:00 NY`, `252` days/yr, never calendar `[:10]` string slices or overnight `0.0` 1m bars). De-annualize $\widehat{SR}$ and cross-trial $\sigma_{SR}$ by $1/\sqrt{252}$ (applying a `0.25` annualized dispersion floor when `N > 1` and family $\sigma = 0$), use Pearson non-excess kurtosis ($\text{Gaussian} = 3.0$), and enforce $\hat{\gamma}_4 + 10^{-3} \ge \hat{\gamma}_3^2 + 1$ (`stats.py`, raising `ValueError`, never clamping) so Fisher excess kurtosis never slips through. Require `filled_trades >= min_trades` and beating Track 0 on Sharpe and net PnL (note: 200-seed permutation p-value is reported in `magicbeans`, not gated — wire it in).

## Gate 5 — Non-Vacuous Prefix-Invariance Tests

- [ ] **Kill `0 == 0` Causality Passes:** Prefix-invariance tests (`tests/test_causality.py`) must assert non-trivial activity (`>= 10` fired setups, `>= 10` filled trades at later probes, `>= 20` sweeps and `>= 20` FVGs) and verify bit-for-bit equality of snapshots, setups, fills, `state.json`, and `chart.png` against extended/corrupted future suffixes.
