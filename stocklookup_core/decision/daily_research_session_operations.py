"""Foreground, retained-evidence daily research session operation.

The registry is an explicit identity selection boundary: no glob/latest discovery
is permitted.  Downstream peer, scenario, and daily-product artifacts are rebuilt
from that coherent selection rather than reusing a same-date but mismatched output.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Mapping

from stocklookup_core.decision.current_daily_decision_research_product import build as build_product, content_identity as product_identity, markdown
from stocklookup_core.decision.current_evidence_bound_scenario import build as build_scenario, content_identity as scenario_identity
from stocklookup_core.evidence.field_temporal_contract import stable_id
from stocklookup_core.research.market_wide_current_corporate_intelligence import prospective_context
from stocklookup_core.evidence.polymorphic_current_strategy_classification import build as build_strategy, content_identity as strategy_identity, prospective_context as strategy_prospective_context
from stocklookup_core.portfolio.current_portfolio_risk_envelope import build as build_portfolio_risk
from stocklookup_core.research.current_market_flow_positioning import prospective_context as flow_prospective_context
from stocklookup_core.evidence.current_macro_regime import session_context as macro_session_context
from stocklookup_core.decision.current_opportunity_prioritization import build as build_opportunity, content_identity as opportunity_identity
from stocklookup_core.decision.daily_opportunity_decision_queue import build as build_decision_queue, content_identity as decision_queue_identity, prospective_context as decision_queue_prospective_context
from stocklookup_core.research.prospective_research_learning import freeze_current_decision_surface
from stocklookup_core.research.sector_aware_relative_research import build as build_peer, content_identity as peer_identity
from stocklookup_core.decision.ai_research_session_delivery import (
    build_delivery, _integrated_delivery_inputs, _event_details_enabled,
)
from stocklookup_core.research.ai_handoff_source_freshness_matrix import build_source_freshness_matrix

CONTRACT_VERSION = "daily_research_session_operation/v1"
EVENT_CALENDAR_COMPANION = "event_calendar_evidence.json"
_EVENT_CALENDAR_SHA256 = "event_calendar_evidence_sha256"
REQUIRED = ("descriptive", "screening", "tactical", "triage", "fundamental", "valuation", "catalyst", "corporate_intelligence")
OPTIONAL = ("market_flow_positioning", "official_universe", "event_context")
QUEUE_OPTIONAL = ("official_universe", "event_context")
MODULE_ROOT = Path(__file__).resolve().parents[2]


def _canon(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _identity(value: Mapping[str, Any]) -> str:
    payload = copy.deepcopy(dict(value)); payload.pop("operation_identity", None)
    # The companion binds to this operation identity, which is fixed before delivery.
    payload.pop("sealed_outputs", None)
    return "daily_research_session_operation:" + stable_id(payload)


def _verify_event_calendar_companion(value: Any) -> Mapping[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    if value == {"timing_unavailable_reason": "EVENT_CALENDAR_INVALID", "artifact_identity": "EVENT_CALENDAR_INVALID"}:
        return value
    if value.get("contract_version") != "governed_calendar_evidence_at_cutoff/v1":
        return None
    from stocklookup_core.evidence import prospective_market_snapshot_contract as market
    expected = market.content_identity(value, kind="governed_calendar_evidence_at_cutoff")
    if any(value.get(k) != v for k, v in expected.items()):
        return None
    return value


def _event_calendar_cutoff(session: str) -> str:
    return session + "T23:59:59+07:00"


def _read_event_calendar_companion(
    operation_dir: Path, session: str, expected_identity: str,
    *, draft_identity: str | None = None, expected_digest: str | None = None,
) -> Mapping[str, Any] | None:
    try:
        raw = (operation_dir / EVENT_CALENDAR_COMPANION).read_bytes()
        if expected_digest is not None and hashlib.sha256(raw).hexdigest() != expected_digest:
            return None
        value = json.loads(raw)
        if (not isinstance(value, dict) or value.get("operation_identity") != expected_identity
                or value.get("market_session") != session
                or value.get("knowledge_cutoff") != _event_calendar_cutoff(session)
                or (draft_identity is not None and value.get("draft_operation_identity") != draft_identity)):
            return None
        calendar = _verify_event_calendar_companion(value.get("calendar"))
        if calendar is None or (calendar.get("artifact_identity") != "EVENT_CALENDAR_INVALID"
                                and calendar.get("knowledge_cutoff") != value["knowledge_cutoff"]):
            return None
        return calendar
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        return None


def read_sealed_event_calendar(
    operation_dir: Path, session: str, *, expected_identity: str | None = None,
) -> Mapping[str, Any] | None:
    """Read the sealed presentation evidence, or return None for a legacy operation."""
    manifest_path = operation_dir / "run_manifest.json"
    calendar_path = operation_dir / EVENT_CALENDAR_COMPANION
    if not _event_details_enabled(session) or not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("SEALED_EVENT_CALENDAR_COMPANION_INVALID") from exc
    outputs = manifest.get("sealed_outputs", {}) if isinstance(manifest, dict) else {}
    if isinstance(outputs, dict) and _EVENT_CALENDAR_SHA256 not in outputs and not calendar_path.exists():
        return None
    digest = outputs.get(_EVENT_CALENDAR_SHA256) if isinstance(outputs, dict) else None
    expected = expected_identity or "daily_research_session_operation:" + operation_dir.name
    if (not isinstance(digest, str) or not isinstance(manifest, dict)
            or manifest.get("market_session") != session or manifest.get("operation_identity") != expected
            or _identity(manifest) != expected):
        raise ValueError("SEALED_EVENT_CALENDAR_COMPANION_INVALID")
    calendar = _read_event_calendar_companion(operation_dir, session, expected, expected_digest=digest)
    if calendar is None:
        raise ValueError("SEALED_EVENT_CALENDAR_COMPANION_INVALID")
    return calendar


def _event_calendar_for_draft(output_root: Path, session: str, draft_identity: str) -> Mapping[str, Any] | None:
    session_dir = output_root / session
    manifests = sorted(path for path in session_dir.glob("*/run_manifest.json") if path.is_file())
    if manifests:
        return read_sealed_event_calendar(manifests[0].parent, session) if len(manifests) == 1 else None
    # The Brief changes the final identity. Recover a pending calendar only for the same draft.
    calendars = []
    for path in session_dir.glob("*/" + EVENT_CALENDAR_COMPANION):
        calendar = _read_event_calendar_companion(
            path.parent, session, "daily_research_session_operation:" + path.parent.name,
            draft_identity=draft_identity,
        )
        if calendar is not None:
            calendars.append(calendar)
    return calendars[0] if len(calendars) == 1 else None


def _write_pending_event_calendar(path: Path, value: Mapping[str, Any]) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".event-calendar-", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write((_canon(value) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        if (path.parent / "run_manifest.json").exists():
            raise ValueError("SEALED_EVENT_CALENDAR_COMPANION_IMMUTABLE")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def refuse_competing_sealed_operation(output_root: Path, session: str, operation_identity: str) -> None:
    """Reuse the one sealed operation identity, or stop before a second directory exists."""
    session_dir = output_root / session
    if not session_dir.is_dir():
        return
    manifests = sorted(path for path in session_dir.glob("*/run_manifest.json") if path.is_file())
    if not manifests:
        return
    if len(manifests) != 1:
        raise ValueError(f"SEALED_SESSION_OPERATION_AMBIGUOUS:{session}:{len(manifests)}")
    expected = "daily_research_session_operation:" + manifests[0].parent.name
    try:
        payload = json.loads(manifests[0].read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"SEALED_SESSION_OPERATION_UNREADABLE:{session}") from exc
    if (not isinstance(payload, dict) or payload.get("operation_identity") != expected
            or payload.get("market_session") != session):
        raise ValueError(f"SEALED_SESSION_OPERATION_INVALID:{session}")
    if operation_identity != expected:
        raise ValueError(f"SEALED_SESSION_OPERATION_IDENTITY_CONFLICT:{session}")


# Compatibility: retain one callable for existing frozen/pinned consumers.
from stocklookup_core.evidence.session_registry import load_registry


def selection_identities(selection: Mapping[str, Any]) -> dict[str, str]:
    identities: dict[str, str] = {}
    for name, entry in selection.items():
        if not isinstance(entry, Mapping) or not isinstance(entry.get("artifact_identity"), str):
            raise ValueError("SESSION_INPUT_REGISTRY_ENTRY_INVALID:" + str(name))
        identities[str(name)] = entry["artifact_identity"]
    return identities


def frozen_input_identities(registry: Mapping[str, Any], session: str) -> dict[str, str] | None:
    completed = (registry.get("completed_sessions") or {}).get(session)
    if not isinstance(completed, Mapping) or completed.get("status") != "COMPLETED_RETAINED_EVIDENCE":
        return None
    lock = completed.get("frozen_input_identities")
    if not isinstance(lock, Mapping) or not lock:
        raise ValueError("COMPLETED_SESSION_INPUT_LOCK_MISSING")
    identities: dict[str, str] = {}
    for name, value in lock.items():
        if not isinstance(value, str) or not value:
            raise ValueError("COMPLETED_SESSION_INPUT_LOCK_INVALID:" + str(name))
        identities[str(name)] = value
    return identities


def registered_session_selection(registry: Mapping[str, Any], session: str) -> Mapping[str, Any]:
    selection = (registry.get("sessions") or {}).get(session)
    if not isinstance(selection, Mapping):
        raise ValueError("SESSION_NOT_REGISTERED_EXPLICIT_INPUT_MANIFEST_REQUIRED")
    if not set(REQUIRED).issubset(selection) or not set(selection).issubset(set(REQUIRED) | set(OPTIONAL)):
        raise ValueError("SESSION_INPUT_REGISTRY_INCOMPLETE")
    return selection


def assert_completed_session_inputs_locked(registry: Mapping[str, Any], session: str, selection: Mapping[str, Any]) -> None:
    lock = frozen_input_identities(registry, session)
    if lock is None:
        return
    if selection_identities(selection) != lock:
        raise ValueError("COMPLETED_SESSION_INPUT_MUTATION_REJECTED")


def assert_inputs_match_registered_session(session: str, inputs: Mapping[str, Any], registry: Mapping[str, Any]) -> None:
    selection = registered_session_selection(registry, session)
    assert_completed_session_inputs_locked(registry, session, selection)
    used: dict[str, str] = {}
    for name, value in inputs.items():
        if not isinstance(value, Mapping) or not isinstance(value.get("artifact_identity"), str):
            raise ValueError("SESSION_INPUT_NOT_REGISTERED:" + str(name))
        used[str(name)] = value["artifact_identity"]
    if used != selection_identities(selection):
        raise ValueError("SESSION_INPUT_NOT_REGISTERED")


def optional_identities_from_selection(selection: Mapping[str, Any]) -> dict[str, str]:
    identities = selection_identities(selection)
    return {name: identities[name] for name in OPTIONAL if name in identities}


def optional_identities_from_manifest(manifest: Mapping[str, Any]) -> dict[str, str]:
    artifacts = manifest.get("input_artifacts") or {}
    used: dict[str, str] = {}
    if not isinstance(artifacts, Mapping):
        return used
    for name in OPTIONAL:
        entry = artifacts.get(name)
        if isinstance(entry, Mapping) and isinstance(entry.get("artifact_identity"), str):
            used[name] = entry["artifact_identity"]
    return used


def queue_optional_identities(queue: Mapping[str, Any]) -> dict[str, str]:
    used: dict[str, str] = {}
    records = queue.get("records") or {}
    if not isinstance(records, Mapping):
        return used
    for record in records.values():
        if not isinstance(record, Mapping):
            continue
        sources = record.get("source_input_identities") or {}
        if not isinstance(sources, Mapping):
            continue
        for name in QUEUE_OPTIONAL:
            identity = sources.get(name)
            if not isinstance(identity, str) or not identity:
                continue
            if name in used and used[name] != identity:
                raise ValueError("SESSION_QUEUE_OPTIONAL_INPUT_IDENTITY_CONFLICT:" + name)
            used[name] = identity
    return used


def assert_manifest_and_queue_match_registered_session(
    session: str,
    manifest: Mapping[str, Any],
    queue: Mapping[str, Any],
    registry: Mapping[str, Any],
) -> None:
    selection = registered_session_selection(registry, session)
    assert_completed_session_inputs_locked(registry, session, selection)
    registered_optional = optional_identities_from_selection(selection)
    if optional_identities_from_manifest(manifest) != registered_optional:
        raise ValueError("SESSION_MANIFEST_OPTIONAL_INPUT_MISMATCH")
    if "official_universe" not in registered_optional or "event_context" not in registered_optional:
        raise ValueError("SESSION_QUEUE_REQUIRES_REGISTERED_OFFICIAL_UNIVERSE_AND_EVENT_CONTEXT")
    queue_optional = queue_optional_identities(queue)
    for name in QUEUE_OPTIONAL:
        if queue_optional.get(name) != registered_optional[name]:
            raise ValueError("SESSION_QUEUE_OPTIONAL_INPUT_MISMATCH:" + name)


def resolve_inputs(root: Path, session: str, registry: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Mapping[str, Any]]]:
    selection = registered_session_selection(registry, session)
    assert_completed_session_inputs_locked(registry, session, selection)
    values: dict[str, Any] = {}; metadata: dict[str, Mapping[str, Any]] = {}
    for name in tuple(REQUIRED) + tuple(name for name in OPTIONAL if name in selection):
        entry = selection[name]
        if not isinstance(entry, Mapping) or not isinstance(entry.get("path"), str) or not isinstance(entry.get("artifact_identity"), str):
            raise ValueError("SESSION_INPUT_REGISTRY_ENTRY_INVALID:" + name)
        path = root / entry["path"]
        if path.stat().st_size > 16 * 1024**2:
            from stocklookup_core.evidence.record_artifact_loading import load_record_artifact
            value = load_record_artifact(path)
        else:
            value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("artifact_identity") != entry["artifact_identity"]:
            raise ValueError("SESSION_INPUT_IDENTITY_MISMATCH:" + name)
        values[name], metadata[name] = value, entry
    return values, metadata


def validate_coherence(inputs: Mapping[str, Any], session: str) -> dict[str, Any]:
    descriptive, screening, tactical, triage = (inputs[key] for key in ("descriptive", "screening", "tactical", "triage"))
    if descriptive.get("session") != session or screening.get("session") != session or tactical.get("session") != session or triage.get("source_market_session") != session:
        raise ValueError("SESSION_COHERENCE_MISMATCH")
    descriptive_id, screening_id = descriptive.get("artifact_identity"), screening.get("artifact_identity")
    if (screening.get("input_lineage") or {}).get("current_descriptive_artifact_identity") != descriptive_id:
        raise ValueError("SCREENING_DESCRIPTIVE_LINEAGE_MISMATCH")
    tactical_sources = tactical.get("source_artifacts") or {}
    if tactical_sources.get("descriptive") != descriptive_id or tactical_sources.get("screening") != screening_id:
        raise ValueError("TACTICAL_UPSTREAM_LINEAGE_MISMATCH")
    if inputs["valuation"].get("valuation_session") != session:
        raise ValueError("VALUATION_SESSION_MISMATCH")
    corporate = inputs["corporate_intelligence"]
    if corporate.get("contract_version") != "market_wide_current_corporate_intelligence/v1" or corporate.get("session") != session:
        raise ValueError("CORPORATE_INTELLIGENCE_SESSION_OR_CONTRACT_MISMATCH")
    if (corporate.get("source_artifact_identities") or {}).get("descriptive") != descriptive_id:
        raise ValueError("CORPORATE_INTELLIGENCE_DESCRIPTIVE_LINEAGE_MISMATCH")
    if set(corporate.get("records") or {}) != set(descriptive.get("records") or {}):
        raise ValueError("CORPORATE_INTELLIGENCE_UNIVERSE_MISMATCH")
    lineage = descriptive.get("input_lineage") or {}
    if not lineage.get("technical_history_recovery_artifact_identity"):
        raise ValueError("RECOVERED_TECHNICAL_LINEAGE_REQUIRED")
    coverage = (descriptive.get("market_breadth") or {}).get("same_session_technical_feature_available_count")
    if coverage != (tactical.get("coverage") or {}).get("classified_count"):
        raise ValueError("TECHNICAL_COVERAGE_TACTICAL_CLASSIFIED_MISMATCH")
    flow = inputs.get("market_flow_positioning")
    if flow and (flow.get("contract_version") != "current_market_flow_positioning/v1" or flow.get("session") != session):
        raise ValueError("MARKET_FLOW_POSITIONING_SESSION_OR_CONTRACT_MISMATCH")
    return {"session": session, "technical_coverage_semantics": {"same_session_technical_feature_available_count": coverage, "current_active_equity_denominator": descriptive["market_breadth"]["current_active_equity_denominator"], "observed_session_cohort": descriptive["market_breadth"]["observed_session_cohort"], "semantic_note": "The numeric same-session technical coverage field above is authoritative for this completed session; superseded pre-recovery coverage is not used."}, "corporate_intelligence_coverage": corporate.get("coverage"), "accepted_degraded_inputs": {"catalyst": "EARLIER_RETAINED_CATALYST_CONTEXT"}, "incompatible_inputs": []}


def _integrated_delivery_binding(
    *, session: str, integrated_decision: Mapping[str, Any] | None,
    daily_integrated_brief: Mapping[str, Any] | None,
    registry: Mapping[str, Any],
) -> dict[str, Any] | None:
    if integrated_decision is None:
        return None
    frozen = selection_identities(registered_session_selection(registry, session))
    return {
        "contract_version": "daily_session_integrated_decision_delivery_binding/v1",
        "session": session,
        "integrated_investment_decision_product": dict(integrated_decision),
        "daily_integrated_decision_brief": dict(daily_integrated_brief) if daily_integrated_brief else None,
        "source_frozen_input_identities": frozen,
        "authority_boundary": {
            "is_actionable": False,
            "research_support_not_execution_instruction": True,
            "no_target_price": True,
            "no_calibrated_probability": True,
            "no_position_size": True,
        },
    }


BRIEF_RETENTION_CONTRACT = "daily_session_integrated_decision_brief_artifact/v1"


def _integrated_brief_retention_artifact(operation: Mapping[str, Any]) -> dict[str, Any] | None:
    binding = operation.get("integrated_delivery")
    if not isinstance(binding, Mapping) or not isinstance(binding.get("daily_integrated_decision_brief"), Mapping):
        return None
    artifact = {
        "schema_version": "1.0.0",
        "contract_version": BRIEF_RETENTION_CONTRACT,
        "session": operation["manifest"]["market_session"],
        "daily_operation_identity": operation["manifest"]["operation_identity"],
        "integrated_investment_decision_product_identity": binding["integrated_investment_decision_product"]["artifact_identity"],
        "daily_integrated_decision_brief": copy.deepcopy(binding["daily_integrated_decision_brief"]),
        "source_frozen_input_identities": copy.deepcopy(binding["source_frozen_input_identities"]),
        "authority_boundary": copy.deepcopy(binding["authority_boundary"]),
    }
    artifact.update(brief_retention_identity(artifact))
    return artifact


def brief_retention_identity(artifact: Mapping[str, Any]) -> dict[str, str]:
    """The retention artifact's own identity: ``artifact_sha256`` is the stable id of every other
    field, and ``artifact_identity`` is that digest under the retention contract's prefix."""
    digest = stable_id({key: value for key, value in artifact.items() if key not in ("artifact_sha256", "artifact_identity")})
    return {"artifact_sha256": digest, "artifact_identity": "daily_session_integrated_decision_brief_artifact:" + digest}


def retain_integrated_decision_brief(
    output_dir: Path, *, session: str, operation_manifest: Mapping[str, Any],
    integrated_investment_decision_product: Mapping[str, Any],
    daily_integrated_decision_brief: Mapping[str, Any], registry: Mapping[str, Any],
) -> Path:
    """Append one immutable rich-brief retention artifact to a just-built operation.

    This is intentionally a narrow publication-boundary helper.  It accepts the
    caller's exact current-session artifacts and registry, rather than looking
    for a similarly named or newest artifact on disk.  Replays are idempotent;
    a changed payload fails closed through ``write_immutable``.
    """
    integrated, brief = _integrated_delivery_inputs(session, {
        "integrated_investment_decision_product": integrated_investment_decision_product,
        "daily_integrated_decision_brief": daily_integrated_decision_brief,
    })
    binding = _integrated_delivery_binding(
        session=session, integrated_decision=integrated, daily_integrated_brief=brief, registry=registry,
    )
    if not isinstance(binding, Mapping):
        raise ValueError("DAILY_INTEGRATED_BRIEF_BINDING_MISSING")
    operation = {"manifest": dict(operation_manifest), "integrated_delivery": binding}
    artifact = _integrated_brief_retention_artifact(operation)
    if artifact is None:
        raise ValueError("DAILY_INTEGRATED_BRIEF_RETENTION_ARTIFACT_MISSING")
    path = output_dir / "daily_integrated_decision_brief_artifact.json"
    write_immutable(path, artifact)
    return path


def bind_integrated_decision_brief_before_sealing(
    operation: Mapping[str, Any], *, daily_integrated_decision_brief: Mapping[str, Any],
    registry: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind a caller-supplied same-session Brief before immutable delivery writes.

    The operation is deliberately supplied in-memory by its canonical producer.
    This prevents a post-seal file discovery or a mutation of an already-retained
    operation while preserving standalone/no-Brief operation semantics.
    """
    # The sealed analytical payloads are borrowed read-only, just as they are
    # in build_operation/_integrated_delivery_binding. Only the binding and
    # manifest/outputs below are replaced. Deep-copying the entire operation
    # duplicated the full-universe Integrated Decision until Daily returned.
    prepared = dict(operation)
    manifest = prepared.get("manifest")
    binding = prepared.get("integrated_delivery")
    if not isinstance(manifest, Mapping) or not isinstance(binding, Mapping):
        raise ValueError("DAILY_INTEGRATED_BRIEF_PRESEAL_BINDING_INPUT_MISSING")
    integrated = binding.get("integrated_investment_decision_product")
    session = manifest.get("market_session")
    if not isinstance(integrated, Mapping) or not isinstance(session, str):
        raise ValueError("DAILY_INTEGRATED_BRIEF_PRESEAL_INTEGRATED_INPUT_MISSING")
    integrated, brief = _integrated_delivery_inputs(session, {
        "integrated_investment_decision_product": integrated,
        "daily_integrated_decision_brief": daily_integrated_decision_brief,
    })
    prepared["integrated_delivery"] = _integrated_delivery_binding(
        session=session, integrated_decision=integrated, daily_integrated_brief=brief, registry=registry,
    )
    prepared_manifest = dict(manifest)
    outputs = dict(prepared_manifest.get("outputs") or {})
    outputs["integrated_investment_decision_product"] = integrated["artifact_identity"]
    outputs["daily_integrated_decision_brief"] = brief["artifact_identity"]
    prepared_manifest["outputs"] = outputs
    prepared_manifest["operation_identity"] = _identity(prepared_manifest)
    prepared["manifest"] = prepared_manifest
    return prepared


def build_operation(inputs: Mapping[str, Any], session: str, *, producer_head: str, consumer_head: str, generation_context: str = "RETAINED_FIXED_TIME_REPLAY", portfolio: Mapping[str, Any] | None = None, macro: Mapping[str, Any] | None = None, macro_presentation_context: Mapping[str, Any] | None = None, macro_cutoff: str | None = None, decision_packet_inputs: Mapping[str, Any] | None = None, registry: Mapping[str, Any] | None = None, root: Path | None = None, shadow_security_recommendation: Mapping[str, Any] | None = None, financial_analysis_product_context: Mapping[str, Any] | None = None, integrated_investment_decision_product: Mapping[str, Any] | None = None, daily_integrated_decision_brief: Mapping[str, Any] | None = None) -> dict[str, Any]:
    registry = registry if registry is not None else load_registry(root or MODULE_ROOT)
    assert_inputs_match_registered_session(session, inputs, registry)
    # This product-only context is intentionally an explicit caller attachment,
    # not a session registry input or a replacement for any authoritative axis.
    if financial_analysis_product_context is not None:
        from stocklookup_core.financial.financial_analysis_product_projection import validate_product_context
        validate_product_context(financial_analysis_product_context)
        inputs = {**dict(inputs), "financial_analysis_product_context": financial_analysis_product_context}
    integrated_decision, integrated_brief = _integrated_delivery_inputs(session, {
        "integrated_investment_decision_product": integrated_investment_decision_product,
        "daily_integrated_decision_brief": daily_integrated_decision_brief,
    })
    integrated_delivery = _integrated_delivery_binding(
        session=session, integrated_decision=integrated_decision,
        daily_integrated_brief=integrated_brief, registry=registry,
    )
    coherence = validate_coherence(inputs, session)
    peer = build_peer(descriptive=inputs["descriptive"], tactical=inputs["tactical"], fundamental=inputs["fundamental"], valuation=inputs["valuation"])
    if peer_identity(peer)["artifact_sha256"] != peer["artifact_sha256"]: raise ValueError("PEER_ARTIFACT_SELF_VERIFICATION_FAILED")
    macro_context = macro_session_context(macro, session, cutoff=macro_cutoff)
    flow = inputs.get("market_flow_positioning")
    scenario = build_scenario(descriptive=inputs["descriptive"], tactical=inputs["tactical"], peer_relative=peer, fundamental=inputs["fundamental"], valuation=inputs["valuation"], triage=inputs["triage"], catalyst=inputs["catalyst"], screening=inputs["screening"], corporate_intelligence=inputs["corporate_intelligence"], macro_context=macro_context, market_flow_positioning=flow)
    if scenario_identity(scenario)["artifact_sha256"] != scenario["artifact_sha256"]: raise ValueError("SCENARIO_ARTIFACT_SELF_VERIFICATION_FAILED")
    strategy = build_strategy(descriptive=inputs["descriptive"], tactical=inputs["tactical"], peer_relative=peer, fundamental=inputs["fundamental"], valuation=inputs["valuation"], scenario=scenario, corporate_intelligence=inputs["corporate_intelligence"], market_flow_positioning=flow)
    if strategy_identity(strategy)["artifact_sha256"] != strategy["artifact_sha256"]: raise ValueError("STRATEGY_ARTIFACT_SELF_VERIFICATION_FAILED")
    portfolio_risk = build_portfolio_risk(portfolio=portfolio, descriptive=inputs["descriptive"], tactical=inputs["tactical"], peer_relative=peer, fundamental=inputs["fundamental"], valuation=inputs["valuation"], scenario=scenario, strategy=strategy, corporate_intelligence=inputs["corporate_intelligence"], macro_context=macro_context, market_flow_positioning=flow) if portfolio else None
    official_universe, event_context_input = inputs.get("official_universe"), inputs.get("event_context")
    opportunity = decision_queue = opportunity_snapshot = None
    # official_universe/event_context are "current as of build" (not session-locked) inputs;
    # only attach the research-priority queue when a session explicitly registers both, so an
    # already-frozen session (e.g. 2026-08-21) is never retrofitted with knowledge it never had.
    if official_universe is not None and event_context_input is not None:
        opportunity = build_opportunity(official_universe=official_universe, screening=inputs["screening"], tactical=inputs["tactical"], strategy=strategy, scenario=scenario, fundamental=inputs["fundamental"], peer=peer, event_context=event_context_input, descriptive=inputs["descriptive"])
        if opportunity_identity(opportunity)["artifact_sha256"] != opportunity["artifact_sha256"]: raise ValueError("OPPORTUNITY_ARTIFACT_SELF_VERIFICATION_FAILED")
        decision_queue = build_decision_queue(opportunity=opportunity, triage=inputs["triage"])
        if decision_queue_identity(decision_queue)["artifact_sha256"] != decision_queue["artifact_sha256"]: raise ValueError("DECISION_QUEUE_ARTIFACT_SELF_VERIFICATION_FAILED")
        opportunity_snapshot = decision_queue_prospective_context(opportunity, decision_queue)
    regime_context = canonical_packet = None
    packet_inputs = dict(decision_packet_inputs or {})
    if macro_cutoff is not None and session > "2026-10-07":
        from stocklookup_core.decision.macro_market_regime_decision_context import build_context
        regime_context = build_context(macro=macro, breadth=packet_inputs.get("breadth"), sector_leadership=packet_inputs.get("market_sector"), presentation=macro_presentation_context, session=session, cutoff=macro_cutoff, knowledge_available_at=macro_cutoff)
        if opportunity is not None:
            from stocklookup_core.decision.current_research_decision_packet import build_artifact
            canonical_packet = build_artifact(opportunity=opportunity, scenario=scenario, risk_register=packet_inputs.get("risk_register"), market_sector=packet_inputs.get("market_sector"), financial_momentum=packet_inputs.get("financial_momentum"), corporate_event=packet_inputs.get("corporate_event"), valuation=inputs["valuation"], historical=packet_inputs.get("historical"), regime_context=regime_context, integrated_decision=integrated_decision)
    product = build_product(descriptive=inputs["descriptive"], tactical=inputs["tactical"], peer_relative=peer, fundamental=inputs["fundamental"], valuation=inputs["valuation"], scenario=scenario, triage=inputs["triage"], corporate_intelligence=inputs["corporate_intelligence"], strategy_classification=strategy, portfolio_risk=portfolio_risk, macro_context=macro_context, market_flow_positioning=flow, opportunity_decision_queue=decision_queue, shadow_security_recommendation=shadow_security_recommendation)
    if regime_context is not None:
        product["macro_market_regime_context"] = regime_context
        product["source_artifact_identities"]["macro_market_regime_context"] = regime_context["artifact_identity"]
        if canonical_packet is not None:
            product["canonical_decision_packet_identity"] = canonical_packet["artifact_identity"]
        # Market Close Intelligence binds the same explicit market inputs; it computes no
        # new measurement and owns no threshold (market_close_intelligence/v1).
        from stocklookup_core.decision.market_close_intelligence import build as build_market_close
        from stocklookup_core.evidence.dnse_vnindex_session_level import load_session_benchmark
        benchmark = packet_inputs.get("market_benchmark")
        if benchmark is None:
            benchmark = load_session_benchmark(session)
        market_close = build_market_close(session=session, descriptive=inputs["descriptive"],
            sector_leadership=packet_inputs.get("market_sector"), regime_context=regime_context,
            market_flow_positioning=flow, benchmark=benchmark,
            official_liquidity=packet_inputs.get("official_liquidity_status"))
        product["market_close_intelligence"] = market_close
        product["source_artifact_identities"]["market_close_intelligence"] = market_close["artifact_identity"]
        product.update(product_identity(product))
    if product_identity(product)["artifact_sha256"] != product["artifact_sha256"]: raise ValueError("PRODUCT_ARTIFACT_SELF_VERIFICATION_FAILED")
    snapshot = freeze_current_decision_surface(inputs["tactical"], inputs["triage"], inputs["fundamental"], inputs["valuation"])
    corporate_snapshot = prospective_context(inputs["corporate_intelligence"])
    strategy_snapshot = strategy_prospective_context(strategy)
    flow_snapshot = flow_prospective_context(flow) if flow else None
    input_manifest = {}
    for name, value in inputs.items():
        input_session = value.get("session") or value.get("source_market_session") or value.get("valuation_session") or value.get("research_session")
        freshness = "ACCEPTED_DEGRADED" if name == "catalyst" else "ACCEPTED_UNDATED_RETAINED_CONTEXT" if name == "fundamental" else "CURRENT_SESSION_COHERENT_WITH_RETAINED_EVENT_FRESHNESS" if name == "corporate_intelligence" else "ACCEPTED_CURRENT_ASOF_BUILD_NOT_SESSION_LOCKED" if name in ("official_universe", "event_context") else "CURRENT_SESSION_COHERENT"
        input_manifest[name] = {"artifact_identity": value.get("artifact_identity"), "contract_version": value.get("contract_version"), "session": input_session, "freshness_state": freshness}
    if portfolio_risk:
        input_manifest["explicit_portfolio"] = {"artifact_identity": portfolio_risk["input_identity"], "contract_version": "explicit_portfolio_input/v1", "session": portfolio_risk["session"], "freshness_state": "EXPLICIT_USER_OR_DEMONSTRATION_INPUT"}
    manifest = {"schema_version": "1.0.0", "contract_version": CONTRACT_VERSION, "market_session": session, "generation_context": generation_context, "producer_head": producer_head, "consumer_head": consumer_head, "input_artifacts": input_manifest, "session_coherence": coherence, "outputs": {"peer_relative": peer["artifact_identity"], "scenario": scenario["artifact_identity"], "strategy_classification": strategy["artifact_identity"], "daily_product": product["artifact_identity"], "prospective_snapshot": snapshot["snapshot_id"], "corporate_intelligence_prospective_context": corporate_snapshot["snapshot_id"], "strategy_prospective_context": strategy_snapshot["snapshot_id"]}, "delivery_contract": {"ai_research_bundle": "ai_research_session_bundle/v1", "dashboard_projection": "current_decision_cockpit_projection/v2", "primary_filename": "ai_research_session_bundle.json", "full_universe_filename": "ai_research_full_universe.ndjson", "dashboard_projection_filename": "current_decision_cockpit_projection.json", "recommended_ai_inputs": {"normal_human_review": "ai_research_session_bundle.json", "arbitrary_ticker_lookup": "ai_research_full_universe.ndjson"}, "full_universe_companion_role": "FULL_UNIVERSE_LOOKUP_ONLY", "full_universe_not_primary_human_review_input": True, "no_alphabetical_sampling": True}, "coverage_summary": {"technical": product["market_brief"]["coverage"]["same_session_technical_feature_available_count"], "watchlist_cards": product["watchlist"]["cards_available"], "high_priority_review": product["high_priority_full_universe_review_set"]["count"], "entry_relevant": product["aggregate_validation"]["entry_relevant_90_count"], "corporate_intelligence": inputs["corporate_intelligence"]["coverage"], "strategy": strategy["coverage"]}, "warnings": ["Catalyst context is explicitly earlier retained evidence.", "Corporate Intelligence uses retained source evidence; event freshness remains per record.", "Strategy fit is separate from entry action, scenario probability, and portfolio action.", "Fundamental context is retained/undated rather than session-stamped.", "Strict valuation and valuation peer comparison remain unavailable."], "authority_boundary": product["authority_boundary"]}
    if flow:
        manifest["outputs"]["market_flow_positioning_prospective_context"] = flow_snapshot["snapshot_id"]
        manifest["coverage_summary"]["market_flow_positioning"] = flow["coverage"]
        manifest["warnings"].append("Market flow/positioning is provider-scoped descriptive research only; no causality, institutional intent, liquidity, sizing, or execution authority.")
    manifest["operation_identity"] = _identity(manifest)
    if portfolio_risk:
        manifest["outputs"]["portfolio_risk"] = portfolio_risk["artifact_identity"]
        manifest["coverage_summary"]["portfolio_risk"] = {"portfolio_id": portfolio_risk["portfolio_id"], "positions": len(portfolio_risk["positions"]), "is_actionable": False}
        manifest["warnings"].append("Portfolio risk is an explicit-input descriptive envelope only; sizing, liquidity, correlation, volatility, VaR/CVaR, leverage, and execution remain blocked or not evaluated.")
        manifest["operation_identity"] = _identity(manifest)
    if macro:
        manifest["input_artifacts"]["macro"] = {"artifact_identity": macro.get("artifact_identity"), "contract_version": macro.get("contract_version"), "session": macro.get("current_research_as_of"), "freshness_state": macro_context["status"]}
        manifest["outputs"]["macro_context"] = macro_context
        manifest["warnings"].append("Macro evidence is accepted only when known by the retained equity session; otherwise it is preserved as unavailable context.")
        manifest["operation_identity"] = _identity(manifest)
    if decision_queue:
        manifest["outputs"]["opportunity_prioritization"] = opportunity["artifact_identity"]
        manifest["outputs"]["daily_opportunity_decision_queue"] = decision_queue["artifact_identity"]
        manifest["outputs"]["opportunity_decision_prospective_context"] = opportunity_snapshot["snapshot_id"]
        manifest["coverage_summary"]["opportunity_decision_queue"] = {"current_official_universe": opportunity["coverage"]["current_official_universe"], "priority_now": decision_queue["entry_relevant_summary"]["PRIORITY_NOW_TOTAL"], "priority_now_entry_relevant": decision_queue["entry_relevant_summary"]["PRIORITY_NOW_ENTRY_RELEVANT"], "primary_review_candidates": decision_queue["primary_review_candidates"]["count"]}
        manifest["warnings"].append("Research priority tier is a research-lane signal, not entry timing, full-position readiness, or position sizing; see entry_relevant and lane_specific_priority on each decision-queue record.")
        manifest["operation_identity"] = _identity(manifest)
    if integrated_delivery is not None:
        manifest["outputs"]["integrated_investment_decision_product"] = integrated_decision["artifact_identity"]
        if integrated_brief is not None:
            manifest["outputs"]["daily_integrated_decision_brief"] = integrated_brief["artifact_identity"]
        manifest["coverage_summary"]["integrated_investment_decision"] = copy.deepcopy(integrated_decision.get("coverage") or {})
        manifest["warnings"].append("Integrated Decision delivery is a same-session research overlay; it does not confer execution authority.")
        manifest["operation_identity"] = _identity(manifest)
    # Additive, presentation-only classification of already-resolved evidence -- never fed
    # back into manifest["operation_identity"] and never recomputes any analytical value.
    source_freshness_matrix = build_source_freshness_matrix(
        session=session, inputs=inputs, macro_context=macro_context,
        macro_presentation_context=macro_presentation_context, flow=flow,
        integrated_delivery=integrated_delivery,
    )
    if regime_context is not None:
        manifest["outputs"]["macro_market_regime_context"] = regime_context["artifact_identity"]
        if product.get("market_close_intelligence"):
            manifest["outputs"]["market_close_intelligence"] = product["market_close_intelligence"]["artifact_identity"]
        manifest["macro_research_cutoff"] = macro_cutoff
        if canonical_packet is not None:
            manifest["outputs"]["canonical_decision_packet"] = canonical_packet["artifact_identity"]
        manifest["operation_identity"] = _identity(manifest)
    return {"inputs": dict(inputs), "peer": peer, "scenario": scenario, "strategy": strategy, "portfolio_risk": portfolio_risk, "macro_context": macro_context, "macro_presentation_context": macro_presentation_context, "source_freshness_matrix": source_freshness_matrix, "flow_snapshot": flow_snapshot, "opportunity": opportunity, "decision_queue": decision_queue, "opportunity_snapshot": opportunity_snapshot, "product": product, "snapshot": snapshot, "corporate_snapshot": corporate_snapshot, "strategy_snapshot": strategy_snapshot, "integrated_delivery": integrated_delivery, "manifest": manifest, **({"macro_market_regime_context": regime_context, "canonical_decision_packet": canonical_packet, "macro_artifact": macro} if regime_context is not None else {})}


def write_immutable(path: Path, value: Mapping[str, Any]) -> None:
    payload = _canon(value) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != payload:
            raise ValueError("IMMUTABLE_SESSION_OPERATION_CONTENT_CONFLICT")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # A half-written file, above all the run manifest that seals the operation, would block every retry.
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".immutable-", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def materialize(output_dir: Path, operation: Mapping[str, Any], *, protect_delivery: bool = False,
                evidence_root: Path | None = None, draft_identity: str | None = None) -> None:
    manifest = operation["manifest"]
    session = manifest["market_session"]
    identity = manifest["operation_identity"]
    sealed = (output_dir / "run_manifest.json").exists()
    delivery_inputs = dict(operation["inputs"])
    calendar_digest = None
    if _event_details_enabled(session):
        calendar = (read_sealed_event_calendar(output_dir, session, expected_identity=identity) if sealed
                    else _read_event_calendar_companion(output_dir, session, identity, draft_identity=draft_identity))
        if calendar is None:
            calendar = delivery_inputs.get("event_calendar_evidence")
            if calendar is None and evidence_root is not None:
                from stocklookup_core.decision.company_events import calendar_for_session, calendar_receipt_root

                static_calendar = Path(evidence_root) / "config" / "governed_trading_session_calendar_v1.json"
                if not static_calendar.is_file():
                    static_calendar = MODULE_ROOT / "config" / "governed_trading_session_calendar_v1.json"
                calendar = calendar_for_session(
                    calendar_receipt_root(evidence_root, output_dir), session, static_path=static_calendar)
            if not sealed and isinstance(calendar, Mapping):
                output_dir.mkdir(parents=True, exist_ok=True)
                _write_pending_event_calendar(output_dir / EVENT_CALENDAR_COMPANION, {
                    "operation_identity": identity,
                    "draft_operation_identity": draft_identity,
                    "market_session": session,
                    "knowledge_cutoff": _event_calendar_cutoff(session),
                    "calendar": calendar,
                })
        if calendar is not None:
            delivery_inputs["event_calendar_evidence"] = calendar
        calendar_path = output_dir / EVENT_CALENDAR_COMPANION
        if calendar_path.is_file():
            if not isinstance(calendar, Mapping):
                raise ValueError("PENDING_EVENT_CALENDAR_REBUILD_INPUT_MISSING")
            calendar_digest = hashlib.sha256(calendar_path.read_bytes()).hexdigest()

    def write_output(filename: str, value: Mapping[str, Any]) -> None:
        path = output_dir / filename
        if sealed and not path.is_file():
            raise ValueError("IMMUTABLE_SESSION_OPERATION_CONTENT_CONFLICT:" + filename)
        write_immutable(path, value)

    for key, filename in (("macro_artifact", "current_macro_regime_artifact.json"), ("macro_market_regime_context", "macro_market_regime_context.json"), ("canonical_decision_packet", "current_research_decision_packet_artifact.json")):
        if operation.get(key) is not None: write_output(filename, operation[key])
    write_output("peer_relative_research_artifact.json", operation["peer"])
    write_output("scenario_artifact.json", operation["scenario"])
    write_output("strategy_classification_artifact.json", operation["strategy"])
    if operation.get("portfolio_risk"): write_output("portfolio_risk_envelope.json", operation["portfolio_risk"])
    write_output("current_daily_decision_research_product_artifact.json", operation["product"])
    binding = operation.get("integrated_delivery") if isinstance(operation.get("integrated_delivery"), Mapping) else {}
    integrated_product = binding.get("integrated_investment_decision_product") if isinstance(binding, Mapping) else None
    text = markdown(operation["product"],
                    integrated_records=(integrated_product or {}).get("records") if isinstance(integrated_product, Mapping) else None)
    markdown_path = output_dir / "current_daily_decision_research_brief.md"
    if markdown_path.exists():
        if markdown_path.read_text(encoding="utf-8") != text: raise ValueError("IMMUTABLE_SESSION_OPERATION_MARKDOWN_CONFLICT")
    elif sealed:
        raise ValueError("IMMUTABLE_SESSION_OPERATION_MARKDOWN_CONFLICT")
    else:
        markdown_path.write_text(text, encoding="utf-8")
    write_output("prospective_snapshot.json", operation["snapshot"])
    write_output("corporate_intelligence_prospective_context.json", operation["corporate_snapshot"])
    write_output("strategy_prospective_context.json", operation["strategy_snapshot"])
    if operation.get("flow_snapshot"): write_output("market_flow_positioning_prospective_context.json", operation["flow_snapshot"])
    if operation.get("decision_queue"):
        write_output("opportunity_prioritization_artifact.json", operation["opportunity"])
        write_output("daily_opportunity_decision_queue_artifact.json", operation["decision_queue"])
        write_output("opportunity_decision_prospective_context.json", operation["opportunity_snapshot"])
    integrated_delivery = operation.get("integrated_delivery")
    if isinstance(integrated_delivery, Mapping):
        delivery_inputs["integrated_investment_decision_product"] = integrated_delivery["integrated_investment_decision_product"]
        if integrated_delivery.get("daily_integrated_decision_brief") is not None:
            delivery_inputs["daily_integrated_decision_brief"] = integrated_delivery["daily_integrated_decision_brief"]
    with tempfile.TemporaryDirectory(prefix=".delivery-companion-", dir=output_dir.parent) as staging:
        prepared = Path(staging) / "ai_research_full_universe.ndjson"
        with prepared.open("wb") as companion:
            delivery = build_delivery(operation, delivery_inputs, full_universe_stream=companion)
            companion.flush()
            os.fsync(companion.fileno())
        from stocklookup_core.acquisition.immutable_delivery import DELIVERIES, publish_bytes, publish_file, sha
        proof = json.loads(delivery["manifest"])["files"]["ai_research_full_universe.ndjson"]
        for filename, value in (("ai_research_session_bundle.json", delivery["primary"]), ("ai_research_full_universe.ndjson", None), ("ai_research_bundle_manifest.json", delivery["manifest"]), ("ai_research_session_brief.md", delivery["brief"]), ("current_decision_cockpit_projection.json", delivery["projection"])):
            path = output_dir / filename
            if sealed and not path.is_file():
                raise ValueError("IMMUTABLE_SESSION_OPERATION_DELIVERY_CONFLICT:" + filename)
            protect = protect_delivery and filename in DELIVERIES
            if filename == "ai_research_full_universe.ndjson":
                if path.exists() and (path.stat().st_size != proof["bytes"] or sha(path) != proof["sha256"]):
                    raise ValueError("IMMUTABLE_SESSION_OPERATION_DELIVERY_CONFLICT:" + filename)
                publish_file(path, prepared, expected_sha=proof["sha256"], expected_size=proof["bytes"], protect=protect)
            else:
                if path.exists() and path.read_bytes() != value: raise ValueError("IMMUTABLE_SESSION_OPERATION_DELIVERY_CONFLICT:" + filename)
                publish_bytes(path, value, protect=protect)
    retained_brief = _integrated_brief_retention_artifact(operation)
    if retained_brief is not None:
        write_output("daily_integrated_decision_brief_artifact.json", retained_brief)
    if calendar_digest is not None:
        manifest.setdefault("sealed_outputs", {})[_EVENT_CALENDAR_SHA256] = calendar_digest
    if not sealed:
        # A killed earlier attempt may leave staging files, which the Vault refuses inside a sealed operation.
        for pattern in (".immutable-*.tmp", ".event-calendar-*.tmp"):
            for orphan in output_dir.glob(pattern):
                orphan.unlink(missing_ok=True)
    write_output("run_manifest.json", manifest)


def run_session_operation(
    root: Path,
    *,
    session: str,
    producer_head: str,
    consumer_head: str,
    output_root: Path,
    registry_path: Path | None = None,
    generation_context: str = "RETAINED_FIXED_TIME_REPLAY",
    portfolio: Mapping[str, Any] | None = None,
    macro: Mapping[str, Any] | None = None,
    macro_presentation_context: Mapping[str, Any] | None = None,
    macro_cutoff: str | None = None,
    decision_packet_inputs: Mapping[str, Any] | None = None,
    shadow_security_recommendation: Mapping[str, Any] | None = None,
    financial_analysis_product_context: Mapping[str, Any] | None = None,
    integrated_investment_decision_product: Mapping[str, Any] | None = None,
    daily_integrated_decision_brief: Mapping[str, Any] | None = None,
    daily_integrated_decision_brief_builder: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
    protect_delivery: bool = False,
    evaluated_valuation: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], Path]:
    """Build, Consumer-validate, and immutably materialize one exact operation.

    This is the reusable foreground integration seam.  Callers supply resolved
    repository heads and explicit optional inputs; it never discovers a
    ``latest`` artifact or performs acquisition.

    ``shadow_security_recommendation`` is an optional, already-built same-session
    shadow_security_recommendation/v1 artifact (see daily_session_shadow_recommendation.py).
    This function never computes one itself -- it only passes through whatever the caller
    already produced, so an absent/unavailable value degrades to exactly the pre-existing
    behavior (explicit per-ticker unavailability, never a global failure).
    """
    registry = load_registry(root, registry_path)
    inputs, _ = resolve_inputs(root, session, registry)
    operation = build_operation(
        inputs,
        session,
        producer_head=producer_head,
        consumer_head=consumer_head,
        generation_context=generation_context,
        portfolio=portfolio,
        macro=macro,
        macro_presentation_context=macro_presentation_context,
        macro_cutoff=macro_cutoff, decision_packet_inputs=decision_packet_inputs,
        registry=registry,
        root=root,
        shadow_security_recommendation=shadow_security_recommendation,
        financial_analysis_product_context=financial_analysis_product_context,
        integrated_investment_decision_product=integrated_investment_decision_product,
        daily_integrated_decision_brief=daily_integrated_decision_brief,
    )
    if evaluated_valuation is not None:
        from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_CONTEXT_MEMBER, pe_ttm_handoff_context
        context = pe_ttm_handoff_context(evaluated_valuation, raw_valuation=inputs.get("valuation"), session=session)
        if context is not None:
            operation[PE_TTM_CONTEXT_MEMBER] = context
            manifest = operation["manifest"]
            manifest["input_artifacts"]["current_research_valuation_context"] = {
                "artifact_identity": context["source_evaluated_valuation_identity"],
                "contract_version": evaluated_valuation["contract_version"],
                "session": session, "freshness_state": "CURRENT_SESSION_COHERENT",
            }
            manifest["operation_identity"] = _identity(manifest)
    draft_identity = operation["manifest"]["operation_identity"]
    if _event_details_enabled(session):
        # Display only, so it stays out of manifest.input_artifacts: the next session and the preview
        # accept only registered inputs there. Reusing a sealed companion keeps reruns byte-identical
        # even if more calendar evidence arrives later in the same session.
        retained_calendar = _event_calendar_for_draft(output_root, session, draft_identity)
        if retained_calendar is not None:
            operation["inputs"]["event_calendar_evidence"] = retained_calendar
        else:
            from stocklookup_core.decision.company_events import calendar_for_session, calendar_receipt_root

            static_calendar = Path(root) / "config" / "governed_trading_session_calendar_v1.json"
            if not static_calendar.is_file():
                static_calendar = MODULE_ROOT / "config" / "governed_trading_session_calendar_v1.json"
            operation["inputs"]["event_calendar_evidence"] = calendar_for_session(
                calendar_receipt_root(root, output_root), session, static_path=static_calendar)
    if daily_integrated_decision_brief is None and daily_integrated_decision_brief_builder is not None:
        generated_brief = daily_integrated_decision_brief_builder(operation)
        if not isinstance(generated_brief, Mapping):
            raise ValueError("DAILY_INTEGRATED_BRIEF_PRESEAL_BUILDER_DID_NOT_RETURN_ARTIFACT")
        operation = bind_integrated_decision_brief_before_sealing(
            operation,
            daily_integrated_decision_brief=generated_brief,
            registry=registry,
        )
    consumer_root = root.parent / "ai-core-private"
    if str(consumer_root) not in sys.path:
        sys.path.insert(0, str(consumer_root))
    from builders.build_ticker_context import current_daily_decision_research_contract

    card_ticker = "ABB" if "ABB" in operation["product"]["detailed_research_cards"] else next(iter(operation["product"]["detailed_research_cards"]), None)
    if not card_ticker:
        raise ValueError("CONSUMER_E2E_REPRESENTATIVE_CARD_MISSING")
    card = operation["product"]["detailed_research_cards"][card_ticker]
    bundled = dict(card)
    bundled.update({
        "source_artifact_identity": operation["product"]["artifact_identity"],
        "source_session": session,
        "market_brief": operation["product"]["market_brief"],
        "authority_boundary": operation["product"]["authority_boundary"],
        "is_actionable": False,
    })
    if operation.get("portfolio_risk"):
        bundled["portfolio_risk"] = operation["portfolio_risk"]
    if operation.get("macro_context"):
        bundled["macro_context"] = operation["macro_context"]
    accepted = current_daily_decision_research_contract(
        {"tickers": {card_ticker: {"current_daily_decision_research": bundled}}}, card_ticker
    )
    if not accepted or accepted.get("status") == "malformed":
        raise ValueError("CONSUMER_E2E_FAIL_CLOSED")
    operation["manifest"]["consumer_e2e"] = {
        "status": "PASS",
        "representative_ticker": card_ticker,
        "consumer_contract": "current_daily_decision_research_contract",
    }
    operation["manifest"]["operation_identity"] = _identity(operation["manifest"])
    refuse_competing_sealed_operation(output_root, session, operation["manifest"]["operation_identity"])
    output_dir = output_root / session / operation["manifest"]["operation_identity"].split(":", 1)[1]
    materialize(output_dir, operation, protect_delivery=protect_delivery, evidence_root=root,
                draft_identity=draft_identity)
    return operation, output_dir
