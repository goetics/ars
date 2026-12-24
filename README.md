<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/goetics-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/goetics-lockup-light.svg">
    <img alt="goetics" src="docs/assets/goetics-lockup-light.svg" width="240">
  </picture>
</p>

Executable, progressive-disclosure knowledge base, live model-routing layer, and cold-context audit suite for AI agent engineering.

`goetics` distills battle-tested runtime patterns from production diagnostic harnesses (`compa`, `compa-engine`, `compa-experts`), multi-stage utterance-to-graph pipelines and evaluation suites (`hearsay`, `ideamachine`, `im-evals`, `corral`), and causal quantitative research engines (`beanmachine`, `beanmachine-reports`, `magicbeans`) into low-token, domain-agnostic specifications.

## Admission gate

Every file in this repository must pass one admission rule: **it is directly consumed by a coding agent, runtime harness, or automated audit.**

- **Belongs in `goetics` (runtime AI engineering & reusable agent specs):** live functional model slots (`models/roles.toml`) and fossil banlists (`models/banlist.toml`), context-window topologies, knowledge-pack schemas, structured-output and OpenRouter sub-provider guards, calibrated atomic/anchor evaluation mechanics, KV-cache preservation rules, drop-in cold-context adversarial audit prompts, org-agnostic asset production skills (`skills/assets/`), and the `legion` autonomous multi-agent development workflow (`legion/`).
- **Stays in `.github` (static language and repo standards):** Python/Go/SQL/container coding conventions (`uv`, `ruff`, `mypy --strict`, `pytest`, raw parameterized SQL, empty `__init__.py`, Protocol fakes over `unittest.mock`, `.org-standards` sync). Target repositories inherit static standards from `https://github.com/lowmagic/.github/tree/main/code-standards` (`docs/org-standards*.md`); `goetics` layers runtime AI mechanics on top without duplicating linter configs across repos.

## Progressive-disclosure design

Root [SKILL.md](SKILL.md) stays under 80 lines (~60 lines) and acts strictly as a task router. Any agent harness loads near-zero baseline tokens and opens only the 1–2 specifications matching its current task (`<= 150` lines per spec, mechanically enforced by `goetics validate`).

```text
SKILL.md                 # Thin task router (<= 80 lines)
models/                  # roles.toml, banlist.toml, OpenRouter provider_snapshot.json
blueprints/              # 4 system & harness architectures (<= 150 lines each)
patterns/                # 3 extraction, rating & adversarial-judge specs (<= 150 lines each)
harnesses/               # 2 KV-cache/effort & cold-context workflow specs (<= 150 lines each)
audits/                  # 3 drop-in cold-context adversarial audit protocols (<= 150 lines each)
skills/                  # Org-agnostic agent skills (e.g., skills/assets/SKILL.md, <= 150 lines each)
legion/                  # Multi-agent autonomous development workflow, gates & prompts (<= 150 lines each)
reports/                 # Cross-repo model drift inventory (repo_model_drift.md)
src/goetics/             # Stdlib-only sync, validation & drift-scanning CLI
```

## Global symlink setup across coding harnesses

Symlink this repository once into each local harness's global skill directory so every workspace inherits the live router and `models/roles.toml` automatically:

```bash
REPO_DIR="$(pwd)"

# Antigravity (agy CLI & IDE) + cross-agent ~/.agents directory
mkdir -p ~/.agents/skills
ln -sfn "$REPO_DIR" ~/.agents/skills/goetics

# Claude Code
mkdir -p ~/.claude/skills
ln -sfn "$REPO_DIR" ~/.claude/skills/goetics

# Codex CLI
mkdir -p ~/.codex/skills
ln -sfn "$REPO_DIR" ~/.codex/skills/goetics

# omp / custom harness skill path
mkdir -p ~/.config/omp/skills
ln -sfn "$REPO_DIR" ~/.config/omp/skills/goetics
```

## CLI & verification

All runtime tooling uses the Python `>=3.12` standard library (`tomllib`, `urllib.request`, `argparse`) managed with `uv`:

```bash
# 1. Sync models/provider_snapshot.json from OpenRouter /api/v1/models and verify roles.toml
uv run goetics sync-models

# 2. Validate TOML schemas, SKILL.md links, Markdown line budgets, and zero-leak redaction guards
uv run goetics validate

# 3. Scan one or more external repositories for banned/unpinned slugs & missing require_parameters
uv run goetics scan-repo ../../lowmagic/ideamachine ../../lowmagic/beanmachine ../magicbeans --write-report reports/repo_model_drift.md

# 4. Run full offline CI gate (uv lock, ruff check, ruff format --check, mypy --strict, pytest, validate)
make check
```
