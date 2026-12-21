"""investment_decision_workspace_projection/v1: compact per-ticker workspace card.

A pure join over already-computed opportunity_context/v1 and security_decision_context/v1
records (plus optional sector-leadership, explicit-portfolio, and prospective-lifecycle
context). No new fundamental/technical/valuation/liquidity/portfolio computation happens
here -- this module only reshapes and joins retained evidence for one product surface: a
Dashboard opportunity list plus a seven-section per-ticker decision card. It does not
require requalification of any raw upstream artifact.

Enforces defensively, at display time, the invariant that market cap and enterprise value
are size context and never a relative-value signal: ATTRACTIVE_RELATIVE_RESEARCH /
EXPENSIVE_RELATIVE_RESEARCH is only ever surfaced when at least one true relative-valuation
method (P/E, P/S, P/B, EV/Sales, EV/EBITDA) actually supports it. This mirrors the source-level
fix in current_research_valuation_context.py::attach_peer_relative -- kept here too because a
workspace built from an opportunity_context artifact materialized before that fix (or from any
future regression) must still never display a market-cap-only mislabel.
"""
from __future__ import annotations

import hashlib
import copy
import json
from collections import Counter
from typing import Any, Mapping

from stocklookup_core.valuation.current_research_valuation_context import RELATIVE_METHODS, REPORTED_PERIOD_METHODS
from stocklookup_core.evidence import current_research_official_universe_scope as current_research_official_universe_scope_module
from stocklookup_core.decision import velocity_flow_price_presentation_projection as velocity_flow_price
import stocklookup_core.decision.integrated_investment_decision_product as integrated_decision_module
from stocklookup_core.decision import indicator_metric_display_state as indicator_display_state
import stocklookup_core.evidence.same_session_technical_coverage_disposition as technical_coverage_disposition_module
from stocklookup_core.evidence.freshness_history import catalyst_staleness_summary
import stocklookup_core.tactical.market_wide_current_technical_coverage_scaleout as technical_coverage_scaleout_module

CONTRACT_VERSION = "investment_decision_workspace_projection/v1"
MILESTONE = "INVESTMENT_DECISION_WORKSPACE_V1"
SCHEMA_VERSION = "1.0.0"
_IDENTITY_EXCLUDED = {"artifact_sha256", "artifact_identity", "requested_at"}

DEEP_EVIDENCE_NOT_MATERIALIZED = "DEEP_EVIDENCE_ARTIFACT_NOT_MATERIALIZED_LOCALLY"
RELATIVE_VALUATION_LABELS = frozenset({"ATTRACTIVE_RELATIVE_RESEARCH", "EXPENSIVE_RELATIVE_RESEARCH"})
WORKSPACE_AXES = (
    "fundamental", "valuation", "tactical", "market_sector", "catalyst", "downside_invalidation", "liquidity",
)
# Section 6 / DECISIONS.md invariant: portfolio fit never mutates or re-labels security research
# stance. This vocabulary is derived only from already-computed portfolio_research_context fields
# (position lookup, existing user_limit_breaches, existing sector_concentration weights) -- no new
# correlation, volatility, or optimization math is computed anywhere in this module.
PORTFOLIO_FIT_STATUSES = (
    "NOT_EVALUATED", "NO_CONCENTRATION_FLAGGED", "ALREADY_HELD",
    "ADDS_SECTOR_CONCENTRATION", "EXCEEDS_USER_POLICY_LIMIT",
)


class InvestmentDecisionWorkspaceError(ValueError):
    """A required input contract or invariant of this projection is violated."""


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def content_identity(value: Mapping[str, Any]) -> dict[str, str]:
    payload = {key: item for key, item in value.items() if key not in _IDENTITY_EXCLUDED}
    cards = payload.get("cards")
    if (not isinstance(cards, dict) or any(not isinstance(key, str) for key in payload)
            or any(not isinstance(key, str) for key in cards)):
        digest = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
    else:
        # Preserve the strict canonical identity without a universe-sized
        # Unicode string and UTF-8 buffer alongside the live Daily graphs.
        hasher = hashlib.sha256()
        hasher.update(b"{")
        for index, key in enumerate(sorted(payload)):
            if index:
                hasher.update(b",")
            hasher.update(_canonical(key).encode("utf-8"))
            hasher.update(b":")
            if key == "cards":
                hasher.update(b"{")
                for position, ticker in enumerate(sorted(cards)):
                    if position:
                        hasher.update(b",")
                    hasher.update(_canonical(ticker).encode("utf-8"))
                    hasher.update(b":")
                    hasher.update(_canonical(cards[ticker]).encode("utf-8"))
                hasher.update(b"}")
            else:
                hasher.update(_canonical(payload[key]).encode("utf-8"))
        hasher.update(b"}")
        digest = hasher.hexdigest()
    return {"artifact_sha256": digest, "artifact_identity": f"{CONTRACT_VERSION}:{digest}"}


def classify_method_readiness(detail: Mapping[str, Any]) -> str:
    """Map an existing method record onto the product readiness vocabulary.

    This does not compute a multiple. A research-usable or reference-only value stays a
    research proxy. Official availability requires an already qualified method with no
    research-only limitation.
    """
    status = str(detail.get("status") or "")
    availability = str(detail.get("availability_state") or "")
    limitations = detail.get("limitations") if isinstance(detail.get("limitations"), list) else []
    tokens = " ".join([status, availability, *[str(item) for item in limitations]])
    if "NOT_APPLICABLE" in tokens:
        return "NOT_APPLICABLE"
    research_only = any(flag in tokens for flag in (
        "RESEARCH_USABLE", "RESEARCH_PROXY", "READY_RESEARCH_ONLY", "AVAILABLE_REFERENCE_ONLY",
        "CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_PIT",
    ))
    stale = "STALE" in tokens
    if research_only and stale and detail.get("value") is not None:
        return "STALE_BUT_USABLE"
    if research_only and detail.get("value") is not None:
        return "RESEARCH_PROXY"
    if any(flag in tokens for flag in ("BLOCKED", "INPUT_BLOCKED", "UNAVAILABLE", "NOT_AVAILABLE", "PE_NOT_MEANINGFUL")):
        return "BLOCKED"
    if availability == "AVAILABLE_QUALIFIED" and detail.get("value") is not None:
        return "AVAILABLE"
    if detail.get("value") is not None:
        return "RESEARCH_PROXY"
    return "BLOCKED"


def research_readiness_view(method_diagnostics: Mapping[str, Any]) -> dict[str, Any]:
    """State which retained methods can be shown, and which admitted gaps stay blocked."""
    methods = {
        method_id: {
            "readiness": classify_method_readiness(detail),
            "status": detail.get("status"),
            "blocker_reason_codes": list(detail.get("blocker_reason_codes") or []),
            "period_basis": detail.get("period_basis"),
        }
        for method_id, detail in method_diagnostics.items()
        if isinstance(detail, Mapping)
    }
    share_blockers = sorted({
        code for row in methods.values() for code in row["blocker_reason_codes"]
        if any(token in str(code) for token in (
            "SHARE", "COMMON_OUTSTANDING", "EX_DATE", "PLANNED_OR_UNEXECUTED", "MARKET_CAP_OVER_PRICE",
        ))
    })
    return {
        "methods": methods,
        "share_or_corporate_action_blockers": share_blockers,
        "normalized_earnings": {
            "readiness": "BLOCKED",
            "reason_code": "NORMALIZED_EARNINGS_CONTRACT_NOT_ADMITTED",
            "missing": "A qualified recurring-earnings series and its period, scope, and publication time.",
        },
        "intrinsic_value": {
            "readiness": "BLOCKED",
            "reason_code": "INTRINSIC_VALUE_METHOD_NOT_ADMITTED",
            "missing": "An admitted intrinsic method and its qualified inputs. No residual-income or target price is created here.",
        },
        "probability_status": "NOT_EMITTED",
        "official_target_price_status": "NOT_EMITTED",
    }


def qualified_relative_methods(methods: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Peer-relative methods that may support a relative label: a true relative method whose
    upstream peer status is READY_RESEARCH_ONLY. A method name alone never qualifies."""
    return [
        {
            "method": method_id,
            "percentile": detail.get("percentile"),
            "peer_count": detail.get("peer_count"),
            "peer_median": detail.get("peer_median"),
            "premium_or_discount_to_peer_median": detail.get("premium_or_discount_to_peer_median"),
            "basis": detail.get("basis"),
            "methodology": detail.get("methodology"),
        }
        for method_id, detail in methods.items()
        if method_id in RELATIVE_METHODS and isinstance(detail, Mapping) and detail.get("status") == "READY_RESEARCH_ONLY"
    ]


def _valuation_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    """Method/basis-qualified valuation view with the market-cap-is-not-cheapness guard applied."""
    valuation = opportunity_record.get("valuation") or {}
    absolute = valuation.get("absolute_research_context") or {}
    peer = valuation.get("peer_relative_context") or {}
    methods = peer.get("methods") or {}
    usable_count = absolute.get("usable_relative_method_count") or 0
    raw_state = peer.get("relative_research_state")
    supporting = qualified_relative_methods(methods)
    guard_applied = raw_state in RELATIVE_VALUATION_LABELS and not supporting
    display_state = raw_state
    if guard_applied:
        display_state = "ABSOLUTE_RESEARCH_ONLY" if usable_count else "UNAVAILABLE"
    market_cap_detail = methods.get("market_cap") if isinstance(methods, Mapping) else None
    applicable_methods = valuation.get("applicable_methods") or {}
    # WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1: pass through the
    # already-computed per-method AVAILABLE_QUALIFIED/AVAILABLE_REFERENCE_ONLY/NOT_AVAILABLE
    # diagnostic and the display-oriented summary unchanged -- never recomputed here, never
    # replacing `relative_research_state`/`supporting_methods` above (which stay byte-identical
    # to their pre-existing behavior; see current_research_valuation_context.method_availability_state
    # / _valuation_display_summary for the source of truth).
    method_diagnostics = {
        method_id: {
            "status": detail.get("status"), "value": detail.get("value"),
            "availability_state": detail.get("availability_state"),
            "blocker_reason_codes": detail.get("blocker_reason_codes"),
            "period_basis": detail.get("period_basis"), "share_basis": detail.get("share_basis"),
            "peer_relative": detail.get("peer_relative"),
            **{key: copy.deepcopy(detail[key]) for key in (
                "tier", "provider", "reporting_period", "period_end", "period_semantics", "freshness",
                "calculation_basis", "share_basis_label", "labels", "source_fact_refs", "rights_grant_ids",
                "currency", "scale", "statement_scope", "rights_verification", "attribution",
                "distribution_surface", "method", "quarters_used", "quarter_vintages", "restatement_resolution",
                "corporate_action_basis", "eps_basis", "share_basis_date", "display_label",
                "weighted_average_share_evidence") if key in detail},
            # Preserve the producer's equity attribution beside its displayed multiple.
            # Older methods without these fields keep their original projection shape.
            **{key: copy.deepcopy(detail[key]) for key in (
                "equity_definition", "statement_scope", "limitations",
                "monetary_basis", "ttm_monetary_basis", "market_cap_monetary_basis",
                "equity_monetary_basis", "book_period", "book_period_lag_quarters",
                "ttm_periods", "ttm_source_context_identity", "ttm_input_source",
                "ttm_feature_id", "ttm_method", "ttm_provider", "ttm_currency",
                "ttm_scale", "ttm_fitness", "ttm_source_conflict",
            ) if key in detail and detail[key] is not None},
            **({key: detail[key] for key in (
                "reporting_basis", "source_fact", "denominator_period_semantics", "denominator_authority",
                "denominator_metric", "denominator_value_vnd", "numerator_value_vnd", "numerator_monetary_basis",
                "numerator_price_input", "numerator_share_basis_input", "formula", "formula_owner",
                "knowledge_cutoff", "earnings_definition") if key in detail}
               if method_id in REPORTED_PERIOD_METHODS else {}),
        }
        for method_id, detail in applicable_methods.items()
        if isinstance(detail, Mapping)
    }
    pb = method_diagnostics.get("P/B_CURRENT_RESEARCH")
    if isinstance(pb, Mapping):
        from stocklookup_core.valuation.common_shareholder_book_comparison import from_pb_diagnostic
        method_diagnostics["P/B_CURRENT_RESEARCH"] = {**pb, "common_shareholder_comparison": from_pb_diagnostic(pb)}
    return {
        "relative_research_state": display_state,
        "raw_upstream_relative_research_state": raw_state,
        "market_cap_semantic_guard_applied": guard_applied,
        "usable_relative_method_count": usable_count,
        "supporting_methods": supporting,
        "valuation_summary": valuation.get("valuation_summary"),
        "method_diagnostics": method_diagnostics,
        "market_cap_size_context": {
            "percentile": (market_cap_detail or {}).get("percentile"),
            "peer_count": (market_cap_detail or {}).get("peer_count"),
            "status": (market_cap_detail or {}).get("status"),
        } if isinstance(market_cap_detail, Mapping) else None,
        "share_basis": valuation.get("share_basis"),
        "entity_class": valuation.get("entity_class"),
        "earnings_state": valuation.get("earnings_state"),
        "readiness": valuation.get("readiness"),
        "freshness_status": (valuation.get("freshness") or {}).get("freshness_status"),
        "source_session": (valuation.get("freshness") or {}).get("source_session"),
        "research_readiness": research_readiness_view(method_diagnostics),
        # Admitted official exact fields (e.g. audited FY2025, reviewed H1) with their own
        # valuation_use / ttm_derivation limits; present only when the Producer admitted any.
        **({"official_financial_context": copy.deepcopy(valuation["official_financial_context"])}
           if valuation.get("official_financial_context") else {}),
    }


def _catalyst_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    catalyst = opportunity_record.get("catalyst") or {}
    freshness = catalyst.get("freshness") or {}
    source_session = freshness.get("source_session")
    decision_session = freshness.get("decision_session") or opportunity_record.get("as_of_session")
    staleness = catalyst_staleness_summary(as_of_date=catalyst.get("as_of_date") or source_session, reference_session=decision_session)
    return {
        "status": catalyst.get("status"),
        "qualified_current_catalysts": list(catalyst.get("qualified_current_catalysts") or []),
        "pending_watch_items": list(catalyst.get("pending_watch_items") or []),
        # WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1: already computed on
        # the opportunity record (`opportunity_context.py::_catalyst_axis`) but previously
        # dropped here -- a genuinely observed adverse/negative event existed upstream while the
        # card rendered no catalyst signal at all. Passthrough only, additive.
        "adverse_events": list(catalyst.get("adverse_events") or []),
        "event_classifications": list(catalyst.get("event_classifications") or []),
        "event_count": catalyst.get("event_count"),
        "freshness_status": freshness.get("freshness_status"),
        "source_session": source_session,
        "as_of_date": catalyst.get("as_of_date") if "as_of_date" in catalyst else staleness["as_of_date"],
        "age_in_sessions": catalyst.get("age_in_sessions") if "age_in_sessions" in catalyst else staleness["age_in_sessions"],
        "freshness_state": catalyst.get("freshness_state") if "freshness_state" in catalyst else staleness["freshness_state"],
    }


def _liquidity_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    liquidity = opportunity_record.get("liquidity") or {}
    return {
        "readiness": liquidity.get("readiness"),
        "descriptive_research_state": liquidity.get("descriptive_research_state"),
        "exact_execution_capacity_status": liquidity.get("exact_execution_capacity_status"),
        # WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1: already present on
        # the opportunity record (`opportunity_context.py::_liquidity_row`) but previously
        # dropped here even though it survived that far. Passthrough only, additive.
        "current_session_volume": liquidity.get("current_session_volume"),
        "research_usable": liquidity.get("research_usable"),
        "authority_boundary": liquidity.get("authority_boundary"),
        "freshness_status": (liquidity.get("freshness") or {}).get("freshness_status"),
        "source_session": (liquidity.get("freshness") or {}).get("source_session"),
    }


def _fundamental_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    """Additive diagnostic lens over the fundamental axis -- never recomputed.

    `financial_health`/`current_features` (with each feature's own `blocker_reason_codes`)/
    `peer_relative`/`entity_type`/`entity_applicability`/`warnings_blockers` are already
    retained on `opportunity_context.py::_fundamental_axis`'s output but were previously
    dropped at this join -- a ticker genuinely blocked for a specific documented reason
    rendered identically to a ticker with no fundamental data at all.
    """
    fundamental = opportunity_record.get("fundamental") or {}
    return {
        "state": fundamental.get("state"), "trajectory": fundamental.get("trajectory"),
        "readiness": fundamental.get("readiness"), "research_fitness": fundamental.get("research_fitness"),
        "financial_health": fundamental.get("financial_health"),
        "current_features": fundamental.get("current_features") or {},
        "peer_relative": fundamental.get("peer_relative") or {},
        "entity_type": fundamental.get("entity_type"), "entity_applicability": fundamental.get("entity_applicability"),
        "warnings_blockers": list(fundamental.get("warnings_blockers") or []),
        "freshness_status": (fundamental.get("freshness") or {}).get("freshness_status"),
        "source_period": (fundamental.get("freshness") or {}).get("source_period"),
    }


def _sector_diagnostic_view(leadership_records: Mapping[str, Any], ticker: str) -> dict[str, Any]:
    """Additive diagnostic lens over the full leadership record already looked up for
    `_sector_label` -- previously discarded immediately after extracting the bare group
    string. `current_market_sector_leadership_context.py` computes real percentile/peer-
    median/observation-count/breadth-support detail per ticker that never reached the card.
    """
    record = leadership_records.get(ticker) or {}
    market_relative = record.get("market_relative_momentum") or {}
    sector_relative = record.get("sector_relative_momentum") or {}
    return {
        "breadth_support_state": record.get("breadth_support_state"),
        "coverage_limitations": list(record.get("coverage_limitations") or []),
        "market_relative_momentum": {
            "status": market_relative.get("status"),
            "momentum_percentile_descriptive": market_relative.get("momentum_percentile_descriptive"),
            "peer_median_momentum_20d": market_relative.get("peer_median_momentum_20d"),
            "valid_observation_count": market_relative.get("valid_observation_count"),
        } if market_relative else None,
        "sector_relative_momentum": {
            "status": sector_relative.get("status"),
            "momentum_percentile_descriptive": sector_relative.get("momentum_percentile_descriptive"),
            "peer_median_momentum_20d": sector_relative.get("peer_median_momentum_20d"),
            "valid_observation_count": sector_relative.get("valid_observation_count"),
        } if sector_relative else None,
        "group_coverage_ratio": (record.get("sector_leadership_context") or {}).get("group_coverage_ratio"),
    }


def _trigger_reference_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    """Diagnostic-only reference trigger/invalidation level -- never a confirmed entry.

    Preserves the four concepts the milestone requires kept distinct: whether a reference
    price level exists at all, whether a condition is attached to it, whether that
    condition has actually fired, and that none of this carries entry/execution authority.
    """
    tactical = opportunity_record.get("tactical") or {}
    trigger = tactical.get("reference_trigger_context") or {}
    return {
        "trigger_level_exists": bool(trigger.get("trigger_level_exists")),
        "trigger_level": trigger.get("trigger_level"),
        "trigger_type": trigger.get("trigger_type"),
        "trigger_condition_attached": bool(trigger.get("trigger_condition_attached")),
        "trigger_condition_satisfied": bool(trigger.get("trigger_condition_satisfied")),
        "trigger_state": trigger.get("trigger_state"),
        "invalidation_level": trigger.get("invalidation_level"),
        "invalidation_method": trigger.get("invalidation_method"),
        "entry_authority": False,
        "status": trigger.get("status", "NOT_AVAILABLE"),
        "display_note": "Reference level only -- not a confirmed entry (điểm mua) unless trigger_condition_satisfied is true.",
    }


def _sector_label(leadership_records: Mapping[str, Any], ticker: str) -> str:
    context = leadership_records.get(ticker) or {}
    group = (context.get("sector_leadership_context") or {}).get("group_key")
    return group if isinstance(group, str) and group else "UNKNOWN"


def _prospective_view(prospective_lifecycle: Mapping[str, Any] | None, ticker: str) -> dict[str, Any]:
    records = (prospective_lifecycle or {}).get("records") if isinstance(prospective_lifecycle, Mapping) else None
    if not isinstance(records, Mapping):
        return {
            "status": "CASE_DATA_UNAVAILABLE", "thesis_lifecycle_state": None,
            "reason": "NO_PROSPECTIVE_LIFECYCLE_ARTIFACT_SUPPLIED",
            "t0_session": None, "t0_stance": None, "t0_tactical_setup": None,
            "confirmation": None, "invalidation": None,
            "forward_outcome_status": "PENDING_NOT_ENOUGH_FUTURE_SESSIONS",
            "t_plus_5": None, "t_plus_20": None, "t_plus_60": None, "mfe": None, "mae": None,
            "benchmark_relative_result": None,
        }
    record = records.get(ticker)
    if record is None:
        return {
            "status": "NO_RETAINED_CURRENT_CASES", "thesis_lifecycle_state": None,
            "reason": "TICKER_NOT_IN_PROSPECTIVE_COHORT",
            "t0_session": None, "t0_stance": None, "t0_tactical_setup": None,
            "confirmation": None, "invalidation": None,
            "forward_outcome_status": "PENDING_NOT_ENOUGH_FUTURE_SESSIONS",
            "t_plus_5": None, "t_plus_20": None, "t_plus_60": None, "mfe": None, "mae": None,
            "benchmark_relative_result": None,
        }
    lifecycle_state = record.get("thesis_lifecycle_state")
    transitions = record.get("component_transitions") or []
    status = "PENDING_NOT_ENOUGH_FUTURE_SESSIONS" if lifecycle_state == "INITIAL_OBSERVATION" else "ACTIVE_CASES_AVAILABLE"
    t0_recommendation = record.get("previous_recommendation") or record.get("current_recommendation") or {}
    t0_tactical = record.get("previous_tactical_state") or record.get("current_tactical_state") or {}
    return {
        "status": status,
        "thesis_lifecycle_state": lifecycle_state,
        "reason": None,
        "material_change": record.get("material_change"),
        "material_change_reasons": list(record.get("material_change_reasons") or []),
        "t0_session": record.get("previous_session") or record.get("current_session"),
        "t0_stance": t0_recommendation.get("recommendation_label"),
        "t0_tactical_setup": t0_tactical.get("entry_state"),
        "confirmation": "GAINED" if any(item.get("transition") == "CONFIRMATION_GAINED" for item in transitions) else None,
        "invalidation": "ACTIVATED" if any(item.get("transition") == "INVALIDATION_ACTIVATED" for item in transitions) else None,
        # Forward-looking outcome metrics (T+5/T+20/T+60, MFE, MAE, benchmark-relative result) have
        # no producing module anywhere in this codebase (repo-wide search: zero MFE/MAE hits). This
        # is an honest PENDING, never a fabricated zero or a silently omitted field.
        "forward_outcome_status": "PENDING_NOT_ENOUGH_FUTURE_SESSIONS",
        "t_plus_5": None, "t_plus_20": None, "t_plus_60": None, "mfe": None, "mae": None,
        "benchmark_relative_result": None,
    }


def _portfolio_view(portfolio_research: Mapping[str, Any] | None, ticker: str, sector: str) -> dict[str, Any]:
    """Portfolio fit for one ticker. Never reads or mutates security_decision_context's stance."""
    if not isinstance(portfolio_research, Mapping) or not portfolio_research.get("portfolio_id"):
        return {"evaluated": False, "status": "NOT_EVALUATED", "reason": "NO_PORTFOLIO_RESEARCH_CONTEXT_SUPPLIED"}
    positions = {
        position.get("ticker"): position
        for position in portfolio_research.get("normalized_positions") or []
        if isinstance(position, Mapping)
    }
    holding = positions.get(ticker)
    limit_breaches = [
        breach for breach in portfolio_research.get("user_limit_breaches") or []
        if isinstance(breach, Mapping) and (breach.get("ticker") == ticker or breach.get("sector") == sector)
    ]
    sector_concentration = dict(portfolio_research.get("sector_concentration") or {})
    sector_weight = sector_concentration.get(sector)
    adds_sector_concentration = (not holding) and isinstance(sector_weight, (int, float)) and sector_weight > 0
    if limit_breaches:
        status = "EXCEEDS_USER_POLICY_LIMIT"
    elif holding:
        status = "ALREADY_HELD"
    elif adds_sector_concentration:
        status = "ADDS_SECTOR_CONCENTRATION"
    else:
        status = "NO_CONCENTRATION_FLAGGED"
    if status not in PORTFOLIO_FIT_STATUSES:
        raise InvestmentDecisionWorkspaceError(f"PORTFOLIO_FIT_STATUS_NOT_IN_GOVERNED_VOCABULARY:{status}")
    return {
        "evaluated": True,
        "status": status,
        "portfolio_id": portfolio_research.get("portfolio_id"),
        "as_of_session": portfolio_research.get("as_of_session"),
        "holding_status": "HELD" if holding else "NOT_HELD",
        "weight": (holding or {}).get("weight"),
        "sector": (holding or {}).get("sector") or sector,
        "existing_sector_concentration_weight": sector_weight,
        "sector_concentration": sector_concentration,
        "tactical_concentration": dict(portfolio_research.get("tactical_concentration") or {}),
        "selected_joint_risk_horizon": portfolio_research.get("selected_joint_risk_horizon"),
        "joint_risk_status": portfolio_research.get("joint_risk_status"),
        "pairwise_correlation_status": portfolio_research.get("pairwise_correlation_status"),
        "user_limit_breaches": limit_breaches,
        "liquidity_research_context": (holding or {}).get("liquidity_research_context"),
        "exact_execution_capacity_status": (holding or {}).get("exact_execution_capacity_status"),
        "volatility": (holding or {}).get("volatility"),
        "cash_weight": portfolio_research.get("cash_weight"),
        "calculation_lineage": portfolio_research.get("calculation_lineage"),
        "warnings": list(portfolio_research.get("warnings") or []),
    }


def _lineage_view(opportunity_record: Mapping[str, Any]) -> dict[str, Any]:
    authority = opportunity_record.get("data_authority") or {}
    return {
        "per_axis_source_session": dict(authority.get("per_axis_session") or {}),
        "per_axis_freshness": dict(authority.get("per_axis_freshness") or {}),
        "per_axis_proxy_or_qualified_state": dict(authority.get("proxy_or_qualified_state") or {}),
        "blockers": list(authority.get("blockers") or []),
        "deep_evidence_availability": DEEP_EVIDENCE_NOT_MATERIALIZED,
    }


def _position_context(integrated_record: Mapping[str, Any], portfolio_view: Mapping[str, Any]) -> dict[str, Any]:
    """Explicit position context. The Integrated Decision's own context is the default; a locally
    evaluated explicit portfolio may only replace UNKNOWN with a confirmed HELD/NOT_HELD. Absence
    of a private portfolio is never NOT_HELD."""
    if isinstance(portfolio_view, Mapping) and portfolio_view.get("evaluated") is True:
        return {"status": "SUPPLIED", "position_state": portfolio_view.get("holding_status")}
    context = integrated_record.get("position_context")
    if isinstance(context, Mapping) and context.get("status") == "SUPPLIED":
        return {"status": "SUPPLIED", "position_state": context.get("position_state")}
    return {"status": "NOT_SUPPLIED", "position_state": integrated_decision_module.POSITION_UNKNOWN_NOT_SUPPLIED}


def _action_decision_view(integrated_record: Mapping[str, Any] | None, portfolio_view: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(integrated_record, Mapping):
        raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_RECORD_MISSING")
    posture = integrated_record.get("research_action_posture")
    position = _position_context(integrated_record, portfolio_view)
    held = position["position_state"] in ("HELD", "HELD_ABOVE_POLICY_CAP")
    conditional = posture in integrated_decision_module.POSITION_CONDITIONAL_POSTURES and not held
    return {
        "research_action_posture": posture,
        "posture_condition_class": integrated_record.get("posture_condition_class"),
        "research_action_policy_version": integrated_decision_module.research_policy_epoch(integrated_record),
        "evidence_currency": integrated_record.get("evidence_currency"),
        "decision_identity": integrated_record.get("decision_identity"),
        "position_context": position,
        # HOLD without a confirmed position reads "HOLD -- if currently held"; ownership is never
        # fabricated.
        "action_presentation": {
            "position_conditional": conditional,
            "condition": "IF_CURRENTLY_HELD" if conditional else None,
        },
        "opportunity_priority": dict(integrated_record.get("opportunity_priority") or {"status": "UNAVAILABLE"}),
    }


def _coherent_integrated_records(
    integrated_decision_artifact: Mapping[str, Any] | None, *, as_of_session: str | None, tickers: list[str],
) -> Mapping[str, Any]:
    """Strict same-session / ticker-set / identity gate for the action-decision authority."""
    if not isinstance(integrated_decision_artifact, Mapping):
        raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_INPUT_REQUIRED")
    if integrated_decision_artifact.get("contract_version") != integrated_decision_module.CONTRACT_VERSION:
        raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_CONTRACT_UNSUPPORTED")
    if integrated_decision_artifact.get("session") != as_of_session:
        raise InvestmentDecisionWorkspaceError(
            f"INTEGRATED_DECISION_SESSION_MISMATCH:expected={as_of_session}:observed={integrated_decision_artifact.get('session')}"
        )
    if integrated_decision_module.content_identity(integrated_decision_artifact).get("artifact_identity") != integrated_decision_artifact.get("artifact_identity"):
        raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_CONTENT_IDENTITY_INVALID")
    records = integrated_decision_artifact.get("records")
    if not isinstance(records, Mapping) or set(records) != set(tickers):
        raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_TICKER_SET_MISMATCH")
    for ticker in tickers:
        record = records[ticker]
        if not isinstance(record, Mapping) or record.get("ticker") != ticker:
            raise InvestmentDecisionWorkspaceError(f"INTEGRATED_DECISION_RECORD_IDENTITY_MISMATCH:{ticker}")
        if record.get("research_action_posture") not in integrated_decision_module.RESEARCH_ACTION_POSTURES:
            raise InvestmentDecisionWorkspaceError(f"INTEGRATED_DECISION_POSTURE_INVALID:{ticker}")
        if not integrated_decision_module.is_valid_evidence_currency(record.get("evidence_currency")):
            raise InvestmentDecisionWorkspaceError(f"INTEGRATED_DECISION_EVIDENCE_CURRENCY_INVALID:{ticker}")
        try:
            integrated_decision_module.validate_posture_policy(record)
        except integrated_decision_module.IntegratedDecisionProductError as exc:
            raise InvestmentDecisionWorkspaceError(str(exc) + ":" + ticker) from exc
        if integrated_decision_artifact.get("research_action_policy_version", "v1") != integrated_decision_module.research_policy_epoch(record):
            raise InvestmentDecisionWorkspaceError("INTEGRATED_DECISION_POLICY_EPOCH_MISMATCH:" + ticker)
        if record.get("decision_identity") != integrated_decision_module.decision_identity(record):
            raise InvestmentDecisionWorkspaceError(f"INTEGRATED_DECISION_RECORD_DECISION_IDENTITY_INVALID:{ticker}")
    return records


def _coherent_technical_evidence(
    *, as_of_session: str | None,
    technical_coverage_disposition: Mapping[str, Any] | None,
    technical_history_recovery: Mapping[str, Any] | None,
) -> tuple[Mapping[str, Any] | None, Mapping[str, Any] | None]:
    """Session-coherence + content-identity gate for the two optional technical-blocker
    evidence artifacts (INDICATOR_METRIC_AVAILABILITY_RECOVERY_CLASSIFICATION_CORRECTIVE_V1).

    Both ``same_session_technical_coverage_disposition/v1`` and ``market_wide_current_
    technical_coverage_scaleout/v1`` are real, retained, session-bound artifacts -- but they
    are produced by bounded, milestone-scoped tool runs, not the recurring Daily pipeline, so
    a caller may hand this function a disposition/recovery artifact from a DIFFERENT session
    than the one this Workspace build is for (a stale evidence directory, a leftover file from
    a prior run). Returns ``(disposition_records, recovery_records)`` -- both ``None`` unless
    every one of these holds for a given artifact: right contract, right session, and its own
    recomputed content identity matches its stored identity (guards against a corrupted or
    hand-edited artifact). Never partially trusts a broken artifact, and never mixes sessions:
    if disposition evidence fails coherence, recovery evidence is dropped too, since indicator_
    metric_availability.py only ever consults a recovery record from inside a disposition-
    driven branch. On any failure this returns ``(None, None)`` -- the whole build degrades to
    indicator_metric_availability.py's own existing fail-closed ``UNKNOWN_BLOCKER`` default for
    every ticker, never a partial or a resurrected blanket ``RECOVER_NOW_EXISTING_PROVIDER_PATH``.
    """
    disposition_records: Mapping[str, Any] | None = None
    recovery_records: Mapping[str, Any] | None = None
    if isinstance(technical_coverage_disposition, Mapping) and as_of_session is not None:
        coherent = (
            technical_coverage_disposition.get("contract_version") == "same_session_technical_coverage_disposition/v1"
            and technical_coverage_disposition.get("session") == as_of_session
            and technical_coverage_disposition_module.content_identity(technical_coverage_disposition).get("artifact_sha256")
                == technical_coverage_disposition.get("artifact_sha256")
        )
        if coherent:
            records = technical_coverage_disposition.get("records")
            if isinstance(records, Mapping):
                disposition_records = records
    if disposition_records is not None and isinstance(technical_history_recovery, Mapping) and as_of_session is not None:
        coherent = (
            technical_history_recovery.get("contract_version") == "market_wide_current_technical_coverage_scaleout/v1"
            and technical_history_recovery.get("target_session") == as_of_session
            and technical_coverage_scaleout_module.content_identity(technical_history_recovery).get("artifact_sha256")
                == technical_history_recovery.get("artifact_sha256")
        )
        if coherent:
            records = technical_history_recovery.get("records")
            if isinstance(records, Mapping):
                recovery_records = records
    return disposition_records, recovery_records


def build_ticker_card(
    *, ticker: str, opportunity_record: Mapping[str, Any], decision_record: Mapping[str, Any],
    sector: str, portfolio_research: Mapping[str, Any] | None, prospective_record: Mapping[str, Any],
    leadership_records: Mapping[str, Any] | None = None,
    signal_velocity_artifact: Mapping[str, Any] | None = None,
    flow_price_artifact: Mapping[str, Any] | None = None,
    flow_research_cohort_tickers: frozenset[str] = frozenset(),
    technical_coverage_disposition_records: Mapping[str, Any] | None = None,
    technical_history_recovery_records: Mapping[str, Any] | None = None,
    integrated_record: Mapping[str, Any] | None = None,
    conditional_scenario: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compose one seven-section decision-workspace card for a single ticker.

    ``integrated_record`` is this ticker's Integrated Decision record: the single action-decision
    authority (``research_action_posture``/``evidence_currency``), passed through verbatim.
    ``research_stance`` stays on the card only as secondary research-screen context.

    ``technical_coverage_disposition_records``/``technical_history_recovery_records`` (both
    optional) are already session-coherence-checked per-ticker record maps (see
    ``_coherent_technical_evidence()`` / ``build_artifacts()``) -- looked up by ``ticker`` and
    passed to ``indicator_display_state.build_ticker_display_metrics()`` below. Absent, they
    change nothing: the display-metrics bridge still fails closed exactly as before.
    """
    fundamental = opportunity_record.get("fundamental") or {}
    tactical = opportunity_record.get("tactical") or {}
    market = opportunity_record.get("market_sector") or {}
    usable_axes = set(opportunity_record.get("usable_major_axes") or [])
    valuation_view = _valuation_view(opportunity_record)
    catalyst_view = _catalyst_view(opportunity_record)
    fundamental_view = _fundamental_view(opportunity_record)
    sector_diagnostic = _sector_diagnostic_view(leadership_records or {}, ticker)
    trigger_reference = _trigger_reference_view(opportunity_record)
    reasons = (decision_record.get("deterministic_research_inference") or {}).get("reasons") or []
    warnings = (decision_record.get("warnings_counter_thesis") or {}).get("warnings") or decision_record.get("warnings") or []
    financial = decision_record.get("financial_analysis") or {"status": "NOT_SUPPLIED", "compact": None}
    as_of_session = decision_record.get("as_of_session") or opportunity_record.get("as_of_session")
    portfolio_view = _portfolio_view(portfolio_research, ticker, sector)
    card: dict[str, Any] = {
        "ticker": ticker,
        "as_of_session": as_of_session,
        "sector": sector,
        # Signal Velocity V1.2 / Flow-Price Divergence Shadow V1 -- presentation only, no new
        # analytical computation. See velocity_flow_price_presentation_projection.py.
        "signal_velocity": velocity_flow_price.signal_velocity_view(
            ticker=ticker, artifact=signal_velocity_artifact, as_of_session=as_of_session,
        ),
        "flow_price": velocity_flow_price.flow_price_view(
            ticker=ticker, artifact=flow_price_artifact, cohort_tickers=flow_research_cohort_tickers,
        ),
        # A. Action decision (CURRENT_DECISION_SURFACE_CONVERGENCE_V1) -- verbatim pass-through of
        # the Integrated Decision; never re-derived here.
        **_action_decision_view(integrated_record, portfolio_view),
        # Secondary research-screen / candidate context (legacy security_decision_context field,
        # kept for compatibility). It is NOT an action recommendation.
        "research_stance": decision_record.get("research_stance"),
        "research_stance_readiness": decision_record.get("research_stance_readiness"),
        "entry_state": decision_record.get("entry_state"),
        "entry_action": decision_record.get("entry_action"),
        "setup_tags": list(tactical.get("setup_tags") or []),
        # B. Why -- a compact headline summary. Full diagnostic detail (current_features,
        # method_diagnostics, event_classifications, sector_diagnostic, reference_trigger, ...)
        # lives exactly once, in each axis's own raw top-level block below (`fundamental`,
        # `valuation`, `catalyst`, `market_sector`, `reference_trigger`) -- never duplicated
        # here. The released Dashboard renderer (investment-workspace.js) already reads these
        # axes via a `card.X || why.X_evidence` fallback that prefers `card.X` first (and
        # `card.valuation` exclusively, never `why.valuation_evidence` at all), so this was
        # already fully redundant weight, not new information -- confirmed by reading the
        # shipped renderer before trimming (RETAINED_WORKSPACE_DIAGNOSTIC_REMATERIALIZATION_V1:
        # a duplicated ~117MB Workspace artifact exceeded GitHub's 100MB push limit).
        "why": {
            "fundamental_evidence": {
                "state": fundamental_view.get("state"), "trajectory": fundamental_view.get("trajectory"),
                "readiness": fundamental_view.get("readiness"), "research_fitness": fundamental_view.get("research_fitness"),
            },
            "valuation_evidence": {
                "relative_research_state": valuation_view.get("relative_research_state"),
                "readiness": valuation_view.get("readiness"),
                "usable_relative_method_count": valuation_view.get("usable_relative_method_count"),
            },
            "tactical_evidence": {
                "primary_entry_state": tactical.get("primary_entry_state"),
                "entry_action": tactical.get("entry_action"),
                "setup_tags": list(tactical.get("setup_tags") or []),
            },
            "market_sector_evidence": {
                "breadth_regime": market.get("breadth_regime"),
                "sector_relative_context": market.get("sector_relative_context"),
            },
            "catalyst_evidence": {
                "status": catalyst_view.get("status"),
                "qualified_current_catalysts": catalyst_view.get("qualified_current_catalysts"),
                "pending_watch_items": catalyst_view.get("pending_watch_items"),
                "event_count": catalyst_view.get("event_count"),
                "freshness_status": catalyst_view.get("freshness_status"),
                "source_session": catalyst_view.get("source_session"),
                "as_of_date": catalyst_view.get("as_of_date"),
                "age_in_sessions": catalyst_view.get("age_in_sessions"),
                "freshness_state": catalyst_view.get("freshness_state"),
            },
            "deterministic_reasons": list(reasons),
            "financial_analysis": {
                "status": financial.get("status"), "supporting": list(financial.get("supporting") or []),
                "compact": financial.get("compact"),
            },
            "counterbalancing_context": list(decision_record.get("counterbalancing_context") or []),
        },
        # C. Counter-thesis
        "counter_thesis": {
            "warnings": list(warnings),
            "key_counter_thesis": list(decision_record.get("key_counter_thesis") or []),
            "financial_analysis": {
                "counter_thesis": list(financial.get("counter_thesis") or []),
                "missing_dimensions": list(financial.get("missing_dimensions") or []),
                "current_financial_weakness": list(financial.get("current_financial_weakness") or []),
            },
            "unavailable_dimensions": sorted(set(WORKSPACE_AXES) - usable_axes),
        },
        # D. Confirmation
        "confirmation": dict(decision_record.get("confirmation_boundary") or {"status": "UNAVAILABLE"}),
        # Reference trigger/invalidation level -- diagnostic only, never a confirmed entry.
        "reference_trigger": trigger_reference,
        # E. Invalidation
        "invalidation": {
            "technical": dict(decision_record.get("technical_invalidation") or {"status": "UNAVAILABLE"}),
            "fundamental": dict(decision_record.get("fundamental_invalidation") or {"status": "UNAVAILABLE"}),
            "future_financial_invalidation_watch": list(financial.get("future_financial_invalidation_watch") or []),
        },
        # Supporting axes shown alongside the card
        "fundamental": fundamental_view,
        "valuation": valuation_view,
        "tactical": {
            "primary_entry_state": tactical.get("primary_entry_state"), "entry_action": tactical.get("entry_action"),
            "setup_tags": list(tactical.get("setup_tags") or []),
            "freshness_status": (tactical.get("freshness") or {}).get("freshness_status"),
            "source_session": (tactical.get("freshness") or {}).get("source_session"),
            # reference_trigger lives once, at the card's top level (see "reference_trigger" key
            # below) -- never duplicated here.
        },
        "market_sector": {
            "breadth_regime": market.get("breadth_regime"), "sector_relative_context": market.get("sector_relative_context"),
            "freshness_status": (market.get("freshness") or {}).get("freshness_status"),
            "sector_diagnostic": sector_diagnostic,
        },
        "catalyst": catalyst_view,
        "liquidity": _liquidity_view(opportunity_record),
        # F. Portfolio impact
        "portfolio": portfolio_view,
        # Prospective research case
        "prospective_case": prospective_record,
        # G. Data / authority
        "lineage": _lineage_view(opportunity_record),
        "authority_boundary": {
            "is_actionable": False, "no_score": True, "no_rank": True, "no_probability": True, "no_target_price": True,
            "research_stance_is_not_execution_order": True, "priority_now_is_not_buy_now": True,
            "security_attractiveness_separate_from_portfolio_fit": True,
            "portfolio_fit_does_not_mutate_research_stance": True,
            "research_action_posture_is_the_action_decision": True,
            "research_stance_is_secondary_research_screen_only": True,
            "opportunity_priority_never_alters_action_posture": True,
            "missing_private_portfolio_is_unknown_position_not_not_held": True,
        },
    }
    # DASHBOARD_INVESTOR_FIRST_PRESENTATION_SIMPLIFICATION_V1: additive, presentation-only
    business_context = (((integrated_record or {}).get("corporate_intelligence_context") or {}).get("forward_driver_context") or {}).get("business_update_context")
    if business_context is not None:
        card["business_update_context"] = copy.deepcopy(business_context)
    economics = (((integrated_record or {}).get("corporate_intelligence_context") or {}).get("forward_driver_context") or {}).get("shareholder_economics_context")
    if economics is not None:
        card["shareholder_economics_context"] = copy.deepcopy(economics)
    # bridge -- reconciles fields already on this exact card into the six-state
    # indicator_metric_display_state/v1 contract. Computes nothing new; see
    # indicator_metric_availability.py / indicator_metric_display_state.py.
    if conditional_scenario is not None:
        card["conditional_scenarios"] = conditional_scenario
    card["display_metrics"] = indicator_display_state.build_ticker_display_metrics(
        ticker, card, cohort_tickers=flow_research_cohort_tickers,
        technical_coverage_disposition_record=(technical_coverage_disposition_records or {}).get(ticker),
        technical_history_recovery_record=(technical_history_recovery_records or {}).get(ticker),
    )
    return card


def _conditional_case_view(row: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(row, Mapping) or row.get("is_actionable") is True or "probability" in row or "target_price" in row:
        return {
            "case_status": "BLOCKED",
            "reason_code": "CASE_MISSING_OR_TARGET_NOT_ADMITTED",
            "probability_status": "UNKNOWN_UNCALIBRATED",
            "is_actionable": False,
        }
    return {
        "case_status": row.get("case_status"),
        "reason_code": row.get("reason_code"),
        "probability_status": "UNKNOWN_UNCALIBRATED",
        "is_actionable": False,
    }


def conditional_scenario_view(record: Mapping[str, Any]) -> dict[str, Any]:
    """Compact an already bound Bear/Base/Bull record. No new case and no price target."""
    return {
        "source_contract": "current_evidence_bound_scenario_integrated_binding/v1",
        "probability_status": "NOT_EMITTED",
        "official_target_price_status": "NOT_EMITTED",
        "is_actionable": False,
        "bear": _conditional_case_view(record.get("bear_case")),
        "base": _conditional_case_view(record.get("base_case")),
        "bull": _conditional_case_view(record.get("bull_case")),
        "limitations": list(record.get("limitations") or []),
    }


def _accepted_scenario_binding(binding: Mapping[str, Any] | None, session: str | None) -> Mapping[str, Any] | None:
    if not isinstance(binding, Mapping) or not session:
        return None
    if binding.get("contract_version") != "current_evidence_bound_scenario_integrated_binding/v1":
        return None
    if binding.get("session") != session or binding.get("is_actionable") is not False:
        return None
    if binding.get("probability_status") != "UNKNOWN_UNCALIBRATED":
        return None
    records = binding.get("records")
    if not isinstance(records, Mapping):
        return None
    return binding


def build_artifacts(
    *,
    opportunity_artifact: Mapping[str, Any],
    decision_artifact: Mapping[str, Any],
    leadership: Mapping[str, Any] | None = None,
    portfolio_research: Mapping[str, Any] | None = None,
    prospective_lifecycle: Mapping[str, Any] | None = None,
    requested_at: str,
    current_research_scope: Mapping[str, Any] | None = None,
    signal_velocity_artifact: Mapping[str, Any] | None = None,
    flow_price_artifact: Mapping[str, Any] | None = None,
    flow_research_cohort_tickers: frozenset[str] = frozenset(),
    technical_coverage_disposition: Mapping[str, Any] | None = None,
    technical_history_recovery: Mapping[str, Any] | None = None,
    integrated_decision_artifact: Mapping[str, Any] | None = None,
    integrated_scenario_binding: Mapping[str, Any] | None = None,
    selected_opportunity_comparison: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Join a matched opportunity_context/v1 + security_decision_context/v1 pair into the
    compact investment_decision_workspace_projection/v1 artifact. Raises fail-closed if the two
    artifacts are not the same lineage pair, if a ticker is present in one but not the other, or
    if the denominator is empty. leadership/portfolio_research/prospective_lifecycle are optional
    enrichment inputs; their absence degrades individual card fields to explicit unavailable
    states, never the whole workspace.

    ``current_research_scope`` is a fully opt-in, explicit seam: omitted (the default), the
    denominator and every card are byte-identical to the pre-existing behavior. When supplied
    (the return value of ``current_research_official_universe_scope.resolve_scope``), every card
    is built EXACTLY as before -- decision fields (research_stance, entry_state, valuation,
    thesis/counter-thesis, confirmation, invalidation, financial context, ...) are never
    re-derived or mutated by scope.

    ``technical_coverage_disposition``/``technical_history_recovery`` (both optional, both a
    fully opt-in explicit seam like ``current_research_scope`` above) are real
    ``same_session_technical_coverage_disposition/v1``/``market_wide_current_technical_
    coverage_scaleout/v1`` artifacts for feeding ``indicator_metric_availability.py``'s
    precise technical-trend blocker classification (INDICATOR_METRIC_AVAILABILITY_RECOVERY_
    CLASSIFICATION_CORRECTIVE_V1). Both are session-coherence- and content-identity-checked
    once here (``_coherent_technical_evidence()``) against this call's own resolved
    ``as_of_session`` before any per-ticker lookup -- a stale, mismatched, or corrupted
    artifact is dropped entirely, never partially trusted or silently mixed across sessions.
    Omitted (the default) or dropped for incoherence, every card's ``technical_trend_entry_
    state`` availability record degrades to indicator_metric_availability.py's own existing
    fail-closed ``UNKNOWN_BLOCKER`` -- it never re-fabricates the corrected blanket
    ``RECOVER_NOW_EXISTING_PROVIDER_PATH`` claim. No other card field is affected either way.

    CURRENT_OFFICIAL_RESEARCH_UNIVERSE_PRODUCT_CUTOVER_AND_RELEASE_INTEGRATION_V1: supplying
    ``current_research_scope`` never narrows or drops the Daily ticker denominator -- every card
    this function would otherwise build stays present. Each card instead gains an additive
    ``official_research_scope`` field (``current_research_official_universe_scope.
    ticker_scope_view``), and ``coverage`` gains an aggregate scope-count block. A ticker outside
    the current official research scope is presented with an explicit reason, never dropped.
    """
    if opportunity_artifact.get("contract_version") != "opportunity_context/v1":
        raise InvestmentDecisionWorkspaceError("OPPORTUNITY_CONTRACT_UNSUPPORTED")
    if decision_artifact.get("contract_version") != "security_decision_context/v1":
        raise InvestmentDecisionWorkspaceError("DECISION_CONTRACT_UNSUPPORTED")
    if decision_artifact.get("source_artifacts", {}).get("opportunity_context") != opportunity_artifact.get("artifact_identity"):
        raise InvestmentDecisionWorkspaceError("OPPORTUNITY_DECISION_LINEAGE_MISMATCH")

    opportunity_records = opportunity_artifact.get("records")
    decision_records = decision_artifact.get("records")
    if not isinstance(opportunity_records, Mapping) or not isinstance(decision_records, Mapping):
        raise InvestmentDecisionWorkspaceError("SOURCE_RECORDS_INVALID")
    tickers = sorted(opportunity_records)
    if not tickers:
        raise InvestmentDecisionWorkspaceError("EMPTY_WORKSPACE_DENOMINATOR")
    if set(opportunity_records) != set(decision_records):
        raise InvestmentDecisionWorkspaceError("OPPORTUNITY_DECISION_TICKER_SET_MISMATCH")
    # CURRENT_DECISION_SURFACE_CONVERGENCE_V1: the exact Integrated Decision artifact used by the
    # AI/current-decision delivery is the single action-decision authority for every card. Same
    # session, same ticker set, self-consistent identity -- or no Workspace at all (never a silent
    # fallback to research_stance as the action decision).
    integrated_records = _coherent_integrated_records(
        integrated_decision_artifact,
        as_of_session=opportunity_artifact.get("as_of_session") or decision_artifact.get("as_of_session"),
        tickers=tickers,
    )

    leadership_records = (leadership or {}).get("ticker_contexts") if isinstance(leadership, Mapping) else None
    if not isinstance(leadership_records, Mapping):
        leadership_records = {}

    technical_disposition_records, technical_recovery_records = _coherent_technical_evidence(
        as_of_session=opportunity_artifact.get("as_of_session") or decision_artifact.get("as_of_session"),
        technical_coverage_disposition=technical_coverage_disposition,
        technical_history_recovery=technical_history_recovery,
    )

    current_research_scope_supplied = current_research_scope is not None
    current_research_scope_applied = bool(
        isinstance(current_research_scope, Mapping) and current_research_scope.get("temporally_eligible")
    )

    as_of_session = opportunity_artifact.get("as_of_session") or decision_artifact.get("as_of_session")
    scenario_binding = _accepted_scenario_binding(integrated_scenario_binding, as_of_session)
    scenario_records = (scenario_binding or {}).get("records") if isinstance(scenario_binding, Mapping) else {}
    cards: dict[str, Any] = {}
    for ticker in tickers:
        sector = _sector_label(leadership_records, ticker)
        card = build_ticker_card(
            ticker=ticker,
            opportunity_record=opportunity_records[ticker],
            decision_record=decision_records[ticker],
            sector=sector,
            portfolio_research=portfolio_research,
            prospective_record=_prospective_view(prospective_lifecycle, ticker),
            leadership_records=leadership_records,
            signal_velocity_artifact=signal_velocity_artifact,
            flow_price_artifact=flow_price_artifact,
            flow_research_cohort_tickers=flow_research_cohort_tickers,
            technical_coverage_disposition_records=technical_disposition_records,
            technical_history_recovery_records=technical_recovery_records,
            integrated_record=integrated_records[ticker],
            conditional_scenario=(
                conditional_scenario_view(scenario_records[ticker])
                if isinstance(scenario_records, Mapping) and isinstance(scenario_records.get(ticker), Mapping)
                else None
            ),
        )
        if current_research_scope_supplied:
            card["official_research_scope"] = current_research_official_universe_scope_module.ticker_scope_view(
                current_research_scope, ticker,
            )
        cards[ticker] = card

    if set(cards) != set(tickers):
        raise InvestmentDecisionWorkspaceError("SILENT_TICKER_DROP")

    pre_scope_ticker_count = len(cards)
    official_scope_coverage: dict[str, Any] | None = None
    if current_research_scope_supplied:
        _scope_mod = current_research_official_universe_scope_module
        in_scope = sum(card["official_research_scope"]["scope_bucket"] == _scope_mod.SIMPLE_IN_SCOPE for card in cards.values())
        outside_scope = sum(card["official_research_scope"]["scope_bucket"] == _scope_mod.SIMPLE_OUTSIDE_SCOPE for card in cards.values())
        unknown_scope = len(cards) - in_scope - outside_scope
        official_scope_coverage = {
            "temporally_eligible": current_research_scope_applied,
            "disposition": current_research_scope.get("disposition") if isinstance(current_research_scope, Mapping) else None,
            "research_session": current_research_scope.get("research_session") if isinstance(current_research_scope, Mapping) else None,
            "official_snapshot_observed_at": current_research_scope.get("official_snapshot_observed_at") if isinstance(current_research_scope, Mapping) else None,
            "workspace_denominator": len(cards),
            "current_official_research_scope_count": in_scope,
            "outside_current_official_scope_count": outside_scope,
            "current_official_scope_unknown_count": unknown_scope,
        }

    stance_counts = Counter(card["research_stance"] or "NONE" for card in cards.values())
    posture_counts = Counter(card["research_action_posture"] for card in cards.values())
    currency_counts = Counter(
        integrated_decision_module.evidence_currency_class(card["evidence_currency"]) for card in cards.values()
    )
    position_counts = Counter(card["position_context"]["position_state"] for card in cards.values())
    entry_state_counts = Counter(card["entry_state"] or "NONE" for card in cards.values())
    valuation_counts = Counter(card["valuation"]["relative_research_state"] or "NONE" for card in cards.values())
    guard_applied_count = sum(1 for card in cards.values() if card["valuation"]["market_cap_semantic_guard_applied"])
    portfolio_evaluated_count = sum(1 for card in cards.values() if card["portfolio"]["evaluated"])
    prospective_available_count = sum(
        1 for card in cards.values() if card["prospective_case"]["status"] == "ACTIVE_CASES_AVAILABLE"
    )
    stale_axis_count = sum(
        1 for card in cards.values()
        if any(status not in {None, "CURRENT"} for status in (card["lineage"]["per_axis_freshness"] or {}).values())
    )
    financial_available_count = sum(card["why"]["financial_analysis"]["status"] == "AVAILABLE" for card in cards.values())
    signal_velocity_distribution = Counter(card["signal_velocity"]["overall_transition_state"] for card in cards.values())
    # Flow-Price coverage is deliberately denominated against the configured research cohort,
    # never the full Daily ticker universe -- FLOW_UNAVAILABLE for a ticker outside that cohort
    # is a scope fact, not a data-quality failure, and must never read like a market statistic.
    cohort_in_workspace = sorted(t for t in flow_research_cohort_tickers if t in cards)
    flow_relationship_distribution_within_cohort = Counter(
        cards[t]["flow_price"]["relationship"] for t in cohort_in_workspace
    )

    source_artifacts = {
        "opportunity_context": opportunity_artifact.get("artifact_identity"),
        "security_decision_context": decision_artifact.get("artifact_identity"),
        "market_sector_leadership": (leadership or {}).get("artifact_identity"),
        "portfolio_research_context": (portfolio_research or {}).get("artifact_identity"),
        "prospective_thesis_lifecycle": (prospective_lifecycle or {}).get("artifact_identity"),
        "current_research_official_universe_scope": (
            {"research_session": current_research_scope.get("research_session"), "official_snapshot_observed_at": current_research_scope.get("official_snapshot_observed_at")}
            if current_research_scope_supplied else None
        ),
        "signal_velocity": (signal_velocity_artifact or {}).get("artifact_identity"),
        "flow_price_divergence_shadow": (flow_price_artifact or {}).get("artifact_identity"),
        "technical_coverage_disposition": (
            technical_coverage_disposition.get("artifact_identity")
            if technical_disposition_records is not None else None
        ),
        "technical_history_recovery": (
            technical_history_recovery.get("artifact_identity")
            if technical_recovery_records is not None else None
        ),
        "integrated_investment_decision_product": integrated_decision_artifact.get("artifact_identity"),
    }
    if scenario_binding is not None:
        source_artifacts["current_evidence_bound_scenario_integrated_binding"] = scenario_binding.get("artifact_identity")
    evaluated_identity = (opportunity_artifact.get("source_artifacts") or {}).get("current_research_valuation_context")
    if evaluated_identity:
        source_artifacts["current_research_valuation_context"] = evaluated_identity

    artifact: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "contract_version": CONTRACT_VERSION, "milestone": MILESTONE,
        "requested_at": requested_at, "as_of_session": opportunity_artifact.get("as_of_session"),
        "source_artifacts": source_artifacts,
        "official_scope_coverage": official_scope_coverage,
        "coverage": {
            "ticker_denominator": len(cards),
            "workspace_coverage": len(cards),
            "zero_silent_ticker_drops": True,
            "pre_scope_ticker_count": pre_scope_ticker_count,
            "current_research_scope_supplied": current_research_scope_supplied,
            "current_research_scope_applied": current_research_scope_applied,
            "research_action_posture_distribution": dict(sorted(posture_counts.items())),
            "evidence_currency_distribution": dict(sorted(currency_counts.items())),
            "position_context_distribution": dict(sorted(position_counts.items())),
            "position_conditional_action_count": sum(
                1 for card in cards.values() if card["action_presentation"]["position_conditional"]
            ),
            "opportunity_priority_available_count": sum(
                1 for card in cards.values() if card["opportunity_priority"].get("status") == "AVAILABLE"
            ),
            # Secondary research-screen diagnostic only (see decision_authority below).
            "research_stance_distribution": dict(sorted(stance_counts.items())),
            "entry_state_distribution": dict(sorted(entry_state_counts.items())),
            "valuation_relative_state_distribution": dict(sorted(valuation_counts.items())),
            "market_cap_semantic_guard_applied_count": guard_applied_count,
            "portfolio_evaluated_count": portfolio_evaluated_count,
            "prospective_cases_available_count": prospective_available_count,
            "stale_axis_present_count": stale_axis_count,
            "financial_analysis_available_count": financial_available_count,
            "signal_velocity_distribution": dict(sorted(signal_velocity_distribution.items())),
            "flow_price_research_cohort_tickers": cohort_in_workspace,
            "flow_price_research_cohort_count": len(cohort_in_workspace),
            "flow_price_relationship_distribution_within_cohort": dict(sorted(flow_relationship_distribution_within_cohort.items())),
        },
        "blocked_outputs": {
            "universal_score": "SCORING_PROHIBITED", "ordinal_rank": "RANKING_PROHIBITED",
            "probability_of_success": "FORECAST_PROHIBITED", "target_price": "NOT_EMITTED",
            "backtest_or_pit_outcome": "NOT_EMITTED", "portfolio_optimization": "NOT_EMITTED",
        },
        "decision_authority": {
            "primary_action_decision_field": "research_action_posture",
            "primary_action_decision_source": integrated_decision_artifact.get("artifact_identity"),
            "evidence_currency_field": "evidence_currency",
            "research_stance_role": "SECONDARY_RESEARCH_SCREEN_CANDIDATE_CONTEXT_NOT_AN_ACTION_RECOMMENDATION",
            "opportunity_priority_role": "ORTHOGONAL_INSPECTION_AXIS_NEVER_ALTERS_ACTION_POSTURE",
            "position_context_role": "EXPLICIT_UNKNOWN_WITHOUT_PRIVATE_PORTFOLIO_NEVER_NOT_HELD",
        },
        "cards": cards,
        "authority_effect": "NONE / PRODUCT_WORKSPACE_ONLY",
        # Static per-metric_id label/family, published exactly once (never per ticker) --
        # see indicator_metric_display_state.py's module docstring for the size rationale.
        # Per-ticker display_state/value live at card["display_metrics"][metric_id].
        "display_metric_catalog": indicator_display_state.DISPLAY_METRIC_CATALOG,
    }
    if selected_opportunity_comparison is not None:
        # Built upstream by the composition root (Action Center/packet owner); embedded only
        # after its identity, Integrated Decision source, session and card scope verify.
        from stocklookup_core.research.evidence_aware_candidate_comparison import verified_comparison_for_source
        try:
            artifact["selected_opportunity_comparison"] = verified_comparison_for_source(
                selected_opportunity_comparison, integrated_decision=integrated_decision_artifact, tickers_in_scope=cards)
        except ValueError as exc:
            raise InvestmentDecisionWorkspaceError(str(exc)) from exc
    from stocklookup_core.valuation.provider_research_valuation import project_surface
    artifact = project_surface(artifact)
    artifact.update(content_identity(artifact))
    return artifact
