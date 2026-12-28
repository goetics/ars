# Legion: Quota Routing (`legion` CLI), Quality Gates, Testing & Git Integration

Delegate provider quota polling, hard-constraint filtering, pace-ratio scoring, in-flight lease tracking, and external-CLI wrapping to the standalone `goetics/legion` CLI (`legion quota`, `route`, `exec`, `lease`). Read [roles](../models/roles.toml) and [banlist](../models/banlist.toml) before model selection.

## 1. Deterministic Routing via Legion CLI (Sensitivity Gate First)

Every Legion campaign locks `sensitivity` (`nonsensitive | in_house | local_only`) and `assurance_tier` in `STATE.json` before Turn 1. Independently compare both tiers with the original trusted campaign authorization before resume, dispatch, integration and release. Hold missing or mismatched evidence, including valid but changed values. Never hand-pick cloud providers or estimate quota in prose:

1. **Inspect live/cached quota:** `legion quota --sensitivity <tier> --json` (skips cloud polls when `local_only`; enforces 3-failure circuit breaker and stale fallback).
2. **Route before every worker dispatch and acquire a lease for metered providers:**
   ```bash
   legion route --campaign-id <cid> --task-id <tid> --attempt-id <aid> \
     --kind <IMPLEMENTATION|ADVERSARIAL_REVIEW|CODE_REVIEW|TEST_DESIGN|ARCHITECTURE> \
     --sensitivity <nonsensitive|in_house|local_only> --assurance-tier <tier> \
     [--author-provider <google|openai|prime|openrouter|groq|opencode|local>] [--est-tokens <int>] [--exclude-prime] --json
   ```
   - `legion route` enforces: `local_only` -> `roles.local_bounded` (no cloud poll), `nonsensitive` `IMPLEMENTATION` -> `PRIME / intellect-4` first (unless `--exclude-prime`), cross-provider exclusion for `ADVERSARIAL_REVIEW` and `high-assurance` `CODE_REVIEW`, 15% weekly implementation reserve floor (`1500` bps), 350k-token OpenAI context guard, 88% Google 5h cliff (`8800` bps), pace-ratio $P_{wk}$ scoring, and atomic SQLite lease admission.
   - Review independence: canonical rule in [workflow.md §2](workflow.md#2-assurance-tiers-scale-process-to-blast-radius). Supply `--author-provider` for reviews and verify the selected family. This check also applies when the router allows same-family selection.
   - Exit `0`: dispatch the returned `(provider, model, harness_alias, effort)` and retain `dispatch_id` (always returned for non-dry-run selections, including Pi, `PRIME` and `LOCAL`) and `lease_id` (metered cloud providers only). Exit `3`: hard-constraint exclusion or review deadlock — **never** relax cross-provider independence; wait or escalate. Exit `4`: quota unavailable.
   - **Fallback:** On outage, sandbox block or quota exhaustion, reconcile the prior dispatch and lease. Hold unknown completion. Require a new authorized route and attempt ID with unchanged sensitivity, assurance and independence. Apply [strike limits](workflow.md#4-autonomous-vertical-slice-loop-and-retry-policy) to failed runs. A pre-dispatch exclusion is not a failed run.
   - **Admission:** Before launch or disclosure, verify a fresh, unused dispatch receipt and live lease where required. Match campaign, task, attempt, base, scope, exclusions, recipient, provider, execution surface, role, model, effort, sensitivity, assurance and independence against the locked assignment and approved catalog. Verify actual execution before accepting any result, including release sign-off. Persist the evidence and candidate digest. Changes invalidate affected gates and approvals. Reject missing, stale, downgraded or mismatched bindings. CLI flags alone cannot prove these checks.
   - **Local execution:** `legion worker run` supports `prime`, `codex`, `agy` and `pi`. For `local_only`, use an authorized local runtime through `legion exec` using `--dispatch-id <id>`. Require single-use binding to the approved local adapter and evidence of the actual role, model, effort, scope and independence. Enforce equivalent isolation, locks, gates, review and telemetry. Hold if any requirement is unavailable. Never substitute a cloud or external provider.
   - **Mandatory Unified Runner (`legion worker run --dispatch-id <id>`):** Dispatch **every** eligible provider worker, blind test designer, and cold/adversarial reviewer across `prime`, `codex`, `agy` and `pi` — including same-family `agy` -> `agy` — through `legion worker run`. Require `--dispatch-id` even where CLI syntax makes it optional. Prime supports implementation only and requires public scope. Do not use it for test design or review. Hold unsupported combinations. Use review mode for reviewers. Implementation requires explicit ownership, every applicable test lock and G1. Verify the full job policy against the assignment before launch and again before extraction.
     ```bash
     legion worker run --provider <prime|codex|agy|pi> --mode implement \
       --dispatch-id <id> --repo . --owned <p>... --locked-test <p>... \
       --gate '<Gate G1>' [--timeout-sec <n>] --json <<'LEGION_TASK'
     ...self-contained implementation task...
     LEGION_TASK
     ```
     Repeat path flags for every path. Omit test locks only for a verified empty set.

     `legion worker run --dispatch-id <id>` claims the dispatch atomically (single-use), verifies provider/binary allowlist parity, resolves model and effort from the dispatch (verify the adapter honors both), heartbeats any backing lease, enforces nested-worker/sandbox guards and `legion worktree check`, parses structured JSON token/cost usage from `codex`, `agy`, `prime-agent` and `pi-runner` stdout into `usage.json` and the `dispatches` table, writes a clean `report.txt`, and automatically records `ERROR`/`STALL_RETRY` telemetry on failure/timeout (exit `6`). On exit `0` (default `--on-zero defer`), any backing lease transitions to `pending_poll_release` and subsequent `legion record --event attempt --dispatch-id <id>` auto-fills all token/cost/duration metrics.
   - **Forbidden Bypasses Inside Legion:** Do **not** use bare `prime-runner` (`run.sh`/`patch.sh`), bare `codex-runner`, or native `invoke_subagent` / `run_workflow` for Legion slice workers or reviewers — even when parent and child share a family (`agy` -> `agy`). Use `legion exec` only for the local path above or specialized non-worker tools. If a dispatch is aborted before execution, release immediately with `legion lease cancel --lease-id <id> --reason <str>`.
3. **Free inference via Pi.** Bind the authorized privacy level independently of sensitivity. A public grant covers all task text, attachments, files, instructions and tool results. Treat unpublished code as private. Exclude sensitive data, `in_house`, `local_only`, restricted and local-only scopes. Check the parent, repository and prior attempts before discovery. Preserve the strictest classification across retries.
   ```bash
   legion worker models --repo . --privacy <public|private> --model <role> --json
   legion route --campaign-id <cid> --task-id <tid> --attempt-id <aid> --repo . \
     --kind <IMPLEMENTATION|CODE_REVIEW> --assurance-tier <tier> --sensitivity nonsensitive \
     --privacy <public|private> --pi-model <role> [--parent-dispatch-id <id>] [--author-provider <p>] --json
   ```
   - Require eligibility and match the returned role, provider, exact model and effort. Use `--pi-model auto` only if all eligible routes are authorized. Pi has a dispatch ID and separate request quotas, with no lease. Use `legion worker run --provider pi` with the original dispatch ID and repository. Supply each tracked input via `--read`, ownership via `--owned`, locks via `--locked-test` and an isolated G1 command for implementation. For review use `--mode review` with read paths only. Require an independent author for every Pi review and verify model-family independence separately.
   - Confirm zero cost, matching endpoint and privacy controls at execution. Direct services require verified free-only accounts. Private routes require current endpoint approvals. For OpenRouter require live strict ZDR on every attempt. For Groq confirm account ZDR. For OpenCode use the isolated standalone client for single-response chat. Hold unknown settings, stale evidence or unavailable routes. No bare client invocation inside a campaign.
4. **Calibrated System One Decisions (`legion decide` / `legion calibrate`, `roles.legion_decision_client`):**
   ```bash
   # Calibrate offline from >= 100 labeled JSONL traces (computes 10-bin ECE <= 0.05, Brier, cutoffs)
   legion calibrate --traces traces.jsonl --route-id <rid> --questions questions.json --out-dir lockfiles/ --json

   # Run a lockfile-gated System One decision batch (noul / choice / score) via google/gemini-decision-2
   legion decide --route-id <rid> --questions questions.json --state state.json \
     --lockfile lockfiles/calibration.<rid>.google_gemini-decision-2-20261215.json \
     --sensitivity <nonsensitive|in_house|local_only> --json
   ```
   - `legion decide` uses `FailoverDecisionClient` (`google_direct_then_openrouter`, controlled by `GEMINI_API_ROUTING_MODE=direct_first|direct_only|openrouter_only`): calls Google's direct `POST https://generativelanguage.googleapis.com/v1beta/decisions` (`GEMINI_API_KEY`, fallback `GOOGLE_API_KEY`, model `gemini-decision-2`) first and fails over to OpenRouter `POST /api/v1/decisions` (`provider.data_collection = "deny"`) only on missing Google key, `402`/`429`/`RESOURCE_EXHAUSTED`, `5xx`/timeout/transport errors, or `404`. It hard-rejects `sensitivity == "local_only"` (exit `3`) before reading keys or touching the network, verifies `(route_id, question_prompt_hash, model_version_id)` calibration lockfile parity across both transports, applies primitive-specific confidence gates (`noul` 3-band; `choice` 2-band + mandatory `"other"` abstention; `score` confidence floor), logs bounded JSONL telemetry (`provider_surface`, `model_version_id`, `failover_reason`) without secrets/raw state, and forbids silent fallback. Use `--raw` (mutually exclusive with `--lockfile`) strictly for uncalibrated trace collection (`calibrated: false`).
5. **Gemini Transport Precedence (`google/gemini-*` Models Only — Multi-Provider Selection Unchanged):**
   - Transport failover applies only to authorized non-worker calls. Delegated execution always follows §1. Confirm termination and obtain a new authorized dispatch before changing provider or execution surface, even for the same model.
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

### Role-to-Slot Routing and Eligible Fallbacks

Treat these options as candidates only. Apply §1 admission and the workflow retry policy before any fallback.

| Logical Role | `roles.toml` Slot | `nonsensitive` Hybrid Default | `in_house` (Gemini / Codex) | Fallback on Outage, Sandbox Block, or Quota Exhaustion |
|---|---|---|---|---|
| **1. Orchestrator** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Compact via `STATE.json` + handoff -> resume on `GPT-6.2-Sol` or `Helium (Medium)` (`lightweight`) |
| **2. Principal Architect** | `legion_architect` | `Gemini Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `GPT-6.3-Astra` <-> `Carbon (High)` -> `Claude Opus 5.5` (`high_fidelity_extraction`) |
| **3. Primary Implementer** | `legion_prime_worker` / `inhouse` | `PRIME (intellect-4)` | `Helium (Medium)` / `GPT-6.2-Sol` | `PRIME` unavailable → `GPT-6.2-Sol` or `Neon (Medium)` in fresh worktree |
| **4. Secondary Workers** | `legion_prime_worker` / `secondary` | `PRIME (intellect-4)` | `Hydrogen (Medium)` / `GPT-6-Luna` | `PRIME` unavailable -> `GPT-6-Luna` or `Gemini Hydrogen (Medium)` |
| **5. Blind Test Designer** | `legion_test_designer` | `GPT-6.2-Sol` or `Helium (Medium)` | `Helium (Medium)` / `GPT-6.2-Sol` | Swap family from implementer (`Sol` <-> `Helium (Medium)` <-> `gpt-6.1-terra`) |
| **6. Code Reviewer** | `legion_code_reviewer` | Cross-family (`Sol` / `Neon (Medium)`) | `Neon (Medium)` / `GPT-6.2-Sol` | Single-vendor `standard` only where independence permits: cold `Neon (Medium)`; escalate to `Carbon (High)` only on `high-assurance` or an approved two-strike escalation |
| **7. Adversarial Reviewer** | `legion_adversarial_reviewer` | `GPT-6.3-Astra` or `Carbon (High)` | `Carbon (High)` / `GPT-6.3-Astra` | `Claude Opus 5.5` (`adversarial_auditor`) or cold `Carbon`/`Neon (XHigh)` |
| **8. Integration & Release** | `legion_orchestrator` | `Gemini Neon (Medium)` | `Neon (Medium)` / `GPT-6.2-Sol` | Same-trunk orchestrator executes serial `legion worktree patch` + `Gate G2` |

### Free implementation and review routes

Prime remains first for public implementation. Use these explicit alternatives for bounded implementation or independent cold code review. Keep blind testing, architecture and adversarial review on their assigned routes.

| Role | Model and endpoint | Permitted scope | Assignment |
|---|---|---|---|
| `legion_pi_ultra` | OpenRouter Nemotron 3 Ultra | Public only | Reasoning and review when available |
| `legion_pi_super` | OpenRouter Nemotron 3.5 Super VL | Public only | Coding and navigation when available |
| `legion_pi_lightning` | OpenRouter Nemotron 3.5 Lightning | Public only | Mechanical edits |
| `legion_pi_particle` | OpenRouter Particle-1 | Public fixtures only | Explicit comparisons |
| `legion_pi_glm` | OpenRouter GLM 5.3, Decart | Public or approved private | Coding and review |
| `legion_pi_qwen` | Groq Qwen 3.8 27B | Public or approved private | Small changes and review |
| `legion_opencode_deepseek` | OpenCode DeepSeek V4.1 Flash 1214 Free | Public or approved private | Single-response edits and review |
| `legion_opencode_hy` | OpenCode HY4.1 Flash Free | Public or approved private | Single-response edits and review |

Never promote routine `standard` slice reviews to Gemini Carbon (High). Use §1 for binding and dispatch.

## 3. Risk-Based Testing Strategy & Anti-Slop Rules

Match test technique to failure physics rather than line-coverage vanity targets:

- **Core Behavioral & Boundary Unit Tests (Every Slice):** Public contract inputs, state-machine transitions, off-by-one/empty/max boundaries, and explicit error variants.
- **Property-Based, Differential & Contract Tests (`standard` / `high-assurance`):** Invariant preservation under randomized action sequences (`hypothesis` / `proptest`), serializer round-trips, differential checks against reference models, and wire/schema contract locks.
- **Simulators, Replay, Concurrency & Fault Injection (`high-assurance`):** Deterministic clock/network simulators, recorded event-trace replay, loom/thread-interleaving stress, disk-full/timeout/corrupt-frame injection, bounded-memory exhaustion checks, and soak runs.
- **Defect -> Regression Rule:** Every confirmed review or runtime defect must become a deterministic failing-then-passing regression test (`PYTHONHASHSEED=0` / fixed seed).
- **Banned LLM Test Anti-Patterns (Reject in Code Review):** *(1)* Brittle exact-prose assertions on human error messages (assert error codes/types); *(2)* Tautological tests copying the implementation formula; *(3)* Over-mocking internal collaborators (`Protocol` fakes at I/O edges only); *(4)* Testing private helpers instead of observable behavior; *(5)* Meaningless `%` coverage padding; *(6)* Giant unreviewed snapshot dumps; *(7)* Vacuous assertions (`assert res is not None`, `0 == 0` on empty fixtures); *(8)* 20 near-identical parameterized clones; *(9)* Bloated E2E UI/network suites testing pure domain logic.

## 4. Two-Tier Automated Quality Gates

Intermediate blind-test integration uses workflow.md §4 test-design verification with all worktree guards. Require full G1 after implementation and G2 at the stated checkpoints.

1. **Gate `G1` — Fast Per-Slice Worktree Gate (`<= 30s`, every slice: runs inside every implementation loop and post-apply):**
   - Formatting (`ruff format --check` / `cargo fmt --check`), lint (`ruff check` / `cargo clippy -- -D warnings`), compilation & strict typecheck (`mypy --strict` / `tsc --noEmit`), slice behavioral + regression tests, and deterministic diff guard (`git diff --check` + zero edits outside `owned_paths`).
2. **Gate `G2` — Expensive Milestone & Pre-Release Gate (all tiers):**
   - Lockfile & dependency integrity (`uv lock --check` / `cargo deny`), full unit, integration, property, concurrency and fault suites, benchmark & memory-ceiling comparison against `SPEC.md` budgets, state/usage schema & egress check, ADR compliance, and cold `legion_adversarial_reviewer` sign-off.

## 5. KV-Cache Efficiency, Campaign Semaphores and Two-Tier Git Worktrees

- **Cache & Sandbox Hygiene:** Keep the Orchestrator on **one fixed model and effort tier** for the entire session; delegate multi-turn file edits to isolated workers so noisy tool outputs never enter the trunk prefix. Pass `UV_CACHE_DIR=/tmp/uv-cache` (or shared `CARGO_TARGET_DIR`) in sandboxed gates so read-only home caches never block builds.
- **Tier 1 — Campaign worktree.** Check `legion --help` at runtime. The current CLI has no `campaign` subcommand. Follow [campaign lifecycle](workflow.md#4-autonomous-vertical-slice-loop-and-retry-policy) using Git. Serialize merges against the updated base, rerun G2 and clear attention after verification.
- **Pre-Flight `prime-agent` Probe (Once per Campaign Start):** Verify `(1) sensitivity == "nonsensitive"`, `(2) git rev-parse --verify HEAD` succeeds (commit initial scaffold first if unborn), and `(3) prime-agent --help` is reachable (run `legion worker run --provider prime` outside network-isolated sandboxes only when `prime_allowed = true`). Cache `prime_status` in `STATE.json` so tasks never stall re-probing.
- **Tier 2 — Detached Worker Worktrees (`legion worker run` & `legion worktree`):**
  1. Snapshot dirty files in the campaign worktree before starting (`git status --porcelain -uall`); **never** reset, stash-drop, or overwrite pre-existing edits.
  2. Follow §1 for dispatch. Implementation uses a detached worktree with external `meta/policy.json`. Verify the launch inputs before dispatch. Check the generated policy against those inputs before execution when the runtime exposes it. Otherwise require a trusted guard that binds the verified inputs to the generated policy. Hold unknown coverage. Reviewers return reports outside the candidate. The orchestrator verifies and retains the reports in campaign state before cleanup. Missing evidence blocks acceptance. Read-only review uses the exact candidate in a stable checkout. Freeze edits during review. Bind a manifest of all changes, including untracked additions, deletions, modes and content hashes, to review, extraction and destination verification. Compare manifests and digests at each step. Hold incomplete coverage or substitution. Pass required `SPEC.md` excerpts inline because `/.state/` is gitignored. Require process-group cleanup and exit evidence. Preserve failures for diagnosis.
  3. Extract a verified patch via `legion worktree patch --job-dir <job_dir> [--allow-advanced-head] --json`. It re-verifies `meta/exit == 0`, `worker HEAD == base`, full worktree scope, locked tests, protected paths and modes (reject symlinks and submodules), skip/test-env ratchets, destination cleanliness, and `git apply --check`.
  4. Apply serially (`git apply "$PATCH"`). For intermediate blind tests use workflow.md §4 test-design verification. After implementation, rerun `Gate G1` and full integration and regression suites in the campaign worktree (verify expected test discovery and zero new skips). Require explicit `APPROVE` from every reviewer due for this digest before acceptance, cleanup or advancement. Hold missing, stale or negative verdicts. After acceptance, clean up via `legion worktree clean --job-dir <job_dir>`, call `legion record --event attempt --dispatch-id <id>` (auto-filling tokens/cost/duration), and create small atomic local commits on `legion/<cid>` when authorized.
  5. **Hard Authorization Split:** Local branch edits/commits are distinct from `git push`, tag creation, package publishing, or deployment—**never** push or publish without explicit per-action user authorization.
