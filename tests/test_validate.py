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
)


def _copy_minimal_repo(src_root: Path, dst_root: Path) -> None:
    shutil.copy2(src_root / "SKILL.md", dst_root / "SKILL.md")
    shutil.copy2(src_root / "README.md", dst_root / "README.md")
    (dst_root / "models").mkdir()
    shutil.copy2(src_root / "models" / "roles.toml", dst_root / "models" / "roles.toml")
    shutil.copy2(src_root / "models" / "banlist.toml", dst_root / "models" / "banlist.toml")
    if (src_root / "models" / "provider_snapshot.json").is_file():
        shutil.copy2(
            src_root / "models" / "provider_snapshot.json",
            dst_root / "models" / "provider_snapshot.json",
        )
    for directory in SPEC_DIRECTORIES:
        shutil.copytree(src_root / directory, dst_root / directory)


def test_live_repository_passes_all_validation_and_redaction_gates() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    report = validate_repository(repo_root, require_snapshot=True)
    assert report.errors == (), f"unexpected validation errors: {report.errors}"
    assert report.skill_links_checked >= 14
    assert report.markdown_files_checked >= 14


def test_validator_catches_broken_links_orphan_specs_and_line_budget_bloat(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)

    # 1. Add orphan specs (flat and nested under skills/) not linked from SKILL.md and bloat SKILL.md past 80 lines.
    (tmp_path / "patterns" / "unrouted_extra.md").write_text("# Orphan\n", encoding="utf-8")
    (tmp_path / "skills" / "unrouted").mkdir(parents=True)
    (tmp_path / "skills" / "unrouted" / "SKILL.md").write_text("# Nested Orphan\n", encoding="utf-8")
    bloated_skill = (tmp_path / "SKILL.md").read_text(encoding="utf-8") + (
        "\n[missing](patterns/does_not_exist.md)\n" + "\n" * 40
    )
    (tmp_path / "SKILL.md").write_text(bloated_skill, encoding="utf-8")

    # 2. Bloat a blueprint spec past 150 lines.
    target_spec = tmp_path / "blueprints" / "deterministic_plus_llm.md"
    target_spec.write_text(target_spec.read_text(encoding="utf-8") + ("line\n" * 130), encoding="utf-8")

    report = validate_repository(tmp_path, require_snapshot=False)
    assert not report.ok
    assert any("does_not_exist.md" in err for err in report.errors)
    assert any("orphan specification 'patterns/unrouted_extra.md'" in err for err in report.errors)
    assert any("orphan specification 'skills/unrouted/SKILL.md'" in err for err in report.errors)
    assert any("SKILL.md" in err and "exceeds budget" in err for err in report.errors)
    assert any("deterministic_plus_llm.md" in err and "exceeds budget" in err for err in report.errors)


def test_validator_catches_banned_role_slug_and_secret_or_host_leakage(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)

    # Inject a banned Gemini 2.5 slug into roles.toml.
    roles_path = tmp_path / "models" / "roles.toml"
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
    leak_doc = tmp_path / "patterns" / "structured_extraction.md"
    leak_doc.write_text(
        f"# Test\n{fake_key}\n{fake_home}\n{fake_email}\n{fake_url}\n",
        encoding="utf-8",
    )

    report = validate_repository(tmp_path, require_snapshot=False)
    assert not report.ok
    assert any("violates banlist rule" in err for err in report.errors)
    assert any("openrouter_or_openai_key" in err for err in report.errors)
    assert any("user_home_path" in err for err in report.errors)
    assert any("non-example email" in err for err in report.errors)
    assert any("non-allowlisted URL host" in err for err in report.errors)


def test_validator_exact_line_budget_boundaries_and_skill_routing_guards(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)

    # Exact 80-line SKILL.md passes; 81 lines fails.
    skill_path = tmp_path / "SKILL.md"
    base_skill = skill_path.read_text(encoding="utf-8").splitlines()
    skill_path.write_text("\n".join(base_skill + [""] * (80 - len(base_skill))) + "\n", encoding="utf-8")
    assert validate_repository(tmp_path, require_snapshot=False).ok

    skill_path.write_text("\n".join(base_skill + [""] * (81 - len(base_skill))) + "\n", encoding="utf-8")
    rep_81 = validate_repository(tmp_path, require_snapshot=False)
    assert any("SKILL.md" in err and "exceeds budget of 80" in err for err in rep_81.errors)

    # Exact 150-line spec passes; 151 lines fails.
    spec_path = tmp_path / "patterns" / "structured_extraction.md"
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
        + "\n[escape](../outside.md)\n"
        + "[dir](blueprints)\n"
        + "[bad-anchor](patterns/structured_extraction.md#no-such-heading)\n"
        + '[titled-bad](patterns/no_such_titled.md "title")\n'
        + "[ref]: patterns/missing_ref.md\n",
        encoding="utf-8",
    )
    rep_links = validate_repository(tmp_path, require_snapshot=False)
    assert any("escapes repository root" in err for err in rep_links.errors)
    assert any("'blueprints'" in err and "non-file" in err for err in rep_links.errors)
    assert any("no-such-heading" in err for err in rep_links.errors)
    assert any("no_such_titled.md" in err for err in rep_links.errors)
    assert any("missing_ref.md" in err for err in rep_links.errors)

    # Nested skills/ specs enforce 150-line budgets (even under skipped dir names like 'build') and child links.
    skill_path.write_text("\n".join(base_skill) + "\n[build](skills/build/SKILL.md)\n", encoding="utf-8")
    build_skill = tmp_path / "skills" / "build" / "SKILL.md"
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
    (tmp_path / "models" / "roles.toml").write_text("schema_version = 999\n", encoding="utf-8")
    assert (tmp_path / "models" / "provider_snapshot.json").is_file()

    report = validate_repository(tmp_path, require_snapshot=True)
    assert any("models/roles.toml invalid" in err for err in report.errors)
    assert not any("missing models/provider_snapshot.json" in err for err in report.errors)
