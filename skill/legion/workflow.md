# Legion: Autonomous Multi-Agent Development Workflow

Reusable, project-agnostic framework for unattended software delivery across Antigravity, Codex, and external CLI workers (`prime-agent`). Read this file for orchestration rules, assurance tiers, framework mitigations, and Definition of Done.

## 1. Methodological Challenges & Simplifications

Naive multi-agent pipelines fail via delegation bloat, context drift, and test deadlocks. Legion enforces four structural simplifications:

1. **Decouple Logical Roles from Per-Slice Sessions:** Running 8 separate agent sessions on an 80-line slice burns `4–6x` the code's token cost, destroys prefix KV-caches (`harnesses/cache_and_effort.md`), and induces reviewer nitpick churn. Legion keeps **8 distinct logical responsibilities** but scales active invocations per slice via three assurance tiers (`lightweight`, `standard`, `high-assurance`).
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
| **Required Test Depth** | Unit + smoke | Behavioral unit + contract + regression | Unit + property/fuzz + fault/concurrency injection + deterministic replay |

**Review independence:** Always review in a fresh cold context without builder history. Require a different model family for `ADVERSARIAL_REVIEW`, `high-assurance` `CODE_REVIEW` and all LLM-judge audits, including configuration, routing and evaluation splits. Honor stricter project, operator and audit requirements, including cross-family review of LLM prompts and extractions under the cold-context and research workflows. Prefer it elsewhere. `legion route` does not enforce it for `standard` `CODE_REVIEW`.

Apply [G1 and G2](routing_and_gates.md#4-two-tier-automated-quality-gates) at every tier. The table sets slice depth and review frequency.

## 3. Specification & Architecture Discipline

Before Slice 01 begins, `/.state/legion/<cid>/SPEC.md` must be finalized and must explicitly tag every statement as `[REQ]` (immutable user requirement), `[ASSUMPTION]` (unverified premise with validation plan), `[DECISION: ADR-NNN]` (chosen design), or `[OPEN]` (blocking vs. non-blocking unknown):

- **Required `SPEC.md` Sections:** *(1)* Functional & nonfunctional requirements, *(2)* Module boundaries & dependency rules, *(3)* Explicit domain invariants & state transitions, *(4)* Public interface contracts & error-propagation semantics, *(5)* Concurrency/ordering model, *(6)* Latency, memory, and resource ceilings, *(7)* Failure isolation & recovery behavior, *(8)* Objective acceptance criteria.
- **Correctness-First Engineering:** Make invalid states unrepresentable via algebraic types/enums and explicit state machines; bound every queue, retry, cache, and timeout; propagate typed errors with context; ensure deterministic clock/RNG injection for replay; emit structured logs/metrics at boundaries.
- **Pragmatic Stack Selection:** Choose languages/frameworks from actual latency, distribution, and ecosystem constraints. Prefer Rust (`#![forbid(unsafe_code)]` at core) for privileged daemons, wire parsers, and high-concurrency engines where ownership prevents entire bug classes; do not impose Rust on glue scripts, data ETL, or ecosystems better served by Python, Go, or TypeScript.
- **Anti-Drift & ADR Gate:** Ban speculative abstractions, single-implementation wrapper traits, and unapproved dependencies. Any change altering `SPEC.md` invariants, public contracts, or dependencies requires a concise `docs/adr/ADR-NNN-<slug>.md` approved before code lands.

## 4. Autonomous Vertical-Slice Loop and Retry Policy

```mermaid
flowchart LR
  S["1. Scope & Stub<br/>PLAN.md + public types"] --> T["2. Tier-specific tests<br/>Lock independent tests"]
  T --> W["3. Worktree Impl<br/>PRIME ($0) or In-House"]
  W --> G1["4. Fast Gate G1<br/>fmt/lint/type/test <30s"]
  G1 --> R["5. Cold Review<br/>Per tier"]
  R --> I["6. Serial Integration<br/>legion worktree patch + regressions"]
  I --> C["7. Checkpoint<br/>G2 at milestone + handoff"]
```

0. **Campaign lifecycle.** Inspect sibling scopes with `git worktree list --porcelain` and each campaign’s `STATE.json`. Create the campaign with `git worktree add -b legion/<cid> ../<repo>-<cid> <base-ref>` and run the orchestrator there. Record stop conditions and handoff paths in `/.state/legion/<cid>/STATE.json` under `attention`. Clear it on resolution or verified merge.
1. **Eleven-step slice execution.** Apply the tier table above. Follow [dispatch](routing_and_gates.md#1-deterministic-routing-via-legion-cli-sensitivity-gate-first) and [worktree safeguards](routing_and_gates.md#5-kv-cache-efficiency-campaign-semaphores-and-two-tier-git-worktrees) throughout.
   1. Lock owned paths, test paths and acceptance criteria in `PLAN.md`.
   2. Identify dependencies and commit minimal public contract stubs where needed.
   3. Confirm `SPEC.md` invariants.
   4. Run `legion_test_designer` on stubs where required. Apply the guarded test-design step below before implementation. Lightweight may combine tests and implementation. Standard requires blind tests for behavioral slices. High assurance always requires a separate blind-test worktree.
   5. Route implementation to an eligible worker in a detached worktree.
   6. Run Gate G1.
   7. Run fresh `legion_code_reviewer` review at the tier's required frequency.
   8. Resolve confirmed defects with regression coverage.
   9. Extract guarded patches, integrate serially and run the full post-apply checks in routing §5. Run G2 at milestones and before release.
   10. Write `handoffs/NN-<slug>.md`, record each attempt with its dispatch ID and atomically update `STATE.json`.
   11. Advance to the next ready slice.
   **Test-design integration.** Extract and inspect the test patch under the same scope and worktree guards. Verify syntax, types and the discriminating controls in the blind-test prompt. A stub failure alone proves only wiring. Commit verified tests separately and confirm their exact contents and locked paths in the implementation base. This intermediate check does not accept the slice. Require full G1 and destination checks after implementation.
2. **Parallel Worktree Rule:** Multiple **campaigns** may run concurrently in sibling campaign worktrees when their declared path scopes are disjoint (serialized at merge time onto `main`). Within a campaign, default to serial slices; dispatch `>=2` **slices** concurrently only when dependencies are satisfied and `owned_paths` + `test_paths` are strictly disjoint, integrating serially with `legion worktree patch --allow-advanced-head` after confirming disjointness, `git apply --check`, full destination `G1`, and cold review against intervening commits.
   - Treat worker-reported `STATUS: CONFLICT` (locked test contradicting `SPEC.md`) as a non-strike escalation to the orchestrator/spec owner; commit approved test updates separately from implementation.
3. **Bounded retries.** Count failed runs per slice across workers and providers. The initial run and at most two corrective runs share one budget. Persist the original budget identity, strikes, termination evidence and any pivot approval in `STATE.json` before redispatch. Apply this rule on resume and fallback. Hold unknown completion. Every correction requires a fresh worktree or clean context with failure evidence.
   - **Strike 1:** Allow one corrective run.
   - **Strike 2:** Stop retries. Escalate to `legion_architect` for root-cause analysis. Only an approved design or slice pivot may use the last corrective run. Hold without approval.
   - **Strike 3:** Mark the slice blocked. Continue independent slices and set `attention.state` to `blocked` if none remain. Changing providers or renaming a slice never resets the count.
4. **Human Interrupt Threshold & Chat Burn Summary:** Never pause for routine progress checks. Stop and set `attention` **only** on `ready_for_merge`, `blocked`, or an `[OPEN]` decision (`needs_input`) with irreversible legal, security, billing, destructive-migration, public-API, or external `git push`/deploy consequences. Whenever stopping or finishing a campaign, run `legion report --campaign-id <cid>` and include its compact token/share/cache and weekly quota burn summary directly in the chat reply.

## 5. Framework Adversarial Self-Audit & Mitigations

| Framework Failure Mode | Concrete Legion Mitigation |
|---|---|
| **Correlated model errors** | Use fresh reviewers and apply the assurance tier and audit rules above. |
| **Specification errors** | Phase 0 `[ASSUMPTION]` tagging + Milestone `legion_adversarial_reviewer` challenging `SPEC.md` itself before building downstream slices. |
| **False confidence (vacuous tests)** | Blind test authoring + tiered discriminating controls (`standard`: 1 plausible-wrong check on primary invariant; `high-assurance`: positive + plausible-wrong negative control per new invariant) + ban on `0 == 0`/mock-mirror assertions (`legion/routing_and_gates.md`). |
| **Architectural drift & tech debt** | Frozen `SPEC.md` module boundaries, ADR requirement for interface/dependency changes, and Milestone `Gate G2` structural checks. |
| **Process & delegation overhead** | `lightweight` tier bypasses ceremony; never delegate trivial `<30`-line single-file edits whose prompt overhead exceeds local execution. |
| **Context degradation & KV thrash** | Trunk orchestrator keeps one fixed model/effort and reads only handoffs + file:line ranges; noisy loops stay in short-lived worktree workers. |
| **Reviewer fatigue / nitpick loops** | Reviewers emit only `CRITICAL`/`HIGH` defects blocking acceptance (plus optional `LOW` notes); nitpicks without broken invariants cannot block merge. |
| **Premature optimization / bloat** | Measure against explicit `SPEC.md` budgets at `Gate G2`; reject abstractions lacking `>=2` concrete callers in `PLAN.md`. |
| **Agents gaming acceptance criteria** | The orchestrator rejects unauthorized changes to tests, linter configs, `SPEC.md` or gate scripts before extracting files. |

## 6. Definition of Done & Explicit Rejection Conditions

A slice or release is **DONE** only when: *(a)* all `[REQ]` acceptance criteria in `PLAN.md`/`SPEC.md` have passing behavioral tests, *(b)* `Gate G1` (and `Gate G2` at milestones/release) exits `0` on the integrated destination tree, *(c)* the locked plan is complete at release with no outstanding assignments or unresolved execution evidence, every required reviewer explicitly approves the current candidate digest and every `CRITICAL`/`HIGH` review finding is resolved with regression coverage, *(d)* zero unresolved correctness defects sit beneath dependent slices, and *(e)* `STATE.json`, `handoffs/NN-<slug>.md`, and `legion record` telemetry are updated and schema-valid (plus `attention.state = "ready_for_merge"` at release).

**Mandatory Rejection Triggers (Immediate Reject, Zero Merge):** Any diff that *(1)* modifies, deletes, skips (`@pytest.mark.skip`, `#[ignore]`), or weakens locked blind tests or linter/typecheck gates; *(2)* touches paths outside assigned `owned_paths`; *(3)* swallows errors silently, adds unapproved dependencies, or leaves `TODO`/stub panics in completed paths; *(4)* transmits `in_house` or `local_only` material to external `PRIME` endpoints; or *(5)* lacks reproducible test evidence for claimed bug fixes.
