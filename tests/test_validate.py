from __future__ import annotations

import shutil
from pathlib import Path

from goetics.validate import SPEC_DIRECTORIES, validate_repository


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
    snapshot_exists = (repo_root / "models" / "provider_snapshot.json").is_file()
    report = validate_repository(repo_root, require_snapshot=snapshot_exists)
    assert report.errors == (), f"unexpected validation errors: {report.errors}"
    assert report.skill_links_checked >= 14
    assert report.markdown_files_checked >= 14


def test_validator_catches_broken_links_orphan_specs_and_line_budget_bloat(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _copy_minimal_repo(repo_root, tmp_path)

    # 1. Add an orphan spec not linked from SKILL.md and bloat SKILL.md past 80 lines.
    (tmp_path / "patterns" / "unrouted_extra.md").write_text("# Orphan\n", encoding="utf-8")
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
