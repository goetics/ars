---
name: init
description: >-
  Multi-org repository initialization dispatcher. Routes new repositories by (org, repo_kind):
  delegates lowmagic projects to lowmagic/bootstrap/new.sh with clean provenance, runs a
  lightweight .github-driven init with a mandatory verification gate for goetics, applies a
  minimal baseline for nathancurry personal repos, and fails closed on deployment repos.
---

# Multi-Org Repository Initialization Dispatcher

Initialize new repositories across `goetics`, `lowmagic`, and `nathancurry` without duplicating `lowmagic/bootstrap` or leaking `lowmagic` ceremony into `goetics`.

## 1. Inputs & Preflight Validation

Resolve and validate all inputs before creating any directory or file:

- **Required:**
  - `dest`: target directory path. Must not exist; `basename(dest)` must match `^[a-z][a-z0-9-]*$`.
  - `org`: one of `goetics`, `lowmagic`, `nathancurry`.
  - `repo_kind`: one of `project`, `personal`, `deployment`.
  - `description`: concise one-line summary of what the repository does.
- **Optional:**
  - `topics`: space-separated `lowmagic` code-standards topics (e.g., `python`, `go`) when `org == lowmagic`.
  - `lifecycle`: initial `goetics` lifecycle state (`experimental` default, or `active`, `stable`, `archived`).
  - `stack`: primary language/toolchain (`python`, `go`, `none`) for `goetics` or `nathancurry`.

**Scope guard:** This skill initializes **new** repositories only. Graduating an existing `goetics` repo to `lowmagic` preserves git history and reconciles module paths, CI, and standards—refuse to run `init` on an existing directory or for graduation.

## 2. `(org, repo_kind)` Dispatch Matrix

| `org` | `repo_kind` | Action |
| :--- | :--- | :--- |
| `lowmagic` | `project` | Delegate to `lowmagic/bootstrap/new.sh` (Section 3). Never re-implement `new.sh` in prose. |
| `goetics` | `project` | Run lightweight `goetics` init + mandatory verification gate (Section 4). |
| `nathancurry` | `personal` | Run minimal personal baseline (Section 5). No `nathancurry/.github` repo is required. |
| *any* | `deployment` | **Fail closed.** Refuse auto-generation (Section 6). |
| *other* | *other* | **Fail fast.** Report the invalid `(org, repo_kind)` pairing and ask the user to confirm. |

## 3. `lowmagic` Project Dispatch (`lowmagic/bootstrap`)

1. **Resolve clean generator provenance:** Use a local `lowmagic/bootstrap` checkout **only** if `git status --porcelain` is empty, it is on `main`, and it is up to date with `origin/main` (when network is reachable). Otherwise shallow-clone `https://github.com/lowmagic/bootstrap` (`--depth 1 --branch main`) into a temporary directory. Reject dirty or stale local checkouts unless explicitly authorized.
2. **Guard environment overrides:** Unset any inherited `ORG` environment variable (unless the caller explicitly passed a verified clean `ORG` override) so `new.sh` clones canonical `https://github.com/lowmagic/.github` at `main`.
3. **Execute generator:** Run `new.sh <dest> <description> [topic...]`. Never run `gh repo create` or `git push`.
4. **Verify & report provenance:** Confirm `git -C <dest> rev-parse --show-object-format` is `sha1`, `git -C <dest> status --porcelain` is empty, and `git -C <dest> rev-list --count HEAD` is `1`. Report both the `lowmagic/bootstrap` commit SHA and the `lowmagic/.github` standards SHA (from the initial commit message) plus the printed `gh repo create` command.

## 4. `goetics` Project Init (Lightweight + Verification Gate)

Do **not** import `lowmagic` ceremony (`.org-standards`, `sync.sh`, `docs/org-standards*.md`, `docs/SPEC.md`/`ROADMAP.md` deviations, or `standards-check.yml`).

1. **Load org defaults:** Read `STANDARDS.md`, `templates/AGENTS.md`, and `templates/LICENSE` from a clean `main` checkout of `goetics/.github` (or `https://github.com/goetics/.github`).
2. **Acquire directory & init git:** Create `<dest>` atomically (`mkdir <dest>`), then run `git -C <dest> init -b main --object-format=sha1`.
3. **Scaffold starter files:**
   - `README.md`: project title, `**Status:** \`<lifecycle>\`` (default `experimental`), 1-line `description`, and concise run/`make check` instructions.
   - `LICENSE`: copy `goetics/.github/templates/LICENSE` (MIT) with the current year.
   - `AGENTS.md`: copy `goetics/.github/templates/AGENTS.md` and resolve **every** bracketed `[...]` placeholder (delete the `Skills:` line if the repo does not ship skills).
   - `.gitignore`: `.env`, `/.state/`, `/data/`, `/artifacts/` (root-anchored so `src/**/data/` is never masked), editor/OS temp files, and stack caches (`.venv/`, `__pycache__/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/` for Python).
   - `Makefile`: single offline `make check` target running substantive lint/format/type/test checks for `stack` (or a real repo-hygiene check when `stack == none`—never a vacuous no-op).
4. **Mandatory Post-Init Verification Gate (must pass before commit):**
   - [ ] Required files exist: `README.md`, `LICENSE`, `AGENTS.md`, `.gitignore`, `Makefile`.
   - [ ] `README.md` declares a valid lifecycle state (`experimental`, `active`, `stable`, or `archived`).
   - [ ] Zero unresolved `[...]` placeholders remain in `AGENTS.md` or `README.md`.
   - [ ] `git -C <dest> rev-parse --show-object-format` outputs `sha1` and branch is `main`.
   - [ ] `make -C <dest> check` exits `0` offline.
   - [ ] Stage all files, create one initial commit (`chore: initialize <name>`), and confirm `git -C <dest> status --porcelain` is empty.
5. **Publish handoff:** Never push or create remote repos automatically. Print:
   `cd <dest> && gh repo create goetics/<name> --public --source . --push`

## 5. `nathancurry` Personal Baseline (`repo_kind: personal`)

Personal repos under `nathancurry` have no `.github` org repo. Keep setup minimal:

1. Create `<dest>` atomically (`mkdir <dest>`) and run `git -C <dest> init -b main --object-format=sha1`.
2. Write `README.md` (name + 1-line `description`), `.gitignore` (`.env` + stack caches), and `LICENSE` only if requested. Do not force `AGENTS.md` or org ceremony unless requested.
3. Verify `git -C <dest> rev-parse --show-object-format` is `sha1`, create one initial commit (`chore: initialize <name>`), confirm a clean tree, and print:
   `cd <dest> && gh repo create nathancurry/<name> --private --source . --push`

## 6. Deployment Repos (`repo_kind: deployment`) — Fail Closed

Deployment repos (project deployments `<name>-deployment`, house deployments, and standalone infra repos) live under the personal `nathancurry` account but follow strict `lowmagic` deployment and `sops`/age encryption rules. `lowmagic/bootstrap/new.sh` does **not** generate compliant deployment repos (passing `ansible` only copies standards).

- **Refuse** auto-generation and never silently fall back to Section 5 personal hygiene.
- Direct the user to [lowmagic deployment-repo standards](https://github.com/lowmagic/.github/blob/main/code-standards/README.md#deployment-repos) or to reuse an existing house deployment repo until a dedicated, CI-tested deployment generator exists.
