# Legion: Persistent Repository State, Templates & CLI Automation

Design for surviving context compaction, session restarts, model switches, and quota exhaustion without documentation sprawl or external CLI dependencies.

## 1. Zero-Sprawl Repository Artifact Selection

Keep **one** authoritative location per concern. Prune redundant root markdown files that drift across autonomous turns:

```text
AGENTS.md                # Compact (<100 lines) operational rules, gates & sensitivity tier
GEMINI.md -> AGENTS.md   # Symlink so Antigravity, Codex & CLI runners read identical instructions
SPEC.md                  # Single authoritative spec (requirements, boundaries, invariants, contracts)
PLAN.md                  # Ordered vertical slices, owned_paths, test_paths & backlog
STATE.json               # Machine-validated execution checkpoint & active routing state
docs/adr/ADR-NNN-*.md    # Immutable architectural decision records for consequential changes
handoffs/NN-<slug>.md    # Concise (<1,500 tokens) immutable per-slice recovery summaries
results/usage.jsonl      # Append-only measured/null token & cost ledger (gitignored under /results/)
results/reviews/         # Gitignored full cold/adversarial review reports & audit briefs
```

- **Explicitly Rejected Sprawl:** Do **not** create separate `ARCHITECTURE.md`, `INVARIANTS.md`, `CONCURRENCY.md`, `ERROR-HANDLING.md`, `TESTING.md`, or `DEPENDENCIES.md` (all belong as numbered sections inside `SPEC.md` + `pyproject.toml`/`Cargo.toml` lockfiles); merge `ROADMAP.md` + `BACKLOG.md` into `PLAN.md` during build; eliminate hand-edited `USAGE.md` prose (aggregate on demand directly from `results/usage.jsonl` with `jq`).

## 2. Portable Repository Instruction Template (`AGENTS.md`)

```markdown
# Project Agent Instructions (Legion)

- **Assurance Tier:** `<lightweight | standard | high-assurance>`
- **Sensitivity Tier:** `<nonsensitive | in_house | local_only>` (`PRIME / intellect-4` external CLI permitted ONLY when `nonsensitive`).
- **Authoritative Truth:** Read `STATE.json`, `SPEC.md`, `PLAN.md`, and `handoffs/<last_verified_slice>.md`. Do not ingest the full repository; retrieve targeted `file:line` ranges.

## Gates & Hygiene
- **Fast Slice Gate (`G1`):** `<e.g., UV_CACHE_DIR=/tmp/uv-cache pytest -q && ruff check && mypy --strict src>`
- **Milestone Gate (`G2`):** `<e.g., make check && jq -e '.prime_allowed == (.sensitivity == "nonsensitive")' STATE.json>`
- Anchor `/results/` and `/artifacts/` at repo root in `.gitignore` (never unanchored `data/`).
- Preserve pre-existing uncommitted user changes. Never run `git push`, publish, or deploy without explicit user authorization.

## Role & Worktree Rules
- **Orchestrator:** Maintain `STATE.json` and `PLAN.md`, enforce `owned_paths` vs. locked `test_paths`, integrate worktree patches serially, and append `results/usage.jsonl` (record unavailable counts as `null`; never estimate from character length).
- **Workers:** Stay strictly inside assigned `owned_paths` in your detached worktree. Never modify locked blind tests, weaken assertions, add unapproved dependencies, or commit/push.
- **Handoffs & Reviews:** Never dump full reviews or handoffs solely to stdout/chat. Write full reports to `results/reviews/` (or `handoffs/` / `/tmp/reviews/` ad-hoc) and return only the file path, verdict/severity summary, and a thin continuation prompt pointing the next session to that file.
- **Epistemic Tags:** Label spec/review items `[REQ]`, `[ASSUMPTION]`, `[DECISION: ADR-NNN]`, or `[OPEN]`.
```

## 3. Persistent Execution State Schema (`STATE.json`)

Keep `STATE.json` atomically updated at the end of every slice:

```json
{
  "schema_version": 1,
  "campaign_id": "proj-2026-12-22",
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
    {
      "id": "slice-02-impl",
      "slice": "02-frame-codec",
      "role": "legion_prime_worker",
      "model": "intellect-4",
      "owned_paths": ["src/codec.py"],
      "locked_test_paths": ["tests/test_codec.py"],
      "status": "in_progress"
    }
  ],
  "gates": {
    "g1_fast": "pytest -q && ruff check && mypy --strict src",
    "g2_milestone": "make check"
  },
  "open_questions": [],
  "next_executable_action": "Verify slice-02-impl worktree against G1, run cross-family cold review, and integrate.",
  "updated_utc": "2026-12-22T20:30:00Z"
}
```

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

## 5. Slice Handoff Template (`handoffs/NN-<slug>.md`, `<= 1,500` Tokens)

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
- **Resource Delta:** `<measured tokens/cost from usage.jsonl or explicit "unavailable (null)">`
```

## 6. Recommended Zero-Dependency Automation & Tooling

Keep target repositories portable across languages without custom orchestration CLIs:

- **Detached Worktree Runner (`prime-runner`):** Use `run.sh '<Gate G1>'` (`--autonomous --autonomous-max-turns 15 --autonomous-gate`, `RLM_MAX_DEPTH=0`) for `$0` `nonsensitive` tasks and `patch.sh "$JOB" <owned_paths...>` for path-locked patch extraction before `git apply --check`.
- **Native Harness Fan-Out (`in_house`):** Use Antigravity `invoke_subagent` / `run_workflow` (`workspace="branch"` or `"share"`, `with_budget`) or Codex isolated worktree sub-sessions when `sensitivity != "nonsensitive"` or `prime-agent` is offline.
- **Deterministic `jq` Checkpoint & `legion report` Rollups (Zero LLM Tokens):**
  ```bash
  # Enforce sensitivity invariant and disjoint slice sets in STATE.json
  jq -e '(.prime_allowed == (.sensitivity == "nonsensitive")) and ((.completed_slices - (.completed_slices - .pending_slices)) | length == 0)' STATE.json

  # Summarize first-pass acceptance, correction cycles, and weekly quota burn via DuckDB
  legion report --since 14d --json
  ```
