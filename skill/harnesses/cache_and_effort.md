# Harness Mechanics: Prefix KV-Cache, Effort Tiers & Standards Split

Distilled from `compa-engine/internal/model`, `ideamachine/src/im/llm.py`, `lowmagic/.github`, and Antigravity Orchestrator benchmarks. Use these rules to prevent silent `10–20x` token-cost blowups in long-horizon coding and agent sessions.

## 1. Prefix KV-Cache Economics

Modern frontier models (`gemini-4-*`, `claude-*-5.5`, `gpt-6.*`, `deepseek-v4.1-*`) discount cached prefix reads by **90–95%** (`0.05x–0.10x` of base input price; `compa-engine` weights cache reads at `0.1x`). Prefix matching walks forward deterministically from token `0` and invalidates **every subsequent token** at the first byte difference.

- *Empirical benchmark (`im-evals` v5.3):* `anthropic/claude-opus-5.5` (`$4/$20` per 1M; direct Anthropic ID `claude-opus-5-5`) with an ephemeral cached system prompt cost `$0.0237/episode` on the 150-ep trial (`$0.0225` on 20-ep smoke); the closest-quality rivals (Gemini 4 Carbon, Qwen 3.8 Max Prime) cost `2.3–2.5x` more.

## 2. Four KV-Cache Invalidation Traps & Mitigations

| Trap | Why It Destroys the Cache | Mitigation |
|---|---|---|
| **1. Mid-thread model switches** (Orchestrator Planner <-> Executor) | Native KV attention tensors are checkpoint-specific; switching `gemini-4-carbon` -> `gemini-4-hydrogen` mid-thread forces a `100%` uncached prefill of the entire history. | Use in-thread Orchestrator switches on short/medium contexts; once context exceeds `~80–100k` tokens, keep **one** trunk model warm and delegate bounded edits/checks to isolated short-context subagents (`consult` pattern) or hand off via a compact file plan into a fresh executor session. |
| **2. Mid-session effort switches** (`low <-> high <-> xhigh`) | Changing `reasoning_effort` / thinking config mid-conversation alters control headers on several providers, breaking prefix continuity. | Lock effort at session start (`high`/`xhigh` for `coding_planner` and `adversarial_auditor`; `low`/`medium` for `coding_executor`). |
| **3. Volatile early tokens & tool table mutations** | Inserting timestamps, session UUIDs, or newly loaded pack tools into the system prompt invalidates 100% of historical turns. | Order prompts strictly static-first (`compa-engine/engine/companion.go`): *(1)* byte-identical system prompt + 1-line pack index -> *(2)* fixed tool declarations -> *(3)* once-written initial context block -> *(4)* append-only updates with rolling `cache_control` breakpoints (`system` + last 3 `Break` turns in `vertexanthropic`/`openai` adapters; Vertex explicit caches require `>=4,096` tokens and regrow after `>25%` growth). |
| **4. Cache TTL expiry across slow commands** | Ephemeral caches expire after `5–10m` of idle time (`geminiCacheTTL = 10m`; Anthropic `5m` default or `1h` at `2x` write cost). | Batch file edits before running multi-minute builds/backtests, background long tasks asynchronously, and compact stale `>150k`-token threads before resuming after a `>10m` gap. |

## 3. Effort Tier Selection (`roles.toml`)

Thinking tokens bill at **output token rates** (`5x` input rate on Gemini 4 and GPT-6.1/6.2). Match effort strictly to task entropy:

- **`low`:** Schema-bound classification, pairwise connection judging (`openai/gpt-6.1-terra` @ `$0.00122/pair`), statement editing (`compa` `editor`), lint/format repair, and deterministic code translations.
- **`medium`:** Multi-file implementation (`coding_executor`), verbatim extraction (`claude-opus-5-5` v5.3), neighborhood synthesis (`inkling-2-small`), and diagnostic orientation turns.
- **`high` / `xhigh`:** Read-only multi-module architecture planning (`coding_planner`) and cold-context bug/causality hunting (`adversarial_auditor`).

## 4. Static Repo Standards (`.github`) vs. Runtime AI Patterns (`ars`)

Never bloat agent context by duplicating static linter rules inside runtime AI skills:

1. **Static Code & Repo Hygiene (`lowmagic/.github/code-standards`):** Target repositories sync unchanged copies of org standards (`docs/org-standards.md`, `docs/org-standards-python.md`, etc. via `.org-standards` and `make sync-standards`) plus repo-local overrides in `docs/standards.md`. Agents read the target repo's `AGENTS.md` and run `make check` (`uv lock --check`, `ruff check`, `ruff format --check`, `mypy --strict`, `pytest -rs`).
2. **Runtime AI & Harness Patterns (`ars`):** Agents load root [SKILL.md](../SKILL.md) (`<= 80 lines`) via global symlink and limit optional guidance to 1–2 relevant specs. Verify all mandatory dependencies before effects, including [roles](../models/roles.toml) and [banlist](../models/banlist.toml) for model selection.
