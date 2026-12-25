# AGENTS.md

Agent contract for `goetics/ars`.

- **Verify:** Run `make check` offline before committing or pushing changes. Do not weaken, skip, or delete tests or linters to pass.
- **Public repo:** No secrets, PII, or personal paths.
- **Standards:** Follow [goetics/.github/STANDARDS.md](https://github.com/goetics/.github/blob/main/STANDARDS.md).
- **Visual Identity:** Follow [goetics/.github/BRAND.md](https://github.com/goetics/.github/blob/main/BRAND.md) for marks, favicons, and social cards.
- **Skills:** Read [SKILL.md](SKILL.md) first; this repo ships agent skills under `SKILL.md` and `skills/*/SKILL.md`.
- **Boundaries:**
  - Owned source: `src/`, `tests/`, `models/`, `blueprints/`, `patterns/`, `harnesses/`, `audits/`, `legion/`, `skills/`
  - Never commit local data, caches, or run artifacts (`data/`, `artifacts/`, `.env`).
  - Keep dependencies minimal; prefer stdlib and commit lockfiles (`uv.lock`).
- **Commits:** Small, imperative commits (`feat:`, `fix:`, `docs:`, `refactor:`). Never run `git push`, tag, or publish without explicit user authorization.
