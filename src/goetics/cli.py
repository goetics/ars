from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from goetics.catalog import (
    CatalogFetcher,
    FileCatalogFetcher,
    HttpCatalogFetcher,
    load_banlist_config,
    load_roles_config,
    sync_models,
)
from goetics.scanner import RepoScanResult, render_drift_report_markdown, scan_repository
from goetics.validate import validate_repository


def _resolve_repo_root(explicit_root: str | None) -> Path:
    if explicit_root is not None:
        return Path(explicit_root).resolve()
    cwd = Path.cwd().resolve()
    if (cwd / "models" / "roles.toml").is_file():
        return cwd
    return Path(__file__).resolve().parents[2]


def _cmd_sync_models(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(args.repo_root)
    fetcher: CatalogFetcher = (
        FileCatalogFetcher(Path(args.source_file))
        if args.source_file is not None
        else HttpCatalogFetcher(url=args.url)
    )
    report = sync_models(repo_root, fetcher=fetcher, allow_offline=args.allow_offline)
    payload = {
        "snapshot_path": str(report.snapshot_path.relative_to(repo_root)),
        "model_count": report.model_count,
        "used_offline_snapshot": report.used_offline_snapshot,
        "errors": list(report.errors),
        "price_changes": list(report.price_changes),
    }
    print(json.dumps(payload, indent=2))
    if report.price_changes:
        for change in report.price_changes:
            print(f"price drift: {change}", file=sys.stderr)
    if report.errors:
        for err in report.errors:
            print(f"sync error: {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(args.repo_root)
    report = validate_repository(repo_root, require_snapshot=not args.skip_snapshot)
    payload = {
        "ok": report.ok,
        "checked_files": report.checked_files,
        "skill_links_checked": report.skill_links_checked,
        "markdown_files_checked": report.markdown_files_checked,
        "errors": list(report.errors),
        "warnings": list(report.warnings),
    }
    print(json.dumps(payload, indent=2))
    for warn in report.warnings:
        print(f"warning: {warn}", file=sys.stderr)
    if not report.ok:
        for err in report.errors:
            print(f"validation error: {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_scan_repo(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(args.repo_root)
    roles_cfg = load_roles_config(repo_root / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "models" / "banlist.toml")

    results: list[RepoScanResult] = []
    for raw_target in args.paths:
        target = Path(raw_target)
        try:
            res = scan_repository(target, roles_cfg, banlist_cfg, include_docs=args.include_docs)
        except ValueError as err:
            raise SystemExit(str(err)) from err
        results.append(res)

    ordered = tuple(results)
    if args.write_report is not None:
        out_path = Path(args.write_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_drift_report_markdown(ordered), encoding="utf-8")

    summary = [
        {
            "repo": res.repo_name,
            "files_scanned": res.files_scanned,
            "runtime_slug_findings": [
                {
                    "location": f"{f.relative_path}:{f.line_number}",
                    "slug": f.matched_slug,
                    "severity": f.severity.value,
                    "replacement": f.replacement,
                }
                for f in res.runtime_slug_findings
            ],
            "other_slug_findings_count": len(res.slug_findings) - len(res.runtime_slug_findings),
            "parameter_findings": [
                {
                    "location": f"{p.relative_path}:{p.line_number}",
                    "issue": p.issue,
                }
                for p in res.parameter_findings
            ],
        }
        for res in ordered
    ]
    print(json.dumps(summary, indent=2))

    if args.fail_on_drift and any(res.runtime_slug_findings or res.parameter_findings for res in ordered):
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="goetics",
        description="Validation, OpenRouter model sync, and drift scanner for goetics.",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Explicit path to the goetics repository root.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync-models", help="Sync OpenRouter model catalog and verify roles.toml.")
    p_sync.add_argument(
        "--url",
        default="https://openrouter.ai/api/v1/models",
        help="OpenRouter models endpoint URL.",
    )
    p_sync.add_argument(
        "--source-file",
        default=None,
        help="Optional local JSON payload file for offline testing.",
    )
    p_sync.add_argument(
        "--allow-offline",
        action="store_true",
        help="Fall back to existing models/provider_snapshot.json when offline.",
    )

    p_val = sub.add_parser("validate", help="Validate TOML schemas, SKILL.md router, budgets, and redaction.")
    p_val.add_argument(
        "--skip-snapshot",
        action="store_true",
        help="Allow validation before provider_snapshot.json has been synced.",
    )

    p_scan = sub.add_parser(
        "scan-repo", help="Scan external repositories for stale slugs and missing guards."
    )
    p_scan.add_argument("paths", nargs="+", help="One or more external repository directories to scan.")
    p_scan.add_argument(
        "--include-docs",
        action="store_true",
        help="Also scan Markdown documentation and report files.",
    )
    p_scan.add_argument(
        "--write-report",
        default=None,
        help="Optional Markdown file path to write the formatted drift report.",
    )
    p_scan.add_argument(
        "--fail-on-drift",
        action="store_true",
        help="Exit with status 1 if runtime drift or missing parameter guards are found.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "sync-models":
        code = _cmd_sync_models(args)
    elif args.command == "validate":
        code = _cmd_validate(args)
    elif args.command == "scan-repo":
        code = _cmd_scan_repo(args)
    else:
        raise SystemExit(f"unknown command {args.command!r}")
    if code != 0:
        raise SystemExit(code)
