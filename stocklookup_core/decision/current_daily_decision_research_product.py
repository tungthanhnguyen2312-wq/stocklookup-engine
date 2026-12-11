"""Current-session human-review product assembled only from existing research contracts."""
from __future__ import annotations

import copy
from collections import Counter
from typing import Any, Mapping

from stocklookup_core.evidence.field_identity import stable_id
from stocklookup_core.decision.current_research_decision_packet_product import attach_shadow_to_daily_product, markdown as packet_shadow_markdown
from stocklookup_core.research.owner_research_focus import broader_watchlist, owner_focus_tickers
from stocklookup_core.decision.shadow_security_recommendation import content_identity as shadow_security_recommendation_content_identity

CONTRACT_VERSION = "current_daily_decision_research_product/v2"
SHADOW_SECURITY_RECOMMENDATION_CONTRACT = "shadow_security_recommendation/v1"
WATCHLIST = broader_watchlist()
OWNER_FOCUS_TICKERS = owner_focus_tickers()
ABSENT_OWNER_FOCUS_STATUS = "OWNER_FOCUS_TICKER_ABSENT_FROM_CURRENT_SESSION_RESEARCH"
SECTOR_LAYER_VALUATION_GAP = "VALUATION_PEER_CONTEXT_UNAVAILABLE"
SECTOR_LAYER_VALUATION_SCOPE = "SECTOR_AWARE_RELATIVE_RESEARCH_LAYER_DOES_NOT_EVALUATE_VALUATION"
INTEGRATED_PEER_VERDICTS = frozenset({"CHEAP_VS_PEERS", "MID_RANGE_VS_PEERS", "EXPENSIVE_VS_PEERS"})
INTEGRATED_PEER_STATUS = "PEER_RELATIVE_RESEARCH_IN_INTEGRATED_DECISION"
# Complete human wording for every entry_state the 20-day tactical classifier can emit
# (watchlist_tactical_entry_classifier.ENTRY_STATES). ``None`` is the classifier's own
# "technical features unavailable" record; any other unmapped state fails loudly in
# ``human_use_language`` instead of silently reading as "technical evidence unavailable".
LANGUAGE = {"EARLY_REVERSAL_CANDIDATE": "early reversal / possible bottoming process", "BASE_BUILDING": "stabilizing / building a base", "BREAKOUT_READY": "breakout setup with current confirmation evidence", "UPTREND_CONFIRMED": "established uptrend; new-entry location must be assessed separately", "SIDEWAYS_NEUTRAL": "sideways / no current tactical edge", "DISTRIBUTION_RISK": "momentum deterioration / distribution risk", "DOWNTREND": "weak structure / avoid-new-entry context", "BREAKDOWN_RISK": "weak structure / avoid-new-entry context", "SELLING_PRESSURE_EASING": "below the 20-day average but selling pressure easing; not yet a confirmed reversal"}
NO_TACTICAL_CLASSIFICATION_LANGUAGE = "technical evidence unavailable / no current tactical classification"
TACTICAL_LENS_ROLE = "TACTICAL_20D_LENS_NOT_DECISION_CARD_BOUNDARY"
DECISION_CARD_SOURCE = "integrated_decision_v1 (decision_card_v1): trigger / invalidation / posture"


class UnmappedTacticalEntryStateError(ValueError):
    """A tactical entry_state has no human wording; never degrade it to 'unavailable'."""


def human_use_language(state: str | None) -> str:
    if state is None:
        return NO_TACTICAL_CLASSIFICATION_LANGUAGE
    try:
        return LANGUAGE[state]
    except KeyError:
        raise UnmappedTacticalEntryStateError(f"UNMAPPED_TACTICAL_ENTRY_STATE:{state}") from None


def _level(value: Any) -> str:
    return f"{value:g}" if isinstance(value, (int, float)) and not isinstance(value, bool) else "n/a"


def _pct(value: Any) -> str:
    return f"{value * 100:+.2f}%" if isinstance(value, (int, float)) and not isinstance(value, bool) else "n/a"


def decision_card_boundaries(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The decision card's own posture / trigger / invalidation, restated for communication.

    Pure presentation of an Integrated Decision record (the single source of truth for the
    actionable boundary). Nothing is recomputed: levels, distances, operators and the shared-level
    status are read verbatim. Two communication rules only:
    * a trigger level equal to the invalidation level (``SHARED_BOUNDARY``) is flagged
      ``DEGENERATE_TRIGGER_EQUALS_INVALIDATION`` and never presented as a separate entry
      invalidation;
    * an extended-after-trigger record (``EXTENDED_NO_CHASE`` with a fired trigger) keeps the setup
      visible with its retest reference: the fired trigger level (the pivot / top of base), which is
      the level the existing ACCUMULATE_ON_RETEST rule evaluates on a later pullback.
    """
    if not isinstance(record, Mapping) or not record.get("research_action_posture"):
        return None
    trigger = record.get("trigger") if isinstance(record.get("trigger"), Mapping) else {}
    invalidation = record.get("invalidation") if isinstance(record.get("invalidation"), Mapping) else {}
    t_level, i_level = trigger.get("trigger_level"), invalidation.get("invalidation_level")
    numeric = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (t_level, i_level))
    if invalidation.get("shared_level_status") == "SHARED_BOUNDARY" or (numeric and t_level == i_level):
        integrity = "DEGENERATE_TRIGGER_EQUALS_INVALIDATION"
    elif numeric:
        integrity = "DISTINCT_BOUNDARIES"
    else:
        integrity = "UNAVAILABLE_BOUNDARIES"
    t_op = (trigger.get("condition") or {}).get("operator") if isinstance(trigger.get("condition"), Mapping) else None
    i_op = (invalidation.get("condition") or {}).get("operator") if isinstance(invalidation.get("condition"), Mapping) else None
    retest = None
    if (record.get("posture_condition_class") == "EXTENDED_NO_CHASE" and trigger.get("trigger_state") == "TRIGGERED"
            and isinstance(t_level, (int, float)) and not isinstance(t_level, bool)):
        ctx = (((((((record.get("contextual_technical_context") or {}).get("projection") or {}).get("timeframes") or {})
                  .get("1D") or {}).get("features") or {}).get("structure") or {}).get("values") or {}).get("breakout") or {}
        prior_above = ctx.get("prior_close_above_pivot") if isinstance(ctx, Mapping) else None
        retest = {
            "reference_level": t_level,
            "reference": "FIRED_TRIGGER_LEVEL_PIVOT_TOP_OF_BASE",
            "invalidation_level": i_level if integrity == "DISTINCT_BOUNDARIES" and i_level < t_level else None,
            "triggered_same_session": ((prior_above is False) if isinstance(prior_above, bool) else None)
            if record.get("evidence_currency") == "CURRENT_SESSION" else False,
            "evaluation": "EXISTING_ACCUMULATE_ON_RETEST_RULE_ON_A_LATER_PIVOT_TEST_FROM_ABOVE",
            "is_actionable": False,
        }
    return {
        "source": DECISION_CARD_SOURCE,
        "decision_identity": record.get("decision_identity"),
        "posture": record.get("research_action_posture"),
        "posture_condition_class": record.get("posture_condition_class"),
        "tactical_phase": record.get("tactical_phase"),
        "why_now": record.get("why_now"),
        "trigger": {"trigger_type": trigger.get("trigger_type"), "trigger_level": t_level, "operator": t_op,
                    "trigger_state": trigger.get("trigger_state"), "distance_to_trigger_pct": trigger.get("distance_to_trigger_pct")},
        "invalidation": {"invalidation_level": i_level, "operator": i_op, "thesis_scope": invalidation.get("thesis_scope"),
                         "distance_to_invalidation_pct": invalidation.get("distance_to_invalidation_pct")},
        "boundary_integrity": integrity,
        "retest_boundary": retest,
        "is_actionable": False,
    }


def decision_card_trigger_text(boundaries: Mapping[str, Any]) -> str:
    trigger = boundaries.get("trigger") or {}
    if not isinstance(trigger.get("trigger_level"), (int, float)):
        return f"no defined structural trigger ({trigger.get('trigger_type') or 'NO_TRIGGER'}) [decision card]"
    text = (f"close {trigger.get('operator') or '>'} {_level(trigger['trigger_level'])} ({trigger.get('trigger_type')}; "
            f"{trigger.get('trigger_state')}; close vs trigger {_pct(trigger.get('distance_to_trigger_pct'))}) [decision card]")
    retest = boundaries.get("retest_boundary")
    if isinstance(retest, Mapping):
        when = "fired this session" if retest.get("triggered_same_session") is True else "fired"
        text += (f"; trigger {when} and price is extended -- do not chase; retest reference {_level(retest['reference_level'])} "
                 "(pivot / top of base)")
    return text


def decision_card_invalidation_text(boundaries: Mapping[str, Any]) -> str:
    invalidation = boundaries.get("invalidation") or {}
    if boundaries.get("boundary_integrity") == "DEGENERATE_TRIGGER_EQUALS_INVALIDATION":
        return (f"no separate entry invalidation: structural level {_level(invalidation.get('invalidation_level'))} equals the trigger "
                f"({invalidation.get('thesis_scope') or 'UNKNOWN'} scope; DEGENERATE_TRIGGER_EQUALS_INVALIDATION) [decision card]")
    if not isinstance(invalidation.get("invalidation_level"), (int, float)):
        return "no defensible structural invalidation level [decision card]"
    return (f"close {invalidation.get('operator') or '<'} {_level(invalidation['invalidation_level'])} (structural level, not a stop-loss; "
            f"close vs level {_pct(invalidation.get('distance_to_invalidation_pct'))}) [decision card]")


def reconcile_card_decision_boundaries(card: Any, integrated_record: Mapping[str, Any] | None) -> Any:
    """Return a copy of ``card`` whose trigger / invalidation / posture come from the decision card.

    Product V2 cards are built from the 20-day tactical classifier before the Integrated Decision
    exists; their ``trigger``/``invalidation`` texts are that lens's MA20 conditions. When the same
    session's Integrated Decision record exists, the card's ``trigger``/``invalidation`` restate the
    decision card's boundaries (single source of truth) and the tactical texts move, verbatim, under
    ``tactical_lens`` with an explicit non-boundary role. Without a record the card is unchanged.
    """
    if not isinstance(card, Mapping):
        return copy.deepcopy(card)
    boundaries = decision_card_boundaries(integrated_record)
    if boundaries is None or "decision_card_boundaries" in card:
        return copy.deepcopy(card)
    result = copy.deepcopy(dict(card))
    result["tactical_lens"] = {"role": TACTICAL_LENS_ROLE, "confirmation_trigger": result.get("trigger"),
                               "invalidation": result.get("invalidation")}
    result["decision_card_boundaries"] = boundaries
    result["trigger"] = decision_card_trigger_text(boundaries)
    result["invalidation"] = decision_card_invalidation_text(boundaries)
    return result


def content_identity(artifact: Mapping[str, Any]) -> dict[str, str]:
    payload = copy.deepcopy(dict(artifact)); payload.pop("artifact_sha256", None); payload.pop("artifact_identity", None)
    digest = stable_id(payload)
    return {"artifact_sha256": digest, "artifact_identity": "current_daily_decision_research_product:" + digest}


def _peer_summary(peer: Mapping[str, Any] | None, entry_state: str | None) -> dict[str, Any]:
    peer = peer or {}; technical = peer.get("technical_peer_context") or {}; metrics = technical.get("metrics") or {}
    unusual = [f"{name}:{value.get('descriptive_bucket')}" for name, value in metrics.items() if value.get("status") == "AVAILABLE" and value.get("descriptive_bucket") in {"UPPER_QUARTILE", "LOWER_QUARTILE"}]
    ordinary = [f"{name}:{value.get('descriptive_bucket')}" for name, value in metrics.items() if value.get("status") == "AVAILABLE" and value.get("descriptive_bucket") not in {"UPPER_QUARTILE", "LOWER_QUARTILE"}]
    distribution = technical.get("tactical_state_distribution") or {}; shared = distribution.get(entry_state, 0) >= max(1, technical.get("eligible_count", 0) / 2)
    return {"peer_group": (peer.get("peer_membership") or {}).get("peer_group_label"), "peer_group_level": (peer.get("peer_membership") or {}).get("peer_group_level"), "peer_group_size": (peer.get("peer_membership") or {}).get("member_count"), "what_is_unusual": unusual or ["NO_EXTREME_RETAINED_PEER_POSITION"], "what_is_not_unusual": ordinary or ["NO_COMPARABLE_PEER_METRIC"], "context_status": technical.get("status", "UNAVAILABLE"), "stock_specific_vs_sector_wide": "PEER_SHARED_STATE" if technical.get("status") == "AVAILABLE" and shared else "NOT_DETERMINED_OR_MIXED", "expectations_context": peer.get("expectations_context"), "limitations": peer.get("data_gaps") or []}


def _fundamental_summary(fundamental: Mapping[str, Any] | None) -> dict[str, Any]:
    row = fundamental or {}; context = row.get("fundamental_trajectory_context") or {}; alignment = context.get("revenue_vs_earnings_alignment")
    summary = {"authority_tier": row.get("authority_tier"), "revenue_direction": context.get("revenue_direction"), "earnings_direction": context.get("earnings_direction"), "revenue_vs_earnings_alignment": alignment, "operating_cash_flow_direction": context.get("operating_cash_flow_direction"), "limitations": context.get("data_limitations") or context.get("unavailable_or_partial_reasons") or ["FUNDAMENTAL_CONTEXT_UNAVAILABLE"]}

    if row.get("official_income_research_context") is not None:
        summary["official_income_research_context"] = copy.deepcopy(row["official_income_research_context"])
    if row.get("interim_earnings_cash_research_context") is not None:
        summary["interim_earnings_cash_research_context"] = copy.deepcopy(row["interim_earnings_cash_research_context"])
    return summary


def _valuation_summary(valuation: Mapping[str, Any] | None, peer: Mapping[str, Any] | None) -> dict[str, Any]:
    valuation = valuation or {}; shadow = valuation.get("shadow_proxy_valuation") or {}; metrics = shadow.get("metrics") or {}
    return {"strict_valuation_status": valuation.get("status", "UNAVAILABLE"), "shadow_proxy_available": any(value.get("status") == "SHADOW_PROXY_READY" for value in metrics.values() if isinstance(value, Mapping)), "shadow_authority": shadow.get("authority_tier"), "peer_valuation_status": ((peer or {}).get("valuation_peer_context") or {}).get("status", SECTOR_LAYER_VALUATION_GAP), "peer_valuation_status_scope": SECTOR_LAYER_VALUATION_SCOPE, "authority_warning": "Shadow proxy is descriptive/non-authoritative and not common-shares-outstanding basis; the shadow proxy supports no cheap/expensive or fair-value conclusion."}


def reconcile_card_peer_valuation(card: Any, integrated_record: Mapping[str, Any] | None) -> Any:
    """Return a copy of ``card`` whose peer-valuation statements agree with its Integrated Decision record.

    The sector-aware layer never evaluates valuation, so its fixed ``VALUATION_PEER_CONTEXT_UNAVAILABLE``
    describes that layer only.  When the same session's Integrated Decision record carries a governed
    peer-relative verdict, the card must not also assert the peer valuation is a data gap.  The verdict is
    referenced, never recomputed or copied into a new claim; strict valuation and the shadow-proxy warning
    are unchanged.  Without a verdict the card keeps its original (truthful) gap statements.
    """
    if not isinstance(card, Mapping) or not isinstance(card.get("valuation_context"), Mapping):
        return copy.deepcopy(card)
    result = copy.deepcopy(dict(card))
    summary = (integrated_record or {}).get("valuation_context_summary") if isinstance(integrated_record, Mapping) else None
    state = summary.get("peer_relative_state") if isinstance(summary, Mapping) else None
    valuation = result["valuation_context"]
    layer_status = valuation.get("peer_valuation_status")
    if state not in INTEGRATED_PEER_VERDICTS:
        valuation["peer_valuation_reconciliation"] = {"status": "NO_INTEGRATED_PEER_VERDICT", "integrated_peer_relative_state": state,
                                                      "sector_aware_layer_status": layer_status, "is_actionable": False}
        return result
    valuation["peer_valuation_status"] = INTEGRATED_PEER_STATUS
    valuation["peer_valuation_reconciliation"] = {
        "status": "INTEGRATED_PEER_VERDICT_REFERENCED", "integrated_peer_relative_state": state,
        "source_field": "integrated_decision_v1.valuation_context_summary.peer_relative_state",
        "peer_relative_basis": copy.deepcopy(summary.get("peer_relative_basis")),
        "cohort_methodology": "same_method_same_basis_peer_cohort/v1",
        "cohort_scope": "SAME_METHOD_SAME_BASIS_COHORT_NOT_INDUSTRY_RESTRICTED",
        "sector_aware_layer_status": layer_status, "is_actionable": False,
    }
    peer = result.get("peer_context")
    if isinstance(peer, dict):
        peer["limitations"] = [item for item in peer.get("limitations") or [] if item != SECTOR_LAYER_VALUATION_GAP]
        expectations = peer.get("expectations_context")
        if isinstance(expectations, dict):
            expectations["counter_evidence"] = [item for item in expectations.get("counter_evidence") or [] if item != SECTOR_LAYER_VALUATION_GAP]
    claims = result.get("thesis_counter_thesis")
    if isinstance(claims, dict) and isinstance(claims.get("counter_thesis"), list):
        counter = [item for item in claims["counter_thesis"]
                   if not (isinstance(item, Mapping) and item.get("type") == "DATA_GAP" and item.get("claim") == SECTOR_LAYER_VALUATION_GAP)]
        claims["counter_thesis"] = counter or [{"type": "DATA_GAP", "claim": "No separate retained counter-evidence item is available.", "evidence_field": "tactical.evidence_against", "authority": "UNAVAILABLE"}]
    return result


def _claims(ticker: str, tactical: Mapping[str, Any], peer: Mapping[str, Any], fundamental: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    state = tactical.get("entry_state")
    thesis = [{"type": "FACT", "claim": f"Current deterministic entry state is {state or 'NOT_AVAILABLE'}.", "evidence_field": "tactical.entry_state", "authority": "CURRENT_DETERMINISTIC_RESEARCH"}]
    thesis += [{"type": "INFERENCE", "claim": reason, "evidence_field": "tactical.evidence_for", "authority": "CURRENT_DETERMINISTIC_RESEARCH"} for reason in (tactical.get("evidence_for") or [])]
    counter = [{"type": "INFERENCE", "claim": reason, "evidence_field": "tactical.evidence_against", "authority": "CURRENT_DETERMINISTIC_RESEARCH"} for reason in (tactical.get("evidence_against") or [])]
    counter += [{"type": "DATA_GAP", "claim": gap, "evidence_field": "peer_relative.data_gaps", "authority": "BLOCKED_OR_UNAVAILABLE"} for gap in (peer.get("data_gaps") or [])]
    questions = [{"type": "QUESTION_TO_VERIFY", "claim": tactical.get("confirmation_trigger") or "No retained confirmation trigger is available.", "evidence_field": "tactical.confirmation_trigger", "authority": "CURRENT_DETERMINISTIC_RESEARCH"}]
    if not fundamental.get("fundamental_trajectory_context"): questions.append({"type": "QUESTION_TO_VERIFY", "claim": "Can retained fundamental trajectory evidence become available without changing authority?", "evidence_field": "fundamental.fundamental_trajectory_context", "authority": "UNAVAILABLE"})
    return {"thesis": thesis, "counter_thesis": counter or [{"type": "DATA_GAP", "claim": "No separate retained counter-evidence item is available.", "evidence_field": "tactical.evidence_against", "authority": "UNAVAILABLE"}], "questions_to_verify": questions}


def _corporate_summary(corporate: Mapping[str, Any] | None) -> dict[str, Any]:
    corporate = corporate or {}; research = corporate.get("catalyst_research") or {}
    events = corporate.get("events") or []
    questions = research.get("watch_for_confirmation") or corporate.get("data_gaps")
    if not questions:
        questions = ["Verify whether later retained official disclosure changes this event's status or current relevance."] if events else ["No retained corporate intelligence evidence; verify through an approved source route."]
    return {"status": corporate.get("intelligence_disposition", "UNAVAILABLE"), "what_changed": research.get("recent_material_events") or [], "current_catalysts_or_risks": {"observed": research.get("observed_catalysts") or [], "adverse": research.get("adverse_event_risks") or []}, "confirmed": [{"event_id": event.get("event_id"), "status": event.get("status"), "evidence_identity": event.get("evidence_identity")} for event in events], "planned_or_pending": research.get("watch_for_execution") or [], "what_to_verify": questions, "source_authority_and_freshness": [{"event_id": event.get("event_id"), "authority_tier": event.get("authority_tier"), "freshness": event.get("freshness")} for event in events], "is_actionable": False}


def _strategy_summary(strategy: Mapping[str, Any] | None) -> dict[str, Any]:
    strategy = strategy or {}; rows = []
    for strategy_id, item in sorted((strategy.get("strategies") or {}).items()):
        requirements = item.get("requirements") or []
        reasons = [requirement.get("reason") for requirement in requirements if requirement.get("status") != "SATISFIED"]
        rows.append({"strategy_id": strategy_id, "strategy_version": item.get("strategy_version"), "status": item.get("status"), "why": (item.get("evidence_for") or reasons)[:2], "limitations": (item.get("limitations") or [])[:1]})
    return {"status": strategy.get("record_strategy_state", "UNAVAILABLE"), "eligible_strategy_ids": strategy.get("eligible_strategy_ids") or [], "strategies": rows, "tactical_relationship": strategy.get("tactical_context") or {}, "scenario_relationship": strategy.get("scenario_context") or {}, "source_artifact_identity": strategy.get("source_artifact_identity"), "is_actionable": False}


def _flow_summary(flow: Mapping[str, Any] | None) -> dict[str, Any]:
    flow = flow or {}
    if not flow: return {"status": "FLOW_UNAVAILABLE", "limitations": ["No current provider-scoped flow artifact is bound to this card."]}
    return {"status": "AVAILABLE" if flow.get("coverage", {}).get("available_dimensions", 0) else "FLOW_UNAVAILABLE", "traded_value_composition": {key: flow.get("traded_value", {}).get(key) for key in ("state", "put_through_share_of_total")}, "foreign_flow": flow.get("foreign_flow", {}).get("state"), "foreign_room": flow.get("foreign_room", {}).get("state"), "proprietary_flow": flow.get("proprietary_flow", {}).get("state"), "active_order": {key: flow.get("active_order_context", {}).get(key) for key in ("state", "active_net_ratio")}, "price_flow_relationships": flow.get("price_flow_relationships") or [], "limitations": ["Descriptive provider evidence only; causality, institutional intent, sizing, and execution are unknown/not emitted."]}


def _research_priority_summary(opportunity_record: Mapping[str, Any] | None) -> dict[str, Any]:
    if not opportunity_record:
        return {"status": "NOT_IN_RESEARCH_PRIORITY_QUEUE"}
    return {"status": "AVAILABLE", "research_priority_tier": opportunity_record.get("research_priority_tier"), "eligible_strategies": list(opportunity_record.get("eligible_strategies") or []), "lane_specific_priority": dict(opportunity_record.get("lane_specific_priority") or {}), "entry_relevant": opportunity_record.get("entry_relevant"), "priority_reasons": list(opportunity_record.get("priority_reasons") or []), "blocking_reasons": list(opportunity_record.get("blocking_reasons") or []), "authority_note": "research_priority_tier is a research-lane priority signal; it is separate from current_decision_state (tactical_state/entry_action/position_sizing_status), and PRIORITY_NOW is never BUY_NOW, full-position-ready, or sizing-ready."}


def _verified_shadow_security_recommendation(artifact: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    """Fail closed on a missing, malformed, or tampered shadow recommendation artifact."""
    if not isinstance(artifact, Mapping):
        return None
    if artifact.get("contract_version") != SHADOW_SECURITY_RECOMMENDATION_CONTRACT:
        return None
    if shadow_security_recommendation_content_identity(artifact).get("artifact_sha256") != artifact.get("artifact_sha256"):
        return None
    if not isinstance(artifact.get("records"), Mapping):
        return None
    return artifact


def _upstream_shadow_record(ticker: str, shadow: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    if shadow is None:
        return None
    record = shadow["records"].get(ticker)
    return record if isinstance(record, Mapping) and record.get("ticker") == ticker else None


def _retained_recommendation(ticker: str, session: str, shadow: Mapping[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Retain the existing shadow security recommendation for one ticker verbatim.

    Never translates, derives, or recomputes a label. A non-matching session, an absent
    upstream artifact, or an absent ticker all become explicit unavailability -- never a
    silently relabeled or misdated "current" recommendation.
    """
    base = {"source_artifact_identity": (shadow or {}).get("artifact_identity"), "target_session": session}
    if shadow is None:
        return None, {**base, "status": "UNAVAILABLE", "reason": "UPSTREAM_SHADOW_SECURITY_RECOMMENDATION_NOT_SUPPLIED_OR_UNVERIFIED", "source_as_of_session": None}
    record = _upstream_shadow_record(ticker, shadow)
    if record is None:
        return None, {**base, "status": "UNAVAILABLE", "reason": "TICKER_NOT_IN_UPSTREAM_SHADOW_SECURITY_RECOMMENDATION", "source_as_of_session": (shadow.get("metadata") or {}).get("as_of_session")}
    rec = record.get("recommendation")
    as_of = rec.get("as_of_session") if isinstance(rec, Mapping) else None
    if not isinstance(rec, Mapping) or not isinstance(as_of, str):
        return None, {**base, "status": "UNAVAILABLE", "reason": "UPSTREAM_RECOMMENDATION_MALFORMED", "source_as_of_session": as_of}
    if as_of != session:
        return None, {**base, "status": "UNAVAILABLE", "reason": "SESSION_MISMATCH_UPSTREAM_RECOMMENDATION_NOT_SAME_SESSION", "source_as_of_session": as_of}
    retained = {
        **copy.deepcopy(rec),
        "source_contract_version": shadow.get("contract_version"),
        "source_artifact_identity": shadow.get("artifact_identity"),
        "source_artifact_sha256": shadow.get("artifact_sha256"),
        "warnings": list(record.get("warnings") or []),
        "authority_boundaries": copy.deepcopy(record.get("authority_boundaries") or {}),
        "integrity_status": record.get("integrity_status"),
    }
    return retained, {**base, "status": "RETAINED", "reason": None, "source_as_of_session": as_of}


def _retained_fundamental_invalidation(ticker: str, session: str, shadow: Mapping[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Retain the existing structured fundamental-invalidation boundary for one ticker verbatim.

    Consumes shadow_security_recommendation's own retained `fundamental_invalidation` field
    only; this bundle builder never derives or recomputes a boundary from raw fundamentals.
    """
    base = {"source_artifact_identity": (shadow or {}).get("artifact_identity"), "target_session": session}
    if shadow is None:
        return None, {**base, "status": "UNAVAILABLE", "reason": "UPSTREAM_SHADOW_SECURITY_RECOMMENDATION_NOT_SUPPLIED_OR_UNVERIFIED", "source_as_of_session": None}
    record = _upstream_shadow_record(ticker, shadow)
    if record is None:
        return None, {**base, "status": "UNAVAILABLE", "reason": "TICKER_NOT_IN_UPSTREAM_SHADOW_SECURITY_RECOMMENDATION", "source_as_of_session": (shadow.get("metadata") or {}).get("as_of_session")}
    inv = record.get("fundamental_invalidation")
    rec = record.get("recommendation")
    as_of = rec.get("as_of_session") if isinstance(rec, Mapping) else None
    if not isinstance(inv, Mapping) or not isinstance(as_of, str):
        return None, {**base, "status": "UNAVAILABLE", "reason": "UPSTREAM_FUNDAMENTAL_INVALIDATION_MALFORMED", "source_as_of_session": as_of}
    if as_of != session:
        return None, {**base, "status": "UNAVAILABLE", "reason": "SESSION_MISMATCH_UPSTREAM_FUNDAMENTAL_INVALIDATION_NOT_SAME_SESSION", "source_as_of_session": as_of}
    retained = {
        **copy.deepcopy(inv),
        "source_contract_version": shadow.get("contract_version"),
        "source_artifact_identity": shadow.get("artifact_identity"),
        "source_artifact_sha256": shadow.get("artifact_sha256"),
    }
    return retained, {**base, "status": "RETAINED", "reason": None, "source_as_of_session": as_of}


def attach_decision_context(cards: dict[str, dict[str, Any]], *, session: str, shadow_security_recommendation: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Retain existing shadow-recommendation and structured fundamental-invalidation context.

    Opt-in and additive: absent/invalid upstream leaves every card with explicit, reason-coded
    unavailability rather than a missing field. Mutates and returns `cards` in place so it can be
    reused identically by the live builder and by bounded replay/validation reconstruction.
    """
    verified = _verified_shadow_security_recommendation(shadow_security_recommendation)
    for ticker, card in cards.items():
        card["recommendation"], card["recommendation_retention"] = _retained_recommendation(ticker, session, verified)
        card["fundamental_invalidation"], card["fundamental_invalidation_retention"] = _retained_fundamental_invalidation(ticker, session, verified)
    return cards


def _card(ticker: str, tactical: Mapping[str, Any], peer: Mapping[str, Any] | None, fundamental: Mapping[str, Any] | None, valuation: Mapping[str, Any] | None, scenario: Mapping[str, Any] | None, corporate: Mapping[str, Any] | None = None, strategy: Mapping[str, Any] | None = None, flow: Mapping[str, Any] | None = None, opportunity_record: Mapping[str, Any] | None = None) -> dict[str, Any]:
    state = tactical.get("entry_state"); peer = peer or {}; fundamental = fundamental or {}; scenario = scenario or {}
    return {"ticker": ticker, "status": "AVAILABLE", "current_decision_state": {"ticker_structure_state": tactical.get("ticker_structure_state"), "entry_state": state, "entry_action": tactical.get("entry_action"), "entry_action_is_research_label_not_execution_instruction": True, "horizon": tactical.get("horizon"), "human_use_language": human_use_language(state), "is_actionable": False, "requires_human_review": True, "position_sizing_status": tactical.get("position_sizing_status", "NOT_EVALUATED")}, "why_it_is_on_radar": {"deterministic_reasons": tactical.get("evidence_for") or [], "evidence_for": tactical.get("evidence_for") or []}, "what_argues_against": {"evidence_against": tactical.get("evidence_against") or [], "conflicts": scenario.get("key_driver_conflicts") or [], "limitations": (tactical.get("data_quality") or {}).get("warnings") or []}, "peer_context": _peer_summary(peer, state), "fundamental_context": _fundamental_summary(fundamental), "valuation_context": _valuation_summary(valuation, peer), "market_flow_positioning": _flow_summary(flow), "corporate_intelligence_context": _corporate_summary(corporate), "strategy_fit": _strategy_summary(strategy), "research_priority": _research_priority_summary(opportunity_record), "scenario": {"bear_case": scenario.get("bear_case"), "base_case": scenario.get("base_case"), "bull_case": scenario.get("bull_case"), "probability_status": scenario.get("probability_status", "UNKNOWN_UNCALIBRATED")}, "trigger": tactical.get("confirmation_trigger"), "invalidation": tactical.get("invalidation"), "data_quality": tactical.get("data_quality") or {}, "thesis_counter_thesis": _claims(ticker, tactical, peer, fundamental), "authority_limitations": ["Strategy eligibility is distinct from entry action, scenario, and portfolio action.", "Research priority tier is distinct from entry action, is_full_position_ready, and position_sizing_status.", "Entry action is a tactical research-state label only, not a recommendation, suggested trade, or execution authority.", "No target, probability, ranking, recommendation, sizing, portfolio, or execution instruction."], "is_actionable": False, "entry_action_is_research_label_not_execution_instruction": True}


def is_present_research_card(card: Mapping[str, Any] | None) -> bool:
    return isinstance(card, Mapping) and card.get("status") != ABSENT_OWNER_FOCUS_STATUS


def _absent_owner_focus_card(ticker: str) -> dict[str, Any]:
    """Explicit absence for an owner-focus ticker with no current-session tactical card."""
    return {
        "ticker": ticker,
        "status": ABSENT_OWNER_FOCUS_STATUS,
        "current_decision_state": {
            "ticker_structure_state": None,
            "entry_state": None,
            "entry_action": None,
            "entry_action_is_research_label_not_execution_instruction": True,
            "horizon": None,
            "human_use_language": "owner-focus ticker has no current-session tactical research card",
            "is_actionable": False,
            "requires_human_review": True,
            "position_sizing_status": "NOT_EVALUATED",
        },
        "why_it_is_on_radar": {"deterministic_reasons": [], "evidence_for": []},
        "what_argues_against": {"evidence_against": [], "conflicts": [], "limitations": [ABSENT_OWNER_FOCUS_STATUS]},
        "peer_context": {"peer_group": None, "peer_group_level": None, "peer_group_size": None, "what_is_unusual": [], "what_is_not_unusual": [], "context_status": "UNAVAILABLE", "stock_specific_vs_sector_wide": "NOT_DETERMINED_OR_MIXED", "expectations_context": None, "limitations": [ABSENT_OWNER_FOCUS_STATUS]},
        "fundamental_context": {"authority_tier": None, "limitations": [ABSENT_OWNER_FOCUS_STATUS]},
        "valuation_context": {"strict_valuation_status": "UNAVAILABLE", "shadow_proxy_available": False, "authority_warning": "No current-session research card."},
        "market_flow_positioning": {"status": "FLOW_UNAVAILABLE", "limitations": [ABSENT_OWNER_FOCUS_STATUS]},
        "corporate_intelligence_context": {"status": "NO_RETAINED_INTELLIGENCE", "what_changed": [], "current_catalysts_or_risks": {"observed": [], "adverse": []}, "confirmed": [], "planned_or_pending": [], "what_to_verify": ["Owner-focus ticker has no current-session research card; do not invent one."], "source_authority_and_freshness": [], "is_actionable": False},
        "strategy_fit": {"status": "UNAVAILABLE", "eligible_strategy_ids": [], "strategies": [], "tactical_relationship": {}, "scenario_relationship": {}, "source_artifact_identity": None, "is_actionable": False},
        "research_priority": {"status": "NOT_IN_RESEARCH_PRIORITY_QUEUE"},
        "scenario": {"bear_case": None, "base_case": None, "bull_case": None, "probability_status": "UNKNOWN_UNCALIBRATED"},
        "trigger": None,
        "invalidation": None,
        "data_quality": {},
        "thesis_counter_thesis": {"thesis": [], "counter_thesis": [], "questions_to_verify": []},
        "authority_limitations": ["Absence is explicit. Do not invent a card, ranking, or recommendation.", "Entry action is a tactical research-state label only, not a recommendation or execution instruction.", "No target, probability, ranking, recommendation, sizing, portfolio, or execution instruction."],
        "is_actionable": False,
        "entry_action_is_research_label_not_execution_instruction": True,
    }


def build(*, descriptive: Mapping[str, Any], tactical: Mapping[str, Any], peer_relative: Mapping[str, Any], fundamental: Mapping[str, Any], valuation: Mapping[str, Any], scenario: Mapping[str, Any], triage: Mapping[str, Any], corporate_intelligence: Mapping[str, Any] | None = None, strategy_classification: Mapping[str, Any] | None = None, portfolio_risk: Mapping[str, Any] | None = None, macro_context: Mapping[str, Any] | None = None, market_flow_positioning: Mapping[str, Any] | None = None, opportunity_decision_queue: Mapping[str, Any] | None = None, current_research_decision_packet: Mapping[str, Any] | None = None, shadow_security_recommendation: Mapping[str, Any] | None = None) -> dict[str, Any]:
    d, t, p, f, v, s = descriptive["records"], tactical["records"], peer_relative["records"], fundamental["records"], valuation["records"], scenario["records"]
    groups = {"EARLY_REVERSAL": "EARLY_REVERSAL_CANDIDATE", "BASE_BUILDING": "BASE_BUILDING", "BREAKOUT_CONFIRMATION": "BREAKOUT_READY", "UPTREND_ESTABLISHED_STRENGTH": "UPTREND_CONFIRMED", "DISTRIBUTION_OR_BREAKDOWN_RISK": {"DISTRIBUTION_RISK", "BREAKDOWN_RISK", "DOWNTREND"}}
    cohorts = {name: [ticker for ticker in sorted(t) if (t[ticker].get("entry_state") in state if isinstance(state, set) else t[ticker].get("entry_state") == state)] for name, state in groups.items()}
    high_priority = [row["ticker"] for row in triage.get("high_priority_review_eligible_records", []) if isinstance(row, Mapping)]
    entry_source = triage.get("all_entry_relevant_records", {}); entry_rows = [row for rows in entry_source.values() for row in rows] if isinstance(entry_source, Mapping) else entry_source; entry_90 = [row["ticker"] for row in entry_rows if isinstance(row, Mapping)]
    c = (corporate_intelligence or {}).get("records") or {}; strategies = (strategy_classification or {}).get("records") or {}; flows = (market_flow_positioning or {}).get("records") or {}
    opportunity_records = (opportunity_decision_queue or {}).get("records") or {}
    # Deliberately not unioned into `detailed`: embedding all ~190 PRIORITY_NOW cards here would
    # recreate the "one flat high-priority list" the decision queue exists to avoid. The full
    # PRIORITY_NOW dataset is exposed separately (research_priority_queue below + the standalone
    # daily_opportunity_decision_queue artifact); only cards already selected by existing rules
    # additionally show their research-priority context here.
    detailed = sorted(set(WATCHLIST) | set(OWNER_FOCUS_TICKERS) | set(high_priority) | set(entry_90))
    cards = {}
    for ticker in detailed:
        if ticker in t:
            cards[ticker] = _card(ticker, t.get(ticker) or {}, p.get(ticker), f.get(ticker), v.get(ticker), s.get(ticker), c.get(ticker), ({**strategies.get(ticker, {}), "source_artifact_identity": (strategy_classification or {}).get("artifact_identity")} if ticker in strategies else None), flows.get(ticker), opportunity_records.get(ticker))
        elif ticker in OWNER_FOCUS_TICKERS:
            cards[ticker] = _absent_owner_focus_card(ticker)
    attach_decision_context(cards, session=descriptive["session"], shadow_security_recommendation=shadow_security_recommendation)
    breadth = descriptive["market_breadth"]
    market_brief = {"source_market_session": descriptive["session"], "coverage": {"input_candidates": descriptive["validation"]["coverage"]["input_candidates"], "current_active_equity_denominator": breadth["current_active_equity_denominator"], "observed_session_cohort": breadth["observed_session_cohort"], "same_session_technical_feature_available_count": breadth["same_session_technical_feature_available_count"]}, "breadth_state": breadth["breadth_descriptor"]["descriptor"], "momentum_state": breadth["momentum_descriptor"]["descriptor"], "trend_state": breadth["trend"], "volatility_context": breadth["volatility"], "market_scenario_context": tactical.get("market_state"), "data_quality_limitations": [breadth["quality_state"], "NOT_AUTHORITATIVE_ACTIVE_UNIVERSE", "VOLATILITY_CONTEMPORANEOUS_CROSS_SECTION_ONLY"]}
    artifact = {"schema_version": "2.2.0", "contract_version": CONTRACT_VERSION, "session": descriptive["session"], "source_artifact_identities": {"descriptive": descriptive["artifact_identity"], "tactical": tactical["artifact_identity"], "peer_relative": peer_relative["artifact_identity"], "fundamental": fundamental["artifact_identity"], "valuation": valuation["artifact_identity"], "scenario": scenario["artifact_identity"], "triage": triage["artifact_identity"], "corporate_intelligence": (corporate_intelligence or {}).get("artifact_identity"), "strategy_classification": (strategy_classification or {}).get("artifact_identity"), "portfolio_risk": (portfolio_risk or {}).get("artifact_identity"), "market_flow_positioning": (market_flow_positioning or {}).get("artifact_identity")}, "market_brief": market_brief, "portfolio_risk": portfolio_risk, "research_cohorts": {name: {"membership_rule": "EXISTING_TACTICAL_ENTRY_STATE", "tickers": values, "count": len(values), "ordering": "TICKER_ASCENDING_NOT_RANKING"} for name, values in cohorts.items()}, "watchlist": {"tickers": list(WATCHLIST), "cards_available": sum(ticker in cards and is_present_research_card(cards.get(ticker)) for ticker in WATCHLIST), "role": "BROADER_WATCHLIST_NOT_PORTFOLIO_HOLDINGS", "is_portfolio_holdings": False}, "owner_focus": {"tickers": list(OWNER_FOCUS_TICKERS), "cards_available": sum(is_present_research_card(cards.get(ticker)) for ticker in OWNER_FOCUS_TICKERS), "missing": [ticker for ticker in OWNER_FOCUS_TICKERS if not is_present_research_card(cards.get(ticker))], "role": "OWNER_FOCUS_REVIEW_SCOPE", "is_portfolio_holdings": False, "is_actionable": False}, "high_priority_full_universe_review_set": {"tickers": high_priority, "count": len(high_priority), "outside_watchlist": sorted(set(high_priority) - set(WATCHLIST)), "meaning": "Candidates for human research, not portfolio/watchlist inclusion.", "relationship_to_research_priority_queue": "This is the pre-existing tactical entry-timing review policy (a subset of research priority scoped to entry-relevant tactical states); it is not the full research-priority dataset. See research_priority_queue for the complete PRIORITY_NOW set and lane-specific queues."}, "detailed_research_cards": cards, "aggregate_validation": {"entry_relevant_90_count": len(entry_90), "detailed_card_count": len(cards), "scenario_disposition_counts": dict(sorted(Counter((s.get(ticker) or {}).get("scenario_disposition", "UNAVAILABLE") for ticker in cards).items()))}, "risk_data_gap_panel": {"technical_unavailable": sum(not bool((row.get("data_quality") or {}).get("technical_eligible")) for row in t.values()), "peer_context_unavailable": sum((row.get("technical_peer_context") or {}).get("status") != "AVAILABLE" for row in p.values()), "fundamental_context_unavailable": sum(ticker not in f for ticker in d), "valuation_peer_context_unavailable": len(d), "strict_valuation_ready": 0, "corporate_intelligence_unavailable": sum(card["corporate_intelligence_context"]["status"] == "NO_RETAINED_INTELLIGENCE" for card in cards.values()), "strategy_classification_unavailable": sum(card["strategy_fit"]["status"] == "UNAVAILABLE" for card in cards.values()), "market_flow_unavailable": sum(card["market_flow_positioning"]["status"] == "FLOW_UNAVAILABLE" for card in cards.values())}, "what_to_verify_next": ["Use each card's exact confirmation trigger and invalidation; do not substitute new thresholds.", "Flow/positioning is descriptive provider evidence only; verify exact session, source and limitations before interpretation.", "Strategy fit is a deterministic research classification, not an entry action or BUY instruction.", "Resolve retained fundamental and peer-context gaps only through their source contracts.", "Verify corporate event execution only through retained approved official evidence; planned/approved is not executed.", "Strict valuation remains unavailable under current share/financial authority; a research peer-relative valuation verdict, where present, is carried only by integrated_decision_v1 with its own cohort basis and limitations."], "authority_boundary": {"research_human_review_only": True, "is_actionable": False, "recommendation": "NOT_EMITTED", "probability": "UNKNOWN_UNCALIBRATED", "target_price_ranking_sizing_execution": "NOT_EMITTED", "entry_action_is_research_label_not_execution_instruction": True, "owner_focus_is_not_portfolio_holdings": True}}
    if portfolio_risk is None:
        artifact["source_artifact_identities"].pop("portfolio_risk")
        artifact.pop("portfolio_risk")
    if macro_context is not None:
        artifact["macro_context"] = macro_context
        artifact["source_artifact_identities"]["macro"] = macro_context.get("macro_artifact_identity")
    if opportunity_decision_queue is not None:
        summary = opportunity_decision_queue["entry_relevant_summary"]
        artifact["research_priority_queue"] = {
            "source_artifact_identity": opportunity_decision_queue["artifact_identity"],
            "meaning": "The complete current-session research-priority dataset across all strategy lanes (not entry timing; see entry_relevant on each record and current_decision_state.entry_action on each card).",
            "entry_relevant_summary": dict(summary),
            "full_priority_now_count": len(opportunity_decision_queue["full_priority_now"]),
            "lane_queue_counts": {lane: info["count"] for lane, info in opportunity_decision_queue["lane_queues"].items()},
            "multi_strategy_count": opportunity_decision_queue["multi_strategy"]["count"],
            "legacy_comparison_summary": {"legacy_high_priority_count": opportunity_decision_queue["legacy_comparison"]["legacy_high_priority_count"], "agreement_count": opportunity_decision_queue["legacy_comparison"]["agreement_count"], "newly_surfaced_count": len(opportunity_decision_queue["legacy_comparison"]["newly_surfaced"]), "downgraded_count": len(opportunity_decision_queue["legacy_comparison"]["downgraded"])},
            "authority_boundary": dict(opportunity_decision_queue["authority_boundary"]),
        }
        artifact["source_artifact_identities"]["opportunity_decision_queue"] = opportunity_decision_queue["artifact_identity"]
    verified_shadow_recommendation = _verified_shadow_security_recommendation(shadow_security_recommendation)
    if verified_shadow_recommendation is not None:
        artifact["source_artifact_identities"]["shadow_security_recommendation"] = verified_shadow_recommendation.get("artifact_identity")
    if current_research_decision_packet is not None:
        attach_shadow_to_daily_product(artifact, current_research_decision_packet)
    artifact.update(content_identity(artifact)); return artifact


NEAR_TRIGGER_POSTURES = frozenset({"WAIT_FOR_CONFIRMATION", "EARLY_WATCH"})
NEAR_TRIGGER_MAX_ROWS = 10
NEAR_TRIGGER_RULE = ("trigger_state == APPROACHING AND research_action_posture in {WAIT_FOR_CONFIRMATION, EARLY_WATCH} "
                     "AND participation_confirmation_state == CONFIRMED AND evidence_currency == CURRENT_SESSION; "
                     "ordered by market_structure_state (UPTREND, EARLY_BULLISH_REVERSAL, RANGE, other) then "
                     f"|distance_to_trigger_pct| then ticker; at most {NEAR_TRIGGER_MAX_ROWS} rows (full count reported)")
TRIGGERED_EXTENDED_RULE = ("posture_condition_class == EXTENDED_NO_CHASE AND trigger_state == TRIGGERED AND the previous close "
                           "was not above the pivot (trigger fired and extended in this session); retest reference = fired "
                           "trigger level (pivot / top of base)")
_NEAR_STRUCTURE_RANK = {"UPTREND": 0, "EARLY_BULLISH_REVERSAL": 1, "RANGE": 2}


def _visibility_row(record: Mapping[str, Any], boundaries: Mapping[str, Any], participation: str) -> dict[str, Any]:
    trigger, invalidation = boundaries["trigger"], boundaries["invalidation"]
    return {"ticker": record.get("ticker"), "research_action_posture": boundaries["posture"],
            "posture_condition_class": boundaries["posture_condition_class"], "tactical_phase": boundaries["tactical_phase"],
            "market_structure_state": record.get("market_structure_state"), "trigger_type": trigger["trigger_type"],
            "trigger_level": trigger["trigger_level"], "trigger_operator": trigger["operator"],
            "trigger_state": trigger["trigger_state"], "distance_to_trigger_pct": trigger["distance_to_trigger_pct"],
            "invalidation_level": invalidation["invalidation_level"], "boundary_integrity": boundaries["boundary_integrity"],
            "participation_confirmation_state": participation, "decision_identity": boundaries["decision_identity"]}


def build_setup_visibility(integrated_records: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Decision-card setups that must stay visible at the top of the brief / handoff. Pure join over the
    same-session Integrated Decision records: no new threshold (APPROACHING is the structure engine's own
    NEAR band; participation uses the Brief's existing presentation label)."""
    if not isinstance(integrated_records, Mapping) or not integrated_records:
        return None
    from stocklookup_core.decision.daily_integrated_decision_brief import _participation_confirmation_state
    near, extended = [], []
    for ticker in sorted(integrated_records):
        record = integrated_records[ticker]
        boundaries = decision_card_boundaries(record)
        if boundaries is None:
            continue
        participation = _participation_confirmation_state(record)
        if (boundaries["trigger"]["trigger_state"] == "APPROACHING" and boundaries["posture"] in NEAR_TRIGGER_POSTURES
                and record.get("evidence_currency") == "CURRENT_SESSION" and participation == "CONFIRMED"):
            near.append(_visibility_row(record, boundaries, participation))
        retest = boundaries.get("retest_boundary")
        if isinstance(retest, Mapping) and retest.get("triggered_same_session") is True:
            row = _visibility_row(record, boundaries, participation)
            row.update({"retest_reference_level": retest["reference_level"], "invalidation_level": retest["invalidation_level"]})
            extended.append(row)

    def distance(row):
        value = row.get("distance_to_trigger_pct")
        return abs(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 999.0

    near.sort(key=lambda row: (_NEAR_STRUCTURE_RANK.get(row.get("market_structure_state"), 3), distance(row), row["ticker"]))
    extended.sort(key=lambda row: (distance(row), row["ticker"]))
    return {"contract_version": "decision_setup_visibility/v1", "source": DECISION_CARD_SOURCE,
            "near_trigger_setups": {"rule": NEAR_TRIGGER_RULE, "count": len(near), "rows": near[:NEAR_TRIGGER_MAX_ROWS],
                                    "omitted_count": max(0, len(near) - NEAR_TRIGGER_MAX_ROWS)},
            "triggered_extended_today": {"rule": TRIGGERED_EXTENDED_RULE, "count": len(extended), "rows": extended},
            "is_actionable": False}


def _setup_visibility_lines(integrated_records: Mapping[str, Any] | None) -> list[str]:
    visibility = build_setup_visibility(integrated_records)
    if visibility is None:
        return []
    near, extended = visibility["near_trigger_setups"], visibility["triggered_extended_today"]
    lines = ["## Setups near trigger / triggered today (decision cards)",
             f"- Near trigger: {near['count']} names ({near['omitted_count']} not listed). Rule: {near['rule']}."]
    for row in near["rows"]:
        invalidation_text = ("no separate invalidation (DEGENERATE_TRIGGER_EQUALS_INVALIDATION)"
                             if row["boundary_integrity"] == "DEGENERATE_TRIGGER_EQUALS_INVALIDATION"
                             else f"invalidation {_level(row['invalidation_level'])} ({row['boundary_integrity']})")
        lines.append(f"  - {row['ticker']}: {row['research_action_posture']}; close {row['trigger_operator'] or '>'} "
                     f"{_level(row['trigger_level'])} is {_pct(row['distance_to_trigger_pct'])} away; "
                     f"{invalidation_text}; structure {row['market_structure_state']}.")
    lines.append(f"- Triggered and extended in the same session: {extended['count']} names. Rule: {extended['rule']}.")
    for row in extended["rows"]:
        lines.append(f"  - {row['ticker']}: {row['research_action_posture']} ({row['posture_condition_class']}); close "
                     f"{_pct(row['distance_to_trigger_pct'])} past trigger {_level(row['trigger_level'])}; do not chase -- "
                     f"retest reference {_level(row['retest_reference_level'])}, invalidation {_level(row['invalidation_level'])}.")
    lines.append("- Research visibility only: no recommendation, sizing or execution instruction.")
    return lines + [""]


def markdown(artifact: Mapping[str, Any], *, integrated_records: Mapping[str, Any] | None = None) -> str:
    """Human brief. ``integrated_records`` (same-session Integrated Decision records) make each card's
    Trigger / Invalidation / posture the decision card's and add the near-trigger / triggered-today
    section. Optional, so a product-only render keeps working."""
    integrated_records = integrated_records if isinstance(integrated_records, Mapping) else {}
    market = artifact["market_brief"]; lines = ["# Current Daily Decision Research", "", f"Session: {artifact['session']}", "", "## Market brief", f"- Breadth: {market['breadth_state']}; momentum: {market['momentum_state']}.", f"- Coverage: {market['coverage']['same_session_technical_feature_available_count']} same-session technical records / {market['coverage']['current_active_equity_denominator']} current equity denominator; not an authoritative active universe.", f"- Data limits: {', '.join(market['data_quality_limitations'])}.", ""]
    if isinstance(artifact.get("market_close_intelligence"), Mapping):
        from stocklookup_core.decision.market_close_intelligence import markdown_lines as _mci_lines
        lines += _mci_lines(artifact["market_close_intelligence"]) + [""]
    lines += _setup_visibility_lines(integrated_records)
    lines += ["## Today's research cohorts"]
    for name, cohort in artifact["research_cohorts"].items(): lines.append(f"- {name}: {cohort['count']} deterministic tactical records (ticker order only; not a ranking).")
    review = artifact["high_priority_full_universe_review_set"]
    owner_focus = artifact.get("owner_focus") or {}
    lines += ["", "## Owner-focus review scope", f"- Owner-focus tickers: {', '.join(owner_focus.get('tickers') or []) or 'none'}.", f"- Present cards: {owner_focus.get('cards_available', 0)}; missing: {', '.join(owner_focus.get('missing') or []) or 'none'}.", "- Owner-focus is presentation/analysis scope only; it is not holdings, ranking, or a recommendation.", "- Complete owner-focus coverage before market discovery. Do not alphabetically sample the universe."]
    lines += ["", "## Full-universe discovery", f"- High-priority human-review set: {review['count']}; outside current watchlist: {', '.join(review['outside_watchlist']) or 'none'}.", "- Candidate means human research candidate only, not an investment instruction."]
    priority = artifact.get("research_priority_queue")
    if isinstance(priority, Mapping):
        summary = priority["entry_relevant_summary"]
        lines += ["", "## Research priority queue (all strategy lanes)", f"- PRIORITY_NOW: {summary['PRIORITY_NOW_TOTAL']} total, {summary['PRIORITY_NOW_ENTRY_RELEVANT']} entry-relevant, {summary['PRIORITY_NOW_NOT_ENTRY_RELEVANT']} research-only (not an entry setup).", f"- SETUP_WATCH entry-relevant: {summary['SETUP_WATCH_ENTRY_RELEVANT']}.", f"- Lane queues: {', '.join(f'{lane}={count}' for lane, count in priority['lane_queue_counts'].items())}.", f"- Multi-strategy tickers: {priority['multi_strategy_count']}.", "- Research priority is a research-lane signal, not BUY_NOW, full-position-ready, or sizing-ready; see full_priority_now/lane_queues in the source artifact for the complete list."]
    lines += ["", "## Detailed research cards"]
    card_tickers = list(owner_focus.get("tickers") or []) + sorted((set(artifact["watchlist"]["tickers"]) | set(review["tickers"])) - set(owner_focus.get("tickers") or []))
    for ticker in card_tickers:
        card = artifact["detailed_research_cards"].get(ticker)
        if not card: continue
        card = reconcile_card_decision_boundaries(card, integrated_records.get(ticker))
        state = card["current_decision_state"]; peer = card["peer_context"]; scenario = card["scenario"]
        corporate = card["corporate_intelligence_context"]
        strategies = card["strategy_fit"]
        fit = ", ".join(f"{item['strategy_id']}={item['status']}" for item in strategies["strategies"]) or "unavailable"
        boundaries = card.get("decision_card_boundaries")
        decision_lines = [f"- Decision card: {boundaries['posture']} ({boundaries['posture_condition_class']}); phase: {boundaries['tactical_phase']}; why now: {boundaries['why_now']}"] if isinstance(boundaries, Mapping) else []
        lens = card.get("tactical_lens") if isinstance(card.get("tactical_lens"), Mapping) else None
        lens_lines = [f"- Tactical 20-day lens (not the decision boundary): trigger -- {lens['confirmation_trigger'] or 'unavailable'} Invalidation -- {lens['invalidation'] or 'unavailable'}"] if lens else []
        lines += [f"### {ticker}"] + decision_lines + [f"- {'Tactical 20-day lens state' if lens else 'State'}: {human_use_language(state['entry_state'])} ({state['entry_state']}); action: {state['entry_action']}; horizon: {state['horizon']}.", f"- Why: {'; '.join(card['why_it_is_on_radar']['deterministic_reasons'][:2]) or 'No positive retained tactical reason.'}", f"- Against: {'; '.join(card['what_argues_against']['evidence_against'][:2]) or 'No separate retained counter-evidence item.'}", f"- Strategy fit: {fit}. This is separate from entry action and scenario probability.", f"- Peer: {peer['peer_group'] or 'unavailable'}; unusual: {', '.join(peer['what_is_unusual'])}; peer framing: {peer['stock_specific_vs_sector_wide']}.", f"- Fundamental authority: {card['fundamental_context']['authority_tier'] or 'unavailable'}; valuation: strict={card['valuation_context']['strict_valuation_status']}, shadow proxy={card['valuation_context']['shadow_proxy_available']}.", f"- Corporate intelligence: {corporate['status']}; confirmed events: {len(corporate['confirmed'])}; pending verification: {len(corporate['planned_or_pending'])}.", f"- Scenario: Bull needs the existing trigger; Base is current continuation; Bear activates on existing invalidation. Probability: {scenario['probability_status']}.", f"- Trigger: {card['trigger'] or 'unavailable'}", f"- Invalidation: {card['invalidation'] or 'unavailable'}"] + lens_lines + ["- Human review required; no sizing or execution instruction."]
    portfolio = artifact.get("portfolio_risk")
    if isinstance(portfolio, Mapping):
        breached = [item["limit_id"] for item in portfolio.get("user_limit_results", []) if item.get("status") == "LIMIT_BREACH"]
        lines += ["", "## Portfolio risk (explicit input)", f"- Portfolio: {portfolio.get('portfolio_id')} ({portfolio.get('portfolio_kind')}); {len(portfolio.get('positions', []))} explicit positions.", f"- User-limit breaches: {', '.join(breached) or 'none declared'}.", "- Concentration context only; no allocation, sizing, VaR/CVaR, leverage, liquidity, or execution instruction."]
    packet_shadow = artifact.get("current_research_decision_packet_shadow")
    if isinstance(packet_shadow, Mapping):
        panel = dict(packet_shadow)
        panel["cards"] = {ticker: card.get("current_research_decision_packet") for ticker, card in artifact.get("detailed_research_cards", {}).items() if isinstance(card, Mapping) and isinstance(card.get("current_research_decision_packet"), Mapping)}
        panel["cards_requested"] = sorted(panel["cards"])
        lines += ["", packet_shadow_markdown(panel).rstrip()]
    macro = artifact.get("macro_context")
    if isinstance(macro, Mapping):
        regime = (macro.get("macro_regime") or {}).get("state", "UNAVAILABLE")
        lines += ["", "## Macro / top-down", f"- Regime: {regime}; session compatibility: {macro.get('status') or 'UNAVAILABLE'}.", "- Macro context is descriptive evidence only; it does not establish causality, probability, portfolio sensitivity, or a trading instruction."]
    lines += ["", "## Risk and data gaps", f"- Technical unavailable: {artifact['risk_data_gap_panel']['technical_unavailable']}; peer context unavailable: {artifact['risk_data_gap_panel']['peer_context_unavailable']}; strict valuation ready: 0.", "", "## What to verify next"] + [f"- {item}" for item in artifact["what_to_verify_next"]]
    return "\n".join(lines) + "\n"
