# Legion: Persistent Repository State, Templates & CLI Automation

Design for surviving context compaction, session restarts, model switches, and quota exhaustion without documentation sprawl or external CLI dependencies.

## 1. Zero-Sprawl Repository & `/.state/` Artifact Layout

Separate durable repo artifacts (committed in git) from ephemeral local state under a **tool-agnostic, gitignored `/.state/` root** (anchored in `.gitignore`). This keeps parallel campaign worktrees conflict-free on merge and lets non-Legion tools share `/.state/<tool>/`:

```text
AGENTS.md                            # Committed: compact (<100 lines) rules, gates & sensitivity
GEMINI.md -> AGENTS.md               # Committed: symlink for Antigravity, Codex & CLI runners
docs/adr/ADR-NNN-*.md                # Committed: immutable ADRs for consequential design choices
.state/legion/<cid>/SPEC.md          # Gitignored: authoritative campaign spec & invariants
.state/legion/<cid>/PLAN.md          # Gitignored: ordered vertical slices, owned_paths & tests
.state/legion/<cid>/STATE.json       # Gitignored: machine-validated execution & semaphore state
.state/legion/<cid>/handoffs/NN-*.md # Gitignored: concise (<1,500 tokens) per-slice handoffs
.state/legion/<cid>/reviews/         # Gitignored: full cold/adversarial review reports
```

- **Explicitly Rejected Sprawl:** Do **not** create root `ARCHITECTURE.md`, `INVARIANTS.md`, `CONCURRENCY.md`, `ERROR-HANDLING.md`, `TESTING.md`, `DEPENDENCIES.md`, or hand-edited `USAGE.md` (all spec rules belong in `SPEC.md`; usage telemetry belongs in `legion record`/`report`).
- **Detached Worker Rule:** Because `/.state/` is gitignored, detached worker worktrees do not inherit it—paste required `SPEC.md` excerpts inline in worker prompts so workers never see orchestrator `STATE.json` or `handoffs/`.

## 2. Portable Repository Instruction Template (`AGENTS.md`)

```markdown
# Project Agent Instructions (Legion)

- **Assurance Tier:** `<lightweight | standard | high-assurance>`
- **Sensitivity Tier:** `<nonsensitive | in_house | local_only>` (`PRIME / intellect-4` external CLI permitted ONLY when `nonsensitive`).
- **Authoritative Truth:** Read `.state/legion/<cid>/{STATE.json,SPEC.md,PLAN.md}` and the latest handoff. Retrieve targeted `file:line` ranges rather than ingesting the full repo.

## Gates & Hygiene
- **Fast Slice Gate (`G1`):** `<e.g., UV_CACHE_DIR=/tmp/uv-cache pytest -q && ruff check && mypy --strict src>`
- **Milestone Gate (`G2`):** `<e.g., make check && jq -e '.prime_allowed == (.sensitivity == "nonsensitive")' .state/legion/<cid>/STATE.json>`
- Anchor `/.state/` and `/artifacts/` at repo root in `.gitignore` (never unanchored `data/`).
- Preserve pre-existing uncommitted user changes. Never run `git push`, publish, or deploy without explicit user authorization.

## Role & Worktree Rules
- **Orchestrator:** Run inside a campaign worktree (`legion/<cid>`), maintain `.state/legion/<cid>/`, enforce `owned_paths` vs. locked `test_paths`, integrate worker patches serially, log via `legion record`, and set or clear `STATE.json.attention`.
- **Workers:** Stay strictly inside assigned `owned_paths` in your detached worktree. Never modify locked blind tests, weaken assertions, add unapproved dependencies, or commit/push.
- **Handoffs & Reviews:** Write full reports to `.state/legion/<cid>/reviews/` (or `handoffs/` / `/tmp/reviews/`) and return only the file path, verdict/severity summary, and a thin continuation prompt.
- **Epistemic Tags:** Label spec/review items `[REQ]`, `[ASSUMPTION]`, `[DECISION: ADR-NNN]`, or `[OPEN]`.
```

## 3. Persistent Execution State Schema (`.state/legion/<cid>/STATE.json`)

Keep `STATE.json` atomically updated at the end of every slice:

```json
{
  "schema_version": 2,
  "campaign_id": "proj-2026-12-22",
  "worktree_path": "../repo-proj-2026-12-22",
  "branch": "legion/proj-2026-12-22",
  "base_ref": "main",
  "declared_scope": ["src/codec.py", "src/session.py"],
  "assurance_tier": "standard",
  "sensitivity": "nonsensitive",
  "stack": "hybrid",
  "prime_allowed": true,
  "prime_status": "ready",
  "git_base_head": "0123456789abcdef0123456789abcdef01234567",
  "current_slice": "02-frame-codec",
  "last_verified_slice": "01-transport-stub",
  "completed_slices": ["01-transport-stub"],
  "pending_slices": ["02-frame-codec", "03-session-fsm"],
  "blocked_slices": [],
  "retry_counts": {"02-frame-codec": 0},
  "max_retries_per_slice": 2,
  "active_assignments": [
    {"id": "slice-02-impl", "slice": "02-frame-codec", "role": "legion_prime_worker", "model": "intellect-4", "owned_paths": ["src/codec.py"], "locked_test_paths": ["tests/test_codec.py"], "status": "in_progress"}
  ],
  "gates": {"g1_fast": "pytest -q && ruff check && mypy --strict src", "g2_milestone": "make check"},
  "attention": null,
  "open_questions": [],
  "next_executable_action": "Verify slice-02-impl worktree against G1, run fresh cold review per assurance tier, and integrate.",
  "updated_utc": "2026-12-22T20:30:00Z"
}
```
When a semaphore opens, set `attention` to `{"state": "ready_for_merge|needs_input|blocked", "summary": "...", "artifact": "...", "opened_utc": "..."}` and clear it to `null` on close/merge.

## 4. Authoritative Telemetry & Reporting (`legion record` / `legion report`)

Delegate all usage logging and analytics to `goetics/legion` (zero-lock append-only JSONL under `$XDG_STATE_HOME/legion/telemetry/{tasks,attempts,quota_snapshots}.jsonl`; DuckDB analytics via `legion report`). Keep `STATE.json` authoritative for repo-local slice progression and never maintain a hand-edited usage ledger:

```bash
# Record each worker attempt after `legion exec` (--dispatch-id auto-fills metadata & duration)
legion record --event attempt --dispatch-id <id> \
  --outcome <ACCEPTED|TEST_FAILURE|REVIEW_REJECTION> [--slice <slug>] [--notes <str>] --json

# Or record a native subagent attempt directly (transitions --lease-id to pending_poll_release)
legion record --event attempt --campaign-id <cid> --task-id <tid> --attempt-id <aid> \
  --provider <google|openai|prime|local> --model <slug> --kind <kind> \
  --outcome <ACCEPTED|STALL_RETRY|TEST_FAILURE|REVIEW_REJECTION|ERROR|CANCELLED> \
  [--lease-id <id>] [--slice <slug>] [--role <role>] [--effort <effort>] \
  [--input-tokens <n>] [--output-tokens <n>] [--duration-sec <f>] [--cost-usd <f>] --json

# Record terminal task status (final-provider/model nullable on BLOCKED/FAILED)
legion record --event task --campaign-id <cid> --task-id <tid> --kind <kind> \
  --status <COMPLETED|FAILED|BLOCKED|CANCELLED> [--final-provider <p>] [--final-model <slug>] --json

# Query first-pass acceptance, correction cycles vs. stall retries, and weekly reserve burn
legion report --since 14d [--provider google|openai|all] [--campaign-id <cid>] --json
```

## 5. Slice Handoff Template (`.state/legion/<cid>/handoffs/NN-<slug>.md`, `<= 1,500` Tokens)

```markdown
# Handoff `NN-<slug>`

- **Status & Base:** `VERIFIED` | Base `HEAD`: `<sha>` | Assurance: `<tier>` | Sensitivity: `<tier>`
- **Completed Scope:** `<1-3 bullets of delivered behavior and exact modified/added paths>`
- **Contract & Invariant Deltas:** `<public types/APIs stabilized, ADR links, or "none">`
- **Verification & Review Disposition:**
  - `Gate G1`: `<command -> pass count & duration>`
  - `Cold Review`: `<reviewer model, finding counts by severity, fixes & regression tests added>`
- **Uncertainties & Blockers:** `<tagged [ASSUMPTION] / [OPEN] items or blocked slices>`
- **Next-Session Minimal Read List (`<= 6` files):** `STATE.json`, `PLAN.md`, `SPEC.md#<section>`, `<2-3 target source/test files>`
- **Next Executable Action:** `<exact command or worker dispatch for next slice>`
- **Resource Delta:** `<measured tokens/cost from legion report or explicit "unavailable (null)">`
```

## 6. Recommended Zero-Dependency Automation & Tooling

Keep target repositories portable across languages without custom orchestration CLIs:

- **Detached Worktree Runner (`prime-runner`).** Use `run.sh '<Gate G1>'` (`--autonomous --autonomous-max-turns 15 --autonomous-gate`, `RLM_MAX_DEPTH=0`) for `nonsensitive` tasks. Set `WT="$JOB/wt"` and `BASE=$(cat "$JOB/base")`.
  1. Before `patch.sh`, the orchestrator must inspect the full worker inventory with `git -C "$WT" status --porcelain -uall` and `git -C "$WT" diff --name-status "$BASE"`. Check untracked files, deletions, both sides of renames and mode changes (`git -C "$WT" diff --summary "$BASE"`). Reject anything outside `owned_paths` or touching locked `test_paths`.
  2. Both destination and worker must satisfy `HEAD == $base` (recorded `$BASE`). If an earlier integration advances HEAD, even for disjoint slices, preserve the worker and evidence, reassess intervening commits and revalidate scope, gates and review on the new base. Never blindly rebase or discard work.
  3. Pass only approved files to `patch.sh "$JOB" <files...>` and inspect the patch before `git apply --check`. The helper has no assignment or test lock data.
- **Native Harness Fan-Out (`in_house`):** Use Antigravity `invoke_subagent` / `run_workflow` (`workspace="branch"` or `"share"`, `with_budget`) or Codex isolated worktree sub-sessions when `sensitivity != "nonsensitive"` or `prime-agent` is offline.
- **Deterministic `jq` Checkpoint & `legion report` Rollups (Zero LLM Tokens):**
  ```bash
  # Enforce sensitivity invariant and disjoint slice sets in STATE.json
  jq -e '(.prime_allowed == (.sensitivity == "nonsensitive")) and ((.completed_slices - (.completed_slices - .pending_slices)) | length == 0)' .state/legion/<cid>/STATE.json

  # Inspect attention in this campaign worktree and report 14-day telemetry
  jq .attention .state/legion/<cid>/STATE.json
  legion report --since 14d --json
  ```
