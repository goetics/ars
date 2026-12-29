from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import pytest

from ars import validate as validate_mod
from ars.validate import (
    SPEC_DIRECTORIES,
    _scan_file_for_leaks,
    validate_repository,
    validate_skill_tree,
)


def _copy_minimal_repo(src_root: Path, dst_root: Path) -> None:
    shutil.copy2(src_root / "README.md", dst_root / "README.md")
    dst_skill = dst_root / "skill"
    dst_skill.mkdir()
    shutil.copy2(src_root / "skill" / "SKILL.md", dst_skill / "SKILL.md")
    (dst_skill / "models").mkdir()
    for model_file in ("roles.toml", "models.toml", "matrix.toml", "lint_rules.toml"):
        shutil.copy2(src_root / "skill" / "models" / model_file, dst_skill / "models" / model_file)
    if (src_root / "snapshots" / "provider_snapshot.json").is_file():
        (dst_root / "snapshots").mkdir()
        shutil.copy2(
            src_root / "snapshots" / "provider_snapshot.json",
            dst_root / "snapshots" / "provider_snapshot.json",
        )
    for directory in SPEC_DIRECTORIES:
        shutil.copytree(src_root / "skill" / directory, dst_skill / directory)


def test_live_repository_passes_all_validation_and_redaction_gates() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    report = validate_repository(repo_root, require_snapshot=True)
    assert report.errors == (), f"unexpected validation errors: {report.errors}"
    assert report.skill_links_checked >= 14
    assert report.markdown_files_checked >= 14


def test_validator_catches_broken_links_orphan_specs_and_line_budget_bloat(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)
    skill_root = tmp_path / "skill"

    # 1. Add orphan specs (flat and nested under skills/) not linked from SKILL.md and bloat SKILL.md past 80 lines.
    (skill_root / "patterns" / "unrouted_extra.md").write_text("# Orphan\n", encoding="utf-8")
    (skill_root / "skills" / "unrouted").mkdir(parents=True)
    (skill_root / "skills" / "unrouted" / "SKILL.md").write_text("# Nested Orphan\n", encoding="utf-8")
    bloated_skill = (skill_root / "SKILL.md").read_text(encoding="utf-8") + (
        "\n[missing](patterns/does_not_exist.md)\n" + "\n" * 40
    )
    (skill_root / "SKILL.md").write_text(bloated_skill, encoding="utf-8")

    # 2. Bloat a blueprint spec past 150 lines.
    target_spec = skill_root / "blueprints" / "deterministic_plus_llm.md"
    target_spec.write_text(target_spec.read_text(encoding="utf-8") + ("line\n" * 130), encoding="utf-8")

    report = validate_repository(tmp_path, require_snapshot=False)
    assert not report.ok
    assert any("does_not_exist.md" in err for err in report.errors)
    assert any("orphan specification 'patterns/unrouted_extra.md'" in err for err in report.errors)
    assert any("orphan specification 'skills/unrouted/SKILL.md'" in err for err in report.errors)
    assert any("skill/SKILL.md" in err and "exceeds budget" in err for err in report.errors)
    assert any("deterministic_plus_llm.md" in err and "exceeds budget" in err for err in report.errors)


def test_validator_catches_banned_role_slug_and_secret_or_host_leakage(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)
    skill_root = tmp_path / "skill"

    # Inject a banned Gemini 2.5 slug into roles.toml.
    roles_path = skill_root / "models" / "roles.toml"
    roles_path.write_text(
        roles_path.read_text(encoding="utf-8").replace(
            'primary = "deepseek/deepseek-v4.1-flash-1214"',
            'primary = "google/gemini-2.5-flash"',
        ),
        encoding="utf-8",
    )

    # Inject simulated leaks (constructed dynamically so this test file itself stays 100% leak-free).
    fake_key = "sk-or-v1-" + ("a1b2c3d4" * 3)
    fake_home = "/" + "home" + "/" + "alice" + "/project"
    fake_email = "alice" + "@" + "private-vendor.io"
    fake_url = "https://" + "portal." + "internal" + ".corp" + "/cases/123"
    leak_doc = skill_root / "patterns" / "structured_extraction.md"
    leak_doc.write_text(
        f"# Test\n{fake_key}\n{fake_home}\n{fake_email}\n{fake_url}\n",
        encoding="utf-8",
    )

    report = validate_repository(tmp_path, require_snapshot=False)
    assert not report.ok
    assert any("violates lint rule" in err for err in report.errors)
    assert any("openrouter_or_openai_key" in err for err in report.errors)
    assert any("user_home_path" in err for err in report.errors)
    assert any("non-example email" in err for err in report.errors)
    assert any("non-allowlisted URL host" in err for err in report.errors)


def test_validator_exact_line_budget_boundaries_and_skill_routing_guards(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)
    skill_root = tmp_path / "skill"

    # Exact 80-line SKILL.md passes; 81 lines fails.
    skill_path = skill_root / "SKILL.md"
    base_skill = skill_path.read_text(encoding="utf-8").splitlines()
    skill_path.write_text("\n".join(base_skill + [""] * (80 - len(base_skill))) + "\n", encoding="utf-8")
    assert validate_repository(tmp_path, require_snapshot=False).ok

    skill_path.write_text("\n".join(base_skill + [""] * (81 - len(base_skill))) + "\n", encoding="utf-8")
    rep_81 = validate_repository(tmp_path, require_snapshot=False)
    assert any("skill/SKILL.md" in err and "exceeds budget of 80" in err for err in rep_81.errors)

    # Exact 150-line spec passes; 151 lines fails.
    spec_path = skill_root / "patterns" / "structured_extraction.md"
    base_spec = spec_path.read_text(encoding="utf-8").splitlines()
    skill_path.write_text("\n".join(base_skill) + "\n", encoding="utf-8")
    spec_path.write_text("\n".join(base_spec + [""] * (150 - len(base_spec))) + "\n", encoding="utf-8")
    assert validate_repository(tmp_path, require_snapshot=False).ok

    spec_path.write_text("\n".join(base_spec + [""] * (151 - len(base_spec))) + "\n", encoding="utf-8")
    rep_151 = validate_repository(tmp_path, require_snapshot=False)
    assert any("structured_extraction.md" in err and "exceeds budget of 150" in err for err in rep_151.errors)

    # SKILL.md rejects ../ escapes, directories, broken reference links, titled broken links, and missing #anchors.
    spec_path.write_text("\n".join(base_spec) + "\n", encoding="utf-8")
    skill_path.write_text(
        "\n".join(base_skill)
        + "\n[escape](../README.md)\n"
        + "[dir](blueprints)\n"
        + "[bad-anchor](patterns/structured_extraction.md#no-such-heading)\n"
        + '[titled-bad](patterns/no_such_titled.md "title")\n'
        + "[ref]: patterns/missing_ref.md\n",
        encoding="utf-8",
    )
    rep_links = validate_repository(tmp_path, require_snapshot=False)
    assert any("escapes skill root" in err for err in rep_links.errors)
    assert any("'blueprints'" in err and "non-file" in err for err in rep_links.errors)
    assert any("no-such-heading" in err for err in rep_links.errors)
    assert any("no_such_titled.md" in err for err in rep_links.errors)
    assert any("missing_ref.md" in err for err in rep_links.errors)

    # Nested skills/ specs enforce 150-line budgets (even under skipped dir names like 'build') and child links.
    skill_path.write_text("\n".join(base_skill) + "\n[build](skills/build/SKILL.md)\n", encoding="utf-8")
    build_skill = skill_root / "skills" / "build" / "SKILL.md"
    build_skill.parent.mkdir(parents=True)
    build_skill.write_text("# Build\n[broken](missing_helper.md)\n" + ("line\n" * 150), encoding="utf-8")
    rep_nested = validate_repository(tmp_path, require_snapshot=False)
    assert any("skills/build/SKILL.md" in err and "exceeds budget of 150" in err for err in rep_nested.errors)
    assert any("skills/build/SKILL.md" in err and "missing_helper.md" in err for err in rep_nested.errors)


def test_validator_catches_url_credential_ipv6_private_ip_and_token_bypasses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Dynamically construct repro strings so this test file itself remains leak-free.
    repro_cases = [
        "HTTPS" + "://evil.invalid/",
        "https" + "://evil.invalid\\@github.com/",
        "https" + "://admin:s3cr3t!@github.com/org/repo",
        "https" + "://admin:hunter2@localhost:8080/db",
        "//" + "evil.invalid/path",
        "nas." + "lan",
        "db." + "corp",
        "box.tail1234." + "ts.net",
        "10." + "0.0.5",
        "100." + "101.102.103",
        "/" + "home" + "/alice",
        "AIza" + "Sy" + ("A" * 33),
        "gho_" + ("a" * 36),
        "sk-svcacct-" + ("a" * 40),
        "hf_" + ("a" * 34),
        "glpat-" + ("a" * 20),
        "eyJ" + ("a" * 12) + ".eyJ" + ("b" * 12) + "." + ("c" * 12),
    ]
    probe = tmp_path / "probe.md"
    for line in repro_cases:
        probe.write_text(line + "\n", encoding="utf-8")
        assert _scan_file_for_leaks(probe, "probe.md"), f"bypass not caught: {line!r}"

    # Bracketed IPv6 URL must not raise uncaught ValueError.
    probe.write_text("http" + "://[::1]:8080/\n", encoding="utf-8")
    ipv6_errs = _scan_file_for_leaks(probe, "probe.md")
    assert ipv6_errs

    # Forbidden-token hash guard must survive affixes, separators, and Cyrillic/zero-width homoglyphs.
    synthetic = "zorblaxcorp"
    monkeypatch.setattr(
        validate_mod,
        "FORBIDDEN_TOKEN_SHA256",
        frozenset({hashlib.sha256(synthetic.encode("utf-8")).hexdigest()}),
    )
    for variant in (
        synthetic + "s",
        "x" + synthetic,
        "zorblax_corp",
        "zorblax-corp",
        "zorbl\u0430xcorp",
        "zorb\u200blaxcorp",
    ):
        probe.write_text(variant + "\n", encoding="utf-8")
        assert _scan_file_for_leaks(probe, "probe.md"), f"token bypass not caught: {variant!r}"


def test_invalid_roles_does_not_report_missing_snapshot_when_present(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)
    (tmp_path / "skill" / "models" / "roles.toml").write_text("schema_version = 999\n", encoding="utf-8")
    assert (tmp_path / "snapshots" / "provider_snapshot.json").is_file()

    report = validate_repository(tmp_path, require_snapshot=True)
    assert any("skill/models/roles.toml invalid" in err for err in report.errors)
    assert not any("missing snapshots/provider_snapshot.json" in err for err in report.errors)


def test_skill_directory_is_self_contained_when_copied_in_isolation(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    isolated_skill = tmp_path / "isolated_skill"
    shutil.copytree(repo_root / "skill", isolated_skill)

    links_checked, errors = validate_skill_tree(isolated_skill)
    assert errors == (), f"isolated skill/ validation failed: {errors}"
    assert links_checked >= 14


def test_references_exempt_from_line_budget_but_still_leak_scanned(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)

    ref_dir = tmp_path / "references"
    ref_dir.mkdir()
    ref_doc = ref_dir / "research_notes.md"
    ref_doc.write_text("# Long Reference\n" + ("note\n" * 250), encoding="utf-8")
    assert validate_repository(tmp_path, require_snapshot=False).ok

    fake_key = "sk-or-v1-" + ("b2c3d4e5" * 3)
    ref_doc.write_text(f"# Leaked Reference\n{fake_key}\n", encoding="utf-8")
    rep = validate_repository(tmp_path, require_snapshot=False)
    assert not rep.ok
    assert any(
        "references/research_notes.md" in err and "openrouter_or_openai_key" in err for err in rep.errors
    )


def test_validator_supports_legacy_banlist_fallback_with_deprecation_warning(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)
    models_dir = tmp_path / "skill" / "models"
    skill_md = tmp_path / "skill" / "SKILL.md"

    # Convert to legacy-only banlist.toml and point SKILL.md to models/banlist.toml.
    (models_dir / "lint_rules.toml").unlink()
    (models_dir / "banlist.toml").write_text(
        'schema_version = 1\nupdated_utc = "2026-12-16"\n'
        '[[banned]]\nid = "legacy"\npattern = "fossil-model"\nseverity = "banned"\n'
        'replacement = "current"\nreason = "retired"\n',
        encoding="utf-8",
    )
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8").replace("models/lint_rules.toml", "models/banlist.toml"),
        encoding="utf-8",
    )

    rep = validate_repository(tmp_path, require_snapshot=False)
    assert rep.ok, rep.errors
    assert any("deprecated" in w and "lint_rules.toml" in w for w in rep.warnings)


@pytest.mark.parametrize(
    ("slot", "slug", "reason"),
    [
        ("primary", "gpt-6.3-astra", "outside variant bounds"),
        ("primary", "openai/gpt-6.1-terra", "outside variant bounds"),
        ("fallback", "openai/gpt-6-luna", "outside variant bounds"),
        ("fallback", "google/unknown-model", "not found"),
        ("fallback", "anthropic/claude-opus-4.8", "deprecated"),
    ],
)
def test_role_slots_must_be_active_and_in_bounds(slot: str, slug: str, reason: str) -> None:
    from dataclasses import replace

    from ars.catalog import load_model_matrix, load_model_registry, load_roles_config

    models = Path(__file__).resolve().parents[1] / "skill/models"
    registry = load_model_registry(models / "models.toml")
    matrix = load_model_matrix(models / "matrix.toml", registry=registry)
    roles = load_roles_config(models / "roles.toml")
    role = roles.roles["legion_inhouse_worker"]
    roles.roles[role.name] = replace(role, **{slot: slug})
    errors = validate_mod._check_roles_against_matrix(roles, registry, matrix)
    assert any(f"{role.name}.{slot}" in err and reason in err for err in errors)


def test_mandatory_prohibitions_apply_to_roles_and_scans(tmp_path: Path) -> None:
    from ars.catalog import load_lint_rules_config, load_roles_config
    from ars.scanner import scan_repository

    models = tmp_path / "models"
    shutil.copytree(Path(__file__).resolve().parents[1] / "skill/models", models)
    lint = models / "lint_rules.toml"
    lint.write_text(
        lint.read_text().replace("mandatory_prohibitions = []", 'mandatory_prohibitions = ["gpt-sol-6.2"]')
    )
    rules = load_lint_rules_config(models)
    roles = load_roles_config(models / "roles.toml")
    errors = validate_mod._check_roles_not_banned(roles, rules)
    assert any(
        "legion_inhouse_worker.primary" in error and "mandatory_prohibitions" in error for error in errors
    )
    repo = tmp_path / "app"
    repo.mkdir()
    (repo / "client.py").write_text('MODEL="openai/gpt-6.2-sol"\nOTHER="gpt-6X2-sol"\n')
    result = scan_repository(repo, roles, rules)
    assert [f.matched_slug for f in result.slug_findings] == ["openai/gpt-6.2-sol"]
