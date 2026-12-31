# Legion: Autonomous Multi-Agent Development Workflow

Reusable, project-agnostic framework for unattended software delivery across Antigravity, Codex, and external CLI workers (`prime-agent`). Read this file for orchestration rules, assurance tiers, framework mitigations, and Definition of Done.

## 1. Methodological Challenges & Simplifications

Naive multi-agent pipelines fail via delegation bloat, context drift, and test deadlocks. Legion enforces four structural simplifications:

1. **Decouple Logical Roles from Per-Slice Sessions:** Each fresh session repeats context prefill. Changing the shared prefix can invalidate the KV-cache (`harnesses/cache_and_effort.md`), and redundant reviews can create reviewer churn. Legion keeps **8 distinct logical responsibilities** but scales active invocations per slice via three assurance tiers (`lightweight`, `standard`, `high-assurance`).
2. **Collapse 16-File Doc Sprawl into a Gitignored Campaign Dir:** Separate root `INVARIANTS.md`, `CONCURRENCY.md`, `ERROR-HANDLING.md`, `TESTING.md`, `DEPENDENCIES.md`, and prose `USAGE.md` drift out of sync and cause merge conflicts across parallel projects. Legion consolidates campaign truth under gitignored `/.state/legion/<cid>/` (`SPEC.md`, `PLAN.md`, `STATE.json`, `handoffs/`, `reviews/`) and delegates token/cost telemetry to `legion record` (`legion/state_and_templates.md`). Only durable repo artifacts (`AGENTS.md`, `docs/adr/`, code, tests) commit to git.
3. **Contract-Stub First Solves Blind-Test Compilation Deadlocks:** Pure blind tests written before public signatures exist fail on import/symbol mismatches, tempting implementers to rewrite tests. Legion commits minimal **public contract stubs** (`todo!()` / `NotImplementedError`) first so Blind Test Designer and Implementer compile against identical types without seeing each other's logic.
4. **Orchestrator scope checks.** The orchestrator enforces file ownership and test locks. Verify both before selecting files for extraction.

## 2. Assurance Tiers (Scale Process to Blast Radius)

| Dimension | `lightweight` (Scripts / Low-Risk Tools) | `standard` (Default Production Features) | `high-assurance` (Parsers / Auth / Daemons / Quant) |
|---|---|---|---|
| **Active Sessions / Slice** | Orchestrator + 1 Worker (`2`) | Orchestrator + Blind Tests + Worker + Cold Review (`4`) | Full separation + per-slice cross-family + milestone adversarial (`5+`) |
| **Architect (`Carbon`/`Astra`)** | Inline in Orchestrator | Phase 0 `SPEC.md`, ADRs, and 2-strike escalations | Phase 0 + formal state-machine sign-off on every boundary change |
| **Blind Test Designer** | Optional (worker writes tests + impl) | Required on behavioral slices (stub-first) | Mandatory separate worktree integrated *before* implementation |
| **Cold Code Review** | Milestone / final gate only | Every slice (cross-family preferred) | Every slice (strictly cross-family) + executable adversarial falsification |
| **Required Test Depth** | Unit + smoke (`Gate G1`) | Behavioral unit + contract + regression (`G1` + `G2`) | Unit + property/fuzz + fault/concurrency injection + deterministic replay |

Always review in a fresh cold context without builder history. Require cross-family independence only for `ADVERSARIAL_REVIEW`, `high-assurance` `CODE_REVIEW`, and LLM-judge audits. Prefer it elsewhere. `legion route` does not enforce it for `standard` `CODE_REVIEW`.

## 3. Specification & Architecture Discipline

Before Slice 01 begins, `/.state/legion/<cid>/SPEC.md` must be finalized and must explicitly tag every statement as `[REQ]` (immutable user requirement), `[ASSUMPTION]` (unverified premise with validation plan), `[DECISION: ADR-NNN]` (chosen design), or `[OPEN]` (blocking vs. non-blocking unknown):

- **Required `SPEC.md` Sections:** *(1)* Functional & nonfunctional requirements, *(2)* Module boundaries & dependency rules, *(3)* Explicit domain invariants & state transitions, *(4)* Public interface contracts & error-propagation semantics, *(5)* Concurrency/ordering model, *(6)* Latency, memory, and resource ceilings, *(7)* Failure isolation & recovery behavior, *(8)* Objective acceptance criteria.
- **Correctness-First Engineering:** Make invalid states unrepresentable via algebraic types/enums and explicit state machines; bound every queue, retry, cache, and timeout; propagate typed errors with context; ensure deterministic clock/RNG injection for replay; emit structured logs/metrics at boundaries.
- **Pragmatic Stack Selection:** Choose languages/frameworks from actual latency, distribution, and ecosystem constraints. Prefer Rust (`#![forbid(unsafe_code)]` at core) for privileged daemons, wire parsers, and high-concurrency engines where ownership prevents entire bug classes; do not impose Rust on glue scripts, data ETL, or ecosystems better served by Python, Go, or TypeScript.
- **Anti-Drift & ADR Gate:** Apply the decision-hiding test. Require every abstraction or wrapper to name the concrete change, trust boundary, or compatibility contract it isolates. A single consumer can justify an authority or compatibility adapter. Two similar callers may legitimately diverge. Ban unapproved dependencies. Any change altering `SPEC.md` invariants, public contracts, or dependencies requires a concise `docs/adr/ADR-NNN-<slug>.md` approved before code lands.

## 4. Autonomous Vertical-Slice Loop & Retry Policy

```mermaid
flowchart LR
  S["1. Scope & Stub<br/>PLAN.md + public types"] --> T["2. Blind Tests<br/>Locked test_paths"]
  T --> W["3. Worktree Impl<br/>PRIME ($0) or In-House"]
  W --> G1["4. Fast Gate G1<br/>fmt/lint/type/test (local target ≤30s)"]
  G1 --> R["5. Cold Review<br/>Inspect evidence and diff"]
  R --> I["6. Serial Integration<br/>legion worktree patch + regressions"]
  I --> C["7. Checkpoint<br/>STATE.json + handoff + next"]
```

0. **Campaign lifecycle.** Inspect sibling scopes with `legion wt list` and each campaign’s `STATE.json`. Create the same-mount campaign worktree with `WT_DIR=$(legion wt create --stamp <cid> --branch-prefix legion)` (never `/tmp`, never copying `.venv`) and run the orchestrator in `$WT_DIR`. For standalone single-worker shims, route through `legion run --harness <prime|codex|claude|omp> --gate 'make check'` -> `legion wt diff <stamp>` -> `git apply --3way` -> `legion wt teardown <stamp> --prune-merged` (with `refs/wt-backup/<stamp>` recovery on dirty teardown). Record stop conditions and handoff paths in `/.state/legion/<cid>/STATE.json` under `attention`. Clear it on resolution or verified merge.
1. **Eleven-Step Slice Execution:** *(1)* Lock slice scope & acceptance criteria in `PLAN.md`; *(2)* Identify dependencies & commit public contract stubs on the campaign branch; *(3)* Confirm `SPEC.md` invariants; *(4)* Route and run Blind Test Designer (`legion_test_designer`) via `legion worker run --dispatch-id <id>` on stubs; *(5)* Route and dispatch implementation (`legion_prime_worker` if `nonsensitive`, else `legion_inhouse_worker`) via `legion worker run --dispatch-id <id>` in a detached worker worktree; *(6)* Execute deterministic `Gate G1`; *(7)* Route and run cold-context review (`legion_code_reviewer`) via `legion worker run --mode review --dispatch-id <id>`; *(8)* Fix confirmed evidence-backed defects; *(9)* Extract verified patches via `legion worktree patch --job-dir <dir>`, apply serially, and run full integration/regression tests; *(10)* Write `handoffs/NN-<slug>.md`, call `legion record --event attempt --dispatch-id <id>`, and update `STATE.json`; *(11)* Advance automatically to the next ready slice.
   - **Mandatory Runner Enforcement (Token & Quota Collection):** Every delegated Legion worker, test designer, and reviewer — across `prime`, `codex`, and `agy` (including same-family `agy` -> `agy`) — MUST run through `legion worker run --provider {prime,codex,agy} --dispatch-id <id>`. Do **not** invoke bare `prime-runner`, bare `codex-runner`, or native `invoke_subagent` inside a Legion campaign; bypassing `legion worker run` drops deterministic worktree guards, lease heartbeats, and JSON token/cost telemetry.
2. **Parallel Worktree Rule:** Multiple **campaigns** may run concurrently in sibling campaign worktrees when their declared path scopes are disjoint (serialized at merge time onto `main`). Within a campaign, default to serial slices; dispatch `>=2` **slices** concurrently only when dependencies are satisfied and `owned_paths` + `test_paths` are strictly disjoint, integrating serially with `legion worktree patch --allow-advanced-head` after confirming disjointness, `git apply --check`, full destination `G1`, and cold review against intervening commits.
   - Enforce scope, locked tests, protected config files, disallowed modes (symlinks/submodules), and skip/test-env ratchets deterministically via `legion worktree check` / `legion worktree patch` (or `legion worker run`, which runs `check_worktree` automatically and preserves the worktree on policy violation, exit `1`).
   - Treat worker-reported `STATUS: CONFLICT` (locked test contradicting `SPEC.md`) as a non-strike escalation to the orchestrator/spec owner; commit approved test updates separately from implementation.
3. **Bounded Retries & Anti-Loop Escalation:** Strike 1 is the first failure attributable to the candidate. Allow one correction in a fresh worktree or clean context with failure evidence. If that correction fails for a candidate defect (Strike 2), halt retries and escalate to `legion_architect` for root-cause analysis. Allow one more candidate only after documenting a change of hypothesis or scope. If that candidate fails (Strike 3), mark the slice `blocked` in `STATE.json` and continue independent unblocked slices. Set `attention.state` to `blocked` if none remain. Infrastructure and tool failures incur no candidate strikes. Charge both kinds of failure against the elapsed time budget.
4. **Human Interrupt Threshold & Chat Burn Summary:** Never pause for routine progress checks. Stop and set `attention` **only** on `ready_for_merge`, `blocked`, or an `[OPEN]` decision (`needs_input`) with irreversible legal, security, billing, destructive-migration, public-API, or external `git push`/deploy consequences. Whenever stopping or finishing a campaign, run `legion report --campaign-id <cid>` and include its compact token/share/cache and weekly quota burn summary directly in the chat reply.

## 5. Framework Adversarial Self-Audit & Mitigations

| Framework Failure Mode | Concrete Legion Mitigation |
|---|---|
| **Correlated model errors** | Use fresh reviewers and apply the assurance tier and audit rules above. |
| **Specification errors** | Phase 0 `[ASSUMPTION]` tagging + Milestone `legion_adversarial_reviewer` challenging `SPEC.md` itself before building downstream slices. |
| **False confidence (vacuous tests)** | Blind test authoring + tiered discriminating controls (`standard`: valid control + plausible-wrong check on primary invariant; `high-assurance`: valid control + plausible-wrong check per new invariant) + ban on `0 == 0`/mock-mirror assertions (`legion/routing_and_gates.md`). |
| **Architectural drift & tech debt** | Frozen `SPEC.md` module boundaries, ADR requirement for interface/dependency changes, and Milestone `Gate G2` structural checks. |
| **Process & delegation overhead** | Route by blast radius, dependencies, sensitivity, and evidence needs. Keep isolated, low-risk edits local when the tier permits. Delegate multi-file or behavioral implementation to detached workers within the sensitivity limits. |
| **Context degradation & KV thrash** | Trunk orchestrator keeps one fixed model/effort and reads only handoffs + file:line ranges; noisy loops stay in short-lived worktree workers. |
| **Reviewer fatigue / nitpick loops** | Reviewers emit only `CRITICAL`/`HIGH` defects blocking acceptance (plus optional `LOW` notes); nitpicks without broken invariants cannot block merge. |
| **Premature optimization / bloat** | Measure against explicit `SPEC.md` budgets at `Gate G2`; in `PLAN.md`, reject any abstraction or wrapper that fails the decision-hiding test above. |
| **Agents gaming acceptance criteria** | The orchestrator rejects unauthorized changes to tests, linter configs, `SPEC.md` or gate scripts before extracting files. |

## 6. Definition of Done & Explicit Rejection Conditions

A slice or release is **DONE** only when: *(a)* all `[REQ]` acceptance criteria in `PLAN.md`/`SPEC.md` have passing behavioral tests, *(b)* `Gate G1` (and `Gate G2` at milestones/release) exits `0` on the integrated destination tree, *(c)* every `CRITICAL`/`HIGH` review finding is resolved with regression coverage, *(d)* zero unresolved correctness defects sit beneath dependent slices, and *(e)* `STATE.json`, `handoffs/NN-<slug>.md`, and `legion record` telemetry are updated and schema-valid (plus `attention.state = "ready_for_merge"` at release).

**Mandatory Rejection Triggers (Immediate Reject, Zero Merge):** Any diff that *(1)* modifies, deletes, skips (`@pytest.mark.skip`, `#[ignore]`), or weakens locked blind tests or linter/typecheck gates; *(2)* touches paths outside assigned `owned_paths`; *(3)* swallows errors silently, adds unapproved dependencies, or leaves `TODO`/stub panics in completed paths; *(4)* transmits `in_house` or `local_only` material to external `PRIME` endpoints; or *(5)* lacks reproducible test evidence for claimed bug fixes.
