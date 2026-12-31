from __future__ import annotations

import hashlib
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from ars.catalog import (
    BanlistConfig,
    ModelMatrixConfig,
    ModelRegistryConfig,
    ModelStatus,
    RolesConfig,
    load_lint_rules_config,
    load_model_matrix,
    load_model_registry,
    load_provider_snapshot,
    load_roles_config,
    verify_roles_against_snapshot,
)

SKILL_MAX_LINES = 80
SPEC_MAX_LINES = 150
REPORT_MAX_LINES = 260

SKILL_DIR_NAME = "skill"
SPEC_DIRECTORIES: tuple[str, ...] = ("blueprints", "patterns", "harnesses", "audits", "skills", "legion")

ALLOWED_URL_HOSTS: frozenset[str] = frozenset(
    {
        "openrouter.ai",
        "generativelanguage.googleapis.com",
        "api.typesafe.ai",
        "docs.typesafe.ai",
        "github.com",
        "antigravity.google",
        "www.w3.org",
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

ANYWHERE_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
    }
)

ROOT_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".venv",
        "venv",
        "node_modules",
        "dist",
        "build",
    }
)

SKIP_SCAN_DIRS: frozenset[str] = ANYWHERE_SKIP_DIRS | ROOT_SKIP_DIRS

SKIP_SCAN_SUFFIXES: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".png",
        ".ico",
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
    (
        "openrouter_or_openai_key",
        re.compile(r"\bsk-(?:(?:or-v1|proj|live|svcacct)-[A-Za-z0-9_-]{16,}|[A-Za-z0-9]{40,})\b"),
    ),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[opsur]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("gitlab_token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("slack_token", re.compile(r"\bxox[baprsce]-[A-Za-z0-9-]{16,}\b")),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("user_home_path", re.compile(r"(?<![A-Za-z0-9_])/(?:home|Users)/[A-Za-z0-9._-]+(?:/|\b)")),
    (
        "internal_corporate_hostname",
        re.compile(
            r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\."
            r"(?:corp|internal|intranet|lan|local|localdomain|home\.arpa|ts\.net)\b"
        ),
    ),
    (
        "private_ipv4",
        re.compile(
            r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
            r"|192\.168\.\d{1,3}\.\d{1,3}"
            r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
            r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b"
        ),
    ),
)

EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))\b")
URL_RE = re.compile(
    r"(?i)(?:\b[a-z][a-z0-9+.-]*://[^\s)>\"'`]+"
    r"|(?<![A-Za-z0-9_:/\\])//[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?::\d+)?(?:/[^\s)>\"'`]*)?)"
)
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
CONFUSABLE_TRANS = str.maketrans(
    {
        "\u0430": "a",
        "\u0435": "e",
        "\u043e": "o",
        "\u0440": "p",
        "\u0441": "c",
        "\u0445": "x",
        "\u0443": "y",
        "\u0456": "i",
        "\u0455": "s",
        "\u0458": "j",
        "\u04cf": "l",
        "\u03b1": "a",
        "\u03b5": "e",
        "\u03bf": "o",
        "\u03c1": "p",
        "\u03bd": "v",
    }
)
TOKEN_RUN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{2,}")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(<?([^)#>\s]+)(?:#([^)>\s]+))?>?(?:\s+(?:\"[^\"]*\"|'[^']*'))?\)")
MD_REF_LINK_RE = re.compile(r"^\s*\[[^\]]+\]:\s*<?([^#\s>]+)(?:#([^\s>]+))?>?", re.MULTILINE)
MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
BACKTICK_PATH_RE = re.compile(
    r"`((?:models|blueprints|patterns|harnesses|audits|skills|logos|legion|reports)/[A-Za-z0-9._/-]+\.(?:md|toml|json))`"
)


def _is_skipped_rel_path(rel_parts: tuple[str, ...]) -> bool:
    if not rel_parts:
        return False
    if rel_parts[0] in ROOT_SKIP_DIRS:
        return True
    return any(part in ANYWHERE_SKIP_DIRS or part.endswith(".egg-info") for part in rel_parts)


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
                f"roles.{role.name}.{slot_name} ({slug!r}) violates lint rule {rule.rule_id!r}"
                for rule in banlist_cfg.rules
                if rule.compiled.fullmatch(slug) or rule.compiled.search(slug)
            )
    return errors


def _extract_skill_links(skill_text: str) -> tuple[tuple[str, str | None], ...]:
    found: list[tuple[str, str | None]] = []
    for pattern in (MD_LINK_RE, MD_REF_LINK_RE):
        for match in pattern.finditer(skill_text):
            target = match.group(1).strip()
            anchor = match.group(2).strip() if match.group(2) else None
            if not target.lower().startswith(("http://", "https://", "mailto:")):
                found.append((target, anchor))
    found.extend((match.group(1).strip(), None) for match in BACKTICK_PATH_RE.finditer(skill_text))
    return tuple(dict.fromkeys(found))


def extract_skill_paths(skill_text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(target for target, _ in _extract_skill_links(skill_text)))


def _markdown_heading_anchors(md_text: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for line in md_text.splitlines():
        match = MD_HEADING_RE.match(line)
        if not match:
            continue
        heading = match.group(1).strip().lower()
        slug = re.sub(r"[^\w\s-]", "", heading)
        slug = re.sub(r"\s+", "-", slug).strip("-")
        if not slug:
            continue
        seen = counts.get(slug, 0)
        counts[slug] = seen + 1
        anchors.add(slug if seen == 0 else f"{slug}-{seen}")
    return anchors


def _check_skill_routing(skill_root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    skill_path = skill_root / "SKILL.md"
    if not skill_path.is_file():
        return 0, ["missing skill/SKILL.md router"]

    skill_text = skill_path.read_text(encoding="utf-8")
    link_pairs = _extract_skill_links(skill_text)
    referenced = tuple(dict.fromkeys(target for target, _ in link_pairs))
    if not referenced:
        errors.append("SKILL.md does not reference any target files")

    resolved_skill_root = skill_root.resolve()
    resolved_rel: set[str] = set()
    anchor_cache: dict[Path, set[str]] = {}
    visited: set[Path] = {skill_path.resolve()}
    pending: list[tuple[Path, str]] = [(skill_path, "SKILL.md")]

    def _walk_links(md_file: Path, rel_doc: str, *, mark_routed: bool) -> None:
        text = md_file.read_text(encoding="utf-8")
        for ref, anchor in _extract_skill_links(text):
            candidate = (md_file.parent / ref).resolve()
            try:
                rel = candidate.relative_to(resolved_skill_root)
            except ValueError:
                errors.append(f"{rel_doc} path {ref!r} escapes skill root")
                continue
            if not candidate.is_file():
                errors.append(f"{rel_doc} references non-existent or non-file path {ref!r}")
                continue
            if anchor is not None and candidate.suffix.lower() == ".md":
                if candidate not in anchor_cache:
                    anchor_cache[candidate] = _markdown_heading_anchors(candidate.read_text(encoding="utf-8"))
                if anchor.lower() not in anchor_cache[candidate]:
                    errors.append(f"{rel_doc} anchor #{anchor!r} not found in {ref!r}")
            if mark_routed:
                rel_posix = rel.as_posix()
                if rel_doc == "SKILL.md" or rel.parts[0] in ("blueprints", "skills"):
                    resolved_rel.add(rel_posix)
                if (
                    candidate.suffix.lower() == ".md"
                    and candidate not in visited
                    and rel.parts[0] in ("blueprints", "skills")
                ):
                    visited.add(candidate)
                    pending.append((candidate, rel_posix))

    while pending:
        cur_path, cur_rel = pending.pop(0)
        _walk_links(cur_path, cur_rel, mark_routed=True)

    lint_target = (
        "models/lint_rules.toml"
        if (skill_root / "models" / "lint_rules.toml").is_file()
        or not (skill_root / "models" / "banlist.toml").is_file()
        else "models/banlist.toml"
    )
    required_targets: list[str] = [
        "models/roles.toml",
        "models/models.toml",
        "models/matrix.toml",
        lint_target,
    ]
    nested_skill_docs: list[Path] = []
    for directory in SPEC_DIRECTORIES:
        dir_path = skill_root / directory
        if not dir_path.is_dir():
            errors.append(f"missing required specification directory {directory!r}")
            continue
        raw_md_files = (
            sorted(dir_path.rglob("*.md")) if directory == "skills" else sorted(dir_path.glob("*.md"))
        )
        md_files = [md for md in raw_md_files if not _is_skipped_rel_path(md.relative_to(skill_root).parts)]
        if not md_files:
            errors.append(f"specification directory {directory!r} contains no Markdown specs")
        required_targets.extend(md.relative_to(skill_root).as_posix() for md in md_files)
        if directory == "skills":
            nested_skill_docs.extend(md_files)

    for skill_doc in nested_skill_docs:
        resolved_doc = skill_doc.resolve()
        if resolved_doc not in visited:
            visited.add(resolved_doc)
            _walk_links(skill_doc, skill_doc.relative_to(skill_root).as_posix(), mark_routed=False)

    errors.extend(
        f"orphan specification {req!r} is not routed from SKILL.md"
        for req in required_targets
        if req not in resolved_rel
    )

    return len(referenced), errors


def _check_roles_against_matrix(
    roles_cfg: RolesConfig,
    registry_cfg: ModelRegistryConfig,
    matrix_cfg: ModelMatrixConfig,
) -> list[str]:
    errors: list[str] = []
    for role in roles_cfg.roles.values():
        primary = registry_cfg.models.get(registry_cfg.alias_index.get(role.primary, role.primary))
        for slot, slug in (("primary", role.primary), ("fallback", role.fallback)):
            if slug is None:
                continue
            ctx = f"roles.{role.name}.{slot}"
            model = registry_cfg.models.get(registry_cfg.alias_index.get(slug, slug))
            if model is None:
                errors.append(f"{ctx} {slug!r} not found in models.toml")
                continue
            if model.status is not ModelStatus.ACTIVE:
                errors.append(f"{ctx} {slug!r} is {model.status.value}")
                continue
            # Bounds are family-specific. Cross-family fallbacks have their own ladder.
            if primary is None or model.family != primary.family:
                continue
            if role.variant_floor is None and role.variant_ceiling is None:
                continue
            variants = matrix_cfg.families[model.family].variants
            if model.variant not in variants:
                errors.append(f"{ctx} {slug!r} has no ranked variant in {model.family!r}")
                continue
            for label, bound in (
                ("variant_floor", role.variant_floor),
                ("variant_ceiling", role.variant_ceiling),
            ):
                if bound is not None and bound not in variants:
                    errors.append(
                        f"{ctx}: {label} {bound!r} not in family {model.family!r} variants {variants!r}"
                    )
            if (role.variant_floor is not None and role.variant_floor not in variants) or (
                role.variant_ceiling is not None and role.variant_ceiling not in variants
            ):
                continue
            floor = variants.index(role.variant_floor) if role.variant_floor else len(variants) - 1
            ceiling = variants.index(role.variant_ceiling) if role.variant_ceiling else 0
            if ceiling > floor:
                errors.append(
                    f"{ctx}: variant_ceiling {role.variant_ceiling!r} is ranked below variant_floor {role.variant_floor!r}"
                )
            elif not ceiling <= variants.index(model.variant) <= floor:
                errors.append(
                    f"{ctx} {slug!r} outside variant bounds {role.variant_ceiling!r} to {role.variant_floor!r}"
                )
    return errors


def _validate_models_dir(
    models_dir: Path,
    *,
    prefix: str,
) -> tuple[RolesConfig | None, BanlistConfig | None, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    roles_path = models_dir / "roles.toml"
    models_path = models_dir / "models.toml"
    matrix_path = models_dir / "matrix.toml"

    roles_cfg: RolesConfig | None = None
    lint_cfg: BanlistConfig | None = None
    registry_cfg: ModelRegistryConfig | None = None
    matrix_cfg: ModelMatrixConfig | None = None

    if not roles_path.is_file():
        errors.append(f"missing {prefix}models/roles.toml")
    else:
        try:
            roles_cfg = load_roles_config(roles_path)
        except (ValueError, TypeError) as err:
            errors.append(f"{prefix}models/roles.toml invalid: {err}")

    if not models_path.is_file():
        errors.append(f"missing {prefix}models/models.toml")
    else:
        try:
            registry_cfg = load_model_registry(models_path)
        except (ValueError, TypeError) as err:
            errors.append(f"{prefix}models/models.toml invalid: {err}")

    if not matrix_path.is_file():
        errors.append(f"missing {prefix}models/matrix.toml")
    else:
        try:
            matrix_cfg = load_model_matrix(matrix_path, registry=registry_cfg)
        except (ValueError, TypeError) as err:
            errors.append(f"{prefix}models/matrix.toml invalid: {err}")

    try:
        lint_cfg = load_lint_rules_config(models_dir)
        if lint_cfg.deprecation_warning is not None:
            warnings.append(lint_cfg.deprecation_warning)
    except FileNotFoundError:
        errors.append(f"missing {prefix}models/lint_rules.toml")
    except (ValueError, TypeError) as err:
        errors.append(f"{prefix}models/lint_rules.toml invalid: {err}")

    if roles_cfg is not None and lint_cfg is not None:
        errors.extend(_check_roles_not_banned(roles_cfg, lint_cfg))
    if roles_cfg is not None and registry_cfg is not None and matrix_cfg is not None:
        errors.extend(_check_roles_against_matrix(roles_cfg, registry_cfg, matrix_cfg))

    return roles_cfg, lint_cfg, errors, warnings


def validate_skill_tree(skill_root: Path) -> tuple[int, tuple[str, ...]]:
    """Validate that a standalone skill/ directory is self-contained and internally consistent."""
    _, _, errors, _ = _validate_models_dir(skill_root / "models", prefix="")
    links_checked, routing_errors = _check_skill_routing(skill_root)
    errors.extend(routing_errors)
    return links_checked, tuple(errors)


def _check_markdown_budgets(repo_root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    checked = 0

    for md_path in sorted(repo_root.rglob("*.md")):
        rel_parts = md_path.relative_to(repo_root).parts
        if _is_skipped_rel_path(rel_parts):
            continue
        rel = md_path.relative_to(repo_root).as_posix()
        if rel.startswith("references/"):
            continue
        checked += 1
        line_count = len(md_path.read_text(encoding="utf-8").splitlines())
        if rel == f"{SKILL_DIR_NAME}/SKILL.md":
            limit = SKILL_MAX_LINES
        elif rel.startswith("reports/"):
            limit = REPORT_MAX_LINES
        else:
            limit = SPEC_MAX_LINES
        if line_count > limit:
            errors.append(f"{rel} has {line_count} lines (exceeds budget of {limit} lines)")

    return checked, errors


def _line_matches_forbidden_token(line: str) -> bool:
    cleaned = ZERO_WIDTH_RE.sub("", unicodedata.normalize("NFKC", line)).lower().translate(CONFUSABLE_TRANS)
    for run_match in TOKEN_RUN_RE.finditer(cleaned):
        compact = run_match.group(0).replace("_", "").replace("-", "")
        n = len(compact)
        if n < 3:
            continue
        max_win = min(n, 24)
        for start in range(n):
            for end in range(start + 3, min(n, start + max_win) + 1):
                digest = hashlib.sha256(compact[start:end].encode("utf-8")).hexdigest()
                if digest in FORBIDDEN_TOKEN_SHA256:
                    return True
    return False


def _scan_file_for_leaks(path: Path, rel_posix: str) -> list[str]:
    errors: list[str] = []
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
            if "[" not in raw_url:
                raw_url = raw_url.rstrip("]")
            try:
                parsed = urllib.parse.urlsplit(raw_url)
                host = (parsed.hostname or "").lower()
            except ValueError as err:
                errors.append(f"{loc}: malformed URL {raw_url!r} ({err})")
                continue
            if "\\" in parsed.netloc or "@" in parsed.netloc:
                errors.append(f"{loc}: URL authority contains forbidden userinfo or backslash in {raw_url!r}")
                continue
            if host and host not in ALLOWED_URL_HOSTS:
                errors.append(f"{loc}: non-allowlisted URL host {host!r} in {raw_url!r}")

        if _line_matches_forbidden_token(line):
            errors.append(f"{loc}: matched forbidden proprietary/employer token hash")

    return errors


def _iter_repo_text_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for candidate in sorted(repo_root.rglob("*")):
        if not candidate.is_file():
            continue
        rel = candidate.relative_to(repo_root)
        if _is_skipped_rel_path(rel.parts):
            continue
        if rel.parts[0] in {"data", "artifacts"}:
            continue
        if candidate.suffix.lower() in SKIP_SCAN_SUFFIXES:
            continue
        files.append(candidate)
    return files


def validate_repository(repo_root: Path, *, require_snapshot: bool = True) -> ValidationReport:
    skill_root = repo_root / SKILL_DIR_NAME
    snapshot_path = repo_root / "snapshots" / "provider_snapshot.json"

    roles_cfg, _, errors, warnings = _validate_models_dir(skill_root / "models", prefix="skill/")

    if snapshot_path.is_file() and roles_cfg is not None:
        try:
            snapshot = load_provider_snapshot(snapshot_path)
            snap_errors, price_changes = verify_roles_against_snapshot(roles_cfg, snapshot)
            errors.extend(snap_errors)
            warnings.extend(price_changes)
        except (ValueError, TypeError) as err:
            errors.append(f"snapshots/provider_snapshot.json invalid: {err}")
    elif require_snapshot and not snapshot_path.is_file():
        errors.append("missing snapshots/provider_snapshot.json (run `uv run ars sync-models`)")

    skill_links_checked, skill_errors = _check_skill_routing(skill_root)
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
