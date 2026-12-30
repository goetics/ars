# Legion: Quota Routing (`legion` CLI), Quality Gates, Testing & Git Integration

Delegate provider quota polling, hard-constraint filtering, pace-ratio scoring, in-flight lease tracking, and external-CLI wrapping to the standalone `goetics/legion` CLI (`legion quota`, `route`, `exec`, `lease`). Read alongside [models/roles.toml](../models/roles.toml).

## 1. Deterministic Routing via `legion` CLI (Sensitivity Gate First)

Every Legion campaign locks `sensitivity` (`nonsensitive | in_house | local_only`) and `assurance_tier` in `STATE.json` before Turn 1. Never hand-pick cloud providers or estimate quota in prose:

1. **Inspect live/cached quota:** `legion quota --sensitivity <tier> --json` (skips cloud polls when `local_only`; enforces 3-failure circuit breaker and stale fallback).
2. **Route & acquire in-flight lease before every worker dispatch:**
   ```bash
   legion route --campaign-id <cid> --task-id <tid> --attempt-id <aid> \
     --kind <IMPLEMENTATION|ADVERSARIAL_REVIEW|CODE_REVIEW|TEST_DESIGN|ARCHITECTURE> \
     --sensitivity <nonsensitive|in_house|local_only> --assurance-tier <tier> \
     [--profile <name>] [--author-dispatch-id <id> | --author-model <id>] [--explain] [--json]
   ```
   - `legion route` enforces positive `[approvals]` (unapproved providers/models/deployments are ineligible by default), `[adapters.<name>]` enablement & `requires_shell` (headless `agy` is excluded from shell-requiring `IMPLEMENTATION`), `PRIME` `max_concurrent_sessions` + reactive 429 cooldowns, 4-stage variant/version failover within `[variant_floor, variant_ceiling]`, composable 3-valued (`same | different | unknown`) provenance/review-independence predicates (blocking shared lineage like `intellect-4` vs. `deepseek-*`), named operating profiles (`legion profiles list`), 15% weekly reserve floor, and atomic SQLite leases. Use `legion sessions` / `legion doctor` / `legion install` to inspect or configure adapters.
   - Always review in a fresh cold context without builder history. Require cross-family + non-shared lineage independence for `ADVERSARIAL_REVIEW`, `high-assurance` `CODE_REVIEW`, and LLM-judge audits; prefer verified cross-lineage diversity elsewhere. Pass `--author-dispatch-id` or `--author-model` for reviews. A provider alone cannot establish independence. If the sensitivity policy blocks egress, keep the task within the allowed boundary.
   - Exit `0`: dispatch the returned `(provider, model, harness_alias, effort)` and retain `dispatch_id` (always returned for non-dry-run selections, including `PRIME`/`LOCAL`) and `lease_id` (metered cloud providers only). Exit `3`: hard-constraint exclusion or review deadlock — **never** relax cross-provider independence; wait or escalate. Exit `4`: quota unavailable.
   - **Mandatory Unified Runner (`legion worker run --dispatch-id <id>`):** Dispatch **every** Legion worker, blind test designer, and cold/adversarial reviewer across `prime`, `codex`, and `agy` — including same-family `agy` -> `agy` — through `legion worker run`:
     ```bash
     legion worker run --provider <prime|codex|agy> --mode <implement|review> \
       --dispatch-id <id> --repo . [--owned <p>...] [--locked-test <p>...] \
       [--gate '<Gate G1>'] [--timeout-sec <n>] --json <<'LEGION_TASK'
     ...self-contained task prompt...
     LEGION_TASK
     ```
     `legion worker run --dispatch-id <id>` rechecks live policy against the saved routing context, claims the dispatch atomically (single-use), verifies the binary allowlist, binds the routed model, defaults to the routed effort, heartbeats any backing lease, enforces nested-worker/sandbox guards and `legion worktree check`, parses structured JSON token/cost usage from `codex`, `agy`, and `prime-agent` stdout into `usage.json` and the `dispatches` table, writes a clean `report.txt`, and automatically records `ERROR`/`STALL_RETRY` telemetry on failure/timeout (exit `6`). On exit `0` (default `--on-zero defer`), any backing lease transitions to `pending_poll_release` and subsequent `legion record --event attempt --dispatch-id <id>` auto-fills all token/cost/duration metrics.
   - **Forbidden Bypasses Inside Legion:** Do **not** use bare `prime-runner` (`run.sh`/`patch.sh`), bare `codex-runner`, or native `invoke_subagent` / `run_workflow` for Legion slice workers or reviewers — even when parent and child share a family (`agy` -> `agy`). Reserve `legion exec` only for non-worker custom CLIs (`local_only` or specialized tools). If a dispatch is aborted before execution, release immediately with `legion lease cancel --lease-id <id> --reason <str>`.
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
     2. **Tier 2 — Direct Google Gemini API (`google_direct`):** For any `google/gemini-*` model not covered by `agy` quota—or any programmatic HTTP/API call (ETL, evals, judges, `legion decide`, standalone scripts)—call Google's direct API (`GEMINI_API_KEY`, fallback `GOOGLE_API_KEY`) first, stripping the `google/` prefix (`google/gemini-3.8-flash` -> `gemini-3.8-flash`), using `responseSchema` for structured generation and the native decision payload for `/decisions`, and preserving thinking/effort settings.
     3. **Tier 3 — OpenRouter Failover Only (`openrouter_fallback`):** Fail over to OpenRouter (`OPENROUTER_API_KEY`, keeping `google/<slug>`, enforcing `provider.data_collection = "deny"` and `provider.require_parameters = true` with `response_format`) **only** on missing Google API key, `HTTP 402`/`429`/`RESOURCE_EXHAUSTED`, `HTTP 5xx`/timeout/transport errors, or `HTTP 404` (endpoint/model not offered on Google direct). **Never** fail over on `HTTP 400`, `401`/`403`, schema errors, or `sensitivity == "local_only"` (fail closed). Override with `GEMINI_API_ROUTING_MODE=direct_first|direct_only|openrouter_only` for testing.

## 2. Model Evaluation & 8-Role Allocation Matrix

Use [models/roles.toml](../models/roles.toml) for all OpenRouter prices.

| Model (`roles.toml` / Harness) | Strengths & Failure Risks | Assigned Legion Responsibilities |
|---|---|---|
| **PRIME / INTELLECT-4** (`intellect-4` via `prime-agent`) | Zero marginal cost; 15-turn `--autonomous-gate` worktree loop; zero trunk context burn. *Risks:* external egress, requires committed `HEAD` & host network, can game unlocked gates. | **Primary & Secondary Implementer** (`nonsensitive` only), mechanical refactors, synthetic fixture/simulator builders. |
| **Gemini Carbon** (`google/gemini-4-carbon` / `Carbon High`) | Best long-range discourse & multi-file invariant synthesis (`0.914` recall). *Risk:* expensive thinking tokens on routine edits. | **Principal Architect** (Gemini/hybrid), **Cold Code Reviewer** (reviewing Codex/`PRIME`), **Adversarial Reviewer** (`High`/`XHigh`). |
| **Gemini Neon** (`google/gemini-4-neon` / `Neon High`) | Strongest multi-stage tool orchestration, warm KV-cache trunk stability, clean integration discipline. | **Orchestrator** (Gemini/hybrid), **Integration & Release Engineer**, complex **Primary Implementer** (`in_house`). |
| **Gemini Helium / Hydrogen** (`Helium` / `gemini-4-hydrogen`) | Fast in-house Antigravity subagent workhorses; Hydrogen available on all plan tiers. *Risk:* shallower cross-module architectural reasoning. | **In-House Primary/Secondary Workers**, **Blind Test Designer** (`standard`), doc/schema extraction, #1 fallback when `PRIME` is blocked. |
| **GPT Astra** (`openai/gpt-6.3-astra`, omit `temperature`) | Heavyweight formal state-machine, concurrency, and adversarial falsification reasoning. *Risk:* high cost; never use as chatty trunk. | **Principal Architect** (Codex/escalations) & **Cross-Family Adversarial Reviewer** (`xhigh`) auditing Gemini/`PRIME` milestones. |
| **GPT Sol** (`openai/gpt-6.2-sol`, omit `temperature`) | High-efficiency frontier coder & strict structured-output reviewer. Paired with `gpt-6.1-terra` at `low` effort. | **Orchestrator** (Codex), **Primary Implementer** (`in_house`), **Blind Test Designer**, **Cross-Family Code Reviewer** for Gemini/`PRIME`. |
| **GPT Luna** (`openai/gpt-6-luna`, omit `temperature`) | Low cost with `1.05M` ctx, tools & strict schemas. *Risk:* misses deep multi-file invariants without explicit specs. | **In-House Secondary Worker** (Codex), boilerplate/fixture tasks, ultra-cheap `in_house` fallback when `PRIME` is disallowed. |

### Role-to-Slot Routing & Automatic Fallback Ladder

| Logical Role | `roles.toml` Slot | `nonsensitive` Hybrid Default | `in_house` (Gemini / Codex) | Fallback on Outage, Sandbox Block, or Quota Exhaustion |
|---|---|---|---|---|
| **1. Orchestrator** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Compact via `STATE.json` + handoff -> resume on `GPT-6.2-Sol` or `Helium (Medium)` (`lightweight`) |
| **2. Principal Architect** | `legion_architect` | `Gemini Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `GPT-6.3-Astra` <-> `Carbon (High)` -> `Claude Opus 5.5` (`high_fidelity_extraction`) |
| **3. Primary Implementer** | `legion_prime_worker` / `inhouse` | `PRIME (intellect-4)` | `Helium (Medium)` / `GPT-6.2-Sol` | `PRIME` blocked/2-strike -> `GPT-6.2-Sol` or `Neon (Medium)` in fresh worktree |
| **4. Secondary Workers** | `legion_prime_worker` / `secondary` | `PRIME (intellect-4)` | `Hydrogen (Medium)` / `GPT-6-Luna` | `PRIME` unavailable -> `GPT-6-Luna` or `Gemini Hydrogen (Medium)` |
| **5. Blind Test Designer** | `legion_test_designer` | `GPT-6.2-Sol` or `Helium (Medium)` | `Helium (Medium)` / `GPT-6.2-Sol` | Swap family from implementer (`Sol` <-> `Helium (Medium)` <-> `gpt-6.1-terra`) |
| **6. Code Reviewer** | `legion_code_reviewer` | Cross-family (`Sol` / `Neon (Medium)`) | `Neon (Medium)` / `GPT-6.2-Sol` | Single-vendor `standard`: cold `Neon (Medium)`; escalate to `Carbon (High)` only on `high-assurance` / 2-strike |
| **7. Adversarial Reviewer** | `legion_adversarial_reviewer` | `GPT-6.3-Astra` or `Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `Claude Opus 5.5` (`adversarial_auditor`) or cold `Carbon`/`Neon (XHigh)` |
| **8. Integration & Release** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Same-trunk orchestrator executes serial `legion worktree patch` + `Gate G2` |

- **Explicit Model & Effort Binding Rule:**
  - Always bind `legion worker run` to `--dispatch-id <id>` from `legion route` so `(provider, model, effort)` are resolved deterministically from `roles.toml` (auto-stripping `openai/` for `codex` and `google/` for `agy`) and never fall back to local CLI defaults (such as `gpt-6.3-astra` or unpinned frontier models on routine slices).
  - Never promote routine `standard` slice reviews to `Gemini Carbon (High)` or bypass `legion worker run` via native `invoke_subagent`, bare `codex-runner`, or bare `prime-runner`.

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

- **Cache & Sandbox Hygiene:** Keep the Orchestrator on **one fixed model and effort tier** for the entire session; delegate multi-turn file edits to isolated workers so noisy tool outputs never enter the trunk prefix. Use `legion wt create` (same-mount `../.wt/<repo>-<stamp>`) so `UV_CACHE_DIR` stays on the same filesystem (`../.wt/.uv-cache` when remapped) instead of `/tmp`.
- **Same-Mount Parallel Worktree & Runner Shim Lifecycle (`legion run` / `legion wt`):**
  ```bash
  # Discover available host harnesses (prime, codex, claude, omp)
  legion run shims

  # Execute a headless worker inside an isolated same-mount worktree with inner/outer gate
  legion run --harness <prime|codex|claude|omp> [--lease-id <id>] --stamp <stamp> \
    --gate 'make check' --json <<'TASK'
  ...self-contained task prompt...
  TASK

  # Inspect diff, verify offline, apply, and tear down cleanly
  legion wt diff <stamp> | git apply --3way
  make check
  legion wt teardown <stamp> --prune-merged
  ```
  - **No `/tmp` worktrees:** `tmpfs` breaks CoW/hardlinks and cross-device `uv` links; always create same-mount worktrees via `legion wt create` (or `legion run`, which creates/reuses `../.wt/<repo>-<stamp>` automatically).
  - **Never copy `.venv`:** Hard-rejected from allowlists; hydrate per worktree with `uv sync --frozen --offline` against a same-mount `UV_CACHE_DIR`.
  - **Gate patch landing on offline `make check`:** Land patches via `legion wt diff` + `git apply --3way` only after offline `make check` passes; dirty teardowns snapshot to `refs/wt-backup/<stamp>` for lossless recovery.
  - **Standalone worker delegation:** Use `legion run --harness prime` (replaces retired `prime-runner`) for single-worker runs outside full `legion worker run` dispatch jobs; `legion run` injects `.wt-env`, `RLM_MAX_DEPTH=0`, `/dev/null` stdin, deterministic logs under `../.wt/.logs/`, and outer `--gate` verification while leaving the worktree intact for review.
- **Tier 1 — Campaign worktree.** Inspect siblings with `legion wt list` (or `git worktree list --porcelain`) and compare declared scopes. Create the campaign worktree with `WT_DIR=$(legion wt create --stamp <cid> --branch-prefix legion)` and run the orchestrator in `$WT_DIR`.
  - Record `attention` (`ready_for_merge`, `needs_input` or `blocked`) and the handoff in `/.state/legion/<cid>/STATE.json`. Serialize merges against the updated base, rerun `Gate G2`, clear attention, and clean up with `legion wt teardown <cid> --prune-merged`.
- **Pre-Flight `prime-agent` Probe (Once per Campaign Start):** Verify `(1) sensitivity == "nonsensitive"`, `(2) git rev-parse --verify HEAD` succeeds (commit initial scaffold first if unborn), and `(3) prime-agent --help` is reachable (run `legion worker run --provider prime` outside network-isolated sandboxes only when `prime_allowed = true`). Cache `prime_status` in `STATE.json` so tasks never stall re-probing.
- **Tier 2 — Detached Worker Worktrees (`legion worker run` & `legion worktree`):**
  1. Snapshot dirty files in the campaign worktree before starting (`git status --porcelain -uall`); **never** reset, stash-drop, or overwrite pre-existing edits.
  2. Dispatch **all** workers and reviewers through `legion worker run --provider {prime,codex,agy} --mode {implement,review} --dispatch-id <id> --repo . --owned <p>... --locked-test <p>... --json` (which creates an isolated worktree + external `meta/policy.json`, enforces nested-worker/sandbox guards, heartbeats leases, reaps the full process group, records `meta/exit` + `usage.json`, parses JSON token usage onto the dispatch, and runs `legion worktree check` automatically; exit `0` = clean, `1` = policy violation with worktree preserved, `6` = exec/timeout failure). Because `/.state/` is gitignored, paste required `SPEC.md` excerpts inline into worker prompts.
  3. Extract a verified patch via `legion worktree patch --job-dir <job_dir> [--allow-advanced-head] --json`. It re-verifies `meta/exit == 0`, `worker HEAD == base`, full worktree scope/locked-tests/protected-paths/modes, skip/test-env ratchets, destination cleanliness, and `git apply --check`.
  4. Apply serially (`git apply "$PATCH"`), rerun `Gate G1` in the campaign worktree (verifying expected test discovery and zero new skips), clean up via `legion worktree clean --job-dir <job_dir>`, call `legion record --event attempt --dispatch-id <id>` (auto-filling tokens/cost/duration), and create small atomic local commits on `legion/<cid>` when authorized.
  5. **Hard Authorization Split:** Local branch edits/commits are distinct from `git push`, tag creation, package publishing, or deployment—**never** push or publish without explicit per-action user authorization.
