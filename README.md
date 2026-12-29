<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/ars-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/ars-lockup-light.svg">
    <img alt="ars" src="assets/ars-lockup-light.svg" width="240">
  </picture>
</p>

**Status:** `active`

Executable, progressive-disclosure knowledge base, live model-routing layer, and cold-context audit suite for AI agent engineering.

`ars` distills battle-tested runtime patterns from production diagnostic harnesses (`compa`, `compa-engine`, `compa-experts`), multi-stage utterance-to-graph pipelines and evaluation suites (`hearsay`, `ideamachine`, `im-evals`, `corral`), and causal quantitative research engines (`beanmachine`, `beanmachine-reports`, `magicbeans`) into low-token, domain-agnostic specifications.

## Admission gate

Every file under **`skill/`** must pass one admission rule: **it is directly consumed by a coding agent, runtime harness, or automated audit.** Repository development infrastructure (`src/`, `tests/`, `snapshots/`, `reports/`, `references/`, `assets/`, `install.sh`) lives at the repo root so agents consuming the installed skill never see `.git/`, tests, or raw research notes.

- **Belongs in `skill/` (runtime AI engineering & reusable agent specs):** live functional model slots (`skill/models/roles.toml`), canonical model registry & matrix (`skill/models/models.toml`, `skill/models/matrix.toml`), and repo lint rules (`skill/models/lint_rules.toml`), context-window topologies, knowledge-pack schemas, structured-output and OpenRouter sub-provider guards, calibrated atomic/anchor evaluation mechanics, KV-cache preservation rules, drop-in cold-context adversarial audit prompts (`skill/audits/`), org-agnostic repo/asset skills (`skill/skills/`), and the `legion` autonomous multi-agent development workflow (`skill/legion/`).
- **Stays in `.github` (static language and repo standards):** Python/Go/SQL/container coding conventions (`uv`, `ruff`, `mypy --strict`, `pytest`, raw parameterized SQL, empty `__init__.py`, Protocol fakes over `unittest.mock`, `.org-standards` sync). Target repositories inherit static standards from `https://github.com/lowmagic/.github/tree/main/code-standards` (`docs/org-standards*.md`); `ars` layers runtime AI mechanics on top without duplicating linter configs across repos.

## Progressive-disclosure design

[skill/SKILL.md](skill/SKILL.md) stays under 80 lines (~75 lines) and acts strictly as a task router. Any agent harness loads near-zero baseline tokens and opens only the 1–2 specifications matching its current task (`<= 150` lines per spec, mechanically enforced by `ars validate`).

```text
skill/                   # Self-contained installed skill payload (symlink target)
  SKILL.md               # Thin task router (<= 80 lines)
  models/                # roles.toml, models.toml, matrix.toml, lint_rules.toml
  blueprints/            # 4 system & harness architectures (<= 150 lines each)
  patterns/              # 3 extraction, rating & adversarial-judge specs (<= 150 lines each)
  harnesses/             # 2 KV-cache/effort & cold-context workflow specs (<= 150 lines each)
  audits/                # 3 drop-in cold-context adversarial audit protocols (<= 150 lines each)
  skills/                # Org-agnostic agent skills (init/, assets/, <= 150 lines each)
  legion/                # Multi-agent autonomous development workflow, gates & prompts (<= 150 lines each)
snapshots/               # OpenRouter provider_snapshot.json cache (maintainer sync/validation)
references/              # Non-skill research/source material (exempt from line budget; leak-scanned)
reports/                 # Cross-repo model drift inventory (repo_model_drift.md)
assets/                  # Repository branding & README lockups
src/ars/                 # Stdlib-only sync, validation, drift-scanning & asset-verification CLI
install.sh               # Idempotent skill symlink + editable CLI installer
```

## Installation across coding harnesses

Use `install.sh` to symlink `skill/` into your harness skill directory and install the editable `ars` CLI (`uv tool install --editable`) so runtime skills such as `assets` can invoke `ars verify-assets` from any repository:

```bash
./install.sh                  # Install ~/.agents/skills/ars -> ./skill + editable ars CLI
./install.sh --all            # Also link ~/.claude/skills, ~/.codex/skills, ~/.config/omp/skills
./install.sh --target <dir>   # Override target skills directory (repeatable)
./install.sh --check          # Verify symlink(s) and CLI
./install.sh --uninstall      # Remove managed symlink(s) and CLI
./install.sh --no-cli         # Manage symlink(s) only
```

## CLI & verification

All runtime tooling uses the Python `>=3.12` standard library (`tomllib`, `urllib.request`, `argparse`) managed with `uv`:

```bash
# 1. Sync snapshots/provider_snapshot.json from OpenRouter /api/v1/models and verify skill/models/roles.toml
uv run ars sync-models

# 2. Validate TOML schemas, skill/SKILL.md links, Markdown line budgets, and zero-leak redaction guards
uv run ars validate

# 3. Scan one or more external repositories for banned/unpinned slugs & missing require_parameters
uv run ars scan-repo ../../lowmagic/ideamachine ../beanmachine ../magicbeans --write-report reports/repo_model_drift.md

# 4. Run full offline CI gate (bash -n, uv lock, ruff check, ruff format --check, mypy --strict, pytest, validate)
make check
```
