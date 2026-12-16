"""One foreground, fail-closed Producer workflow for a completed session.

This module intentionally orchestrates existing retained-evidence contracts.  It
does not crawl providers, infer a market calendar, or create analytical truth.
New-session acquisition remains limited to already governed upstream routes; a
session is eligible here only after its exact evidence has been registered.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from stocklookup_core.decision.daily_session_shadow_recommendation import DailySessionShadowRecommendationError, resolve_or_build as resolve_or_build_daily_session_shadow_recommendation
from stocklookup_core.decision.daily_research_session_operations import load_registry, resolve_inputs, run_session_operation, validate_coherence
from stocklookup_core.decision.canonical_current_product_projections import materialize_and_write_current_product_projections
from stocklookup_core.evidence.field_temporal_contract import stable_id
from stocklookup_core.acquisition.owner_daily_progress import observe_canonical_failure, safe_callback
from stocklookup_core.acquisition.vn_time import VN_TZ, vn_now


CONTRACT_VERSION = "daily_producer_run/v1"
IMPLEMENTATION_REVISION = "1.0.1"
OWNER_FILENAMES = (
    "ai_research_session_bundle.json",
    "ai_research_full_universe.ndjson",
    "ai_research_bundle_manifest.json",
    "ai_research_session_brief.md",
)


class DailyProducerError(ValueError):
    """A deliberately concise operational refusal."""


def refuse_competing_sealed_run(output_root: Path, session: str, run_identity: str, operation_identity: str) -> None:
    """Reuse one sealed run and its latest pointer, or stop before either is replaced."""
    session_dir = output_root / session
    manifests = sorted(
        path for path in session_dir.glob("*/run_manifest.json") if path.is_file()
    ) if session_dir.is_dir() else []
    if len(manifests) > 1:
        raise DailyProducerError(f"SEALED_PRODUCER_RUN_AMBIGUOUS:{session}:{len(manifests)}")
    if len(manifests) == 1:
        expected = "daily_producer_run:" + manifests[0].parent.name
        try:
            payload = json.loads(manifests[0].read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise DailyProducerError(f"SEALED_PRODUCER_RUN_UNREADABLE:{session}") from exc
        sealed_operation = payload.get("daily_session_operation") if isinstance(payload, dict) else None
        sealed_operation_identity = sealed_operation.get("identity") if isinstance(sealed_operation, dict) else None
        if (not isinstance(payload, dict) or payload.get("run_identity") != expected
                or payload.get("target_market_session") != session):
            raise DailyProducerError(f"SEALED_PRODUCER_RUN_INVALID:{session}")
        if run_identity != expected or sealed_operation_identity != operation_identity:
            raise DailyProducerError(f"SEALED_PRODUCER_RUN_IDENTITY_CONFLICT:{session}")
    pointer_path = output_root / "LATEST_COMPLETED_RUN.json"
    if pointer_path.is_file():
        try:
            pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise DailyProducerError("SEALED_LATEST_COMPLETED_RUN_UNREADABLE") from exc
        if (isinstance(pointer, dict) and pointer.get("session") == session and (
                pointer.get("run_identity") != run_identity
                or pointer.get("daily_session_operation_identity") != operation_identity)):
            raise DailyProducerError(f"SEALED_LATEST_COMPLETED_RUN_CONFLICT:{session}")


def _read_sealed_json(path: Path, reason: str) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DailyProducerError(reason) from exc
    if not isinstance(payload, dict):
        raise DailyProducerError(reason)
    return payload


def load_verified_sealed_producer(evidence_root: Path, session: str) -> dict[str, Any]:
    """Return one verified sealed Producer result without recomputing its payload.

    A same-day recovery that rebuilds the operation acquires a new macro artifact
    and a new macro cutoff. Both enter the operation identity, so the rebuilt
    payload cannot equal the sealed identity. Reusing the old Git heads does not
    remove that difference. This loader returns the sealed run, operation, and
    daily product. It does not acquire, write, or load the decision packet.
    A recomputed run identity that disagrees with the sealed manifest fails closed.
    """
    session = _iso_date(session)
    evidence_root = Path(evidence_root)
    runs_root = evidence_root / "operations-review" / "daily-producer-runs-v1"
    session_dir = runs_root / session
    manifests = sorted(
        path for path in session_dir.glob("*/run_manifest.json") if path.is_file()
    ) if session_dir.is_dir() else []
    if len(manifests) != 1:
        raise DailyProducerError(f"SEALED_PRODUCER_RUN_AMBIGUOUS:{session}:{len(manifests)}")
    run_path = manifests[0]
    run_manifest = _read_sealed_json(run_path, f"SEALED_PRODUCER_RUN_UNREADABLE:{session}")
    run_identity = run_manifest.get("run_identity")
    operation_ref = run_manifest.get("daily_session_operation")
    operation_identity = operation_ref.get("identity") if isinstance(operation_ref, dict) else None
    producer_head = run_manifest.get("producer_head")
    consumer_head = run_manifest.get("consumer_head")
    plan = run_manifest.get("source_plan")
    if (run_identity != "daily_producer_run:" + run_path.parent.name
            or run_manifest.get("target_market_session") != session
            or not isinstance(operation_identity, str)
            or not operation_identity.startswith("daily_research_session_operation:")
            or not isinstance(producer_head, str) or not producer_head
            or not isinstance(consumer_head, str) or not consumer_head
            or not isinstance(plan, dict)):
        raise DailyProducerError(f"SEALED_PRODUCER_RUN_INVALID:{session}")
    if _run_identity(session, producer_head, consumer_head, plan, operation_identity) != run_identity:
        raise DailyProducerError(f"SEALED_PRODUCER_RUN_RECOMPUTE_MISMATCH:{session}")
    operation_dir = (
        evidence_root / "operations-review" / "daily-research-session-operations-v1"
        / session / operation_identity.split(":", 1)[1]
    )
    operation_manifest = _read_sealed_json(
        operation_dir / "run_manifest.json", f"SEALED_SESSION_OPERATION_UNREADABLE:{session}",
    ) if (operation_dir / "run_manifest.json").is_file() else None
    if operation_manifest is None:
        raise DailyProducerError(f"SEALED_SESSION_OPERATION_MISSING:{session}")
    outputs = operation_manifest.get("outputs")
    product_identity = run_manifest.get("daily_product_identity")
    if (operation_manifest.get("operation_identity") != operation_identity
            or operation_manifest.get("market_session") != session
            or operation_manifest.get("producer_head") != producer_head
            or operation_manifest.get("consumer_head") != consumer_head
            or not isinstance(outputs, dict)
            or not isinstance(product_identity, str)
            or outputs.get("daily_product") != product_identity):
        raise DailyProducerError(f"SEALED_SESSION_OPERATION_MISMATCH:{session}")
    product = _read_sealed_json(
        operation_dir / "current_daily_decision_research_product_artifact.json",
        f"SEALED_PRODUCER_PRODUCT_UNREADABLE:{session}",
    )
    if product.get("artifact_identity") != product_identity:
        raise DailyProducerError(f"SEALED_PRODUCER_PRODUCT_IDENTITY_MISMATCH:{session}")
    macro_inputs = operation_manifest.get("input_artifacts")
    macro_ref = macro_inputs.get("macro") if isinstance(macro_inputs, dict) else None
    macro_identity = macro_ref.get("artifact_identity") if isinstance(macro_ref, dict) else None
    if isinstance(macro_identity, str):
        macro = _read_sealed_json(
            operation_dir / "current_macro_regime_artifact.json",
            f"SEALED_PRODUCER_MACRO_UNREADABLE:{session}",
        )
        if macro.get("artifact_identity") != macro_identity:
            raise DailyProducerError(f"SEALED_PRODUCER_MACRO_IDENTITY_MISMATCH:{session}")
    shadow = run_manifest.get("daily_session_shadow_recommendation")
    if not isinstance(shadow, dict) or shadow.get("session") != session:
        raise DailyProducerError(f"SEALED_PRODUCER_SHADOW_MISMATCH:{session}")
    packet_identity = outputs.get("canonical_decision_packet")
    if packet_identity is not None and not isinstance(packet_identity, str):
        raise DailyProducerError(f"SEALED_PRODUCER_PACKET_IDENTITY_MISMATCH:{session}")
    t0_root = evidence_root / "operations-review" / "prospective-decision-retention-v1" / session
    indexes = sorted(t0_root.glob("*/prospective_t0_seal_index.json")) if t0_root.is_dir() else []
    if len(indexes) != 1:
        raise DailyProducerError(f"SEALED_T0_INDEX_COUNT:{session}:{len(indexes)}")
    index = _read_sealed_json(indexes[0], f"SEALED_T0_INDEX_UNREADABLE:{session}")
    if (index.get("session") != session or index.get("operation_identity") != operation_identity
            or index.get("snapshot_identity") != f"prospective_decision_snapshot:{indexes[0].parent.name}"):
        raise DailyProducerError(f"SEALED_T0_INDEX_MISMATCH:{session}")
    refuse_competing_sealed_run(runs_root, session, run_identity, operation_identity)
    return {
        "status": "COMPLETED",
        "session": session,
        "run_identity": run_identity,
        "run_dir": run_path.parent,
        "operation_dir": operation_dir,
        "operation": {
            "manifest": operation_manifest,
            "product": product,
            "opportunity": None,
            "canonical_decision_packet": None,
        },
        "manifest": run_manifest,
        "reused_existing_run": True,
        "reused_sealed_producer": True,
        "sealed_decision_packet_identity": packet_identity,
    }


def _canon(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _iso_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError as exc:
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:INVALID_SESSION_FORMAT") from exc


def resolve_latest_registered_completed_session(registry: Mapping[str, Any]) -> str:
    """Resolve only explicit completed-session ledger entries, never civil time."""
    ledger = registry.get("completed_sessions")
    if not isinstance(ledger, Mapping):
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:NO_GOVERNED_COMPLETED_SESSION_LEDGER")
    eligible = [session for session, row in ledger.items() if isinstance(row, Mapping) and row.get("status") == "COMPLETED_RETAINED_EVIDENCE"]
    if not eligible:
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:NO_GOVERNED_COMPLETED_SESSION")
    return sorted(eligible)[-1]


def completed_session_gate(registry: Mapping[str, Any], session: str, *, now: datetime | None = None) -> dict[str, Any]:
    """Require a governed completed-session record and exact source compatibility."""
    session = _iso_date(session)
    now = now or vn_now()
    local_now = now.astimezone(VN_TZ)
    ledger = registry.get("completed_sessions")
    if not isinstance(ledger, Mapping):
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:NO_GOVERNED_COMPLETED_SESSION_LEDGER")
    record = ledger.get(session)
    if not isinstance(record, Mapping):
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:SESSION_NOT_GOVERNED_COMPLETED")
    if record.get("status") != "COMPLETED_RETAINED_EVIDENCE":
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:SESSION_COMPLETION_NOT_PROVED")
    if record.get("trading_day_valid") is not True:
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:TRADING_DAY_NOT_VALIDATED")
    # A future session is always refused. A same-local-date session is refused only by the
    # governed-evidence checks above (status/trading_day_valid) -- not by this date compare --
    # so same-day eligibility comes exclusively from the explicit completed-session ledger,
    # never from wall-clock/"market should be closed" inference.
    if session > local_now.date().isoformat():
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:TARGET_NOT_STRICTLY_BEFORE_LOCAL_DATE")
    return {
        "status": "PASS",
        "target_session": session,
        "trading_day_valid": True,
        "completion_status": record["status"],
        "completion_evidence": copy.deepcopy(record.get("completion_evidence") or {}),
        "current_local_time_context": {"timezone": "Asia/Ho_Chi_Minh", "observed_at": local_now.isoformat(timespec="seconds"), "policy": "LOCAL_TIME_NEVER_INFERRED_SESSION_COMPLETION"},
        "source_session_compatibility": "PENDING_EXACT_REGISTRY_RESOLUTION",
    }


def _disposition(name: str) -> tuple[str, bool, str]:
    policy = {
        "descriptive": ("REUSE_CURRENT_VALID_RETAINED", True, "DNSE/current-market retained exact-session research"),
        "screening": ("REUSE_CURRENT_VALID_RETAINED", True, "existing deterministic screening"),
        "tactical": ("REUSE_CURRENT_VALID_RETAINED", True, "existing tactical classifier"),
        "triage": ("REUSE_CURRENT_VALID_RETAINED", True, "existing entry-candidate triage"),
        "fundamental": ("REUSE_HISTORICAL_CONTEXT", True, "retained evidence; explicitly undated context"),
        "valuation": ("BLOCKED", False, "strict valuation remains blocked; shadow semantics are unchanged"),
        "catalyst": ("REUSE_HISTORICAL_CONTEXT", False, "retained earlier catalyst context"),
        "corporate_intelligence": ("REUSE_CURRENT_VALID_RETAINED", False, "retained source-linked corporate intelligence"),
        "market_flow_positioning": ("REUSE_CURRENT_VALID_RETAINED", False, "qualified DNSE value-flow projection; provider-limited"),
    }
    return policy.get(name, ("NOT_APPLICABLE", False, "no current producer dependency"))


def build_acquisition_plan(
    inputs: Mapping[str, Any],
    entries: Mapping[str, Mapping[str, Any]],
    session: str,
    *,
    macro: Mapping[str, Any] | None = None,
    portfolio: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Describe exact reuse/acquisition policy without pretending to acquire data."""
    rows = []
    for name in sorted(inputs):
        value, entry = inputs[name], entries[name]
        disposition, required, reason = _disposition(name)
        source_session = value.get("session") or value.get("source_market_session") or value.get("valuation_session") or value.get("research_session")
        rows.append({
            "input_class": name,
            "execution_disposition": disposition,
            "required_for_core_operation": required,
            "source_contract": value.get("contract_version"),
            "target_session": session,
            "source_session": source_session,
            "retrieval_time": value.get("retrieved_at") or value.get("generated_at") or "RETAINED_ARTIFACT_TIMESTAMP_PRESERVED_IN_SOURCE",
            "freshness": "ACCEPTED_DEGRADED" if name == "catalyst" else "ACCEPTED_UNDATED_RETAINED_CONTEXT" if name == "fundamental" else "EXACT_SESSION" if source_session == session else "CONTRACT_DEFINED_CONTEXT",
            "artifact_identity": entry["artifact_identity"],
            "artifact_path": entry["path"],
            "reason": reason,
        })
    rows.extend([
        {"input_class": "macro", "execution_disposition": "REUSE_HISTORICAL_CONTEXT" if macro else "OPTIONAL_UNAVAILABLE", "required_for_core_operation": False, "target_session": session, "source_session": (macro or {}).get("current_research_as_of"), "artifact_identity": (macro or {}).get("artifact_identity"), "reason": "Explicit retained macro context is passed through with its own session compatibility" if macro else "No retained macro artifact was explicitly supplied; Vietnam unavailable remains unavailable."},
        {"input_class": "explicit_portfolio", "execution_disposition": "REUSE_CURRENT_VALID_RETAINED" if portfolio else "NOT_APPLICABLE", "required_for_core_operation": False, "target_session": session, "source_session": session if portfolio else None, "artifact_identity": "portfolio_input:" + stable_id(portfolio) if portfolio else None, "reason": "Explicit portfolio is passed only to the optional portfolio-risk branch" if portfolio else "No explicit portfolio input supplied; watchlist is never treated as holdings."},
    ])
    return {"schema_version": "daily_producer_acquisition_plan/v1", "mode": "RETAINED_EVIDENCE_REUSE_ONLY", "target_session": session, "policy": "Existing governed acquisition routes may create retained inputs upstream; this orchestration stage never invents a provider or requalifies one.", "items": rows}


def _dependency_graph(plan: Mapping[str, Any]) -> dict[str, Any]:
    upstream = [row["input_class"] for row in plan["items"] if row["input_class"] not in {"macro", "explicit_portfolio"}]
    return {
        "schema_version": "daily_producer_dependency_graph/v1",
        "required_retained_inputs": [row["input_class"] for row in plan["items"] if row.get("required_for_core_operation")],
        "optional_local_failures": [row["input_class"] for row in plan["items"] if not row.get("required_for_core_operation")],
        "topology": [
            {"stage": "retained_source_evidence", "depends_on": upstream},
            {"stage": "daily_session_shadow_recommendation", "depends_on": ["retained_source_evidence"]},
            {"stage": "daily_session_operation", "depends_on": ["daily_session_shadow_recommendation"]},
            {"stage": "peer_scenario_strategy_product", "depends_on": ["daily_session_operation"]},
            {"stage": "ai_delivery_and_dashboard_projection", "depends_on": ["peer_scenario_strategy_product"]},
            {"stage": "daily_producer_manifest_and_parity", "depends_on": ["ai_delivery_and_dashboard_projection"]},
        ],
        "failure_policy": "Required exact-session lineage and daily-shadow artifact-integrity failures stop the operation. Per-security recommendation/invalidation unavailability and optional macro, flow, corporate-intelligence, catalyst, strict-valuation, and portfolio states remain localized and explicitly labelled.",
    }


def _write_immutable(path: Path, value: bytes) -> None:
    if path.exists() and path.read_bytes() != value:
        raise DailyProducerError("IMMUTABLE_DAILY_PRODUCER_CONTENT_CONFLICT:" + path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    from stocklookup_core.acquisition.immutable_delivery import publish_bytes
    publish_bytes(path, value)


def _retain_owner_delivery(operation_dir: Path, run_dir: Path, *, reuse_delivery: bool = False) -> dict:
    """The real Producer owner-file publication path, with unchanged manifest records."""
    from stocklookup_core.acquisition.immutable_delivery import DELIVERIES, retain_alias, publish_file
    from stocklookup_core.acquisition.artifact_io import AtomicWriteError
    native_manifest = json.loads((operation_dir / "ai_research_bundle_manifest.json").read_bytes())
    copied = {}
    for filename in OWNER_FILENAMES:
        source, target = operation_dir / filename, run_dir / filename
        if reuse_delivery and filename in DELIVERIES:
            proof = native_manifest["files"][filename]
            try:
                retain_alias(source, target, expected_sha=proof["sha256"], expected_size=proof["bytes"])
            except AtomicWriteError as exc:
                raise DailyProducerError(str(exc)) from exc
            copied[filename] = {"sha256": proof["sha256"], "bytes": proof["bytes"]}
        elif filename == "ai_research_full_universe.ndjson" and isinstance(native_manifest.get("files"), dict):
            proof = native_manifest["files"].get(filename)
            if not isinstance(proof, dict) or not isinstance(proof.get("sha256"), str) or not isinstance(proof.get("bytes"), int):
                raise DailyProducerError("FULL_UNIVERSE_DELIVERY_PROOF_MISSING")
            try:
                publish_file(target, source, expected_sha=proof["sha256"], expected_size=proof["bytes"])
            except AtomicWriteError as exc:
                raise DailyProducerError(str(exc)) from exc
            copied[filename] = {"sha256": proof["sha256"], "bytes": proof["bytes"]}
        else:
            data = source.read_bytes()
            _write_immutable(target, data)
            copied[filename] = {"sha256": _sha(data), "bytes": len(data)}
    return copied


def _delivery_metadata(path: Path) -> dict[str, Any]:
    """Parse the entire delivery, retaining only metadata used by self-verification.

    Ticker contexts and owner-focus rows are independently decoded, including
    discarded rows. Neither a second research universe nor whole-file Unicode
    is needed to compare the existing identity/session/lineage headers.
    """
    from stocklookup_core.evidence.artifact_stream import ObjectStream
    retained = {"session", "operation_identity", "product_identity", "lineage",
                "integrated_decision_overlay_v1", "source"}
    result = {}
    with path.open(encoding="utf-8") as source:
        parser = ObjectStream(source, sorted_required=False)
        for key in parser.members():
            if key == "ticker_research_contexts" and parser.peek() == "{":
                for _ticker in parser.members():
                    row = parser.value()
                    del row
            elif key == "owner_focus_research_contexts" and parser.peek() == "[":
                parser.take("[")
                first = True
                while parser.peek() != "]":
                    if not first:
                        parser.take(",")
                    row = parser.value()
                    del row
                    first = False
                parser.take("]")
            else:
                value = parser.value()
                if key in retained:
                    result[key] = value
                del value
        if parser.peek():
            raise ValueError("ACCEPTANCE_TRAILING_JSON")
    return result


def _verify_delivery(operation: Mapping[str, Any], operation_dir: Path) -> dict[str, Any]:
    bundle = _delivery_metadata(operation_dir / "ai_research_session_bundle.json")
    projection = _delivery_metadata(operation_dir / "current_decision_cockpit_projection.json")
    manifest = json.loads((operation_dir / "ai_research_bundle_manifest.json").read_text(encoding="utf-8"))
    expected_operation = operation["manifest"]["operation_identity"]
    expected_product = operation["product"]["artifact_identity"]
    if bundle.get("session") != operation["manifest"]["market_session"] or projection.get("session") != bundle.get("session"):
        raise DailyProducerError("AI_DASHBOARD_PARITY_SESSION_MISMATCH")
    if bundle.get("operation_identity") != expected_operation or projection.get("source", {}).get("operation_identity") != expected_operation:
        raise DailyProducerError("AI_DASHBOARD_PARITY_OPERATION_MISMATCH")
    if bundle.get("product_identity") != expected_product or projection.get("source", {}).get("product_identity") != expected_product:
        raise DailyProducerError("AI_DASHBOARD_PARITY_PRODUCT_MISMATCH")
    if bundle.get("lineage", {}).get("input_artifacts") != projection.get("source", {}).get("input_artifacts"):
        raise DailyProducerError("AI_DASHBOARD_PARITY_UPSTREAM_IDENTITY_MISMATCH")
    integrated_delivery = operation.get("integrated_delivery")
    if isinstance(integrated_delivery, Mapping):
        integrated_identity = integrated_delivery["integrated_investment_decision_product"]["artifact_identity"]
        if bundle.get("integrated_decision_overlay_v1", {}).get("integrated_investment_decision_product_identity") != integrated_identity:
            raise DailyProducerError("AI_INTEGRATED_DELIVERY_IDENTITY_MISMATCH")
        if projection.get("source", {}).get("integrated_investment_decision_product_identity") != integrated_identity:
            raise DailyProducerError("DASHBOARD_INTEGRATED_DELIVERY_IDENTITY_MISMATCH")
        brief = integrated_delivery.get("daily_integrated_decision_brief")
        if isinstance(brief, Mapping):
            brief_identity = brief.get("artifact_identity")
            if bundle.get("integrated_decision_overlay_v1", {}).get("daily_integrated_decision_brief_identity") != brief_identity:
                raise DailyProducerError("AI_DAILY_INTEGRATED_BRIEF_IDENTITY_MISMATCH")
            if not (operation_dir / "daily_integrated_decision_brief_artifact.json").is_file():
                raise DailyProducerError("DAILY_INTEGRATED_BRIEF_RETENTION_MISSING")
    for filename, record in manifest.get("files", {}).items():
        path = operation_dir / filename
        from stocklookup_core.evidence.bounded_artifact_stream import source_hash
        if not path.is_file() or source_hash(path) != record.get("sha256"):
            raise DailyProducerError("AI_DELIVERY_SELF_VERIFICATION_FAILED:" + filename)
    return {"status": "PASS", "session": bundle["session"], "operation_identity": expected_operation, "product_identity": expected_product, "input_identity_parity": "PASS", "files_verified": sorted(manifest["files"])}


def _run_identity(session: str, producer_head: str, consumer_head: str, plan: Mapping[str, Any], operation_identity: str) -> str:
    return "daily_producer_run:" + stable_id({"contract_version": CONTRACT_VERSION, "implementation_revision": IMPLEMENTATION_REVISION, "session": session, "producer_head": producer_head, "consumer_head": consumer_head, "plan": plan, "operation_identity": operation_identity})


def _same_session_shadow_recommendation(
    explicit: Mapping[str, Any] | None,
    autosourced: Mapping[str, Any],
    *,
    session: str,
) -> Mapping[str, Any]:
    """Use the auto-resolved packet unless an identical validated override is supplied."""
    chain = autosourced.get("chain") if isinstance(autosourced, Mapping) else None
    automatic = chain.get("shadow_security_recommendation") if isinstance(chain, Mapping) else None
    automatic_session = ((automatic or {}).get("metadata") or {}).get("as_of_session") if isinstance(automatic, Mapping) else None
    if not isinstance(automatic, Mapping) or automatic_session != session or not isinstance(automatic.get("artifact_identity"), str):
        raise DailyProducerError("DAILY_SHADOW_AUTOSOURCE_INVALID")
    if explicit is None:
        return automatic
    explicit_session = ((explicit.get("metadata") or {}).get("as_of_session") if isinstance(explicit, Mapping) else None)
    if explicit_session != session or not isinstance(explicit.get("artifact_identity") if isinstance(explicit, Mapping) else None, str):
        raise DailyProducerError("DAILY_SHADOW_EXPLICIT_SESSION_OR_IDENTITY_INVALID")
    if explicit.get("artifact_identity") != automatic.get("artifact_identity"):
        raise DailyProducerError("DAILY_SHADOW_EXPLICIT_AUTOSOURCE_CONFLICT")
    return explicit


def _relative_or_absolute(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(path)


@observe_canonical_failure
def run_daily_producer(
    root: Path,
    *,
    session: str | None,
    latest_completed_session: bool,
    producer_head: str,
    consumer_head: str,
    registry_path: Path | None = None,
    output_root: Path | None = None,
    operation_output_root: Path | None = None,
    shadow_artifact_output_root: Path | None = None,
    portfolio: Mapping[str, Any] | None = None,
    macro: Mapping[str, Any] | None = None,
    macro_presentation_context: Mapping[str, Any] | None = None,
    macro_cutoff: str | None = None,
    decision_packet_inputs: Mapping[str, Any] | None = None,
    shadow_security_recommendation: Mapping[str, Any] | None = None,
    fundamental_cohort_selector: str | None = None,
    integrated_investment_decision_product: Mapping[str, Any] | None = None,
    daily_integrated_decision_brief: Mapping[str, Any] | None = None,
    daily_integrated_decision_brief_builder: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
    runtime_root_override: Path | None = None,
    now: datetime | None = None,
    reuse_immutable_delivery: bool = False,
    evaluated_valuation: Mapping[str, Any] | None = None,
    progress_callback: Callable[[Mapping[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run the one-command retained completed-session producer pipeline."""

    def report(task_label: str, status: str) -> None:
        safe_callback(progress_callback, {"component": "Canonical Daily", "subtask": "producer_seal_detail",
            "progress_kind": "PIPELINE", "task_label": task_label, "status": status})

    report("Giải quyết đầu vào và báo cáo shadow", "BEGIN")
    if bool(session) == bool(latest_completed_session):
        raise DailyProducerError("REFUSE_COMPLETED_SESSION_RUN:SELECT_EXACTLY_ONE_SESSION_MODE")
    registry = load_registry(root, registry_path)
    selected = resolve_latest_registered_completed_session(registry) if latest_completed_session else _iso_date(str(session))
    # Optional same-session VN-Index capture. Skips unless the session is today's
    # Vietnam date and the retained root is configured. A miss does not block Daily.
    # The post-close pipeline stays byte-pinned, so the hook lives here.
    try:
        from stocklookup_core.evidence.dnse_vnindex_session_level import capture_current_session
        capture_current_session(session=selected, now=now or vn_now())
    except Exception:
        pass
    gate = completed_session_gate(registry, selected, now=now)
    inputs, entries = resolve_inputs(root, selected, registry)
    coherence = validate_coherence(inputs, selected)
    gate["source_session_compatibility"] = "PASS"
    plan = build_acquisition_plan(inputs, entries, selected, macro=macro, portfolio=portfolio)
    graph = _dependency_graph(plan)
    output_root = output_root or root / "operations-review" / "daily-producer-runs-v1"
    operation_output_root = operation_output_root or root / "operations-review" / "daily-research-session-operations-v1"
    try:
        shadow_resolution = resolve_or_build_daily_session_shadow_recommendation(
            root,
            session=selected,
            inputs=inputs,
            output_root=shadow_artifact_output_root,
            fundamental_cohort_selector=fundamental_cohort_selector,
        )
        resolved_shadow_security_recommendation = _same_session_shadow_recommendation(
            shadow_security_recommendation, shadow_resolution, session=selected,
        )
    except DailySessionShadowRecommendationError as exc:
        raise DailyProducerError("DAILY_SHADOW_AUTOSOURCE_INTEGRITY_FAILURE:" + str(exc)) from exc
    if not isinstance(shadow_resolution["chain"].get("fundamental_cohort_selection"), Mapping):
        raise DailyProducerError("DAILY_SHADOW_AUTOSOURCE_FUNDAMENTAL_COHORT_LINEAGE_MISSING")
    # Planning/shadow resolution has consumed this independently parsed input
    # graph. The operation resolves the same frozen registry selection and owns
    # the authoritative graph used by delivery and current-product projections.
    # Do not overlap two full valuation/fundamental universes while sealing it.
    del inputs
    report("Giải quyết đầu vào và báo cáo shadow", "END")
    report("Tạo sản phẩm phiên và gói bàn giao", "BEGIN")
    from stocklookup_core.decision.ai_research_session_delivery import delivery_reuse_scope
    try:
        with delivery_reuse_scope():
            operation, operation_dir = run_session_operation(
                root,
                session=selected,
                producer_head=producer_head,
                consumer_head=consumer_head,
                output_root=operation_output_root,
                registry_path=registry_path,
                generation_context="DAILY_PRODUCER_RETAINED_COMPLETED_SESSION",
                portfolio=portfolio,
                macro=macro,
                macro_presentation_context=macro_presentation_context,
                macro_cutoff=macro_cutoff, decision_packet_inputs=decision_packet_inputs,
                shadow_security_recommendation=resolved_shadow_security_recommendation,
                integrated_investment_decision_product=integrated_investment_decision_product,
                daily_integrated_decision_brief=daily_integrated_decision_brief,
                daily_integrated_decision_brief_builder=daily_integrated_decision_brief_builder,
                **({"evaluated_valuation": evaluated_valuation} if evaluated_valuation is not None else {}),
                **({"protect_delivery": True} if reuse_immutable_delivery else {}),
            )
    except ValueError as exc:
        if str(exc).startswith("SEALED_SESSION_OPERATION_"):
            raise DailyProducerError(str(exc)) from exc
        raise
    report("Tạo sản phẩm phiên và gói bàn giao", "END")
    report("Xác minh gói giao và tạo bản chiếu", "BEGIN")
    inputs = operation["inputs"]
    parity = _verify_delivery(operation, operation_dir)
    # Current-product projections (Investment Decision Workspace, Screener Master Projection):
    # optional, non-blocking step, exactly like the macro-refresh step in
    # canonical_daily_operation.py -- a failure here must never block core Daily, the decision
    # cockpit, or AI handoff. Reuses the same registry-resolved `inputs` already validated above
    # (no extra file search); writes into `operation_dir`, the same Daily Research Session
    # Operation directory `dashboard_release_publisher.py` already reads
    # `current_decision_cockpit_projection.json` from. See canonical_current_product_projections.py.
    current_product_projections = materialize_and_write_current_product_projections(
        root=root, session=selected, operation_dir=operation_dir, registry_inputs=inputs,
        requested_at=vn_now().isoformat(timespec="seconds"),
        runtime_root_override=runtime_root_override,
        integrated_investment_decision_product=integrated_investment_decision_product,
        evaluated_valuation=evaluated_valuation,
        market_close_intelligence=(operation.get("product") or {}).get("market_close_intelligence"),
    )
    report("Xác minh gói giao và tạo bản chiếu", "END")
    report("Lưu gói giao và niêm phong manifest Producer", "BEGIN")
    run_identity = _run_identity(selected, producer_head, consumer_head, plan, operation["manifest"]["operation_identity"])
    refuse_competing_sealed_run(
        output_root, selected, run_identity, operation["manifest"]["operation_identity"],
    )
    run_dir = output_root / selected / run_identity.split(":", 1)[1]
    existing_run = (run_dir / "run_manifest.json").exists()
    copied = _retain_owner_delivery(operation_dir, run_dir, reuse_delivery=reuse_immutable_delivery)
    for key, filename in (("macro_artifact", "current_macro_regime_artifact.json"), ("macro_market_regime_context", "macro_market_regime_context.json"), ("canonical_decision_packet", "current_research_decision_packet_artifact.json")):
        if operation.get(key) is not None:
            data = (operation_dir / filename).read_bytes()
            _write_immutable(run_dir / filename, data)
            copied[filename] = {"sha256": _sha(data), "bytes": len(data)}
    projection = (operation_dir / "current_decision_cockpit_projection.json").read_bytes()
    _write_immutable(run_dir / "dashboard" / "current_decision_cockpit_projection.json", projection)
    copied["dashboard/current_decision_cockpit_projection.json"] = {"sha256": _sha(projection), "bytes": len(projection)}
    generated_at = f"{selected}T00:00:00+00:00"
    blocked_dimensions = ["STRICT_VALUATION", "NO_LIQUIDITY_SIZING_EXECUTION_AUTHORITY"]
    if not macro:
        blocked_dimensions.append("MACRO_OPTIONAL_UNAVAILABLE")
    if not portfolio:
        blocked_dimensions.append("NO_EXPLICIT_PORTFOLIO")
    manifest = {
        "schema_version": CONTRACT_VERSION,
        "implementation_revision": IMPLEMENTATION_REVISION,
        "run_identity": run_identity,
        "target_market_session": selected,
        "started_at": generated_at,
        "generated_at": generated_at,
        "timestamp_basis": "SESSION_DERIVED_DETERMINISTIC_REPLAY",
        "producer_head": producer_head,
        "consumer_head": consumer_head,
        "completed_session_gate": {**{key: value for key, value in gate.items() if key != "current_local_time_context"}, "current_local_time_context": {"timezone": "Asia/Ho_Chi_Minh", "policy": "EVALUATED_AT_RUNTIME_NOT_RETAINED_TO_KEEP_REPLAY_IMMUTABLE"}},
        "source_plan": plan,
        "dependency_graph": graph,
        "source_acquisition_result": {"status": "REUSED_RETAINED_EVIDENCE", "acquired": [], "reused": [row["input_class"] for row in plan["items"] if row["input_class"] not in {"macro", "explicit_portfolio"}], "blocked_or_unavailable": [row["input_class"] for row in plan["items"] if row["execution_disposition"] in {"BLOCKED", "OPTIONAL_UNAVAILABLE", "NOT_APPLICABLE"}]},
        "upstream_artifact_identities": copy.deepcopy(operation["manifest"]["input_artifacts"]),
        "daily_session_shadow_recommendation": {
            # ``BUILT`` versus ``REUSED`` describes this invocation, rather than
            # the retained same-session artifact.  Persisting it here would make
            # an otherwise identical immutable producer manifest conflict on a
            # normal idempotent replay.
            "status": "IDENTITY_VALID_SAME_SESSION_ARTIFACT",
            "session": selected,
            "path": _relative_or_absolute(root, Path(shadow_resolution["path"])),
            "artifact_identity": shadow_resolution["chain"]["artifact_identity"],
            "shadow_security_recommendation_identity": resolved_shadow_security_recommendation["artifact_identity"],
            "fundamental_invalidation_identity": shadow_resolution["chain"]["fundamental_thesis_invalidation_precision"]["artifact_identity"],
            "fundamental_cohort_selection": copy.deepcopy(shadow_resolution["chain"]["fundamental_cohort_selection"]),
            "source_artifact_identities": copy.deepcopy(shadow_resolution["chain"]["source_artifact_identities"]),
        },
        "daily_session_operation": {"identity": operation["manifest"]["operation_identity"], "directory": _relative_or_absolute(root, operation_dir)},
        "daily_product_identity": operation["product"]["artifact_identity"],
        "current_product_projections": {
            **copy.deepcopy(current_product_projections),
            "completion_status": (
                "CORE_DAILY_COMPLETE_CURRENT_PRODUCTS_COMPLETE"
                if current_product_projections.get("status") == "MATERIALIZED"
                else "CORE_DAILY_COMPLETE_CURRENT_PRODUCTS_UNAVAILABLE"
            ),
            "session": selected,
        },
        "ai_delivery": copied,
        "dashboard_projection": {"identity": json.loads(projection)["projection_identity"], **copied["dashboard/current_decision_cockpit_projection.json"]},
        "coverage_summary": copy.deepcopy(operation["manifest"]["coverage_summary"]),
        "warnings": copy.deepcopy(operation["manifest"]["warnings"]),
        "blocked_dimensions": blocked_dimensions,
        "coherence": coherence,
        "ai_dashboard_parity": parity,
        "self_verification": {"status": "PASS", "consumer_e2e": operation["manifest"].get("consumer_e2e"), "delivery_file_hashes": "PASS"},
        "authority_boundary": copy.deepcopy(operation["manifest"]["authority_boundary"]),
    }
    _write_immutable(run_dir / "run_manifest.json", _canon(manifest))
    pointer = {"schema_version": "daily_producer_latest_completed_navigation/v1", "navigation_only": True, "session": selected, "run_identity": run_identity, "daily_session_operation_identity": operation["manifest"]["operation_identity"], "relative_directory": str(run_dir.relative_to(output_root)).replace("\\", "/")}
    (output_root / "LATEST_COMPLETED_RUN.json").parent.mkdir(parents=True, exist_ok=True)
    (output_root / "LATEST_COMPLETED_RUN.json").write_bytes(_canon(pointer))
    report("Lưu gói giao và niêm phong manifest Producer", "END")
    return {"status": "COMPLETED", "session": selected, "run_identity": run_identity, "run_dir": run_dir, "operation": operation, "operation_dir": operation_dir, "manifest": manifest, "gate": gate, "reused_existing_run": existing_run}
