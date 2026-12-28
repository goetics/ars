# Legion: Isolated Worker, Blind Test, Review & Integration Prompts

Self-contained prompts for isolated `legion worker run --provider {prime,codex,agy,pi} --dispatch-id <id>` sessions covering Deliverables 6, 7, 8, 9, and 10. Workers receive zero orchestrator chat transcripts.

For Pi use only implementation and cold code review. Supply explicit paths and the task contract. Legion runs the trusted verification command and diff checks. Request the result and unresolved issues. OpenCode returns a single scoped edit list or review through the adapter.

## 1. Vertical Slice Implementation Prompt (`legion_prime_worker` / `legion_inhouse_worker`)

```text
SLICE: `<slice-id>` — `<one-line behavioral objective>`
ASSURANCE TIER: `<tier>` | WORKSPACE: Detached Git worktree at `BASE=<sha>`

AUTHORITATIVE CONTRACT (`SPEC.md` excerpt & invariants — pasted inline since `/.state/` is gitignored):
<paste exact SPEC.md section lines and public contract stubs>

SCOPE & FILE OWNERSHIP:
- Editable `owned_paths` (ONLY modify or create these repo-relative paths): `<path1>, <path2>`
- Locked read-only `test_paths` (DO NOT edit, delete, skip, or weaken): `<tests/test_slice.py>`
- Exclusions: Do not touch sibling modules, linter/type configs, dependencies, or `.gitignore`.

ACCEPTANCE CRITERIA & CONSTRAINTS:
1. Satisfy all behavioral contracts and invariants above with strong typing, explicit error propagation, and bounded resource usage. Avoid speculative abstractions or extra dependencies.
2. Stay inside this worktree. Do NOT delegate (`RLM_MAX_DEPTH=0`), commit, push, reset, or alter locked tests. If a locked blind test contradicts `SPEC.md`, leave the test untouched and return `STATUS: CONFLICT` with exact `SPEC.md` line evidence (does not count as a retry strike).
3. Run fast verification `Gate G1`: `<gate-command>` and `git diff --check`. Report failures and return control for workflow.md §4 retry decisions.

RETURN REPORT (<400 tokens):
- `STATUS`: `SUCCESS | PARTIAL | FAILED | BLOCKED | CONFLICT`
- `FILES_CHANGED`: exact repo-relative modified/added/deleted paths
- `GATE_G1`: exact command run, pass/fail summary, and runtime
- `GAPS_OR_CONFLICTS`: remaining issues or spec-vs-test discrepancies (or `none`)
```

## 2. Independent Blind Test Design Prompt (`legion_test_designer`)

```text
Act as a cold-context Blind Test Designer (`roles.legion_test_designer`). You have NOT seen the implementation.
Read ONLY `SPEC.md` lines `<A-B>` and the public contract stubs in `<stub-paths>`. Do NOT read implementation bodies.

1. Design a small, high-signal behavioral test suite under `<test_paths>` covering:
   - Core `[REQ]` postconditions, state-machine transitions, and domain invariants.
   - Boundary/edge inputs (empty, max-bound, malformed, idempotency, ordering) and typed error cases.
   - Property-based or deterministic simulator invariants where `assurance_tier` is `standard` or `high-assurance`.
2. ANTI-SLOP RULES: Do not assert exact prose substrings on human error messages (check typed error codes/variants); do not mirror implementation formulas; do not mock internal functions (use in-memory `Protocol`/trait fakes at I/O edges only); avoid vacuous assertions (`assert res is not None`, `0 == 0`).
3. Verify test syntax, strict typechecking, and discriminating behavior before returning `<test_paths>`: in `standard`, verify at least one plausible-wrong implementation reaches and fails the primary invariant assertion; in `high-assurance`, verify both a positive control and a plausible-wrong negative control per new invariant (failing solely on `NotImplementedError` checks wiring only).
```

## 3. Independent Cold-Context Code Review Prompt (`legion_code_reviewer`)

```text
Act as an independent Code Reviewer (`roles.legion_code_reviewer`). Apply the review independence rules from workflow.md §2. Include those rules verbatim in the isolated assignment.
Do NOT defer to builder intent. Inputs: `SPEC.md` (`<lines>`), `PLAN.md` (`<slice-id>`), complete candidate manifest and diff against base, including untracked files and modes, `Gate G1` output, and `OUTPUT_PATH` (authorized runner report outside the frozen candidate).

1. Challenge both the code and its underlying assumptions:
   - Verify every `[REQ]` and invariant in `SPEC.md` is enforced without silent fallbacks, swallowed errors, unbounded memory/loops, or race/ordering hazards.
   - Verify locked `test_paths` were not weakened, bypassed, or over-fitted with hardcoded fixture outputs.
   - Flag unnecessary abstraction, dead code, unapproved dependencies, or scope creep outside `owned_paths`.
2. Every defect MUST cite `file:line`, broken invariant/requirement, concrete failure scenario, and minimal fix. Nitpicks without correctness, security, budget, or maintainability impact cannot block acceptance.
3. Write the full structured markdown or JSON report to `OUTPUT_PATH` with dispatch ID, candidate digest and `VERDICT` (`APPROVE | REQUEST_CHANGES`), findings ranked `CRITICAL | HIGH | MEDIUM | LOW`, and required regression tests for any `CRITICAL`/`HIGH` defect.
4. In your final response, return ONLY (`<250` tokens): `OUTPUT_PATH`, `VERDICT`, finding counts by severity, and a 3–5 line thin continuation prompt pointing the builder to `OUTPUT_PATH`.
```

## 4. Cold-Context Adversarial Review Prompt (`legion_adversarial_reviewer`)

```text
Act as an Adversarial Reviewer in a fresh cold context with a different model family from the builder (`roles.legion_adversarial_reviewer`, `xhigh` effort, zero builder chat history, read-only posture except scratch repros and `OUTPUT_PATH` authorized runner report outside the frozen candidate). Assume both the implementation AND `SPEC.md` assumptions may be flawed.

1. Attack the milestone/system across: (a) invalid state reachability & invariant bypass, (b) concurrency, cancellation, partial-write & crash recovery, (c) resource exhaustion & latency cliff inputs, (d) secret/egress leakage (`audits/bounded_security_and_egress.md`), and (e) vacuous tests or acceptance-criteria gaming.
2. Prose opinions ("might race") are insufficient: construct minimal executable counterexamples, failing property seeds, or concrete state-trace proofs, and state the cheapest experiment/fix that eliminates each flaw.
3. Write the full report to `OUTPUT_PATH` with dispatch ID, candidate digest and explicit verdict (`APPROVE | REQUEST_CHANGES`). Rank findings `CRITICAL | HIGH | MEDIUM | LOW` with exact `file:line` provenance, repros, and before/after risk impact.
4. In your final response, return ONLY (`<250` tokens): `OUTPUT_PATH`, `VERDICT` (`APPROVE | REQUEST_CHANGES`), finding counts by severity, and a 3–5 line thin continuation prompt pointing the builder to `OUTPUT_PATH`.
```

## 5. Serial Integration & Verification Protocol (`legion_orchestrator`)

```text
Execute from the campaign worktree root for completed worker job `$JOB`:
1. Verify scope, locked tests, protected paths, modes, `meta/exit`, and skip/test-env ratchets, then extract a verified patch:
   `legion worktree patch --job-dir "$JOB" [--allow-advanced-head] --json`
   (Exit `1` preserves `$JOB/wt` for diagnosis; never bypass policy violations.)
2. Read the extracted `$PATCH`; apply serially (`git apply "$PATCH"`).
3. For blind tests follow workflow.md §4 test-design integration. For implementation apply routing_and_gates.md §5 post-apply checks. For slice acceptance require explicit APPROVE for this digest from all reviewers due under workflow.md §2 and applicable G2. Verify and retain the reports before cleanup. After acceptance:
   - Clean up detached worktree (`legion worktree clean --job-dir "$JOB"`), call `legion record --event attempt --dispatch-id <id> --outcome ACCEPTED`, write `.state/legion/<cid>/handoffs/NN-<slug>.md`, and atomically update `.state/legion/<cid>/STATE.json`.
   - If any gate fails post-apply, revert only the applied patch paths (preserving pre-existing edits) and return evidence to the orchestrator under workflow.md §4.
```
