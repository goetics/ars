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

## 2. Multi-Repo Workspace Mount & Scan Guardrails

When a harness mounts parent workspace directories containing sibling personal, client, or employer repositories, enforce four hard boundaries before any `find`, `grep`, `rg`, or file read:

1. **Explicit Repository Allowlist:** Enumerate the exact target subdirectories permitted for read-only inspection and **hard-skip** all other sibling folders. Never write, format, or touch Git state outside `pwd`.
2. **Anchored Directory & Heavy-Artifact Exclusions:**
   - Exclude `.git/`, `.venv/`, `venv/`, `node_modules/`, `__pycache__/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `build/`, `*.backup/`, and binary/database artifacts (`*.duckdb*`, `*.parquet`, `*.sqlite*`, `*.db`, `*.tgz`, `*.tar*`, `*.zst`, `*.mp4`, `*.wav`, `*.png`, `*.pdf`, `*.zip`).
   - **Critical `.gitignore` & Glob Anchoring Rule:** Anchor dataset and output exclusions to the repository root (`--glob '!/data/**' --glob '!/artifacts/**'` or `/data/` in `.gitignore`). **Never** use unanchored `data/` or `**/data/**`, which silently hides or untracks source packages such as `src/<pkg>/data/provider.py` (`magicbeans` Defect 1.5).
3. **Zero-Secret Ingestion:** Never open, read, or grep `.env*`, `*secret*`, `*credential*`, `*token*`, `*.pem`, `*.key`, `*.sops.yaml`, `kubeconfig`, SSH files, or live `config.toml` (inspect committed `config.example.toml` or `.env.example` shapes only).
4. **Structural Abstraction Across Private Boundaries:** When extracting architectural patterns from private or employer repositories, extract **only** abstract schemas, state transitions, and redaction mechanics—strip all internal URLs, hostnames, ticket IDs, account numbers, and proprietary product nouns, then run `uv run goetics validate` before staging any commit.
