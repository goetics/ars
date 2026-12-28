from __future__ import annotations

import shutil
import urllib.error
from pathlib import Path
from typing import Any

import pytest

from ars.catalog import (
    load_banlist_config,
    load_provider_snapshot,
    load_roles_config,
    parse_openrouter_catalog,
    sync_models,
    verify_roles_against_snapshot,
)
from ars.cli import main


class FakeCatalogFetcher:
    def __init__(self, models: list[dict[str, Any]]) -> None:
        self._payload = {"data": models}

    def fetch_models_payload(self) -> dict[str, Any]:
        return self._payload


class OfflineCatalogFetcher:
    def fetch_models_payload(self) -> dict[str, Any]:
        raise urllib.error.URLError("simulated offline sandbox")


def _synthetic_openrouter_models(*, flash_prompt_price: str = "0.00000002") -> list[dict[str, Any]]:
    full_params = [
        "max_tokens",
        "reasoning",
        "reasoning_effort",
        "response_format",
        "structured_outputs",
        "temperature",
        "tool_choice",
        "tools",
    ]
    return [
        *[
            {
                "id": model,
                "context_length": 1_000_000,
                "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                "supported_parameters": ["tools", "reasoning", "max_tokens", "temperature"],
                "pricing": {"prompt": "0", "completion": "0"},
            }
            for model in (
                "nvidia/nemotron-3-ultra-550b-a55b:free",
                "nvidia/nemotron-3.5-super-vl:free",
                "nvidia/nemotron-3.5-lightning:free",
                "particle-ai/particle-1:free",
                "z-ai/glm-5.3:free",
            )
        ],
        {
            "id": "deepseek/deepseek-v4.1-flash-1214",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": flash_prompt_price, "completion": "0.0000001"},
        },
        {
            "id": "google/gemini-3.8-flash",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image", "audio"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.000000825", "completion": "0.000004125"},
        },
        {
            "id": "anthropic/claude-opus-5.5",
            "context_length": 1000000,
            "architecture": {"input_modalities": ["text", "image", "file"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.000004", "completion": "0.00002"},
        },
        {
            "id": "openai/gpt-6.2-sol",
            "context_length": 1050000,
            "architecture": {"input_modalities": ["text", "image", "file"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.000002", "completion": "0.00001"},
        },
        {
            "id": "openai/gpt-6.3-astra",
            "context_length": 1050000,
            "architecture": {"input_modalities": ["text", "image", "file"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.000008", "completion": "0.00004"},
        },
        {
            "id": "openai/gpt-6-luna",
            "context_length": 1050000,
            "architecture": {"input_modalities": ["text", "image", "file"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.0000001", "completion": "0.0000005"},
        },
        {
            "id": "typesafe/jev-router",
            "context_length": 1000000,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "-1", "completion": "-1"},
        },
        {
            "id": "openai/gpt-6.1-terra",
            "context_length": 1050000,
            "architecture": {"input_modalities": ["text", "image", "file"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.000001", "completion": "0.000005"},
        },
        {
            "id": "google/gemini-4-neon",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image", "video"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.000003", "completion": "0.000015"},
        },
        {
            "id": "thinkingmachines/inkling-2-small",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.00000015", "completion": "0.0000005"},
        },
        {
            "id": "google/gemini-nano-banana-3",
            "context_length": 131072,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["image", "text"]},
            "supported_parameters": ["max_tokens", "reasoning", "temperature", "tools"],
            "pricing": {"prompt": "0.0000015", "completion": "0.0000075"},
        },
        {
            "id": "google/gemini-nano-banana-2.1",
            "context_length": 65536,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["image", "text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.0000015", "completion": "0.0000075"},
        },
        {
            "id": "google/gemini-4-carbon",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.000004", "completion": "0.00002"},
        },
        {
            "id": "google/gemini-4-hydrogen",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.0000015", "completion": "0.0000075"},
        },
        {
            "id": "deepseek/deepseek-v4-pro-0813",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.00000066", "completion": "0.00000198"},
        },
        {
            "id": "anthropic/claude-haiku-5.5",
            "context_length": 1000000,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": [p for p in full_params if p != "temperature"],
            "pricing": {"prompt": "0.0000001", "completion": "0.0000005"},
        },
        {
            "id": "qwen/qwen4-35b-a3b",
            "context_length": 1048576,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.000000024", "completion": "0.000000144"},
        },
        {
            "id": "ibm-granite/granite-4.2-8b",
            "context_length": 131072,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "supported_parameters": full_params,
            "pricing": {"prompt": "0.00000006", "completion": "0.00000015"},
        },
    ]


def test_sync_models_writes_snapshot_and_handles_offline_fallback(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    models_dir = tmp_path / "skill" / "models"
    models_dir.mkdir(parents=True)
    shutil.copy2(repo_root / "skill" / "models" / "roles.toml", models_dir / "roles.toml")

    report = sync_models(tmp_path, fetcher=FakeCatalogFetcher(_synthetic_openrouter_models()))
    assert report.errors == ()
    assert report.price_changes == ()
    assert report.used_offline_snapshot is False
    assert report.model_count == 23
    assert (tmp_path / "snapshots" / "provider_snapshot.json").is_file()

    # Subsequent price shift is flagged both against expected_input_cost_per_1m_usd and previous snapshot.
    report_repriced = sync_models(
        tmp_path,
        fetcher=FakeCatalogFetcher(_synthetic_openrouter_models(flash_prompt_price="0.00000030")),
    )
    assert report_repriced.errors == ()
    assert len(report_repriced.price_changes) >= 1
    assert any("deepseek/deepseek-v4.1-flash-1214" in msg for msg in report_repriced.price_changes)

    # Offline fallback succeeds cleanly when allow_offline=True and snapshot already exists.
    offline_report = sync_models(tmp_path, fetcher=OfflineCatalogFetcher(), allow_offline=True)
    assert offline_report.used_offline_snapshot is True
    assert offline_report.errors == ()

    # Without allow_offline, network failure raises SystemExit.
    with pytest.raises(SystemExit):
        sync_models(tmp_path, fetcher=OfflineCatalogFetcher(), allow_offline=False)


def test_verify_roles_rejects_missing_structured_outputs_or_modality() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    broken_models = _synthetic_openrouter_models()
    for entry in broken_models:
        if entry["id"] == "deepseek/deepseek-v4.1-flash-1214":
            entry["supported_parameters"] = ["max_tokens", "temperature"]
        if entry["id"] == "openai/gpt-6.1-terra":
            entry["architecture"] = {"input_modalities": ["text"], "output_modalities": ["text"]}

    snapshot = parse_openrouter_catalog({"data": broken_models}, synced_at_utc="2026-12-16T00:00:00Z")
    errors, _ = verify_roles_against_snapshot(roles_cfg, snapshot)
    assert any("deepseek/deepseek-v4.1-flash-1214" in err and "structured_outputs" in err for err in errors)
    assert any("openai/gpt-6.1-terra" in err and "image" in err for err in errors)


def test_cli_sync_models_from_source_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    models_dir = tmp_path / "skill" / "models"
    models_dir.mkdir(parents=True)
    shutil.copy2(repo_root / "skill" / "models" / "roles.toml", models_dir / "roles.toml")

    src_json = tmp_path / "catalog.json"
    import json

    src_json.write_text(json.dumps({"data": _synthetic_openrouter_models()}), encoding="utf-8")
    main(["--repo-root", str(tmp_path), "sync-models", "--source-file", str(src_json)])
    out = json.loads(capsys.readouterr().out)
    assert out["errors"] == []
    loaded = load_provider_snapshot(tmp_path / "snapshots" / "provider_snapshot.json")
    assert "openai/gpt-6.1-terra" in loaded.models


@pytest.mark.parametrize(
    "slug",
    [
        "anthropic/claude-opus-4.8:batch",
        "google/gemini-3.7-flash:batch",
        "deepseek/deepseek-v4.1-flash:batch",
        "deepseek/deepseek-v4.1-flash-free",
        "opencode/deepseek-v4.1-flash-free:batch",
        "deepseek/deepseek-v4.1-flash-1017:tee",
        "anthropic/claude-3.5-sonnet",
        "anthropic/claude-sonnet-4",
        "claude-opus-4",
        "anthropic/claude-opus-5",
        "openai/gpt-4.1",
        "openai/gpt-4.1-mini",
        "openai/gpt-5.6-terra",
        "deepseek/deepseek-chat-v3-0324",
        "deepseek-chat",
        "google/gemini-3-flash-preview",
        "publishers/google/models/gemini-2.5-pro",
        "vertex_ai/gemini-2.5-pro",
        "gemini-2.5-flash:generateContent",
    ],
)
def test_banlist_catches_fossil_variants_without_flagging_code_identifiers(slug: str) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    banlist_cfg = load_banlist_config(repo_root / "skill" / "models" / "banlist.toml")
    assert any(rule.compiled.search(slug) for rule in banlist_cfg.rules), slug
    assert not any(rule.compiled.search("opencode/deepseek-v4.1-flash-free") for rule in banlist_cfg.rules)
    assert not any(rule.compiled.search("x = o1 + o3") for rule in banlist_cfg.rules)
    assert not any(rule.compiled.search("openai/gpt-5.6-cyber") for rule in banlist_cfg.rules)
    assert not any(rule.compiled.search("anthropic/claude-opus-5.5") for rule in banlist_cfg.rules)


def test_roles_strict_schema_and_cross_checks(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    raw_roles = (repo_root / "skill" / "models" / "roles.toml").read_text(encoding="utf-8")

    # Unknown keys and non-deny data_collection must be rejected.
    for broken in (
        raw_roles.replace("cross_family_preferred = true", "cross_family_prefered = true"),
        raw_roles.replace('data_collection = "deny"', 'data_collection = "allow"'),
    ):
        bad_path = tmp_path / "roles.toml"
        bad_path.write_text(broken, encoding="utf-8")
        with pytest.raises((ValueError, TypeError)):
            load_roles_config(bad_path)

    # Live snapshot cross-checks catch forbid_temperature mismatch, same-family auditor,
    # local_only OpenRouter leakage, and pinned_direct_slug mismatch.
    snapshot = parse_openrouter_catalog(
        {"data": _synthetic_openrouter_models()}, synced_at_utc="2026-12-16T00:00:00Z"
    )
    mutated = (
        raw_roles.replace(
            '[roles.neighborhood_synthesis]\nprimary = "thinkingmachines/inkling-2-small"\n'
            'fallback = "openai/gpt-6.1-terra"\nsurface = "openrouter_chat"\neffort = "medium"\n'
            "max_tokens = 16000\nrequire_parameters = true\nforbid_temperature = true",
            '[roles.neighborhood_synthesis]\nprimary = "thinkingmachines/inkling-2-small"\n'
            'fallback = "openai/gpt-6.1-terra"\nsurface = "openrouter_chat"\neffort = "medium"\n'
            "max_tokens = 16000\nrequire_parameters = true\nforbid_temperature = false",
        )
        .replace('fallback = "anthropic/claude-opus-5.5"', 'fallback = "google/gemini-4-neon"')
        .replace('primary = "qwen4-35b-a3b"', 'primary = "qwen/qwen4-35b-a3b"')
        .replace('primary = "jev-1.14.0"', 'primary = "typesafe/jev-router"')
    )
    mutated_path = tmp_path / "mutated_roles.toml"
    mutated_path.write_text(mutated, encoding="utf-8")
    errors, _ = verify_roles_against_snapshot(load_roles_config(mutated_path), snapshot)
    assert any("forbid_temperature=false" in err and "openai/gpt-6.1-terra" in err for err in errors)
    assert any("cross-family separation" in err for err in errors)
    assert any("egress_class='local_only'" in err for err in errors)
    assert any("pinned_direct_slug" in err for err in errors)


def test_banlist_without_drift_findings(tmp_path: Path) -> None:
    path = tmp_path / "banlist.toml"
    path.write_text(
        'schema_version = 1\nupdated_utc = "2026-12-16"\n'
        '[[banned]]\nid = "legacy"\npattern = "legacy"\nseverity = "banned"\n'
        'replacement = "current"\nreason = "retired"\n',
        encoding="utf-8",
    )
    assert load_banlist_config(path).drift_findings == ()
