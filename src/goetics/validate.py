from __future__ import annotations

import hashlib
import re
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from goetics.catalog import (
    BanlistConfig,
    RolesConfig,
    load_banlist_config,
    load_provider_snapshot,
    load_roles_config,
    verify_roles_against_snapshot,
)

SKILL_MAX_LINES = 80
SPEC_MAX_LINES = 150
REPORT_MAX_LINES = 260

SPEC_DIRECTORIES: tuple[str, ...] = ("blueprints", "patterns", "harnesses", "audits")

ALLOWED_URL_HOSTS: frozenset[str] = frozenset(
    {
        "openrouter.ai",
        "api.typesafe.ai",
        "docs.typesafe.ai",
        "github.com",
        "antigravity.google",
        "example.com",
        "example.org",
        "localhost",
        "127.0.0.1",
    }
)

# Opaque SHA-256 digests of employer-specific and proprietary infrastructure tokens so no literal
# forbidden strings reside anywhere in the repository while validation deterministically rejects them.
FORBIDDEN_TOKEN_SHA256: frozenset[str] = frozenset(
    {
        "7d3b5c83009fadf734c06eeecd7fbe256c69f71c8ba0429e4d7ad5f54b2e4097",
        "d1f6a0b482e1186e9e185284cbc46751b4d0ddd6c510abeadc21ce798ee192d6",
        "a54ce7f02f9eaaccc5f131b8877f32a66099360f15e095adf2e105e0e1202851",
        "1363a67b09edbe8bceb691ddb876ec0f9086c8854cbaca1b6cc0526c28b5ee56",
        "f74e4963b86776cdf3506f45b4a5e8602186b483eb129236059abbc97d39a854",
        "9120a0897c3c536d8bfac64596434b4aafc69a7d9af7190037ff5d21bc57990d",
        "07d3e64ced733d45d8db82c1709e83ecd3bb0e4fdc2593fdb0bf1831b524a60e",
        "caac7558179fa0802ac4f3dfc78a3f63bff11efd71f048bc6cd618ec66e4ce19",
    }
)

SKIP_SCAN_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "dist",
        "build",
    }
)

SKIP_SCAN_SUFFIXES: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".png",
        ".jpg",
        ".jpeg",
        ".pdf",
        ".zip",
        ".tgz",
        ".gz",
        ".tar",
        ".duckdb",
        ".parquet",
        ".sqlite",
        ".db",
        ".lock",
    }
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("openrouter_or_openai_key", re.compile(r"\bsk-(?:or-v1|proj|live)-[A-Za-z0-9_-]{16,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b")),
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("user_home_path", re.compile(r"(?<![A-Za-z0-9_])/(?:home|Users)/[A-Za-z0-9._-]+/")),
    (
        "internal_corporate_hostname",
        re.compile(r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\.(?:corp|internal|intranet|lan|localdomain)\b"),
    ),
)

EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))\b")
URL_RE = re.compile(r"https?://[^\s)>\]\"'`]+")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)\s]+)?\)")
BACKTICK_PATH_RE = re.compile(
    r"`((?:models|blueprints|patterns|harnesses|audits|reports)/[A-Za-z0-9._/-]+\.(?:md|toml|json))`"
)


@dataclass(frozen=True)
class ValidationReport:
    checked_files: int
    skill_links_checked: int
    markdown_files_checked: int
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _check_roles_not_banned(roles_cfg: RolesConfig, banlist_cfg: BanlistConfig) -> list[str]:
    errors: list[str] = []
    for role in roles_cfg.roles.values():
        slots = (
            ("primary", role.primary),
            ("fallback", role.fallback),
            ("harness_alias", role.harness_alias),
            ("fallback_harness_alias", role.fallback_harness_alias),
            ("pinned_direct_slug", role.pinned_direct_slug),
            ("smoke_test_slug", role.smoke_test_slug),
            ("local_embedding_slug", role.local_embedding_slug),
            ("local_asr_slug", role.local_asr_slug),
        )
        for slot_name, slug in slots:
            if slug is None:
                continue
            errors.extend(
                f"roles.{role.name}.{slot_name} ({slug!r}) violates banlist rule {rule.rule_id!r}"
                for rule in banlist_cfg.rules
                if rule.compiled.fullmatch(slug) or rule.compiled.search(slug)
            )
    return errors


def extract_skill_paths(skill_text: str) -> tuple[str, ...]:
    found: list[str] = []
    for match in MD_LINK_RE.finditer(skill_text):
        target = match.group(1).strip()
        if not target.startswith(("http://", "https://", "mailto:")):
            found.append(target)
    found.extend(match.group(1).strip() for match in BACKTICK_PATH_RE.finditer(skill_text))
    return tuple(dict.fromkeys(found))


def _check_skill_routing(repo_root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    skill_path = repo_root / "SKILL.md"
    if not skill_path.is_file():
        return 0, ["missing root SKILL.md router"]

    skill_text = skill_path.read_text(encoding="utf-8")
    referenced = extract_skill_paths(skill_text)
    if not referenced:
        errors.append("SKILL.md does not reference any target files")

    resolved_rel: set[str] = set()
    for ref in referenced:
        candidate = (repo_root / ref).resolve()
        try:
            rel = candidate.relative_to(repo_root.resolve())
        except ValueError:
            errors.append(f"SKILL.md path {ref!r} escapes repository root")
            continue
        if not candidate.exists():
            errors.append(f"SKILL.md references non-existent path {ref!r}")
            continue
        resolved_rel.add(rel.as_posix())

    required_targets: list[str] = ["models/roles.toml", "models/banlist.toml"]
    for directory in SPEC_DIRECTORIES:
        dir_path = repo_root / directory
        if not dir_path.is_dir():
            errors.append(f"missing required specification directory {directory!r}")
            continue
        md_files = sorted(dir_path.glob("*.md"))
        if not md_files:
            errors.append(f"specification directory {directory!r} contains no Markdown specs")
        required_targets.extend(md.relative_to(repo_root).as_posix() for md in md_files)

    errors.extend(
        f"orphan specification {req!r} is not routed from SKILL.md"
        for req in required_targets
        if req not in resolved_rel
    )

    return len(referenced), errors


def _check_markdown_budgets(repo_root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    checked = 0

    for md_path in sorted(repo_root.rglob("*.md")):
        rel_parts = md_path.relative_to(repo_root).parts
        if any(part in SKIP_SCAN_DIRS for part in rel_parts):
            continue
        checked += 1
        rel = md_path.relative_to(repo_root).as_posix()
        line_count = len(md_path.read_text(encoding="utf-8").splitlines())
        if rel == "SKILL.md":
            limit = SKILL_MAX_LINES
        elif rel.startswith("reports/"):
            limit = REPORT_MAX_LINES
        else:
            limit = SPEC_MAX_LINES
        if line_count > limit:
            errors.append(f"{rel} has {line_count} lines (exceeds budget of {limit} lines)")

    return checked, errors


def _scan_file_for_leaks(path: Path, rel_posix: str) -> list[str]:
    errors: list[str] = []
    # Skip provider_snapshot.json URL host restrictions because public model descriptions from
    # OpenRouter's /api/v1/models endpoint only carry model IDs and numeric fields written by us,
    # while still scanning it for secrets, emails, paths, and forbidden tokens.
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), 1):
        loc = f"{rel_posix}:{lineno}"
        for rule_name, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                errors.append(f"{loc}: matched {rule_name} redaction guard")

        for email_match in EMAIL_RE.finditer(line):
            full_email, domain = email_match.group(1), email_match.group(2).lower()
            if domain not in {"example.com", "example.org"}:
                errors.append(f"{loc}: non-example email address {full_email!r} is forbidden")

        for url_match in URL_RE.finditer(line):
            raw_url = url_match.group(0).rstrip(".,;:")
            host = (urllib.parse.urlsplit(raw_url).hostname or "").lower()
            if host and host not in ALLOWED_URL_HOSTS:
                errors.append(f"{loc}: non-allowlisted URL host {host!r} in {raw_url!r}")

        for word_match in WORD_RE.finditer(line):
            token = word_match.group(0).lower()
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            if digest in FORBIDDEN_TOKEN_SHA256:
                errors.append(f"{loc}: matched forbidden proprietary/employer token hash")

    return errors


def _iter_repo_text_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for candidate in sorted(repo_root.rglob("*")):
        if not candidate.is_file():
            continue
        rel = candidate.relative_to(repo_root)
        if any(part in SKIP_SCAN_DIRS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if rel.parts[0] in {"data", "artifacts"}:
            continue
        if candidate.suffix.lower() in SKIP_SCAN_SUFFIXES:
            continue
        files.append(candidate)
    return files


def validate_repository(repo_root: Path, *, require_snapshot: bool = True) -> ValidationReport:
    errors: list[str] = []
    warnings: list[str] = []

    roles_path = repo_root / "models" / "roles.toml"
    banlist_path = repo_root / "models" / "banlist.toml"
    snapshot_path = repo_root / "models" / "provider_snapshot.json"

    roles_cfg: RolesConfig | None = None
    banlist_cfg: BanlistConfig | None = None

    if not roles_path.is_file():
        errors.append("missing models/roles.toml")
    else:
        try:
            roles_cfg = load_roles_config(roles_path)
        except (ValueError, TypeError) as err:
            errors.append(f"models/roles.toml invalid: {err}")

    if not banlist_path.is_file():
        errors.append("missing models/banlist.toml")
    else:
        try:
            banlist_cfg = load_banlist_config(banlist_path)
        except (ValueError, TypeError) as err:
            errors.append(f"models/banlist.toml invalid: {err}")

    if roles_cfg is not None and banlist_cfg is not None:
        errors.extend(_check_roles_not_banned(roles_cfg, banlist_cfg))

    if snapshot_path.is_file() and roles_cfg is not None:
        try:
            snapshot = load_provider_snapshot(snapshot_path)
            snap_errors, price_changes = verify_roles_against_snapshot(roles_cfg, snapshot)
            errors.extend(snap_errors)
            warnings.extend(price_changes)
        except (ValueError, TypeError) as err:
            errors.append(f"models/provider_snapshot.json invalid: {err}")
    elif require_snapshot:
        errors.append("missing models/provider_snapshot.json (run `uv run goetics sync-models`)")

    skill_links_checked, skill_errors = _check_skill_routing(repo_root)
    errors.extend(skill_errors)

    md_checked, md_errors = _check_markdown_budgets(repo_root)
    errors.extend(md_errors)

    repo_files = _iter_repo_text_files(repo_root)
    for file_path in repo_files:
        rel_posix = file_path.relative_to(repo_root).as_posix()
        try:
            errors.extend(_scan_file_for_leaks(file_path, rel_posix))
        except UnicodeDecodeError:
            errors.append(f"{rel_posix}: unexpected non-UTF-8 binary file in repository tree")

    return ValidationReport(
        checked_files=len(repo_files),
        skill_links_checked=skill_links_checked,
        markdown_files_checked=md_checked,
        errors=tuple(errors),
        warnings=tuple(warnings),
    )
