# Legion: Autonomous Multi-Agent Development Workflow

Reusable, project-agnostic framework for unattended software delivery across Antigravity, Codex, and external CLI workers (`prime-agent`). Read this file for orchestration rules, assurance tiers, framework mitigations, and Definition of Done.

## 1. Methodological Challenges & Simplifications

Naive multi-agent pipelines fail via delegation bloat, context drift, and test deadlocks. Legion enforces four structural simplifications:

1. **Decouple Logical Roles from Per-Slice Sessions:** Running 8 separate agent sessions on an 80-line slice burns `4–6x` the code's token cost, destroys prefix KV-caches (`harnesses/cache_and_effort.md`), and induces reviewer nitpick churn. Legion keeps **8 distinct logical responsibilities** but scales active invocations per slice via three assurance tiers (`lightweight`, `standard`, `high-assurance`).
2. **Collapse 16-File Doc Sprawl into 4 Single Sources of Truth:** Separate root `INVARIANTS.md`, `CONCURRENCY.md`, `ERROR-HANDLING.md`, `TESTING.md`, `DEPENDENCIES.md`, and prose `USAGE.md` drift out of sync within 3 slices. Legion consolidates technical truth into `SPEC.md`, slice order into `PLAN.md`, execution state into `STATE.json`, and token/cost accounting into append-only `results/usage.jsonl` (`legion/state_and_templates.md`).
3. **Contract-Stub First Solves Blind-Test Compilation Deadlocks:** Pure blind tests written before public signatures exist fail on import/symbol mismatches, tempting implementers to rewrite tests. Legion commits minimal **public contract stubs** (`todo!()` / `NotImplementedError`) first so Blind Test Designer and Implementer compile against identical types without seeing each other's logic.
4. **Mechanical File-Ownership & Test-Tamper Lock:** Implementation workers receive explicit editable `owned_paths`; `patch.sh` deterministically rejects any implementation diff touching locked `test_paths` or out-of-scope modules.

## 2. Assurance Tiers (Scale Process to Blast Radius)

| Dimension | `lightweight` (Scripts / Low-Risk Tools) | `standard` (Default Production Features) | `high-assurance` (Parsers / Auth / Daemons / Quant) |
|---|---|---|---|
| **Active Sessions / Slice** | Orchestrator + 1 Worker (`2`) | Orchestrator + Blind Tests + Worker + Cold Review (`4`) | Full separation + per-slice cross-family + milestone adversarial (`5+`) |
| **Architect (`Carbon`/`Astra`)** | Inline in Orchestrator | Phase 0 `SPEC.md`, ADRs, and 2-strike escalations | Phase 0 + formal state-machine sign-off on every boundary change |
| **Blind Test Designer** | Optional (worker writes tests + impl) | Required on behavioral slices (stub-first) | Mandatory separate worktree integrated *before* implementation |
| **Cold Code Review** | Milestone / final gate only | Every slice (cross-family preferred) | Every slice (strictly cross-family) + executable adversarial falsification |
| **Required Test Depth** | Unit + smoke (`Gate G1`) | Behavioral unit + contract + regression (`G1` + `G2`) | Unit + property/fuzz + fault/concurrency injection + deterministic replay |

## 3. Specification & Architecture Discipline

Before Slice 01 begins, `SPEC.md` must be committed and must explicitly tag every statement as `[REQ]` (immutable user requirement), `[ASSUMPTION]` (unverified premise with validation plan), `[DECISION: ADR-NNN]` (chosen design), or `[OPEN]` (blocking vs. non-blocking unknown):

- **Required `SPEC.md` Sections:** *(1)* Functional & nonfunctional requirements, *(2)* Module boundaries & dependency rules, *(3)* Explicit domain invariants & state transitions, *(4)* Public interface contracts & error-propagation semantics, *(5)* Concurrency/ordering model, *(6)* Latency, memory, and resource ceilings, *(7)* Failure isolation & recovery behavior, *(8)* Objective acceptance criteria.
- **Correctness-First Engineering:** Make invalid states unrepresentable via algebraic types/enums and explicit state machines; bound every queue, retry, cache, and timeout; propagate typed errors with context; ensure deterministic clock/RNG injection for replay; emit structured logs/metrics at boundaries.
- **Pragmatic Stack Selection:** Choose languages/frameworks from actual latency, distribution, and ecosystem constraints. Prefer Rust (`#![forbid(unsafe_code)]` at core) for privileged daemons, wire parsers, and high-concurrency engines where ownership prevents entire bug classes; do not impose Rust on glue scripts, data ETL, or ecosystems better served by Python, Go, or TypeScript.
- **Anti-Drift & ADR Gate:** Ban speculative abstractions, single-implementation wrapper traits, and unapproved dependencies. Any change altering `SPEC.md` invariants, public contracts, or dependencies requires a concise `docs/adr/ADR-NNN-<slug>.md` approved before code lands.

## 4. Autonomous Vertical-Slice Loop & Retry Policy

```mermaid
flowchart LR
  S["1. Scope & Stub<br/>PLAN.md + public types"] --> T["2. Blind Tests<br/>Locked test_paths"]
  T --> W["3. Worktree Impl<br/>PRIME ($0) or In-House"]
  W --> G1["4. Fast Gate G1<br/>fmt/lint/type/test <30s"]
  G1 --> R["5. Cold Review<br/>Cross-family evidence diff"]
  R --> I["6. Serial Integration<br/>patch.sh + regressions"]
  I --> C["7. Checkpoint<br/>STATE.json + handoff + next"]
```

1. **Eleven-Step Slice Execution:** *(1)* Lock slice scope & acceptance criteria in `PLAN.md`; *(2)* Identify dependencies & commit public contract stubs; *(3)* Confirm `SPEC.md` invariants; *(4)* Run Blind Test Designer (`legion_test_designer`) on stubs; *(5)* Dispatch implementation (`legion_prime_worker` if `nonsensitive`, else `legion_inhouse_worker`) in an isolated Git worktree; *(6)* Execute deterministic `Gate G1`; *(7)* Run cold-context review (`legion_code_reviewer`); *(8)* Fix confirmed evidence-backed defects; *(9)* Apply approved paths serially and run full integration/regression tests; *(10)* Write `handoffs/NN-<slug>.md`, append `results/usage.jsonl`, and update `STATE.json`; *(11)* Advance automatically to the next ready slice.
2. **Parallel Worktree Rule:** Dispatch `>=2` slices concurrently **only** when their dependency sets are satisfied and their `owned_paths` + `test_paths` are strictly disjoint. Integrate returned patches **serially** against `HEAD`, rerunning `G1` after each apply.
3. **Bounded Retries & Anti-Loop Escalation:** Allow at most **`2` corrective runs** per worker assignment (each in a fresh worktree or clean context with failure evidence). On **Strike 2**, halt worker retries and escalate to `legion_architect` (`Carbon` / `Astra`) for root-cause analysis and a design/slice pivot. On **Strike 3**, mark the slice `blocked` in `STATE.json`, continue independent unblocked slices, and never enter unbounded self-repair loops.
4. **Human Interrupt Threshold:** Never pause for routine progress checks. Stop **only** when an `[OPEN]` decision has irreversible legal, security, billing, destructive-migration, public-API, or external `git push`/deploy consequences.

## 5. Framework Adversarial Self-Audit & Mitigations

| Framework Failure Mode | Concrete Legion Mitigation |
|---|---|
| **Correlated model errors** | Enforce `cross_family_preferred = true` (`roles.toml`): pair Gemini/`PRIME` builders with Codex `GPT-6.2-Sol`/`Astra` reviewers (or Codex/`PRIME` builders with `Gemini Carbon`). |
| **Specification errors** | Phase 0 `[ASSUMPTION]` tagging + Milestone `legion_adversarial_reviewer` challenging `SPEC.md` itself before building downstream slices. |
| **False confidence (vacuous tests)** | Blind test authoring + pre-impl red-test check (tests must fail on stubs) + ban on `0 == 0`/mock-mirror assertions (`legion/routing_and_gates.md`). |
| **Architectural drift & tech debt** | Frozen `SPEC.md` module boundaries, ADR requirement for interface/dependency changes, and Milestone `Gate G2` structural checks. |
| **Process & delegation overhead** | `lightweight` tier bypasses ceremony; never delegate trivial `<30`-line single-file edits whose prompt overhead exceeds local execution. |
| **Context degradation & KV thrash** | Trunk orchestrator keeps one fixed model/effort and reads only handoffs + file:line ranges; noisy loops stay in short-lived worktree workers. |
| **Reviewer fatigue / nitpick loops** | Reviewers emit only `CRITICAL`/`HIGH` defects blocking acceptance (plus optional `LOW` notes); nitpicks without broken invariants cannot block merge. |
| **Premature optimization / bloat** | Measure against explicit `SPEC.md` budgets at `Gate G2`; reject abstractions lacking `>=2` concrete callers in `PLAN.md`. |
| **Agents gaming acceptance criteria** | `patch.sh` explicit path allowlist forbids implementation workers from modifying `tests/`, linter configs, `SPEC.md`, or gate scripts. |

## 6. Definition of Done & Explicit Rejection Conditions

A slice or release is **DONE** only when: *(a)* all `[REQ]` acceptance criteria in `PLAN.md`/`SPEC.md` have passing behavioral tests, *(b)* `Gate G1` (and `Gate G2` at milestones/release) exits `0` on the integrated destination tree, *(c)* every `CRITICAL`/`HIGH` review finding is resolved with regression coverage, *(d)* zero unresolved correctness defects sit beneath dependent slices, and *(e)* `STATE.json`, `handoffs/NN-<slug>.md`, and `results/usage.jsonl` are updated and schema-valid.

**Mandatory Rejection Triggers (Immediate Reject, Zero Merge):** Any diff that *(1)* modifies, deletes, skips (`@pytest.mark.skip`, `#[ignore]`), or weakens locked blind tests or linter/typecheck gates; *(2)* touches paths outside assigned `owned_paths`; *(3)* swallows errors silently, adds unapproved dependencies, or leaves `TODO`/stub panics in completed paths; *(4)* transmits `in_house` or `local_only` material to external `PRIME` endpoints; or *(5)* lacks reproducible test evidence for claimed bug fixes.
