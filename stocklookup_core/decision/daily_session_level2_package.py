"""Level-2 current-session package: temporal classification and post-close fallback.

Canonical Daily Producer remains the governed path. This module does not generate
triage, does not silently reuse a prior-session triage as exact-session input, and
does not advertise triage-dependent scenario/strategy/opportunity outputs as
current-session clean.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from stocklookup_core.acquisition.owner_daily_progress import run_observed_subprocess
import sys
from datetime import datetime
from pathlib import Path
from stocklookup_core.evidence.exact_session_snapshot_path import exact_session_snapshot_path
from typing import Any, Callable, Mapping

from daily_producer_pipeline import DailyProducerError, completed_session_gate
from stocklookup_core.decision.daily_research_session_operations import load_registry
from stocklookup_core.evidence.field_temporal_contract import stable_id
from stocklookup_core.evidence.mva_exact_session_snapshot import resolved_completed_session
from stocklookup_core.acquisition.vn_time import VN_TZ, vn_now

CONTRACT_VERSION = "daily_session_level2_package/v2"
PACKAGE_CLASSIFICATION = "LEVEL_2_GOVERNED_COMPONENT_PACKAGE"
LATEST_COMPLETED_TOKENS = frozenset({"latest-completed", "latest_completed", "LATEST_COMPLETED"})
TACTICAL_SIGNAL_STATES = (
    "BREAKOUT_READY",
    "BASE_BUILDING",
    "EARLY_REVERSAL_CANDIDATE",
    "UPTREND_CONFIRMED",
)
WATCHLIST = ("EVF", "FPT", "HPG", "NVL", "PAN", "PNJ", "POW", "PVD", "QNS", "SSI", "VNM")

EXACT_SESSION_CLEAN = "EXACT_SESSION_CLEAN"
VALID_PRIOR_CONTEXT_REUSE = "VALID_PRIOR_CONTEXT_REUSE"
BLOCKED_BY_STALE_TRIAGE_DEPENDENCY = "BLOCKED_BY_STALE_TRIAGE_DEPENDENCY"
UNAVAILABLE_REQUIRED_INPUT = "UNAVAILABLE_REQUIRED_INPUT"

ROOT_DEFAULT = Path(__file__).resolve().parents[2]
FALLBACK_RECOVERY_BASELINE = Path("operations-review/market-wide-current-descriptive-research-v1-20260824/market_wide_current_descriptive_research_artifact.json")


def _emit_progress(progress_callback: Callable[[Mapping[str, Any]], None] | None, payload: Mapping[str, Any]) -> None:
    """Best-effort observer hook; no observer defect may affect Daily materialization."""
    if progress_callback is None:
        return
    try:
        progress_callback(payload)
    except Exception:
        pass


def _prior_completed_descriptive(
    retained_evidence_root: Path, session: str, *, registry_root: Path | None = None,
) -> Path:
    """Use the latest governed completed-session descriptive strictly before target; never glob."""
    registry = load_registry(registry_root or retained_evidence_root)
    prior = sorted(name for name in (registry.get("completed_sessions") or {}) if str(name) < session)
    if prior:
        selection = (registry.get("sessions") or {}).get(prior[-1]) or {}
        entry = selection.get("descriptive") if isinstance(selection, Mapping) else None
        if isinstance(entry, Mapping) and isinstance(entry.get("path"), str):
            candidate = Path(entry["path"])
            path = candidate if candidate.is_absolute() else retained_evidence_root / candidate
            if path.is_file():
                return path
    fallback = retained_evidence_root / FALLBACK_RECOVERY_BASELINE
    if fallback.is_file():
        return fallback
    raise FileNotFoundError("RECOVERY_BASELINE_DESCRIPTIVE_UNAVAILABLE")


def _iso_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError as exc:
        raise ValueError("INVALID_SESSION_FORMAT") from exc


def resolve_level2_session(session_arg: str | None, *, now: datetime | None = None) -> dict[str, Any]:
    """Resolve the target completed trading session.

    Omitted session and ``latest-completed`` use ``mva_exact_session_snapshot.resolved_completed_session``
    (weekday calendar + VN 15:00 close), never civil ``today`` and never a second calendar.
    Explicit ``YYYY-MM-DD`` is replay/reproducibility.
    """
    now = now or vn_now()
    local = now.astimezone(VN_TZ) if now.tzinfo else now.replace(tzinfo=VN_TZ)
    if session_arg is None or str(session_arg).strip() in LATEST_COMPLETED_TOKENS or str(session_arg).strip() == "":
        selected = resolved_completed_session(local)
        return {
            "session": selected,
            "resolution_mode": "LATEST_COMPLETED_WORKING_DATE",
            "policy": "mva_exact_session_snapshot.resolved_completed_session/freshness_history.latest_completed_market_day",
            "observed_at": local.isoformat(timespec="seconds"),
        }
    selected = _iso_date(str(session_arg).strip())
    return {
        "session": selected,
        "resolution_mode": "EXPLICIT_SESSION",
        "policy": "explicit_YYYY-MM-DD_replay",
        "observed_at": local.isoformat(timespec="seconds"),
    }


def _load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


class TechnicalRecoveryArtifactResolutionError(ValueError):
    """The exact-session technical-recovery evidence has no unambiguous valid input."""

    def __init__(self, reason_code: str, resolution: Mapping[str, Any]) -> None:
        self.reason_code = reason_code
        self.resolution = dict(resolution)
        super().__init__(reason_code)


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _technical_recovery_revalidated_path(technical_recovery_path: Path) -> Path:
    """The sole prospective replacement namespace created by this Level-2 producer.

    This is deliberately an exact sibling path, not a directory scan, latest lookup, mtime
    comparison, or lexical selection.  ``materialize_independent_components()`` creates this
    namespace only after rejecting an occupied canonical artifact, preserving the old bytes.
    """
    return technical_recovery_path.parent.parent / (
        f"{technical_recovery_path.parent.name}-revalidated"
    ) / technical_recovery_path.name


def _technical_recovery_validation(
    path: Path, *, session: str, p3f9b_snapshot_identity: str | None,
    expected_artifact_identity: str | None = None,
) -> dict[str, Any]:
    """Validate one exact technical-recovery candidate against its own contract and lineage."""
    artifact = _load(path)
    result: dict[str, Any] = {
        "path": path,
        "valid": False,
        "reason_code": None,
        "stored_artifact_sha256": None,
        "stored_artifact_identity": None,
        "recomputed_artifact_sha256": None,
        "recomputed_artifact_identity": None,
    }
    if not isinstance(artifact, Mapping):
        result["reason_code"] = "TECHNICAL_RECOVERY_ARTIFACT_UNAVAILABLE"
        return result

    # Use the recovery producer's own content-identity helper so both the digest and its
    # contract-qualified identity are independently recomputed.  The descriptive-research
    # consumer checks the same digest; this additionally proves the producer identity field.
    from stocklookup_core.tactical.market_wide_current_technical_coverage_scaleout import content_identity
    recomputed = content_identity(artifact)
    result.update({
        "stored_artifact_sha256": artifact.get("artifact_sha256"),
        "stored_artifact_identity": artifact.get("artifact_identity"),
        "recomputed_artifact_sha256": recomputed["artifact_sha256"],
        "recomputed_artifact_identity": recomputed["artifact_identity"],
    })
    if artifact.get("artifact_sha256") != recomputed["artifact_sha256"]:
        result["reason_code"] = "TECHNICAL_RECOVERY_STORED_HASH_MISMATCH"
        return result
    if artifact.get("artifact_identity") != recomputed["artifact_identity"]:
        result["reason_code"] = "TECHNICAL_RECOVERY_STORED_IDENTITY_MISMATCH"
        return result
    if artifact.get("target_session") != session:
        result["reason_code"] = "TECHNICAL_RECOVERY_TARGET_SESSION_MISMATCH"
        return result
    source_lineage = artifact.get("source_lineage")
    if not isinstance(source_lineage, Mapping) or source_lineage.get("p3f9b_snapshot_identity") != p3f9b_snapshot_identity:
        result["reason_code"] = "TECHNICAL_RECOVERY_P3F9B_LINEAGE_MISMATCH"
        return result
    if expected_artifact_identity is not None and artifact.get("artifact_identity") != expected_artifact_identity:
        result["reason_code"] = "TECHNICAL_RECOVERY_FROZEN_LINEAGE_IDENTITY_MISMATCH"
        return result
    result["valid"] = True
    result["reason_code"] = "VALID"
    return result


def _valid_technical_recovery_cache(
    tech_out: Path, *, session: str, p3f9b_snapshot_identity: str | None,
) -> Path | None:
    """Compatibility wrapper for the Level-2 cache producer's reuse check."""
    validation = _technical_recovery_validation(
        tech_out, session=session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
    )
    return tech_out if validation["valid"] else None


def _artifact_identity(payload: Mapping[str, Any] | None) -> str | None:
    if not isinstance(payload, Mapping):
        return None
    for key in ("artifact_identity", "snapshot_identity"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _artifact_session(payload: Mapping[str, Any] | None) -> str | None:
    if not isinstance(payload, Mapping):
        return None
    for key in (
        "session",
        "source_market_session",
        "research_session",
        "valuation_session",
        "resolved_completed_session",
        "target_session",
        "as_of",
        "current_research_as_of",
    ):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    input_candidates = payload.get("input_candidates")
    if isinstance(input_candidates, Mapping):
        value = input_candidates.get("resolved_completed_session")
        if isinstance(value, str) and value:
            return value
    return None


def _source_identities(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        return {}
    for key in ("source_artifact_identities", "source_artifacts", "input_lineage", "source_lineage", "source_contexts"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            return dict(value)
    return {}


def _latest_official_event_context_dir(ops: Path, *, as_of_session: str | None = None) -> str:
    """Discover retained context bounded by market date for historical compatibility.

    Canonical completed-session consumers use the exact frozen registry selection;
    the current knowledge overlay is selected independently by rollforward. Missing
    eligible retained context remains unavailable, never backfilled from latest now.
    """
    prefix = "current-official-event-context-integration-v1-"
    candidates = sorted(
        candidate.name for candidate in ops.glob(f"{prefix}*")
        if candidate.is_dir() and (candidate / "current_official_event_context_artifact.json").exists()
        and (as_of_session is None or candidate.name.removeprefix(prefix) <= as_of_session.replace("-", ""))
    )
    return candidates[-1] if candidates else f"{prefix}UNAVAILABLE"


def official_event_context_candidates(root: Path, session: str) -> list[Path]:
    """Every retained official event context bounded by market date, newest first.

    Same discovery bound as ``_latest_official_event_context_dir``; a caller applying a
    knowledge cutoff walks this list so a later, post-cutoff context (for example one an
    earlier attempt of the same session acquired after the close) can never hide the newest
    context that was already known by the cutoff.
    """
    prefix = "current-official-event-context-integration-v1-"
    ops = Path(root) / "operations-review"
    names = sorted(
        (candidate.name for candidate in ops.glob(f"{prefix}*")
         if candidate.is_dir() and (candidate / "current_official_event_context_artifact.json").exists()
         and candidate.name.removeprefix(prefix) <= session.replace("-", "")),
        reverse=True,
    )
    return [ops / name / "current_official_event_context_artifact.json" for name in names]


def registered_official_event_context(root: Path, session: str) -> dict[str, Any] | None:
    """Read the exact completed lock, never a latest-file candidate."""
    from canonical_post_close_pipeline import frozen_optional_session_inputs
    selected = frozen_optional_session_inputs(root, session).get("event_context")
    if not selected:
        return None
    artifact = _load(root / selected["path"])
    if not artifact or artifact.get("artifact_identity") != selected["artifact_identity"]:
        raise ValueError("OFFICIAL_EVENT_SELECTION_IDENTITY_MISMATCH")
    from stocklookup_core.evidence.current_official_event_context import project_session_context
    return project_session_context(artifact, session=session, cutoff=f"{session}T15:00:00+07:00")


def session_fundamental_path(root: Path, session: str) -> Path:
    return root / "operations-review" / f"market-wide-current-fundamental-research-v1-{session.replace('-', '')}" / "market_wide_current_fundamental_research_artifact.json"


def validated_session_fundamental_path(artifact_root: Path, authority_root: Path, session: str) -> Path | None:
    path = session_fundamental_path(artifact_root, session)
    if not path.is_file():
        return None
    from stocklookup_core.financial.market_wide_current_fundamental_research import content_identity, CONTRACT_VERSION
    value = _load(path)
    if (not value or value.get("contract_version") != CONTRACT_VERSION or value.get("research_session") != session
            or {k: value.get(k) for k in ("artifact_sha256", "artifact_identity")} != content_identity(value)):
        raise ValueError("SESSION_FUNDAMENTAL_PROJECTION_INVALID")
    registry = _load(authority_root / "config/daily_research_session_input_registry.json") or {}
    completed = (registry.get("completed_sessions") or {}).get(session) or {}
    if completed.get("status") == "COMPLETED_RETAINED_EVIDENCE":
        expected = (completed.get("frozen_input_identities") or {}).get("fundamental")
        if value["artifact_identity"] != expected:
            raise ValueError("COMPLETED_SESSION_FUNDAMENTAL_MUTATION_REJECTED")
    return path


def bind_session_retained_paths(paths: dict[str, Path], *, artifact_root: Path,
                                authority_root: Path, session: str,
                                corporate_inputs: Mapping[str, Any] | None = None) -> None:
    """Bind explicit attempt/registered identities; static prior paths remain historical only."""
    fundamental = validated_session_fundamental_path(artifact_root, authority_root, session)
    if fundamental:
        paths["fundamental"] = fundamental
    if corporate_inputs is None:
        from canonical_post_close_pipeline import frozen_optional_session_inputs
        registry_path = authority_root / "config/daily_research_session_input_registry.json"
        if registry_path.exists():
            corporate_inputs = frozen_optional_session_inputs(authority_root, session)
    if corporate_inputs is not None:
        from stocklookup_core.evidence.current_official_event_context import _verify
        for key, target in (("official_universe", "official_universe"), ("event_context", "official_event_context")):
            entry = corporate_inputs.get(key)
            if entry:
                path = authority_root / entry["path"]
                value = _load(path)
                if not value or value.get("artifact_identity") != entry["artifact_identity"]:
                    raise ValueError("SELECTED_CORPORATE_INPUT_IDENTITY_MISMATCH:" + key)
                _verify(value, "SELECTED_CORPORATE_INPUT")
                paths[target] = path
            elif key == "event_context":
                paths[target] = artifact_root / "operations-review" / "unavailable-exact-session-event" / session


def session_artifact_paths(root: Path, session: str) -> dict[str, Path]:
    ops = root / "operations-review"
    nodash = session.replace("-", "")
    return {
        "exact_session_snapshot": exact_session_snapshot_path(root, session),
        "p3f7_bundle": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "p3f7_mva_daily_research_bundle_exact_session.json",
        "p3f8_run": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "p3f8_mva_operational_run_exact_session.json",
        "dnse_only_exact_session_snapshot": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "dnse_only_exact_session_snapshot.json",
        "multi_source_market_evidence": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "multi_source_exact_session_market_evidence.json",
        "multi_source_recovery_abort": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "multi_source_exact_session_recovery_runtime_budget_abort.json",
        "supplemental_provider_block": ops / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "supplemental_provider_block.json",
        "breadth_foundation": ops / f"current-market-universe-breadth-foundation-v1-{nodash}" / "current_market_universe_breadth_foundation_artifact.json",
        "universe_resolution": ops / f"current-universe-status-and-session-coverage-resolution-v1-{nodash}" / "current_universe_status_and_session_coverage_resolution_artifact.json",
        "liquidity_research": ops / f"market-wide-current-liquidity-research-v1-{nodash}" / "market_wide_current_liquidity_research_artifact.json",
        "official_liquidity": ops / f"official-exchange-liquidity-research-v1-{nodash}" / "official_exchange_liquidity_research_artifact.json",
        "technical_recovery": ops / f"market-wide-current-technical-coverage-scaleout-v1-{nodash}" / "market_wide_current_technical_coverage_recovery_artifact.json",
        "descriptive_research": ops / f"market-wide-current-descriptive-research-v1-{nodash}" / "market_wide_current_descriptive_research_artifact.json",
        "screening_foundation": ops / f"current-market-screening-opportunity-comparison-foundation-v1-{nodash}" / "current_market_screening_opportunity_comparison_foundation_artifact.json",
        "tactical_classifier": ops / f"watchlist-tactical-entry-decision-v1-{nodash}" / "watchlist_tactical_entry_classifier_artifact.json",
        "corporate_intelligence": ops / f"market-wide-current-corporate-intelligence-v1-{nodash}" / "market_wide_current_corporate_intelligence_artifact.json",
        "valuation": ops / f"market-wide-current-valuation-v1-{nodash}-session{nodash}" / "market_wide_current_valuation_artifact.json",
        "sector_leadership": ops / f"current-market-sector-leadership-context-v1-{nodash}" / "current_market_sector_leadership_context_artifact.json",
        "peer_relative": ops / f"sector-aware-relative-research-v1-{nodash}" / "sector_aware_relative_research_artifact.json",
        "scenario": ops / f"current-evidence-bound-scenario-v1-{nodash}" / "current_evidence_bound_scenario_artifact.json",
        "strategy": ops / f"polymorphic-current-strategy-classification-v1-{nodash}" / "polymorphic_current_strategy_classification_artifact.json",
        "opportunity_prioritization": ops / f"current-opportunity-prioritization-v1-{nodash}" / "current_opportunity_prioritization_artifact.json",
        "risk_register": ops / f"current-research-risk-register-v1-{nodash}" / "current_research_risk_register_artifact.json",
        "decision_packet": ops / f"current-research-decision-packet-v1-{nodash}" / "current_research_decision_packet_artifact.json",
        "decision_packet_dashboard": ops / f"current-research-decision-packet-dashboard-shadow-v1-{nodash}" / "market_wide_product_validation.json",
        "technical_coverage_disposition": ops / f"same-session-technical-coverage-recovery-v1-{nodash}" / "same_session_technical_coverage_disposition_artifact.json",
        "fundamental": ops / "market-wide-current-fundamental-research-v1-20260823" / "market_wide_current_fundamental_research_artifact.json",
        "official_universe": ops / "current-official-market-universe-integration-v1-20260824" / "current_official_market_universe_artifact.json",
        "official_event_context": ops / _latest_official_event_context_dir(ops, as_of_session=session) / "current_official_event_context_artifact.json",
        "catalyst": ops / "catalyst-event-research-context-v1-20260820" / "catalyst_event_research_context_artifact.json",
        "historical_context": ops / "market-wide-historical-research-context-v1-20260824" / "market_wide_historical_research_context_artifact.json",
        "financial_momentum": ops / "current-financial-momentum-context-v1" / "current_financial_momentum_context_artifact.json",
        "corporate_event_context": ops / "current-corporate-event-context-v1" / "current_corporate_event_context_artifact.json",
        "corporate_intelligence_axis": ops / "current-corporate-intelligence-axis-v1" / "current_corporate_intelligence_axis_artifact.json",
        "session_triage": ops / f"full-universe-entry-candidate-triage-v1-{nodash}" / f"full_universe_entry_candidate_triage_{nodash}.json",
        "named_20260824_triage": ops / "full-universe-entry-candidate-triage-20260824" / "full_universe_entry_candidate_triage_20260824.json",
        "postclose_20260824_triage": ops / "full-universe-entry-candidate-triage-postclose-20260824" / "full_universe_entry_candidate_triage_20260824.json",
        "integrated_investment_decision_product": ops / f"integrated-investment-decision-product-v1-{nodash}" / "integrated_investment_decision_product_artifact.json",
        "daily_integrated_decision_brief": ops / f"daily-integrated-decision-brief-v1-{nodash}" / "daily_integrated_decision_brief_artifact.json",
        "market_structure_breakout_v3_projection": ops / f"integrated-investment-decision-product-v1-{nodash}" / "market_structure_breakout_v3_projection_artifact.json",
        "tactical_momentum_context": ops / f"integrated-investment-decision-product-v1-{nodash}" / "tactical_momentum_context_artifact.json",
        "tactical_confirmation_context": ops / f"integrated-investment-decision-product-v1-{nodash}" / "tactical_confirmation_context_artifact.json",
        "tactical_confirmation_invalidation_boundaries": ops / f"integrated-investment-decision-product-v1-{nodash}" / "tactical_confirmation_invalidation_boundaries_artifact.json",
        "technical_structure_context": ops / f"integrated-investment-decision-product-v1-{nodash}" / "technical_structure_context_artifact.json",
        "tactical_setup_tags": ops / f"integrated-investment-decision-product-v1-{nodash}" / "tactical_setup_tags_artifact.json",
        "operational_fundamental_context_integration": ops / f"integrated-investment-decision-product-v1-{nodash}" / "operational_fundamental_context_integration_artifact.json",
        "current_research_entity_applicability": ops / f"integrated-investment-decision-product-v1-{nodash}" / "current_research_entity_applicability_artifact.json",
        "financial_analysis_product": ops / f"financial-analysis-product-v2-{nodash}" / "financial_analysis_product_artifact.json",
        "current_valuation_evaluated": ops / f"financial-analysis-product-v2-{nodash}" / "current_research_valuation_context_artifact.json",
        "prospective_market_snapshot_manifest": ops / f"prospective-market-snapshot-v1-{nodash}" / "prospective_market_snapshot_manifest.json",
    }


def _frozen_technical_recovery_identity(
    root: Path, session: str, *, p3f9b_snapshot_identity: str | None,
) -> str | None:
    """Return the technical identity already bound by frozen Daily descriptive lineage.

    A completed-session registry does not carry a separate technical-recovery path.  It does,
    however, freeze the exact descriptive artifact identity, whose ``input_lineage`` carries the
    recovery identity actually consumed by that Daily.  This is the strongest available authority
    for a completed session.  Sessions without such a frozen lineage continue through the normal
    validated exact-session resolver, which is necessary while a new Daily is materializing.
    """
    if not (root / "config" / "daily_research_session_input_registry.json").is_file():
        return None
    registry = load_registry(root)
    completed = (registry.get("completed_sessions") or {}).get(session)
    selection = (registry.get("sessions") or {}).get(session)
    if not isinstance(completed, Mapping) or not isinstance(selection, Mapping):
        return None
    frozen = completed.get("frozen_input_identities") or {}
    descriptive_entry = selection.get("descriptive")
    frozen_descriptive_identity = frozen.get("descriptive") if isinstance(frozen, Mapping) else None
    if not isinstance(descriptive_entry, Mapping) or not isinstance(frozen_descriptive_identity, str):
        return None
    relative_path = descriptive_entry.get("path")
    if not isinstance(relative_path, str):
        raise TechnicalRecoveryArtifactResolutionError(
            "FROZEN_DESCRIPTIVE_LINEAGE_PATH_UNAVAILABLE",
            {"session": session, "frozen_descriptive_identity": frozen_descriptive_identity},
        )
    descriptive = _load(root / relative_path)
    if not isinstance(descriptive, Mapping):
        raise TechnicalRecoveryArtifactResolutionError(
            "FROZEN_DESCRIPTIVE_LINEAGE_ARTIFACT_UNAVAILABLE",
            {"session": session, "path": relative_path, "frozen_descriptive_identity": frozen_descriptive_identity},
        )
    if descriptive.get("artifact_identity") != frozen_descriptive_identity:
        raise TechnicalRecoveryArtifactResolutionError(
            "FROZEN_DESCRIPTIVE_LINEAGE_IDENTITY_MISMATCH",
            {
                "session": session,
                "path": relative_path,
                "frozen_descriptive_identity": frozen_descriptive_identity,
                "stored_descriptive_identity": descriptive.get("artifact_identity"),
            },
        )
    lineage = descriptive.get("input_lineage")
    if isinstance(lineage, Mapping) and lineage.get("p3f9b_snapshot_identity") != p3f9b_snapshot_identity:
        # An isolated materialization has a distinct snapshot and therefore cannot claim the
        # completed Daily's frozen descriptive lineage.  It remains governed by exact-session
        # producer validation until a future Daily freezes its own lineage.
        return None
    technical_identity = lineage.get("technical_history_recovery_artifact_identity") if isinstance(lineage, Mapping) else None
    if not isinstance(technical_identity, str) or not technical_identity:
        raise TechnicalRecoveryArtifactResolutionError(
            "FROZEN_TECHNICAL_RECOVERY_LINEAGE_UNAVAILABLE",
            {"session": session, "path": relative_path, "frozen_descriptive_identity": frozen_descriptive_identity},
        )
    return technical_identity


def _resolve_technical_recovery_candidates(
    *, canonical_path: Path, replacement_paths: tuple[Path, ...], session: str,
    p3f9b_snapshot_identity: str | None, expected_artifact_identity: str | None,
) -> dict[str, Any]:
    """Resolve a canonical artifact and explicitly supplied qualified replacements.

    ``replacement_paths`` is intentionally supplied by the caller rather than discovered.  The
    production caller provides exactly the one ``-revalidated`` path emitted by this module;
    accepting a tuple makes the conflict rule testable and prevents a future caller from silently
    selecting between divergent replacements.
    """
    canonical = _technical_recovery_validation(
        canonical_path, session=session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
        expected_artifact_identity=expected_artifact_identity,
    )
    base = {
        "session": session,
        "authority": "FROZEN_DAILY_DESCRIPTIVE_LINEAGE" if expected_artifact_identity else "EXACT_SESSION_P3F9B_VALIDATED_RESOLVER",
        "expected_artifact_identity": expected_artifact_identity,
        "canonical": canonical,
        "replacements": [],
    }
    if canonical["valid"]:
        return {
            **base,
            "status": "VALID_EXACT_SESSION_RETAINED_ARTIFACT",
            "selected_path": canonical_path,
            "selected_artifact_identity": canonical["stored_artifact_identity"],
        }

    replacements = [
        _technical_recovery_validation(
            path, session=session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
            expected_artifact_identity=expected_artifact_identity,
        )
        for path in replacement_paths
    ]
    base["replacements"] = replacements
    valid_replacements = [candidate for candidate in replacements if candidate["valid"]]
    if not valid_replacements:
        raise TechnicalRecoveryArtifactResolutionError(
            "INVALID_TECHNICAL_RECOVERY_NO_QUALIFIED_REPLACEMENT",
            base,
        )
    identities = {str(candidate["stored_artifact_identity"]) for candidate in valid_replacements}
    if len(identities) != 1:
        raise TechnicalRecoveryArtifactResolutionError(
            "CONFLICTING_QUALIFIED_TECHNICAL_RECOVERY_REPLACEMENTS",
            base,
        )
    selected = valid_replacements[0]
    return {
        **base,
        "status": "INVALID_RETAINED_ARTIFACT_QUALIFIED_REPLACEMENT",
        "selected_path": selected["path"],
        "selected_artifact_identity": selected["stored_artifact_identity"],
    }


def resolve_technical_recovery_artifact(
    root: Path, session: str, *, p3f9b_snapshot_identity: str | None,
    authority_root: Path | None = None,
) -> dict[str, Any]:
    """Resolve the sole technical-recovery artifact an Integrated Decision may consume.

    Resolution is deterministic: the canonical exact-session path is evaluated first; only when
    it is invalid may the exact sibling ``-revalidated`` replacement be considered.  Both paths
    must recompute their producer identity, match the session and P3F9B lineage, and, when a
    completed Daily froze the descriptive lineage, match that identity as well.  No mtime, glob,
    latest pointer, lexical ordering, or arbitrary operations-review traversal is involved.
    """
    authority_root = authority_root or root
    canonical_path = session_artifact_paths(root, session)["technical_recovery"]
    expected_artifact_identity = _frozen_technical_recovery_identity(
        authority_root, session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
    )
    return _resolve_technical_recovery_candidates(
        canonical_path=canonical_path,
        replacement_paths=(_technical_recovery_revalidated_path(canonical_path),),
        session=session,
        p3f9b_snapshot_identity=p3f9b_snapshot_identity,
        expected_artifact_identity=expected_artifact_identity,
    )


def session_triage_status(root: Path, session: str, registry: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Exact-session triage is required. Prior-day triage is not authorized for reuse."""
    registry = registry if registry is not None else load_registry(root)
    selection = (registry.get("sessions") or {}).get(session)
    if not isinstance(selection, Mapping) or "triage" not in selection:
        return {
            "status": UNAVAILABLE_REQUIRED_INPUT,
            "reason_code": "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE",
            "identity": None,
            "path": None,
            "source_session": None,
        }
    entry = selection["triage"]
    path = root / entry["path"]
    artifact = _load(path)
    identity = (artifact or {}).get("artifact_identity") if artifact else None
    source_session = (artifact or {}).get("source_market_session") if artifact else None
    if not artifact:
        return {
            "status": UNAVAILABLE_REQUIRED_INPUT,
            "reason_code": "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE",
            "identity": entry.get("artifact_identity"),
            "path": str(entry.get("path")),
            "source_session": None,
        }
    if identity != entry.get("artifact_identity"):
        return {
            "status": BLOCKED_BY_STALE_TRIAGE_DEPENDENCY,
            "reason_code": "TRIAGE_IDENTITY_MISMATCH",
            "identity": identity,
            "path": str(entry.get("path")),
            "source_session": source_session,
        }
    if source_session != session:
        return {
            "status": BLOCKED_BY_STALE_TRIAGE_DEPENDENCY,
            "reason_code": "STALE_TRIAGE_SOURCE_SESSION_MISMATCH",
            "identity": identity,
            "path": str(entry.get("path")),
            "source_session": source_session,
        }
    return {
        "status": EXACT_SESSION_CLEAN,
        "reason_code": None,
        "identity": identity,
        "path": str(entry.get("path")),
        "source_session": source_session,
    }


def triage_identity_session(registry: Mapping[str, Any], identity: str | None) -> str | None:
    if not identity:
        return None
    for session, lock in (registry.get("completed_sessions") or {}).items():
        if isinstance(lock, Mapping) and (lock.get("frozen_input_identities") or {}).get("triage") == identity:
            return str(session)
    for session, selection in (registry.get("sessions") or {}).items():
        if isinstance(selection, Mapping) and (selection.get("triage") or {}).get("artifact_identity") == identity:
            return str(session)
    return None


def evaluate_canonical_daily_producer(root: Path, session: str, *, now: datetime | None = None) -> dict[str, Any]:
    """Evaluate canonical eligibility. Does not write canonical producer outputs."""
    now = now or vn_now()
    registry = load_registry(root)
    triage = session_triage_status(root, session, registry)
    result = {
        "canonical_daily_producer_status": "BLOCKED",
        "canonical_refusal": None,
        "root_blocker": "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE",
        "current_session_analysis_still_available": True,
        "triage": triage,
        "fake_canonical_outputs_written": False,
    }
    try:
        completed_session_gate(registry, session, now=now)
    except DailyProducerError as exc:
        text = str(exc)
        result["canonical_refusal"] = text if text.startswith("REFUSE_COMPLETED_SESSION_RUN:") else f"REFUSE_COMPLETED_SESSION_RUN:{text}"
        if triage["status"] != EXACT_SESSION_CLEAN:
            result["root_blocker"] = "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE"
        else:
            result["root_blocker"] = str(exc).split(":")[0]
        return result
    if triage["status"] != EXACT_SESSION_CLEAN:
        result["canonical_refusal"] = "REFUSE_COMPLETED_SESSION_RUN:REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE"
        result["root_blocker"] = "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE"
        return result
    result["canonical_daily_producer_status"] = "ELIGIBLE_NOT_EXECUTED_BY_LEVEL2"
    result["canonical_refusal"] = None
    result["root_blocker"] = None
    return result


def _component(
    *,
    component_id: str,
    path: Path | None,
    root: Path,
    payload: Mapping[str, Any] | None,
    status: str,
    dependency_status: str,
    source_session: str | None,
    allowed_claims: list[str],
    blocked_claims: list[str],
    reason_codes: list[str],
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    row = {
        "component_id": component_id,
        "artifact_path": _rel(root, path) if path else None,
        "source_artifact_identity": _artifact_identity(payload),
        "source_session_or_as_of": source_session or _artifact_session(payload),
        "exact_session_vs_reusable_context_status": status,
        "dependency_status": dependency_status,
        "allowed_claims": list(allowed_claims),
        "blocked_claims": list(blocked_claims),
        "reason_codes": list(reason_codes),
        "advertised_as_exact_session_clean": status == EXACT_SESSION_CLEAN,
        "artifact_present": bool(path and path.is_file()),
    }
    if extra:
        row.update(extra)
    return row


def classify_level2_components(root: Path, session: str) -> dict[str, Any]:
    """Classify retained artifacts from identities and as-of fields, not directory names."""
    registry = load_registry(root)
    paths = session_artifact_paths(root, session)
    triage = session_triage_status(root, session, registry)
    loaded = {name: _load(path) for name, path in paths.items()}

    named_triage = loaded.get("named_20260824_triage")
    named_triage_identity = _artifact_identity(named_triage)
    named_triage_session = _artifact_session(named_triage)
    stale_triage_used = None
    scenario = loaded.get("scenario")
    scenario_triage_id = None
    if isinstance(scenario, Mapping):
        scenario_triage_id = (_source_identities(scenario) or {}).get("triage")
        if isinstance(scenario_triage_id, str):
            mapped = triage_identity_session(registry, scenario_triage_id)
            file_session = named_triage_session if scenario_triage_id == named_triage_identity else mapped
            if (mapped or file_session) and (mapped or file_session) != session:
                stale_triage_used = {
                    "identity": scenario_triage_id,
                    "source_session": mapped or file_session,
                    "loaded_from_named_20260824_file": scenario_triage_id == named_triage_identity,
                    "named_file_path": _rel(root, paths["named_20260824_triage"]) if named_triage_identity else None,
                    "reason_code": "STALE_TRIAGE_SOURCE_SESSION_MISMATCH",
                }

    scenario_blocked = triage["status"] != EXACT_SESSION_CLEAN or bool(stale_triage_used)
    strategy = loaded.get("strategy")
    opportunity = loaded.get("opportunity_prioritization")
    packet = loaded.get("decision_packet")
    strategy_blocked = scenario_blocked
    opportunity_blocked = scenario_blocked
    packet_blocked = scenario_blocked
    dashboard_blocked = scenario_blocked
    snapshot_identity = _artifact_identity(loaded.get("exact_session_snapshot"))

    exact_allowed = [
        "Exact-session closing prices, 1-day returns, and 20-session technical features where same-session coverage is proven.",
        "Market breadth descriptors computed only from same-session technical coverage.",
    ]
    tactical_allowed = [
        "Deterministic tactical entry_state and entry_action from watchlist_tactical_entry_classifier/v1.",
        "TACTICAL_CURRENT_SESSION_SIGNAL states BREAKOUT_READY, BASE_BUILDING, EARLY_REVERSAL_CANDIDATE, UPTREND_CONFIRMED and existing entry actions.",
    ]
    scenario_blocked_claims = [
        "Scenario conclusion as current-session clean",
        "Bear/Base/Bull as exact-session current research bound to same-session triage",
        "entry_relevant_90 validation set derived from same-session triage",
    ]
    strategy_blocked_claims = [
        "Strategy conclusion as current-session clean",
        "polymorphic strategy eligibility as an exact-session synthesis over scenario",
    ]
    opportunity_blocked_claims = [
        "FULL_OPPORTUNITY_PRIORITIZATION as current-session clean",
        "PRIORITY_NOW / SETUP_WATCH ranking as exact-session",
        "research priority derived from scenario-ready strategy lanes",
    ]
    packet_blocked_claims = [
        "Decision packet as current-session clean",
        "Cockpit/product projection of triage-dependent opportunity/scenario",
    ]

    components: list[dict[str, Any]] = []

    def _lineage_matches_snapshot(payload: Mapping[str, Any] | None) -> bool:
        if not snapshot_identity or not isinstance(payload, Mapping):
            return False
        sources = _source_identities(payload)
        candidates = payload.get("input_candidates") if isinstance(payload.get("input_candidates"), Mapping) else {}
        return snapshot_identity in {
            sources.get("p3f9b_snapshot_identity"),
            sources.get("snapshot_identity"),
            sources.get("current_price"),
            candidates.get("p3f9b_snapshot_identity"),
            candidates.get("snapshot_identity"),
        }

    def add_exact(component_id: str, key: str, allowed: list[str], extra: Mapping[str, Any] | None = None) -> None:
        payload = loaded.get(key)
        path = paths[key]
        present = isinstance(payload, Mapping)
        session_ok = present and (_artifact_session(payload) == session or _lineage_matches_snapshot(payload))
        status = EXACT_SESSION_CLEAN if present and session_ok else UNAVAILABLE_REQUIRED_INPUT if not present else VALID_PRIOR_CONTEXT_REUSE
        reason = [] if status == EXACT_SESSION_CLEAN else (["ARTIFACT_MISSING"] if not present else ["SOURCE_SESSION_NOT_TARGET"])
        components.append(_component(
            component_id=component_id, path=path, root=root, payload=payload,
            status=status if present else UNAVAILABLE_REQUIRED_INPUT,
            dependency_status="INDEPENDENT_OF_TRIAGE" if present else "MISSING",
            source_session=_artifact_session(payload) or (session if status == EXACT_SESSION_CLEAN else None),
            allowed_claims=allowed if status == EXACT_SESSION_CLEAN else [],
            blocked_claims=[] if status == EXACT_SESSION_CLEAN else ["Not advertised as exact-session clean"],
            reason_codes=reason,
            extra=extra,
        ))

    add_exact("exact_session_market_snapshot", "exact_session_snapshot", exact_allowed)
    add_exact("breadth_foundation", "breadth_foundation", exact_allowed)
    add_exact("universe_resolution", "universe_resolution", exact_allowed)
    add_exact("liquidity_research", "liquidity_research", [
        "Current-session liquidity research dispositions; not qualified liquidity or sizing authority."
    ])
    add_exact("technical_recovery", "technical_recovery", [
        "Same-session technical-history recovery for the target session. Baseline used for candidate selection may be prior descriptive context."
    ], extra={"baseline_research_artifact_identity": (_source_identities(loaded.get("technical_recovery")) or {}).get("baseline_research_artifact_identity")})
    add_exact("descriptive_research", "descriptive_research", exact_allowed)
    add_exact("screening_foundation", "screening_foundation", [
        "Deterministic current-session screening foundation over same-session descriptive research."
    ])
    add_exact("tactical_classifier", "tactical_classifier", tactical_allowed)
    add_exact("corporate_intelligence", "corporate_intelligence", [
        "Current-session corporate intelligence records; event freshness remains per-record."
    ])
    add_exact("valuation", "valuation", [
        "Current-session valuation input context. Strict authoritative valuation remains blocked; shadow proxy is not target-price authority."
    ])
    add_exact("sector_leadership", "sector_leadership", [
        "Current-session market/sector leadership context. Official-universe membership is current-as-of-build, not session-locked."
    ])
    add_exact("peer_relative", "peer_relative", [
        "Current-session sector-aware relative research over tactical/descriptive/fundamental/valuation inputs."
    ])
    add_exact("technical_coverage_disposition", "technical_coverage_disposition", [
        "Same-session technical coverage disposition diagnostic."
    ])

    def add_prior(component_id: str, key: str, allowed: list[str], reason: str) -> None:
        payload = loaded.get(key)
        components.append(_component(
            component_id=component_id, path=paths[key], root=root, payload=payload,
            status=VALID_PRIOR_CONTEXT_REUSE if payload else UNAVAILABLE_REQUIRED_INPUT,
            dependency_status="INDEPENDENT_OF_TRIAGE",
            source_session=_artifact_session(payload),
            allowed_claims=allowed if payload else [],
            blocked_claims=["Not an exact-session current-market claim"] if payload else ["Artifact missing"],
            reason_codes=[reason] if payload else ["ARTIFACT_MISSING"],
        ))

    add_prior("fundamental_research", "fundamental", [
        "Retained/undated fundamental context. Producer policy is REUSE_HISTORICAL_CONTEXT."
    ], "REUSE_HISTORICAL_CONTEXT")
    add_prior("official_market_universe", "official_universe", [
        "Official current exchange-presence universe; current as of build, not session-locked."
    ], "ACCEPTED_CURRENT_ASOF_BUILD_NOT_SESSION_LOCKED")
    add_prior("official_event_context", "official_event_context", [
        "Official event context retained as current-as-of-build, not session-locked."
    ], "ACCEPTED_CURRENT_ASOF_BUILD_NOT_SESSION_LOCKED")
    add_prior("catalyst_context", "catalyst", [
        "Earlier retained catalyst context. Accepted degraded by the daily-session contract."
    ], "ACCEPTED_DEGRADED_EARLIER_RETAINED_CATALYST_CONTEXT")
    add_prior("historical_research_context", "historical_context", [
        "Within-ticker retrospective historical context at its own as-of session."
    ], "VALID_PRIOR_AS_OF_CONTEXT")
    add_prior("financial_momentum_context", "financial_momentum", [
        "Financial momentum context at its own as-of financial/session stamp."
    ], "VALID_PRIOR_AS_OF_CONTEXT")
    add_prior("corporate_event_context", "corporate_event_context", [
        "Corporate event context at its own research_session."
    ], "VALID_PRIOR_AS_OF_CONTEXT")

    risk = loaded.get("risk_register")
    risk_contexts = _source_identities(risk) if risk else {}
    components.append(_component(
        component_id="risk_register", path=paths["risk_register"], root=root, payload=risk,
        status=EXACT_SESSION_CLEAN if risk else UNAVAILABLE_REQUIRED_INPUT,
        dependency_status="INDEPENDENT_OF_TRIAGE",
        source_session=session if risk else None,
        allowed_claims=[
            "Descriptive risk register over independent source_contexts. Source sessions are preserved independently. Not a numeric score, recommendation, or priority ranking."
        ] if risk else [],
        blocked_claims=["Not a substitute for blocked opportunity/scenario conclusions"] if risk else ["Artifact missing"],
        reason_codes=["MIXED_EXACT_SESSION_AND_VALID_PRIOR_SOURCE_CONTEXTS"] if risk else ["ARTIFACT_MISSING"],
        extra={"source_contexts": risk_contexts},
    ))

    def add_blocked(component_id: str, key: str, blocked_claims: list[str], payload: Mapping[str, Any] | None) -> None:
        reasons = ["REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE"]
        if stale_triage_used:
            reasons.append("STALE_TRIAGE_SOURCE_SESSION_MISMATCH")
        reasons.append(BLOCKED_BY_STALE_TRIAGE_DEPENDENCY)
        components.append(_component(
            component_id=component_id, path=paths[key], root=root, payload=payload,
            status=BLOCKED_BY_STALE_TRIAGE_DEPENDENCY,
            dependency_status=BLOCKED_BY_STALE_TRIAGE_DEPENDENCY,
            source_session=_artifact_session(payload),
            allowed_claims=[],
            blocked_claims=blocked_claims,
            reason_codes=reasons,
            extra={
                "retained_bytes_exist_but_not_current_session_clean": bool(payload),
                "stale_triage": stale_triage_used,
                "source_artifact_identities": _source_identities(payload),
            },
        ))

    if scenario_blocked:
        add_blocked("current_evidence_bound_scenario", "scenario", scenario_blocked_claims, scenario)
        add_blocked("polymorphic_current_strategy_classification", "strategy", strategy_blocked_claims, strategy)
        add_blocked("current_opportunity_prioritization", "opportunity_prioritization", opportunity_blocked_claims, opportunity)
        add_blocked("current_research_decision_packet", "decision_packet", packet_blocked_claims, packet)
        add_blocked("decision_packet_dashboard", "decision_packet_dashboard", packet_blocked_claims, loaded.get("decision_packet_dashboard"))
    else:
        add_exact("current_evidence_bound_scenario", "scenario", ["Exact-session evidence-bound scenario over same-session triage."])
        add_exact("polymorphic_current_strategy_classification", "strategy", ["Exact-session polymorphic strategy classification over same-session scenario."])
        add_exact("current_opportunity_prioritization", "opportunity_prioritization", ["Exact-session opportunity prioritization over same-session scenario/strategy/tactical inputs."])
        add_exact("current_research_decision_packet", "decision_packet", ["Exact-session decision packet over same-session opportunity/scenario."])
        add_exact("decision_packet_dashboard", "decision_packet_dashboard", ["Dashboard/product projection of the exact-session decision packet."])

    components.append(_component(
        component_id="full_universe_entry_candidate_triage",
        path=None if triage["path"] is None else root / triage["path"] if triage["path"] else None,
        root=root,
        payload=None,
        status=triage["status"],
        dependency_status=triage["status"],
        source_session=triage.get("source_session"),
        allowed_claims=[],
        blocked_claims=["Exact-session triage for this session", "Silent prior-day triage reuse"],
        reason_codes=[triage["reason_code"]] if triage.get("reason_code") else [],
        extra={"identity": triage.get("identity"), "registry_path": triage.get("path")},
    ))

    tactical_signal = build_tactical_current_session_signal(loaded.get("tactical_classifier"), session)
    return {
        "session": session,
        "triage": triage,
        "stale_triage_dependency_trace": {
            "required_triage_status": triage,
            "named_20260824_triage_file": {
                "path": _rel(root, paths["named_20260824_triage"]),
                "identity": named_triage_identity,
                "source_market_session": named_triage_session,
                "note": "Directory date is not session authority. This file's source_market_session is the as-of that matters.",
            },
            "scenario_triage_identity": scenario_triage_id,
            "stale_triage_used_by_scenario": stale_triage_used,
            "transitive_blocked": {
                "current_evidence_bound_scenario": scenario_blocked,
                "polymorphic_current_strategy_classification": strategy_blocked,
                "current_opportunity_prioritization": opportunity_blocked,
                "current_research_decision_packet": packet_blocked,
                "decision_packet_dashboard": dashboard_blocked,
            },
        },
        "components": components,
        "tactical_current_session_signal": tactical_signal,
        "loaded": loaded,
    }


def build_tactical_current_session_signal(tactical: Mapping[str, Any] | None, session: str) -> dict[str, Any]:
    if not isinstance(tactical, Mapping) or tactical.get("session") != session:
        return {
            "signal_class": "TACTICAL_CURRENT_SESSION_SIGNAL",
            "status": "UNAVAILABLE",
            "full_opportunity_prioritization": "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE",
        }
    records = tactical.get("records") or {}
    by_state: dict[str, list[str]] = {state: [] for state in TACTICAL_SIGNAL_STATES}
    for ticker, row in records.items():
        if not isinstance(row, Mapping):
            continue
        state = row.get("entry_state")
        if state in by_state:
            by_state[state].append(str(ticker))
    for state in by_state:
        by_state[state] = sorted(by_state[state])
    coverage = tactical.get("coverage") or {}
    return {
        "signal_class": "TACTICAL_CURRENT_SESSION_SIGNAL",
        "status": "AVAILABLE",
        "session": session,
        "source_artifact_identity": tactical.get("artifact_identity"),
        "full_opportunity_prioritization": "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE",
        "classified_count": coverage.get("classified_count"),
        "entry_state_counts": coverage.get("entry_state_counts") or {},
        "entry_action_counts": coverage.get("entry_action_counts") or {},
        "selective_tactical_states": {
            state: {"count": len(tickers), "tickers": tickers} for state, tickers in by_state.items()
        },
        "allowed_claims": [
            "Deterministic tactical entry states and entry actions from the current-session tactical classifier.",
            "MARKET RISK HIGH, BUT SELECTIVE TACTICAL OPPORTUNITIES EXIST is a current-session descriptive statement when breadth is defensive and selective tactical states exist.",
        ],
        "blocked_claims": [
            "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE",
            "No current-session strategy conclusion",
            "No current-session scenario conclusion",
            "No current-session priority ranking",
        ],
    }


def market_analysis_scope(classification: Mapping[str, Any]) -> dict[str, Any]:
    loaded = classification.get("loaded") or {}
    descriptive = loaded.get("descriptive_research") or {}
    breadth = descriptive.get("market_breadth") or {}
    signal = classification.get("tactical_current_session_signal") or {}
    selective = signal.get("selective_tactical_states") or {}
    selective_count = sum(int((row or {}).get("count") or 0) for row in selective.values())
    high_risk = (
        (breadth.get("momentum_descriptor") or {}).get("descriptor") == "MOMENTUM_BREADTH_NEGATIVE"
        or (breadth.get("decline_ratio") or 0) > (breadth.get("advance_ratio") or 0)
    )
    statement = None
    if signal.get("status") == "AVAILABLE" and high_risk and selective_count:
        statement = "MARKET RISK HIGH, BUT SELECTIVE TACTICAL OPPORTUNITIES EXIST"
    elif signal.get("status") == "AVAILABLE" and high_risk:
        statement = "MARKET RISK HIGH; SELECTIVE TACTICAL OPPORTUNITIES NOT ESTABLISHED"
    elif signal.get("status") == "AVAILABLE":
        statement = "SELECTIVE TACTICAL CURRENT-SESSION SIGNALS AVAILABLE"
    return {
        "statement": statement,
        "basis": "TACTICAL_CURRENT_SESSION_SIGNAL_PLUS_SAME_SESSION_BREADTH",
        "full_opportunity_prioritization": "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE",
        "scenario_conclusion": "UNAVAILABLE",
        "strategy_conclusion": "UNAVAILABLE",
        "market_breadth": {
            "session": breadth.get("session"),
            "advancing": breadth.get("advancing"),
            "declining": breadth.get("declining"),
            "unchanged": breadth.get("unchanged"),
            "advance_ratio": breadth.get("advance_ratio"),
            "decline_ratio": breadth.get("decline_ratio"),
            "breadth_descriptor": (breadth.get("breadth_descriptor") or {}).get("descriptor"),
            "momentum_descriptor": (breadth.get("momentum_descriptor") or {}).get("descriptor"),
            "same_session_technical_feature_available_count": breadth.get("same_session_technical_feature_available_count"),
            "observed_session_cohort": breadth.get("observed_session_cohort"),
            "current_active_equity_denominator": breadth.get("current_active_equity_denominator"),
        },
        "selective_tactical_counts": {state: (row or {}).get("count") for state, row in selective.items()},
    }


def _watchlist_rows(classification: Mapping[str, Any]) -> list[dict[str, Any]]:
    loaded = classification.get("loaded") or {}
    tactical = loaded.get("tactical_classifier") or {}
    descriptive = loaded.get("descriptive_research") or {}
    t_records = tactical.get("records") or {}
    d_records = descriptive.get("records") or {}
    rows = []
    for ticker in WATCHLIST:
        t_row = t_records.get(ticker) or {}
        d_row = d_records.get(ticker) or {}
        values = ((d_row.get("technical_features") or {}).get("values") or {})
        rows.append({
            "ticker": ticker,
            "close": values.get("close"),
            "return_1d": values.get("return_1d"),
            "entry_state": t_row.get("entry_state"),
            "entry_action": t_row.get("entry_action"),
        })
    return rows


def build_level2_manifest(
    root: Path,
    session: str,
    *,
    classification: Mapping[str, Any],
    canonical: Mapping[str, Any],
    resolution: Mapping[str, Any],
) -> dict[str, Any]:
    components = list(classification["components"])
    scope = market_analysis_scope(classification)
    signal = classification["tactical_current_session_signal"]
    return {
        "schema_version": "2.0.0",
        "package_version": CONTRACT_VERSION,
        "session": session,
        "session_resolution": resolution,
        "package_classification": PACKAGE_CLASSIFICATION,
        "canonical_daily_producer_status": "BLOCKED" if canonical.get("canonical_daily_producer_status") == "BLOCKED" else canonical.get("canonical_daily_producer_status"),
        "canonical_producer_status": {
            "status": "BLOCKED" if canonical.get("canonical_daily_producer_status") == "BLOCKED" else canonical.get("canonical_daily_producer_status"),
            "reason": canonical.get("canonical_refusal"),
            "root_blocker": canonical.get("root_blocker") or "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE",
            "blocker_explanation": "full_universe_entry_candidate_triage/v1 has no exact-session generator for this session. Prior-day triage reuse is not authorized. Canonical Daily Producer fails closed.",
            "current_session_analysis_still_available": True,
            "fake_canonical_outputs_written": False,
        },
        "stale_triage_dependency_trace": classification["stale_triage_dependency_trace"],
        "tactical_current_session_signal": {key: value for key, value in signal.items() if key != "selective_tactical_states"} | {
            "selective_tactical_states": {
                state: {"count": row["count"], "tickers": row["tickers"] if state != "UPTREND_CONFIRMED" else row["tickers"][:25], "tickers_truncated": state == "UPTREND_CONFIRMED"}
                for state, row in (signal.get("selective_tactical_states") or {}).items()
            }
        },
        "corrected_market_analysis_scope": scope,
        "components": components,
        "governed_claims": {
            "allowed_claims": [
                "Exact-session market snapshot, breadth, universe resolution, liquidity research, technical recovery, descriptive research, screening, tactical classifier, corporate intelligence, valuation context, sector leadership, and peer-relative research where identities prove target-session coherence.",
                "TACTICAL_CURRENT_SESSION_SIGNAL from the tactical classifier.",
                scope.get("statement") or "Current-session analysis still available without canonical Daily Producer.",
                "Prior-as-of fundamental/official-universe/catalyst/event/historical/financial contexts only under their existing reuse contracts.",
            ],
            "blocked_claims": [
                "Canonical Daily Producer success",
                "FULL_OPPORTUNITY_PRIORITIZATION as current-session clean",
                "Scenario conclusion as current-session clean",
                "Strategy conclusion as current-session clean",
                "Silent 2026-08-24 or 2026-08-21 triage reuse as exact-session 2026-08-25 triage",
                "Decision packet / cockpit as exact-session clean synthesis of blocked components",
            ],
            "prohibited_claims": [
                "No price targets or expected returns.",
                "No buy/sell/hold recommendations.",
                "No portfolio weighting or position sizing.",
                "No probabilistic predictions or bull/bear directional certainty.",
                "No unqualified liquidity or execution-capacity assertions.",
            ],
        },
    }


def build_level2_brief(session: str, manifest: Mapping[str, Any], classification: Mapping[str, Any]) -> str:
    canonical = manifest["canonical_producer_status"]
    scope = manifest["corrected_market_analysis_scope"]
    breadth = scope.get("market_breadth") or {}
    signal = classification.get("tactical_current_session_signal") or {}
    selective = signal.get("selective_tactical_states") or {}
    watch = _watchlist_rows(classification)
    clean = [c for c in manifest["components"] if c["exact_session_vs_reusable_context_status"] == EXACT_SESSION_CLEAN]
    prior = [c for c in manifest["components"] if c["exact_session_vs_reusable_context_status"] == VALID_PRIOR_CONTEXT_REUSE]
    blocked = [c for c in manifest["components"] if c["exact_session_vs_reusable_context_status"] in {BLOCKED_BY_STALE_TRIAGE_DEPENDENCY, UNAVAILABLE_REQUIRED_INPUT}]
    lines = [
        f"# Stock Lookup — Session {session} Level-2 Package Brief",
        "",
        f"SESSION {session}",
        "CANONICAL DAILY PRODUCER: BLOCKED" if canonical.get("status") == "BLOCKED" else f"CANONICAL DAILY PRODUCER: {canonical.get('status')}",
        f"BLOCKER: {canonical.get('root_blocker') or 'REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE'}",
        "CURRENT-SESSION ANALYSIS STILL AVAILABLE: YES",
        "TACTICAL_CURRENT_SESSION_SIGNAL: AVAILABLE" if signal.get("status") == "AVAILABLE" else "TACTICAL_CURRENT_SESSION_SIGNAL: UNAVAILABLE",
        "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE",
        "",
        "## Operational status",
        "",
        "Canonical Daily Producer did not succeed. Missing exact-session triage is a required-input blocker.",
        "Prior-day triage was not authorized as a substitute. Dependent scenario, strategy, opportunity-prioritization,",
        "decision-packet, and dashboard outputs are not advertised as current-session clean.",
        "Independent current-session components remain usable.",
        "",
        f"**Corrected market-analysis scope:** {scope.get('statement') or 'Current-session analysis available; opportunity prioritization unavailable.'}",
        "",
        "## CURRENT-SESSION CLEAN COMPONENTS",
        "",
    ]
    for row in clean:
        lines.append(f"- `{row['component_id']}` identity `{row['source_artifact_identity']}` as-of `{row['source_session_or_as_of']}` path `{row['artifact_path']}`")
        for claim in row.get("allowed_claims") or []:
            lines.append(f"  - allowed: {claim}")
    lines += ["", "## PRIOR-AS-OF CONTEXT", ""]
    for row in prior:
        lines.append(f"- `{row['component_id']}` identity `{row['source_artifact_identity']}` as-of `{row['source_session_or_as_of']}` reasons `{','.join(row.get('reason_codes') or [])}`")
        for claim in row.get("allowed_claims") or []:
            lines.append(f"  - allowed as prior context: {claim}")
        for claim in row.get("blocked_claims") or []:
            lines.append(f"  - blocked: {claim}")
    lines += ["", "## UNAVAILABLE / TRIAGE-DEPENDENT COMPONENTS", ""]
    for row in blocked:
        lines.append(f"- `{row['component_id']}` status `{row['exact_session_vs_reusable_context_status']}` identity `{row['source_artifact_identity']}`")
        for code in row.get("reason_codes") or []:
            lines.append(f"  - reason: {code}")
        for claim in row.get("blocked_claims") or []:
            lines.append(f"  - blocked claim: {claim}")
        extra = row.get("stale_triage")
        if extra:
            lines.append(f"  - stale triage identity `{extra.get('identity')}` source session `{extra.get('source_session')}`")
    lines += [
        "",
        "## Current-session market breadth",
        "",
        f"- Observed cohort: {breadth.get('observed_session_cohort')}",
        f"- Same-session technical covered: {breadth.get('same_session_technical_feature_available_count')}",
        f"- Advancing / declining / unchanged: {breadth.get('advancing')} / {breadth.get('declining')} / {breadth.get('unchanged')}",
        f"- Breadth descriptor: `{breadth.get('breadth_descriptor')}`",
        f"- Momentum descriptor: `{breadth.get('momentum_descriptor')}`",
        "",
        "## TACTICAL_CURRENT_SESSION_SIGNAL",
        "",
        "These states come from the current-session tactical classifier. They are not opportunity priority ranks.",
        "",
    ]
    for state in TACTICAL_SIGNAL_STATES:
        row = selective.get(state) or {}
        tickers = row.get("tickers") or []
        shown = ", ".join(f"`{t}`" for t in (tickers if state != "UPTREND_CONFIRMED" else tickers[:20]))
        more = "" if state != "UPTREND_CONFIRMED" or len(tickers) <= 20 else f" (+{len(tickers) - 20} more)"
        lines.append(f"- `{state}` count {row.get('count', 0)}: {shown}{more}")
    lines += [
        "",
        f"- Entry action counts: `{json.dumps(signal.get('entry_action_counts') or {}, sort_keys=True)}`",
        "",
        "## Watchlist tactical states (not priority ranks)",
        "",
        "| Ticker | Close | 1D return | Tactical state | Entry action |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in watch:
        ret = row.get("return_1d")
        ret_s = "" if ret is None else f"{ret:.4f}"
        close = row.get("close")
        close_s = "" if close is None else str(close)
        lines.append(f"| `{row['ticker']}` | {close_s} | {ret_s} | `{row.get('entry_state')}` | `{row.get('entry_action')}` |")
    lines += [
        "",
        "## Authority boundary",
        "",
        "- Canonical Daily Producer: BLOCKED.",
        "- No scenario, strategy, or opportunity-priority conclusion is current-session clean.",
        "- No recommendation, target, expected return, or sizing.",
        "",
    ]
    return "\n".join(lines) + "\n"


def package_dir(root: Path, session: str) -> Path:
    return root / "operations-review" / f"daily-session-{session}-level2-package"


def write_level2_package(root: Path, session: str, *, classification: Mapping[str, Any], canonical: Mapping[str, Any], resolution: Mapping[str, Any]) -> dict[str, Path]:
    pkg = package_dir(root, session)
    pkg.mkdir(parents=True, exist_ok=True)
    manifest = build_level2_manifest(root, session, classification=classification, canonical=canonical, resolution=resolution)
    brief = build_level2_brief(session, manifest, classification)
    manifest_path = pkg / "level2_session_manifest.json"
    brief_path = pkg / f"session_brief_{session.replace('-', '_')}.md"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    brief_path.write_text(brief, encoding="utf-8")
    return {"manifest": manifest_path, "brief": brief_path, "package_dir": pkg}


def run_cmd(execution_root: Path, cmd: list[str]) -> None:
    """Run a repository-relative tool from the Producer checkout.

    Level-2 artifacts can be redirected into an isolated canonical post-close
    attempt directory. That output location must never also become the cwd for
    the relative ``tools/...`` commands below.
    """
    print(f"--> {' '.join(cmd)}")
    run_observed_subprocess([sys.executable] + cmd, cwd=str(execution_root), check=True)


SUPPLEMENTAL_BLOCK_CONTRACT = "supplemental_provider_block/v1"
SUPPLEMENTAL_BLOCK_KIND_RUNTIME = "SUPPLEMENTAL_PROVIDER_RUNTIME_UNAVAILABLE"
SUPPLEMENTAL_BLOCK_KIND_QUALITY = "DNSE_QUALITY_LICENSE_NOT_QUALIFIED"


class SupplementalProviderBlocked(RuntimeError):
    """PROVIDER_RUNTIME_ISOLATION_V1 governed block: the session's DNSE evidence was retained but
    ordinary Daily may not continue -- either the supplemental provider runtime was unavailable
    (``kind == SUPPLEMENTAL_PROVIDER_RUNTIME_UNAVAILABLE``) or it ran and the DNSE quality license
    does not qualify (``kind == DNSE_QUALITY_LICENSE_NOT_QUALIFIED``, e.g. owner decision D2's
    ``UNASSESSED_NO_SECONDARY_OBSERVATION``). Deliberately not a ValueError, so no generic
    ValueError handler can absorb it."""

    def __init__(
        self, *, kind: str, session: str, runtime_state: Mapping[str, Any],
        quality_license: Mapping[str, Any] | None, diagnostic_path: Path,
    ):
        self.kind = kind
        self.session = session
        self.runtime_state = dict(runtime_state)
        self.quality_license = dict(quality_license) if quality_license else None
        self.diagnostic_path = diagnostic_path
        license_value = (self.quality_license or {}).get("license")
        super().__init__(
            f"{kind}:session={session}:provider_runtime_state={self.runtime_state.get('state')}"
            f":provider_runtime_reason={self.runtime_state.get('reason_code')}"
            f":dnse_quality_license={license_value}:diagnostic={diagnostic_path}"
        )


RECOVERY_REPLAY_OPERATING_MODE = "RECOVERY_REPLAY"


def is_recovery_replay_artifact(payload: Any) -> bool:
    """True when ``payload`` declares itself RECOVERY_REPLAY evidence (tools/run_recovery_replay.py).

    Such artifacts are retrospective reconstructions under isolated roots; they must never
    satisfy an ordinary-Daily reuse gate, post-close eligibility or M1 live acceptance."""
    if not isinstance(payload, Mapping):
        return False
    if payload.get("operating_mode") == RECOVERY_REPLAY_OPERATING_MODE:
        return True
    recovery = payload.get("recovery_replay")
    return isinstance(recovery, Mapping) or recovery is True


CORE_DAILY_QUALITY_CONTRACT = "dnse_core_daily_quality/v1"


def supplemental_runtime_launchable() -> bool:
    """Could the OPTIONAL_SUPPLEMENTAL runtime be launched now (policy allows + dedicated interpreter
    configured)? A non-spawning check: nothing is started, imported or contacted. Used only to decide
    that an existing DNSE-primary (unassessed) snapshot must not suppress a new quality/sentinel
    attempt once the supplemental runtime becomes available."""
    import os

    import provider_runtime_state as runtime_contract

    policy = runtime_contract.load_provider_policy()
    if not policy.allows_launch:
        return False
    interpreter, _ = runtime_contract.resolve_provider_interpreter(
        os.environ, core_executable=sys.executable, policy=policy,
    )
    return interpreter is not None


def requires_companion_evidence(snapshot: Any) -> bool:
    """Post-corrective (PROVIDER_RUNTIME_ISOLATION_V1 and later) snapshots always carry their quality
    axes and must have their companion multi-source evidence to be reusable."""
    if not isinstance(snapshot, Mapping):
        return False
    return (
        snapshot.get("companion_evidence_required") is True
        or "provider_runtime_state" in snapshot
        or "dnse_quality_license" in snapshot
    )


HISTORICAL_COMPATIBILITY_MODE = "HISTORICAL_REPLAY_LEGACY_COMPANIONLESS_SNAPSHOT"


def core_daily_reuse_refusal(
    snapshot: Any, evidence: Any, session: str | None, *, evidence_present: bool,
    degraded_recovery_mode: Any = None, launchable: bool | None = None,
    historical_compatibility: bool = False,
) -> str | None:
    """One shared reuse policy for an existing exact-session snapshot (None = reusable).

    * RECOVERY_REPLAY artifacts are never ordinary-Daily evidence.
    * Missing companion multi-source evidence (or evidence without a DNSE quality sentinel) is
      refused -- absence is never "trusted", however legacy the snapshot looks. The ONLY exception is
      ``historical_compatibility=True`` (``HISTORICAL_COMPATIBILITY_MODE``), which an explicit
      non-ordinary diagnostic/historical replay may pass for a genuinely pre-V1 snapshot (one that
      carries none of the post-corrective quality fields). Ordinary Daily never passes it, and a
      post-corrective or RECOVERY_REPLAY artifact is refused even then.
    * The DNSE quality license is re-derived from the retained evidence (never a stored label) and
      must satisfy ``qualifies_for_core_daily``.
    * A DNSE-primary (UNASSESSED_SUPPLEMENTAL_RUNTIME_UNAVAILABLE) snapshot is not reused once the
      supplemental runtime is launchable: OHLC reuse must not suppress a new quality/corroboration
      attempt.
    """
    from stocklookup_core.evidence.multi_source_market_evidence_contract import (
        DNSE_PRIMARY_UNCORROBORATED_LICENSES, dnse_quality_license,
    )

    if is_recovery_replay_artifact(snapshot) or is_recovery_replay_artifact(evidence):
        return "RECOVERY_REPLAY_ARTIFACT_NOT_ORDINARY_DAILY"
    legacy_allowed = historical_compatibility and not requires_companion_evidence(snapshot)
    if not evidence_present:
        return None if legacy_allowed else "COMPANION_EVIDENCE_MISSING"
    if not isinstance(evidence, Mapping):
        return "COMPANION_EVIDENCE_UNREADABLE"
    if session is not None and evidence.get("target_session") not in (None, session):
        return "COMPANION_EVIDENCE_SESSION_MISMATCH"
    if not isinstance(evidence.get("dnse_quality_sentinel"), Mapping):
        return None if legacy_allowed else "COMPANION_EVIDENCE_HAS_NO_QUALITY_SENTINEL"
    license_ = dnse_quality_license(evidence, degraded_recovery_mode=degraded_recovery_mode)
    if not license_["qualifies_for_core_daily"]:
        return "DNSE_QUALITY_LICENSE_NOT_CORE_DAILY_QUALIFIED:" + str(license_["license"])
    if license_["license"] in DNSE_PRIMARY_UNCORROBORATED_LICENSES:
        if launchable is None:
            launchable = supplemental_runtime_launchable()
        if launchable:
            return "SUPPLEMENTAL_RUNTIME_NOW_LAUNCHABLE_QUALITY_REEVALUATION_REQUIRED"
    return None


def _canonical_snapshot_gate_satisfied(
    snapshot_path: Path, evidence_path: Path, session: str | None = None, *, historical_compatibility: bool = False,
) -> bool:
    """Is an existing on-disk canonical exact-session snapshot safe to reuse unconditionally?

    Corrective fix for the P0 idempotency-escape defect: the OLD ensure_exact_session_snapshot
    wrote the canonical projection before ever checking DNSE provider-health, so a rerun that
    merely found the file present would reuse a possibly-degraded-and-never-verified snapshot
    with no re-verification at all. This function makes that reuse decision explicit by loading
    the sibling multi-source evidence artifact and re-deriving its DNSE quality license against the
    snapshot's OWN self-declared ``degraded_provider_recovery`` marker -- see
    ``core_daily_reuse_refusal`` for the full policy (2026-09-26: Core-Daily proceed predicate,
    mandatory companion evidence for post-corrective snapshots, RECOVERY_REPLAY refusal, and
    re-evaluation once the supplemental runtime becomes launchable).
    """
    try:
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        snapshot = None
    evidence_present = evidence_path.is_file()
    evidence: Any = None
    if evidence_present:
        try:
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            evidence = None
        if snapshot is None:
            return False
    recovery = snapshot.get("degraded_provider_recovery") if isinstance(snapshot, Mapping) else None
    marker = recovery.get("mode") if isinstance(recovery, Mapping) else None
    return core_daily_reuse_refusal(
        snapshot, evidence, session, evidence_present=evidence_present, degraded_recovery_mode=marker,
        historical_compatibility=historical_compatibility,
    ) is None


def _write_supplemental_block(
    path: Path, *, kind: str, session: str, dnse_snapshot: Mapping[str, Any], runtime_state: Mapping[str, Any],
    quality_license: Mapping[str, Any] | None, evidence: Mapping[str, Any] | None,
) -> None:
    """Write-once governed-block diagnostic. Never a reusable canonical snapshot: it lives at its
    own path, and the canonical projection/evidence files are not written for a blocked run."""
    diagnostic = {
        "schema_version": "1.0.0",
        "contract_version": SUPPLEMENTAL_BLOCK_CONTRACT,
        "artifact_type": "SUPPLEMENTAL_PROVIDER_GOVERNED_BLOCK",
        "block_kind": kind,
        "target_session": session,
        "requested_at": dnse_snapshot.get("requested_at"),
        "dnse_source_snapshot_identity": dnse_snapshot.get("snapshot_identity"),
        "dnse_raw_evidence_status": "RETAINED_UNCHANGED_DNSE_ONLY_SNAPSHOT",
        "provider_runtime": dict(runtime_state),
        "dnse_quality_license": dict(quality_license) if quality_license else None,
        "multi_source_evidence": dict(evidence) if evidence is not None else None,
        "ordinary_daily": "BLOCKED",
        "publication": "NOT_ATTEMPTED",
        "degraded_publication": "NOT_IMPLEMENTED_V1",
        "runtime_database_mutated": False,
    }
    diagnostic["block_sha256"] = stable_id(diagnostic)
    diagnostic["block_identity"] = f"supplemental_provider_block:{diagnostic['block_sha256']}"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(diagnostic, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def ensure_exact_session_snapshot(
    artifact_root: Path,
    session: str,
    runtime_root: Path,
    workers: int = 12,
    now: datetime | None = None,
    *,
    execution_root: Path | None = None,
    historical_compatibility: bool = False,
    progress_callback: Callable[[Mapping[str, Any]], None] | None = None,
) -> Path:
    """Idempotently acquire the resolved exact-session snapshot for ``session`` under
    ``artifact_root``.

    ``historical_compatibility`` is only for an explicit non-ordinary historical replay (see
    ``core_daily_reuse_refusal``); ordinary Daily never sets it.

    This is the exact-session acquisition boundary, extracted so a caller that only needs the
    snapshot itself (canonical_post_close_pipeline.acquire_and_materialize, in particular, so it
    can validate exact-session coverage before spending any liquidity or technical-recovery work)
    can call it directly without running the rest of materialize_independent_components.

    2026-09-03 MULTI_SOURCE_EXACT_SESSION_MARKET_EVIDENCE_AND_DAILY_RESILIENCE_V1: previously this
    ran the standalone DNSE-only P3F9B CLI tool as a subprocess and returned its output directly.
    A single thin/lagging DNSE day (17/1683 on 2026-09-03 -- see the same-day investigation this
    milestone's own brief cites) then stopped canonical Daily globally even though this project's
    own existing VCI/KBS acquisition capability (vn_stock_pipeline.py) could independently supply
    most of the same session. 2026-09-29 supersession: supplemental VCI/KBS acquisition is retired;
    the historical multi-source discussion below is provenance only. This function now runs the same DNSE acquisition in-process (Pass 1,
    byte-identical mva_exact_session_snapshot.materialize_snapshot() logic, unchanged), retains
    it unmodified as a standalone diagnostic artifact ("DNSE_PROVIDER_COVERAGE" -- see
    dnse_only_exact_session_snapshot key), then recovers only DNSE's own gaps through VCI/KBS via
    multi_source_exact_session_resolver.py (Passes 2-4; never re-queries a DNSE-resolved ticker;
    no concurrency against VCI/KBS -- see that module's own docstring) and writes the RESOLVED
    projection to this function's return path. The projected snapshot keeps the exact same
    "p3f9_exact_session_mva_snapshot/v2" shape/contract every existing Level-2/current-research
    tool already reads (assert_post_close_eligible, breadth foundation, universe status,
    liquidity research, technical recovery, descriptive research, valuation, tactical classifier,
    corporate intelligence, sector leadership) -- none of them change. Full multi-source evidence
    (which source supplied each recovered bar, corroboration/conflict, what was blocked) is
    retained separately -- see multi_source_market_evidence key.

    2026-09-04 MULTI_SOURCE_DAILY_DEGRADED_PROVIDER_AUTORECOVERY_AND_IDEMPOTENCY_CORRECTIVE_V1:
    a broadly degraded DNSE day (multi_source_exact_session_resolver.
    DNSE_HEALTH_BROAD_STALE_OR_INCOMPLETE_EOD) no longer stops here for an operator to re-run with
    an expanded scope -- resolve_exact_session_with_autorecovery keeps its small VCI+KBS health
    sentinel and recovers the remaining DNSE-exact names KBS-first, with VCI only when KBS is
    missing/failed/unusable, in the SAME call (see that function's own docstring). An existing
    on-disk snapshot is reused only when _canonical_snapshot_gate_satisfied confirms it was never
    subject to an unresolved degradation -- fixing the prior idempotency escape where a projection
    written before the (then operator-gated) sentinel check could be silently reused on rerun with
    no re-verification at all. Raises ValueError("P3F9B_EXISTING_SNAPSHOT_PROVIDER_HEALTH_GATE_
    UNRESOLVED:...") when an existing snapshot fails that check -- callers (canonical_post_close_
    pipeline.resolve_acquisition_root, in particular) must redirect to a fresh attempt root rather
    than call this function again on the same artifact_root; this function never overwrites,
    relabels, or mutates the untrusted existing bytes itself. Raises
    ValueError("P3F9B_ACQUIRED_SESSION_MISMATCH:...") if a freshly acquired snapshot's own resolved
    session does not exactly equal ``session``; no prior/latest substitution is ever silently
    accepted.
    """
    execution_root = execution_root or artifact_root
    paths = session_artifact_paths(artifact_root, session)
    from stocklookup_core.evidence.retained_evidence_catalog import guard_path, guard_acquisition, guard_registered_snapshots
    guard_registered_snapshots(execution_root, session, {"exact_session_snapshot"})
    guard_path(artifact_root, paths["exact_session_snapshot"], session_identity=session)
    p3f9b_snapshot = paths["exact_session_snapshot"]
    evidence_path = paths["multi_source_market_evidence"]
    if p3f9b_snapshot.exists():
        if not _canonical_snapshot_gate_satisfied(
            p3f9b_snapshot, evidence_path, session, historical_compatibility=historical_compatibility,
        ):
            raise ValueError(
                "P3F9B_EXISTING_SNAPSHOT_PROVIDER_HEALTH_GATE_UNRESOLVED:session=" + session
                + ":retained snapshot's companion evidence does not carry a DNSE quality license "
                  "that qualifies for ordinary Daily (e.g. an unresolved "
                  "DNSE_BROAD_STALE_OR_INCOMPLETE_EOD with no completed degraded-provider-recovery "
                  "marker, an unassessed/uncorroborated sentinel, missing companion evidence, a "
                  "RECOVERY_REPLAY artifact, or a DNSE-primary snapshot whose supplemental quality "
                  "evaluation is now possible) -- never reused as-is; caller must redirect to a fresh "
                  "attempt root."
            )
        retained = _load(p3f9b_snapshot) or {}
        _emit_progress(progress_callback, {
            "component": "DNSE exact-session", "subtask": "retained_snapshot_reuse",
            "progress_kind": "REQUESTS", "completed": retained.get("attempted_candidate_count"),
            "total": retained.get("attempted_candidate_count"),
            "qualified_count": retained.get("exact_session_observed_count"),
            "coverage_denominator": retained.get("candidate_count"), "status": "REUSED",
            "downloaded_bytes": None, "downloaded_bytes_reason": "PAYLOAD_BYTES_NOT_OBSERVABLE",
        })
        return p3f9b_snapshot
    import stocklookup_core.evidence.mva_exact_session_snapshot as snapshotter
    import stocklookup_core.evidence.multi_source_exact_session_resolver as resolver
    from stocklookup_core.acquisition.dnse_access import credentials_for_request
    from stocklookup_core.acquisition.dnse_secrets_env import ensure_credentials_loaded

    instant = now or vn_now()
    dnse_only_path = paths["dnse_only_exact_session_snapshot"]
    guard_registered_snapshots(execution_root, session, {"dnse_only_exact_session_snapshot"})
    guard_path(artifact_root, dnse_only_path, session_identity=session)
    if dnse_only_path.exists():
        # A prior attempt already completed Pass 1 and crashed/stopped before the resolved
        # projection was written; reuse it rather than spending a second live DNSE
        # acquisition -- this still satisfies "exactly one governed market-wide acquisition"
        # upstream (canonical_daily_operation.py counts calls to acquire_and_materialize, not
        # DNSE requests underneath it).
        dnse_snapshot = json.loads(dnse_only_path.read_text(encoding="utf-8"))
        _emit_progress(progress_callback, {
            "component": "DNSE exact-session", "subtask": "pass_1_reuse",
            "progress_kind": "REQUESTS", "completed": dnse_snapshot.get("attempted_candidate_count"),
            "total": dnse_snapshot.get("attempted_candidate_count"),
            "qualified_count": dnse_snapshot.get("exact_session_observed_count"),
            "coverage_denominator": dnse_snapshot.get("candidate_count"), "status": "REUSED",
            "downloaded_bytes": None, "downloaded_bytes_reason": "PAYLOAD_BYTES_NOT_OBSERVABLE",
        })
    else:
        guard_acquisition(execution_root, session)
        if execution_root.absolute() != artifact_root.absolute():
            guard_acquisition(artifact_root, session)
        candidates = snapshotter.canonical_candidates(runtime_root)
        status = ensure_credentials_loaded()
        creds = credentials_for_request()
        if not status.get("configured") or not creds:
            raise RuntimeError("DNSE_CREDENTIAL_INJECTION_REQUIRED")
        dnse_snapshot = snapshotter.materialize_snapshot(
            candidates=candidates, requested_at=instant, target_session=session,
            api_key=creds[0], api_secret=creds[1], workers=workers,
            **({"progress_callback": progress_callback} if progress_callback is not None else {}),
        )
        snapshotter.write_snapshot(dnse_snapshot, dnse_only_path)

    all_tickers = list(dnse_snapshot["records"])
    dnse_exact_tickers = [
        t for t in all_tickers
        if dnse_snapshot["records"][t].get("disposition") == "EXACT_SESSION_RETAINED"
    ]
    candidate_metadata = resolver.read_candidate_metadata(runtime_root, all_tickers)
    sentinel = resolver.select_sentinel_cohort(
        candidate_metadata=candidate_metadata, dnse_exact_tickers=dnse_exact_tickers,
    )

    # DAILY_ACTIVITY_AWARE_ADAPTIVE_GAP_RECOVERY_V1 (2026-09-04): fed Pass 1's own dnse_snapshot
    # only (never a resolved/recovered snapshot -- no circularity, see that module's docstring).
    # Degrades to "no filter" on any missing/stale/mismatched retained evidence -- never a hard
    # Daily dependency.
    import stocklookup_core.tactical.daily_recovery_eligibility_projection as eligibility_projection
    recovery_eligibility = eligibility_projection.project_recovery_eligibility(dnse_snapshot)
    eligible_set = eligibility_projection.recovery_eligible_ticker_set(recovery_eligibility)
    dnse_missing_tickers = [t for t in all_tickers if t not in set(dnse_exact_tickers)]
    recovery_eligible_missing_tickers = (
        [t for t in dnse_missing_tickers if t in eligible_set] if eligible_set is not None
        else dnse_missing_tickers
    )
    residual_sentinel = resolver.select_residual_gap_sentinel(
        recovery_eligible_missing_tickers=recovery_eligible_missing_tickers,
        dnse_snapshot=dnse_snapshot, candidate_metadata=candidate_metadata, target_session=session,
    )

    # The optional KBS/VCI family is retired. Preserve explicit NOT_ATTEMPTED observations
    # and DNSE_PRIMARY_UNCORROBORATED semantics without opening a worker/runtime.
    import provider_runtime_state as runtime_contract
    from stocklookup_core.evidence.multi_source_market_evidence_contract import dnse_quality_license

    block_path = paths["supplemental_provider_block"]
    runtime_state = runtime_contract.runtime_state_record(
        runtime_contract.SECURITY_REVIEW_BLOCKED, "OPTIONAL_SUPPLEMENTAL_PROVIDER_RETIRED",
        policy=runtime_contract.load_provider_policy(),
    )
    try:
        evidence, projected = resolver.resolve_exact_session_with_autorecovery(
            dnse_snapshot=dnse_snapshot, target_session=session, requested_at=dnse_snapshot["requested_at"],
            sentinel_cohort=sentinel["tickers"],
            recovery_eligibility_projection=recovery_eligibility,
            residual_yield_sentinel_tickers=residual_sentinel["tickers"],
            fetch_single_source=None,
            supplemental_runtime_state=runtime_state,
        )
    except resolver.DailyRecoveryRuntimeBudgetExceeded as exc:
        # Preserve the deterministic throughput/timeout/retry diagnostic while refusing to
        # write a partially resolved canonical snapshot.  The file is write-once for the same
        # attempt root, matching the existing immutable Daily artifact discipline.
        diagnostic = {
            "schema_version": "1.0.0",
            "contract_version": "daily_multi_source_recovery_runtime_budget_abort/v1",
            "artifact_type": "MULTI_SOURCE_RECOVERY_RUNTIME_BUDGET_ABORT",
            "target_session": session,
            "requested_at": dnse_snapshot.get("requested_at"),
            "dnse_source_snapshot_identity": dnse_snapshot.get("snapshot_identity"),
            "runtime_database_mutated": False,
            "reason": "DAILY_RECOVERY_RUNTIME_BUDGET_EXCEEDED",
            "throughput": exc.diagnostic,
        }
        diagnostic["abort_sha256"] = stable_id(diagnostic)
        diagnostic["abort_identity"] = f"daily_multi_source_recovery_runtime_budget_abort:{diagnostic['abort_sha256']}"
        abort_path = paths["multi_source_recovery_abort"]
        if not abort_path.exists():
            abort_path.parent.mkdir(parents=True, exist_ok=True)
            abort_path.write_text(
                json.dumps(diagnostic, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
        raise ValueError(
            "P3F9B_DAILY_RECOVERY_RUNTIME_BUDGET_EXCEEDED:session=" + session
            + f":projected_seconds={exc.diagnostic['projected_total_seconds']:.1f}"
            + f":budget_seconds={exc.diagnostic['runtime_budget_seconds']:.1f}"
            + f":diagnostic={abort_path}"
        ) from exc
    # No worker lifecycle exists: the supplemental provider was retired by design.
    # The runtime record is attached BEFORE the license is derived, so the license can refuse a
    # sentinel/runtime contradiction (see dnse_quality_license).
    evidence["provider_runtime"] = runtime_state
    quality_license = dnse_quality_license(evidence)
    evidence["dnse_quality_license"] = quality_license
    evidence.pop("evidence_sha256", None)
    evidence.pop("evidence_identity", None)
    evidence["evidence_sha256"] = stable_id(evidence)
    evidence["evidence_identity"] = f"multi_source_exact_session_market_evidence:{evidence['evidence_sha256']}"
    # 2026-09-26 DNSE-first rebaseline: an unavailable OPTIONAL_SUPPLEMENTAL runtime is no longer a
    # Daily-invalidating event by itself. The question here is only the Core-Daily proceed predicate
    # (``qualifies_for_core_daily``) -- UNASSESSED_SUPPLEMENTAL_RUNTIME_UNAVAILABLE proceeds on the
    # explicit DNSE_PRIMARY_UNCORROBORATED basis with ``dnse_values_corroborated = False``; D2's
    # UNASSESSED_NO_SECONDARY_OBSERVATION, DATA_QUALITY_FAILED and NOT_EVALUATED still block. A mid-operation worker failure (above) still blocks: its
    # partially attempted observations cannot honestly be restated as "not attempted".
    if not quality_license["qualifies_for_core_daily"]:
        kind = SUPPLEMENTAL_BLOCK_KIND_QUALITY
        _write_supplemental_block(
            block_path, kind=kind, session=session, dnse_snapshot=dnse_snapshot,
            runtime_state=runtime_state, quality_license=quality_license, evidence=evidence,
        )
        raise SupplementalProviderBlocked(
            kind=kind, session=session, runtime_state=runtime_state,
            quality_license=quality_license, diagnostic_path=block_path,
        )

    if not evidence_path.exists():
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text(
            json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8",
        )
    projected["provider_runtime_state"] = runtime_state.get("state")
    projected["dnse_quality_license"] = {
        "license": quality_license["license"],
        "qualifies_for_ordinary_daily": quality_license["qualifies_for_ordinary_daily"],
        "qualifies_for_core_daily": quality_license["qualifies_for_core_daily"],
        "dnse_values_corroborated": quality_license["dnse_values_corroborated"],
        "reason_code": quality_license["reason_code"],
        "core_daily_basis": quality_license["core_daily_basis"],
        "supplemental_capability_state": quality_license["supplemental_capability_state"],
    }
    # Post-corrective snapshots are reusable only together with this companion evidence file.
    projected["companion_evidence_required"] = True
    projected["core_daily_quality_contract"] = CORE_DAILY_QUALITY_CONTRACT
    if quality_license["supplemental_capability_state"] != "SUPPLEMENTAL_PROVIDER_RUNTIME_AVAILABLE":
        # Explicit, never silently healthy: every supplemental-dependent surface of this session
        # (KBS/VCI gap recovery, the DNSE quality sentinel, the residual-yield probe, degraded
        # recovery, technical-history recovery) stays NOT_ATTEMPTED / UNAVAILABLE.
        projected["supplemental_provider_capability"] = {
            "provider_family": runtime_contract.PROVIDER_FAMILY_VNSTOCK_KBS_VCI,
            "role": "OPTIONAL_SUPPLEMENTAL",
            "state": quality_license["supplemental_capability_state"],
            "provider_runtime_state": runtime_state.get("state"),
            "provider_runtime_reason_code": runtime_state.get("reason_code"),
            "dependent_surfaces": "NOT_ATTEMPTED_SUPPLEMENTAL_PROVIDER_RUNTIME_UNAVAILABLE",
            "dnse_corroboration": quality_license.get("dnse_corroboration"),
            "authority_effect": "NONE",
        }

    # DAILY_ACTIVITY_AWARE_ADAPTIVE_GAP_RECOVERY_V1 (2026-09-04): make the semantically-correct
    # current-equity/recovery-eligible coverage explicitly visible on the artifact itself, without
    # touching canonical_post_close_pipeline.MIN_EXACT_SESSION_COVERAGE_RATIO's own denominator
    # (that gate stays the raw-candidate acquisition-completeness safety check it always was --
    # see that module's _current_research_coverage for the reporting-only companion metric this
    # feeds). Ineligible tickers can never become EXACT_SESSION_RETAINED (never attempted), so
    # exact_session_observed_count already equals the eligible population's own exact count.
    current_equity_denominator = len(dnse_exact_tickers) + len(recovery_eligible_missing_tickers)
    current_equity_exact = projected.get("exact_session_observed_count", 0)
    projected["recovery_eligibility"] = {
        "available": recovery_eligibility.get("available"),
        "counts": recovery_eligibility.get("counts"),
        "source_evidence_identities": recovery_eligibility.get("source_evidence_identities"),
        "current_equity_denominator": current_equity_denominator,
        "current_equity_exact": current_equity_exact,
        "current_equity_coverage_ratio": (
            round(current_equity_exact / current_equity_denominator, 6) if current_equity_denominator else None
        ),
        "not_authoritative": True,
    }
    projected["residual_gap_sentinel_decision"] = evidence.get("residual_gap_sentinel")
    projected.pop("snapshot_sha256", None)
    projected.pop("snapshot_identity", None)
    projected["snapshot_sha256"] = stable_id(projected)
    projected["snapshot_identity"] = f"p3f9_exact_session_snapshot:{projected['snapshot_sha256']}"

    snapshotter.write_snapshot(projected, p3f9b_snapshot)
    if projected.get("resolved_completed_session") != session:
        raise ValueError(
            "P3F9B_ACQUIRED_SESSION_MISMATCH:requested=" + session
            + ":resolved=" + str(projected.get("resolved_completed_session"))
        )
    return p3f9b_snapshot


def _prior_completed_official_liquidity(
    retained_evidence_root: Path, session: str, *, registry_root: Path | None = None,
) -> Path | None:
    """Exact prior completed-session official path from the registry; never glob."""
    try:
        registry = load_registry(registry_root or retained_evidence_root)
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    prior = sorted(name for name in (registry.get("completed_sessions") or {}) if str(name) < session)
    for name in reversed(prior):
        path = session_artifact_paths(retained_evidence_root, name)["official_liquidity"]
        if path.is_file():
            return path
    return None


def build_from_retained_official_acquisition(
    artifact_root: Path,
    session: str,
    *,
    retained_evidence_root: Path,
    execution_root: Path,
) -> str | None:
    """Build this session's official artifact offline from a retained pre-close acquisition.

    The operator runner retained the raw HOSE responses (plan + probe ledger) before Daily in
    ``official-exchange-liquidity-acquisition-v1-<S>``. Daily makes no HTTP request: it runs the same
    runner's ``build`` with this attempt's own same-session DNSE batches and writes only the artifact
    into the attempt. Binding (and fail-closed evaluation) stays with the rollforward below. Returns the
    sidecar status, or None when nothing is retained for the session.
    """
    import daily_official_liquidity_rollforward as rollforward
    acquisition = rollforward.acquisition_dir(retained_evidence_root, session)
    paths = session_artifact_paths(artifact_root, session)
    dest = paths["official_liquidity"]
    batches = paths["liquidity_research"].parent / "batches"
    probe = acquisition / "probe"
    if dest.exists() or not ((probe / "request_ledger.jsonl").is_file() and (probe / "acquisition_plan.json").is_file()):
        return None
    status, error = "BUILT", None
    if not batches.is_dir():
        status, error = "NOT_BUILT", "SAME_SESSION_DNSE_BATCHES_MISSING"
    else:
        try:
            run_cmd(execution_root, [
                "tools/run_liquidity_market_wide_operationalization.py", "build", "--session", session,
                "--retained-root", str(Path(retained_evidence_root) / "operations-review"),
                "--output-dir", str(acquisition),
                "--universe", str(session_artifact_paths(retained_evidence_root, session)["official_universe"]),
                "--dnse-batches-dir", str(batches), "--artifact-dir", str(dest.parent),
            ])
        except Exception as exc:  # noqa: BLE001 -- the rollforward then records why nothing was bound
            status, error = "NOT_BUILT", f"{type(exc).__name__}: {exc}"[:300]
    dest.parent.mkdir(parents=True, exist_ok=True)
    (dest.parent / "acquisition_build_status.json").write_text(json.dumps({
        "target_session": session, "status": status, "error": error, "acquisition_dir": acquisition.name,
        "http_requests_made": 0,
    }, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return status


def materialize_official_liquidity_component(
    artifact_root: Path,
    session: str,
    *,
    retained_evidence_root: Path,
    execution_root: Path,
    allow_network: bool = False,
) -> dict[str, Any]:
    """Bind same-session official liquidity before Integrated Decision, fail closed otherwise.

    The governed official-universe input supplies request-routing only.  It is an
    accepted current-as-of-build source and does not turn a prior liquidity
    artifact into current-session authority or promote ``ACTIVE_UNIVERSE``.
    """
    import daily_official_liquidity_rollforward as rollforward
    prior = _prior_completed_official_liquidity(
        retained_evidence_root, session, registry_root=execution_root,
    )
    build_from_retained_official_acquisition(artifact_root, session, retained_evidence_root=retained_evidence_root,
                                             execution_root=execution_root)
    planning_universe = _load(session_artifact_paths(retained_evidence_root, session)["official_universe"])
    retained_series = rollforward.load_retained_series(None if prior is None else prior.parent)
    return rollforward.materialize_same_session_official_liquidity(
        session=session,
        artifact_root=artifact_root,
        retained_evidence_root=retained_evidence_root,
        allow_network=allow_network,
        prior_official_dir=None if prior is None else prior.parent,
        universe=planning_universe,
        retained_series=retained_series,
    )


def _materialize_liquidity_batches(
    execution_root: Path, p3f9b_snapshot: Path, liq_dir: Path, session: str, workers: int,
    progress_callback: Callable[[Mapping[str, Any]], None] | None,
) -> None:
    """Run existing deterministic liquidity batches while exposing only their work counters."""
    snapshot_data = json.loads(p3f9b_snapshot.read_text(encoding="utf-8"))
    num_candidates = len(snapshot_data.get("records", {}))
    num_batches = math.ceil(num_candidates / 100)
    _emit_progress(progress_callback, {
        "component": "Current liquidity", "subtask": "batch_materialization",
        "progress_kind": "BATCHES", "completed": 0, "total": num_batches,
        "candidate_denominator": num_candidates, "status": "BEGIN",
    })
    # Only the denominator is needed by the parent during the child. Keep the
    # decoded routing snapshot out of the subprocess overlap window.
    del snapshot_data
    run_cmd(execution_root, [
        "tools/run_market_wide_current_liquidity_research.py",
        "--universe-snapshot", str(p3f9b_snapshot), "--out-dir", str(liq_dir),
        "--session", session, "--all-batches", "--batch-size", "100", "--workers", str(workers),
    ])
    _emit_progress(progress_callback, {
        "component": "Current liquidity", "subtask": "batch_materialization",
        "progress_kind": "BATCHES", "completed": num_batches, "total": num_batches,
        "candidate_denominator": num_candidates, "status": "COMPLETED",
    })
    _emit_progress(progress_callback, {
        "component": "Current liquidity", "subtask": "consolidate",
        "progress_kind": "BATCHES", "completed": num_batches, "total": num_batches,
        "candidate_denominator": num_candidates, "status": "END",
    })


def materialize_independent_components(
    artifact_root: Path,
    session: str,
    runtime_root: Path,
    workers: int = 12,
    now: datetime | None = None,
    *,
    execution_root: Path | None = None,
    retained_evidence_root: Path | None = None,
    progress_callback: Callable[[Mapping[str, Any]], None] | None = None,
    corporate_inputs: Mapping[str, Any] | None = None,
) -> None:
    """Materialize a session into ``artifact_root`` using ``execution_root`` tools.

    Ordinary Level-2 callers omit ``execution_root`` and retain the historic
    one-root behaviour. Canonical post-close callers provide their isolated
    attempt output root plus the Producer checkout separately.
    """
    execution_root = execution_root or artifact_root
    retained_evidence_root = retained_evidence_root or execution_root
    paths = session_artifact_paths(artifact_root, session)
    retained_paths = session_artifact_paths(retained_evidence_root, session)
    bind_session_retained_paths(retained_paths, artifact_root=artifact_root,
                               authority_root=execution_root, session=session, corporate_inputs=corporate_inputs)
    p3f9b_snapshot = ensure_exact_session_snapshot(
        artifact_root, session, runtime_root, workers, now, execution_root=execution_root,
        **({"progress_callback": progress_callback} if progress_callback is not None else {}),
    )
    breadth_out = paths["breadth_foundation"]
    if not breadth_out.exists():
        qualification = retained_evidence_root / "operations-review" / "market-wide-current-research-universe-qualification-v1-20260823" / "market_wide_current_research_universe_artifact.json"
        run_cmd(execution_root, [
            "tools/build_current_market_universe_breadth_foundation.py",
            "--qualification-artifact", str(qualification),
            "--snapshot", str(p3f9b_snapshot), "--output", str(breadth_out),
        ])
    ur_out = paths["universe_resolution"]
    if not ur_out.exists():
        run_cmd(execution_root, [
            "tools/run_current_universe_status_and_session_coverage_resolution.py",
            "--breadth-foundation-artifact", str(breadth_out),
            "--p3f9b-snapshot", str(p3f9b_snapshot),
            "--output", str(ur_out),
        ])
    liq_out = paths["liquidity_research"]
    liq_dir = liq_out.parent
    if not liq_out.exists():
        _materialize_liquidity_batches(
            execution_root, p3f9b_snapshot, liq_dir, session, workers, progress_callback,
        )
    # Official HOSE liquidity is a sibling of descriptive DNSE liquidity: bind a
    # same-session artifact here, before Integrated Decision. Daily never crawls.
    try:
        materialize_official_liquidity_component(
            artifact_root, session,
            retained_evidence_root=retained_evidence_root,
            execution_root=execution_root,
            allow_network=False,
        )
    except Exception:  # noqa: BLE001 -- official refresh must not destroy Daily
        pass
    tech_out = paths["technical_recovery"]
    tech_dir = tech_out.parent
    baseline_desc = _prior_completed_descriptive(
        retained_evidence_root, session, registry_root=execution_root,
    )
    p3f9b_snapshot_identity = (_load(p3f9b_snapshot) or {}).get("snapshot_identity")
    # Use the same deterministic resolver the Integrated Decision consumer uses.  A new Daily
    # is allowed to generate the one explicit replacement only when no qualified retained input
    # exists; an already ambiguous set is never silently regenerated or selected between.
    try:
        technical_resolution = resolve_technical_recovery_artifact(
            artifact_root, session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
            authority_root=retained_evidence_root,
        )
        tech_out = technical_resolution["selected_path"]
    except TechnicalRecoveryArtifactResolutionError as exc:
        if exc.reason_code != "INVALID_TECHNICAL_RECOVERY_NO_QUALIFIED_REPLACEMENT":
            raise
        canonical_tech_out = paths["technical_recovery"]
        tech_out = _technical_recovery_revalidated_path(canonical_tech_out) if canonical_tech_out.exists() else canonical_tech_out
        if not tech_out.exists():
            run_cmd(execution_root, [
                "tools/run_market_wide_current_technical_coverage_scaleout.py",
                "--baseline", str(baseline_desc), "--snapshot", str(p3f9b_snapshot),
                "--out-dir", str(tech_out.parent), "--all",
            ])
        # A producer return is not itself proof of validity.  Re-enter the resolver so an invalid
        # or wrong-lineage replacement fails closed before descriptive research sees it.
        tech_out = resolve_technical_recovery_artifact(
            artifact_root, session, p3f9b_snapshot_identity=p3f9b_snapshot_identity,
            authority_root=retained_evidence_root,
        )["selected_path"]
    desc_out = paths["descriptive_research"]
    if not desc_out.exists():
        run_cmd(execution_root, [
            "tools/run_market_wide_current_descriptive_research.py",
            "--universe-resolution-artifact", str(ur_out), "--p3f9b-snapshot", str(p3f9b_snapshot),
            "--liquidity-artifact", str(liq_out), "--technical-history-recovery-artifact", str(tech_out),
            "--output", str(desc_out),
        ])
    screen_out = paths["screening_foundation"]
    if not screen_out.exists():
        run_cmd(execution_root, ["tools/run_current_market_screening_opportunity_comparison_foundation.py", "--source", str(desc_out), "--out", str(screen_out)])
    tactical_out = paths["tactical_classifier"]
    tactical_dir = tactical_out.parent
    # Completed session locks are immutable. Only a future, uncompleted construction
    # can mint a new fundamental projection from the qualified retained overlay.
    registry = _load(execution_root / "config/daily_research_session_input_registry.json") or {}
    completed = (registry.get("completed_sessions") or {}).get(session) or {}
    projected_path = session_fundamental_path(artifact_root, session)
    if completed.get("status") != "COMPLETED_RETAINED_EVIDENCE" and not projected_path.exists() and retained_paths["fundamental"].exists():
        from stocklookup_core.financial.financial_evidence_currency_refresh import load_public_official_fact_rows
        from stocklookup_core.financial.market_wide_current_fundamental_research import project_session
        from stocklookup_core.evidence.financial_evidence_currency_contract import PUBLIC_ARTIFACT_DIR
        from stocklookup_core.financial.official_income_prior_period_pairing import (
            load_prior_period_inputs, qualified_prior_inputs_at_cutoff,
        )
        baseline = _load(retained_paths["fundamental"])
        report_path = execution_root / PUBLIC_ARTIFACT_DIR / "cohort_report.json"
        cutoff = f"{session}T15:00:00+07:00"
        prior_inputs = qualified_prior_inputs_at_cutoff(load_prior_period_inputs(
            runtime_root=runtime_root, repo_root=execution_root,
            public_root=execution_root / PUBLIC_ARTIFACT_DIR), cutoff=cutoff)
        projection = project_session(baseline=baseline,
            official_rows=load_public_official_fact_rows(execution_root), session=session,
            cutoff=cutoff, cohort_report=_load(report_path),
            **({"prior_period_inputs": prior_inputs} if prior_inputs is not None else {}))
        projected_path.parent.mkdir(parents=True, exist_ok=True)
        projected_path.write_text(json.dumps(projection, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    if projected_path.exists() and completed.get("status") != "COMPLETED_RETAINED_EVIDENCE":
        retained_paths["fundamental"] = projected_path
    fundamental_retained = retained_paths["fundamental"]
    if not tactical_out.exists():
        run_cmd(execution_root, [
            "tools/run_watchlist_tactical_entry_classifier.py",
            "--descriptive-path", str(desc_out), "--screening-path", str(screen_out),
            "--fundamental-path", str(fundamental_retained), "--out-dir", str(tactical_dir),
        ])
    ci_out = paths["corporate_intelligence"]
    if not ci_out.exists():
        event_path = retained_paths["official_event_context"]
        event = _load(event_path)
        event_args = (["--official-event-context", str(event_path), "--expected-event-identity", event["artifact_identity"]]
                      if event and event.get("research_session") == session else [])
        run_cmd(execution_root, [
            "tools/run_market_wide_current_corporate_intelligence.py",
            "--session", session, "--descriptive", str(desc_out),
            "--fundamental", str(fundamental_retained), "--output", str(ci_out),
            "--evidence-root", str(retained_evidence_root), *event_args,
        ])
    val_out = paths["valuation"]
    val_dir = val_out.parent
    if not val_out.exists():
        run_cmd(execution_root, [
            "tools/derive_market_wide_current_valuation_input_scaleout.py",
            "--runtime-root", str(runtime_root), "--price", str(p3f9b_snapshot),
            "--expected-session", session,
            "--official-event-context", str(retained_paths["official_event_context"]),
            "--corporate-intelligence", str(ci_out),
            "--official-universe", str(retained_paths["official_universe"]),
            "--fundamental", str(fundamental_retained),
            "--output", str(val_out), "--report", str(val_dir / "market_wide_current_valuation_research_scaleout_report.json"),
        ])
    leadership_out = paths["sector_leadership"]
    official_u = retained_paths["official_universe"]
    if not leadership_out.exists():
        run_cmd(execution_root, [
            "tools/run_current_market_sector_leadership_context.py",
            "--current-descriptive-artifact", str(desc_out),
            "--current-screening-artifact", str(screen_out),
            "--current-official-universe-artifact", str(official_u),
            "--output", str(leadership_out),
        ])
    peer_out = paths["peer_relative"]
    if not peer_out.exists():
        run_cmd(execution_root, [
            "tools/run_sector_aware_relative_research.py",
            "--descriptive", str(desc_out), "--tactical", str(tactical_out),
            "--fundamental", str(fundamental_retained), "--valuation", str(val_out),
            "--output", str(peer_out),
        ])
    risk_out = paths["risk_register"]
    if not risk_out.exists():
        run_cmd(execution_root, [
            "tools/run_current_research_risk_register.py",
            "--leadership-context", str(leadership_out),
            "--valuation-context", str(val_out),
            "--output", str(risk_out),
        ])
    disp_out = paths["technical_coverage_disposition"]
    if not disp_out.exists():
        from stocklookup_core.evidence.same_session_technical_coverage_disposition import build as build_disp, content_identity as disp_id
        disp_art = build_disp(
            descriptive=json.loads(desc_out.read_text("utf-8")),
            official_universe=json.loads(official_u.read_text("utf-8")),
            p3f9b_snapshot=json.loads(p3f9b_snapshot.read_text("utf-8")),
            universe_status=json.loads(ur_out.read_text("utf-8")),
            tactical=json.loads(tactical_out.read_text("utf-8")),
            recovery=json.loads(tech_out.read_text("utf-8")),
        )
        disp_art.update(disp_id(disp_art))
        disp_out.parent.mkdir(parents=True, exist_ok=True)
        disp_out.write_text(json.dumps(disp_art, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def maybe_build_triage_dependent(
    artifact_root: Path,
    session: str,
    *,
    execution_root: Path | None = None,
    retained_evidence_root: Path | None = None,
    corporate_inputs: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build attempt outputs from selected artifacts and retained Producer inputs.

    ``artifact_root`` owns all session-specific output paths. ``execution_root``
    owns the registry and immutable retained inputs; defaults preserve existing
    non-canonical callers.
    """
    execution_root = execution_root or artifact_root
    retained_evidence_root = retained_evidence_root or execution_root
    paths = session_artifact_paths(artifact_root, session)
    retained_paths = session_artifact_paths(retained_evidence_root, session)
    bind_session_retained_paths(retained_paths, artifact_root=artifact_root,
                               authority_root=execution_root, session=session, corporate_inputs=corporate_inputs)
    if (
        not paths["session_triage"].exists()
        and paths["descriptive_research"].exists()
        and paths["screening_foundation"].exists()
        and paths["tactical_classifier"].exists()
    ):
        from stocklookup_core.decision.full_universe_entry_candidate_triage import build as build_triage, replay as replay_triage
        triage_art = build_triage(
            descriptive=json.loads(paths["descriptive_research"].read_text(encoding="utf-8")),
            screening=json.loads(paths["screening_foundation"].read_text(encoding="utf-8")),
            tactical=json.loads(paths["tactical_classifier"].read_text(encoding="utf-8")),
            fundamental=_load(retained_paths["fundamental"]),
            session=session,
        )
        replay_triage(triage_art)
        paths["session_triage"].parent.mkdir(parents=True, exist_ok=True)
        paths["session_triage"].write_text(json.dumps(triage_art, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    registry = load_registry(execution_root)
    triage = session_triage_status(execution_root, session, registry)
    generated_triage = False
    if triage["status"] != EXACT_SESSION_CLEAN:
        generated = _load(paths["session_triage"])
        if generated and generated.get("source_market_session") == session:
            generated_triage = True
            triage = {
                "status": EXACT_SESSION_CLEAN,
                "reason_code": None,
                "identity": generated.get("artifact_identity"),
                "path": _rel(artifact_root, paths["session_triage"]),
                "source_session": session,
            }
        else:
            return {"built": False, "reason": triage}
    if paths["scenario"].exists() and paths["strategy"].exists() and paths["opportunity_prioritization"].exists():
        return {"built": False, "reason": {"status": "ALREADY_PRESENT_EXACT_SESSION_TRIAGE"}}
    from stocklookup_core.decision.current_evidence_bound_scenario import build as build_scenario
    from stocklookup_core.evidence.polymorphic_current_strategy_classification import build as build_strategy
    from stocklookup_core.decision.current_opportunity_prioritization import build as build_opp, content_identity as opp_id
    triage_path = paths["session_triage"] if generated_triage else (
        execution_root / triage["path"] if triage.get("path") else paths["session_triage"]
    )
    triage_art = json.loads(triage_path.read_text(encoding="utf-8"))
    cat = _load(retained_paths["catalyst"])
    scenario_art = build_scenario(
        descriptive=json.loads(paths["descriptive_research"].read_text("utf-8")),
        tactical=json.loads(paths["tactical_classifier"].read_text("utf-8")),
        peer_relative=json.loads(paths["peer_relative"].read_text("utf-8")),
        fundamental=json.loads(retained_paths["fundamental"].read_text("utf-8")),
        valuation=json.loads(paths["valuation"].read_text("utf-8")),
        triage=triage_art,
        catalyst=cat,
        screening=json.loads(paths["screening_foundation"].read_text("utf-8")),
        corporate_intelligence=json.loads(paths["corporate_intelligence"].read_text("utf-8")),
    )
    paths["scenario"].parent.mkdir(parents=True, exist_ok=True)
    paths["scenario"].write_text(json.dumps(scenario_art, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    strategy_art = build_strategy(
        descriptive=json.loads(paths["descriptive_research"].read_text("utf-8")),
        tactical=json.loads(paths["tactical_classifier"].read_text("utf-8")),
        peer_relative=json.loads(paths["peer_relative"].read_text("utf-8")),
        fundamental=json.loads(retained_paths["fundamental"].read_text("utf-8")),
        valuation=json.loads(paths["valuation"].read_text("utf-8")),
        scenario=json.loads(paths["scenario"].read_text("utf-8")),
        corporate_intelligence=json.loads(paths["corporate_intelligence"].read_text("utf-8")),
    )
    paths["strategy"].parent.mkdir(parents=True, exist_ok=True)
    paths["strategy"].write_text(json.dumps(strategy_art, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    selected_event = _load(retained_paths["official_event_context"])
    if not selected_event or selected_event.get("research_session") != session:
        return {"built": False, "reason": {"status": "UNAVAILABLE_REQUIRED_INPUT", "reason_code": "EXACT_SESSION_EVENT_CONTEXT_UNAVAILABLE"}}
    opp_art = build_opp(
        official_universe=json.loads(retained_paths["official_universe"].read_text("utf-8")),
        screening=json.loads(paths["screening_foundation"].read_text("utf-8")),
        tactical=json.loads(paths["tactical_classifier"].read_text("utf-8")),
        strategy=json.loads(paths["strategy"].read_text("utf-8")),
        scenario=json.loads(paths["scenario"].read_text("utf-8")),
        fundamental=json.loads(retained_paths["fundamental"].read_text("utf-8")),
        peer=json.loads(paths["peer_relative"].read_text("utf-8")),
        event_context=selected_event,
        descriptive=json.loads(paths["descriptive_research"].read_text("utf-8")),
    )
    opp_art.update(opp_id(opp_art))
    paths["opportunity_prioritization"].parent.mkdir(parents=True, exist_ok=True)
    paths["opportunity_prioritization"].write_text(json.dumps(opp_art, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"built": True, "reason": triage}


def run_level2_package(
    root: Path,
    *,
    session: str | None,
    runtime_root: Path,
    workers: int = 12,
    now: datetime | None = None,
    acquire: bool = True,
) -> dict[str, Any]:
    resolution = resolve_level2_session(session, now=now)
    selected = resolution["session"]
    canonical = evaluate_canonical_daily_producer(root, selected, now=now)
    if acquire:
        materialize_independent_components(root, selected, runtime_root, workers=workers, now=now or vn_now())
        maybe_build_triage_dependent(root, selected)
    classification = classify_level2_components(root, selected)
    written = write_level2_package(root, selected, classification=classification, canonical=canonical, resolution=resolution)
    status = {
        "session": selected,
        "session_resolution": resolution,
        "canonical_daily_producer_status": "BLOCKED" if canonical.get("canonical_daily_producer_status") == "BLOCKED" else canonical.get("canonical_daily_producer_status"),
        "blocker": canonical.get("root_blocker"),
        "canonical_refusal": canonical.get("canonical_refusal"),
        "current_session_analysis_still_available": True,
        "tactical_current_session_signal": classification["tactical_current_session_signal"].get("status"),
        "full_opportunity_prioritization": (
            "AVAILABLE" if not classification["stale_triage_dependency_trace"]["transitive_blocked"]["current_opportunity_prioritization"]
            else "FULL_OPPORTUNITY_PRIORITIZATION_UNAVAILABLE"
        ),
        "level2_package": str(written["package_dir"]),
        "manifest": str(written["manifest"]),
        "brief": str(written["brief"]),
        "fake_canonical_outputs_written": False,
        "corrected_market_analysis_scope": classification and market_analysis_scope(classification),
    }
    return {"resolution": resolution, "canonical": canonical, "classification": classification, "written": written, "status": status}


def print_structured_status(status: Mapping[str, Any]) -> None:
    print(f"SESSION: {status['session']}")
    print(f"CANONICAL_DAILY_PRODUCER_STATUS: {status['canonical_daily_producer_status']}")
    print(f"BLOCKER: {status.get('blocker')}")
    print(f"CANONICAL_REFUSAL: {status.get('canonical_refusal')}")
    print(f"CURRENT_SESSION_ANALYSIS_STILL_AVAILABLE: YES")
    print(f"TACTICAL_CURRENT_SESSION_SIGNAL: {status.get('tactical_current_session_signal')}")
    print(f"FULL_OPPORTUNITY_PRIORITIZATION: {status.get('full_opportunity_prioritization')}")
    scope = status.get("corrected_market_analysis_scope") or {}
    print(f"MARKET_ANALYSIS_SCOPE: {scope.get('statement')}")
    print(f"LEVEL2_PACKAGE: {status.get('level2_package')}")
    print(f"FAKE_CANONICAL_OUTPUTS_WRITTEN: {status.get('fake_canonical_outputs_written')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Foreground Level-2 daily session package runner.")
    parser.add_argument(
        "--session",
        default=None,
        help="Target completed market session YYYY-MM-DD, or latest-completed. Omitted means latest-completed working-date resolution.",
    )
    parser.add_argument("--runtime-root", type=Path, default=None, help="Dashboard runtime root for governed acquisition reuse.")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--package-only", action="store_true", help="Classify and rewrite the Level-2 package from retained artifacts; do not acquire.")
    args = parser.parse_args(argv)
    root = ROOT_DEFAULT
    runtime_root = args.runtime_root or (root.parent / "dashboard-runtime")
    result = run_level2_package(
        root,
        session=args.session,
        runtime_root=runtime_root,
        workers=args.workers,
        acquire=not args.package_only,
    )
    print_structured_status(result["status"])
    return 0
