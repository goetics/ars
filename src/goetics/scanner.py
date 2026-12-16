from __future__ import annotations

import os
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from goetics.catalog import BanlistConfig, BanSeverity, RolesConfig

EXCLUDED_DIRS: frozenset[str] = frozenset(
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

ROOT_ONLY_EXCLUDED_DIRS: frozenset[str] = frozenset({"data", "artifacts", "saved"})

EXCLUDED_SUFFIXES: frozenset[str] = frozenset(
    {
        ".duckdb",
        ".parquet",
        ".sqlite",
        ".sqlite3",
        ".db",
        ".tgz",
        ".tar",
        ".gz",
        ".zst",
        ".mp4",
        ".wav",
        ".png",
        ".jpg",
        ".jpeg",
        ".pdf",
        ".zip",
        ".svg",
        ".lock",
        ".pyc",
        ".pyo",
        ".swo",
        ".swp",
    }
)

SECRET_FILENAME_SUBSTRINGS: tuple[str, ...] = ("secret", "credential", "token")
SECRET_FILENAMES: frozenset[str] = frozenset(
    {"config.toml", "id_rsa", "id_ed25519", "authorized_keys", "known_hosts", "kubeconfig"}
)
SECRET_SUFFIXES: frozenset[str] = frozenset({".pem", ".key", ".kubeconfig"})

CODE_AND_CONFIG_SUFFIXES: frozenset[str] = frozenset(
    {".py", ".go", ".ts", ".tsx", ".js", ".toml", ".yaml", ".yml", ".json", ".sh"}
)

SOURCE_CODE_SUFFIXES: frozenset[str] = frozenset({".py", ".go", ".ts", ".tsx", ".js"})

OPENROUTER_CHAT_CALL_RE = re.compile(r"/chat/completions")
OPENROUTER_HOST_RE = re.compile(r"openrouter\.ai/api/v1")
RESPONSE_FORMAT_RE = re.compile(r"\bresponse_format\b|\bjson_schema\b|\bmodel_validate_json\b")
REQUIRE_PARAMS_RE = re.compile(r"\brequire_parameters\b")


class FileScope(StrEnum):
    RUNTIME = "runtime"
    PRICING_OR_CATALOG = "pricing_or_catalog"
    TEST_OR_FIXTURE = "test_or_fixture"
    DOCS_OR_REPORT = "docs_or_report"


@dataclass(frozen=True)
class SlugDriftFinding:
    repo_name: str
    relative_path: str
    line_number: int
    matched_slug: str
    rule_id: str
    severity: BanSeverity
    scope: FileScope
    replacement: str
    reason: str


@dataclass(frozen=True)
class ParameterGuardFinding:
    repo_name: str
    relative_path: str
    line_number: int
    issue: str


@dataclass(frozen=True)
class RepoScanResult:
    repo_name: str
    files_scanned: int
    slug_findings: tuple[SlugDriftFinding, ...]
    parameter_findings: tuple[ParameterGuardFinding, ...]

    @property
    def runtime_slug_findings(self) -> tuple[SlugDriftFinding, ...]:
        return tuple(f for f in self.slug_findings if f.scope == FileScope.RUNTIME)


def _is_secret_filename(filename: str) -> bool:
    low = filename.lower()
    if filename.startswith(".env") or low in SECRET_FILENAMES or low.endswith(".sops.yaml"):
        return True
    if Path(low).suffix in SECRET_SUFFIXES:
        return True
    if low.endswith((".py", ".go", ".md", ".toml", ".yaml", ".yml", ".json", ".sql", ".sh")):
        # Allow normal code/config modules while blocking secret/token/credential dump files.
        return any(
            low == f"{stem}{ext}" or low.startswith(f"{stem}.")
            for stem in ("secret", "secrets", "credential", "credentials", "token", "tokens")
            for ext in (".json", ".toml", ".yaml", ".yml", ".txt")
        )
    return any(sub in low for sub in SECRET_FILENAME_SUBSTRINGS)


def _strip_inline_comment(line: str, suffix: str) -> str:
    marker = (
        "//"
        if suffix in {".go", ".ts", ".tsx", ".js"}
        else "#"
        if suffix in {".py", ".toml", ".yaml", ".yml", ".sh"}
        else ""
    )
    if not marker:
        return line
    in_single = False
    in_double = False
    escaped = False
    idx = 0
    while idx < len(line):
        ch = line[idx]
        if escaped:
            escaped = False
            idx += 1
            continue
        if ch == "\\" and (in_single or in_double):
            escaped = True
            idx += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double and line.startswith(marker, idx):
            # Preserve URL schemes like https:// inside unquoted YAML scalars.
            if marker == "//" and idx > 0 and line[idx - 1] == ":":
                idx += 2
                continue
            return line[:idx]
        idx += 1
    return line


def _classify_scope(rel_path: Path) -> FileScope:
    parts = rel_path.parts
    if rel_path.suffix.lower() in {".md", ".rst", ".txt"} or "docs" in parts or "reports" in parts:
        return FileScope.DOCS_OR_REPORT
    if (
        "tests" in parts
        or "test" in parts
        or "fixtures" in parts
        or rel_path.name.startswith("test_")
        or rel_path.name.endswith(("_test.go", "_test.py"))
    ):
        return FileScope.TEST_OR_FIXTURE
    if "pricing" in parts or rel_path.name in {"vertex.yaml", "prices.yaml", "provider_snapshot.json"}:
        return FileScope.PRICING_OR_CATALOG
    return FileScope.RUNTIME


def scan_repository(
    target_repo: Path,
    roles_cfg: RolesConfig,
    banlist_cfg: BanlistConfig,
    *,
    include_docs: bool = False,
) -> RepoScanResult:
    resolved = target_repo.resolve()
    if not resolved.is_dir():
        raise ValueError(f"target repository {target_repo} is not a directory")

    repo_name = resolved.name
    files_scanned = 0
    slug_findings: list[SlugDriftFinding] = []
    repo_mentions_openrouter = False
    chat_call_files: list[tuple[str, int, str]] = []
    repo_has_require_params = False

    for dirpath, dirnames, filenames in os.walk(resolved):
        rel_dir = Path(dirpath).relative_to(resolved)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in EXCLUDED_DIRS
            and not d.endswith((".backup", ".egg-info"))
            and not (rel_dir == Path() and d in ROOT_ONLY_EXCLUDED_DIRS)
            and not (rel_dir == Path("ref") and d == "beanmachine-v1")
        )

        for filename in sorted(filenames):
            if _is_secret_filename(filename):
                continue
            full_path = Path(dirpath) / filename
            if full_path.is_symlink() or full_path.suffix.lower() in EXCLUDED_SUFFIXES:
                continue
            rel_path = full_path.relative_to(resolved)
            scope = _classify_scope(rel_path)
            if scope == FileScope.DOCS_OR_REPORT and not include_docs:
                continue
            if full_path.suffix.lower() not in CODE_AND_CONFIG_SUFFIXES and not include_docs:
                continue

            try:
                text = full_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            files_scanned += 1
            rel_posix = rel_path.as_posix()

            if OPENROUTER_HOST_RE.search(text):
                repo_mentions_openrouter = True

            suffix = full_path.suffix.lower()
            if scope == FileScope.RUNTIME and suffix in SOURCE_CODE_SUFFIXES:
                if REQUIRE_PARAMS_RE.search(text):
                    repo_has_require_params = True
                for lineno, line in enumerate(text.splitlines(), 1):
                    active_code = _strip_inline_comment(line, suffix).strip()
                    if active_code and OPENROUTER_CHAT_CALL_RE.search(active_code):
                        chat_call_files.append((rel_posix, lineno, text))
                        break

            for lineno, line in enumerate(text.splitlines(), 1):
                active_line = _strip_inline_comment(line, suffix).strip()
                if not active_line:
                    continue
                for rule in banlist_cfg.rules:
                    slug_findings.extend(
                        SlugDriftFinding(
                            repo_name=repo_name,
                            relative_path=rel_posix,
                            line_number=lineno,
                            matched_slug=match.group(0),
                            rule_id=rule.rule_id,
                            severity=rule.severity,
                            scope=scope,
                            replacement=rule.replacement,
                            reason=rule.reason,
                        )
                        for match in rule.compiled.finditer(active_line)
                    )

    parameter_findings: list[ParameterGuardFinding] = []
    if repo_mentions_openrouter and roles_cfg.require_parameters_default and not repo_has_require_params:
        for rel_posix, lineno, file_text in chat_call_files:
            if not REQUIRE_PARAMS_RE.search(file_text):
                detail = (
                    "OpenRouter /chat/completions client uses structured/JSON parsing without "
                    "provider.require_parameters=true"
                    if RESPONSE_FORMAT_RE.search(file_text)
                    else "OpenRouter /chat/completions client omits provider.require_parameters=true "
                    "(sub-provider parameter routing unguarded)"
                )
                parameter_findings.append(
                    ParameterGuardFinding(
                        repo_name=repo_name,
                        relative_path=rel_posix,
                        line_number=lineno,
                        issue=detail,
                    )
                )

    return RepoScanResult(
        repo_name=repo_name,
        files_scanned=files_scanned,
        slug_findings=tuple(slug_findings),
        parameter_findings=tuple(parameter_findings),
    )


def render_drift_report_markdown(results: tuple[RepoScanResult, ...]) -> str:
    lines: list[str] = [
        "# Cross-repository model drift and routing audit",
        "",
        "Generated by `uv run goetics scan-repo` against `models/roles.toml` and `models/banlist.toml`.",
        "Only runtime, pricing-table, and test/fixture code/config files are scanned (zero `.env*` or secret files).",
        "",
        "## Summary by repository",
        "",
        "| Repository | Files scanned | Runtime stale/unpinned | Pricing/test fossils | Missing `require_parameters` |",
        "|---|---:|---:|---:|---:|",
    ]
    for res in results:
        runtime_count = sum(1 for f in res.slug_findings if f.scope == FileScope.RUNTIME)
        other_count = len(res.slug_findings) - runtime_count
        lines.append(
            f"| `{res.repo_name}` | {res.files_scanned} | {runtime_count} | {other_count} | "
            f"{len(res.parameter_findings)} |"
        )

    lines.extend(
        [
            "",
            "## 1. Active runtime model drift (upgrade priority)",
            "",
            "| Repository | Location | Current slug | Severity | Recommended upgrade (`roles.toml`) |",
            "|---|---|---|---|---|",
        ]
    )
    runtime_rows = [f for res in results for f in res.slug_findings if f.scope == FileScope.RUNTIME]
    if runtime_rows:
        lines.extend(
            f"| `{item.repo_name}` | `{item.relative_path}:{item.line_number}` | `{item.matched_slug}` | "
            f"`{item.severity.value}` | {item.replacement} |"
            for item in runtime_rows
        )
    else:
        lines.append("| _none_ | — | — | — | — |")

    lines.extend(
        [
            "",
            "## 2. Missing OpenRouter `provider.require_parameters` guards",
            "",
            "| Repository | Client module | Finding |",
            "|---|---|---|",
        ]
    )
    param_rows = [p for res in results for p in res.parameter_findings]
    if param_rows:
        lines.extend(
            f"| `{param.repo_name}` | `{param.relative_path}:{param.line_number}` | {param.issue} |"
            for param in param_rows
        )
    else:
        lines.append("| _none_ | — | — |")

    lines.extend(
        [
            "",
            "## 3. Pricing tables and test/fixture fossils",
            "",
            "| Repository | Location | Scope | Current slug | Recommended replacement |",
            "|---|---|---|---|---|",
        ]
    )
    non_runtime_rows = [f for res in results for f in res.slug_findings if f.scope != FileScope.RUNTIME]
    if non_runtime_rows:
        seen: set[tuple[str, str, int, str]] = set()
        for item in non_runtime_rows:
            dedupe_key = (item.repo_name, item.relative_path, item.line_number, item.matched_slug)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            lines.append(
                f"| `{item.repo_name}` | `{item.relative_path}:{item.line_number}` | `{item.scope.value}` | "
                f"`{item.matched_slug}` | {item.replacement} |"
            )
    else:
        lines.append("| _none_ | — | — | — | — |")

    lines.append("")
    return "\n".join(lines)
