# Legion: Isolated Worker, Blind Test, Review & Integration Prompts

Self-contained prompts for detached Git worktrees (`prime-runner` heredocs, Antigravity subagents, and Codex workers) covering Deliverables 6, 7, 8, 9, and 10. Workers receive zero orchestrator chat transcripts.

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
2. Stay inside this worktree. Do NOT delegate (`RLM_MAX_DEPTH=0`), commit, push, reset, or alter locked tests. If a locked blind test contradicts `SPEC.md`, leave the test untouched and report the exact conflict with `SPEC.md` line evidence.
3. Run fast verification `Gate G1`: `<gate-command>` until it exits 0 and `git diff --check` is clean.

RETURN REPORT (<400 tokens):
- `STATUS`: `SUCCESS | PARTIAL | FAILED | BLOCKED`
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
2. ANTI-SLOP RULES: Do not assert exact prose substrings on human error messages (check typed error codes/variants); do not mirror implementation formulas; do not mock internal functions (use in-memory `Protocol`/trait fakes at I/O edges only); ensure every test fails meaningfully against the `todo!()`/`NotImplementedError` stub (`0 == 0` vacuous passes forbidden).
3. Verify test syntax, strict typechecking, and clean failure against the stub before returning changed `<test_paths>`.
```

## 3. Independent Cold-Context Code Review Prompt (`legion_code_reviewer`)

```text
Act as an independent Code Reviewer (`roles.legion_code_reviewer`). Always review in a fresh cold context without builder history. Require cross-family independence only for `ADVERSARIAL_REVIEW`, `high-assurance` `CODE_REVIEW`, and LLM-judge audits. Prefer it elsewhere. `legion route` does not enforce it for `standard` `CODE_REVIEW`.
Do NOT defer to builder intent. Inputs: `SPEC.md` (`<lines>`), `PLAN.md` (`<slice-id>`), `git diff <base>` across `owned_paths` + `test_paths`, `Gate G1` output, and `OUTPUT_PATH` (`<e.g., .state/legion/<cid>/reviews/NN-<slug>.md or /tmp/reviews/...>`).

1. Challenge both the code and its underlying assumptions:
   - Verify every `[REQ]` and invariant in `SPEC.md` is enforced without silent fallbacks, swallowed errors, unbounded memory/loops, or race/ordering hazards.
   - Verify locked `test_paths` were not weakened, bypassed, or over-fitted with hardcoded fixture outputs.
   - Flag unnecessary abstraction, dead code, unapproved dependencies, or scope creep outside `owned_paths`.
2. Every defect MUST cite `file:line`, broken invariant/requirement, concrete failure scenario, and minimal fix. Nitpicks without correctness, security, budget, or maintainability impact cannot block acceptance.
3. Write the full structured markdown or JSON report to `OUTPUT_PATH`: `VERDICT` (`APPROVE | REQUEST_CHANGES`), findings ranked `CRITICAL | HIGH | MEDIUM | LOW`, and required regression tests for any `CRITICAL`/`HIGH` defect.
4. In your final response, return ONLY (`<250` tokens): `OUTPUT_PATH`, `VERDICT`, finding counts by severity, and a 3–5 line thin continuation prompt pointing the builder to `OUTPUT_PATH`.
```

## 4. Cold-Context Adversarial Review Prompt (`legion_adversarial_reviewer`)

```text
Act as an Adversarial Reviewer in a fresh cold context with a different model family from the builder (`roles.legion_adversarial_reviewer`, `xhigh` effort, zero builder chat history, read-only posture except scratch repros and `OUTPUT_PATH` `<e.g., .state/legion/<cid>/reviews/NN-<slug>-adversarial.md or /tmp/reviews/...>`). Assume both the implementation AND `SPEC.md` assumptions may be flawed.

1. Attack the milestone/system across: (a) invalid state reachability & invariant bypass, (b) concurrency, cancellation, partial-write & crash recovery, (c) resource exhaustion & latency cliff inputs, (d) secret/egress leakage (`audits/bounded_security_and_egress.md`), and (e) vacuous tests or acceptance-criteria gaming.
2. Prose opinions ("might race") are insufficient: construct minimal executable counterexamples, failing property seeds, or concrete state-trace proofs, and state the cheapest experiment/fix that eliminates each flaw.
3. Write the full report to `OUTPUT_PATH`, ranking findings `CRITICAL | HIGH | MEDIUM | LOW` with exact `file:line` provenance, repros, and before/after risk impact.
4. In your final response, return ONLY (`<250` tokens): `OUTPUT_PATH`, `VERDICT` (`APPROVE | REQUEST_CHANGES`), finding counts by severity, and a 3–5 line thin continuation prompt pointing the builder to `OUTPUT_PATH`.
```

## 5. Serial Integration & Verification Protocol (`legion_orchestrator`)

```text
Execute from the campaign worktree root for completed worker job `$JOB` (`BASE=$(cat "$JOB/base")`):
1. Set `WT="$JOB/wt"`. Before `patch.sh`, the orchestrator must inspect the full worker inventory with `git -C "$WT" status --porcelain -uall` and `git -C "$WT" diff --name-status "$BASE"`. Check untracked files, deletions, both sides of renames and mode changes (`git -C "$WT" diff --summary "$BASE"`). Reject anything outside `owned_paths` or touching locked `test_paths`.
2. Both destination and worker must satisfy `HEAD == $base` (recorded `$BASE`). If an earlier integration advances HEAD, even for disjoint slices, preserve the worker and evidence, reassess intervening commits and revalidate scope, gates and review on the new base. Never blindly rebase or discard work.
3. Build scoped patch: `bash "$PRIME_RUNNER_SCRIPTS/patch.sh" "$JOB" <exact-approved-owned-paths...>`.
4. Read `$JOB/review.patch`; run `git apply --check "$JOB/review.patch" && git apply "$JOB/review.patch"`.
5. Run `Gate G1` + affected integration/regression tests in the campaign worktree. If green and cold review is `APPROVE`:
   - Remove detached worker worktree (`git worktree remove --force "$JOB/wt"`), call `legion record`, write `.state/legion/<cid>/handoffs/NN-<slug>.md`, and atomically update `.state/legion/<cid>/STATE.json`.
   - If any gate fails post-apply, revert only the applied patchPaths (preserving pre-existing edits) and route failure evidence into bounded retry (`<=2`).
```
