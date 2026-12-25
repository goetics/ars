# Legion: Quota Routing (`legion` CLI), Quality Gates, Testing & Git Integration

Delegate all provider quota polling, hard-constraint filtering, pace-ratio scoring, in-flight lease tracking, and optional external-CLI execution wrapping to the standalone `goetics/legion` CLI (`legion quota`, `legion route`, `legion exec`, `legion lease`). Read alongside [models/roles.toml](../models/roles.toml).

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

## 5. KV-Cache Efficiency & Git Detached-Worktree Protocol

- **Cache & Sandbox Hygiene:** Keep the Orchestrator on **one fixed model and effort tier** for the entire session; delegate multi-turn file edits to isolated workers so noisy tool outputs never enter the trunk prefix. Pass `UV_CACHE_DIR=/tmp/uv-cache` (or shared `CARGO_TARGET_DIR`) in sandboxed gates so read-only home caches never block builds.
- **Pre-Flight `prime-runner` Probe (Once at Session Start):** Verify `(1) sensitivity == "nonsensitive"`, `(2) git rev-parse --verify HEAD` succeeds (commit initial scaffold first if unborn), and `(3) prime-agent --help` is reachable (run `prime-runner` `run.sh` outside network-isolated sandboxes only when `prime_allowed = true`). Cache `prime_status` in `STATE.json` so tasks never stall re-probing.
- **Detached Worktree Lifecycle (`prime-runner` & Native Workers):**
  1. Snapshot dirty user files before starting (`git status --porcelain -uall`); **never** reset, stash-drop, or overwrite pre-existing user edits.
  2. Spawn each worker in a detached worktree at `BASE=$(git rev-parse HEAD)` (`run.sh '<G1 cmd>'`). Workers **never** commit, push, rebase, or nest delegations (`RLM_MAX_DEPTH=0`).
  3. Extract **only** reviewed, owned repo-relative file paths via `patch.sh "$JOB" <approved-files...>` (rejects unexpected worker commits, directory wildcards, destination overlaps, and locked `tests/` tampering).
  4. Apply serially (`git apply --check "$JOB/review.patch" && git apply "$JOB/review.patch"`), rerun `Gate G1` in destination, remove the detached worktree (`git worktree remove --force "$JOB/wt"`), and create small atomic local checkpoint commits **only** when local commits are authorized.
  5. **Hard Authorization Split:** Local branch edits/commits are distinct from `git push`, tag creation, package publishing, or deployment—**never** push or publish without explicit per-action user authorization.
