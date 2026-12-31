# Harness Mechanics: Cold-Context Workflows & Read-Only Boundaries

Distilled from `magicbeans/reports/adversarial_audit.md`, `compa-engine/internal/collect`, and `im-evals`. Use this workflow to eliminate confirmation bias, cross-repo contamination, and secret ingestion during agentic engineering and auditing.

## 1. Builder vs. Cold-Context Auditor Separation

An agent that designed or implemented a module shares every implicit assumption of its own bugs (e.g., trusting a variable named `closed_htf` that was actually stamped `label="left"`, or trusting a green test suite whose assertion passed `0 == 0`).

```mermaid
flowchart LR
  B["Builder Session<br/>coding_planner / coding_executor<br/>Read-Write inside target repo"] -- "make check green +<br/>committed working tree" --> A["Cold-Context Auditor Session<br/>adversarial_auditor (xhigh, zero chat history)<br/>Read-Only mounts + audits/*.md checklist"]
  A -- "Executable failing repros +<br/>Before/After metric table" --> F["Targeted Remediation & Regression Lock<br/>tests/test_adversarial_audit.py"]
```

1. **Zero Shared Conversation State:** Launch `adversarial_auditor` (`google/gemini-4-carbon` or `anthropic/claude-opus-5.5` at `high`/`xhigh` — picking the slot whose vendor family differs from the builder, `cold_context_required = true`) in a fresh conversation or isolated subagent. Pass **zero** builder chat transcripts, commit rationales, or "here is why this works" summaries—pass only the repository path, verification command (`make check`), and the relevant checklist under `audits/`.
2. **Cross-Family Model Independence:** When auditing LLM prompts, extractions, or judge decisions, run an auditor from a **different vendor family** (`cross_family_preferred = true`) so shared pretraining priors do not hide systematic blind spots.
3. **Proof by Executable Falsification:** Prose sign-offs (`"looks causal"`) are worthless. Require the auditor to:
   - Probe edge cases with adversarial synthetic inputs (`+1,800 pt` future flash spikes, 25-hour November DST `fold=1` fall-back, gap-down crashes across resting limits, inverted judge overrides, non-empty trigger counts `>= 10`).
   - Turn every defect into a deterministic regression test (`PYTHONHASHSEED=0 pytest`) and quantify exact before/after metric impact.

## 2. File-Backed Handoffs, Cold Audit Briefs & Thin Continuation Prompts

Never dump full reviews or cross-session handoffs solely to chat or stdout. Every transition produces two parts: a **payload file on disk** and a **thin continuation prompt** (`3–5` lines) printed to the terminal/chat that points the next session to that file.

1. **Deterministic Output Paths:**
   - **Ad-hoc / cross-tool sessions:** `$LEGION_SCRATCH_DIR/handoffs/<repo>-<YYYYMMDD-HHMM>-<slug>.md` and `$LEGION_SCRATCH_DIR/reviews/<repo>-<YYYYMMDD-HHMM>-<slug>.md` (resolved via `legion config scratch` / `config.toml [paths].scratch_dir`; zero `git status` noise, readable across harnesses; fall back to `/tmp/{handoffs,reviews}/...` only when unset or sandbox-restricted).
   - **Legion / persistent campaigns:** `handoffs/NN-<slug>.md` and gitignored `/results/reviews/<NN>-<slug>.md` (or committed `reports/` when retaining a permanent milestone audit trail).
2. **Warm Handoff vs. Cold Audit Brief:**
   - **Warm Handoff** (`Builder -> Builder`, `Compaction -> Resume`, `Reviewer -> Builder`): carries full context, decisions, open questions, and next executable actions.
   - **Cold Audit Brief** (`Builder -> Adversarial Reviewer`): still written to a file to eliminate copy-paste friction, **but stripped of builder rationales**. Include only objective pointers: repo path, target commit SHA or `git diff <base>` range, exact verification command, `SPEC.md` / invariant lines, `audits/*.md` checklist path, and target `OUTPUT_PATH`.
3. **4-Step Adversarial Review Loop:**
   1. **Freeze & Brief:** Snapshot the target diff/SHA and write a Cold Audit Brief with an explicit `OUTPUT_PATH`.
   2. **Dispatch Cold Auditor:** Launch a fresh cross-family session/subagent with a thin prompt pointing to the brief (zero builder chat history).
   3. **Persist Report, Return Summary Only:** Auditor writes the full report (`VERDICT`, `file:line` provenance, executable repros, severity) to `OUTPUT_PATH` and returns `<250` tokens to stdout/chat: `OUTPUT_PATH`, `VERDICT`, counts by severity, and a thin continuation prompt pointing the builder to `OUTPUT_PATH`.
   4. **Triage & Regression Lock:** Builder reads `OUTPUT_PATH`, verifies repros with failing tests, applies minimal fixes, and locks regression tests.

## 3. Multi-Repo Workspace Mount & Scan Guardrails

When a harness mounts parent workspace directories containing sibling personal, client, or employer repositories, enforce four hard boundaries before any `find`, `grep`, `rg`, or file read:

1. **Explicit Repository Allowlist:** Enumerate the exact target subdirectories permitted for read-only inspection and **hard-skip** all other sibling folders. Never write, format, or touch Git state outside `pwd`.
2. **Anchored Directory & Heavy-Artifact Exclusions:**
   - Exclude `.git/`, `.venv/`, `venv/`, `node_modules/`, `__pycache__/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `build/`, `*.backup/`, and binary/database artifacts (`*.duckdb*`, `*.parquet`, `*.sqlite*`, `*.db`, `*.tgz`, `*.tar*`, `*.zst`, `*.mp4`, `*.wav`, `*.png`, `*.pdf`, `*.zip`).
   - **Critical `.gitignore` & Glob Anchoring Rule:** Anchor dataset and output exclusions to the repository root (`--glob '!/data/**' --glob '!/artifacts/**'` or `/data/` in `.gitignore`). **Never** use unanchored `data/` or `**/data/**`, which silently hides or untracks source packages such as `src/<pkg>/data/provider.py` (`magicbeans` Defect 1.5).
3. **Zero-Secret Ingestion:** Never open, read, or grep `.env*`, `*secret*`, `*credential*`, `*token*`, `*.pem`, `*.key`, `*.sops.yaml`, `kubeconfig`, SSH files, or live `config.toml` (inspect committed `config.example.toml` or `.env.example` shapes only).
4. **Structural Abstraction Across Private Boundaries:** When extracting architectural patterns from private or employer repositories, extract **only** abstract schemas, state transitions, and redaction mechanics—strip all internal URLs, hostnames, ticket IDs, account numbers, and proprietary product nouns, then run `uv run ars validate` before staging any commit.
