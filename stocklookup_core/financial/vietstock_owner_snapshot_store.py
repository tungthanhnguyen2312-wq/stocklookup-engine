"""Decoupled, immutable V-OWNER snapshot store, resource admission, and atomic activation.

Executable code and calculation/rights contracts remain source-pinned in Git, while
the active V-OWNER financial data snapshot identity lives in a mutable pointer file
(``ACTIVE_SNAPSHOT.json``) under ``<retained_root>/operations-review/vietstock-owner-research-v1/``.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from stocklookup_core.acquisition.artifact_io import atomic_write_json, retain_immutable_bytes
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT
from stocklookup_core.financial.vietstock_owner_export_import import (
    EXTRACTOR_VERSION,
    TIER,
    _SCOPE_TOKENS,
    _structured_unit,
    import_exports,
)

POLICY_RELATIVE_PATH = "config/vietstock_owner_research_snapshot.json"
RIGHTS_RELATIVE_PATH = "config/provider_research_valuation_rights.json"
STORE_RELATIVE_ROOT = "operations-review/vietstock-owner-research-v1"
ACTIVE_POINTER_FILENAME = "ACTIVE_SNAPSHOT.json"
ACTIVE_POINTER_SCHEMA = "vietstock_owner_active_snapshot/v1"
SNAPSHOT_IDENTITY_PREFIX = "vietstock_owner_research_snapshot/v1"
KNOWLEDGE_CLOCK = "VENDOR_DATES_ONLY_NOT_PIT"
SOURCE_CLASS = "V-OWNER"
NORMALIZED_LONG_CONTRACT = "structured_financial_research_input/v1"

VN_TZ = timezone(timedelta(hours=7))
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

DEFAULT_RESOURCE_LIMITS: dict[str, int] = {
    "max_xlsx_files": 250,
    "max_xlsx_file_bytes": 10 * 1024 * 1024,
    "max_xlsx_uncompressed_bytes": 64 * 1024 * 1024,
    "max_total_xlsx_bytes": 128 * 1024 * 1024,
    "max_manifest_bytes": 1024 * 1024,
    "max_facts_bytes": 8 * 1024 * 1024,
    "max_observations_bytes": 600 * 1024 * 1024,
    "max_observation_count": 600000,
    "max_fact_count": 10000,
    "max_usable_facts": 5000,
    "max_ticker_count": 200,
}

_USABLE_METRIC_KEYS = frozenset({
    "parent_profit_after_tax_ttm",
    "net_revenue_ttm",
    "profit_before_tax_ttm",
    "operating_cash_flow_ttm",
    "parent_equity",
    "total_equity",
    "total_assets",
    "cash_and_equivalents",
    "borrowings_and_finance_leases",
})


def _repo_root(repo_root: Path | None = None) -> Path:
    return Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot_identity(rows_sha256: str, facts_sha256: str) -> str:
    if not SHA256_RE.fullmatch(str(rows_sha256 or "")) or not SHA256_RE.fullmatch(str(facts_sha256 or "")):
        raise ValueError("V_OWNER_SNAPSHOT_HASH_FORMAT_INVALID")
    return f"{SNAPSHOT_IDENTITY_PREFIX}:{rows_sha256}:{facts_sha256}"


def resolve_limits(policy_or_pin: Mapping[str, Any] | None = None) -> dict[str, int]:
    limits = dict(DEFAULT_RESOURCE_LIMITS)
    raw = (policy_or_pin or {}).get("resource_limits")
    if raw is None:
        return limits
    if not isinstance(raw, Mapping):
        raise ValueError("V_OWNER_RESOURCE_LIMITS_INVALID")
    for key in DEFAULT_RESOURCE_LIMITS:
        if key not in raw:
            continue
        value = raw[key]
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(f"V_OWNER_RESOURCE_LIMIT_INVALID:{key}")
        limits[key] = value
    return limits


def load_policy(repo_root: Path | None = None) -> dict[str, Any]:
    root = _repo_root(repo_root)
    policy_path = root / POLICY_RELATIVE_PATH
    policy = json.loads(policy_path.read_bytes())
    if not isinstance(policy, dict):
        raise ValueError("V_OWNER_POLICY_INVALID")
    if (
        policy.get("source_class") != SOURCE_CLASS
        or policy.get("rights_grant_id") != OWNER_GRANT
        or policy.get("knowledge_clock") != KNOWLEDGE_CLOCK
        or policy.get("extractor_version") != EXTRACTOR_VERSION
    ):
        raise ValueError("V_OWNER_POLICY_CONTRACT_MISMATCH")
    if policy.get("store_relative_root") not in (None, STORE_RELATIVE_ROOT):
        raise ValueError("V_OWNER_POLICY_STORE_ROOT_INVALID")
    if policy.get("active_pointer_filename") not in (None, ACTIVE_POINTER_FILENAME):
        raise ValueError("V_OWNER_POLICY_POINTER_FILENAME_INVALID")
    if policy.get("active_pointer_schema") not in (None, ACTIVE_POINTER_SCHEMA):
        raise ValueError("V_OWNER_POLICY_POINTER_SCHEMA_INVALID")
    resolve_limits(policy)
    return policy


def verify_owner_rights(
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    root = _repo_root(repo_root)
    if rights is None:
        rights = json.loads((root / RIGHTS_RELATIVE_PATH).read_bytes())
    if not isinstance(rights, Mapping) or rights.get("schema") != "provider_research_valuation_rights/v1":
        raise ValueError("V_OWNER_RIGHTS_UNAUTHORIZED")
    for grant in rights.get("grants") or ():
        if not isinstance(grant, Mapping) or grant.get("grant_id") != OWNER_GRANT:
            continue
        surfaces = grant.get("surfaces") or {}
        if (
            grant.get("status") == "REVIEWED_ALLOWED"
            and grant.get("derived_research") is True
            and surfaces.get("LOCAL") == "ALLOWED"
            and surfaces.get("PUBLIC_DASHBOARD") == "DENY"
        ):
            return dict(grant)
    raise ValueError("V_OWNER_RIGHTS_UNAUTHORIZED")


def store_root(retained_root: Path, policy: Mapping[str, Any] | None = None) -> Path:
    relative = str((policy or {}).get("store_relative_root") or STORE_RELATIVE_ROOT)
    if relative != STORE_RELATIVE_ROOT:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    base = Path(retained_root).resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base):
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    return target


def active_pointer_path(retained_root: Path, policy: Mapping[str, Any] | None = None) -> Path:
    filename = str((policy or {}).get("active_pointer_filename") or ACTIVE_POINTER_FILENAME)
    if filename != ACTIVE_POINTER_FILENAME:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    return store_root(retained_root, policy) / filename


def snapshot_folder(retained_root: Path, rows_sha256: str, policy: Mapping[str, Any] | None = None) -> Path:
    if not SHA256_RE.fullmatch(str(rows_sha256 or "")):
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    base = store_root(retained_root, policy)
    target = (base / rows_sha256).resolve()
    if target.parent != base:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    return target


def _safe_stat_size(path: Path, *, label: str, max_bytes: int) -> int:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"V_OWNER_SNAPSHOT_FILE_MISSING:{label}")
    size = path.stat().st_size
    if size > max_bytes:
        raise ValueError(f"V_OWNER_SNAPSHOT_OVERSIZED:{label}")
    return size


def _check_manifest_against_pin(manifest: Mapping[str, Any], pin: Mapping[str, Any]) -> None:
    if (
        pin.get("enabled") is not True
        or pin.get("source_class") != SOURCE_CLASS
        or pin.get("rights_grant_id") != OWNER_GRANT
        or pin.get("knowledge_clock") != KNOWLEDGE_CLOCK
        or pin.get("extractor_version") != EXTRACTOR_VERSION
        or manifest.get("normalized_long_contract") != NORMALIZED_LONG_CONTRACT
        or manifest.get("tier") != TIER
        or any(
            manifest.get(key) != pin.get(key)
            for key in ("rows_sha256", "facts_sha256", "extractor_version", "source_class", "knowledge_clock")
        )
    ):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")


def verify_snapshot_dir(
    folder: Path,
    pin: Mapping[str, Any],
    *,
    limits: Mapping[str, int] | None = None,
    require_zero_conflicts: bool = False,
    require_usable_facts: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Verify bytes, hashes, schema, operands, and resource bounds for a snapshot directory."""
    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    bounds = resolve_limits(pin) if limits is None else resolve_limits({"resource_limits": dict(limits)})

    manifest_path = folder / "manifest.json"
    facts_path = folder / "research_facts.jsonl"
    obs_path = folder / "observations.jsonl"
    _safe_stat_size(manifest_path, label="manifest.json", max_bytes=bounds["max_manifest_bytes"])
    _safe_stat_size(facts_path, label="research_facts.jsonl", max_bytes=bounds["max_facts_bytes"])
    _safe_stat_size(obs_path, label="observations.jsonl", max_bytes=bounds["max_observations_bytes"])

    manifest = json.loads(manifest_path.read_bytes())
    if not isinstance(manifest, Mapping):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    _check_manifest_against_pin(manifest, pin)

    raw_facts = facts_path.read_bytes()
    if _sha256_bytes(raw_facts) != pin["facts_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:research_facts.jsonl")
    fact_lines = raw_facts.splitlines()
    if len(fact_lines) > bounds["max_fact_count"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:fact_count")
    facts = [json.loads(line) for line in fact_lines]
    if manifest.get("fact_count") is not None and manifest.get("fact_count") != len(facts):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")

    tickers = {str(fact["ticker"]) for fact in facts if fact.get("ticker")}
    if len(tickers) > bounds["max_ticker_count"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:ticker_count")
    usable = [fact for fact in facts if fact.get("status") == "RESEARCH_USABLE"]
    if len(usable) > bounds["max_usable_facts"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:usable_fact_count")

    conflict_count = manifest.get("conflict_count", 0)
    if not isinstance(conflict_count, int) or isinstance(conflict_count, bool) or conflict_count < 0:
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    if require_zero_conflicts and conflict_count != 0:
        raise ValueError("V_OWNER_SNAPSHOT_CONFLICTS_PRESENT")
    conflicts_path = folder / "conflicts.jsonl"
    if conflicts_path.exists():
        _safe_stat_size(conflicts_path, label="conflicts.jsonl", max_bytes=bounds["max_facts_bytes"])
        conflicts_raw = conflicts_path.read_bytes()
        if manifest.get("conflicts_sha256") and _sha256_bytes(conflicts_raw) != manifest["conflicts_sha256"]:
            raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:conflicts.jsonl")
        if require_zero_conflicts and conflicts_raw.strip():
            raise ValueError("V_OWNER_SNAPSHOT_CONFLICTS_PRESENT")

    needed = {oid for fact in facts for oid in fact.get("operands", ())}
    observations: list[dict[str, Any]] = []
    digest = hashlib.sha256()
    obs_count = 0
    with obs_path.open("rb") as stream:
        for line in stream:
            obs_count += 1
            if obs_count > bounds["max_observation_count"]:
                raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:observation_count")
            digest.update(line)
            row = json.loads(line)
            if row["observation_id"] in needed:
                observations.append(row)
    if digest.hexdigest() != pin["rows_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:observations.jsonl")
    if manifest.get("observation_count") is not None and manifest.get("observation_count") != obs_count:
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    if {row["observation_id"] for row in observations} != needed:
        raise ValueError("V_OWNER_SNAPSHOT_OPERANDS_MISSING")

    if require_usable_facts:
        if not usable:
            raise ValueError("V_OWNER_SNAPSHOT_INCOMPLETE_NO_USABLE_FACTS")
        by_id = {row["observation_id"]: row for row in observations}
        valid_loadable = 0
        for fact in usable:
            if fact.get("metric") not in _USABLE_METRIC_KEYS or not fact.get("operands"):
                continue
            unit = _structured_unit(fact.get("unit", ""))
            scope = _SCOPE_TOKENS.get(fact.get("consolidation", ""))
            if not unit or unit[2] != "VND" or not scope:
                continue
            try:
                for oid in fact["operands"]:
                    datetime.strptime(by_id[oid]["vendor_disclosure_date"], "%d-%m-%Y")
            except (KeyError, TypeError, ValueError):
                continue
            valid_loadable += 1
        if valid_loadable == 0:
            raise ValueError("V_OWNER_SNAPSHOT_INCOMPLETE_NO_USABLE_FACTS")

    summary = {
        "snapshot_identity": snapshot_identity(pin["rows_sha256"], pin["facts_sha256"]),
        "rows_sha256": pin["rows_sha256"],
        "facts_sha256": pin["facts_sha256"],
        "snapshot_sha256": manifest.get("snapshot_sha256"),
        "snapshot_kind": manifest.get("snapshot_kind"),
        "observation_count": obs_count,
        "fact_count": len(facts),
        "usable_fact_count": len(usable),
        "conflict_count": conflict_count,
        "ticker_count": len(tickers),
    }
    return observations, facts, summary


def verify_snapshot_metadata(
    folder: Path,
    pin: Mapping[str, Any],
    *,
    limits: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Fast cryptographic verification for metadata-only consumers without decoding all rows."""
    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    bounds = resolve_limits(pin) if limits is None else resolve_limits({"resource_limits": dict(limits)})

    manifest_path = folder / "manifest.json"
    facts_path = folder / "research_facts.jsonl"
    obs_path = folder / "observations.jsonl"
    _safe_stat_size(manifest_path, label="manifest.json", max_bytes=bounds["max_manifest_bytes"])
    _safe_stat_size(facts_path, label="research_facts.jsonl", max_bytes=bounds["max_facts_bytes"])
    _safe_stat_size(obs_path, label="observations.jsonl", max_bytes=bounds["max_observations_bytes"])

    manifest = json.loads(manifest_path.read_bytes())
    if not isinstance(manifest, Mapping):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    _check_manifest_against_pin(manifest, pin)

    raw_facts = facts_path.read_bytes()
    if _sha256_bytes(raw_facts) != pin["facts_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:research_facts.jsonl")
    fact_lines = raw_facts.splitlines()
    if len(fact_lines) > bounds["max_fact_count"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:fact_count")
    facts = [json.loads(line) for line in fact_lines]
    if manifest.get("fact_count") is not None and manifest.get("fact_count") != len(facts):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    tickers = {str(fact["ticker"]) for fact in facts if fact.get("ticker")}
    if len(tickers) > bounds["max_ticker_count"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:ticker_count")
    usable_count = sum(1 for fact in facts if fact.get("status") == "RESEARCH_USABLE")
    if usable_count > bounds["max_usable_facts"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:usable_fact_count")

    obs_count = manifest.get("observation_count")
    if obs_count is not None and (
        not isinstance(obs_count, int) or isinstance(obs_count, bool) or obs_count > bounds["max_observation_count"]
    ):
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:observation_count")
    if _sha256_file(obs_path) != pin["rows_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:observations.jsonl")

    return {
        "snapshot_identity": snapshot_identity(pin["rows_sha256"], pin["facts_sha256"]),
        "rows_sha256": pin["rows_sha256"],
        "facts_sha256": pin["facts_sha256"],
        "snapshot_sha256": manifest.get("snapshot_sha256"),
        "snapshot_kind": manifest.get("snapshot_kind"),
        "observation_count": obs_count,
        "fact_count": len(facts),
        "usable_fact_count": usable_count,
        "conflict_count": manifest.get("conflict_count", 0),
        "ticker_count": len(tickers),
    }


def _validate_pointer_payload(
    pointer: Any,
    policy: Mapping[str, Any],
    retained_root: Path,
) -> dict[str, Any]:
    if not isinstance(pointer, Mapping):
        raise ValueError("V_OWNER_ACTIVE_POINTER_INVALID")
    if (
        pointer.get("schema") != ACTIVE_POINTER_SCHEMA
        or pointer.get("enabled") is not True
        or pointer.get("source_class") != SOURCE_CLASS
        or pointer.get("rights_grant_id") != OWNER_GRANT
        or pointer.get("knowledge_clock") != KNOWLEDGE_CLOCK
        or pointer.get("extractor_version") != EXTRACTOR_VERSION
    ):
        raise ValueError("V_OWNER_ACTIVE_POINTER_CONTRACT_MISMATCH")
    rows_sha = str(pointer.get("rows_sha256") or "")
    facts_sha = str(pointer.get("facts_sha256") or "")
    expected_rel = f"{STORE_RELATIVE_ROOT}/{rows_sha}"
    if pointer.get("relative_path") != expected_rel:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    expected_id = snapshot_identity(rows_sha, facts_sha)
    if pointer.get("snapshot_identity") != expected_id:
        raise ValueError("V_OWNER_ACTIVE_POINTER_CONTRACT_MISMATCH")
    folder = snapshot_folder(retained_root, rows_sha, policy)
    return {
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "snapshot_identity": expected_id,
        "snapshot_sha256": pointer.get("snapshot_sha256"),
        "extractor_version": policy["extractor_version"],
        "source_class": policy["source_class"],
        "knowledge_clock": policy["knowledge_clock"],
        "rights_grant_id": policy["rights_grant_id"],
        "enabled": True,
        "relative_path": expected_rel,
        "resource_limits": resolve_limits(policy),
        "selection_source": "ACTIVE_SNAPSHOT_POINTER",
        "activated_at": pointer.get("activated_at"),
        "previous_snapshot": pointer.get("previous_snapshot"),
        "folder": folder,
    }


def resolve_active_snapshot(
    *,
    retained_root: Path | None = None,
    repo_root: Path | None = None,
    snapshot_dir: Path | None = None,
    pin: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Resolve the active V-OWNER snapshot descriptor without silent stale fallback.

    Order:
    1. Explicit ``pin`` (tests / explicit replay callers).
    2. Mutable ``ACTIVE_SNAPSHOT.json`` in ``<retained_root>/operations-review/vietstock-owner-research-v1/``;
       when present, it governs exclusively (corrupt/symlinked pointer fails closed).
    3. Tracked seed pin in ``config/vietstock_owner_research_snapshot.json`` when
       ``ACTIVE_SNAPSHOT.json`` does not exist (Day-0 backward compatibility).
    """
    root = _repo_root(repo_root)
    policy = load_policy(root)
    limits = resolve_limits(policy)
    if pin is not None:
        if pin.get("enabled") is not True:
            raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
        rows_sha = str(pin.get("rows_sha256") or "")
        facts_sha = str(pin.get("facts_sha256") or "")
        expected_rel = f"{STORE_RELATIVE_ROOT}/{rows_sha}"
        if not SHA256_RE.fullmatch(rows_sha) or not SHA256_RE.fullmatch(facts_sha):
            raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
        if pin.get("relative_path") != expected_rel:
            raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
        ret = Path(retained_root or os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT") or root)
        folder = Path(snapshot_dir) if snapshot_dir is not None else snapshot_folder(ret, rows_sha, policy)
        if snapshot_dir is None and not folder.resolve().is_relative_to(ret.resolve()):
            raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
        return {
            **dict(pin),
            "snapshot_identity": snapshot_identity(rows_sha, facts_sha),
            "resource_limits": resolve_limits(pin) if "resource_limits" in pin else limits,
            "selection_source": "EXPLICIT_PIN",
            "folder": folder,
        }

    ret = Path(retained_root or os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT") or root)
    pointer_file = active_pointer_path(ret, policy)
    if pointer_file.is_symlink():
        raise ValueError("V_OWNER_ACTIVE_POINTER_SYMLINK_FORBIDDEN")
    if pointer_file.exists():
        if not pointer_file.is_file() or pointer_file.stat().st_size > limits["max_manifest_bytes"]:
            raise ValueError("V_OWNER_ACTIVE_POINTER_INVALID")
        pointer = json.loads(pointer_file.read_bytes())
        resolved = _validate_pointer_payload(pointer, policy, ret)
        if snapshot_dir is not None:
            resolved["folder"] = Path(snapshot_dir)
        return resolved

    if policy.get("enabled") is not True:
        return None
    rows_sha = str(policy.get("rows_sha256") or "")
    facts_sha = str(policy.get("facts_sha256") or "")
    expected_rel = f"{STORE_RELATIVE_ROOT}/{rows_sha}"
    if policy.get("relative_path") != expected_rel:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    folder = Path(snapshot_dir) if snapshot_dir is not None else snapshot_folder(ret, rows_sha, policy)
    if snapshot_dir is None and not folder.resolve().is_relative_to(ret.resolve()):
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    return {
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "snapshot_identity": snapshot_identity(rows_sha, facts_sha),
        "extractor_version": policy["extractor_version"],
        "source_class": policy["source_class"],
        "knowledge_clock": policy["knowledge_clock"],
        "rights_grant_id": policy["rights_grant_id"],
        "enabled": True,
        "relative_path": expected_rel,
        "resource_limits": limits,
        "selection_source": "TRACKED_POLICY_FALLBACK",
        "folder": folder,
    }


def public_snapshot_summary(
    resolved: Mapping[str, Any],
    verified: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "snapshot_identity": resolved["snapshot_identity"],
        "rows_sha256": resolved["rows_sha256"],
        "facts_sha256": resolved["facts_sha256"],
        "snapshot_sha256": (verified or {}).get("snapshot_sha256") or resolved.get("snapshot_sha256"),
        "extractor_version": resolved["extractor_version"],
        "source_class": resolved["source_class"],
        "knowledge_clock": resolved["knowledge_clock"],
        "rights_grant_id": resolved["rights_grant_id"],
        "selection_source": resolved.get("selection_source", "UNKNOWN"),
        "relative_path": resolved["relative_path"],
    }
    if verified:
        for key in ("observation_count", "fact_count", "usable_fact_count", "ticker_count"):
            if key in verified and verified[key] is not None:
                summary[key] = verified[key]
    return summary


def collect_xlsx_inputs(
    inputs: Sequence[Path],
    *,
    require_manifest: bool = False,
) -> tuple[list[Path], Path | None]:
    paths: set[Path] = set()
    manifests: set[Path] = set()
    for raw_path in inputs:
        path = Path(raw_path)
        if path.is_symlink():
            raise ValueError(f"V_OWNER_INPUT_SYMLINK_FORBIDDEN:{path}")
        if path.is_dir():
            for child in sorted(path.iterdir()):
                if child.is_symlink():
                    raise ValueError(f"V_OWNER_INPUT_SYMLINK_FORBIDDEN:{child}")
                if child.is_file() and child.suffix.lower() == ".xlsx":
                    paths.add(child.resolve())
            manifest = path / "MANIFEST.jsonl"
            if manifest.exists():
                if manifest.is_symlink() or not manifest.is_file():
                    raise ValueError(f"V_OWNER_MANIFEST_INVALID:{manifest}")
                manifests.add(manifest.resolve())
        elif path.is_file():
            if path.suffix.lower() != ".xlsx":
                raise ValueError(f"V_OWNER_INPUT_NOT_XLSX:{path.name}")
            paths.add(path.resolve())
        else:
            raise ValueError(f"V_OWNER_INPUT_MISSING:{path}")

    if not paths:
        raise ValueError("NO_XLSX_INPUTS")
    if len(manifests) > 1:
        raise ValueError("V_OWNER_MULTIPLE_MANIFESTS")
    landing_manifest = next(iter(manifests), None)
    if require_manifest and landing_manifest is None:
        raise ValueError("V_OWNER_MANIFEST_REQUIRED")
    return sorted(paths), landing_manifest


def validate_xlsx_inputs(
    paths: Sequence[Path],
    *,
    limits: Mapping[str, int],
    landing_manifest: Path | None = None,
) -> list[Path]:
    ordered = sorted({Path(p).resolve() for p in paths})
    if not ordered:
        raise ValueError("NO_XLSX_INPUTS")
    if len(ordered) > limits["max_xlsx_files"]:
        raise ValueError("V_OWNER_INPUT_OVERSIZED:xlsx_file_count")

    total_bytes = 0
    hashes: dict[Path, str] = {}
    for path in ordered:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"V_OWNER_INPUT_MISSING:{path}")
        if path.suffix.lower() != ".xlsx":
            raise ValueError(f"V_OWNER_INPUT_NOT_XLSX:{path.name}")
        size = path.stat().st_size
        if size <= 0:
            raise ValueError(f"V_OWNER_INPUT_EMPTY:{path.name}")
        if size > limits["max_xlsx_file_bytes"]:
            raise ValueError(f"V_OWNER_INPUT_OVERSIZED:file_bytes:{path.name}")
        total_bytes += size
        if total_bytes > limits["max_total_xlsx_bytes"]:
            raise ValueError("V_OWNER_INPUT_OVERSIZED:total_xlsx_bytes")
        try:
            with zipfile.ZipFile(path, "r") as archive:
                infos = archive.infolist()
                uncompressed = sum(max(0, int(info.file_size)) for info in infos)
                if uncompressed > limits["max_xlsx_uncompressed_bytes"]:
                    raise ValueError(f"V_OWNER_INPUT_OVERSIZED:uncompressed_bytes:{path.name}")
                names = {info.filename for info in infos}
                if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
                    raise ValueError(f"V_OWNER_INPUT_MALFORMED_XLSX:{path.name}")
        except zipfile.BadZipFile as exc:
            raise ValueError(f"V_OWNER_INPUT_MALFORMED_XLSX:{path.name}") from exc
        hashes[path] = _sha256_file(path)

    if landing_manifest is not None:
        manifest_path = Path(landing_manifest).resolve()
        if manifest_path.stat().st_size > limits["max_manifest_bytes"]:
            raise ValueError("V_OWNER_INPUT_OVERSIZED:MANIFEST.jsonl")
        manifest_dir = manifest_path.parent
        lines = [line for line in manifest_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines or len(lines) > limits["max_xlsx_files"]:
            raise ValueError("V_OWNER_MANIFEST_INVALID")
        manifest_hashes: dict[Path, str] = {}
        for line in lines:
            entry = json.loads(line)
            if not isinstance(entry, Mapping):
                raise ValueError("V_OWNER_MANIFEST_INVALID")
            if entry.get("source_class") != SOURCE_CLASS:
                raise ValueError("V_OWNER_MANIFEST_UNAUTHORIZED")
            if OWNER_GRANT not in str(entry.get("rights") or ""):
                raise ValueError("V_OWNER_MANIFEST_UNAUTHORIZED")
            rel = str(entry.get("file") or "")
            expected_sha = str(entry.get("sha256") or "").lower()
            if not rel or not SHA256_RE.fullmatch(expected_sha):
                raise ValueError("V_OWNER_MANIFEST_INVALID")
            target = (manifest_dir / rel).resolve()
            if not target.is_relative_to(manifest_dir):
                raise ValueError("V_OWNER_MANIFEST_PATH_INVALID")
            if target in manifest_hashes and manifest_hashes[target] != expected_sha:
                raise ValueError("V_OWNER_MANIFEST_CONFLICT")
            manifest_hashes[target] = expected_sha
        if set(manifest_hashes) != set(ordered):
            raise ValueError("V_OWNER_MANIFEST_INCOMPLETE")
        for target, expected_sha in manifest_hashes.items():
            if hashes.get(target) != expected_sha:
                raise ValueError(f"V_OWNER_MANIFEST_HASH_MISMATCH:{target.name}")

    return ordered


def _pin_from_manifest(manifest: Mapping[str, Any], policy: Mapping[str, Any]) -> dict[str, Any]:
    rows_sha = str(manifest.get("rows_sha256") or "")
    facts_sha = str(manifest.get("facts_sha256") or "")
    if not SHA256_RE.fullmatch(rows_sha) or not SHA256_RE.fullmatch(facts_sha):
        raise ValueError("V_OWNER_SNAPSHOT_CONTRACT_MISMATCH")
    return {
        "snapshot_identity": snapshot_identity(rows_sha, facts_sha),
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "extractor_version": policy["extractor_version"],
        "source_class": policy["source_class"],
        "knowledge_clock": policy["knowledge_clock"],
        "rights_grant_id": policy["rights_grant_id"],
        "relative_path": f"{STORE_RELATIVE_ROOT}/{rows_sha}",
        "enabled": True,
        "resource_limits": resolve_limits(policy),
    }


def retain_snapshot(
    normalized_dir: Path,
    retained_root: Path,
    *,
    policy: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and immutably retain a normalized V-OWNER snapshot under ``retained_root``."""
    root = _repo_root(repo_root)
    policy = dict(policy) if policy is not None else load_policy(root)
    verify_owner_rights(root, rights=rights)
    normalized_dir = Path(normalized_dir)
    manifest_file = normalized_dir / "manifest.json"
    _safe_stat_size(manifest_file, label="manifest.json", max_bytes=resolve_limits(policy)["max_manifest_bytes"])
    manifest = json.loads(manifest_file.read_bytes())
    pin = _pin_from_manifest(manifest, policy)
    _, _, summary = verify_snapshot_dir(
        normalized_dir,
        pin,
        limits=resolve_limits(policy),
        require_zero_conflicts=True,
        require_usable_facts=True,
    )

    target = snapshot_folder(retained_root, pin["rows_sha256"], policy)
    names = ["manifest.json", "observations.jsonl", "research_facts.jsonl"]
    if (normalized_dir / "conflicts.jsonl").exists():
        names.append("conflicts.jsonl")
    payloads = {name: (normalized_dir / name).read_bytes() for name in names}
    for name, raw in payloads.items():
        dest = target / name
        if dest.exists() and dest.read_bytes() != raw:
            raise ValueError("IMMUTABLE_OUTPUT_CONFLICT:" + name)
    target.mkdir(parents=True, exist_ok=True)
    for name, raw in payloads.items():
        try:
            retain_immutable_bytes(target / name, raw)
        except Exception as exc:
            if "IMMUTABLE_BYTES_CONFLICT" in str(exc):
                raise ValueError("IMMUTABLE_OUTPUT_CONFLICT:" + name) from exc
            raise
    verify_snapshot_dir(target, pin, limits=resolve_limits(policy), require_zero_conflicts=True, require_usable_facts=True)
    return {
        "target": target,
        "pin": pin,
        "summary": summary,
    }


def _current_previous_record(
    retained_root: Path,
    policy: Mapping[str, Any],
) -> dict[str, Any] | None:
    pointer_file = active_pointer_path(retained_root, policy)
    limits = resolve_limits(policy)
    if pointer_file.is_symlink():
        raise ValueError("V_OWNER_ACTIVE_POINTER_SYMLINK_FORBIDDEN")
    if pointer_file.exists():
        pointer = json.loads(pointer_file.read_bytes())
        resolved = _validate_pointer_payload(pointer, policy, retained_root)
        return {
            "snapshot_identity": resolved["snapshot_identity"],
            "rows_sha256": resolved["rows_sha256"],
            "facts_sha256": resolved["facts_sha256"],
            "snapshot_sha256": resolved.get("snapshot_sha256"),
            "relative_path": resolved["relative_path"],
            "activated_at": resolved.get("activated_at"),
            "selection_source": "ACTIVE_SNAPSHOT_POINTER",
        }
    seed_rows = str(policy.get("rows_sha256") or "")
    if SHA256_RE.fullmatch(seed_rows):
        seed_dir = snapshot_folder(retained_root, seed_rows, policy)
        if seed_dir.is_dir():
            meta = verify_snapshot_metadata(seed_dir, policy, limits=limits)
            return {
                "snapshot_identity": meta["snapshot_identity"],
                "rows_sha256": policy["rows_sha256"],
                "facts_sha256": policy["facts_sha256"],
                "snapshot_sha256": meta.get("snapshot_sha256"),
                "relative_path": f"{STORE_RELATIVE_ROOT}/{seed_rows}",
                "activated_at": None,
                "selection_source": "TRACKED_POLICY_FALLBACK",
            }
    return None


def _active_ticker_coverage(
    retained_root: Path,
    policy: Mapping[str, Any],
    repo_root: Path,
) -> tuple[set[str], set[str]] | None:
    """Return `(all_tickers, usable_tickers)` for the active snapshot, or `None` when none exists on disk."""
    resolved = resolve_active_snapshot(retained_root=retained_root, repo_root=repo_root)
    if resolved is None:
        return None
    folder = Path(resolved["folder"])
    if not folder.exists() and resolved.get("selection_source") == "TRACKED_POLICY_FALLBACK":
        return None
    bounds = resolve_limits(policy)
    facts_path = folder / "research_facts.jsonl"
    _safe_stat_size(facts_path, label="research_facts.jsonl", max_bytes=bounds["max_facts_bytes"])
    raw_facts = facts_path.read_bytes()
    if _sha256_bytes(raw_facts) != resolved["facts_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:research_facts.jsonl")
    fact_lines = raw_facts.splitlines()
    if len(fact_lines) > bounds["max_fact_count"]:
        raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:fact_count")
    facts = [json.loads(line) for line in fact_lines]
    all_tickers = {str(fact["ticker"]) for fact in facts if fact.get("ticker")}
    usable_tickers = {
        str(fact["ticker"]) for fact in facts
        if fact.get("ticker") and fact.get("status") == "RESEARCH_USABLE"
    }
    return all_tickers, usable_tickers


def _check_coverage_preservation(
    retained_root: Path,
    policy: Mapping[str, Any],
    repo_root: Path,
    *,
    candidate_facts: Sequence[Mapping[str, Any]],
    allow_coverage_drop: bool,
) -> dict[str, Any]:
    """Block accidental ticker coverage loss from partial exports unless full replacement is requested."""
    candidate_tickers = {str(fact["ticker"]) for fact in candidate_facts if fact.get("ticker")}
    candidate_usable = {
        str(fact["ticker"]) for fact in candidate_facts
        if fact.get("ticker") and fact.get("status") == "RESEARCH_USABLE"
    }
    existing = _active_ticker_coverage(retained_root, policy, repo_root)
    if existing is None:
        existing_tickers: set[str] = set()
        existing_usable: set[str] = set()
    else:
        existing_tickers, existing_usable = existing

    dropped_tickers = sorted(existing_tickers - candidate_tickers)
    dropped_usable = sorted(existing_usable - candidate_usable)
    added_tickers = sorted(candidate_tickers - existing_tickers)
    if (dropped_tickers or dropped_usable) and not allow_coverage_drop:
        dropped = sorted(set(dropped_tickers) | set(dropped_usable))
        preview = ",".join(dropped[:10]) + ("..." if len(dropped) > 10 else "")
        raise ValueError(
            f"V_OWNER_COVERAGE_LOSS_BLOCKED:existing_usable={len(existing_usable)}:"
            f"candidate_usable={len(candidate_usable)}:dropped_count={len(dropped)}:"
            f"dropped={preview}:PASS_FULL_EXPORT_SET_OR_REPLACE_ALL"
        )
    return {
        "mode": "EXPLICIT_FULL_REPLACEMENT" if allow_coverage_drop else "COVERAGE_PRESERVING_FULL_SET",
        "existing_ticker_count": len(existing_tickers),
        "existing_usable_ticker_count": len(existing_usable),
        "candidate_ticker_count": len(candidate_tickers),
        "candidate_usable_ticker_count": len(candidate_usable),
        "added_tickers": added_tickers,
        "dropped_tickers": dropped_tickers,
        "dropped_usable_tickers": dropped_usable,
    }


def activate_snapshot(
    retained_root: Path,
    rows_sha256: str,
    *,
    policy: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
    activated_at: str | None = None,
    allow_coverage_drop: bool = False,
) -> dict[str, Any]:
    """Atomically switch ``ACTIVE_SNAPSHOT.json`` to an already-retained verified snapshot."""
    root = _repo_root(repo_root)
    policy = dict(policy) if policy is not None else load_policy(root)
    verify_owner_rights(root, rights=rights)
    limits = resolve_limits(policy)
    retained_root = Path(retained_root).resolve()

    target = snapshot_folder(retained_root, rows_sha256, policy)
    manifest_file = target / "manifest.json"
    _safe_stat_size(manifest_file, label="manifest.json", max_bytes=limits["max_manifest_bytes"])
    manifest = json.loads(manifest_file.read_bytes())
    pin = _pin_from_manifest(manifest, policy)
    _, facts, summary = verify_snapshot_dir(
        target,
        pin,
        limits=limits,
        require_zero_conflicts=True,
        require_usable_facts=True,
    )

    previous = _current_previous_record(retained_root, policy)
    pointer_file = active_pointer_path(retained_root, policy)
    if (
        pointer_file.exists()
        and previous is not None
        and previous["rows_sha256"] == pin["rows_sha256"]
        and previous["facts_sha256"] == pin["facts_sha256"]
    ):
        return {
            "status": "ALREADY_ACTIVE",
            "pointer_path": str(pointer_file),
            "active_snapshot": {
                **summary,
                "extractor_version": policy["extractor_version"],
                "source_class": policy["source_class"],
                "knowledge_clock": policy["knowledge_clock"],
                "rights_grant_id": policy["rights_grant_id"],
                "relative_path": pin["relative_path"],
                "selection_source": "ACTIVE_SNAPSHOT_POINTER",
            },
            "previous_snapshot": json.loads(pointer_file.read_bytes()).get("previous_snapshot"),
        }

    coverage_delta = _check_coverage_preservation(
        retained_root,
        policy,
        root,
        candidate_facts=facts,
        allow_coverage_drop=allow_coverage_drop,
    )

    stamp = activated_at or datetime.now(VN_TZ).isoformat(timespec="seconds")
    payload: dict[str, Any] = {
        "schema": ACTIVE_POINTER_SCHEMA,
        "enabled": True,
        "snapshot_identity": summary["snapshot_identity"],
        "rows_sha256": pin["rows_sha256"],
        "facts_sha256": pin["facts_sha256"],
        "snapshot_sha256": summary.get("snapshot_sha256"),
        "extractor_version": policy["extractor_version"],
        "source_class": policy["source_class"],
        "knowledge_clock": policy["knowledge_clock"],
        "rights_grant_id": policy["rights_grant_id"],
        "relative_path": pin["relative_path"],
        "observation_count": summary["observation_count"],
        "fact_count": summary["fact_count"],
        "usable_fact_count": summary["usable_fact_count"],
        "ticker_count": summary["ticker_count"],
        "activated_at": stamp,
        "previous_snapshot": previous,
    }

    def _validate_staged_pointer(staged_path: Path) -> None:
        staged = json.loads(staged_path.read_bytes())
        resolved = _validate_pointer_payload(staged, policy, retained_root)
        verify_snapshot_metadata(resolved["folder"], resolved, limits=limits)

    atomic_write_json(pointer_file, payload, validator=_validate_staged_pointer)
    return {
        "status": "ACTIVATED",
        "pointer_path": str(pointer_file),
        "refresh_mode": coverage_delta["mode"],
        "coverage_delta": coverage_delta,
        "active_snapshot": {
            **summary,
            "extractor_version": policy["extractor_version"],
            "source_class": policy["source_class"],
            "knowledge_clock": policy["knowledge_clock"],
            "rights_grant_id": policy["rights_grant_id"],
            "relative_path": pin["relative_path"],
            "activated_at": stamp,
            "selection_source": "ACTIVE_SNAPSHOT_POINTER",
        },
        "previous_snapshot": previous,
    }


def rollback_snapshot(
    retained_root: Path,
    *,
    policy: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
    activated_at: str | None = None,
) -> dict[str, Any]:
    """Atomically roll ``ACTIVE_SNAPSHOT.json`` back to ``previous_snapshot``."""
    root = _repo_root(repo_root)
    policy = dict(policy) if policy is not None else load_policy(root)
    verify_owner_rights(root, rights=rights)
    retained_root = Path(retained_root).resolve()
    pointer_file = active_pointer_path(retained_root, policy)
    if pointer_file.is_symlink():
        raise ValueError("V_OWNER_ACTIVE_POINTER_SYMLINK_FORBIDDEN")
    if not pointer_file.is_file():
        raise ValueError("V_OWNER_ROLLBACK_UNAVAILABLE:NO_ACTIVE_POINTER")
    pointer = json.loads(pointer_file.read_bytes())
    _validate_pointer_payload(pointer, policy, retained_root)
    previous = pointer.get("previous_snapshot")
    if not isinstance(previous, Mapping) or not SHA256_RE.fullmatch(str(previous.get("rows_sha256") or "")):
        raise ValueError("V_OWNER_ROLLBACK_UNAVAILABLE:NO_PREVIOUS_SNAPSHOT")
    result = activate_snapshot(
        retained_root,
        str(previous["rows_sha256"]),
        policy=policy,
        repo_root=root,
        rights=rights,
        activated_at=activated_at,
        allow_coverage_drop=True,
    )
    return {**result, "status": "ROLLED_BACK"}


def refresh_from_exports(
    inputs: Sequence[Path],
    retained_root: Path,
    *,
    staging_root: Path | None = None,
    repo_root: Path | None = None,
    policy: Mapping[str, Any] | None = None,
    rights: Mapping[str, Any] | None = None,
    require_manifest: bool = False,
    dry_run: bool = False,
    activated_at: str | None = None,
    allow_coverage_drop: bool = False,
) -> dict[str, Any]:
    """Import, validate, immutably retain, and atomically activate V-OWNER XLSX exports."""
    root = _repo_root(repo_root)
    policy = dict(policy) if policy is not None else load_policy(root)
    verify_owner_rights(root, rights=rights)
    limits = resolve_limits(policy)
    retained_root = Path(retained_root).resolve()

    paths, landing_manifest = collect_xlsx_inputs(inputs, require_manifest=require_manifest)
    validate_xlsx_inputs(paths, limits=limits, landing_manifest=landing_manifest)

    if staging_root is not None:
        staging_base = Path(staging_root).resolve()
        staging_base.mkdir(parents=True, exist_ok=True)
    else:
        staging_base = Path(tempfile.gettempdir())
    temp_dir = Path(tempfile.mkdtemp(prefix="vowner-refresh-", dir=staging_base))
    try:
        manifests = import_exports(paths, temp_dir)
        selected = next((m for m in manifests if m.get("snapshot_kind") == "SOURCE_SET"), manifests[-1])
        staged_snapshot = temp_dir / selected["snapshot_sha256"]
        pin = _pin_from_manifest(selected, policy)
        _, facts, summary = verify_snapshot_dir(
            staged_snapshot,
            pin,
            limits=limits,
            require_zero_conflicts=True,
            require_usable_facts=True,
        )
        coverage_delta = _check_coverage_preservation(
            retained_root,
            policy,
            root,
            candidate_facts=facts,
            allow_coverage_drop=allow_coverage_drop,
        )
        if dry_run:
            return {
                "status": "VALIDATED_DRY_RUN",
                "input_files": len(paths),
                "manifest_checked": landing_manifest is not None,
                "refresh_mode": coverage_delta["mode"],
                "coverage_delta": coverage_delta,
                "candidate_snapshot": {
                    **summary,
                    "extractor_version": policy["extractor_version"],
                    "source_class": policy["source_class"],
                    "knowledge_clock": policy["knowledge_clock"],
                    "rights_grant_id": policy["rights_grant_id"],
                    "relative_path": pin["relative_path"],
                },
            }
        retained = retain_snapshot(
            staged_snapshot,
            retained_root,
            policy=policy,
            repo_root=root,
            rights=rights,
        )
        activated = activate_snapshot(
            retained_root,
            retained["pin"]["rows_sha256"],
            policy=policy,
            repo_root=root,
            rights=rights,
            activated_at=activated_at,
            allow_coverage_drop=allow_coverage_drop,
        )
        return {
            **activated,
            "input_files": len(paths),
            "manifest_checked": landing_manifest is not None,
            "retained_dir": str(retained["target"]),
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def inspect_active_snapshot(
    retained_root: Path,
    *,
    repo_root: Path | None = None,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Read-only status check for the currently active V-OWNER snapshot."""
    root = _repo_root(repo_root)
    policy = dict(policy) if policy is not None else load_policy(root)
    retained_root = Path(retained_root).resolve()
    pointer_file = active_pointer_path(retained_root, policy)
    try:
        resolved = resolve_active_snapshot(retained_root=retained_root, repo_root=root)
        if resolved is None:
            return {
                "status": "DISABLED",
                "retained_root": str(retained_root),
                "pointer_path": str(pointer_file),
                "pointer_exists": pointer_file.exists(),
                "verified": False,
            }
        verified = verify_snapshot_metadata(resolved["folder"], resolved, limits=resolved.get("resource_limits"))
        return {
            "status": "ACTIVE",
            "verified": True,
            "retained_root": str(retained_root),
            "pointer_path": str(pointer_file),
            "pointer_exists": pointer_file.exists(),
            "active_snapshot": public_snapshot_summary(resolved, verified),
            "previous_snapshot": resolved.get("previous_snapshot"),
        }
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {
            "status": "INVALID",
            "verified": False,
            "retained_root": str(retained_root),
            "pointer_path": str(pointer_file),
            "pointer_exists": pointer_file.exists(),
            "reason": str(exc),
        }
