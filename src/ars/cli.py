from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ars.assets import (
    check_spec_consistency,
    parse_brand_spec,
    verify_assets_bundle,
    verify_blind_directory,
)
from ars.catalog import (
    CatalogFetcher,
    FileCatalogFetcher,
    HttpCatalogFetcher,
    load_lint_rules_config,
    load_roles_config,
    sync_models,
)
from ars.scanner import RepoScanResult, render_drift_report_markdown, scan_repository
from ars.validate import validate_repository


def _resolve_repo_root(explicit_root: str | None) -> Path:
    if explicit_root is not None:
        return Path(explicit_root).resolve()
    cwd = Path.cwd().resolve()
    if (cwd / "skill" / "models" / "roles.toml").is_file():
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
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    banlist_cfg = load_lint_rules_config(repo_root / "skill" / "models")
    if banlist_cfg.deprecation_warning is not None:
        print(f"warning: {banlist_cfg.deprecation_warning}", file=sys.stderr)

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
            "target_revision": res.target_revision,
            "exclusions": res.exclusions,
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
                    "guard_kind": p.guard_kind,
                    "blocking": p.blocking,
                }
                for p in res.parameter_findings
            ],
        }
        for res in ordered
    ]
    print(json.dumps(summary, indent=2))

    if args.fail_on_drift and any(
        res.runtime_slug_findings or any(p.blocking for p in res.parameter_findings) for res in ordered
    ):
        return 1
    return 0


def _cmd_verify_assets(args: argparse.Namespace) -> int:
    errors: list[str] = []
    brand_info: dict[str, object] | None = None

    if args.brand is not None:
        try:
            brand = parse_brand_spec(Path(args.brand))
            brand_info = {
                "org": brand.org,
                "style_id": brand.style_id,
                "construction_mode": brand.construction_mode,
                "color_mode": brand.color_mode,
                "og_surface_is_dark": brand.og_surface_is_dark,
                "optical_sizes_px": list(brand.optical_sizes_px),
            }
            if args.assets_dir is not None:
                if not args.slug:
                    errors.append("--slug is required when --assets-dir is provided")
                else:
                    errors.extend(
                        verify_assets_bundle(
                            brand,
                            Path(args.assets_dir),
                            slug=args.slug,
                            accent_light=args.accent_light,
                            accent_dark=args.accent_dark,
                        )
                    )
        except ValueError as err:
            errors.append(f"brand spec error: {err}")
    elif args.assets_dir is not None:
        errors.append("--brand is required when --assets-dir is provided")

    if args.spec is not None:
        spec_report = check_spec_consistency(Path(args.spec), require_observed=args.require_observed)
        errors.extend(spec_report.errors)

    if args.blind_dir is not None:
        forbidden = tuple(args.forbid_term or ())
        if args.slug:
            forbidden = (*forbidden, args.slug)
        errors.extend(verify_blind_directory(Path(args.blind_dir), forbidden_terms=forbidden))

    payload = {
        "ok": len(errors) == 0,
        "brand": brand_info,
        "errors": errors,
    }
    print(json.dumps(payload, indent=2))
    if errors:
        for err_msg in errors:
            print(f"asset verification error: {err_msg}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ars",
        description="Validation, OpenRouter model sync, and drift scanner for ars.",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Explicit path to the ars repository root.",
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
        help="Fall back to existing snapshots/provider_snapshot.json when offline.",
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
        help="Exit with status 1 if runtime drift or blocking guard violations are found.",
    )

    p_assets = sub.add_parser(
        "verify-assets",
        help="Validate BRAND.md frontmatter, SVG/PNG/ICO asset bundles, spec consistency, and blind sheets.",
    )
    p_assets.add_argument("--brand", default=None, help="Path to BRAND.md (schema_version: 1).")
    p_assets.add_argument("--assets-dir", default=None, help="Optional path to generated assets/ bundle.")
    p_assets.add_argument("--slug", default=None, help="Repository asset slug (e.g. 'legion').")
    p_assets.add_argument("--accent-light", default=None, help="Optional light-theme accent hex.")
    p_assets.add_argument("--accent-dark", default=None, help="Optional dark-theme accent hex.")
    p_assets.add_argument(
        "--spec", default=None, help="Optional exploration/refinement Markdown spec to check."
    )
    p_assets.add_argument(
        "--require-observed",
        action="store_true",
        help="Require post-render Observed Output blocks matching every candidate ID in --spec.",
    )
    p_assets.add_argument(
        "--blind-dir", default=None, help="Optional Stage-1 blind review directory to audit."
    )
    p_assets.add_argument(
        "--forbid-term",
        action="append",
        default=None,
        help="Forbidden project/concept term that must not leak in --blind-dir filenames (repeatable).",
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
    elif args.command == "verify-assets":
        code = _cmd_verify_assets(args)
    else:
        raise SystemExit(f"unknown command {args.command!r}")
    if code != 0:
        raise SystemExit(code)
