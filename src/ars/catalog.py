from __future__ import annotations

import json
import re
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

DEFAULT_OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
PRICE_DRIFT_TOLERANCE_USD = 1e-4


class RoleSurface(StrEnum):
    OPENROUTER_CHAT = "openrouter_chat"
    OPENROUTER_OR_DIRECT = "openrouter_or_direct"
    OPENROUTER_SYSTEMONE = "openrouter_systemone"
    OPENROUTER_OR_SUBAGENT = "openrouter_or_subagent"
    HARNESS_AND_OPENROUTER = "harness_and_openrouter"
    GOOGLE_DIRECT_THEN_OPENROUTER = "google_direct_then_openrouter"
    HARNESS_AND_GOOGLE_DIRECT_THEN_OPENROUTER = "harness_and_google_direct_then_openrouter"
    CLI_AND_HARNESS = "cli_and_harness"
    LOCAL_OR_INTERNAL = "local_or_internal"


class EgressClass(StrEnum):
    LOCAL_ONLY = "local_only"
    INTERNAL_NETWORK = "internal_network"
    EXTERNAL_PROVIDER = "external_provider"


VALID_EFFORTS: frozenset[str] = frozenset({"low", "medium", "high", "xhigh"})

ROLES_ROOT_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "updated_utc",
        "default_openrouter_url",
        "openrouter_defaults",
        "gemini_transport",
        "roles",
    }
)
OPENROUTER_DEFAULTS_KEYS: frozenset[str] = frozenset(
    {"require_parameters", "data_collection", "include_usage"}
)
GEMINI_TRANSPORT_KEYS: frozenset[str] = frozenset(
    {
        "default_policy",
        "routing_mode_env",
        "allowed_routing_modes",
        "default_routing_mode",
        "direct_api_url",
        "direct_decisions_url",
        "direct_api_key_envs",
        "strip_google_prefix_for_direct",
        "failover_url",
        "failover_api_key_envs",
        "failover_on",
        "never_failover_on",
        "telemetry_surfaces",
    }
)
ROLE_SPEC_KEYS: frozenset[str] = frozenset(
    {
        "primary",
        "fallback",
        "fallback_semantics",
        "surface",
        "gemini_transport",
        "agy_harness_first",
        "direct_model",
        "direct_endpoint",
        "egress_class",
        "effort",
        "require_parameters",
        "forbid_temperature",
        "cold_context_required",
        "expected_input_cost_per_1m_usd",
        "expected_output_cost_per_1m_usd",
        "direct_systemone_input_cost_per_1m_usd",
        "required_input_modalities",
        "required_output_modalities",
        "required_parameters",
        "notes",
        "max_tokens",
        "harness_alias",
        "fallback_harness_alias",
        "pinned_direct_slug",
        "smoke_test_slug",
        "local_embedding_slug",
        "local_asr_slug",
        "forbid_ocr_and_judgment",
        "cross_family_preferred",
        "cross_family_of",
        "supported_efforts",
        "variant_floor",
        "variant_ceiling",
    }
)
BANLIST_ROOT_KEYS: frozenset[str] = frozenset({"schema_version", "updated_utc", "banned", "drift_findings"})
LINT_RULES_ROOT_KEYS: frozenset[str] = frozenset(
    {"schema_version", "updated_utc", "rules", "banned", "drift_findings", "mandatory_prohibitions"}
)
BAN_RULE_KEYS: frozenset[str] = frozenset({"id", "pattern", "severity", "replacement", "reason"})
DRIFT_NOTE_KEYS: frozenset[str] = frozenset({"repo", "location", "slugs", "issue"})
MODEL_REGISTRY_ROOT_KEYS: frozenset[str] = frozenset({"schema_version", "updated_utc", "models"})
MODEL_ENTRY_KEYS: frozenset[str] = frozenset(
    {
        "vendor",
        "family",
        "variant",
        "version",
        "lineage",
        "base_model",
        "status",
        "aliases",
        "incompatibilities",
    }
)
MATRIX_ROOT_KEYS: frozenset[str] = frozenset({"schema_version", "updated_utc", "families"})
FAMILY_MATRIX_KEYS: frozenset[str] = frozenset({"variants", "versions", "unvarianted_versions"})


class ModelStatus(StrEnum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    RETIRED = "retired"


class BanSeverity(StrEnum):
    BANNED = "banned"
    UNPINNED = "unpinned"


@dataclass(frozen=True)
class RoleSpec:
    name: str
    primary: str
    fallback: str | None
    surface: RoleSurface
    effort: str
    require_parameters: bool
    forbid_temperature: bool
    cold_context_required: bool
    expected_input_cost_per_1m_usd: float
    expected_output_cost_per_1m_usd: float
    required_input_modalities: tuple[str, ...]
    required_output_modalities: tuple[str, ...]
    required_parameters: tuple[str, ...]
    notes: str
    egress_class: EgressClass | None = None
    fallback_semantics: str | None = None
    direct_systemone_input_cost_per_1m_usd: float | None = None
    max_tokens: int | None = None
    harness_alias: str | None = None
    fallback_harness_alias: str | None = None
    pinned_direct_slug: str | None = None
    smoke_test_slug: str | None = None
    local_embedding_slug: str | None = None
    local_asr_slug: str | None = None
    forbid_ocr_and_judgment: bool = False
    cross_family_preferred: bool = False
    cross_family_of: tuple[str, ...] = ()
    gemini_transport: str | None = None
    agy_harness_first: bool | None = None
    direct_model: str | None = None
    direct_endpoint: str | None = None
    supported_efforts: tuple[str, ...] = ()
    variant_floor: str | None = None
    variant_ceiling: str | None = None


@dataclass(frozen=True)
class GeminiTransportConfig:
    default_policy: str
    routing_mode_env: str
    allowed_routing_modes: tuple[str, ...]
    default_routing_mode: str
    direct_api_url: str
    direct_decisions_url: str
    direct_api_key_envs: tuple[str, ...]
    strip_google_prefix_for_direct: bool
    failover_url: str
    failover_api_key_envs: tuple[str, ...]
    failover_on: tuple[str, ...]
    never_failover_on: tuple[str, ...]
    telemetry_surfaces: tuple[str, ...]


@dataclass(frozen=True)
class RolesConfig:
    schema_version: int
    updated_utc: str
    default_openrouter_url: str
    require_parameters_default: bool
    data_collection_default: str
    include_usage_default: bool
    roles: dict[str, RoleSpec]
    gemini_transport: GeminiTransportConfig | None = None


@dataclass(frozen=True)
class BanRule:
    rule_id: str
    pattern: str
    compiled: re.Pattern[str]
    severity: BanSeverity
    replacement: str
    reason: str


@dataclass(frozen=True)
class DriftNote:
    repo: str
    location: str
    slugs: tuple[str, ...]
    issue: str


@dataclass(frozen=True)
class BanlistConfig:
    schema_version: int
    updated_utc: str
    rules: tuple[BanRule, ...]
    drift_findings: tuple[DriftNote, ...]
    mandatory_prohibitions: tuple[str, ...] = ()
    used_legacy_banlist_fallback: bool = False
    deprecation_warning: str | None = None


@dataclass(frozen=True)
class ModelRegistryEntry:
    model: str
    vendor: str
    family: str
    variant: str | None
    version: str
    lineage: str | None
    base_model: str | None
    status: ModelStatus
    aliases: tuple[str, ...] = ()
    incompatibilities: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModelRegistryConfig:
    schema_version: int
    updated_utc: str
    models: dict[str, ModelRegistryEntry]
    alias_index: dict[str, str]


@dataclass(frozen=True)
class FamilyMatrix:
    family: str
    variants: tuple[str, ...]
    versions: dict[str, tuple[str, ...]]
    unvarianted_versions: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModelMatrixConfig:
    schema_version: int
    updated_utc: str
    families: dict[str, FamilyMatrix]


@dataclass(frozen=True)
class ProviderModelRecord:
    model_id: str
    context_length: int
    input_modalities: tuple[str, ...]
    output_modalities: tuple[str, ...]
    supported_parameters: tuple[str, ...]
    prompt_per_1m_usd: float
    completion_per_1m_usd: float


@dataclass(frozen=True)
class ProviderSnapshot:
    schema_version: int
    source_url: str
    synced_at_utc: str
    model_count: int
    models: dict[str, ProviderModelRecord]


@dataclass(frozen=True)
class SyncReport:
    snapshot_path: Path
    model_count: int
    used_offline_snapshot: bool
    errors: tuple[str, ...]
    price_changes: tuple[str, ...]


class CatalogFetcher(Protocol):
    def fetch_models_payload(self) -> dict[str, Any]: ...


class HttpCatalogFetcher:
    def __init__(self, url: str = DEFAULT_OPENROUTER_MODELS_URL, timeout_sec: float = 20.0) -> None:
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"catalog url must use https: {url!r}")
        self._url = url
        self._timeout_sec = timeout_sec

    def fetch_models_payload(self) -> dict[str, Any]:
        req = urllib.request.Request(  # noqa: S310 - scheme validated as https in __init__
            self._url,
            headers={"Accept": "application/json", "User-Agent": "ars-sync/0.0.0"},
        )
        with urllib.request.urlopen(req, timeout=self._timeout_sec) as resp:  # noqa: S310
            payload: Any = json.load(resp)
        if not isinstance(payload, dict):
            raise TypeError("openrouter response root must be a JSON object")
        return payload


class FileCatalogFetcher:
    def __init__(self, source_path: Path) -> None:
        self._source_path = source_path

    def fetch_models_payload(self) -> dict[str, Any]:
        payload: Any = json.loads(self._source_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise TypeError(f"catalog payload in {self._source_path} must be a JSON object")
        return payload


def _require_str(mapping: dict[str, Any], key: str, context: str) -> str:
    val = mapping.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{context}.{key} must be a non-empty string, got {val!r}")
    return val.strip()


def _optional_str(mapping: dict[str, Any], key: str, context: str) -> str | None:
    val = mapping.get(key)
    if val is None:
        return None
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{context}.{key} must be a non-empty string when present, got {val!r}")
    return val.strip()


def _require_bool(mapping: dict[str, Any], key: str, context: str, *, default: bool | None = None) -> bool:
    if key not in mapping and default is not None:
        return default
    val = mapping.get(key)
    if not isinstance(val, bool):
        raise TypeError(f"{context}.{key} must be a boolean, got {val!r}")
    return val


def _require_float(mapping: dict[str, Any], key: str, context: str) -> float:
    val = mapping.get(key)
    if isinstance(val, bool) or not isinstance(val, int | float):
        raise TypeError(f"{context}.{key} must be a number, got {val!r}")
    return float(val)


def _require_str_tuple(mapping: dict[str, Any], key: str, context: str) -> tuple[str, ...]:
    val = mapping.get(key)
    if not isinstance(val, list) or not all(isinstance(item, str) and item.strip() for item in val):
        raise ValueError(f"{context}.{key} must be a list of non-empty strings, got {val!r}")
    return tuple(item.strip() for item in val)


def _reject_unknown_keys(mapping: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise ValueError(f"{context} contains unknown keys: {unknown}")


def _optional_float(mapping: dict[str, Any], key: str, context: str) -> float | None:
    val = mapping.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int | float):
        raise TypeError(f"{context}.{key} must be a number, got {val!r}")
    return float(val)


def _optional_str_tuple(mapping: dict[str, Any], key: str, context: str) -> tuple[str, ...]:
    if key not in mapping:
        return ()
    return _require_str_tuple(mapping, key, context)


def load_roles_config(path: Path) -> RolesConfig:
    raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    _reject_unknown_keys(raw, ROLES_ROOT_KEYS, "roles.toml")
    schema_version = raw.get("schema_version")
    if schema_version != 1:
        raise ValueError(f"roles.toml schema_version must be 1, got {schema_version!r}")
    updated_utc = _require_str(raw, "updated_utc", "roles")
    default_url = _require_str(raw, "default_openrouter_url", "roles")
    defaults = raw.get("openrouter_defaults")
    if not isinstance(defaults, dict):
        raise TypeError("roles.toml [openrouter_defaults] table is required")
    _reject_unknown_keys(defaults, OPENROUTER_DEFAULTS_KEYS, "openrouter_defaults")
    req_params_default = _require_bool(defaults, "require_parameters", "openrouter_defaults")
    data_coll_default = _require_str(defaults, "data_collection", "openrouter_defaults")
    if data_coll_default != "deny":
        raise ValueError(f"openrouter_defaults.data_collection must be 'deny', got {data_coll_default!r}")
    include_usage_default = _require_bool(defaults, "include_usage", "openrouter_defaults", default=True)

    gemini_transport_cfg: GeminiTransportConfig | None = None
    if "gemini_transport" in raw:
        gt_raw = raw["gemini_transport"]
        if not isinstance(gt_raw, dict):
            raise TypeError("roles.toml [gemini_transport] must be a TOML table")
        _reject_unknown_keys(gt_raw, GEMINI_TRANSPORT_KEYS, "gemini_transport")
        allowed_modes = _require_str_tuple(gt_raw, "allowed_routing_modes", "gemini_transport")
        default_mode = _require_str(gt_raw, "default_routing_mode", "gemini_transport")
        if default_mode not in allowed_modes:
            raise ValueError(
                f"gemini_transport.default_routing_mode ({default_mode!r}) must be in "
                f"allowed_routing_modes ({list(allowed_modes)!r})"
            )
        gemini_transport_cfg = GeminiTransportConfig(
            default_policy=_require_str(gt_raw, "default_policy", "gemini_transport"),
            routing_mode_env=_require_str(gt_raw, "routing_mode_env", "gemini_transport"),
            allowed_routing_modes=allowed_modes,
            default_routing_mode=default_mode,
            direct_api_url=_require_str(gt_raw, "direct_api_url", "gemini_transport"),
            direct_decisions_url=_require_str(gt_raw, "direct_decisions_url", "gemini_transport"),
            direct_api_key_envs=_require_str_tuple(gt_raw, "direct_api_key_envs", "gemini_transport"),
            strip_google_prefix_for_direct=_require_bool(
                gt_raw, "strip_google_prefix_for_direct", "gemini_transport"
            ),
            failover_url=_require_str(gt_raw, "failover_url", "gemini_transport"),
            failover_api_key_envs=_require_str_tuple(gt_raw, "failover_api_key_envs", "gemini_transport"),
            failover_on=_require_str_tuple(gt_raw, "failover_on", "gemini_transport"),
            never_failover_on=_require_str_tuple(gt_raw, "never_failover_on", "gemini_transport"),
            telemetry_surfaces=_require_str_tuple(gt_raw, "telemetry_surfaces", "gemini_transport"),
        )

    roles_table = raw.get("roles")
    if not isinstance(roles_table, dict) or not roles_table:
        raise ValueError("roles.toml [roles] table must define at least one role")

    roles: dict[str, RoleSpec] = {}
    for role_name, entry in roles_table.items():
        if not isinstance(entry, dict):
            raise TypeError(f"roles.{role_name} must be a TOML table")
        ctx = f"roles.{role_name}"
        _reject_unknown_keys(entry, ROLE_SPEC_KEYS, ctx)
        surface_raw = _require_str(entry, "surface", ctx)
        try:
            surface = RoleSurface(surface_raw)
        except ValueError as err:
            raise ValueError(f"{ctx}.surface unknown value {surface_raw!r}") from err
        egress_raw = _optional_str(entry, "egress_class", ctx)
        egress_class: EgressClass | None = None
        if egress_raw is not None:
            try:
                egress_class = EgressClass(egress_raw)
            except ValueError as err:
                raise ValueError(f"{ctx}.egress_class unknown value {egress_raw!r}") from err
        effort = _require_str(entry, "effort", ctx)
        if effort not in VALID_EFFORTS:
            raise ValueError(f"{ctx}.effort must be one of {sorted(VALID_EFFORTS)}, got {effort!r}")
        fallback_semantics = _optional_str(entry, "fallback_semantics", ctx)
        fallback = _optional_str(entry, "fallback", ctx)
        if fallback is None and fallback_semantics != "none":
            raise ValueError(f"{ctx}.fallback is required unless fallback_semantics = 'none'")
        max_tokens_raw = entry.get("max_tokens")
        if max_tokens_raw is not None and (
            isinstance(max_tokens_raw, bool) or not isinstance(max_tokens_raw, int) or max_tokens_raw <= 0
        ):
            raise ValueError(f"{ctx}.max_tokens must be a positive integer, got {max_tokens_raw!r}")
        agy_harness_raw = entry.get("agy_harness_first")
        if agy_harness_raw is not None and not isinstance(agy_harness_raw, bool):
            raise TypeError(f"{ctx}.agy_harness_first must be a bool, got {type(agy_harness_raw).__name__}")
        roles[role_name] = RoleSpec(
            name=role_name,
            primary=_require_str(entry, "primary", ctx),
            fallback=fallback,
            surface=surface,
            egress_class=egress_class,
            fallback_semantics=fallback_semantics,
            effort=effort,
            require_parameters=_require_bool(entry, "require_parameters", ctx),
            forbid_temperature=_require_bool(entry, "forbid_temperature", ctx),
            cold_context_required=_require_bool(entry, "cold_context_required", ctx),
            expected_input_cost_per_1m_usd=_require_float(entry, "expected_input_cost_per_1m_usd", ctx),
            expected_output_cost_per_1m_usd=_require_float(entry, "expected_output_cost_per_1m_usd", ctx),
            direct_systemone_input_cost_per_1m_usd=_optional_float(
                entry, "direct_systemone_input_cost_per_1m_usd", ctx
            ),
            required_input_modalities=_require_str_tuple(entry, "required_input_modalities", ctx),
            required_output_modalities=_require_str_tuple(entry, "required_output_modalities", ctx),
            required_parameters=_require_str_tuple(entry, "required_parameters", ctx),
            notes=_require_str(entry, "notes", ctx),
            max_tokens=max_tokens_raw,
            harness_alias=_optional_str(entry, "harness_alias", ctx),
            fallback_harness_alias=_optional_str(entry, "fallback_harness_alias", ctx),
            pinned_direct_slug=_optional_str(entry, "pinned_direct_slug", ctx),
            smoke_test_slug=_optional_str(entry, "smoke_test_slug", ctx),
            local_embedding_slug=_optional_str(entry, "local_embedding_slug", ctx),
            local_asr_slug=_optional_str(entry, "local_asr_slug", ctx),
            forbid_ocr_and_judgment=_require_bool(entry, "forbid_ocr_and_judgment", ctx, default=False),
            cross_family_preferred=_require_bool(entry, "cross_family_preferred", ctx, default=False),
            cross_family_of=_optional_str_tuple(entry, "cross_family_of", ctx),
            gemini_transport=_optional_str(entry, "gemini_transport", ctx),
            agy_harness_first=agy_harness_raw,
            direct_model=_optional_str(entry, "direct_model", ctx),
            direct_endpoint=_optional_str(entry, "direct_endpoint", ctx),
            supported_efforts=_optional_str_tuple(entry, "supported_efforts", ctx),
            variant_floor=_optional_str(entry, "variant_floor", ctx),
            variant_ceiling=_optional_str(entry, "variant_ceiling", ctx),
        )
        sup_eff = roles[role_name].supported_efforts
        for eff in sup_eff:
            if eff not in VALID_EFFORTS:
                raise ValueError(f"{ctx}.supported_efforts contains invalid effort {eff!r}")
        if sup_eff and effort not in sup_eff:
            raise ValueError(f"{ctx}.effort {effort!r} is not in supported_efforts {sup_eff!r}")

    return RolesConfig(
        schema_version=1,
        updated_utc=updated_utc,
        default_openrouter_url=default_url,
        require_parameters_default=req_params_default,
        data_collection_default=data_coll_default,
        include_usage_default=include_usage_default,
        roles=roles,
        gemini_transport=gemini_transport_cfg,
    )


def _compile_slug_pattern(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9._-])(?:{pattern})(?=$|[^A-Za-z0-9._-])")


def _parse_lint_rules_file(
    path: Path,
    *,
    used_legacy_fallback: bool = False,
    deprecation_warning: str | None = None,
) -> BanlistConfig:
    label = path.name
    raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    _reject_unknown_keys(raw, LINT_RULES_ROOT_KEYS, label)
    schema_version = raw.get("schema_version")
    if schema_version != 1:
        raise ValueError(f"{label} schema_version must be 1, got {schema_version!r}")
    updated_utc = _require_str(raw, "updated_utc", label)
    if "rules" in raw and "banned" in raw:
        raise ValueError(f"{label} cannot mix [[rules]] and legacy [[banned]] in the same file")
    rule_list = raw.get("rules") if "rules" in raw else raw.get("banned")
    if not isinstance(rule_list, list) or not rule_list:
        raise ValueError(f"{label} [[rules]] (or legacy [[banned]]) must contain at least one rule")

    seen_ids: set[str] = set()
    rules: list[BanRule] = []
    for idx, item in enumerate(rule_list):
        if not isinstance(item, dict):
            raise TypeError(f"{label}.rules[{idx}] must be a table")
        ctx = f"{label}.rules[{idx}]"
        _reject_unknown_keys(item, BAN_RULE_KEYS, ctx)
        rule_id = _require_str(item, "id", ctx)
        if rule_id in seen_ids:
            raise ValueError(f"duplicate lint rule id {rule_id!r}")
        seen_ids.add(rule_id)
        pattern = _require_str(item, "pattern", ctx)
        try:
            compiled = _compile_slug_pattern(pattern)
        except re.error as err:
            raise ValueError(f"{ctx}.pattern invalid regex {pattern!r}: {err}") from err
        sev_raw = _require_str(item, "severity", ctx)
        try:
            severity = BanSeverity(sev_raw)
        except ValueError as err:
            raise ValueError(f"{ctx}.severity unknown value {sev_raw!r}") from err
        rules.append(
            BanRule(
                rule_id=rule_id,
                pattern=pattern,
                compiled=compiled,
                severity=severity,
                replacement=_require_str(item, "replacement", ctx),
                reason=_require_str(item, "reason", ctx),
            )
        )

    findings_raw = raw.get("drift_findings", [])
    if not isinstance(findings_raw, list):
        raise TypeError(f"{label} drift_findings must be a list of tables")
    drift_notes: list[DriftNote] = []
    for idx, item in enumerate(findings_raw):
        if not isinstance(item, dict):
            raise TypeError(f"{label}.drift_findings[{idx}] must be a table")
        ctx = f"{label}.drift_findings[{idx}]"
        _reject_unknown_keys(item, DRIFT_NOTE_KEYS, ctx)
        drift_notes.append(
            DriftNote(
                repo=_require_str(item, "repo", ctx),
                location=_require_str(item, "location", ctx),
                slugs=_require_str_tuple(item, "slugs", ctx),
                issue=_require_str(item, "issue", ctx),
            )
        )

    prohibitions = _optional_str_tuple(raw, "mandatory_prohibitions", label)
    if prohibitions:
        rule_id = "mandatory_prohibitions"
        if rule_id in seen_ids:
            raise ValueError(f"duplicate lint rule id {rule_id!r}")
        blocked = set(prohibitions)
        registry_path = path.with_name("models.toml")
        if registry_path.is_file():
            registry = load_model_registry(registry_path)
            for model in registry.models.values():
                names = {model.model, *model.aliases}
                if names & blocked:
                    blocked.update(names)
        pattern = "|".join(re.escape(name) for name in sorted(blocked, key=lambda name: (-len(name), name)))
        rules.append(
            BanRule(
                rule_id=rule_id,
                pattern=pattern,
                compiled=_compile_slug_pattern(pattern),
                severity=BanSeverity.BANNED,
                replacement="Choose a permitted model for this role.",
                reason="Explicitly prohibited by the model lint configuration.",
            )
        )
    return BanlistConfig(
        schema_version=1,
        updated_utc=updated_utc,
        rules=tuple(rules),
        drift_findings=tuple(drift_notes),
        mandatory_prohibitions=prohibitions,
        used_legacy_banlist_fallback=used_legacy_fallback,
        deprecation_warning=deprecation_warning,
    )


def load_lint_rules_config(path_or_dir: Path) -> BanlistConfig:
    """Load lint_rules.toml, preferring it over deprecated banlist.toml fallback."""
    if path_or_dir.is_dir():
        lint_path = path_or_dir / "lint_rules.toml"
        legacy_path = path_or_dir / "banlist.toml"
        if lint_path.is_file():
            current = _parse_lint_rules_file(lint_path)
            if legacy_path.is_file():
                _parse_lint_rules_file(legacy_path)
            return current
        if legacy_path.is_file():
            warn = (
                "models/banlist.toml is deprecated and will be removed after this transition release; "
                "migrate to models/lint_rules.toml"
            )
            return _parse_lint_rules_file(
                legacy_path,
                used_legacy_fallback=True,
                deprecation_warning=warn,
            )
        raise FileNotFoundError(f"missing lint_rules.toml (or deprecated banlist.toml) in {path_or_dir}")
    return _parse_lint_rules_file(path_or_dir)


def load_banlist_config(path: Path) -> BanlistConfig:
    """Deprecated compatibility alias for load_lint_rules_config."""
    return load_lint_rules_config(path)


def load_model_registry(path: Path) -> ModelRegistryConfig:
    raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    _reject_unknown_keys(raw, MODEL_REGISTRY_ROOT_KEYS, "models.toml")
    if raw.get("schema_version") != 1:
        raise ValueError(f"models.toml schema_version must be 1, got {raw.get('schema_version')!r}")
    updated_utc = _require_str(raw, "updated_utc", "models.toml")
    models_table = raw.get("models")
    if not isinstance(models_table, dict) or not models_table:
        raise ValueError("models.toml [models] must contain at least one canonical model")

    models: dict[str, ModelRegistryEntry] = {}
    alias_index: dict[str, str] = {}
    for canonical_id, entry in models_table.items():
        if not isinstance(canonical_id, str) or not canonical_id.strip():
            raise ValueError("models.toml model key must be a non-empty string")
        if not isinstance(entry, dict):
            raise TypeError(f"models.{canonical_id} must be a TOML table")
        ctx = f"models.{canonical_id}"
        _reject_unknown_keys(entry, MODEL_ENTRY_KEYS, ctx)
        status_raw = _require_str(entry, "status", ctx)
        try:
            status = ModelStatus(status_raw)
        except ValueError as err:
            raise ValueError(f"{ctx}.status unknown value {status_raw!r}") from err
        aliases = _optional_str_tuple(entry, "aliases", ctx)
        incompatibilities = _optional_str_tuple(entry, "incompatibilities", ctx)
        rec = ModelRegistryEntry(
            model=canonical_id,
            vendor=_require_str(entry, "vendor", ctx),
            family=_require_str(entry, "family", ctx),
            variant=_optional_str(entry, "variant", ctx),
            version=_require_str(entry, "version", ctx),
            lineage=_optional_str(entry, "lineage", ctx),
            base_model=_optional_str(entry, "base_model", ctx),
            status=status,
            aliases=aliases,
            incompatibilities=incompatibilities,
        )
        models[canonical_id] = rec
        for alias in aliases:
            if alias in models_table:
                raise ValueError(
                    f"alias {alias!r} on model {canonical_id!r} collides with canonical model ID {alias!r}"
                )
            if alias in alias_index and alias_index[alias] != canonical_id:
                raise ValueError(
                    f"duplicate alias {alias!r} maps to both {alias_index[alias]!r} and {canonical_id!r}"
                )
            alias_index[alias] = canonical_id

    return ModelRegistryConfig(
        schema_version=1,
        updated_utc=updated_utc,
        models=models,
        alias_index=alias_index,
    )


def load_model_matrix(
    path: Path,
    *,
    registry: ModelRegistryConfig | None = None,
) -> ModelMatrixConfig:
    raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    _reject_unknown_keys(raw, MATRIX_ROOT_KEYS, "matrix.toml")
    if raw.get("schema_version") != 1:
        raise ValueError(f"matrix.toml schema_version must be 1, got {raw.get('schema_version')!r}")
    updated_utc = _require_str(raw, "updated_utc", "matrix.toml")
    families_table = raw.get("families")
    if not isinstance(families_table, dict) or not families_table:
        raise ValueError("matrix.toml [families] must contain at least one family")

    families: dict[str, FamilyMatrix] = {}
    for fam_name, entry in families_table.items():
        if not isinstance(entry, dict):
            raise TypeError(f"families.{fam_name} must be a TOML table")
        ctx = f"families.{fam_name}"
        _reject_unknown_keys(entry, FAMILY_MATRIX_KEYS, ctx)
        variants = _require_str_tuple(entry, "variants", ctx)
        if len(set(variants)) != len(variants):
            raise ValueError(f"{ctx}.variants contains duplicate entries")
        versions_raw = entry.get("versions", {})
        if not isinstance(versions_raw, dict):
            raise TypeError(f"{ctx}.versions must be a TOML table")
        versions: dict[str, tuple[str, ...]] = {}
        for var in variants:
            ver_list = _require_str_tuple(versions_raw, var, f"{ctx}.versions")
            if not ver_list:
                raise ValueError(f"{ctx}.versions.{var} must be non-empty")
            if len(set(ver_list)) != len(ver_list):
                raise ValueError(f"{ctx}.versions.{var} contains duplicate entries")
            if registry is not None:
                for mid in ver_list:
                    rec = registry.models.get(mid)
                    if rec is None:
                        raise ValueError(f"{ctx}.versions.{var} references unknown model {mid!r}")
                    if rec.family != fam_name:
                        raise ValueError(
                            f"{ctx}.versions.{var} model {mid!r} belongs to family {rec.family!r}, expected {fam_name!r}"
                        )
                    if rec.variant != var:
                        raise ValueError(
                            f"{ctx}.versions.{var} model {mid!r} has variant {rec.variant!r}, expected {var!r}"
                        )
            versions[var] = ver_list
        extra_vars = set(versions_raw) - set(variants)
        if extra_vars:
            raise ValueError(f"{ctx}.versions contains unlisted variants: {sorted(extra_vars)}")
        unvarianted = _optional_str_tuple(entry, "unvarianted_versions", ctx)
        if len(set(unvarianted)) != len(unvarianted):
            raise ValueError(f"{ctx}.unvarianted_versions contains duplicate entries")
        if not variants and not unvarianted:
            raise ValueError(f"{ctx} must specify variants or unvarianted_versions")
        if registry is not None:
            for mid in unvarianted:
                rec = registry.models.get(mid)
                if rec is None:
                    raise ValueError(f"{ctx}.unvarianted_versions references unknown model {mid!r}")
                if rec.family != fam_name:
                    raise ValueError(
                        f"{ctx}.unvarianted_versions model {mid!r} belongs to family {rec.family!r}, expected {fam_name!r}"
                    )
                if rec.variant is not None:
                    raise ValueError(
                        f"{ctx}.unvarianted_versions model {mid!r} has variant {rec.variant!r}, expected None"
                    )
        families[fam_name] = FamilyMatrix(
            family=fam_name,
            variants=variants,
            versions=versions,
            unvarianted_versions=unvarianted,
        )

    if registry is not None:
        listed = {
            mid
            for family in families.values()
            for ladder in (*family.versions.values(), family.unvarianted_versions)
            for mid in ladder
        }
        active = {mid for mid, model in registry.models.items() if model.status is ModelStatus.ACTIVE}
        if inactive := listed - active:
            raise ValueError(f"matrix.toml contains inactive models: {sorted(inactive)}")
        if missing := active - listed:
            raise ValueError(f"matrix.toml missing active models: {sorted(missing)}")

    return ModelMatrixConfig(schema_version=1, updated_utc=updated_utc, families=families)


def _token_price_to_per_1m(raw_val: Any) -> float:
    if raw_val is None:
        return 0.0
    price = float(str(raw_val))
    if price < 0:
        return -1.0
    return round(price * 1_000_000.0, 6)


def parse_openrouter_catalog(
    payload: dict[str, Any],
    *,
    source_url: str = DEFAULT_OPENROUTER_MODELS_URL,
    synced_at_utc: str | None = None,
) -> ProviderSnapshot:
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        raise ValueError("openrouter catalog payload must contain a non-empty 'data' list")

    models: dict[str, ProviderModelRecord] = {}
    for entry in data:
        if not isinstance(entry, dict):
            continue
        model_id = entry.get("id")
        if not isinstance(model_id, str) or not model_id:
            continue
        arch = entry.get("architecture")
        arch_dict = arch if isinstance(arch, dict) else {}
        in_mod = arch_dict.get("input_modalities")
        out_mod = arch_dict.get("output_modalities")
        params = entry.get("supported_parameters")
        pricing = entry.get("pricing")
        pricing_dict = pricing if isinstance(pricing, dict) else {}
        ctx_len = entry.get("context_length")
        models[model_id] = ProviderModelRecord(
            model_id=model_id,
            context_length=int(ctx_len) if isinstance(ctx_len, int) else 0,
            input_modalities=tuple(sorted(str(x) for x in in_mod)) if isinstance(in_mod, list) else (),
            output_modalities=tuple(sorted(str(x) for x in out_mod)) if isinstance(out_mod, list) else (),
            supported_parameters=tuple(sorted(str(x) for x in params)) if isinstance(params, list) else (),
            prompt_per_1m_usd=_token_price_to_per_1m(pricing_dict.get("prompt")),
            completion_per_1m_usd=_token_price_to_per_1m(pricing_dict.get("completion")),
        )

    if not models:
        raise ValueError("no valid model records parsed from openrouter catalog")

    stamp = synced_at_utc or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ordered = {mid: models[mid] for mid in sorted(models)}
    return ProviderSnapshot(
        schema_version=1,
        source_url=source_url,
        synced_at_utc=stamp,
        model_count=len(ordered),
        models=ordered,
    )


def write_provider_snapshot(snapshot: ProviderSnapshot, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = {
        "schema_version": snapshot.schema_version,
        "source_url": snapshot.source_url,
        "synced_at_utc": snapshot.synced_at_utc,
        "model_count": snapshot.model_count,
        "models": [
            {
                "id": rec.model_id,
                "context_length": rec.context_length,
                "input_modalities": list(rec.input_modalities),
                "output_modalities": list(rec.output_modalities),
                "supported_parameters": list(rec.supported_parameters),
                "prompt_per_1m_usd": rec.prompt_per_1m_usd,
                "completion_per_1m_usd": rec.completion_per_1m_usd,
            }
            for rec in snapshot.models.values()
        ],
    }
    path.write_text(json.dumps(serialized, indent=2) + "\n", encoding="utf-8")


def load_provider_snapshot(path: Path) -> ProviderSnapshot:
    raw: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise ValueError(f"invalid provider_snapshot.json at {path}")
    entries = raw.get("models")
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"provider_snapshot.json at {path} contains no models")

    models: dict[str, ProviderModelRecord] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        mid = _require_str(entry, "id", "snapshot.model")
        models[mid] = ProviderModelRecord(
            model_id=mid,
            context_length=int(entry.get("context_length", 0)),
            input_modalities=_require_str_tuple(entry, "input_modalities", f"snapshot.{mid}"),
            output_modalities=_require_str_tuple(entry, "output_modalities", f"snapshot.{mid}"),
            supported_parameters=_require_str_tuple(entry, "supported_parameters", f"snapshot.{mid}"),
            prompt_per_1m_usd=_require_float(entry, "prompt_per_1m_usd", f"snapshot.{mid}"),
            completion_per_1m_usd=_require_float(entry, "completion_per_1m_usd", f"snapshot.{mid}"),
        )

    return ProviderSnapshot(
        schema_version=1,
        source_url=_require_str(raw, "source_url", "snapshot"),
        synced_at_utc=_require_str(raw, "synced_at_utc", "snapshot"),
        model_count=len(models),
        models=models,
    )


def verify_roles_against_snapshot(
    roles_cfg: RolesConfig,
    snapshot: ProviderSnapshot,
    previous_snapshot: ProviderSnapshot | None = None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    errors: list[str] = []
    price_changes: list[str] = []

    for role in roles_cfg.roles.values():
        if role.pinned_direct_slug is not None:
            pinned_prefix = role.pinned_direct_slug.rsplit(".", 1)[0]
            if pinned_prefix not in role.primary:
                errors.append(
                    f"roles.{role.name}.primary ({role.primary!r}) does not match "
                    f"pinned_direct_slug {role.pinned_direct_slug!r}"
                )

        if (
            role.surface == RoleSurface.OPENROUTER_SYSTEMONE
            and role.fallback is not None
            and "/" in role.fallback
            and not role.fallback.startswith("typesafe/")
        ):
            errors.append(
                f"roles.{role.name}.fallback ({role.fallback!r}) silently swaps calibrated "
                "System One engine for a generative LLM; set fallback_semantics = 'none'"
            )

        if role.egress_class == EgressClass.LOCAL_ONLY:
            if role.require_parameters:
                errors.append(
                    f"roles.{role.name} has egress_class='local_only' but sets OpenRouter "
                    "require_parameters=true"
                )
            for slot_label, slug in (("primary", role.primary), ("fallback", role.fallback)):
                if slug is not None and slug in snapshot.models:
                    errors.append(
                        f"roles.{role.name}.{slot_label} ({slug!r}) has egress_class='local_only' "
                        "but resolves to an external OpenRouter catalog slug"
                    )
            continue

        if role.cross_family_of or role.cross_family_preferred:
            role_vendors = {
                s.split("/", 1)[0] for s in (role.primary, role.fallback) if s is not None and "/" in s
            }
            if role.cross_family_of:
                unknown_targets = [t for t in role.cross_family_of if t not in roles_cfg.roles]
                if unknown_targets:
                    errors.append(f"roles.{role.name}.cross_family_of unknown roles {unknown_targets}")
                else:
                    target_vendors = {
                        roles_cfg.roles[t].primary.split("/", 1)[0]
                        for t in role.cross_family_of
                        if "/" in roles_cfg.roles[t].primary
                    }
                    if target_vendors and not (role_vendors - target_vendors):
                        errors.append(
                            f"roles.{role.name} requires cross-family separation from "
                            f"{list(role.cross_family_of)} ({sorted(target_vendors)}) but all slots "
                            f"use {sorted(role_vendors)}"
                        )
            elif len(role_vendors) < 2:
                errors.append(
                    f"roles.{role.name} sets cross_family_preferred=true but lacks slots from >=2 vendors"
                )

        candidate_slugs: list[tuple[str, str, bool]] = [("primary", role.primary, True)]
        if role.fallback is not None:
            candidate_slugs.append(("fallback", role.fallback, False))
        if role.smoke_test_slug and "/" in role.smoke_test_slug:
            candidate_slugs.append(("smoke_test_slug", role.smoke_test_slug, False))

        for slot_label, slug, check_expected_price in candidate_slugs:
            if "/" not in slug:
                continue
            rec = snapshot.models.get(slug)
            if rec is None:
                if (
                    role.surface
                    in {
                        RoleSurface.OPENROUTER_SYSTEMONE,
                        RoleSurface.GOOGLE_DIRECT_THEN_OPENROUTER,
                    }
                    and "decisions" in role.required_output_modalities
                ):
                    # OpenRouter /api/v1/models omits output_modalities=["decisions"] models
                    # (verified live: google/gemini-decision-2 is served via /api/v1/decisions
                    # and /api/v1/models/<slug>/endpoints).
                    continue
                errors.append(
                    f"roles.{role.name}.{slot_label} slug {slug!r} does not exist in OpenRouter catalog"
                )
                continue

            missing_in = [m for m in role.required_input_modalities if m not in rec.input_modalities]
            if missing_in:
                errors.append(
                    f"roles.{role.name}.{slot_label} ({slug}) missing required input modalities {missing_in}; "
                    f"catalog has {list(rec.input_modalities)}"
                )
            missing_out = [m for m in role.required_output_modalities if m not in rec.output_modalities]
            if missing_out:
                errors.append(
                    f"roles.{role.name}.{slot_label} ({slug}) missing required output modalities {missing_out}; "
                    f"catalog has {list(rec.output_modalities)}"
                )
            missing_params = [p for p in role.required_parameters if p not in rec.supported_parameters]
            if missing_params:
                errors.append(
                    f"roles.{role.name}.{slot_label} ({slug}) missing required parameters {missing_params}; "
                    f"catalog has {list(rec.supported_parameters)}"
                )
            if not role.forbid_temperature and "temperature" not in rec.supported_parameters:
                errors.append(
                    f"roles.{role.name}.{slot_label} ({slug}) omits 'temperature' from supported_parameters "
                    "while forbid_temperature=false"
                )
            if role.forbid_ocr_and_judgment and "image" not in rec.output_modalities:
                errors.append(
                    f"roles.{role.name}.{slot_label} ({slug}) is marked image-gen only but lacks 'image' output modality"
                )

            if check_expected_price and (
                abs(rec.prompt_per_1m_usd - role.expected_input_cost_per_1m_usd) > PRICE_DRIFT_TOLERANCE_USD
                or abs(rec.completion_per_1m_usd - role.expected_output_cost_per_1m_usd)
                > PRICE_DRIFT_TOLERANCE_USD
            ):
                price_changes.append(
                    f"roles.{role.name} ({slug}): expected ${role.expected_input_cost_per_1m_usd}/"
                    f"${role.expected_output_cost_per_1m_usd} per 1M, live catalog has "
                    f"${rec.prompt_per_1m_usd}/${rec.completion_per_1m_usd} per 1M"
                )

            if previous_snapshot is not None and slug in previous_snapshot.models:
                prev = previous_snapshot.models[slug]
                if (
                    abs(rec.prompt_per_1m_usd - prev.prompt_per_1m_usd) > PRICE_DRIFT_TOLERANCE_USD
                    or abs(rec.completion_per_1m_usd - prev.completion_per_1m_usd) > PRICE_DRIFT_TOLERANCE_USD
                ):
                    price_changes.append(
                        f"snapshot delta ({slug}): ${prev.prompt_per_1m_usd}/${prev.completion_per_1m_usd} -> "
                        f"${rec.prompt_per_1m_usd}/${rec.completion_per_1m_usd} per 1M"
                    )

    deduped_prices = tuple(dict.fromkeys(price_changes))
    return tuple(errors), deduped_prices


def sync_models(
    repo_root: Path,
    *,
    fetcher: CatalogFetcher | None = None,
    allow_offline: bool = False,
) -> SyncReport:
    roles_cfg = load_roles_config(repo_root / "skill" / "models" / "roles.toml")
    snapshot_path = repo_root / "snapshots" / "provider_snapshot.json"
    previous_snapshot = load_provider_snapshot(snapshot_path) if snapshot_path.is_file() else None
    active_fetcher: CatalogFetcher = fetcher or HttpCatalogFetcher()

    used_offline = False
    try:
        payload = active_fetcher.fetch_models_payload()
        snapshot = parse_openrouter_catalog(payload)
        write_provider_snapshot(snapshot, snapshot_path)
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        if not allow_offline or previous_snapshot is None:
            raise SystemExit(
                f"failed to fetch OpenRouter catalog ({err}); pass --allow-offline with an existing snapshot"
            ) from err
        snapshot = previous_snapshot
        used_offline = True

    errors, price_changes = verify_roles_against_snapshot(roles_cfg, snapshot, previous_snapshot)
    return SyncReport(
        snapshot_path=snapshot_path,
        model_count=snapshot.model_count,
        used_offline_snapshot=used_offline,
        errors=errors,
        price_changes=price_changes,
    )
