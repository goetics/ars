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
   - **Forbidden Bypasses Inside Legion:** Do **not** invoke raw worker CLIs directly or use native `invoke_subagent` / `run_workflow` for Legion slice workers or reviewers — even when parent and child share a family (`agy` -> `agy`). Reserve `legion exec` only for non-worker custom CLIs (`local_only` or specialized tools). If a dispatch is aborted before execution, release immediately with `legion lease cancel --lease-id <id> --reason <str>`.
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

## 2. Role-to-Slot Dispatch Rules

[models/roles.toml](../models/roles.toml) is the sole authority for model slugs, prices, and fallbacks. Apply the sensitivity and quota gates above before dispatch. For `local_only`, use `local_bounded`.

| Logical Role | Slot under `roles` | Dispatch Rule |
|---|---|---|
| Orchestrator | `legion_orchestrator` | Keep the trunk model and effort fixed. Resume from `STATE.json` and the handoff. |
| Principal Architect | `legion_architect` | Resolve boundaries, ADRs, and Strike 2 escalations. |
| Primary Implementer | `legion_prime_worker` or `legion_inhouse_worker` | Use PRIME only for eligible `nonsensitive` work. Use the in-house slot when PRIME is excluded or unavailable. |
| Secondary Worker | `legion_prime_worker` or `legion_secondary_worker` | Apply the same PRIME eligibility rule to bounded refactors, boilerplate, and fixtures. |
| Blind Test Designer | `legion_test_designer` | Supply only the contract stubs and behavioral requirements in a cold context. |
| Code Reviewer | `legion_code_reviewer` | Review each required slice in a cold context with the tier's independence rules. |
| Adversarial Reviewer | `legion_adversarial_reviewer` | Require cross-family review at milestones and release. |
| Integration & Release | `legion_orchestrator` | Integrate serially on the trunk and run `Gate G2`. |

- **Explicit Model & Effort Binding Rule:**
  - Step down explicitly from the trunk to the routed worker slot. Bind Antigravity (`agy`) to its `Model` alias and Codex (`codex`) to its `--model` slug. Use the runner's dispatch binding for both, including same-family dispatches.
  - Always bind `legion worker run` to `--dispatch-id <id>` from `legion route` so `(provider, model, effort)` are resolved deterministically from `roles.toml` (auto-stripping `openai/` for `codex` and `google/` for `agy`) and never fall back to local CLI defaults.
  - Never promote routine `standard` slice reviews to high effort or bypass `legion worker run` via raw worker CLIs or native `invoke_subagent`.

## 3. Risk-Based Testing Strategy & Anti-Slop Rules

Match test technique to failure physics rather than line-coverage vanity targets:

- **Core Behavioral & Boundary Unit Tests (Every Slice):** Public contract inputs, state-machine transitions, off-by-one/empty/max boundaries, and explicit error variants.
- **Property-Based, Differential & Contract Tests (`standard` / `high-assurance`):** Invariant preservation under randomized action sequences (`hypothesis` / `proptest`), serializer round-trips, differential checks against reference models, and wire/schema contract locks.
- **Simulators, Replay, Concurrency & Fault Injection (`high-assurance`):** Deterministic clock/network simulators, recorded event-trace replay, loom/thread-interleaving stress, disk-full/timeout/corrupt-frame injection, bounded-memory exhaustion checks, and soak runs.
- **Select tests by failure mechanism:**
  - **Wire/schema compatibility:** Exercise the real contract or an old-reader fixture against the new output.
  - **Assertion sensitivity:** Verify a known-good control passes and a plausible-wrong mutant or variant reaches and fails the intended invariant assertion.
  - **Stateful or consequential writes:** Replay a saved sequence. Simulate a crash immediately after commit and retry, or deliver the same request twice. Verify the write takes effect only once.
  - **Partial acquisition or cancellation:** Fail acquisition of the second resource or cancel mid-flight. Verify acquired resources are released and started tasks are joined.
- **Defect -> Regression Rule:** For every reproducible defect, replay a deterministic regression test that fails before the fix and passes afterward (`PYTHONHASHSEED=0` / fixed seed). For intermittent or flaky failures, retain the raw signal, environment, and unresolved risk. Do not fabricate a deterministic test.
- **Banned LLM Test Anti-Patterns (Reject in Code Review):** *(1)* Exact error-message assertions unless exact text is the declared public contract (otherwise assert error codes/types); *(2)* Tautological tests copying the implementation formula; *(3)* Over-mocking internal collaborators (`Protocol` fakes at I/O edges only); *(4)* Testing private helpers instead of observable behavior; *(5)* Meaningless `%` coverage padding; *(6)* Giant unreviewed snapshot dumps; *(7)* Vacuous assertions (`assert res is not None`, `0 == 0` on empty fixtures); *(8)* 20 near-identical parameterized clones; *(9)* Bloated E2E UI/network suites testing pure domain logic.

## 4. Two-Tier Automated Quality Gates

1. **Gate `G1` — Fast Per-Slice Worktree Gate (local latency target `<= 30s`, runs inside every worker loop & post-apply):**
   - If a required check exceeds the target, name the slower check and its blocking point explicitly in `PLAN.md`. For example, require the full typecheck to pass before patch extraction.
   - Formatting (`ruff format --check` / `cargo fmt --check`), lint (`ruff check` / `cargo clippy -- -D warnings`), compilation & strict typecheck (`mypy --strict` / `tsc --noEmit`), slice behavioral + regression tests, and deterministic diff guard (`git diff --check` + zero edits outside `owned_paths`).
2. **Gate `G2` — Expensive Milestone & Pre-Release Gate:**
   - Lockfile & dependency integrity (`uv lock --check` / `cargo deny`), full integration/property/concurrency/fault suites, benchmark & memory-ceiling comparison against `SPEC.md` budgets, state/usage schema & egress check, ADR compliance, and cold `legion_adversarial_reviewer` sign-off.

## 5. KV-Cache Efficiency, Campaign Semaphores & Two-Tier Git Worktrees

- **Cache, Scratch & Sandbox Hygiene:** Keep the Orchestrator on **one fixed model and effort tier** for the entire session; delegate multi-turn file edits to isolated workers so noisy tool outputs never enter the trunk prefix. Use `legion wt create` (same-mount `../.wt/<repo>-<stamp>`) so `UV_CACHE_DIR` stays on the same filesystem (`../.wt/.uv-cache` when remapped) instead of `/tmp`. Configure `[paths].scratch_dir` (and optional longest-prefix `[paths.overrides]` in `config.toml`, or `LEGION_SCRATCH_DIR` env override; configured via `legion install --scratch-dir <dir>` and inspected via `legion config scratch` / `legion doctor`) so `.wt-env` and worker subprocesses export `LEGION_SCRATCH_DIR` and `TMPDIR=<scratch_dir>/tmp` off small `tmpfs` `/tmp` mounts (falling back to system temp when unset or sandbox-restricted).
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
  - **Standalone worker delegation:** Use `legion run --harness <prime|codex|claude|omp>` for single-worker runs outside full `legion worker run` dispatch jobs; `legion run` injects `.wt-env`, `RLM_MAX_DEPTH=0`, `/dev/null` stdin, deterministic logs under `../.wt/.logs/`, and outer `--gate` verification while leaving the worktree intact for review.
- **Tier 1 — Campaign worktree.** Inspect siblings with `legion wt list` (or `git worktree list --porcelain`) and compare declared scopes. Create the campaign worktree with `WT_DIR=$(legion wt create --stamp <cid> --branch-prefix legion)` and run the orchestrator in `$WT_DIR`.
  - Record `attention` (`ready_for_merge`, `needs_input` or `blocked`) and the handoff in `/.state/legion/<cid>/STATE.json`. Serialize merges against the updated base, rerun `Gate G2`, clear attention, and clean up with `legion wt teardown <cid> --prune-merged`.
- **Pre-Flight `prime-agent` Probe (Once per Campaign Start):** Verify `(1) sensitivity == "nonsensitive"`, `(2) git rev-parse --verify HEAD` succeeds (commit initial scaffold first if unborn), and `(3) prime-agent --help` is reachable (run `legion worker run --provider prime` outside network-isolated sandboxes only when `prime_allowed = true`). Cache `prime_status` in `STATE.json` so tasks never stall re-probing.
- **Tier 2 — Detached Worker Worktrees (`legion worker run` & `legion worktree`):**
  1. Snapshot dirty files in the campaign worktree before starting (`git status --porcelain -uall`); **never** reset, stash-drop, or overwrite pre-existing edits.
  2. Dispatch **all** workers and reviewers through `legion worker run --provider {prime,codex,agy} --mode {implement,review} --dispatch-id <id> --repo . --owned <p>... --locked-test <p>... --json` (which creates an isolated worktree + external `meta/policy.json`, enforces nested-worker/sandbox guards, heartbeats leases, reaps the full process group, records `meta/exit` + `usage.json`, parses JSON token usage onto the dispatch, and runs `legion worktree check` automatically; exit `0` = clean, `1` = policy violation with worktree preserved, `6` = exec/timeout failure). Because `/.state/` is gitignored, paste required `SPEC.md` excerpts inline into worker prompts.
  3. Extract a verified patch via `legion worktree patch --job-dir <job_dir> [--allow-advanced-head] --json`. It re-verifies `meta/exit == 0`, `worker HEAD == base`, full worktree scope/locked-tests/protected-paths/modes, skip/test-env ratchets, destination cleanliness, and `git apply --check`.
  4. Apply serially (`git apply "$PATCH"`), rerun `Gate G1` in the campaign worktree (verifying expected test discovery and zero new skips), clean up via `legion worktree clean --job-dir <job_dir>`, call `legion record --event attempt --dispatch-id <id>` (auto-filling tokens/cost/duration), and create small atomic local commits on `legion/<cid>` when authorized.
  5. **Hard Authorization Split:** Local branch edits/commits are distinct from `git push`, tag creation, package publishing, or deployment—**never** push or publish without explicit per-action user authorization.
