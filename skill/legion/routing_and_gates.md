# Legion: Quota Routing (`legion` CLI), Quality Gates, Testing & Git Integration

Delegate provider quota polling, hard-constraint filtering, pace-ratio scoring, in-flight lease tracking, campaign worktree/semaphore coordination, and external-CLI wrapping to the standalone `goetics/legion` CLI (`legion campaign`, `quota`, `route`, `exec`, `lease`). Read alongside [models/roles.toml](../models/roles.toml).

## 1. Deterministic Routing via `legion` CLI (Sensitivity Gate First)

Every Legion campaign locks `sensitivity` (`nonsensitive | in_house | local_only`) and `assurance_tier` in `STATE.json` before Turn 1. Never hand-pick cloud providers or estimate quota in prose:

1. **Inspect live/cached quota:** `legion quota --sensitivity <tier> --json` (skips cloud polls when `local_only`; enforces 3-failure circuit breaker and stale fallback).
2. **Route & acquire in-flight lease before every worker dispatch:**
   ```bash
   legion route --campaign-id <cid> --task-id <tid> --attempt-id <aid> \
     --kind <IMPLEMENTATION|ADVERSARIAL_REVIEW|CODE_REVIEW|TEST_DESIGN|ARCHITECTURE> \
     --sensitivity <nonsensitive|in_house|local_only> --assurance-tier <tier> \
     [--author-provider <google|openai|prime|local>] [--est-tokens <int>] [--exclude-prime] --json
   ```
   - `legion route` enforces: `local_only` -> `roles.local_bounded` (no cloud poll), `nonsensitive` `IMPLEMENTATION` -> `PRIME / intellect-4` first (unless `--exclude-prime`), cross-provider exclusion for `ADVERSARIAL_REVIEW` and `high-assurance` `CODE_REVIEW`, 15% weekly implementation reserve floor (`1500` bps), 350k-token OpenAI context guard, 88% Google 5h cliff (`8800` bps), pace-ratio $P_{wk}$ scoring, and atomic SQLite lease admission.
   - Exit `0`: dispatch the returned `(provider, model, harness_alias, effort)` and retain `dispatch_id` (always returned for non-dry-run selections, including `PRIME`/`LOCAL`) and `lease_id` (metered cloud providers only). Exit `3`: hard-constraint exclusion or review deadlock — **never** relax cross-provider independence; wait or escalate. Exit `4`: quota unavailable.
   - For external CLI workers (`prime-agent`, `codex`, local CLIs), wrap execution via `legion exec`:
     ```bash
     legion exec --dispatch-id <id> [--cwd <dir>] [--timeout-sec <n>] [--log-file <path>] --json -- <worker-cmd...>
     ```
     `legion exec` enforces the configured per-provider binary allowlist (`[exec.allowed_binaries]`), claims the dispatch atomically (single-use), auto-renews any backing lease on a heartbeat, reaps the full process group on timeout/`SIGINT`/`SIGTERM`, and automatically records `ERROR`/`STALL_RETRY`/`CANCELLED` telemetry (exit `6` on worker failure/timeout/interrupt; exit `0` defaults to `--on-zero defer`, transitioning any lease to `pending_poll_release` and waiting for post-review `legion record --dispatch-id <id>`).
   - For native harness subagents (not wrapped by `legion exec`), extend long-running workers (`>1800s`) with `legion lease renew --lease-id <id>`; on abort, release immediately with `legion lease cancel --lease-id <id> --reason <str>`.
3. **Calibrated System One Decisions (`legion decide` / `legion calibrate`, `roles.legion_decision_client`):**
   ```bash
   # Calibrate offline from >= 100 labeled JSONL traces (computes 10-bin ECE <= 0.05, Brier, cutoffs)
   legion calibrate --traces traces.jsonl --route-id <rid> --questions questions.json --out-dir lockfiles/ --json

   # Run a lockfile-gated System One decision batch (noul / choice / score) via google/gemini-decision-2
   legion decide --route-id <rid> --questions questions.json --state state.json \
     --lockfile lockfiles/calibration.<rid>.google_gemini-decision-2-20261215.json \
     --sensitivity <nonsensitive|in_house|local_only> --json
   ```
   - `legion decide` uses `FailoverDecisionClient` (`google_direct_then_openrouter`, controlled by `GEMINI_API_ROUTING_MODE=direct_first|direct_only|openrouter_only`): calls Google's direct `POST https://generativelanguage.googleapis.com/v1beta/decisions` (`GEMINI_API_KEY`, fallback `GOOGLE_API_KEY`, model `gemini-decision-2`) first and fails over to OpenRouter `POST /api/v1/decisions` (`provider.data_collection = "deny"`) only on missing Google key, `402`/`429`/`RESOURCE_EXHAUSTED`, `5xx`/timeout/transport errors, or `404`. It hard-rejects `sensitivity == "local_only"` (exit `3`) before reading keys or touching the network, verifies `(route_id, question_prompt_hash, model_version_id)` calibration lockfile parity across both transports, applies primitive-specific confidence gates (`noul` 3-band; `choice` 2-band + mandatory `"other"` abstention; `score` confidence floor), logs bounded JSONL telemetry (`provider_surface`, `model_version_id`, `failover_reason`) without secrets/raw state, and forbids silent fallback. Use `--raw` (mutually exclusive with `--lockfile`) strictly for uncalibrated trace collection (`calibrated: false`).
4. **Gemini Transport Precedence (`google/gemini-*` Models Only — Multi-Provider Selection Unchanged):**
   - Multi-provider selection is unchanged: `PRIME` (`intellect-4`) remains first for eligible `nonsensitive` implementation tasks, and Codex (OpenAI account quota) and Antigravity (`agy` Google account quota) remain equal quota-balanced peers governed by `legion route` pace-ratio scoring and cross-family review rules.
   - Whenever provider/role selection resolves to a `google/gemini-*` model, transport follows `google_direct_then_openrouter` (with `agy` first for covered harness slots):
     1. **Tier 1 — `agy` Account Quota (`agy_harness`):** Use the Antigravity harness when invoking an `agy`-covered model inside the harness and `agy` quota is available.
     2. **Tier 2 — Direct Google Gemini API (`google_direct`):** For any `google/gemini-*` model not covered by `agy` quota—or any programmatic HTTP/API call (ETL, evals, judges, `legion decide`, standalone scripts)—call Google's direct API (`GEMINI_API_KEY`, fallback `GOOGLE_API_KEY`) first, stripping the `google/` prefix (`google/gemini-3.8-flash` -> `gemini-3.8-flash`), enforcing `responseSchema` for structured outputs, and preserving thinking/effort settings.
     3. **Tier 3 — OpenRouter Failover Only (`openrouter_fallback`):** Fail over to OpenRouter (`OPENROUTER_API_KEY`, keeping `google/<slug>`, enforcing `provider.data_collection = "deny"` and `provider.require_parameters = true` with `response_format`) **only** on missing Google API key, `HTTP 402`/`429`/`RESOURCE_EXHAUSTED`, `HTTP 5xx`/timeout/transport errors, or `HTTP 404` (endpoint/model not offered on Google direct). **Never** fail over on `HTTP 400`, `401`/`403`, schema errors, or `sensitivity == "local_only"` (fail closed). Override with `GEMINI_API_ROUTING_MODE=direct_first|direct_only|openrouter_only` for testing.

## 2. Model Evaluation & 8-Role Allocation Matrix

| Model (`roles.toml` / Harness) | OpenRouter $/1M (In/Out) | Strengths & Failure Risks | Assigned Legion Responsibilities |
|---|---|---|---|
| **PRIME / INTELLECT-4** (`intellect-4` via `prime-agent`) | `$0.00 / $0.00` (External CLI) | Zero marginal cost; 15-turn `--autonomous-gate` worktree loop; zero trunk context burn. *Risks:* external egress, requires committed `HEAD` & host network, can game unlocked gates. | **Primary & Secondary Implementer** (`nonsensitive` only), mechanical refactors, synthetic fixture/simulator builders. |
| **Gemini Carbon** (`google/gemini-4-carbon` / `Carbon High`) | `$4.00 / $20.00` | Best long-range discourse & multi-file invariant synthesis (`0.914` recall). *Risk:* expensive thinking tokens on routine edits. | **Principal Architect** (Gemini/hybrid), **Cold Code Reviewer** (reviewing Codex/`PRIME`), **Adversarial Reviewer** (`High`/`XHigh`). |
| **Gemini Neon** (`google/gemini-4-neon` / `Neon High`) | `$3.00 / $15.00` | Strongest multi-stage tool orchestration, warm KV-cache trunk stability, clean integration discipline (`25%` cheaper than Carbon). | **Orchestrator** (Gemini/hybrid), **Integration & Release Engineer**, complex **Primary Implementer** (`in_house`). |
| **Gemini Helium / Hydrogen** (`Helium` / `gemini-4-hydrogen`) | `$1.50 / $7.50` (Hydrogen) | Fast in-house Antigravity subagent workhorses; Hydrogen available on all plan tiers. *Risk:* shallower cross-module architectural reasoning. | **In-House Primary/Secondary Workers**, **Blind Test Designer** (`standard`), doc/schema extraction, #1 fallback when `PRIME` is blocked. |
| **GPT Astra** (`openai/gpt-6.3-astra`) | `$8.00 / $40.00` (`no temp`) | Heavyweight formal state-machine, concurrency, and adversarial falsification reasoning. *Risk:* `4x` Sol cost; never use as chatty trunk. | **Principal Architect** (Codex/escalations) & **Cross-Family Adversarial Reviewer** (`xhigh`) auditing Gemini/`PRIME` milestones. |
| **GPT Sol** (`openai/gpt-6.2-sol`) | `$2.00 / $10.00` (`no temp`) | High-efficiency frontier coder & strict structured-output reviewer (`50%` cheaper than Carbon). Paired with `gpt-6.1-terra` (`$1/$5`) at `low` effort. | **Orchestrator** (Codex), **Primary Implementer** (`in_house`), **Blind Test Designer**, **Cross-Family Code Reviewer** for Gemini/`PRIME`. |
| **GPT Luna** (`openai/gpt-6-luna`) | `$0.10 / $0.50` (`no temp`) | `20x` cheaper than Sol with `1.05M` ctx, tools & strict schemas. *Risk:* misses deep multi-file invariants without explicit specs. | **In-House Secondary Worker** (Codex), boilerplate/fixture tasks, ultra-cheap `in_house` fallback when `PRIME` is disallowed. |

### Role-to-Slot Routing & Automatic Fallback Ladder

| Logical Role | `roles.toml` Slot | `nonsensitive` Hybrid Default | `in_house` (Gemini / Codex) | Fallback on Outage, Sandbox Block, or Quota Exhaustion |
|---|---|---|---|---|
| **1. Orchestrator** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Compact via `STATE.json` + handoff -> resume on `GPT-6.2-Sol` or `Helium (Medium)` (`lightweight`) |
| **2. Principal Architect** | `legion_architect` | `Gemini Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `GPT-6.3-Astra` <-> `Carbon (High)` -> `Claude Opus 5.5` (`high_fidelity_extraction`) |
| **3. Primary Implementer** | `legion_prime_worker` / `inhouse` | `PRIME (intellect-4)` | `Helium (Medium)` / `GPT-6.2-Sol` | `PRIME` blocked/2-strike -> `GPT-6.2-Sol` or `Neon (Medium)` in fresh worktree |
| **4. Secondary Workers** | `legion_prime_worker` / `secondary` | `PRIME (intellect-4)` | `Hydrogen (Medium)` / `GPT-6-Luna` | `PRIME` unavailable -> `GPT-6-Luna` (`$0.10/$0.50`) or `Gemini Hydrogen (Medium)` |
| **5. Blind Test Designer** | `legion_test_designer` | `GPT-6.2-Sol` or `Helium (Medium)` | `Helium (Medium)` / `GPT-6.2-Sol` | Swap family from implementer (`Sol` <-> `Helium (Medium)` <-> `gpt-6.1-terra`) |
| **6. Code Reviewer** | `legion_code_reviewer` | Cross-family (`Sol` / `Neon (Medium)`) | `Neon (Medium)` / `GPT-6.2-Sol` | Single-vendor `standard`: cold `Neon (Medium)`; escalate to `Carbon (High)` only on `high-assurance` / 2-strike |
| **7. Adversarial Reviewer** | `legion_adversarial_reviewer` | `GPT-6.3-Astra` or `Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `Claude Opus 5.5` (`adversarial_auditor`) or cold `Carbon`/`Neon (XHigh)` |
| **8. Integration & Release** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Same-trunk orchestrator executes serial `patch.sh` + `Gate G2` |

- **Explicit Subagent & `codex-runner` Step-Down Rule:**
  - **Antigravity (`invoke_subagent`):** Always pass `Model` explicitly from `roles.toml`'s `harness_alias`—never leave `Model="inherit"` on workers or test designers, and never promote routine `standard` slice reviews to `Gemini Carbon (High)`.
  - **Codex (`codex-runner`):** Always pass `--model` (bare OpenAI slug without `openai/`, e.g. `gpt-6.2-sol`, `gpt-6-luna`, `gpt-6.3-astra`) and `--effort` explicitly—omitting `--model` falls back to the local Codex CLI default (often `gpt-6.3-astra`), burning frontier quota on routine slices.

## 3. Risk-Based Testing Strategy & Anti-Slop Rules

Match test technique to failure physics rather than line-coverage vanity targets:

- **Core Behavioral & Boundary Unit Tests (Every Slice):** Public contract inputs, state-machine transitions, off-by-one/empty/max boundaries, and explicit error variants.
- **Property-Based, Differential & Contract Tests (`standard` / `high-assurance`):** Invariant preservation under randomized action sequences (`hypothesis` / `proptest`), serializer round-trips, differential checks against reference models, and wire/schema contract locks.
- **Simulators, Replay, Concurrency & Fault Injection (`high-assurance`):** Deterministic clock/network simulators, recorded event-trace replay, loom/thread-interleaving stress, disk-full/timeout/corrupt-frame injection, bounded-memory exhaustion checks, and soak runs.
- **Defect -> Regression Rule:** Every confirmed review or runtime defect must become a deterministic failing-then-passing regression test (`PYTHONHASHSEED=0` / fixed seed).
- **Banned LLM Test Anti-Patterns (Reject in Code Review):** *(1)* Brittle exact-prose assertions on human error messages (assert error codes/types); *(2)* Tautological tests copying the implementation formula; *(3)* Over-mocking internal collaborators (`Protocol` fakes at I/O edges only); *(4)* Testing private helpers instead of observable behavior; *(5)* Meaningless `%` coverage padding; *(6)* Giant unreviewed snapshot dumps; *(7)* Vacuous assertions (`assert res is not None`, `0 == 0` on empty fixtures); *(8)* 20 near-identical parameterized clones; *(9)* Bloated E2E UI/network suites testing pure domain logic.

## 4. Two-Tier Automated Quality Gates

1. **Gate `G1` — Fast Per-Slice Worktree Gate (`<= 30s`, runs inside every worker loop & post-apply):**
   - Formatting (`ruff format --check` / `cargo fmt --check`), lint (`ruff check` / `cargo clippy -- -D warnings`), compilation & strict typecheck (`mypy --strict` / `tsc --noEmit`), slice behavioral + regression tests, and deterministic diff guard (`git diff --check` + zero edits outside `owned_paths`).
2. **Gate `G2` — Expensive Milestone & Pre-Release Gate:**
   - Lockfile & dependency integrity (`uv lock --check` / `cargo deny`), full integration/property/concurrency/fault suites, benchmark & memory-ceiling comparison against `SPEC.md` budgets, state/usage schema & egress check, ADR compliance, and cold `legion_adversarial_reviewer` sign-off.

## 5. KV-Cache Efficiency, Campaign Semaphores & Two-Tier Git Worktrees

- **Cache & Sandbox Hygiene:** Keep the Orchestrator on **one fixed model and effort tier** for the entire session; delegate multi-turn file edits to isolated workers so noisy tool outputs never enter the trunk prefix. Pass `UV_CACHE_DIR=/tmp/uv-cache` (or shared `CARGO_TARGET_DIR`) in sandboxed gates so read-only home caches never block builds.
- **Tier 1 — Campaign Worktree & Attention Semaphore (`legion campaign`):** Run each concurrent project in its own campaign worktree + branch (`legion/<cid>`) branched from `main` or `HEAD`, backed by SQLite in `$XDG_STATE_HOME/legion/`:
  ```bash
  # Start campaign worktree, check active siblings & soft path-scope overlaps
  legion campaign start --repo . --base <main|HEAD> --id <cid> [--scope <path...>] --json
  # Inspect active/waiting campaigns across repos (reconciles git worktrees & merged branches)
  legion campaign list [--repo .] [--all] --json
  # Open attention semaphore on stop conditions (writes inbox.json; optional config hook)
  legion campaign signal --id <cid> --state <ready_for_merge|needs_input|blocked> \
    --summary "<reason>" --artifact "<path>" --json
  # Instant (<1ms) human inbox check for shell prompt / tmux status
  legion campaign inbox [--short]
  # Close semaphore, release path scope, and prune campaign worktree after merge
  legion campaign close --id <cid> [--remove-worktree] --json
  ```
  - **Auto-Close on Merge & Reconcile:** `legion campaign sync` (auto-run on `list`/`inbox`/`start`) checks `git worktree list --porcelain` and `git merge-base --is-ancestor <branch> <base>` so branches merged manually or via PR auto-close their semaphores instead of leaking.
  - **Notifications:** Core semaphore state lives in SQLite + atomically updated `$XDG_STATE_HOME/legion/inbox.json` (zero-dependency, SSH/headless-safe). An optional, off-by-default config hook (`[notifications] on_signal_cmd`) can invoke `notify-send`, `tmux display-message`, or a webhook on `signal` transitions.
  - **Standalone Git Fallback:** If `legion campaign` is unavailable, create the worktree via `git worktree add -b legion/<cid> ../<repo>-<cid> <base-ref>`, inspect siblings with `git worktree list --porcelain`, and record `attention` in `/.state/legion/<cid>/STATE.json`.
  - **Merge Serialization:** Before merging a finished campaign branch into `<base>`, verify `<base>` is up to date, rebase/merge serially, rerun `Gate G2`, then close and remove the worktree.
- **Pre-Flight `prime-runner` Probe (Once per Campaign Start):** Verify `(1) sensitivity == "nonsensitive"`, `(2) git rev-parse --verify HEAD` succeeds (commit initial scaffold first if unborn), and `(3) prime-agent --help` is reachable (run `prime-runner` `run.sh` outside network-isolated sandboxes only when `prime_allowed = true`). Cache `prime_status` in `STATE.json` so tasks never stall re-probing.
- **Tier 2 — Detached Worker Worktrees (`prime-runner` & Native Workers, inside Campaign Worktree):**
  1. Snapshot dirty files in the campaign worktree before starting (`git status --porcelain -uall`); **never** reset, stash-drop, or overwrite pre-existing edits.
  2. Spawn each worker in a detached worktree at `BASE=$(git rev-parse HEAD)` (`run.sh '<G1 cmd>'`). Workers **never** commit, push, rebase, or nest delegations (`RLM_MAX_DEPTH=0`). Because `/.state/` is gitignored, paste required `SPEC.md` excerpts inline into worker prompts.
  3. Extract **only** reviewed, owned repo-relative file paths via `patch.sh "$JOB" <approved-files...>` (rejects unexpected worker commits, directory wildcards, destination overlaps, and locked `tests/` tampering).
  4. Apply serially (`git apply --check "$JOB/review.patch" && git apply "$JOB/review.patch"`), rerun `Gate G1` in the campaign worktree, remove the detached worker worktree (`git worktree remove --force "$JOB/wt"`), and create small atomic local commits on `legion/<cid>` when authorized.
  5. **Hard Authorization Split:** Local branch edits/commits are distinct from `git push`, tag creation, package publishing, or deployment—**never** push or publish without explicit per-action user authorization.
