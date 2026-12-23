"""Materialize the Dashboard runtime input contract from retained canonical evidence.

This is deliberately a small producer-side projection.  It never acquires data and it
does not call any legacy indicator or scoring program.  A release is assembled in a
sibling staging directory, validated through ``release_session_contract``, then its
governed files are atomically promoted with the authority manifest last.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping

from stocklookup_core.acquisition.artifact_io import atomic_copy_file, atomic_write_file, atomic_write_json, validate_csv_file
from stocklookup_core.evidence.session_registry import load_registry
from stocklookup_core.evidence.field_identity import stable_id
import stocklookup_core.evidence.release_session_contract as release_session_contract
from stocklookup_core.decision import dashboard_home_summary
from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
import stocklookup_core.decision.investment_decision_workspace_projection as workspace_contract
from stocklookup_core.decision import screener_master_projection as screener_contract
from stocklookup_core.evidence import scheduled_venue_transfer as venue_transfer

CONTRACT_VERSION = "canonical_dashboard_runtime_release/v1"
REQUIRED_INPUTS = ("descriptive", "screening", "tactical", "triage", "official_universe")
COCKPIT_RELEASE_FILE = "data/current_decision_cockpit.json"
COCKPIT_SCHEMA_VERSION = "current_decision_cockpit_projection/v2"
COCKPIT_PROJECTION_PREFIX = "dashboard_decision_cockpit_projection:"
RELEASE_FILES = ("screen_snapshot.csv", "screen_snapshot_live.csv", "market_breadth.csv",
                 "analysis_latest.json", "data/investment_decision_workspace.json",
                 "data/screener_master_projection.json", "data/dashboard_home_summary.json",
                 COCKPIT_RELEASE_FILE, "bundle_manifest.json")
RELEASE_SESSION_FILES = ("screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json",
                         "screen_snapshot_live.csv")

# Preserve the established screener column surface.  Fields which the retained canonical
# contract does not support are emitted blank, never copied from an older runtime release.
SNAPSHOT_FIELDS = (
    "ticker", "date", "close", "chg_today_pct", "gtgd20_ty", "rel_vol", "rsi14", "macd_hist",
    "bb_pctb", "atr_pct", "above_sma50", "above_sma200", "golden_cross", "pct_from_52w_high",
    "near_52w_high", "pct_above_52w_low", "ret_1m", "ret_3m", "ret_6m", "ret_12m", "structure",
    "dist_swing_low_pct", "source_generated_at", "exchange", "industry", "foreign_room_pct", "pe",
    "pb", "roe", "free_float_est", "margin_status", "latest_price_date", "reference_market_date",
    "days_stale", "instrument_type", "listing_exchange", "listing_source", "listing_snapshot_hash",
    "live_universe_status", "live_universe_reason", "is_live", "rs_rating",
    "canonical_observation_status", "canonical_price_basis", "canonical_field_availability",
)


class CanonicalRuntimeReleaseError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CanonicalRuntimeReleaseError(f"RETAINED_SOURCE_UNREADABLE:{path}") from exc
    if not isinstance(value, dict):
        raise CanonicalRuntimeReleaseError(f"RETAINED_SOURCE_NOT_OBJECT:{path}")
    return value


_DISPLAY_EXCHANGE = {"HOSE": "HSX", "HNX": "HNX", "UPCOM": "UPCOM"}

# Display-only: the session's own retained exchange master lists the transferred security on
# its scheduled venue. Never routes a source, enters breadth or counts a security as confirmed.
_LISTING_SOURCE_GLOB = "operations-review/prospective-universe-evidence-v1/listing-sources/*.json"
_LISTING_SOURCE_KIND = "prospective_listing_source_observations"
_VIETNAM = timezone(timedelta(hours=7))


def scheduled_destination_listing(root: Path, session: str) -> frozenset[str] | None:
    """Tickers the session's own retained destination-venue master lists, for display only.

    Read only when a scheduled venue transfer is past its first destination session; ``None``
    when no listing source observed on ``session`` is retained (nothing confirms the venue).
    """
    destinations = {t.to_exchange for t in venue_transfer.active_transfers()
                    if t.state(session) == venue_transfer.POST_TRANSFER_EXPECTED}
    if not destinations:
        return None
    best: tuple[datetime, str, Mapping[str, Any]] | None = None
    for base in governed_evidence_roots(root):
        for path in sorted(Path(base).glob(_LISTING_SOURCE_GLOB)):
            try:
                # An observation made on ``session`` cannot be written before it: bounded to
                # the session's own artifacts, never a scan of retained history.
                if datetime.fromtimestamp(path.stat().st_mtime, _VIETNAM).date().isoformat() < session:
                    continue
                artifact = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            identity = str(artifact.get("artifact_identity") or "") if isinstance(artifact, Mapping) else ""
            if not identity.startswith(_LISTING_SOURCE_KIND + ":"):
                continue
            try:
                times = [datetime.fromisoformat(str(r["knowledge_available_at"]).replace("Z", "+00:00"))
                         for r in artifact.get("records") or []]
            except (KeyError, TypeError, ValueError):
                continue
            if not times or any(t.tzinfo is None for t in times) or {
                    t.astimezone(_VIETNAM).date().isoformat() for t in times} != {session}:
                continue
            if best is None or (max(times), identity) > (best[0], best[1]):
                best = (max(times), identity, artifact)
    if best is None:
        return None
    listed = set()
    for record in best[2].get("records") or []:
        projection = record.get("current_universe_projection") or {}
        if venue_transfer.normalize_exchange(projection.get("exchange_or_market")) in destinations:
            listed.add(str(projection.get("ticker") or "").strip().upper())
    return frozenset(listed - {""})


def _exchange(value: object, *, ticker: object = None, session: str | None = None) -> str:
    """Display venue for one session. HNX_LISTED is the HNX listed board, never DELISTED.

    With ``ticker``/``session`` the official venue-transfer schedule decides which venue the
    session belongs to; ``listing_exchange`` keeps the evidence value unchanged.
    """
    normalized = venue_transfer.normalize_exchange(value)
    if normalized and ticker is not None and session:
        normalized = venue_transfer.effective_exchange(ticker, session, normalized)
    return _DISPLAY_EXCHANGE.get(normalized or "", "DELISTED")


def _source_paths(root: Path, session: str) -> tuple[dict[str, tuple[Path, dict[str, Any]]], dict[str, Any]]:
    registry = load_registry(root)
    completed = (registry.get("completed_sessions") or {}).get(session)
    if not isinstance(completed, Mapping) or completed.get("status") != "COMPLETED_RETAINED_EVIDENCE":
        raise CanonicalRuntimeReleaseError(f"SESSION_NOT_COMPLETED_RETAINED_EVIDENCE:{session}")
    entries = (registry.get("sessions") or {}).get(session)
    if not isinstance(entries, Mapping):
        raise CanonicalRuntimeReleaseError(f"SESSION_REGISTRY_ENTRY_MISSING:{session}")
    result: dict[str, tuple[Path, dict[str, Any]]] = {}
    for name in REQUIRED_INPUTS:
        entry = entries.get(name)
        if not isinstance(entry, Mapping) or not isinstance(entry.get("path"), str):
            raise CanonicalRuntimeReleaseError(f"REQUIRED_CANONICAL_SOURCE_MISSING:{name}")
        path = root / str(entry["path"])
        source = _load(path)
        expected = entry.get("artifact_identity")
        if not expected or source.get("artifact_identity") != expected:
            raise CanonicalRuntimeReleaseError(f"CANONICAL_SOURCE_IDENTITY_MISMATCH:{name}")
        if name in ("descriptive", "screening", "tactical") and source.get("session") != session:
            raise CanonicalRuntimeReleaseError(f"CANONICAL_SOURCE_SESSION_MISMATCH:{name}")
        result[name] = (path, source)
    return result, registry


def _producer_run(
    root: Path, session: str, sources: Mapping[str, tuple[Path, dict[str, Any]]], *, run_identity: str | None = None,
) -> tuple[Path, dict[str, Any], Path, dict[str, Any]]:
    candidates: list[tuple[Path, dict[str, Any]]] = []
    seen: set[Path] = set()
    for base in governed_evidence_roots(root):
        for manifest_path in (base / "operations-review" / "daily-producer-runs-v1" / session).glob("*/run_manifest.json"):
            if manifest_path.resolve() in seen:
                continue
            seen.add(manifest_path.resolve())
            manifest = _load(manifest_path)
            if manifest.get("target_market_session") == session:
                candidates.append((manifest_path, manifest))
    if run_identity is not None:
        candidates = [(path, manifest) for path, manifest in candidates if manifest.get("run_identity") == run_identity]
    if len(candidates) != 1:
        suffix = f":run_identity={run_identity}" if run_identity is not None else ""
        raise CanonicalRuntimeReleaseError(f"DAILY_PRODUCER_RUN_AMBIGUOUS_OR_MISSING:{session}:count={len(candidates)}{suffix}")
    manifest_path, manifest = candidates[0]
    for name in ("descriptive", "screening", "tactical", "triage"):
        actual = ((manifest.get("upstream_artifact_identities") or {}).get(name) or {}).get("artifact_identity")
        expected = sources[name][1].get("artifact_identity")
        if actual != expected:
            raise CanonicalRuntimeReleaseError(f"DAILY_PRODUCER_LINEAGE_MISMATCH:{name}")
    bundle_path = manifest_path.parent / "ai_research_session_bundle.json"
    bundle = _load(bundle_path)
    if bundle.get("session") != session:
        raise CanonicalRuntimeReleaseError("DAILY_PRODUCER_BUNDLE_SESSION_MISMATCH")
    expected_hash = ((manifest.get("ai_delivery") or {}).get("ai_research_session_bundle.json") or {}).get("sha256")
    if expected_hash and expected_hash != _sha256(bundle_path):
        raise CanonicalRuntimeReleaseError("DAILY_PRODUCER_BUNDLE_HASH_MISMATCH")
    return manifest_path, manifest, bundle_path, bundle


def _p3_snapshot_paths(root: Path, session: str, descriptive_path: Path) -> list[Path]:
    descriptive_path = Path(descriptive_path)
    attempt_root = next((parent for parent in descriptive_path.parents if parent.name.startswith("post-close-attempt-")), None)
    scaleout = f"p3f9b-market-wide-exact-session-scaleout-{session.replace('-', '')}"
    search_root = attempt_root or next(
        (base / "operations-review" / scaleout for base in governed_evidence_roots(root)
         if (base / "operations-review" / scaleout).is_dir()),
        root / "operations-review" / scaleout,
    )
    if not search_root.is_dir():
        raise CanonicalRuntimeReleaseError("FROZEN_DESCRIPTIVE_ATTEMPT_ROOT_MISSING")
    return sorted(search_root.glob("**/p3f9b_mva_exact_session_snapshot.json"))


def _exact_session_observations_bounded(path: Path, session: str) -> dict[str, Any]:
    """Read one record at a time through the existing bounded JSON reader.

    Only exact-session observations survive the projection. JSON whitespace/order and
    UTF-8 BOM do not affect selection. The parser validates every record, duplicate
    keys and trailing input; ``candidate_count`` is the universe denominator, not a
    promise that all candidates have retained observations.
    """
    from stocklookup_core.evidence.artifact_stream import ObjectStream

    header: dict[str, Any] = {}
    records: dict[str, Any] = {}
    has_records = False
    try:
        with Path(path).open(encoding="utf-8-sig") as handle:
            parser = ObjectStream(handle, sorted_required=False)
            for key in parser.members():
                if key == "records":
                    has_records = True
                    for ticker in parser.members():
                        record = parser.value()
                        if not isinstance(record, dict):
                            raise ValueError("SNAPSHOT_RECORD_NOT_OBJECT")
                        observations = record.get("observations") or []
                        if not isinstance(observations, list):
                            raise ValueError("SNAPSHOT_OBSERVATIONS_NOT_LIST")
                        records[ticker] = {"observations": [
                            observation for observation in observations
                            if isinstance(observation, Mapping) and observation.get("session") == session
                        ]}
                        del record, observations
                else:
                    header[key] = parser.value()
            if parser.peek():
                raise ValueError("SNAPSHOT_TRAILING_JSON")
    except (OSError, ValueError) as exc:
        raise CanonicalRuntimeReleaseError(f"RETAINED_SOURCE_UNREADABLE:{path}") from exc
    if not has_records:
        raise CanonicalRuntimeReleaseError(f"EXACT_SESSION_SNAPSHOT_RECORDS_MISSING:{path}")
    if (header.get("resolved_completed_session") != session
            or header.get("retained_snapshot_session") != session):
        return {"header": header, "records": None}
    return {"header": header, "records": records}


def resolve_exact_session_observations(root: Path, session: str, descriptive_path: Path) -> dict[str, Any]:
    """Select exactly one session-bound snapshot and retain only session observations.

    All JSON layouts use the bounded parser; no full snapshot is loaded as a
    fallback. Missing/ambiguous snapshots and malformed JSON remain fail-closed.
    """
    matches = []
    for path in _p3_snapshot_paths(root, session, descriptive_path):
        reduced = _exact_session_observations_bounded(path, session)
        if reduced["records"] is not None:
            matches.append(reduced)
    if len(matches) != 1:
        raise CanonicalRuntimeReleaseError(f"EXACT_SESSION_SNAPSHOT_AMBIGUOUS_OR_MISSING:{session}:count={len(matches)}")
    return {"records": matches[0]["records"],
            "snapshot_identity": matches[0]["header"].get("snapshot_identity")}


def _p3_snapshot(root: Path, session: str, sources: Mapping[str, tuple[Path, dict[str, Any]]]) -> dict[str, Any]:
    """Resolve P3F9B under the frozen descriptive input's own live-acquisition attempt root when
    one exists; otherwise fall back to the exact session-derived retained scaleout directory that
    a reused-retained-evidence session (never a live attempt) still deterministically produces.
    Both roots are narrowed to one session-identity-verified file -- never a latest-mtime or
    cross-session glob.
    """
    candidates = []
    for path in _p3_snapshot_paths(root, session, sources["descriptive"][0]):
        source = _load(path)
        if source.get("resolved_completed_session") == session and source.get("retained_snapshot_session") == session:
            candidates.append(source)
    if len(candidates) != 1:
        raise CanonicalRuntimeReleaseError(f"EXACT_SESSION_SNAPSHOT_AMBIGUOUS_OR_MISSING:{session}:count={len(candidates)}")
    return candidates[0]


def _exact_session_snapshot(root: Path, session: str, sources: Mapping[str, tuple[Path, dict[str, Any]]]) -> dict[str, Any]:
    """Release snapshot projection, preserving one-file and session selection checks."""
    return resolve_exact_session_observations(root, session, sources["descriptive"][0])


def _verify_retained_tier_lineage(root: Path, session: str, run_manifest: Mapping[str, Any]) -> dict[str, Any] | None:
    """Cross-check an already-completed tier handoff when replaying a retained session.

    Future one-command runs materialize before tier construction, so absence is valid there;
    a present handoff is nevertheless governed evidence and must agree exactly.
    """
    relative = Path("operations-review") / "canonical-post-close-v1" / session / "session_handoff_bundle.json"
    path = next((base / relative for base in governed_evidence_roots(root) if (base / relative).is_file()), root / relative)
    if not path.is_file():
        return None
    handoff = _load(path)
    if handoff.get("session") != session or (handoff.get("market_session_proof") or {}).get("resolved_completed_session") != session:
        raise CanonicalRuntimeReleaseError("TIER_HANDOFF_SESSION_MISMATCH")
    # A normal Daily invocation deliberately creates a new immutable Producer run
    # for the same retained session.  The older tier handoff is therefore context,
    # not the runtime release's Producer-run authority.  It remains usable only
    # when every required upstream evidence identity agrees with the exact current
    # run; otherwise a historical handoff could silently mix source inputs.
    handoff_sources = handoff.get("upstream_evidence_identities") or {}
    run_sources = run_manifest.get("upstream_artifact_identities") or {}
    for name in ("descriptive", "screening", "tactical", "triage"):
        observed = (handoff_sources.get(name) or {}).get("artifact_identity")
        expected = (run_sources.get(name) or {}).get("artifact_identity")
        if not expected or observed != expected:
            raise CanonicalRuntimeReleaseError(f"TIER_HANDOFF_SOURCE_LINEAGE_MISMATCH:{name}")
    return {"sha256": _sha256(path), **_public_lineage_path_fields(root, path),
            "retained_daily_producer_run_identity": (handoff.get("daily_producer") or {}).get("run_identity"),
            "runtime_daily_producer_run_identity": run_manifest.get("run_identity"),
            "source_lineage_status": "PASS",
            "current_research_packet_identity": handoff.get("current_research_packet_identity"),
            "prospective_cohort_snapshot_identity": handoff.get("prospective_cohort_snapshot_identity")}


def _write_csv(path: Path, fields: tuple[str, ...], rows: list[dict[str, Any]]) -> None:
    # csv.writer provides deterministic quoting and Windows-safe newline control.
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    atomic_write_file(path, buffer.getvalue(), validator=lambda candidate: validate_csv_file(candidate, fields))


def _stage_workspace(root: Path, session: str, staging: Path, run_manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Bind only the selected Producer run's retained operation; never rebuild semantics."""
    operation = run_manifest.get("daily_session_operation") or {}
    directory, operation_identity = operation.get("directory"), operation.get("identity")
    if not isinstance(directory, str) or not directory or not operation_identity:
        raise CanonicalRuntimeReleaseError("WORKSPACE_OPERATION_LINEAGE_MISSING")
    operation_dir = root / directory
    operation_manifest_path = operation_dir / "run_manifest.json"
    operation_manifest = _load(operation_manifest_path)
    if operation_manifest.get("operation_identity") != operation_identity:
        raise CanonicalRuntimeReleaseError("WORKSPACE_OPERATION_IDENTITY_MISMATCH")
    if operation_manifest.get("market_session") != session:
        raise CanonicalRuntimeReleaseError("WORKSPACE_OPERATION_SESSION_MISMATCH")
    projections = run_manifest.get("current_product_projections") or {}
    declared = projections.get("workspace") or {}
    if projections.get("status") != "MATERIALIZED" or projections.get("session") != session:
        raise CanonicalRuntimeReleaseError("WORKSPACE_PRODUCER_MATERIALIZATION_UNAVAILABLE")
    source = operation_dir / "investment_decision_workspace_projection.json"
    if not source.is_file():
        raise CanonicalRuntimeReleaseError(f"WORKSPACE_EXACT_SESSION_PROJECTION_MISSING:{source}")
    # Validate the staged bytes, so the bytes checked are exactly those promoted.
    target = staging / "data/investment_decision_workspace.json"
    atomic_copy_file(source, target)
    payload = _load(target)
    if payload.get("schema_version") != workspace_contract.SCHEMA_VERSION:
        raise CanonicalRuntimeReleaseError("WORKSPACE_SCHEMA_VERSION_MISMATCH")
    if payload.get("contract_version") != workspace_contract.CONTRACT_VERSION:
        raise CanonicalRuntimeReleaseError("WORKSPACE_CONTRACT_VERSION_MISMATCH")
    if payload.get("as_of_session") != session or declared.get("as_of_session") != session:
        raise CanonicalRuntimeReleaseError("WORKSPACE_SESSION_MISMATCH")
    cards, coverage = payload.get("cards"), payload.get("coverage")
    if not isinstance(cards, dict) or not cards:
        raise CanonicalRuntimeReleaseError("WORKSPACE_EMPTY_CORPUS")
    if (not isinstance(coverage, dict) or type(coverage.get("ticker_denominator")) is not int
            or coverage["ticker_denominator"] != len(cards)
            or declared.get("ticker_denominator") != len(cards)
            or coverage.get("zero_silent_ticker_drops") is not True):
        raise CanonicalRuntimeReleaseError("WORKSPACE_DENOMINATOR_OR_SILENT_DROP_VIOLATION")
    try:
        identity = workspace_contract.content_identity(payload)
    except (TypeError, ValueError) as exc:
        raise CanonicalRuntimeReleaseError("WORKSPACE_CONTENT_IDENTITY_INVALID") from exc
    if (payload.get("artifact_identity") != identity["artifact_identity"]
            or payload.get("artifact_sha256") != identity["artifact_sha256"]
            or declared.get("artifact_identity") != identity["artifact_identity"]):
        raise CanonicalRuntimeReleaseError("WORKSPACE_CONTENT_IDENTITY_MISMATCH")
    return {**_public_lineage_path_fields(root, source),
            "sha256": _sha256(target), **identity,
            "session": session, "operation_identity": operation_identity,
            "operation_manifest_sha256": _sha256(operation_manifest_path),
            "producer_run_identity": run_manifest.get("run_identity"),
            "ticker_denominator": len(cards), "zero_silent_ticker_drops": True}


def _stage_screener_master_projection(
    root: Path, session: str, staging: Path, run_manifest: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind the selected Producer run's exact Screener product bytes to the runtime release.

    ``publish_dashboard.py`` validates this projection against the market session before it
    writes the Dashboard.  Keeping it in the same staged release as the Workspace projection
    prevents a previous runtime Screener artifact from being silently reused.
    """
    operation = run_manifest.get("daily_session_operation") or {}
    directory, operation_identity = operation.get("directory"), operation.get("identity")
    if not isinstance(directory, str) or not directory or not operation_identity:
        raise CanonicalRuntimeReleaseError("SCREENER_OPERATION_LINEAGE_MISSING")
    operation_dir = root / directory
    operation_manifest_path = operation_dir / "run_manifest.json"
    operation_manifest = _load(operation_manifest_path)
    if operation_manifest.get("operation_identity") != operation_identity:
        raise CanonicalRuntimeReleaseError("SCREENER_OPERATION_IDENTITY_MISMATCH")
    if operation_manifest.get("market_session") != session:
        raise CanonicalRuntimeReleaseError("SCREENER_OPERATION_SESSION_MISMATCH")
    projections = run_manifest.get("current_product_projections") or {}
    declared = projections.get("screener_master_projection") or {}
    if projections.get("status") != "MATERIALIZED" or projections.get("session") != session:
        raise CanonicalRuntimeReleaseError("SCREENER_PRODUCER_MATERIALIZATION_UNAVAILABLE")
    source = operation_dir / "screener_master_projection.json"
    if not source.is_file():
        raise CanonicalRuntimeReleaseError(f"SCREENER_EXACT_SESSION_PROJECTION_MISSING:{source}")
    target = staging / "data/screener_master_projection.json"
    atomic_copy_file(source, target)
    payload = _load(target)
    if payload.get("schema_version") != screener_contract.SCHEMA_VERSION:
        raise CanonicalRuntimeReleaseError("SCREENER_SCHEMA_VERSION_MISMATCH")
    if payload.get("contract_version") != screener_contract.CONTRACT_VERSION:
        raise CanonicalRuntimeReleaseError("SCREENER_CONTRACT_VERSION_MISMATCH")
    if payload.get("as_of_session") != session or declared.get("as_of_session") != session:
        raise CanonicalRuntimeReleaseError("SCREENER_SESSION_MISMATCH")
    cards, coverage = payload.get("cards"), payload.get("coverage")
    if not isinstance(cards, dict) or not cards:
        raise CanonicalRuntimeReleaseError("SCREENER_EMPTY_CORPUS")
    if (not isinstance(coverage, dict) or type(coverage.get("ticker_denominator")) is not int
            or coverage["ticker_denominator"] != len(cards)
            or (declared.get("denominator") or {}).get("ticker_count") != len(cards)
            or coverage.get("zero_silent_drops") is not True):
        raise CanonicalRuntimeReleaseError("SCREENER_DENOMINATOR_OR_SILENT_DROP_VIOLATION")
    try:
        identity = screener_contract.content_identity(payload)
    except (TypeError, ValueError) as exc:
        raise CanonicalRuntimeReleaseError("SCREENER_CONTENT_IDENTITY_INVALID") from exc
    if (payload.get("artifact_identity") != identity["artifact_identity"]
            or payload.get("artifact_sha256") != identity["artifact_sha256"]
            or declared.get("artifact_identity") != identity["artifact_identity"]):
        raise CanonicalRuntimeReleaseError("SCREENER_CONTENT_IDENTITY_MISMATCH")
    return {**_public_lineage_path_fields(root, source),
            "sha256": _sha256(target), **identity,
            "session": session, "operation_identity": operation_identity,
            "operation_manifest_sha256": _sha256(operation_manifest_path),
            "producer_run_identity": run_manifest.get("run_identity"),
            "ticker_denominator": len(cards), "zero_silent_ticker_drops": True}


def _stage_dashboard_home_summary(
    root: Path, session: str, staging: Path, run_manifest: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Bind the selected Producer run's exact Home-summary bytes to the runtime release.

    Mirrors ``_stage_screener_master_projection`` exactly (same operation-lineage,
    session, and content-identity checks): a stale/mismatched Home summary must never
    silently ride along in a release for a different session's Screener projection.

    Returns ``None`` (no lineage, nothing staged, home summary simply absent from this
    release) only for the one genuine backward-compatibility case: a retained Producer
    run manifest from BEFORE DASHBOARD_HOME_SUMMARY_AND_CACHE_BUSTING_V1 existed, whose
    ``current_product_projections`` never declares a ``dashboard_home_summary`` key at
    all. A manifest that DOES declare this axis (any status) is held to the same
    fail-closed bar as every other axis here -- a declared-but-broken summary is a real
    defect, never silently dropped.
    """
    operation = run_manifest.get("daily_session_operation") or {}
    directory, operation_identity = operation.get("directory"), operation.get("identity")
    if not isinstance(directory, str) or not directory or not operation_identity:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_OPERATION_LINEAGE_MISSING")
    operation_dir = root / directory
    operation_manifest_path = operation_dir / "run_manifest.json"
    operation_manifest = _load(operation_manifest_path)
    if operation_manifest.get("operation_identity") != operation_identity:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_OPERATION_IDENTITY_MISMATCH")
    if operation_manifest.get("market_session") != session:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_OPERATION_SESSION_MISMATCH")
    projections = run_manifest.get("current_product_projections") or {}
    if "dashboard_home_summary" not in projections:
        return None
    declared = projections.get("dashboard_home_summary") or {}
    if projections.get("status") != "MATERIALIZED" or projections.get("session") != session:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_PRODUCER_MATERIALIZATION_UNAVAILABLE")
    if declared.get("status") != "MATERIALIZED":
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_NOT_MATERIALIZED")
    source = operation_dir / "dashboard_home_summary.json"
    if not source.is_file():
        raise CanonicalRuntimeReleaseError(f"HOME_SUMMARY_EXACT_SESSION_ARTIFACT_MISSING:{source}")
    target = staging / "data/dashboard_home_summary.json"
    atomic_copy_file(source, target)
    payload = _load(target)
    if payload.get("schema_version") != dashboard_home_summary.SCHEMA_VERSION:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_SCHEMA_VERSION_MISMATCH")
    if payload.get("contract_version") != dashboard_home_summary.CONTRACT_VERSION:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_CONTRACT_VERSION_MISMATCH")
    if payload.get("as_of_session") != session or declared.get("as_of_session") != session:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_SESSION_MISMATCH")
    if not isinstance(payload.get("denominator"), int) or payload["denominator"] <= 0:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_EMPTY_DENOMINATOR")
    try:
        identity = dashboard_home_summary.content_identity(payload)
    except (TypeError, ValueError) as exc:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_CONTENT_IDENTITY_INVALID") from exc
    if (payload.get("artifact_identity") != identity["artifact_identity"]
            or payload.get("artifact_sha256") != identity["artifact_sha256"]
            or declared.get("artifact_identity") != identity["artifact_identity"]):
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_CONTENT_IDENTITY_MISMATCH")
    # The Home summary's own bound source (the Screener Master Projection it was derived
    # from, same run) must be the exact same artifact this release already staged above --
    # never a Home summary left over from a different Screener projection.
    screener_lineage_identity = (run_manifest.get("current_product_projections") or {}) \
        .get("screener_master_projection", {}).get("artifact_identity")
    if payload.get("source_artifact_identity") != screener_lineage_identity:
        raise CanonicalRuntimeReleaseError("HOME_SUMMARY_SOURCE_SCREENER_IDENTITY_MISMATCH")
    return {**_public_lineage_path_fields(root, source),
            "sha256": _sha256(target), **identity,
            "session": session, "operation_identity": operation_identity,
            "operation_manifest_sha256": _sha256(operation_manifest_path),
            "producer_run_identity": run_manifest.get("run_identity"),
            "denominator": payload["denominator"], "source_artifact_identity": payload.get("source_artifact_identity")}


def _stage_current_decision_cockpit(
    root: Path, session: str, staging: Path, run_path: Path, run_manifest: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind the selected Producer run's exact same-session Decision Cockpit to the release.

    M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the Investment Workspace renders its market, owner-focus,
    portfolio-risk, data-gap, verify-next and lineage panels from ``data/current_decision_cockpit.json``,
    so the cockpit is a current product exactly like the Workspace/Screener: restaged from the SAME
    Producer run on every release, bound to the run manifest's declared projection bytes and
    identity, and refused -- never carried forward from a previous release -- when that run cannot
    supply this exact session's projection.
    """
    declared = run_manifest.get("dashboard_projection") or {}
    operation_identity = (run_manifest.get("daily_session_operation") or {}).get("identity")
    source = run_path.parent / "dashboard" / "current_decision_cockpit_projection.json"
    if not source.is_file():
        raise CanonicalRuntimeReleaseError(f"COCKPIT_EXACT_SESSION_PROJECTION_MISSING:{source}")
    target = staging / COCKPIT_RELEASE_FILE
    atomic_copy_file(source, target)
    sha256 = _sha256(target)
    if not declared.get("sha256") or sha256 != declared["sha256"]:
        raise CanonicalRuntimeReleaseError("COCKPIT_PRODUCER_RUN_HASH_MISMATCH")
    payload = _load(target)
    if payload.get("schema_version") != COCKPIT_SCHEMA_VERSION:
        raise CanonicalRuntimeReleaseError("COCKPIT_SCHEMA_VERSION_MISMATCH")
    if payload.get("session") != session:
        raise CanonicalRuntimeReleaseError(f"COCKPIT_SESSION_MISMATCH:{payload.get('session')}")
    if not operation_identity or (payload.get("source") or {}).get("operation_identity") != operation_identity:
        raise CanonicalRuntimeReleaseError("COCKPIT_OPERATION_IDENTITY_MISMATCH")
    projection_identity = payload.get("projection_identity")
    content = {key: value for key, value in payload.items() if key != "projection_identity"}
    if (projection_identity != COCKPIT_PROJECTION_PREFIX + stable_id(content)
            or projection_identity != declared.get("identity")):
        raise CanonicalRuntimeReleaseError("COCKPIT_PROJECTION_IDENTITY_MISMATCH")
    if (payload.get("authority_boundary") or {}).get("is_actionable") is not False:
        raise CanonicalRuntimeReleaseError("COCKPIT_AUTHORITY_BOUNDARY_INVALID")
    return {**_public_lineage_path_fields(root, source),
            "sha256": sha256, "projection_identity": projection_identity, "session": session,
            "operation_identity": operation_identity, "producer_run_identity": run_manifest.get("run_identity")}


def exact_session_snapshot_rows(
    session: str, *, descriptive: Mapping[str, Any], tactical: Mapping[str, Any],
    official_universe: Mapping[str, Any], exact_snapshot: Mapping[str, Any],
    destination_listing: frozenset[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The session's ``screen_snapshot.csv`` rows (all, live) from retained canonical inputs only.

    Pure: no file, network or runtime read.  This is the single derivation of the runtime
    screen snapshot; Daily Producer reuses it (L9) so its sealed Screener prices the session
    being produced instead of the previous release's ``screen_snapshot.csv``.

    ``destination_listing`` (``scheduled_destination_listing``) only labels a transferred
    security whose scheduled venue the session's own exchange master does not yet list.
    """
    tactical_records = tactical.get("records") or {}
    official_records = official_universe.get("records") or {}
    exact_records = exact_snapshot.get("records") or {}
    if not isinstance(descriptive.get("records"), Mapping) or not isinstance(exact_records, Mapping):
        raise CanonicalRuntimeReleaseError("CANONICAL_RECORDS_MISSING")

    rows: list[dict[str, Any]] = []
    live_rows: list[dict[str, Any]] = []
    for ticker in sorted(descriptive["records"]):
        exact = exact_records.get(ticker) or {}
        observations = [x for x in (exact.get("observations") or []) if isinstance(x, Mapping) and x.get("session") == session]
        if len(observations) > 1:
            raise CanonicalRuntimeReleaseError(f"MULTIPLE_EXACT_OBSERVATIONS:{ticker}")
        observation = observations[0] if observations else None
        official = official_records.get(ticker) or {}
        tactical_record = tactical_records.get(ticker) or {}
        row: dict[str, Any] = {field: "" for field in SNAPSHOT_FIELDS}
        row.update({
            "ticker": ticker, "exchange": _exchange(official.get("exchange_or_market"), ticker=ticker, session=session),
            "industry": (descriptive["records"][ticker].get("sector_classification") or {}).get("entity_class") or "",
            "listing_exchange": official.get("exchange_or_market") or "",
            "listing_source": official.get("official_source") or "",
            "instrument_type": official.get("instrument_class_status") or "",
            "live_universe_status": official.get("current_universe_status") or "",
            "is_live": "true" if observation else "false",
            "canonical_observation_status": "EXACT_SESSION_RETAINED" if observation else "UNAVAILABLE_NO_EXACT_SESSION_OBSERVATION",
            "canonical_field_availability": "DIRECT_CANONICAL_MAPPING" if observation else "UNAVAILABLE",
            "structure": tactical_record.get("ticker_structure_state") or "",
        })
        venue = venue_transfer.venue_state(ticker, session, official.get("exchange_or_market"))
        if venue["state"] == venue_transfer.POST_TRANSFER_EXPECTED and ticker not in (destination_listing or ()):
            row["live_universe_reason"] = venue_transfer.PENDING_DESTINATION_CONFIRMATION
        elif not observation and venue_transfer.scheduled_no_trading(ticker, session):
            row["live_universe_reason"] = venue_transfer.SCHEDULED_VENUE_TRANSFER_NO_TRADING
            row["canonical_observation_status"] = venue_transfer.SCHEDULED_VENUE_TRANSFER_NO_TRADING
        if observation:
            row.update({
                "date": session, "latest_price_date": session, "reference_market_date": session,
                "close": observation.get("close", ""), "canonical_price_basis": observation.get("price_basis") or "",
                "source_generated_at": observation.get("retrieved_at") or "", "days_stale": 0,
                "chg_today_pct": (tactical_record.get("signals") or {}).get("return_1d", ""),
            })
            live_rows.append(row.copy())
        rows.append(row)
    return rows, live_rows


def exact_session_snapshot_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """``rows`` exactly as ``screen_snapshot.csv`` stores and ``csv.DictReader`` returns them."""
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=SNAPSHOT_FIELDS, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    buffer.seek(0)
    return list(csv.DictReader(buffer))


def _build_release(root: Path, session: str, staging: Path, *, producer_run_identity: str | None = None) -> dict[str, Any]:
    sources, _registry = _source_paths(root, session)
    run_path, run_manifest, bundle_path, producer_bundle = _producer_run(root, session, sources, run_identity=producer_run_identity)
    workspace_lineage = _stage_workspace(root, session, staging, run_manifest)
    screener_lineage = _stage_screener_master_projection(root, session, staging, run_manifest)
    home_summary_lineage = _stage_dashboard_home_summary(root, session, staging, run_manifest)
    cockpit_lineage = _stage_current_decision_cockpit(root, session, staging, run_path, run_manifest)
    tier_lineage = _verify_retained_tier_lineage(root, session, run_manifest)
    snapshot = _exact_session_snapshot(root, session, sources)
    descriptive = sources["descriptive"][1]
    rows, live_rows = exact_session_snapshot_rows(
        session, descriptive=descriptive, tactical=sources["tactical"][1],
        official_universe=sources["official_universe"][1], exact_snapshot=snapshot,
        destination_listing=scheduled_destination_listing(root, session),
    )
    if not live_rows:
        raise CanonicalRuntimeReleaseError("NO_EXACT_SESSION_RUNTIME_ROWS")
    _write_csv(staging / "screen_snapshot.csv", SNAPSHOT_FIELDS, rows)
    _write_csv(staging / "screen_snapshot_live.csv", SNAPSHOT_FIELDS, live_rows)

    breadth = descriptive.get("market_breadth") or {}
    required_breadth = ("advancing", "declining", "unchanged")
    if breadth.get("session") != session or any(not isinstance(breadth.get(k), int) for k in required_breadth):
        raise CanonicalRuntimeReleaseError("CANONICAL_BREADTH_UNAVAILABLE_OR_SESSION_MISMATCH")
    _write_csv(staging / "market_breadth.csv", ("group", "date", "n_symbols", "n_up", "n_down", "n_flat", "advance_ratio", "availability"), [{
        "group": "ALL", "date": session, "n_symbols": int(breadth.get("same_session_technical_feature_available_count") or 0),
        "n_up": breadth["advancing"], "n_down": breadth["declining"], "n_flat": breadth["unchanged"],
        "advance_ratio": breadth.get("advance_ratio", ""), "availability": "DIRECT_CANONICAL_MAPPING",
    }])

    # Split roots remain resolvable through a governed-root tag without publishing local absolutes.
    lineage = {name: {"artifact_identity": data.get("artifact_identity"), "sha256": _sha256(path),
                      **_public_lineage_path_fields(root, path)}
               for name, (path, data) in sources.items()}
    lineage["daily_producer_run"] = {"run_identity": run_manifest.get("run_identity"), "sha256": _sha256(run_path),
                                     **_public_lineage_path_fields(root, run_path)}
    lineage["daily_producer_bundle"] = {"sha256": _sha256(bundle_path),
                                        **_public_lineage_path_fields(root, bundle_path)}
    lineage["investment_decision_workspace"] = workspace_lineage
    lineage["screener_master_projection"] = screener_lineage
    if home_summary_lineage is not None:
        lineage["dashboard_home_summary"] = home_summary_lineage
    lineage["current_decision_cockpit"] = cockpit_lineage
    if tier_lineage:
        lineage["retained_tier_handoff"] = tier_lineage
    analysis = {
        "schema_version": CONTRACT_VERSION, "summary": {"session_date": session, "generated_at": session,
            "n_stocks_live": len(live_rows), "regime": "UNAVAILABLE_CANONICAL_REGIME_NOT_MATERIALIZED",
            "pct_above_ma200": None, "availability": "DIRECT_CANONICAL_MAPPING_WITH_EXPLICIT_UNAVAILABLE_LEGACY_FIELDS"},
        "market": {"breadth": {"n_up": breadth["advancing"], "n_down": breadth["declining"], "n_flat": breadth["unchanged"],
                                    "availability": "DIRECT_CANONICAL_MAPPING"}},
        "scores": {}, "top_stocks": [], "strategies": {},
        "authority_boundary": producer_bundle.get("authority_boundary"), "blocked_dimensions": run_manifest.get("blocked_dimensions"),
        "lineage": lineage,
    }
    atomic_write_json(staging / "analysis_latest.json", analysis)
    # RELEASE_FILES lists every file a NORMAL release stages; dashboard_home_summary is the
    # one entry that can legitimately be absent (a retained pre-migration Producer run -- see
    # _stage_dashboard_home_summary's own None-return contract), so the manifest's own
    # "release_files" record reflects what THIS release actually staged, not the static list.
    staged_release_files = [name for name in RELEASE_FILES if (staging / name).is_file()]
    manifest = {"schema_version": CONTRACT_VERSION, "freshness": {"reference_session": session, "status": "fresh", "blocked": False},
        "release_contract": {"source": "retained_canonical_daily_producer", "session": session,
            "unavailable_legacy_fields": ["historical_indicator_suite", "strict_valuation", "liquidity_sizing_execution", "macro_optional", "explicit_portfolio"]},
        "lineage": lineage, "release_files": staged_release_files}
    atomic_write_json(staging / "bundle_manifest.json", manifest)
    return {"session": session, "lineage": lineage, "live_count": len(live_rows), "snapshot_count": len(rows)}


def materialize_canonical_runtime_release(
    root: Path, runtime_root: Path, session: str, *, producer_run_identity: str | None = None,
) -> dict[str, Any]:
    """Build and validate a retained session release, then promote only governed files.

    No network client is imported or invoked.  A staging failure occurs before any runtime
    write.  Promotion writes the manifest last; if a promotion write fails, backups are
    restored so the runtime is never left as a durable mixed-session release.
    """
    root, runtime_root = Path(root).resolve(), Path(runtime_root).resolve()
    if not session or len(session) != 10:
        raise CanonicalRuntimeReleaseError("EXPLICIT_YYYY_MM_DD_SESSION_REQUIRED")
    runtime_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".canonical-runtime-stage-", dir=runtime_root.parent))
    backup = Path(tempfile.mkdtemp(prefix=".canonical-runtime-backup-", dir=runtime_root.parent))
    try:
        build_kwargs = {"producer_run_identity": producer_run_identity} if producer_run_identity is not None else {}
        result = _build_release(root, session, staging, **build_kwargs)
        report = release_session_contract.resolve_release_session(staging, RELEASE_SESSION_FILES, today=session)
        if not report.ready or report.session != session:
            raise CanonicalRuntimeReleaseError(f"STAGED_RELEASE_SESSION_CONTRACT_FAILED:{report.render()}")
        for name in RELEASE_FILES:
            target = runtime_root / name
            if target.exists():
                (backup / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup / name)
        try:
            for name in (*RELEASE_FILES[:-1], RELEASE_FILES[-1]):
                if not (staging / name).is_file():
                    # Only dashboard_home_summary can legitimately be absent here (a
                    # retained pre-migration Producer run -- see
                    # _stage_dashboard_home_summary's None-return contract). Whatever the
                    # runtime already has for this optional file, if anything, is left
                    # untouched rather than silently dropped or backdated.
                    continue
                validator = validate_csv_file if name.endswith(".csv") else None
                atomic_copy_file(staging / name, runtime_root / name, validator=validator)
        except Exception:
            for name in RELEASE_FILES:
                old = backup / name
                target = runtime_root / name
                if old.exists():
                    atomic_copy_file(old, target)
                elif target.exists():
                    target.unlink()
            raise
        result["release_session_report"] = {"session": report.session, "ready": report.ready, "authority": report.authority}
        return result
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        shutil.rmtree(backup, ignore_errors=True)


HOME_SUMMARY_RESTAGE_DERIVATION = "dashboard_home_summary.build_home_summary(restaged_presentation_screener)"
PRESENTATION_RESTAGE_DERIVATION = "post_handoff_presentation_projection/v1"
#: A lineage ``path`` resolves against the Producer root unless ``path_root`` identifies a
#: governed evidence root or the runtime root.
RUNTIME_PATH_ROOT = "RUNTIME_ROOT"
GOVERNED_EVIDENCE_PATH_ROOT = "GOVERNED_EVIDENCE_ROOT"
#: Fields that describe ONE physical artifact. After a presentation restage they name the served
#: replacement; the sealed artifact's own values move, unmerged, to ``sealed_source``.
_PHYSICAL_ARTIFACT_KEYS = ("path", "path_root", "sha256", "artifact_identity", "artifact_sha256",
                           "operation_manifest_sha256")


class _RestageRefused(Exception):
    """Internal: a proposed presentation replacement failed validation -- restage is SKIPPED."""


def _public_lineage_path_fields(root: Path, path: Path) -> dict[str, str]:
    """Emit a relative path and explicit governed root, never an absolute local path."""
    resolved, base = Path(path).resolve(), Path(root).resolve()
    if resolved.is_relative_to(base):
        return {"path": resolved.relative_to(base).as_posix()}
    for evidence_root in governed_evidence_roots(base):
        evidence_root = Path(evidence_root).resolve()
        if evidence_root != base and resolved.is_relative_to(evidence_root):
            return {
                "path": resolved.relative_to(evidence_root).as_posix(),
                "path_root": GOVERNED_EVIDENCE_PATH_ROOT,
            }
    raise CanonicalRuntimeReleaseError("PUBLIC_LINEAGE_PATH_OUTSIDE_GOVERNED_ROOT")


def _restaged_lineage_entry(
    entry: Mapping[str, Any], *, identity: Mapping[str, Any], sha256: str, path: str,
    root: Path, derivation: str, path_root: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: one manifest entry whose ``path``, ``sha256`` and
    ``artifact_identity`` all name the SAME served replacement artifact. The sealed artifact it
    replaced is kept whole under ``sealed_source`` (carried forward unchanged when the same session
    is restaged again) -- never a path from one artifact beside the identity of another."""
    prior = entry.get("sealed_source")
    sealed_source = dict(prior) if isinstance(prior, Mapping) else {
        key: entry[key] for key in _PHYSICAL_ARTIFACT_KEYS if key in entry}
    sealed_path = sealed_source.get("path")
    if isinstance(sealed_path, str) and Path(sealed_path).is_absolute():
        sealed_source.update(_public_lineage_path_fields(root, Path(sealed_path)))
    restaged = {key: value for key, value in entry.items()
                if key not in _PHYSICAL_ARTIFACT_KEYS and key != "sealed_source"}
    restaged.update({"path": path, "sha256": sha256, "artifact_identity": identity["artifact_identity"],
                     "artifact_sha256": identity["artifact_sha256"], "derivation": derivation,
                     "sealed_source": sealed_source})
    if path_root is not None:
        restaged["path_root"] = path_root
    restaged.update(extra or {})
    return restaged


def _patch_runtime_manifest_after_restage(
    manifest_path: Path, *, root: Path, session: str,
    workspace_identity: Mapping[str, Any], workspace_sha256: str, workspace_path: str,
    workspace_path_root: str | None,
    screener_identity: Mapping[str, Any] | None, screener_sha256: str | None,
    screener_path: str | None = None, screener_path_root: str | None = None,
    home_summary: Mapping[str, Any] | None = None, home_summary_sha256: str | None = None,
    home_summary_path: str | None = None, home_summary_path_root: str | None = None,
) -> str:
    """Keep ``bundle_manifest.json``'s own lineage record coherent with the just-restaged
    runtime bytes -- see CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1
    section 2: the runtime must never be left with served files whose identity disagrees with
    what its own manifest declares. Additive: the sealed baseline identities are preserved under
    a new ``lineage.presentation_projection`` block rather than silently discarded (and are
    carried forward, never overwritten by restaged ones, when the same session is restaged
    again). Each restaged entry's ``path`` is the physical replacement artifact itself (see
    ``_restaged_lineage_entry``). Manifest I/O failures return a reported status; an absolute
    path outside a governed root fails closed before the PUBLIC manifest is written.
    """
    if not manifest_path.is_file():
        return "MANIFEST_MISSING"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "MANIFEST_UNREADABLE"
    if not isinstance(manifest, dict):
        return "MANIFEST_NOT_OBJECT"
    lineage = dict(manifest.get("lineage") or {})
    sealed_workspace = dict(lineage.get("investment_decision_workspace") or {})
    sealed_screener = dict(lineage.get("screener_master_projection") or {})
    sealed_home_summary = dict(lineage.get("dashboard_home_summary") or {})
    prior = lineage.get("presentation_projection")
    prior = prior if isinstance(prior, Mapping) and prior.get("session") == session else {}

    def _sealed(key: str, entry: Mapping[str, Any]) -> Any:
        return prior[key] if key in prior else entry.get("artifact_identity")

    restaged_home_summary_identity = (home_summary or {}).get("artifact_identity") or prior.get(
        "restaged_dashboard_home_summary_artifact_identity")
    lineage["presentation_projection"] = {
        "session": session,
        "sealed_workspace_artifact_identity": _sealed("sealed_workspace_artifact_identity", sealed_workspace),
        "sealed_screener_master_projection_artifact_identity": _sealed(
            "sealed_screener_master_projection_artifact_identity", sealed_screener),
        "sealed_dashboard_home_summary_artifact_identity": _sealed(
            "sealed_dashboard_home_summary_artifact_identity", sealed_home_summary),
        "restaged_workspace_artifact_identity": workspace_identity.get("artifact_identity"),
        "restaged_screener_master_projection_artifact_identity": (screener_identity or {}).get("artifact_identity"),
        "restaged_dashboard_home_summary_artifact_identity": restaged_home_summary_identity,
    }
    lineage["investment_decision_workspace"] = _restaged_lineage_entry(
        sealed_workspace, identity=workspace_identity, sha256=workspace_sha256, path=workspace_path,
        path_root=workspace_path_root, root=root, derivation=PRESENTATION_RESTAGE_DERIVATION,
    )
    if screener_identity is not None and screener_sha256 is not None and screener_path is not None:
        lineage["screener_master_projection"] = _restaged_lineage_entry(
            sealed_screener, identity=screener_identity, sha256=screener_sha256, path=screener_path,
            path_root=screener_path_root, root=root, derivation=PRESENTATION_RESTAGE_DERIVATION,
        )
    if home_summary is not None and home_summary_sha256 is not None and home_summary_path is not None:
        lineage["dashboard_home_summary"] = _restaged_lineage_entry(
            sealed_home_summary, identity=home_summary, sha256=home_summary_sha256, path=home_summary_path,
            path_root=home_summary_path_root, root=root, derivation=HOME_SUMMARY_RESTAGE_DERIVATION,
            extra={"session": session, "denominator": home_summary["denominator"],
                   "source_artifact_identity": home_summary["source_artifact_identity"]},
        )
    for entry in lineage.values():
        if not isinstance(entry, dict):
            continue
        physical_sources = [entry]
        sealed = entry.get("sealed_source")
        if isinstance(sealed, dict):
            physical_sources.append(sealed)
        for physical in physical_sources:
            path = physical.get("path")
            if isinstance(path, str) and Path(path).is_absolute():
                physical.update(_public_lineage_path_fields(root, Path(path)))
    manifest["lineage"] = lineage
    try:
        tmp = manifest_path.with_name(manifest_path.name + ".tmp")
        tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(manifest_path)
    except OSError:
        return "MANIFEST_WRITE_FAILED"
    return "PATCHED"


def _validate_presentation_screener(
    payload: Any, *, session: str, runtime_screener: Mapping[str, Any], declared_identity: Any,
) -> dict[str, str]:
    """Same bar ``_stage_screener_master_projection`` holds the sealed Screener to, plus: the
    restaged corpus must keep the runtime's own ticker denominator (a presentation overlay never
    changes the universe) and, when the presentation result declares its Screener identity, the
    bytes on disk must be exactly that artifact."""
    if not isinstance(payload, dict):
        raise _RestageRefused("PRESENTATION_SCREENER_NOT_OBJECT")
    if payload.get("schema_version") != screener_contract.SCHEMA_VERSION:
        raise _RestageRefused("PRESENTATION_SCREENER_SCHEMA_VERSION_MISMATCH")
    if payload.get("contract_version") != screener_contract.CONTRACT_VERSION:
        raise _RestageRefused("PRESENTATION_SCREENER_CONTRACT_VERSION_MISMATCH")
    if payload.get("as_of_session") != session:
        raise _RestageRefused("PRESENTATION_SCREENER_SESSION_MISMATCH")
    cards, coverage = payload.get("cards"), payload.get("coverage")
    if not isinstance(cards, dict) or not cards:
        raise _RestageRefused("PRESENTATION_SCREENER_EMPTY_CORPUS")
    if (not isinstance(coverage, dict) or type(coverage.get("ticker_denominator")) is not int
            or coverage["ticker_denominator"] != len(cards) or coverage.get("zero_silent_drops") is not True):
        raise _RestageRefused("PRESENTATION_SCREENER_DENOMINATOR_OR_SILENT_DROP_VIOLATION")
    if (runtime_screener.get("coverage") or {}).get("ticker_denominator") != len(cards):
        raise _RestageRefused("PRESENTATION_SCREENER_DENOMINATOR_DIVERGES_FROM_RUNTIME")
    try:
        identity = screener_contract.content_identity(payload)
    except (TypeError, ValueError) as exc:
        raise _RestageRefused("PRESENTATION_SCREENER_CONTENT_IDENTITY_INVALID") from exc
    if (payload.get("artifact_identity") != identity["artifact_identity"]
            or payload.get("artifact_sha256") != identity["artifact_sha256"]):
        raise _RestageRefused("PRESENTATION_SCREENER_CONTENT_IDENTITY_MISMATCH")
    if declared_identity is not None and declared_identity != identity["artifact_identity"]:
        raise _RestageRefused("PRESENTATION_SCREENER_IDENTITY_DIVERGES_FROM_PRESENTATION_RESULT")
    return identity


def _derive_restaged_home_summary(
    screener: Mapping[str, Any], *, workspace: Mapping[str, Any], session: str,
    fallback_requested_at: Any, include_notable_cards: bool = True,
) -> dict[str, Any]:
    """Re-derive the Home summary from the exact restaged Screener through the one governed pure
    builder -- never copy the sealed summary forward past a Screener change. ``requested_at``
    follows the Screener's own (identity-excluded) request timestamp, exactly as the Producer's
    own derivation does, falling back to the baseline summary's only when the Screener has none."""
    requested_at = screener.get("requested_at") or fallback_requested_at
    if not isinstance(requested_at, str) or not requested_at:
        raise _RestageRefused("HOME_SUMMARY_REQUESTED_AT_UNAVAILABLE")
    try:
        summary = dashboard_home_summary.build_home_summary(screener, requested_at=requested_at)
        # Use the same pure index projection as Producer's post-handoff summary.
        # A malformed optional index leaves the aggregate summary intact; a retained
        # presentation twin with cards still fails the exact-identity check below.
        if include_notable_cards:
            try:
                from stocklookup_core.decision.workspace_public_read_model import build_public_read_model
                workspace_index, _ = build_public_read_model(workspace)
                summary = dashboard_home_summary.with_notable_cards(summary, workspace_index)
            except (ValueError, TypeError, KeyError):
                pass
    except Exception as exc:  # noqa: BLE001 - any derivation failure refuses the whole restage
        raise _RestageRefused(f"HOME_SUMMARY_DERIVATION_FAILED:{type(exc).__name__}:{exc}") from exc
    if (not isinstance(summary, dict)
            or summary.get("schema_version") != dashboard_home_summary.SCHEMA_VERSION
            or summary.get("contract_version") != dashboard_home_summary.CONTRACT_VERSION):
        raise _RestageRefused("HOME_SUMMARY_DERIVED_CONTRACT_MISMATCH")
    if summary.get("as_of_session") != session:
        raise _RestageRefused("HOME_SUMMARY_DERIVED_SESSION_MISMATCH")
    if (not isinstance(summary.get("denominator"), int) or summary["denominator"] <= 0
            or summary["denominator"] != len(screener.get("cards") or {})):
        raise _RestageRefused("HOME_SUMMARY_DERIVED_DENOMINATOR_INVALID")
    identity = dashboard_home_summary.content_identity(summary)
    if (summary.get("artifact_identity") != identity["artifact_identity"]
            or summary.get("artifact_sha256") != identity["artifact_sha256"]):
        raise _RestageRefused("HOME_SUMMARY_DERIVED_CONTENT_IDENTITY_MISMATCH")
    if summary.get("source_artifact_identity") != screener.get("artifact_identity"):
        raise _RestageRefused("HOME_SUMMARY_DERIVED_SOURCE_SCREENER_IDENTITY_MISMATCH")
    return summary


def _retained_presentation_home_summary(path: Path, derived: Mapping[str, Any]) -> Path | None:
    """The post-handoff presentation projection retains its own Home summary beside the Screener
    it was derived from. When that retained file is exactly the governed restage derivation (same
    content identity, same bound Screener, same session), its bytes are served so the manifest can
    name a retained physical artifact; a divergent twin refuses the restage. ``None`` when absent."""
    if not path.is_file():
        return None
    try:
        retained = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise _RestageRefused("HOME_SUMMARY_RETAINED_PRESENTATION_TWIN_UNREADABLE") from exc
    if not isinstance(retained, dict) or any(
            retained.get(key) != derived.get(key)
            for key in ("schema_version", "contract_version", "as_of_session", "artifact_identity",
                        "artifact_sha256", "source_artifact_identity", "denominator")):
        raise _RestageRefused("HOME_SUMMARY_RETAINED_PRESENTATION_TWIN_DIVERGES_FROM_DERIVATION")
    return path


def _load_workspace_header(path: Path) -> dict[str, Any]:
    """Read top-level Workspace header fields without loading the full cards/records map."""
    from stocklookup_core.evidence.artifact_stream import ObjectStream

    header: dict[str, Any] = {}
    with path.open(encoding="utf-8") as handle:
        parser = ObjectStream(handle, sorted_required=False)
        for key in parser.members():
            if key in {"cards", "records"} and parser.peek() == "{":
                for _ticker in parser.members():
                    parser.value()
            else:
                header[key] = parser.value()
        if parser.peek():
            raise ValueError("WORKSPACE_TRAILING_JSON")
    return header


def _restore_runtime_bytes(backups: Mapping[Path, bytes | Path | None]) -> None:
    for target, data in backups.items():
        if data is None:
            if target.exists():
                target.unlink()
            continue
        if isinstance(data, Path):
            atomic_copy_file(data, target)
            continue
        tmp = target.with_name(target.name + ".restore.tmp")
        tmp.write_bytes(data)
        tmp.replace(target)


def restage_runtime_with_presentation_projection(
    runtime_root: Path, root: Path, presentation_result: Mapping[str, Any],
) -> dict[str, Any]:
    """Additively overlay the already-promoted runtime-served Workspace/Screener bytes with the
    post-handoff presentation projection's enriched bytes (same-session Signal Velocity /
    Flow-Price now populated), after ``materialize_canonical_runtime_release`` has already
    promoted the sealed (pre-handoff) copies -- see
    CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1.

    Never touches sealed Producer evidence (the operation/run directories) -- only the
    runtime-served copies under ``runtime_root/data/``. No-op unless the presentation projection
    both succeeded and lineage-verified against the sealed Producer Workspace, and every
    replacement independently re-validates -- any other outcome degrades to SKIPPED and leaves the
    sealed bytes exactly as they were. Never raises.

    The runtime's presentation dependency graph moves as ONE unit
    (DASHBOARD_PRESENTATION_RESTAGE_HOME_SUMMARY_COHERENCE_V1): when the Screener changes, the
    Home summary bound to it is re-derived from that exact Screener, and the whole replacement
    set (Workspace, Screener, Home summary) is fully validated before the first runtime write.
    The manifest lineage is then patched and the result proven coherent; any failure after the
    first write restores every touched runtime file, so the runtime can never be left with an
    enriched Workspace beside a stale Screener, an enriched Screener beside a Home summary bound
    to the sealed one, or bytes disagreeing with ``bundle_manifest.json``.
    """
    if not isinstance(presentation_result, Mapping) or (
        presentation_result.get("status") != "COLLECTED"
        or presentation_result.get("lineage_status") != "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE"
    ):
        return {"status": "SKIPPED", "reason": "PRESENTATION_PROJECTION_UNAVAILABLE_OR_UNVERIFIED"}
    session = presentation_result.get("session")
    path = presentation_result.get("path")
    if not isinstance(path, str) or not path:
        return {"status": "SKIPPED", "reason": "PRESENTATION_PROJECTION_PATH_MISSING"}
    try:
        source_workspace = (Path(root) / path).resolve()
        source_screener = source_workspace.parent / "screener_master_projection.json"
        source_home_summary = source_workspace.parent / "dashboard_home_summary.json"
        target_workspace = Path(runtime_root) / "data" / "investment_decision_workspace.json"
        target_screener = Path(runtime_root) / "data" / "screener_master_projection.json"
        target_home_summary = Path(runtime_root) / "data" / "dashboard_home_summary.json"
        manifest_path = Path(runtime_root) / "bundle_manifest.json"
        if not source_workspace.is_file() or not target_workspace.is_file():
            return {"status": "SKIPPED", "reason": "SOURCE_OR_TARGET_WORKSPACE_MISSING"}
        from stocklookup_core.evidence.record_artifact_loading import load_record_artifact

        current_target_payload = _load_workspace_header(target_workspace)
        if current_target_payload.get("as_of_session") != session:
            return {"status": "SKIPPED", "reason": "SESSION_OR_CONTRACT_MISMATCH"}
        new_payload = load_record_artifact(source_workspace)
        if (not isinstance(new_payload, Mapping)
                or new_payload.get("as_of_session") != session
                or new_payload.get("contract_version") != workspace_contract.CONTRACT_VERSION):
            return {"status": "SKIPPED", "reason": "SESSION_OR_CONTRACT_MISMATCH"}
        identity = workspace_contract.content_identity(new_payload)
        if new_payload.get("artifact_identity") != identity["artifact_identity"]:
            return {"status": "SKIPPED", "reason": "WORKSPACE_CONTENT_IDENTITY_MISMATCH"}

        # Validate the complete replacement set before the first runtime write.
        screener_status, home_summary_status = "SKIPPED", "BASELINE_PRESERVED"
        screener_identity: dict[str, Any] | None = None
        home_summary: dict[str, Any] | None = None
        home_summary_twin: Path | None = None
        if source_screener.is_file() and target_screener.is_file():
            new_screener = json.loads(source_screener.read_text(encoding="utf-8"))
            current_screener = json.loads(target_screener.read_text(encoding="utf-8"))
            screener_identity = _validate_presentation_screener(
                new_screener, session=session, runtime_screener=current_screener if isinstance(current_screener, dict) else {},
                declared_identity=presentation_result.get("screener_master_projection_artifact_identity"),
            )
            screener_status = "RESTAGED"
            if target_home_summary.is_file():
                current_home_summary = json.loads(target_home_summary.read_text(encoding="utf-8"))
                current_home_summary = current_home_summary if isinstance(current_home_summary, dict) else {}
                if (current_home_summary.get("source_artifact_identity") == screener_identity["artifact_identity"]
                        and current_home_summary.get("as_of_session") == session):
                    home_summary_status = "ALREADY_BOUND_TO_RESTAGED_SCREENER"
                else:
                    # Previously retained sessions predate the optional block.
                    # Their exact presentation twin remains the authority for
                    # whether this restage may add it.
                    retained_home = (json.loads(source_home_summary.read_text(encoding="utf-8"))
                                     if source_home_summary.is_file() else None)
                    home_summary = _derive_restaged_home_summary(
                        new_screener, workspace=new_payload, session=session,
                        fallback_requested_at=current_home_summary.get("requested_at"),
                        include_notable_cards=retained_home is None or "notable_cards" in retained_home,
                    )
                    home_summary_twin = _retained_presentation_home_summary(source_home_summary, home_summary)
                    home_summary_status = "RESTAGED"
            else:
                home_summary_status = "ABSENT"

        # Validation and optional home-summary derivation are complete; release the
        # large workspace object graph before staging disk backups and promoting files.
        del new_payload
        import gc
        gc.collect()

        touched = [target_workspace, manifest_path]
        if screener_status == "RESTAGED":
            touched.append(target_screener)
        if home_summary is not None:
            touched.append(target_home_summary)
        with tempfile.TemporaryDirectory(dir=Path(runtime_root), prefix=".restage-backup-") as backup_dir:
            backups: dict[Path, Path | None] = {}
            for idx, target in enumerate(touched):
                if target.is_file():
                    backup_path = Path(backup_dir) / f"backup_{idx}_{target.name}"
                    shutil.copyfile(target, backup_path)
                    backups[target] = backup_path
                else:
                    backups[target] = None
            try:
                atomic_copy_file(source_workspace, target_workspace)
                if screener_status == "RESTAGED":
                    atomic_copy_file(source_screener, target_screener)
                if home_summary is not None:
                    if home_summary_twin is not None:
                        atomic_copy_file(home_summary_twin, target_home_summary)
                    else:
                        atomic_write_json(target_home_summary, home_summary)
                # Every manifest path must name the exact bytes now served (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1).
                workspace_sha256 = _sha256(target_workspace)
                if workspace_sha256 != _sha256(source_workspace):
                    raise _RestageRefused("RESTAGED_WORKSPACE_BYTES_DIVERGE_FROM_PRESENTATION_SOURCE")
                screener_sha256 = _sha256(target_screener) if screener_status == "RESTAGED" else None
                if screener_sha256 is not None and screener_sha256 != _sha256(source_screener):
                    raise _RestageRefused("RESTAGED_SCREENER_BYTES_DIVERGE_FROM_PRESENTATION_SOURCE")
                home_summary_sha256 = _sha256(target_home_summary) if home_summary is not None else None
                if home_summary_twin is not None and home_summary_sha256 != _sha256(home_summary_twin):
                    raise _RestageRefused("RESTAGED_HOME_SUMMARY_BYTES_DIVERGE_FROM_RETAINED_TWIN")
                if home_summary_twin is not None:
                    summary_path_fields = _public_lineage_path_fields(root, home_summary_twin)
                    home_summary_path = summary_path_fields["path"]
                    home_summary_path_root = summary_path_fields.get("path_root")
                else:
                    home_summary_path, home_summary_path_root = "data/dashboard_home_summary.json", RUNTIME_PATH_ROOT
                workspace_path_fields = _public_lineage_path_fields(root, source_workspace)
                screener_path_fields = (
                    _public_lineage_path_fields(root, source_screener) if screener_sha256 is not None else {}
                )
                manifest_status = _patch_runtime_manifest_after_restage(
                    manifest_path, root=root, session=session,
                    workspace_identity=identity, workspace_sha256=workspace_sha256,
                    workspace_path=workspace_path_fields["path"],
                    workspace_path_root=workspace_path_fields.get("path_root"),
                    screener_identity=screener_identity, screener_sha256=screener_sha256,
                    screener_path=screener_path_fields.get("path"),
                    screener_path_root=screener_path_fields.get("path_root"),
                    home_summary=home_summary, home_summary_sha256=home_summary_sha256,
                    home_summary_path=home_summary_path if home_summary is not None else None,
                    home_summary_path_root=home_summary_path_root,
                )
                if manifest_status != "PATCHED":
                    raise _RestageRefused(f"RUNTIME_MANIFEST_{manifest_status}")
                _verify_runtime_manifest_coherence(runtime_root, root=root)
            except BaseException as exc:
                _restore_runtime_bytes(backups)
                reason = str(exc) if isinstance(exc, (_RestageRefused, CanonicalRuntimeReleaseError)) else f"{type(exc).__name__}:{exc}"
                return {"status": "SKIPPED", "reason": f"{reason}:RUNTIME_RESTORED"}
        return {
            "status": "RESTAGED", "session": session,
            "workspace_artifact_identity": identity["artifact_identity"],
            "screener_master_projection_status": screener_status,
            "screener_master_projection_artifact_identity": (screener_identity or {}).get("artifact_identity"),
            "dashboard_home_summary_status": home_summary_status,
            "dashboard_home_summary_artifact_identity": (home_summary or {}).get("artifact_identity"),
            "runtime_manifest_status": manifest_status,
        }
    except _RestageRefused as exc:
        return {"status": "SKIPPED", "reason": str(exc)}
    except Exception as exc:  # noqa: BLE001 - this overlay must never block or fail core Daily
        return {"status": "SKIPPED", "reason": f"{type(exc).__name__}:{exc}"}


_COHERENCE_ARTIFACTS = (
    ("investment_decision_workspace", "data/investment_decision_workspace.json", "WORKSPACE"),
    ("screener_master_projection", "data/screener_master_projection.json", "SCREENER"),
    ("dashboard_home_summary", "data/dashboard_home_summary.json", "HOME_SUMMARY"),
)


def _verify_declared_physical_artifact(
    root: Path, runtime_root: Path, declared: Mapping[str, Any], label: str, *,
    identity_key: str, release_session: Any,
) -> None:
    """M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: following a lineage entry's own ``path`` must reach the
    exact artifact it declares -- same bytes, same identity, same release session."""
    relative = declared.get("path")
    if not isinstance(relative, str) or not relative:
        raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_MISSING")
    path_root = declared.get("path_root")
    if path_root == RUNTIME_PATH_ROOT:
        physical = Path(runtime_root) / relative
    elif path_root == GOVERNED_EVIDENCE_PATH_ROOT:
        candidates = [Path(base) / relative for base in governed_evidence_roots(root)]
        physical = next(
            (candidate for candidate in candidates
             if candidate.is_file() and _sha256(candidate) == declared.get("sha256")),
            None,
        )
        if physical is None:
            if any(candidate.is_file() for candidate in candidates):
                raise CanonicalRuntimeReleaseError(
                    f"RUNTIME_MANIFEST_{label}_PATH_SHA256_MISMATCH:{relative}"
                )
            raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_NOT_FOUND:{relative}")
    else:
        physical = Path(root) / relative
    if not physical.is_file():
        raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_NOT_FOUND:{relative}")
    if _sha256(physical) != declared.get("sha256"):
        raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_SHA256_MISMATCH:{relative}")
    # The raw SHA above verifies every byte; this boundary consumes only the
    # identity/session header. Parse every card without retaining a second graph.
    payload = _load_workspace_header(physical) if label == "WORKSPACE" else _load(physical)
    if payload.get(identity_key) != declared.get(identity_key):
        raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_IDENTITY_MISMATCH:{relative}")
    session = payload.get("as_of_session", payload.get("session"))
    if release_session is not None and session != release_session:
        raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_PATH_SESSION_MISMATCH:{relative}")


def _verify_runtime_manifest_coherence(runtime_root: Path, root: Path | None = None) -> None:
    """After a successful restage, fail loudly (never silently) if any served presentation
    artifact and the manifest's own declared identity for it have drifted apart, or if the served
    Home summary is bound to a Screener other than the one actually served -- the exact
    incoherences CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 2 and
    DASHBOARD_PRESENTATION_RESTAGE_HOME_SUMMARY_COHERENCE_V1 exist to close. The Workspace is
    required; the Screener and Home summary are checked whenever the runtime serves them, and the
    current Decision Cockpit whenever the manifest declares it. With ``root``, each declared
    ``path`` must also resolve to the very artifact declared (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1)."""
    manifest = _load(Path(runtime_root) / "bundle_manifest.json")
    lineage = manifest.get("lineage") or {}
    release_session = (manifest.get("release_contract") or {}).get("session")
    served: dict[str, dict[str, Any]] = {}
    for key, relative, label in _COHERENCE_ARTIFACTS:
        path = Path(runtime_root) / relative
        if key != "investment_decision_workspace" and not path.is_file():
            continue
        # Workspace cards were content-verified before promotion. Coherence here
        # checks the complete file SHA and header, not another materialization.
        payload = _load_workspace_header(path) if label == "WORKSPACE" else _load(path)
        declared = lineage.get(key) or {}
        if declared.get("artifact_identity") != payload.get("artifact_identity"):
            raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_IDENTITY_INCOHERENT_AFTER_RESTAGE")
        if "sha256" in declared and declared["sha256"] != _sha256(path):
            raise CanonicalRuntimeReleaseError(f"RUNTIME_MANIFEST_{label}_SHA256_INCOHERENT_AFTER_RESTAGE")
        if root is not None:
            _verify_declared_physical_artifact(root, runtime_root, declared, label,
                                               identity_key="artifact_identity", release_session=release_session)
        served[key] = payload
    home_summary, screener = served.get("dashboard_home_summary"), served.get("screener_master_projection")
    if home_summary is not None and screener is not None and (
            home_summary.get("source_artifact_identity") != screener.get("artifact_identity")):
        raise CanonicalRuntimeReleaseError("RUNTIME_HOME_SUMMARY_SOURCE_SCREENER_IDENTITY_INCOHERENT_AFTER_RESTAGE")
    cockpit = lineage.get("current_decision_cockpit")
    if isinstance(cockpit, Mapping):
        path = Path(runtime_root) / COCKPIT_RELEASE_FILE
        if not path.is_file():
            raise CanonicalRuntimeReleaseError("RUNTIME_CURRENT_DECISION_COCKPIT_MISSING")
        payload = _load(path)
        if cockpit.get("projection_identity") != payload.get("projection_identity") or cockpit.get("sha256") != _sha256(path):
            raise CanonicalRuntimeReleaseError("RUNTIME_MANIFEST_CURRENT_DECISION_COCKPIT_INCOHERENT")
        if release_session is not None and payload.get("session") != release_session:
            raise CanonicalRuntimeReleaseError(f"RUNTIME_CURRENT_DECISION_COCKPIT_SESSION_MISMATCH:{payload.get('session')}")
        if root is not None:
            _verify_declared_physical_artifact(root, runtime_root, cockpit, "CURRENT_DECISION_COCKPIT",
                                               identity_key="projection_identity", release_session=release_session)


def materialize_release_ready_runtime(
    root: Path, runtime_root: Path, session: str, *,
    producer_run_identity: str | None = None,
    presentation_source: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The one governed boundary that produces a release-ready runtime: sealed Producer baseline
    materialization, then -- when an exact-session, identity-verified post-handoff presentation
    projection is available -- its additive overlay. Reused by BOTH normal owner publication and
    completed-session replay (``tools/run_owner_daily.publish_dashboard_release``), so neither
    route can leave the runtime on sealed (pre-handoff) bytes after a same-session overlay was
    already produced, and neither can leave `bundle_manifest.json` disagreeing with the bytes it
    describes. See CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 2.

    ``presentation_source`` is the exact ``run_post_handoff_presentation_projection`` result to
    restage from; when omitted, the dedicated ``post_handoff_presentation_attestation`` artifact
    for ``(root, session)`` is consulted, if one was retained. Absence of either is not a
    failure: baseline materialization alone is a complete, valid (if presentation-unenriched)
    release -- exactly the pre-fix behavior for a session that never went through this milestone.
    """
    baseline = materialize_canonical_runtime_release(
        root, runtime_root, session, producer_run_identity=producer_run_identity,
    )
    source = presentation_source
    if source is None:
        from stocklookup_core.decision.post_handoff_presentation_attestation import read_attestation
        attestation = read_attestation(root, session)
        if attestation is not None:
            source = attestation.get("presentation_projection")
    restage = (
        restage_runtime_with_presentation_projection(runtime_root, root, source)
        if isinstance(source, Mapping) else {"status": "SKIPPED", "reason": "NO_PRESENTATION_SOURCE_AVAILABLE"}
    )
    # Restaged or baseline-only, the release-ready runtime's manifest must describe exactly the
    # bytes it serves, down to each declared path (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1).
    _verify_runtime_manifest_coherence(runtime_root, root=root)
    baseline["presentation_restage"] = restage
    return baseline
