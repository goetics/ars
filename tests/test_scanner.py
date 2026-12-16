from __future__ import annotations

from pathlib import Path

from goetics.catalog import load_banlist_config, load_roles_config
from goetics.scanner import FileScope, render_drift_report_markdown, scan_repository


def test_scanner_detects_stale_slugs_missing_guards_and_respects_exclusions(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "models" / "banlist.toml")

    sample_repo = tmp_path / "sample_app"
    # Note: src/sample_app/data/ MUST be scanned (anchored root /data/ exclusion only!).
    pkg_data = sample_repo / "src" / "sample_app" / "data"
    pkg_data.mkdir(parents=True)
    (pkg_data / "client.py").write_text(
        'BASE = "https://openrouter.ai/api/v1"\n'
        'DEFAULT_MODEL = "google/gemini-2.5-flash"\n'
        'CHALLENGER = "deepseek/deepseek-v4-pro"\n'
        "def call(url: str) -> str:\n"
        '    return url + "/chat/completions"\n',
        encoding="utf-8",
    )

    # Root /data/, .env, and config.toml MUST be skipped even if they contain banned strings.
    root_data = sample_repo / "data"
    root_data.mkdir()
    (root_data / "dump.json").write_text('{"model": "gpt-4o-mini"}\n', encoding="utf-8")
    (sample_repo / ".env").write_text('MODEL="gpt-4o"\n', encoding="utf-8")
    (sample_repo / "config.toml").write_text('model = "claude-3-5-sonnet"\n', encoding="utf-8")

    # YAML runtime defaults MUST be scanned, while inline comments explaining bans must not false-fire.
    (sample_repo / "defaults.yaml").write_text(
        'models:\n  lite: gemini-3.5-flash-lite\n  jev: "jev-1.14.0"  # pinned: avoid jev-latest\n',
        encoding="utf-8",
    )
    (sample_repo / "secrets.yaml").write_text("api_key: gpt-4o\n", encoding="utf-8")

    # Test files are categorized separately from runtime code.
    tests_dir = sample_repo / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_client.py").write_text('FIXTURE_MODEL = "gpt-5-5"\n', encoding="utf-8")

    result = scan_repository(sample_repo, roles_cfg, banlist_cfg)
    assert result.files_scanned == 3
    runtime_slugs = {f.matched_slug for f in result.runtime_slug_findings}
    assert runtime_slugs == {"google/gemini-2.5-flash", "deepseek/deepseek-v4-pro", "gemini-3.5-flash-lite"}

    test_slugs = {f.matched_slug for f in result.slug_findings if f.scope == FileScope.TEST_OR_FIXTURE}
    assert test_slugs == {"gpt-5-5"}

    assert len(result.parameter_findings) == 1
    assert "require_parameters" in result.parameter_findings[0].issue

    md = render_drift_report_markdown((result,))
    assert "`sample_app`" in md
    assert "`google/gemini-2.5-flash`" in md
    assert "`gpt-4o`" not in md
    assert "`claude-3-5-sonnet`" not in md
