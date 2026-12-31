# Prompt Domain: Coding, Delegation Packets & Cold Reviews

Use when drafting prompts for implementation plans, bounded coding tasks, isolated worker packets, warm session handoffs, or context-isolated cold reviews. For full Legion campaign scaffolding (`SPEC.md`/`PLAN.md`), see [../../../legion/prompts_orchestrator.md](../../../legion/prompts_orchestrator.md) and [../../../legion/prompts_workers.md](../../../legion/prompts_workers.md); for Phase 0 architecture or contested refactors, route to `praxis`; for cold-context mechanics and read-only mount rules, see [../../../harnesses/cold_context_workflows.md](../../../harnesses/cold_context_workflows.md).

## 1. Choose the Right Packet Type

| Packet Type | Use When | Contamination / Scope Rule |
|---|---|---|
| **Implementation Plan** | Multi-file change needing a concrete plan before editing | Read-only inspection; output vertical slices, exact paths/contracts, `[OPEN]` blockers, and verification commands; escalate to `praxis` (contested design) or `legion` (multi-worker campaign) |
| **Scoped Coding Task** | Direct single-agent fix, feature, or refactor | Bind exact files/contracts, invariants, exclusions, and verification command |
| **Isolated Worker Packet** | Delegating a bounded slice to a subagent/worktree | Bind identity, disjoint `owned_paths`, read-only inputs, verification, and return fields; keep architecture/integration with primary |
| **Cold-Review Brief** | Independent audit of code, specs, or research | **Strip all builder chat history, rationales, hypotheses, and prior verdicts** |
| **Warm Handoff** | Builder-to-builder resume or post-compaction continuation | Carry active decisions, open blockers, file paths, and next executable command |

## 2. Non-Negotiable Delegation Invariants

1. **Smallest Authorized Packet:** Include only the facts, paths, and constraints required for the slice. Never treat absence from a summary as permission to expand scope or bypass controls.
2. **Primary Owns Judgment:** Keep architecture, ambiguous trade-offs, cross-slice integration, and final acceptance with the primary agent.
3. **Executable Verification Over Prose:** Name the exact test/lint/build command that defines completion (`make check`, `pytest <path>`), plus what counts as a failure or blocker.
4. **File-Backed Reviews:** Every cold review writes its full report to an explicit `OUTPUT_PATH` and returns `<250` tokens to stdout/chat (`OUTPUT_PATH`, `VERDICT`, severity counts, thin continuation prompt).

## 3. Cold-Review Brief Template

Use for both coding and research cold reviews. Pass **zero** builder reasoning or "why this works" prose:

```markdown
## Target & Read-Only Scope
- Repository / root: <path>
- Target revision or diff: <commit SHA or git diff base..head>
- Artifact paths to inspect: <exact files>
- Exclusions: Read-only audit; do not edit files, touch git state, or read secrets/env files.

## Criteria & Checklists
- Invariants / spec: <SPEC.md or contract paths>
- Audit checklist: <e.g., audits/extraction_and_eval_honesty.md or domain rubric>
- Verification commands to run: <exact read-only test/check commands>

## Output Contract
- Write full report to: <OUTPUT_PATH>
- Format: VERDICT (`APPROVE | APPROVE_WITH_NOTES | REVISE_REQUIRED`), findings by severity (`CRITICAL | HIGH | MEDIUM | LOW`) with `file:line` provenance and executable repros where applicable.
- Chat return: `<250` tokens (`OUTPUT_PATH`, `VERDICT`, severity counts, next step).
```

## 4. Scoped Coding / Worker Packet Template

```markdown
## Objective & Boundaries
- Task: <single concrete change and observable promise>
- Workspace / base: <branch, worktree, or commit SHA>
- Owned paths (write allowed): <disjoint paths>
- Read-only references: <specs, interfaces, related files>
- Exclusions: <out-of-scope files, no schema/API breaks, no unsolicited refactors>

## Invariants & Edge Cases
- <hard invariant 1 + 1-sentence causal reason if it changes edge cases>
- <failure / error-handling behavior>

## Verification & Return Contract
- Must pass: <exact commands, e.g., uv run pytest tests/test_foo.py && make check>
- Return: changed files, command outputs, any unresolved assumptions or blockers.
```

## 5. Implementation Plan Prompt Template

Use when you want a concrete, executable plan before any code is modified:

```markdown
## Planning Scope (Read-Only)
- Goal: <observable behavior or refactor outcome>
- Inspect: <target repo / entry-point paths>
- Constraints & Exclusions: <no code edits yet, preserve public APIs / backwards compat, no new deps unless justified>

## Required Plan Structure
1. Public contracts / interfaces to add or change (exact file paths and signatures).
2. Ordered vertical slices: for each slice list `owned_paths`, behavioral goal, failure/edge-case handling, and exact verification command.
3. `[OPEN]` blockers or contested design decisions (<=3 options each; escalate to `praxis` if ownership/boundaries are in dispute, or `legion` if multi-worker execution is warranted).
4. Stop after presenting the plan; wait for approval before editing.
```

## 6. Domain Pre-Emission Check

- Every packet binds objective, exact paths, exclusions, verification command, and return contract.
- Implementation plan prompts enforce read-only inspection, vertical slices, exact contracts, and stop-before-edit.
- Cold-review briefs contain zero builder rationales, hypotheses, or prior verdicts.
- No duplicated language/linter boilerplate already enforced by repo config.
