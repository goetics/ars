from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ars.catalog import load_banlist_config, load_roles_config
from ars.cli import main
from ars.scanner import (
    FileScope,
    _strip_inline_comment,
    render_drift_report_markdown,
    scan_repository,
)


def test_scanner_detects_stale_slugs_missing_guards_and_respects_exclusions(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "skill" / "models" / "banlist.toml")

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

    assert len(result.parameter_findings) == 2
    assert any("require_parameters" in f.issue for f in result.parameter_findings)
    assert any("data_collection" in f.issue for f in result.parameter_findings)

    md = render_drift_report_markdown((result,))
    assert "`sample_app`" in md
    assert "`google/gemini-2.5-flash`" in md
    assert "`gpt-4o`" not in md
    assert "`claude-3-5-sonnet`" not in md


def _write_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "repo"
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def test_scanner_enforces_per_file_require_parameters_and_data_collection(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "skill" / "models" / "banlist.toml")
    call = 'requests.post("https://openrouter.ai/api/v1/chat/completions", json=body)\n'

    # Another file mentioning require_parameters must not mask an unguarded client.
    r1 = _write_repo(tmp_path / "c1", {"src/a.py": call, "src/b.py": "# TODO require_parameters\n"})
    res1 = scan_repository(r1, roles_cfg, banlist_cfg)
    assert {p.relative_path for p in res1.parameter_findings} == {"src/a.py"}
    assert any("require_parameters" in p.issue for p in res1.parameter_findings)
    assert any("data_collection" in p.issue for p in res1.parameter_findings)

    # require_parameters=False or comment-only mention must still be flagged.
    r2 = _write_repo(
        tmp_path / "c2",
        {"src/a.py": 'body={"provider":{"require_parameters": False, "data_collection": "deny"}}\n' + call},
    )
    assert any(
        "require_parameters" in p.issue
        for p in scan_repository(r2, roles_cfg, banlist_cfg).parameter_findings
    )

    r3 = _write_repo(tmp_path / "c3", {"src/a.py": "# require_parameters\n" + call})
    assert any(
        "require_parameters" in p.issue
        for p in scan_repository(r3, roles_cfg, banlist_cfg).parameter_findings
    )

    # OpenAI SDK client pointing at OpenRouter base_url is also detected.
    r4 = _write_repo(
        tmp_path / "c4",
        {
            "src/a.py": (
                'OpenAI(base_url="https://openrouter.ai/api/v1")'
                ".chat.completions.create(model=m, response_format=f)\n"
            )
        },
    )
    assert scan_repository(r4, roles_cfg, banlist_cfg).parameter_findings


def test_scanner_handles_multiline_strings_raw_strings_yaml_and_extended_filetypes(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "skill" / "models" / "banlist.toml")
    banned_slug = "anthropic/claude-3-opus"

    # Go raw strings keep // inside backticks, while stripping comments after backticks.
    assert banned_slug in _strip_inline_comment(f"x = `see // {banned_slug}`", ".go")
    assert banned_slug not in _strip_inline_comment(f're := `a"b` // {banned_slug}', ".go")
    # YAML only strips # preceded by whitespace.
    assert banned_slug in _strip_inline_comment(f"model: x#y {banned_slug}", ".yaml")

    # Python triple-quoted string starting with #, token-named code modules, docs/*.py, Dockerfile, .golden, etc.
    root = _write_repo(
        tmp_path,
        {
            "src/a.py": f'P = """\n# default: {banned_slug}\n"""\n',
            "src/tokens.py": f'M = "{banned_slug}"\n',
            "src/pkg/docs/gen.py": f'M = "{banned_slug}"\n',
            "src/b.mjs": f'const m = "{banned_slug}"\n',
            "src/c.rs": f'let m = "{banned_slug}";\n',
            "db/seed.sql": "insert into m values ('anthropic/claude-3-opus');\n",
            "Dockerfile": f"ENV MODEL={banned_slug}\n",
            "testdata/out.golden": f"{banned_slug}\n",
            "prices.yaml": f"{banned_slug}: 1\n",
        },
    )
    res = scan_repository(root, roles_cfg, banlist_cfg)
    found_paths = {f.relative_path for f in res.slug_findings}
    assert found_paths == {
        "src/a.py",
        "src/tokens.py",
        "src/pkg/docs/gen.py",
        "src/b.mjs",
        "src/c.rs",
        "db/seed.sql",
        "Dockerfile",
        "testdata/out.golden",
        "prices.yaml",
    }
    assert any(f.relative_path == "src/pkg/docs/gen.py" for f in res.runtime_slug_findings)
    assert any(
        f.relative_path == "testdata/out.golden" and f.scope == FileScope.TEST_OR_FIXTURE
        for f in res.slug_findings
    )
    assert any(
        f.relative_path == "prices.yaml" and f.scope == FileScope.PRICING_OR_CATALOG
        for f in res.slug_findings
    )

    # CLI --fail-on-drift exits with code 1 when runtime drift exists.
    with pytest.raises(SystemExit) as exc:
        main(["--repo-root", str(repo_root), "scan-repo", str(root), "--fail-on-drift"])
    assert exc.value.code == 1


def test_scanner_catches_unguarded_second_openrouter_call_in_same_file(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    banlist_cfg = load_banlist_config(repo_root / "skill" / "models" / "banlist.toml")

    root = tmp_path / "multi_repo"
    src_dir = root / "src"
    src_dir.mkdir(parents=True)
    (src_dir / "multi_client.py").write_text(
        'OPENROUTER_URL = "https://openrouter.ai/api/v1"\n'
        "\n"
        "def guarded_call(client):\n"
        '    payload = {"provider": {"require_parameters": True, "data_collection": "deny"}}\n'
        '    return client.post(f"{OPENROUTER_URL}/chat/completions", json=payload)\n'
        "\n"
        "def unguarded_call(client):\n"
        '    payload = {"model": "openai/gpt-6.2-sol", "messages": []}\n'
        '    return client.post(f"{OPENROUTER_URL}/chat/completions", json=payload)\n',
        encoding="utf-8",
    )
    res = scan_repository(root, roles_cfg, banlist_cfg)
    assert len(res.parameter_findings) == 2
    assert {f.line_number for f in res.parameter_findings} == {9}
    assert any("require_parameters" in f.issue for f in res.parameter_findings)
    assert any("data_collection" in f.issue for f in res.parameter_findings)


def _scan(root: Path):
    models = Path(__file__).resolve().parents[1] / "skill" / "models"
    return scan_repository(
        root, load_roles_config(models / "roles.toml"), load_banlist_config(models / "banlist.toml")
    )


def test_request_guards_and_report(tmp_path: Path) -> None:
    root = _write_repo(
        tmp_path,
        {
            "client.py": (
                'BASE = "https://openrouter.ai/api/v1"\n'
                "def send():\n"
                '    post(BASE + "/decisions", json={"provider": {"data_collection": "deny"}})\n'
                '    post("https://openrouter.ai/api/v1/decisions", json={})\n'
                "    # Documented schema-in-prompt fallback, no response_format\n"
                '    post(BASE + "/chat/completions", json={"provider": {"data_collection": "deny"}})\n'
                '    post(BASE + "/chat/completions", json={"provider": {"require_parameters": True}})\n'
                '    post("https://generativelanguage.googleapis.com/v1beta/decisions")\n'
            ),
            "other.py": 'provider = {"require_parameters": True, "data_collection": "deny"}\n',
        },
    )
    result = _scan(root)
    assert [(p.line_number, p.guard_kind, p.blocking) for p in result.parameter_findings] == [
        (4, "data_collection", True),
        (6, "require_parameters", True),
        (7, "data_collection", True),
        (8, "advisory_direct_gemini", False),
    ]
    assert result.target_revision == "unknown"
    assert {".git", "/data", "*.backup", "/ref/beanmachine-v1"} <= set(result.exclusions)
    report = render_drift_report_markdown((result,))
    assert 'Missing `require_parameters` | Missing `data_collection="deny"` | Advisory findings' in report
    assert "`unknown` | 2 | 0 | 0 | 1 | 2 | 1 |" in report
    assert "`/data`" in report
    assert "Blocking | `require_parameters`" in report
    assert "Blocking | `data_collection`" in report
    assert "Advisory | `advisory_direct_gemini`" in report


def test_target_revision() -> None:
    repo = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], text=True
    ).strip()
    result = _scan(repo / "src")
    assert result.target_revision == revision
    assert f"`{revision}`" in render_drift_report_markdown((result,))


def test_cli_advisories_and_blocking_guards(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = Path(__file__).resolve().parents[1]
    root = _write_repo(
        tmp_path,
        {
            "direct.py": 'post("https://generativelanguage.googleapis.com/v1beta/decisions")',
            "wrapper.py": "def send(client, params):\n    return client.chat.completions.create(**params)",
            "settings.py": 'BASE = "https://openrouter.ai/api/v1"',
        },
    )
    args = ["--repo-root", str(repo), "scan-repo", str(root), "--fail-on-drift"]
    assert main(args) is None
    (summary,) = json.loads(capsys.readouterr().out)
    assert summary["target_revision"] == "unknown"
    assert "/data" in summary["exclusions"]
    assert [(p["guard_kind"], p["blocking"]) for p in summary["parameter_findings"]] == [
        ("advisory_direct_gemini", False),
        ("advisory_dynamic", False),
    ]
    (root / "unguarded.py").write_text('post("https://openrouter.ai/api/v1/decisions")', encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 1
    (summary,) = json.loads(capsys.readouterr().out)
    assert [p["guard_kind"] for p in summary["parameter_findings"] if p["blocking"]] == ["data_collection"]


def test_multiline_and_dynamic_clients_in_one_module(tmp_path: Path) -> None:
    root = _write_repo(
        tmp_path,
        {
            "clients.py": (
                'BASE = "https://openrouter.ai/api/v1"\n'
                "router = OpenAI(base_url=BASE)\n"
                "def send(client):\n"
                "    post(\n"
                '        BASE + "/chat/completions",\n'
                '        json={"provider": {"data_collection": "deny", "require_parameters": True}},\n'
                "    )\n"
                "    client.chat.completions.create(**params)\n"
                "    router.chat.completions.create(response_format=fmt)\n"
            )
        },
    )
    assert [(p.line_number, p.guard_kind, p.blocking) for p in _scan(root).parameter_findings] == [
        (8, "advisory_dynamic", False),
        (9, "require_parameters", True),
        (9, "data_collection", True),
    ]
