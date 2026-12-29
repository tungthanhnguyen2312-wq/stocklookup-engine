"""Deterministic delivery projections for one Daily Research Session Operation.

This module is deliberately downstream-only: it reshapes the already validated
operation, Product V2, and selected source artifacts.  It never derives a score,
recommendation, target, probability, or execution instruction.
"""
from __future__ import annotations

from contextlib import contextmanager
import copy
from datetime import date
import hashlib
import io
import json
import tempfile
import threading
from typing import Any, Mapping

from stocklookup_core.evidence.field_identity import stable_id
from stocklookup_core.evidence.record_subtree_codec import CODEC_VERSION, encode_record
from stocklookup_core.evidence import dual_reader_transcription as dual
from stocklookup_core.decision.current_daily_decision_research_product import (
    ABSENT_OWNER_FOCUS_STATUS, INTEGRATED_PEER_VERDICTS, is_present_research_card, reconcile_card_decision_boundaries, build_setup_visibility,
    reconcile_card_peer_valuation,
)
from stocklookup_core.research.owner_research_focus import load_owner_research_focus, owner_focus_tickers
from stocklookup_core.financial.financial_analysis_product_projection import context_for_ticker, validate_product_context


AI_CONTRACT = "ai_research_session_bundle/v1"
COCKPIT_CONTRACT = "current_decision_cockpit_projection/v2"
PRIMARY_HUMAN_REVIEW_FILENAME = "ai_research_session_bundle.json"
FULL_UNIVERSE_LOOKUP_FILENAME = "ai_research_full_universe.ndjson"
FULL_UNIVERSE_COMPANION_ROLE = "FULL_UNIVERSE_LOOKUP_ONLY"
PRIMARY_HUMAN_REVIEW_ROLE = "PRIMARY_NORMAL_HUMAN_REVIEW_INPUT"
INTEGRATED_DELIVERY_CONTRACT = "integrated_decision_delivery_overlay/v1"
DECISION_CARD_CONTRACT = "decision_card_v1"
ACCOUNTING_QUALIFIER_FIRST_SESSION = "2026-10-14"
EVENT_DETAILS_FIRST_SESSION = "2026-12-30"


_CANON_ENCODE = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode


def _canon(value: Any) -> str:
    return _CANON_ENCODE(value)


def _hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _records(value: Mapping[str, Any] | None) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    for key in ("records", "ticker_contexts", "per_ticker"):
        found = value.get(key)
        if isinstance(found, Mapping):
            return found
    return {}


def _require_identity(value: Mapping[str, Any], *, field: str, error: str) -> str:
    identity = value.get(field)
    if not isinstance(identity, str) or not identity:
        raise ValueError(error)
    return identity


def _integrated_delivery_inputs(session: str, inputs: Mapping[str, Any]) -> tuple[Mapping[str, Any] | None, Mapping[str, Any] | None]:
    """Validate explicit, caller-provided rich-delivery inputs.

    The Daily registry remains the sole selector of analytical inputs.  These
    are downstream artifacts, intentionally supplied by the operation runner;
    this function never searches a directory or substitutes another session.
    """
    integrated = inputs.get("integrated_investment_decision_product")
    daily_brief = inputs.get("daily_integrated_decision_brief")
    if integrated is None and daily_brief is None:
        return None, None
    if not isinstance(integrated, Mapping):
        raise ValueError("INTEGRATED_DELIVERY_INPUT_REQUIRED")
    if integrated.get("session") != session:
        raise ValueError("INTEGRATED_DELIVERY_SESSION_MISMATCH")
    if integrated.get("contract_version") != "integrated_investment_decision_product/v1":
        raise ValueError("INTEGRATED_DELIVERY_CONTRACT_MISMATCH")
    _require_identity(integrated, field="artifact_identity", error="INTEGRATED_DELIVERY_IDENTITY_MISSING")
    if not isinstance(integrated.get("records"), Mapping):
        raise ValueError("INTEGRATED_DELIVERY_RECORDS_MISSING")
    if daily_brief is None:
        return integrated, None
    if not isinstance(daily_brief, Mapping):
        raise ValueError("DAILY_INTEGRATED_BRIEF_INPUT_INVALID")
    if daily_brief.get("session") != session:
        raise ValueError("DAILY_INTEGRATED_BRIEF_SESSION_MISMATCH")
    if daily_brief.get("contract_version") != "daily_integrated_decision_brief/v1":
        raise ValueError("DAILY_INTEGRATED_BRIEF_CONTRACT_MISMATCH")
    _require_identity(daily_brief, field="artifact_identity", error="DAILY_INTEGRATED_BRIEF_IDENTITY_MISSING")
    source_ids = daily_brief.get("source_artifact_identities") or {}
    if source_ids.get("integrated_investment_decision_product") != integrated.get("artifact_identity"):
        raise ValueError("DAILY_INTEGRATED_BRIEF_SOURCE_IDENTITY_MISMATCH")
    return integrated, daily_brief


def _selected_fields(value: Any, fields: tuple[str, ...], *, _copy: bool = True) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    if not _copy:
        return {field: value.get(field) for field in fields if field in value}
    return {field: copy.deepcopy(value.get(field)) for field in fields if field in value}


def _accounting_qualifiers_enabled(source_session: Any) -> bool:
    """Select prospectively from the bound canonical source session, never wall time.

    Old sealed deliveries are verified by re-projecting their retained sources. Keep
    their exact projection, including any session already sealed on October 13.
    """
    if not isinstance(source_session, str):
        return False
    try:
        parsed = date.fromisoformat(source_session)
    except ValueError:
        return False
    return parsed.isoformat() == source_session and source_session >= ACCOUNTING_QUALIFIER_FIRST_SESSION


def _consistency_labels_enabled(source_session):
    from datetime import date
    try:
        return isinstance(source_session, str) and date.fromisoformat(source_session).isoformat() == source_session and source_session >= "2026-12-02"
    except ValueError:
        return False


def _event_details_enabled(source_session: Any) -> bool:
    """Start event_details from 2026-12-30 so older sealed deliveries keep exact prior bytes."""
    if not isinstance(source_session, str):
        return False
    try:
        return date.fromisoformat(source_session).isoformat() == source_session and source_session >= EVENT_DETAILS_FIRST_SESSION
    except ValueError:
        return False


def _valuation_methods_for_delivery(record: Mapping[str, Any], *, source_session: str | None = None,
                                    _copy: bool = True, _algolab_checked: bool | None = None) -> dict[str, Any]:
    """Pass through qualified valuation values and blocked states without a calculation."""
    from stocklookup_core.valuation.provider_research_valuation import contains_algolab

    result: dict[str, Any] = {}
    include_qualifiers = _accounting_qualifiers_enabled(source_session)
    include_consistency = _consistency_labels_enabled(source_session)
    for name, method in sorted((record.get("valuation_methods") or {}).items()):
        if not isinstance(method, Mapping):
            continue
        if _algolab_checked is not False and contains_algolab(method):
            result[name] = {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
            continue
        research = (method.get("ttm_compatibility_class") == dual.RESEARCH_ONLY_COMPATIBILITY_CLASS
            or method.get("authority_effect") == "OFFLINE_RESEARCH_ONLY"
            or method.get("evidence_tier") == dual.EVIDENCE_TIER
            or dual.EVIDENCE_TIER in (method.get("limitations") or []))
        if research and not _dual_reader_export_complete(method, source_session=source_session,
                                                        include_qualifiers=include_qualifiers):
            continue
        row = _selected_fields(method, (
            "method_id", "status", "applicability", "blocker_reason_codes",
            "period_basis", "value", "source_status", "p3f_method_status",
        ), _copy=_copy) or {}
        if include_consistency:
            row.update(_selected_fields(method, ("period_start", "period_end", "earnings_window", "display_label",
                "basis_alternatives", "valuation_consistency", "precedence_note", "tier", "provider", "warnings", "normalized_pe"), _copy=_copy) or {})
        if include_qualifiers:
            row.update(_selected_fields(method, (
                "earnings_definition", "equity_definition", "statement_scope", "share_basis",
                "denominator_metric", "denominator_period_semantics", "limitations",
            ), _copy=_copy) or {})
            if research or "research_caveats" in method:
                row.update(_selected_fields(method, dual.RESEARCH_METHOD_FIELDS, _copy=_copy) or {})
        # Targets, fair values, and probabilities are deliberately not a delivery
        # field, even when an upstream blocked row represents them as null.
        result[str(name)] = row
    return result


def _dual_reader_export_complete(method: Mapping[str, Any], *, source_session: str | None,
                                 include_qualifiers: bool) -> bool:
    """Never export an unlabelled research multiple, even through an older delivery route."""
    limitations = method.get("limitations")
    if not isinstance(limitations, list) or not all(isinstance(item, str) for item in limitations):
        return False
    if (not include_qualifiers or method.get("authority_effect") != "OFFLINE_RESEARCH_ONLY"
            or method.get("evidence_tier") != dual.EVIDENCE_TIER or method.get("pit_backtest_eligible") is not False
            or not set(dual.RESEARCH_LIMITATIONS) <= set(limitations)):
        return False
    try:
        cutoff = dual.research_timestamp(f"{source_session}T15:00:00+07:00")
        if dual.research_timestamp(method.get("knowledge_available_at")) > cutoff:
            return False
        for key in ("research_caveats", "share_basis_caveats"):
            entries = method.get(key)
            if not isinstance(entries, list):
                return False
            for entry in entries:
                if (not isinstance(entry, Mapping) or not entry.get("verification_status")
                        or entry.get("never_adjust_multiples") is not True
                        or entry.get("source_verification_status") != entry["verification_status"]
                        or entry.get("code") not in (method.get("limitations") or [])):
                    return False
        required = method.get("required_research_caveat_codes")
        if not isinstance(required, list) or set(required) != {c["code"] for c in method["research_caveats"]}:
            return False
        if method.get("share_authority") in {"provider_reported_lagged", "official_registered_shares"} and not method["share_basis_caveats"]:
            return False
        from stocklookup_core.research.ai_handoff_publication import _unsafe_pointer
        if _unsafe_pointer(dict(method)) is not None:
            return False
    except (ValueError, TypeError, KeyError):
        return False
    return True


def project_integrated_decision_for_ai_delivery(record: Any, *, integrated_identity: str | None = None,
                                              source_session: str | None = None, _copy: bool = True) -> dict[str, Any] | None:
    """Project one Integrated Decision record for AI delivery.

    M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the decision-surface fields (ticker binding,
    ``evidence_currency`` and its gate/lineage, ``position_context``, priority) are
    copied verbatim from the canonical record, never recomputed here.  A field the
    record does not carry is delivered as ``None``; it is never inferred. ``is_actionable`` and
    the other boundary flags are fixed by this contract, not taken from the record, so the whole
    returned object (boundary flags included) is what AI handoff verification requires exactly.
    """
    if not isinstance(record, Mapping):
        return None
    from stocklookup_core.evidence.iid_record_references import resolve_iid_record
    record = resolve_iid_record(record)
    from stocklookup_core.valuation.provider_research_valuation import contains_algolab
    dup = copy.deepcopy if _copy else (lambda value: value)
    algolab_restricted = contains_algolab(record.get("valuation_methods") or {})
    trigger = _selected_fields(record.get("trigger"), (
        "horizon", "price_basis", "warning",
        "trigger_type", "trigger_level", "trigger_state", "distance_to_trigger_pct",
        "condition", "watchlist_condition",
    ), _copy=_copy)
    invalidation = _selected_fields(record.get("invalidation"), (
        "horizon", "price_basis", "warning",
        "invalidation_level", "invalidation_method", "distance_to_invalidation_pct",
        "thesis_scope", "shared_level_status", "limitations",
        "condition", "watchlist_condition",
    ), _copy=_copy)
    return {
        "ticker": record.get("ticker"),
        "decision_identity": record.get("decision_identity"),
        "integrated_investment_decision_product_identity": integrated_identity,
        "as_of_session": record.get("as_of_session"),
        "research_action_posture": record.get("research_action_posture"),
        "posture_condition_class": record.get("posture_condition_class"),
        "research_action_policy_version": record.get("research_action_policy_version", "v1"),
        "evidence_currency": record.get("evidence_currency"),
        "evidence_currency_gate": dup(record.get("evidence_currency_gate")),
        "evidence_currency_lineage": dup(record.get("evidence_currency_lineage")),
        "position_context": dup(record.get("position_context")),
        "opportunity_priority": dup(record.get("opportunity_priority")),
        "tactical_phase": record.get("tactical_phase"),
        "trigger": trigger,
        "invalidation": invalidation,
        "evidence_axis_coherence": dup(record.get("evidence_axis_coherence")),
        "evidence_axes": dup(record.get("evidence_axes")),
        **({"financial_peer_context": dup(record["financial_peer_context"])} if "financial_peer_context" in record else {}),
        **({"valuation_balance_sheet_divergence": dup(record["valuation_balance_sheet_divergence"])}
           if "valuation_balance_sheet_divergence" in record else {}),
        "financial_composite_context": financial_research_composite(record, truthfulness_labels=_consistency_labels_enabled(source_session), _copy=_copy),
        "corporate_intelligence_context": dup(record.get("corporate_intelligence_context")),
        "material_uncertainties": dup(record.get("material_uncertainties")),
        "counter_thesis": dup(record.get("counter_thesis")),
        "missing_evidence_decision_effect": dup(record.get("missing_evidence_decision_effect")),
        "why_now": dup(record.get("why_now")),
        "participation": dup(record.get("participation")),
        "valuation_context_summary": ({"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
                                      if algolab_restricted else dup(record.get("valuation_context_summary"))),
        "valuation_methods": _valuation_methods_for_delivery(record, source_session=source_session, _copy=_copy, _algolab_checked=algolab_restricted),
        "valuation_method_reconciliation": dup(record.get("valuation_method_reconciliation")),
        "source_identities": dup(record.get("source_identities")),
        # CURRENT_RESEARCH_DECISION_CONVERGENCE_V1: the Producer's per-dimension explanation of
        # what is available, proxy, qualified, blocked or non-applicable and why -- passed
        # through so AI never reverse-engineers a disappeared metric.
        "current_research_decision_input": dup(record.get("current_research_decision_input")),
        "is_actionable": False,
        "research_support_not_execution_instruction": True,
        "no_target_price": True,
        "no_calibrated_probability": True,
        "no_position_size": True,
    }


_PROJECT_INTEGRATED_NATIVE = project_integrated_decision_for_ai_delivery


def financial_research_composite(record: Mapping[str, Any], *, truthfulness_labels: bool = False, _copy: bool = True) -> Any:
    """Scope the existing verdict without changing state, votes or identity."""
    from stocklookup_core.financial.fundamental_signal_consumption_contract import (
        headline_evidence_scope, research_evidence_basis)
    raw_composite = record.get("financial_composite_context")
    composite = copy.deepcopy(raw_composite) if _copy else (dict(raw_composite) if isinstance(raw_composite, dict) else raw_composite)
    if isinstance(composite, dict):
        context = ((record.get("evidence_axes") or {}).get("FUNDAMENTAL") or {}).get("context")
        if isinstance(context, Mapping) and context.get("synthesis_contract"):
            composite["evidence_basis"] = research_evidence_basis(context)
            composite["evidence_scope"] = headline_evidence_scope(composite["evidence_basis"])
    if isinstance(composite, dict) and truthfulness_labels:
        basis = composite.get("evidence_basis") or {}
        scope = (composite.get("evidence_scope") or {}).get("scope") or basis.get("scope")
        composite["evidence_basis_label"] = ("BALANCE_SHEET_DIRECTION_ONLY" if scope == "BALANCE_SHEET_ONLY"
                                             else scope or "UNAVAILABLE")
        observations = basis.get("observations") or []
        composite["completed_quarter_lags"] = sorted({o["completed_quarter_lag"] for o in observations
            if type(o.get("completed_quarter_lag")) is int})
        missing = basis.get("missing_income_components") or []
        composite["missing_income_components"] = copy.deepcopy(missing) if _copy else missing
    return composite


def financial_research_card(card: Mapping[str, Any], fundamental: Mapping[str, Any] | None,
                            integrated: Mapping[str, Any] | None, *, cutoff: str | None, _copy: bool = True) -> dict[str, Any]:
    from stocklookup_core.financial.fundamental_signal_consumption_contract import official_income_research_context
    from stocklookup_core.financial.interim_earnings_cash_research import interim_earnings_cash_research_context
    result = copy.deepcopy(dict(card)) if _copy else dict(card)
    from stocklookup_core.research.shareholder_economics import project_context
    inherited = (((integrated or {}).get("corporate_intelligence_context") or {}).get("forward_driver_context") or {}).get("shareholder_economics_context")
    result["shareholder_economics_context"] = project_context(
        ticker=card.get("ticker"), cutoff=cutoff or f"{(integrated or {}).get('as_of_session')}T15:00:00+07:00",
        financial_record=fundamental, inherited_context=inherited)
    result["fundamental_research_context"] = {
        "composite": financial_research_composite(integrated or {}, truthfulness_labels=_consistency_labels_enabled((integrated or {}).get("as_of_session")), _copy=_copy),
        "official_income": official_income_research_context(fundamental, cutoff=cutoff, ticker=card.get("ticker")),
        "earnings_cash": interim_earnings_cash_research_context(fundamental, cutoff=cutoff, ticker=card.get("ticker")),
        "use": "NON_VOTING_RESEARCH_ONLY", "is_actionable": False}
    from stocklookup_core.financial.official_income_prior_period_pairing import research_card_pairing
    income = result["fundamental_research_context"]["official_income"]
    pairing = research_card_pairing(fundamental, income, ticker=card.get("ticker"), cutoff=cutoff)
    if pairing is not None:
        income["prior_period_pairing"] = pairing
    reviewed = ((fundamental or {}).get("official_income_research_context") or {}).get("reviewed_comparative")
    if (isinstance(reviewed, Mapping) and reviewed.get("ticker") == card.get("ticker")
            and reviewed.get("cutoff") == cutoff and reviewed.get("is_actionable") is False
            and all(reviewed.get(key) == "NONE" for key in ("vote_effect", "strict_valuation_effect", "ttm_effect"))):
        income["reviewed_comparative"] = copy.deepcopy(reviewed) if _copy else reviewed
    return result


BRIEF_MARKET_CONTEXT_CONTRACT = "brief_market_context/v1"


def brief_market_context(daily_brief: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Verbatim copy of the Brief's matched-cohort participation change and market-gated setups.

    ``None`` when the Brief carries neither (its fields are themselves emitted only with evidence),
    so a delivery built from an older Brief keeps its exact projection bytes. Nothing is recomputed.
    """
    if not isinstance(daily_brief, Mapping):
        return None
    participation = (daily_brief.get("what_changed_today") or {}).get("market_participation_change")
    opportunity_sets = daily_brief.get("opportunity_sets") or {}
    gated = opportunity_sets.get("market_gated_entries")
    if participation is None and gated is None:
        return None
    block: dict[str, Any] = {
        "contract_version": BRIEF_MARKET_CONTEXT_CONTRACT,
        "session": daily_brief.get("session"),
        "daily_integrated_decision_brief_identity": daily_brief.get("artifact_identity"),
    }
    if participation is not None:
        block["market_participation_change"] = copy.deepcopy(participation)
    if gated is not None:
        block["market_gated_entries"] = copy.deepcopy(gated)
        block["market_gated_count"] = ((opportunity_sets.get("set_counts") or {}).get("MARKET_GATED_ENTRY"))
    block["authority_boundary"] = {"is_actionable": False, "no_universal_score": True, "no_position_size": True,
                                   "market_environment_and_security_setup_kept_separate": True}
    return block


def _integrated_overlay_header(session: str, integrated: Mapping[str, Any], daily_brief: Mapping[str, Any] | None) -> dict[str, Any]:
    """Shared overlay metadata, independent of the per-ticker projection."""
    return {
        "contract_version": INTEGRATED_DELIVERY_CONTRACT,
        "session": session,
        "integrated_investment_decision_product_identity": integrated["artifact_identity"],
        "daily_integrated_decision_brief_identity": daily_brief.get("artifact_identity") if daily_brief else None,
        "coverage": copy.deepcopy(integrated.get("coverage") or {}),
        "daily_brief_coverage": copy.deepcopy((daily_brief or {}).get("coverage") or {}),
        "authority_boundary": {
            "is_actionable": False,
            "research_support_not_execution_instruction": True,
            "no_target_price": True,
            "no_calibrated_probability": True,
            "no_position_size": True,
            "no_numeric_risk_reward": True,
        },
    }


def project_integrated_decision_delivery_overlay(session: str, integrated: Mapping[str, Any], daily_brief: Mapping[str, Any] | None) -> dict[str, Any]:
    """The Integrated Decision overlay (header plus per-ticker projections) the AI delivery carries.

    The single definition: Owner Daily's M1 handoff verifier rebuilds it from the canonical
    Integrated Decision and Brief and requires the delivered bytes to equal it exactly.
    """
    records = integrated.get("records") or {}
    return {
        **_integrated_overlay_header(session, integrated, daily_brief),
        "records": {
            ticker: project_integrated_decision_for_ai_delivery(record, integrated_identity=integrated["artifact_identity"],
                                                              source_session=integrated.get("session"))
            for ticker, record in sorted(records.items())
        },
    }


def _daily_brief_transition(daily_brief: Mapping[str, Any] | None, ticker: str) -> Any:
    """Return an existing per-ticker transition, never a delivery-time inference."""
    if not isinstance(daily_brief, Mapping):
        return None
    transitions = (daily_brief.get("decision_transitions") or {}).get("watchlist_transitions") or []
    if isinstance(transitions, Mapping):
        return copy.deepcopy(transitions.get(ticker))
    for transition in transitions:
        if isinstance(transition, Mapping) and transition.get("ticker") == ticker:
            return copy.deepcopy(transition)
    return None


def _decision_card_boundary_communication(record: Mapping[str, Any]) -> dict[str, Any] | None:
    from stocklookup_core.decision.current_daily_decision_research_product import (
        decision_card_boundaries, decision_card_invalidation_text, decision_card_trigger_text,
    )
    from stocklookup_core.evidence.iid_record_references import resolve_iid_record
    boundaries = decision_card_boundaries(resolve_iid_record(record) if isinstance(record, Mapping) else record)
    if boundaries is None:
        return None
    return {"boundary_integrity": boundaries["boundary_integrity"], "retest_boundary": boundaries["retest_boundary"],
            "trigger_text": decision_card_trigger_text(boundaries), "invalidation_text": decision_card_invalidation_text(boundaries),
            "is_actionable": False}


def _decision_card(ticker: str, record: Mapping[str, Any], daily_brief: Mapping[str, Any] | None,
                   *, source_session: str | None = None) -> dict[str, Any]:
    """A compact presentation of only existing Integrated Decision/brief facts."""
    delivered = project_integrated_decision_for_ai_delivery(record, source_session=source_session) or {}
    return {
        "contract_version": DECISION_CARD_CONTRACT,
        "verdict": delivered.get("research_action_posture"),
        "posture_condition_class": delivered.get("posture_condition_class"),
        "research_action_policy_version": delivered.get("research_action_policy_version"),
        "setup": {
            "tactical_phase": delivered.get("tactical_phase"),
            "structure": copy.deepcopy((delivered.get("evidence_axes") or {}).get("TACTICAL_STRUCTURE")),
            "confirmation": copy.deepcopy((delivered.get("evidence_axes") or {}).get("PARTICIPATION_CONFIRMATION")),
        },
        "fundamental": copy.deepcopy(delivered.get("financial_composite_context")),
        "valuation": {
            "context": copy.deepcopy(delivered.get("valuation_context_summary")),
            "methods": copy.deepcopy(delivered.get("valuation_methods")),
            **({"balance_sheet_divergence": copy.deepcopy(delivered["valuation_balance_sheet_divergence"])}
               if "valuation_balance_sheet_divergence" in delivered else {}),
        },
        "catalyst": copy.deepcopy(delivered.get("corporate_intelligence_context")),
        "risk_context": {
            "material_uncertainties": copy.deepcopy(delivered.get("material_uncertainties")),
            "counter_thesis": copy.deepcopy(delivered.get("counter_thesis")),
            "evidence_axis_coherence": copy.deepcopy(delivered.get("evidence_axis_coherence")),
        },
        "entry_trigger": copy.deepcopy(delivered.get("trigger")),
        "invalidation": copy.deepcopy(delivered.get("invalidation")),
        # Communication restatement of the same boundaries (no recomputation): flags a trigger equal
        # to the invalidation and keeps a fired-and-extended setup visible with its retest reference.
        "boundary_communication": _decision_card_boundary_communication(record),
        "evidence_quality": {
            "evidence_axis_coherence": copy.deepcopy(delivered.get("evidence_axis_coherence")),
            "missing_evidence_decision_effect": copy.deepcopy(delivered.get("missing_evidence_decision_effect")),
            "current_research_evidence_class": (delivered.get("current_research_decision_input") or {}).get("evidence_class"),
            "missing_primary_factors": copy.deepcopy(
                ((delivered.get("current_research_decision_input") or {}).get("synthesis") or {}).get("missing_primary_factors")),
        },
        "what_would_change_the_view": {
            "why_now": copy.deepcopy(delivered.get("why_now")),
            "daily_brief_transition": _daily_brief_transition(daily_brief, ticker),
        },
        "authority_boundary": {
            "research_support_not_execution_instruction": True,
            "no_target_price": True,
            "no_calibrated_probability": True,
            "no_position_size": True,
            "no_numeric_risk_reward": True,
            "is_actionable": False,
        },
    }


def _slim(value: Any, *, depth: int = 0) -> Any:
    """Bound the optional 1,683-row companion without hiding missingness.

    Full upstream records can repeat whole peer cohorts and source lineage trees.
    This retains named, deterministic research fields while limiting nested
    structural duplication; it is not a semantic transformation.
    """
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:600] + "…[TRUNCATED_FOR_COMPACT_DELIVERY]" if len(value) > 600 else value
    if isinstance(value, list):
        kept = [_slim(item, depth=depth + 1) for item in value[:12]]
        if len(value) > 12:
            kept.append(f"…[{len(value) - 12}_MORE_ITEMS_OMITTED_FOR_COMPACT_DELIVERY]")
        return kept
    if isinstance(value, Mapping):
        if depth >= 1:
            return {"status": value.get("status", "COMPACT_NESTED_CONTEXT_OMITTED"), "compact_delivery_state": "NESTED_CONTEXT_OMITTED"}
        return {str(key): _slim(item, depth=depth + 1) for key, item in value.items() if str(key) not in {"raw_payload", "raw_observation", "source_payload"}}
    return str(value)


def _valuation_handoff(row: Any) -> dict[str, Any]:
    """Pass through existing valuation authority labels without ranking or cheap/expensive claims."""
    if not isinstance(row, Mapping):
        return {"status": "UNAVAILABLE", "research_usable_is_not_authoritative": True, "is_actionable": False}
    metrics: dict[str, Any] = {}
    for name, metric in sorted((row.get("metrics") or {}).items()):
        if not isinstance(metric, Mapping):
            continue
        status = metric.get("status")
        if status == "READY":
            note = "AUTHORITATIVE_VALUATION_AVAILABLE"
        elif status == "RESEARCH_USABLE":
            note = "RESEARCH_PROXY_VALUATION_AVAILABLE_NOT_AUTHORITATIVE"
        elif status == "NOT_APPLICABLE":
            note = "NOT_APPLICABLE"
        else:
            note = "AUTHORITATIVE_VALUATION_UNAVAILABLE"
        metrics[str(name)] = {
            "status": status,
            "labels": list(metric.get("labels") or []),
            "blocked_reasons": list(metric.get("blocked_reasons") or []),
            "first_blocker": metric.get("first_blocker"),
            "authority_note": note,
        }
    shadow = row.get("shadow_proxy_valuation") if isinstance(row.get("shadow_proxy_valuation"), Mapping) else {}
    shadow_metrics = {}
    for name, metric in sorted((shadow.get("metrics") or {}).items()):
        if isinstance(metric, Mapping):
            shadow_metrics[str(name)] = {"status": metric.get("status"), "labels": list(metric.get("labels") or [])}
    price = row.get("price_input") if isinstance(row.get("price_input"), Mapping) else {}
    share = row.get("share_basis_input") if isinstance(row.get("share_basis_input"), Mapping) else {}
    financial = row.get("financial_input") if isinstance(row.get("financial_input"), Mapping) else {}
    strategy = row.get("value_strategy") if isinstance(row.get("value_strategy"), Mapping) else {}
    return {
        "valuation_session": price.get("session"),
        "price_status": price.get("status"),
        "share_basis_status": share.get("status"),
        "official_share_observation": share.get("official_share_observation"),
        "financial_authority": financial.get("authority"),
        "metrics": metrics,
        "shadow_proxy": {
            "authority_tier": shadow.get("authority_tier"),
            "share_basis_type": shadow.get("share_basis_type"),
            "metrics": shadow_metrics,
        },
        "value_strategy_status": strategy.get("status"),
        "research_usable_is_not_authoritative": True,
        "research_proxy_is_not_a_value_judgment": True,
        "is_actionable": False,
    }


def _delivery_financial_context(context: Mapping[str, Any] | None, ticker: str) -> dict[str, Any] | None:
    compact = context_for_ticker(context, ticker)
    if compact is None:
        return None
    # Deep lineage remains local/extractor-only.  Normal delivery retains the
    # logical reference and engine identity, never filesystem paths or raw rows.
    compact.pop("lineage", None)
    return compact


def project_current_scenario_for_ai_delivery(record: Any, *, source_identity: str | None = None, _copy: bool = True) -> Any:
    """Retain declared case roles; generic nested compaction must not erase conditions."""
    if not isinstance(record, Mapping):
        return None
    dup = copy.deepcopy if _copy else (lambda value: value)
    result = _selected_fields(record, ("ticker", "scenario_disposition", "probability_status", "time_horizon",
        "confirmation_trigger", "invalidation", "key_driver_conflicts", "authority_limitations"), _copy=_copy)
    for case in ("bear_case", "base_case", "bull_case"):
        result[case] = dup(record.get(case))
    result["scenario_driver_states"] = {
        name: {"status": driver.get("status"), "limitations": dup(driver.get("limitations") or [])}
        for name, driver in (record.get("scenario_drivers") or {}).items() if isinstance(driver, Mapping)}
    result["source_artifact_identity"] = source_identity
    result["is_actionable"] = False
    return result


def _event_details(ticker, inputs, session):
    """Display only. Count exchange sessions in (event date, analysis session]."""
    if not _event_details_enabled(session):
        return []
    from stocklookup_core.decision.company_events import event_date, event_timing

    intelligence = inputs.get("corporate_intelligence") or {}
    if intelligence.get("session") != session:
        return []
    calendar = inputs.get("event_calendar_evidence") or {}
    events = (_records(intelligence).get(ticker) or {}).get("events") or []
    details = []
    for event in events:
        dates = [(key, event_date(event.get(key))) for key in (
            "ex_date", "effective_date", "execution_date", "record_date", "payment_date", "announcement_date")]
        valid = [(key, day) for key, day in dates if day]
        upcoming = [(key, day) for key, day in valid if day > session]
        kind, day = min(upcoming, key=lambda pair: pair[1]) if upcoming else next(iter(valid), (None, None))
        timing = event_timing(day, session, calendar)
        details.append({"event_id": event.get("event_id"), "event_type": event.get("event_type"),
                        "date_kind": kind if timing["event_date"] else None, **timing})
    return details


def _compact_context(ticker: str, operation: Mapping[str, Any], inputs: Mapping[str, Any],
                     financial_analysis_product_context: Mapping[str, Any] | None = None,
                     integrated_overlay: Mapping[str, Any] | None = None, *, _copy: bool = True) -> dict[str, Any]:
    """One source-preserving compact context for an arbitrary universe ticker."""
    raw_boundary = (operation.get("product") or {}).get("authority_boundary") or {}
    boundary = copy.deepcopy(raw_boundary) if _copy else dict(raw_boundary)
    boundary["is_actionable"] = False
    boundary["entry_action_is_research_label_not_execution_instruction"] = True
    result = {
        "ticker": ticker,
        "companion_role": FULL_UNIVERSE_COMPANION_ROLE,
        "not_primary_human_review_input": True,
        "no_alphabetical_sampling": True,
        "entry_action_is_research_label_not_execution_instruction": True,
        "is_actionable": False,
        "current_decision_state": _slim(_records(inputs.get("tactical")).get(ticker)),
        "strategy_fit": _slim(_records(operation.get("strategy")).get(ticker)),
        "scenario": project_current_scenario_for_ai_delivery(_records(operation.get("scenario")).get(ticker),
            source_identity=(operation.get("scenario") or {}).get("artifact_identity"), _copy=_copy),
        "peer_context": _slim(_records(operation.get("peer")).get(ticker)),
        "fundamental_context": _slim(_records(inputs.get("fundamental")).get(ticker)),
        "valuation_context": _valuation_handoff(_records(inputs.get("valuation")).get(ticker)),
        "market_flow_positioning": _slim(_records(inputs.get("market_flow_positioning")).get(ticker)),
        "corporate_intelligence_context": _slim(_records(inputs.get("corporate_intelligence")).get(ticker)),
        "authority_boundary": boundary,
    }
    fundamental = _records(inputs.get("fundamental")).get(ticker) or {}
    overlay_records = (integrated_overlay or {}).get("records")
    project_fn = getattr(overlay_records, "_project_for_delivery", None)
    if project_fn is not None:
        integrated_record = project_fn(ticker, copy_fields=_copy)
    else:
        integrated_record = overlay_records.get(ticker) if overlay_records is not None else None
    result = financial_research_card(result, fundamental, integrated_record,
        cutoff=(inputs.get("fundamental") or {}).get("session_cutoff"), _copy=_copy)
    if "official_field_context" in fundamental:
        # These bounded canonical facts must survive the generic nested-context
        # compactor, including their exact period/use limits and citation identity.
        preserved = ["official_field_context", "baseline_metric_temporal_context", "earnings_quality_context"]
        if "historical_earnings_quality_context" in fundamental:
            preserved.append("historical_earnings_quality_context")
        dup = copy.deepcopy if _copy else (lambda value: value)
        result["fundamental_context"].update({key: dup(fundamental.get(key)) for key in preserved})
        result["fundamental_context"]["source_artifact_identity"] = inputs["fundamental"].get("artifact_identity")
        result["fundamental_context"]["research_session"] = inputs["fundamental"].get("research_session")
    intelligence = inputs.get("corporate_intelligence") or {}
    details = _event_details(ticker, inputs, (operation.get("manifest") or {}).get("market_session"))
    if details:
        result["event_details"] = details
    identities = intelligence.get("source_artifact_identities") or {}
    if "official_event_context" in identities:
        identity = identities["official_event_context"]
        manifest = operation.get("manifest") or {}
        expected_session = manifest.get("market_session")
        selected = (inputs.get("event_context") or {}).get("artifact_identity") or (
            (manifest.get("input_artifacts") or {}).get("event_context") or {}).get("artifact_identity")
        mismatch = bool((expected_session and intelligence.get("session") != expected_session)
                        or (selected and identity != selected))
        result["official_event_context_binding"] = {
            "status": "AVAILABLE" if identity and not mismatch else "UNAVAILABLE",
            "artifact_identity": identity, "session": intelligence.get("session"),
            "reason": "EXACT_SESSION_EVENT_BINDING_MISMATCH" if mismatch else
                None if identity else "EXACT_SESSION_OFFICIAL_EVENT_CONTEXT_NOT_SUPPLIED",
        }
    # This happens after _slim by construction, so the versioned compact
    # contract cannot collapse to an empty nested map.
    financial = _delivery_financial_context(financial_analysis_product_context, ticker)
    if financial is not None:
        result["financial_analysis"] = financial
    if integrated_overlay is not None:
        result["integrated_decision_v1"] = integrated_record if (not _copy or project_fn is not None) else copy.deepcopy(integrated_record)
    return result


def recommended_ai_inputs() -> dict[str, str]:
    return {
        "normal_human_review": PRIMARY_HUMAN_REVIEW_FILENAME,
        "arbitrary_ticker_lookup": FULL_UNIVERSE_LOOKUP_FILENAME,
    }


def _authority_boundary(product: Mapping[str, Any]) -> dict[str, Any]:
    boundary = copy.deepcopy(product.get("authority_boundary") or {})
    boundary["is_actionable"] = False
    boundary["entry_action_is_research_label_not_execution_instruction"] = True
    boundary["owner_focus_is_not_portfolio_holdings"] = True
    boundary["recommendation"] = boundary.get("recommendation") or "NOT_EMITTED"
    return boundary


def _discovery_cohorts_with_veto(cohorts, integrated):
    """Keep membership visible and flag contradictions with integrated structure."""
    projected = copy.deepcopy(cohorts)
    records = _records(integrated)
    for name, cohort in projected.items():
        if not isinstance(cohort, dict):
            continue
        contradictions = {}
        for ticker in cohort.get("tickers") or []:
            record = records.get(ticker) or {}
            trigger = record.get("trigger") or {}
            reason_codes = list(trigger.get("reason_codes") or []) + list(record.get("counter_thesis") or [])
            bearish = record.get("tactical_phase") == "BREAKDOWN" or "BEARISH_BOS_TRIGGER_FIRED" in reason_codes
            if bearish and name in {"EARLY_REVERSAL", "BREAKOUT_READY", "BASE_BUILDING", "UPTREND_CONFIRMED"}:
                contradictions[ticker] = {"reason": "INTEGRATED_STRUCTURAL_VETO",
                    "tactical_phase": record.get("tactical_phase"),
                    "integrated_decision_identity": record.get("decision_identity"),
                    "coherent_constructive_setup": False}
        cohort["structural_contradictions"] = contradictions
        cohort["contradiction_check_status"] = "CHECKED" if integrated is not None else "INTEGRATED_LAYER_UNAVAILABLE"
    return projected


def _analysis_scope(product: Mapping[str, Any], *, full_universe_record_count: int) -> dict[str, Any]:
    focus_config = load_owner_research_focus()
    owner_focus = list(product.get("owner_focus", {}).get("tickers") or focus_config["owner_focus_tickers"])
    watchlist = list(product.get("watchlist", {}).get("tickers") or focus_config["broader_watchlist"])
    cards = product.get("detailed_research_cards") or {}
    present = [ticker for ticker in owner_focus if is_present_research_card(cards.get(ticker))]
    missing = [ticker for ticker in owner_focus if ticker not in present]
    cohorts = product.get("research_cohorts") or {}
    high_priority = product.get("high_priority_full_universe_review_set") or {}
    return {
        "role": "PRESENTATION_ANALYSIS_SCOPE_ONLY",
        "grants_investment_authority": False,
        "is_portfolio_holdings": False,
        "is_actionable": False,
        "review_order": "OWNER_FOCUS_REVIEW_REQUIRED_BEFORE_MARKET_DISCOVERY",
        "owner_focus_tickers": owner_focus,
        "broader_watchlist": watchlist,
        "mandatory_owner_focus_coverage_count": len(owner_focus),
        "deterministic_discovery_cohorts": {
            name: {"count": (value or {}).get("count"), "tickers": list((value or {}).get("tickers") or []), "ordering": (value or {}).get("ordering") or "TICKER_ASCENDING_NOT_RANKING",
                   **({"structural_contradictions": copy.deepcopy(value["structural_contradictions"]),
                       "contradiction_check_status": value.get("contradiction_check_status")}
                      if "structural_contradictions" in value else {}) }
            for name, value in cohorts.items() if isinstance(value, Mapping)
        },
        "high_priority_review": {
            "count": high_priority.get("count"),
            "tickers": list(high_priority.get("tickers") or []),
            "meaning": high_priority.get("meaning") or "Candidates for human research, not portfolio/watchlist inclusion.",
        },
        "full_universe_record_count": full_universe_record_count,
        "full_universe_companion_role": FULL_UNIVERSE_COMPANION_ROLE,
        "no_alphabetical_sampling": True,
        "entry_action_is_research_label_not_execution_instruction": True,
        "coverage": {
            "owner_focus_requested": owner_focus,
            "owner_focus_present": present,
            "owner_focus_missing": missing,
            "owner_focus_context_count": len(present),
            "discovery_cohort_counts": {name: (value or {}).get("count") for name, value in cohorts.items() if isinstance(value, Mapping)},
            "high_priority_review_count": high_priority.get("count"),
            "broader_watchlist_count": len(watchlist),
        },
    }


def _owner_focus_contexts(product: Mapping[str, Any], integrated_overlay: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    cards = product.get("detailed_research_cards") or {}
    rows = []
    for ticker in owner_focus_tickers():
        card = cards.get(ticker)
        if is_present_research_card(card):
            rows.append(copy.deepcopy(card))
        elif isinstance(card, Mapping):
            rows.append(copy.deepcopy(card))
        else:
            rows.append({
                "ticker": ticker,
                "status": ABSENT_OWNER_FOCUS_STATUS,
                "is_actionable": False,
                "entry_action_is_research_label_not_execution_instruction": True,
            })
        # Owner focus is reviewed first, so it must carry the same Integrated Decision
        # projection as every other scoped context (the record exists for the whole universe,
        # including an owner-focus name without a Product V2 card).
        if integrated_overlay is not None:
            record = (integrated_overlay.get("records") or {}).get(ticker)
            rows[-1] = reconcile_card_decision_boundaries(reconcile_card_peer_valuation(rows[-1], record), record)
            rows[-1]["integrated_decision_v1"] = copy.deepcopy(record)
    return rows


def _session_brief(session: str, operation_identity: str, product_identity: str, warnings: list[Any], scope: Mapping[str, Any]) -> str:
    owner_focus = ", ".join(scope.get("owner_focus_tickers") or [])
    missing = ", ".join((scope.get("coverage") or {}).get("owner_focus_missing") or []) or "none"
    present_count = (scope.get("coverage") or {}).get("owner_focus_context_count")
    required = scope.get("mandatory_owner_focus_coverage_count")
    lines = [
        f"# AI Research Session Bundle — {session}",
        "",
        f"Operation: `{operation_identity}`",
        f"Product: `{product_identity}`",
        "",
        "## UPLOAD THIS",
        PRIMARY_HUMAN_REVIEW_FILENAME,
        "",
        "This is the primary normal human-review AI input.",
        "",
        "## DO NOT USE AS PRIMARY",
        FULL_UNIVERSE_LOOKUP_FILENAME,
        "",
        f"Role: `{FULL_UNIVERSE_COMPANION_ROLE}`",
        "Status: `NOT_PRIMARY_HUMAN_REVIEW_INPUT`",
        "Use it only for on-demand arbitrary ticker lookup, never as the normal review file.",
        "JSON object key order and NDJSON line order are canonical-sorted for identity; they are not a sampling queue.",
        "",
        "## External-AI analysis contract",
        "1. Market / session context first.",
        f"2. Complete owner-focus coverage before market discovery (`OWNER_FOCUS_REVIEW_REQUIRED_BEFORE_MARKET_DISCOVERY`). Required names ({required}): {owner_focus}.",
        "3. Discovery second: use deterministic_discovery_cohorts and high_priority_review only after owner-focus coverage.",
        "4. Report coverage explicitly from analysis_scope.coverage: owner_focus_requested, owner_focus_present, owner_focus_missing, owner_focus_context_count, and discovery cohort counts. Do not infer coverage by scanning the NDJSON file.",
        "5. No alphabetical sampling. Do not take the first N tickers of the bundle or NDJSON.",
        "6. No invention. Preserve UNKNOWN/MISSING/UNAVAILABLE. Do not fabricate facts, targets, probabilities, or trades.",
        "7. `entry_action` values such as BUY_ON_CONFIRMATION, EARLY_ENTRY, and ACCUMULATE_IN_BASE are tactical research-state labels, not recommendations or suggested trades.",
        "8. `is_actionable = false`. No ranking, recommendation, target, probability, sizing, portfolio, or execution authority.",
        "",
        f"entry_action_is_research_label_not_execution_instruction = true",
        "is_actionable = false",
        "no_alphabetical_sampling = true",
        f"owner_focus_present_count = {present_count}",
        f"owner_focus_missing = {missing}",
        "",
        "Bounded on-demand extractor:",
        "`python tools/extract_ai_research_tickers.py --session YYYY-MM-DD --tickers HPG,PAN,SSI`",
        "",
        "## Warnings",
        *[f"- {item}" for item in warnings],
        "",
    ]
    return "\n".join(lines)


def build_dashboard_projection(
    operation: Mapping[str, Any], *,
    integrated_decision: Mapping[str, Any] | None = None,
    daily_integrated_brief: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The released cockpit's deterministic, Product V2-shaped data payload."""
    product, manifest = operation["product"], operation["manifest"]
    projection: dict[str, Any] = {
        "schema_version": COCKPIT_CONTRACT,
        "projection_kind": "RELEASED_HUMAN_DECISION_COCKPIT",
        "session": manifest["market_session"],
        "authority_boundary": _authority_boundary(product),
        "source": {
            "operation_identity": manifest["operation_identity"],
            "product_identity": product["artifact_identity"],
            "producer_head": manifest["producer_head"],
            "consumer_head": manifest["consumer_head"],
            "input_artifacts": copy.deepcopy(manifest["input_artifacts"]),
            "output_artifacts": copy.deepcopy(manifest["outputs"]),
            "warnings": copy.deepcopy(manifest["warnings"]),
            "session_coherence": copy.deepcopy(manifest["session_coherence"]),
        },
        "market_overview": copy.deepcopy(product["market_brief"]),
        "research_discovery": {"cohorts": copy.deepcopy(product["research_cohorts"]), "high_priority_review": copy.deepcopy(product["high_priority_full_universe_review_set"])},
        "owner_focus": copy.deepcopy(product.get("owner_focus") or {"tickers": list(owner_focus_tickers()), "is_portfolio_holdings": False, "is_actionable": False}),
        "watchlist": copy.deepcopy(product["watchlist"]),
        "ticker_cards": copy.deepcopy(product["detailed_research_cards"]),
        "risk_data_gaps": copy.deepcopy(product["risk_data_gap_panel"]),
        "macro_context": copy.deepcopy(product["macro_context"]),
        **({"macro_market_regime_context": copy.deepcopy(product["macro_market_regime_context"]), "canonical_decision_packet_identity": product.get("canonical_decision_packet_identity")} if product.get("macro_market_regime_context") is not None else {}),
        **({"market_close_intelligence": copy.deepcopy(product["market_close_intelligence"])} if product.get("market_close_intelligence") is not None else {}),
        "portfolio_risk": copy.deepcopy(operation.get("portfolio_risk") or {"status": "NO_EXPLICIT_PORTFOLIO_SUPPLIED", "is_actionable": False, "message": "No explicit portfolio-risk envelope was supplied for this operation."}),
        "what_to_verify_next": copy.deepcopy(product["what_to_verify_next"]),
    }
    if integrated_decision is not None:
        overlay = _integrated_overlay_header(manifest["market_session"], integrated_decision, daily_integrated_brief)
        projection["source"]["integrated_investment_decision_product_identity"] = integrated_decision["artifact_identity"]
        projection["source"]["daily_integrated_decision_brief_identity"] = (
            daily_integrated_brief.get("artifact_identity") if daily_integrated_brief else None
        )
        # The governed watchlist is an existing presentation scope.  Every card
        # value itself comes only from the rich Integrated Decision record (and,
        # when supplied, the Daily Integrated Decision Brief's transition view).
        watchlist_tickers = list((product.get("watchlist") or {}).get("tickers") or [])
        # Product V2 cards are built before the Integrated Decision; their sector-aware
        # "peer valuation unavailable" statement must not contradict a governed verdict
        # shown for the same ticker on the same page.
        records = integrated_decision.get("records") or {}
        projection["ticker_cards"] = {
            ticker: reconcile_card_decision_boundaries(reconcile_card_peer_valuation(card, records.get(ticker)), records.get(ticker))
            for ticker, card in projection["ticker_cards"].items()
        }
        verdicts = sum(((record or {}).get("valuation_context_summary") or {}).get("peer_relative_state") in INTEGRATED_PEER_VERDICTS
                       for record in records.values() if isinstance(record, Mapping))
        gaps = projection["risk_data_gaps"]
        if isinstance(gaps, dict) and isinstance(gaps.get("valuation_peer_context_unavailable"), int):
            gaps["valuation_peer_context_unavailable"] = max(0, gaps["valuation_peer_context_unavailable"] - verdicts)
        projection["decision_card_v1"] = {
            ticker: _decision_card(ticker, record, daily_integrated_brief,
                                  source_session=integrated_decision.get("session"))
            for ticker, record in sorted((integrated_decision.get("records") or {}).items())
            if ticker in watchlist_tickers
        }
        for ticker, decision_card in projection["decision_card_v1"].items():
            source_card = projection["ticker_cards"].get(ticker) or {}
            income = (source_card.get("fundamental_research_context") or {}).get("official_income")
            if income is None:
                income = (source_card.get("fundamental_context") or {}).get("official_income_research_context")
            if income is not None and isinstance(decision_card.get("fundamental"), dict):
                decision_card["fundamental"]["official_income_research_context"] = copy.deepcopy(income)
            earnings_cash = (source_card.get("fundamental_research_context") or {}).get("earnings_cash")
            if earnings_cash is None:
                earnings_cash = (source_card.get("fundamental_context") or {}).get("interim_earnings_cash_research_context")
            if earnings_cash is not None and isinstance(decision_card.get("fundamental"), dict):
                decision_card["fundamental"]["interim_earnings_cash_research_context"] = copy.deepcopy(earnings_cash)
            if source_card.get("shareholder_economics_context") is not None:
                decision_card["shareholder_economics_context"] = copy.deepcopy(source_card["shareholder_economics_context"])
        projection["integrated_decision_overlay_v1"] = {
            key: copy.deepcopy(value)
            for key, value in overlay.items()
            if key != "records"
        }
        market_context = brief_market_context(daily_integrated_brief)
        if market_context is not None:
            projection["brief_market_context_v1"] = market_context
        setup_visibility = build_setup_visibility(records)
        if setup_visibility is not None:
            projection["decision_setup_visibility_v1"] = setup_visibility
    _attach_pe_ttm_context(projection, operation, surface="PUBLIC_DASHBOARD")
    from stocklookup_core.valuation.provider_research_valuation import project_surface
    projection = project_surface(projection)
    projection["projection_identity"] = "dashboard_decision_cockpit_projection:" + stable_id(projection)
    return projection


def _attach_pe_ttm_context(target, operation, *, surface):
    from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_CONTEXT_MEMBER
    from stocklookup_core.valuation.provider_research_valuation import load_rights, project_surface

    member = operation.get(PE_TTM_CONTEXT_MEMBER)
    if not member:
        return
    rights = load_rights()
    target[PE_TTM_CONTEXT_MEMBER] = {"records": {ticker: project_surface(row, surface, rights=rights)
                                 for ticker, row in member["records"].items()}}
    if surface == "PRIVATE_AI_HANDOFF":
        target[PE_TTM_CONTEXT_MEMBER]["source_evaluated_valuation_identity"] = member["source_evaluated_valuation_identity"]


def project_opportunity_comparison_for_ai_delivery(comparison):
    from stocklookup_core.research.evidence_aware_candidate_comparison import verified_integrated_comparison
    from stocklookup_core.valuation.provider_research_valuation import contains_algolab

    verified = verified_integrated_comparison(comparison)
    if contains_algolab(verified):
        return {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
    return verified


class _DeliveryRecordProjections(Mapping):
    """Borrow verified source records and project only the row currently consumed.

    The public eager overlay API stays unchanged. Delivery consumes these projections
    read-only and copies each retained card; no second universe graph is needed.
    """
    def __init__(self, integrated, session):
        self.records = integrated.get("records") or {}
        self.identity = integrated["artifact_identity"]
        self.session = session

    def __len__(self):
        return len(self.records)

    def __iter__(self):
        return iter(self.records)

    def _project_for_delivery(self, ticker, *, copy_fields: bool = True):
        record = self.records.get(ticker)
        if record is None:
            return None
        if not copy_fields and project_integrated_decision_for_ai_delivery is _PROJECT_INTEGRATED_NATIVE:
            return _PROJECT_INTEGRATED_NATIVE(record, integrated_identity=self.identity, source_session=self.session, _copy=False)
        return project_integrated_decision_for_ai_delivery(record, integrated_identity=self.identity, source_session=self.session)

    def __getitem__(self, ticker):
        return project_integrated_decision_for_ai_delivery(
            self.records[ticker], integrated_identity=self.identity, source_session=self.session)


_PRIMARY_VOLATILE_KEYS = frozenset({"operation_identity", "lineage", "integrated_decision_overlay_v1"})
_PRIMARY_SPOOL_MAX_MEMORY_BYTES = 8 * 1024 * 1024
_DELIVERY_REUSE_LOCAL = threading.local()


class _DeliveryPrimaryReuseEntry:
    """Single-scope reuse state for the invariant serialized sections of ``primary``.

    Spools invariant key-value UTF-8 JSON slices to a SpooledTemporaryFile (>8 MiB on disk)
    so pre-seal Draft -> final Seal reuses the ~86 MiB primary bundle without adding RAM
    during pre-seal Brief construction.
    """

    def __init__(
        self,
        *,
        cache_key: tuple[Any, ...],
        spool: tempfile.SpooledTemporaryFile,
        index: list[tuple[str, int, int]],
        transformed_cards: dict[str, Any],
        research_cohorts: Any,
        scope: dict[str, Any],
    ) -> None:
        self.cache_key = cache_key
        self.spool = spool
        self.index = index
        self.transformed_cards = transformed_cards
        self.research_cohorts = research_cohorts
        self.scope = scope

    def close(self) -> None:
        spool = self.spool
        self.spool = None
        self.index = []
        self.transformed_cards = {}
        self.research_cohorts = None
        self.scope = {}
        if spool is not None:
            try:
                spool.close()
            except Exception:
                pass


class _DeliveryReuseScope:
    def __init__(self) -> None:
        self.entry: _DeliveryPrimaryReuseEntry | None = None
        self.hits = 0
        self.stores = 0

    def clear(self) -> None:
        if self.entry is not None:
            self.entry.close()
            self.entry = None


@contextmanager
def delivery_reuse_scope():
    """Explicit lifecycle boundary for reusing invariant primary delivery bytes across pre-seal and seal."""
    stack: list[_DeliveryReuseScope] = getattr(_DELIVERY_REUSE_LOCAL, "stack", None)
    if stack is None:
        stack = []
        _DELIVERY_REUSE_LOCAL.stack = stack
    scope = _DeliveryReuseScope()
    stack.append(scope)
    try:
        yield scope
    finally:
        scope.clear()
        stack.pop()


def _active_delivery_reuse_scope() -> _DeliveryReuseScope | None:
    stack: list[_DeliveryReuseScope] | None = getattr(_DELIVERY_REUSE_LOCAL, "stack", None)
    return stack[-1] if stack else None


def _primary_reuse_key(
    *,
    session: str,
    product: Mapping[str, Any],
    manifest: Mapping[str, Any],
    operation: Mapping[str, Any],
    inputs: Mapping[str, Any],
    integrated_decision: Mapping[str, Any] | None,
    financial_context: Mapping[str, Any] | None,
    universe_count: int,
) -> tuple[Any, ...]:
    from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_CONTEXT_MEMBER

    fundamental = inputs.get("fundamental")
    corporate_intelligence = inputs.get("corporate_intelligence")
    event_calendar = inputs.get("event_calendar_evidence")
    return (
        session,
        None if not isinstance(corporate_intelligence, Mapping) else (id(corporate_intelligence), corporate_intelligence.get("artifact_identity")),
        None if not isinstance(event_calendar, Mapping) else (id(event_calendar), event_calendar.get("artifact_identity")),
        id(product),
        product.get("artifact_identity"),
        universe_count,
        None if integrated_decision is None else (id(integrated_decision), integrated_decision.get("artifact_identity")),
        None if not isinstance(fundamental, Mapping) else (id(fundamental), fundamental.get("artifact_identity"), fundamental.get("session_cutoff")),
        None if financial_context is None else (id(financial_context), financial_context.get("source_context_identity")),
        manifest.get("producer_head"),
        _canon((manifest.get("coverage_summary") or {}).get("market_flow_positioning")),
        _canon(manifest.get("warnings")),
        id(operation.get("macro_presentation_context")),
        id(operation.get("source_freshness_matrix")),
        id(operation.get("portfolio_risk")),
        id(operation.get(PE_TTM_CONTEXT_MEMBER)),
    )


def _serialize_primary_and_capture_invariant(
    primary: Mapping[str, Any],
) -> tuple[bytes, tempfile.SpooledTemporaryFile, list[tuple[str, int, int]]]:
    """Serialize ``primary`` into exact canonical UTF-8 bytes while spooling invariant key slices."""
    spool = tempfile.SpooledTemporaryFile(max_size=_PRIMARY_SPOOL_MAX_MEMORY_BYTES, mode="w+b")
    index: list[tuple[str, int, int]] = []
    parts: list[bytes] = [b"{"]
    first = True
    offset = 0
    for key in sorted(primary):
        if not first:
            parts.append(b",")
        first = False
        encoded = f"{_canon(key)}:{_canon(primary[key])}".encode("utf-8")
        parts.append(encoded)
        if key not in _PRIMARY_VOLATILE_KEYS:
            spool.write(encoded)
            length = len(encoded)
            index.append((key, offset, length))
            offset += length
    parts.append(b"}\n")
    return b"".join(parts), spool, index


def _assemble_primary_from_reuse(
    entry: _DeliveryPrimaryReuseEntry,
    volatile: Mapping[str, Any],
) -> bytes:
    """Reassemble canonical UTF-8 primary bytes from spooled invariant slices and fresh volatile keys."""
    volatile_encoded = {
        key: f"{_canon(key)}:{_canon(value)}".encode("utf-8")
        for key, value in volatile.items()
    }
    invariant_map = {key: (offset, length) for key, offset, length in entry.index}
    all_keys = sorted(set(invariant_map) | set(volatile_encoded))
    parts: list[bytes] = [b"{"]
    first = True
    spool = entry.spool
    for key in all_keys:
        if not first:
            parts.append(b",")
        first = False
        if key in volatile_encoded:
            parts.append(volatile_encoded[key])
        else:
            offset, length = invariant_map[key]
            spool.seek(offset)
            chunk = spool.read(length)
            if len(chunk) != length:
                raise OSError("DELIVERY_REUSE_SPOOL_SHORT_READ")
            parts.append(chunk)
    parts.append(b"}\n")
    return b"".join(parts)


def build_delivery(operation: Mapping[str, Any], inputs: Mapping[str, Any], *, opportunity_comparison_request=None,
                   include_thesis_discovery: bool = False, retain_delivery_companions: bool = True,
                   full_universe_stream=None, full_universe_subtree_codec: bool = False) -> dict[str, Any]:
    """Return all five byte interfaces; internal materialization may spool NDJSON.

    With an explicit binary stream, ``full_universe`` is None and the manifest
    still attests every emitted byte and row. Ordinary callers retain all bytes.
    """
    from stocklookup_core.valuation.provider_research_valuation import contains_algolab, redact_algolab_handoff

    product, manifest = operation["product"], operation["manifest"]
    session = manifest["market_session"]
    cards = product["detailed_research_cards"]
    useful_tickers = sorted(cards)
    universe = sorted(_records(inputs.get("descriptive")))
    routing = recommended_ai_inputs()
    boundary = _authority_boundary(product)
    integrated_decision, daily_integrated_brief = _integrated_delivery_inputs(session, inputs)
    financial_context = validate_product_context(inputs.get("financial_analysis_product_context"))
    integrated_overlay = (
        {**_integrated_overlay_header(session, integrated_decision, daily_integrated_brief),
         "records": _DeliveryRecordProjections(integrated_decision, session)}
        if integrated_decision is not None else None
    )
    reuse_scope = _active_delivery_reuse_scope()
    can_reuse = (
        reuse_scope is not None
        and opportunity_comparison_request is None
        and not include_thesis_discovery
    )
    cache_key = (
        _primary_reuse_key(
            session=session,
            product=product,
            manifest=manifest,
            operation=operation,
            inputs=inputs,
            integrated_decision=integrated_decision,
            financial_context=financial_context,
            universe_count=len(universe),
        )
        if can_reuse else None
    )
    primary = None
    if can_reuse and reuse_scope.entry is not None and reuse_scope.entry.cache_key == cache_key:
        entry = reuse_scope.entry
        if _consistency_labels_enabled(session):
            product = {**product, "research_cohorts": entry.research_cohorts}
        scope = entry.scope
        product = {**product, "detailed_research_cards": entry.transformed_cards}
        operation = {**operation, "product": product}
        volatile: dict[str, Any] = {
            "operation_identity": manifest["operation_identity"],
            "lineage": {
                "input_artifacts": copy.deepcopy(manifest["input_artifacts"]),
                "output_artifacts": copy.deepcopy(manifest["outputs"]),
                "session_coherence": copy.deepcopy(manifest["session_coherence"]),
            },
        }
        if integrated_overlay is not None:
            volatile["integrated_decision_overlay_v1"] = {
                key: copy.deepcopy(value)
                for key, value in integrated_overlay.items()
                if key != "records"
            }
        if contains_algolab(volatile):
            volatile = redact_algolab_handoff(volatile)
        primary_bytes = _assemble_primary_from_reuse(entry, volatile)
        reuse_scope.hits += 1
        if retain_delivery_companions:
            reuse_scope.clear()
    else:
        if _consistency_labels_enabled(session):
            product = {**product, "research_cohorts": _discovery_cohorts_with_veto(
                product.get("research_cohorts") or {}, integrated_decision)}
        scope = _analysis_scope(product, full_universe_record_count=len(universe))
        # A presentation copy only: immutable producer records/identities are untouched.
        product = {**product, "detailed_research_cards": {
            ticker: financial_research_card(card, _records(inputs.get("fundamental")).get(ticker),
                ((integrated_decision or {}).get("records") or {}).get(ticker),
                cutoff=(inputs.get("fundamental") or {}).get("session_cutoff"))
            for ticker, card in cards.items()}}
        operation = {**operation, "product": product}
        cards = product["detailed_research_cards"]
        financial_summary = None
        financial_index = None
        if financial_context is not None:
            financial_summary = copy.deepcopy(financial_context.get("financial_analysis_market_summary"))
            financial_index = copy.deepcopy(financial_context.get("financial_analysis_ticker_index"))
        primary = {
            "schema_version": AI_CONTRACT,
            "artifact_role": PRIMARY_HUMAN_REVIEW_ROLE,
            "session": session,
            "operation_identity": manifest["operation_identity"],
            "product_identity": product["artifact_identity"],
            "producer_head": manifest["producer_head"],
            "consumer_compatible_contract_version": "current_daily_decision_research_contract/v1",
            "authority_boundary": boundary,
            "recommended_ai_inputs": routing,
            "analysis_scope": scope,
            "entry_action_is_research_label_not_execution_instruction": True,
            "is_actionable": False,
            "no_alphabetical_sampling": True,
            "market": {"summary": copy.deepcopy(product["market_brief"]), "macro": copy.deepcopy(product.get("macro_context")), "macro_presentation_context": copy.deepcopy(operation.get("macro_presentation_context")), "flow_coverage": copy.deepcopy((manifest.get("coverage_summary") or {}).get("market_flow_positioning")), "limitations": copy.deepcopy(manifest["warnings"])},
            "source_freshness_matrix": copy.deepcopy(operation.get("source_freshness_matrix")),
            **({"macro_market_regime_context": copy.deepcopy(product["macro_market_regime_context"]), "canonical_decision_packet_identity": product.get("canonical_decision_packet_identity")} if product.get("macro_market_regime_context") is not None else {}),
            **({"market_close_intelligence": copy.deepcopy(product["market_close_intelligence"])} if product.get("market_close_intelligence") is not None else {}),
            "financial_analysis": {"market_summary": financial_summary, "ticker_index": financial_index,
                                   "source_context_identity": (financial_context or {}).get("source_context_identity")},
            "owner_focus_research_contexts": _owner_focus_contexts(product, integrated_overlay),
            "research_cohorts": {"watchlist": copy.deepcopy(product["watchlist"]), "owner_focus": copy.deepcopy(product.get("owner_focus") or {"tickers": list(owner_focus_tickers()), "is_portfolio_holdings": False}), "high_priority_review": copy.deepcopy(product["high_priority_full_universe_review_set"]), "deterministic_cohorts": copy.deepcopy(product["research_cohorts"]), "entry_relevant_90_count": product["aggregate_validation"]["entry_relevant_90_count"]},
            "ticker_research_contexts": {
                ticker: {**copy.deepcopy(cards[ticker]), **({"financial_analysis": _delivery_financial_context(financial_context, ticker)} if financial_context is not None else {})}
                for ticker in useful_tickers
            },
            "portfolio_risk": copy.deepcopy(operation.get("portfolio_risk") or {"status": "NO_EXPLICIT_PORTFOLIO_SUPPLIED", "is_actionable": False}),
            "lineage": {"input_artifacts": copy.deepcopy(manifest["input_artifacts"]), "output_artifacts": copy.deepcopy(manifest["outputs"]), "session_coherence": copy.deepcopy(manifest["session_coherence"])},
            "what_to_verify_next": copy.deepcopy(product["what_to_verify_next"]),
        }
        for ticker, card in primary["ticker_research_contexts"].items():
            details = _event_details(ticker, inputs, session)
            if details:
                card["event_details"] = details
        for card in primary["owner_focus_research_contexts"]:
            ticker = card["ticker"]
            details = (primary["ticker_research_contexts"].get(ticker) or {}).get("event_details")
            if details is None:
                details = _event_details(ticker, inputs, session)
            if details:
                card["event_details"] = details
        if integrated_overlay is not None:
            primary["integrated_decision_overlay_v1"] = {
                key: copy.deepcopy(value)
                for key, value in integrated_overlay.items()
                if key != "records"
            }
            # Existing Product V2 contexts retain their original keys.  The rich
            # surface is deliberately additive and versioned on each available card.
            for ticker in list(primary["ticker_research_contexts"]):
                record = (integrated_overlay["records"] or {}).get(ticker)
                context = reconcile_card_decision_boundaries(
                    reconcile_card_peer_valuation(primary["ticker_research_contexts"][ticker], record), record)
                context["integrated_decision_v1"] = copy.deepcopy(record)
                primary["ticker_research_contexts"][ticker] = context
        if opportunity_comparison_request is not None:
            from stocklookup_core.decision.current_evidence_bound_scenario import bind_integrated_scenarios
            from stocklookup_core.research.evidence_aware_candidate_comparison import build_integrated_comparison
            if integrated_decision is None:
                raise ValueError("SELECTED_COMPARISON_REQUIRES_VERIFIED_INTEGRATED_DECISION")
            primary["selected_opportunity_comparison"] = project_opportunity_comparison_for_ai_delivery(
                build_integrated_comparison(opportunity_comparison_request, integrated_decision=integrated_decision,
                                            bind_scenarios=bind_integrated_scenarios))
        if include_thesis_discovery:
            from stocklookup_core.decision.current_evidence_bound_scenario import bind_integrated_scenarios
            from stocklookup_core.research.evidence_aware_candidate_comparison import build_thesis_discovery, verified_thesis_discovery
            if integrated_decision is None:
                raise ValueError("THESIS_DISCOVERY_REQUIRES_VERIFIED_INTEGRATED_DECISION")
            primary["thesis_opportunity_discovery"] = verified_thesis_discovery(
                build_thesis_discovery(integrated_decision=integrated_decision, bind_scenarios=bind_integrated_scenarios))
        _attach_pe_ttm_context(primary, operation, surface="PRIVATE_AI_HANDOFF")
        if opportunity_comparison_request is not None or include_thesis_discovery:
            # The comparison may involve tickers outside the primary card set, and
            # its compact numeric results need not retain method provenance.
            from stocklookup_core.evidence.iid_record_references import resolve_iid_record
            records = integrated_decision["records"]
            comparison_tickers = (records if include_thesis_discovery
                                  else opportunity_comparison_request["tickers"])
            if any(contains_algolab(resolve_iid_record(records[ticker])) for ticker in comparison_tickers):
                for key in ("selected_opportunity_comparison", "thesis_opportunity_discovery"):
                    if key in primary:
                        primary[key] = {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
        if contains_algolab(primary):
            # Comparison projections can contain peer percentiles without source-method
            # provenance; withhold them when the contributing handoff has restricted data.
            for key in ("selected_opportunity_comparison", "thesis_opportunity_discovery"):
                if key in primary:
                    primary[key] = {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
            primary = redact_algolab_handoff(primary)
        if can_reuse and not retain_delivery_companions:
            primary_bytes, spool, index = _serialize_primary_and_capture_invariant(primary)
            reuse_scope.clear()
            reuse_scope.entry = _DeliveryPrimaryReuseEntry(
                cache_key=cache_key,
                spool=spool,
                index=index,
                transformed_cards=cards,
                research_cohorts=product.get("research_cohorts"),
                scope=scope,
            )
            reuse_scope.stores += 1
        else:
            primary_bytes = (_canon(primary) + "\n").encode("utf-8")
    # Preseal consumes only this bundle. Do not construct and discard its full-universe
    # companion or Dashboard projection beside the caller-owned IID.
    if not retain_delivery_companions:
        return {"primary": primary_bytes}
    # Keep the bytes-returning contract, without a universe-sized Unicode row
    # list, joined string, newline copy and UTF-8 copy alive at the same time.
    full_hash, full_size = hashlib.sha256(), 0
    def write_companion(companion):
        nonlocal full_size
        for ticker in universe:
            context = _compact_context(ticker, operation, inputs, financial_context, integrated_overlay, _copy=False)
            if full_universe_subtree_codec:
                if contains_algolab(context):
                    context = redact_algolab_handoff(context)
                # Storage candidate, default off: lossless per-record subtree references
                # (record_subtree_refs/v1). Readers expand with decode_record.
                context = encode_record(context)
                encoded = _canon(context)
            else:
                encoded = _canon(context)
                if ("Algolab" in encoded or "ALGOLAB" in encoded or "algolab" in encoded) and contains_algolab(context):
                    encoded = _canon(redact_algolab_handoff(context))
            row = (encoded + "\n").encode("utf-8")
            if companion.write(row) != len(row):
                raise OSError("DELIVERY_COMPANION_SHORT_WRITE")
            full_hash.update(row)
            full_size += len(row)
    if full_universe_stream is None:
        with io.BytesIO() as companion:
            write_companion(companion)
            full_bytes = companion.getvalue()
    else:
        write_companion(full_universe_stream)
        full_bytes = None
    # Their last consumer is the companion; the cockpit needs only the overlay
    # header and its existing watchlist cards, not another full-universe graph.
    del integrated_overlay, primary
    projection = build_dashboard_projection(
        operation,
        integrated_decision=integrated_decision,
        daily_integrated_brief=daily_integrated_brief,
    )
    projection_bytes = (_canon(projection) + "\n").encode("utf-8")
    # Session operations are immutable/replayable.  A wall-clock timestamp would
    # change their bytes, so the manifest carries a transparent session-derived
    # creation marker rather than pretending a replay time is research evidence.
    created_at = f"{session}T00:00:00+00:00"
    manifest_payload = {
        "schema_version": "ai_research_bundle_manifest/v1",
        "session": session,
        "operation_identity": manifest["operation_identity"],
        "producer_head": manifest["producer_head"],
        "consumer_compatible_contract_version": "current_daily_decision_research_contract/v1",
        "primary_bundle_filename": PRIMARY_HUMAN_REVIEW_FILENAME,
        "full_universe_companion_filename": FULL_UNIVERSE_LOOKUP_FILENAME,
        "dashboard_projection_filename": "current_decision_cockpit_projection.json",
        "recommended_ai_inputs": routing,
        "artifact_roles": {
            PRIMARY_HUMAN_REVIEW_FILENAME: PRIMARY_HUMAN_REVIEW_ROLE,
            FULL_UNIVERSE_LOOKUP_FILENAME: FULL_UNIVERSE_COMPANION_ROLE,
        },
        "files": {
            PRIMARY_HUMAN_REVIEW_FILENAME: {"bytes": len(primary_bytes), "sha256": _hash_bytes(primary_bytes), "role": PRIMARY_HUMAN_REVIEW_ROLE},
            FULL_UNIVERSE_LOOKUP_FILENAME: {
                "bytes": full_size,
                "sha256": full_hash.hexdigest(),
                "record_count": len(universe),
                "role": FULL_UNIVERSE_COMPANION_ROLE,
                "not_primary_human_review_input": True,
                "ordering": "TICKER_ASCENDING_DETERMINISTIC_LOOKUP_NOT_SAMPLING",
                # Present only when encoded, so default-off manifest bytes are unchanged.
                **({"record_encoding": CODEC_VERSION,
                    "decode_with": "tools/extract_ai_ticker_context.py --bundle <this file> --ticker <TICKER>"}
                   if full_universe_subtree_codec else {}),
            },
            "current_decision_cockpit_projection.json": {"bytes": len(projection_bytes), "sha256": _hash_bytes(projection_bytes), "projection_identity": projection["projection_identity"]},
        },
        "source_artifact_identities": copy.deepcopy(product["source_artifact_identities"]),
        "financial_analysis_source_context_identity": (financial_context or {}).get("source_context_identity"),
        **({
            "integrated_delivery_contract": INTEGRATED_DELIVERY_CONTRACT,
            "integrated_investment_decision_product_identity": integrated_decision["artifact_identity"],
            "daily_integrated_decision_brief_identity": daily_integrated_brief.get("artifact_identity") if daily_integrated_brief else None,
        } if integrated_decision is not None else {}),
        "authority_boundary": boundary,
        "warnings": copy.deepcopy(manifest["warnings"]),
        "created_at": created_at,
        "creation_timestamp_basis": "SESSION_DERIVED_DETERMINISTIC_REPLAY",
        "entry_action_is_research_label_not_execution_instruction": True,
        "is_actionable": False,
        "no_alphabetical_sampling": True,
    }
    manifest_bytes = (_canon(manifest_payload) + "\n").encode("utf-8")
    brief = _session_brief(session, manifest["operation_identity"], product["artifact_identity"], list(manifest["warnings"]), scope)
    return {"primary": primary_bytes, "full_universe": full_bytes, "manifest": manifest_bytes, "brief": brief.encode("utf-8"), "projection": projection_bytes}
