from __future__ import annotations

import os
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from ars.catalog import BanlistConfig, BanSeverity, RolesConfig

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
    {
        ".py",
        ".go",
        ".ts",
        ".tsx",
        ".js",
        ".mjs",
        ".cjs",
        ".jsx",
        ".rs",
        ".sql",
        ".toml",
        ".yaml",
        ".yml",
        ".json",
        ".jsonl",
        ".sh",
        ".cfg",
        ".ini",
        ".golden",
    }
)
CODE_AND_CONFIG_NAMES: frozenset[str] = frozenset({"dockerfile", "makefile"})

SOURCE_CODE_SUFFIXES: frozenset[str] = frozenset(
    {".py", ".go", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".rs"}
)

OPENROUTER_CHAT_CALL_RE = re.compile(r"/chat/completions|\.chat\.completions\.create\s*\(")
OPENROUTER_HOST_RE = re.compile(r"openrouter\.ai/api/v1|\bOPENROUTER_(?:BASE|URL|API_KEY)\b")
RESPONSE_FORMAT_RE = re.compile(r"\bresponse_format\b|\bjson_schema\b|\bmodel_validate_json\b")
REQUIRE_PARAMS_ACTIVE_RE = re.compile(
    r"""["']?require_parameters["']?\s*[:=]\s*(?!(?:False|false|0|None|null)\b)\S"""
)
DATA_COLLECTION_DENY_RE = re.compile(r"""["']?data_collection["']?\s*[:=]\s*["']deny["']""")
FUNC_DECL_RE = re.compile(
    r"^\s*(?:async\s+def\s+|def\s+|func\s+|(?:pub\s+)?(?:async\s+)?fn\s+|(?:export\s+)?(?:async\s+)?function\s+)"
)
CLASS_OR_FUNC_DECL_RE = re.compile(
    r"^\s*(?:class\s+|async\s+def\s+|def\s+|func\s+|(?:pub\s+)?(?:async\s+)?fn\s+|(?:export\s+)?(?:async\s+)?function\s+)"
)


def _extract_call_site_context(
    active_lines: list[str],
    call_lines: list[int],
    call_pos: int,
) -> str:
    """Return the scoped code context for a single /chat/completions call site.

    Single-call files inspect the entire active file so module-level helpers work seamlessly.
    Multi-call files scope each call site to its enclosing function/block (plus top-level preamble
    above the first declaration) so a guarded call cannot mask an unguarded sibling call.
    """
    if len(call_lines) <= 1:
        return "\n".join(active_lines)

    idx = call_lines[call_pos] - 1
    first_decl = next(
        (i for i, line in enumerate(active_lines) if CLASS_OR_FUNC_DECL_RE.match(line)),
        len(active_lines),
    )

    prev_call_idx = (call_lines[call_pos - 1] - 1) if call_pos > 0 else -1
    next_call_idx = (call_lines[call_pos + 1] - 1) if call_pos + 1 < len(call_lines) else len(active_lines)

    start = max(0, idx - 60)
    found_func_start = False
    for i in range(idx, start - 1, -1):
        if FUNC_DECL_RE.match(active_lines[i]):
            start = i
            found_func_start = True
            break

    end = min(len(active_lines), idx + 61)
    found_func_end = False
    for i in range(idx + 1, end):
        if FUNC_DECL_RE.match(active_lines[i]):
            end = i
            found_func_end = True
            break

    # If adjacent calls share the same top-level block (no function boundary between them),
    # split at the last blank line between calls (or directly after the previous call line).
    if prev_call_idx >= start and not found_func_start:
        blank_split = next(
            (i + 1 for i in range(idx - 1, prev_call_idx, -1) if not active_lines[i].strip()),
            prev_call_idx + 1,
        )
        start = blank_split
    if next_call_idx < end and not found_func_end:
        blank_split = next(
            (i for i in range(idx + 1, next_call_idx) if not active_lines[i].strip()),
            next_call_idx,
        )
        end = blank_split

    parts: list[str] = []
    if first_decl > 0 and start >= first_decl:
        parts.extend(active_lines[:first_decl])
    parts.extend(active_lines[start:end])
    return "\n".join(parts)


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
    suffix = Path(low).suffix
    if suffix in SECRET_SUFFIXES:
        return True
    if suffix in SOURCE_CODE_SUFFIXES or suffix in {".md", ".sql", ".sh", ".golden"}:
        return False
    if suffix in {".json", ".toml", ".yaml", ".yml", ".txt", ".cfg", ".ini"}:
        return any(
            low == f"{stem}{ext}" or low.startswith(f"{stem}.")
            for stem in ("secret", "secrets", "credential", "credentials", "token", "tokens")
            for ext in (".json", ".toml", ".yaml", ".yml", ".txt", ".cfg", ".ini")
        )
    return any(sub in low for sub in SECRET_FILENAME_SUBSTRINGS)


def _strip_comments_by_line(text: str, suffix: str) -> list[str]:
    lines = text.splitlines()
    if suffix in {".go", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".rs"}:
        out: list[str] = []
        in_backtick = False
        in_block_comment = False
        for line in lines:
            buf: list[str] = []
            in_single = False
            in_double = False
            escaped = False
            idx = 0
            n = len(line)
            while idx < n:
                ch = line[idx]
                if in_block_comment:
                    if line.startswith("*/", idx):
                        in_block_comment = False
                        idx += 2
                    else:
                        idx += 1
                    continue
                if in_backtick:
                    buf.append(ch)
                    if ch == "`" and (suffix == ".go" or not escaped):
                        in_backtick = False
                    escaped = (ch == "\\") and not escaped and suffix != ".go"
                    idx += 1
                    continue
                if escaped:
                    buf.append(ch)
                    escaped = False
                    idx += 1
                    continue
                if ch == "\\" and (in_single or in_double):
                    buf.append(ch)
                    escaped = True
                    idx += 1
                    continue
                if ch == "`" and not in_single and not in_double and suffix != ".rs":
                    in_backtick = True
                    buf.append(ch)
                    idx += 1
                    continue
                if ch == "'" and not in_double:
                    in_single = not in_single
                    buf.append(ch)
                    idx += 1
                    continue
                if ch == '"' and not in_single:
                    in_double = not in_double
                    buf.append(ch)
                    idx += 1
                    continue
                if not in_single and not in_double:
                    if line.startswith("/*", idx):
                        in_block_comment = True
                        idx += 2
                        continue
                    if line.startswith("//", idx):
                        if idx > 0 and line[idx - 1] == ":":
                            buf.append("//")
                            idx += 2
                            continue
                        break
                buf.append(ch)
                idx += 1
            out.append("".join(buf))
        return out

    if suffix in {".py", ".toml"}:
        out = []
        triple_delim: str | None = None
        for line in lines:
            buf = []
            in_single = False
            in_double = False
            escaped = False
            idx = 0
            n = len(line)
            while idx < n:
                ch = line[idx]
                if triple_delim is not None:
                    if escaped:
                        buf.append(ch)
                        escaped = False
                        idx += 1
                        continue
                    if ch == "\\" and triple_delim == '"""':
                        buf.append(ch)
                        escaped = True
                        idx += 1
                        continue
                    if line.startswith(triple_delim, idx):
                        buf.append(triple_delim)
                        triple_delim = None
                        idx += 3
                        continue
                    buf.append(ch)
                    idx += 1
                    continue
                if escaped:
                    buf.append(ch)
                    escaped = False
                    idx += 1
                    continue
                if ch == "\\" and (in_single or in_double):
                    buf.append(ch)
                    escaped = True
                    idx += 1
                    continue
                if not in_single and not in_double:
                    if line.startswith('"""', idx):
                        triple_delim = '"""'
                        buf.append('"""')
                        idx += 3
                        continue
                    if line.startswith("'''", idx):
                        triple_delim = "'''"
                        buf.append("'''")
                        idx += 3
                        continue
                if ch == "'" and not in_double:
                    in_single = not in_single
                    buf.append(ch)
                    idx += 1
                    continue
                if ch == '"' and not in_single:
                    in_double = not in_double
                    buf.append(ch)
                    idx += 1
                    continue
                if not in_single and not in_double and ch == "#":
                    break
                buf.append(ch)
                idx += 1
            out.append("".join(buf))
        return out

    if suffix in {".yaml", ".yml", ".sh"}:
        out = []
        for line in lines:
            in_single = False
            in_double = False
            escaped = False
            cut = len(line)
            for idx, ch in enumerate(line):
                if escaped:
                    escaped = False
                    continue
                if ch == "\\" and in_double:
                    escaped = True
                    continue
                if ch == "'" and not in_double:
                    in_single = not in_single
                elif ch == '"' and not in_single:
                    in_double = not in_double
                elif not in_single and not in_double and ch == "#":
                    if suffix in {".yaml", ".yml"} and idx > 0 and line[idx - 1] not in (" ", "\t"):
                        continue
                    cut = idx
                    break
            out.append(line[:cut])
        return out

    return lines


def _strip_inline_comment(line: str, suffix: str) -> str:
    stripped = _strip_comments_by_line(line, suffix)
    return stripped[0] if stripped else ""


def _classify_scope(rel_path: Path) -> FileScope:
    parts = rel_path.parts
    suffix = rel_path.suffix.lower()
    if (
        "tests" in parts
        or "test" in parts
        or "fixtures" in parts
        or "testdata" in parts
        or suffix == ".golden"
        or rel_path.name.startswith("test_")
        or rel_path.name.endswith(("_test.go", "_test.py"))
    ):
        return FileScope.TEST_OR_FIXTURE
    if suffix in {".md", ".rst", ".txt"} or (
        suffix not in SOURCE_CODE_SUFFIXES and ("docs" in parts or "reports" in parts)
    ):
        return FileScope.DOCS_OR_REPORT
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
            suffix = full_path.suffix.lower()
            if full_path.is_symlink() or suffix in EXCLUDED_SUFFIXES:
                continue
            rel_path = full_path.relative_to(resolved)
            scope = _classify_scope(rel_path)
            if scope == FileScope.DOCS_OR_REPORT and not include_docs:
                continue
            if (
                suffix not in CODE_AND_CONFIG_SUFFIXES
                and filename.lower() not in CODE_AND_CONFIG_NAMES
                and not include_docs
            ):
                continue

            try:
                text = full_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            files_scanned += 1
            rel_posix = rel_path.as_posix()
            active_lines = _strip_comments_by_line(text, suffix)
            active_text = "\n".join(active_lines)

            if OPENROUTER_HOST_RE.search(active_text):
                repo_mentions_openrouter = True

            if scope == FileScope.RUNTIME and suffix in SOURCE_CODE_SUFFIXES:
                call_lines = [
                    lineno
                    for lineno, raw_active in enumerate(active_lines, 1)
                    if raw_active.strip() and OPENROUTER_CHAT_CALL_RE.search(raw_active.strip())
                ]
                for call_pos, lineno in enumerate(call_lines):
                    scoped_text = _extract_call_site_context(active_lines, call_lines, call_pos)
                    chat_call_files.append((rel_posix, lineno, scoped_text))

            for lineno, raw_active in enumerate(active_lines, 1):
                active_line = raw_active.strip()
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
    if repo_mentions_openrouter:
        for rel_posix, lineno, active_text in chat_call_files:
            if roles_cfg.require_parameters_default and not REQUIRE_PARAMS_ACTIVE_RE.search(active_text):
                detail = (
                    "OpenRouter /chat/completions client uses structured/JSON parsing without "
                    "provider.require_parameters=true"
                    if RESPONSE_FORMAT_RE.search(active_text)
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
            if roles_cfg.data_collection_default == "deny" and not DATA_COLLECTION_DENY_RE.search(
                active_text
            ):
                parameter_findings.append(
                    ParameterGuardFinding(
                        repo_name=repo_name,
                        relative_path=rel_posix,
                        line_number=lineno,
                        issue='OpenRouter client omits provider.data_collection="deny"',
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
        "Generated by `uv run ars scan-repo` against `models/roles.toml` and `models/banlist.toml`.",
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
