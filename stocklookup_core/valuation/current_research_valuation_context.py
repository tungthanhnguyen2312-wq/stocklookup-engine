"""Current research valuation + same-method peer context over retained inputs.

Reuses existing valuation applicability, share-basis tiers, and Tactical V2 percentile
semantics. It does not invent DCF, fair-value, consensus, target prices, or probabilities.
"""
from __future__ import annotations

import calendar
import copy
import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date
import re
from statistics import median
from typing import Any, Mapping, Sequence

from stocklookup_core.financial import monetary_basis_contract as basis_contract
from stocklookup_core.financial import financial_analysis_engine_v2 as financial_engine
from stocklookup_core.evidence import dual_reader_transcription as dual
from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import RESEARCH_SHARE_AUTHORITIES, _applicability, _market_cap_monetary_basis
from stocklookup_core.evidence.price_representation_contract import label_last_trade, merge_warnings, LAST_TRADE_FIELDS
from stocklookup_core.financial.operational_fundamental_context_integration import MAX_COMPLETED_QUARTER_LAG
from stocklookup_core.evidence.temporal_freshness import UNAVAILABLE, completed_quarter_lag, separate_financial_clock
from stocklookup_core.valuation.freshness import classify_valuation_freshness, axis_is_research_usable
from stocklookup_core.financial.sector_relative_research_context import MIN_COHORT_MEMBERS
from stocklookup_core.valuation import provider_research_valuation as provider_valuation

CONTRACT_VERSION = "current_research_valuation_context/v1"
PE_TTM = "P/E_TTM"
PS_TTM = "P/S_TTM"
PB = "P/B"
PB_CURRENT_RESEARCH = "P/B_CURRENT_RESEARCH"
PB_OFFICIAL_RESEARCH = "P/B_OFFICIAL_RESEARCH"
PE_REPORTED_PERIOD = "P/E_REPORTED_PERIOD"
PS_REPORTED_PERIOD = "P/S_REPORTED_PERIOD"
PE_EXISTING = "P/E"
PS_EXISTING = "P/S"
EV_EBITDA = "EV/EBITDA"
EV_SALES = "EV/Sales"
MARKET_CAP = "market_cap"
# MARKET_WIDE_FUNDAMENTAL_VALUATION_ANALYTICAL_PRODUCT_V1: a second, genuinely distinct
# EV/EBITDA method identity sourced from `market_wide_calculation_readiness.py` (sign-aware,
# cross-statement-coherent, currency/scale/period-compatible by construction -- CORE_VALUATION_
# METHOD_COVERAGE_AND_CONSISTENCY_V1 activated that engine but deliberately did not wire it into
# any live product). `EV_EBITDA` above stays untouched: its own upstream (`market_wide_current_
# valuation_input_scaleout`) structurally never retains an exact EBITDA figure, so it is always
# INPUT_BLOCKED by construction -- never collapsed into or relabelled as this new method.
EV_EBITDA_CALC_READY = "EV/EBITDA_CALC_READY"
TTM_METHODS = (PE_TTM, PS_TTM)
EXISTING_MULTIPLES = (PE_EXISTING, PS_EXISTING, PB, EV_SALES, EV_EBITDA)
CALCULATION_READINESS_METHODS = (EV_EBITDA_CALC_READY,)
RELATIVE_METHODS = (PE_TTM, PS_TTM, PE_EXISTING, PS_EXISTING, PB, PB_CURRENT_RESEARCH, EV_SALES, EV_EBITDA, EV_EBITDA_CALC_READY)
REPORTED_PERIOD_METHODS = (PE_REPORTED_PERIOD, PS_REPORTED_PERIOD, PB_OFFICIAL_RESEARCH)
APPLICABLE = "APPLICABLE"
NOT_APPLICABLE = "NOT_APPLICABLE"
INPUT_BLOCKED = "INPUT_BLOCKED"
EXACT_OR_QUALIFIED = "EXACT_OR_QUALIFIED"
CURRENT_SHARE_RESEARCH_PROXY = "CURRENT_SHARE_RESEARCH_PROXY"
PROVIDER_VALUATION_PROXY = "PROVIDER_VALUATION_PROXY"
SHARE_UNAVAILABLE = "UNAVAILABLE"
NEGATIVE_EARNINGS = "NEGATIVE_EARNINGS"
ZERO_OR_NEAR_ZERO_EARNINGS = "ZERO_OR_NEAR_ZERO_EARNINGS"
PE_NOT_MEANINGFUL = "PE_NOT_MEANINGFUL"
TURNAROUND_CONTEXT = "TURNAROUND_CONTEXT"
READY_STATUSES = frozenset({"READY_RESEARCH", "READY_RESEARCH_PROXY", "PARTIAL_RESEARCH", "RESEARCH_USABLE", "READY"})
IMPLIED_EXPECTATIONS_UNAVAILABLE = "IMPLIED_EXPECTATIONS_UNAVAILABLE"
# WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1: availability and authority
# are orthogonal. AVAILABLE_QUALIFIED / AVAILABLE_REFERENCE_ONLY / NOT_AVAILABLE describe
# whether a genuine retained value exists and, if so, whether it is qualified for the stronger
# (peer-relative) use -- never a replacement for `status`/`applicability`, only an additive
# display-oriented lens over them.
AVAILABLE_QUALIFIED = "AVAILABLE_QUALIFIED"
AVAILABLE_REFERENCE_ONLY = "AVAILABLE_REFERENCE_ONLY"
NOT_AVAILABLE = "NOT_AVAILABLE"


def share_basis_class(share: Mapping[str, Any] | None) -> str:
    """Map existing share-authority vocabulary onto the opportunity share-basis contract."""
    share = share or {}
    authority = str(share.get("authority") or "")
    if share.get("authoritative_current_market_cap_eligible") or authority in {
        "qualified_official", "qualified_current_common_shares",
    }:
        return EXACT_OR_QUALIFIED
    if share.get("research_proxy_eligible") or authority in RESEARCH_SHARE_AUTHORITIES:
        return CURRENT_SHARE_RESEARCH_PROXY
    if authority in {"", "unavailable", "unknown"} or share.get("status") in {
        None, "UNAVAILABLE", "OFFICIAL_REGISTERED_SHARES_STALE_EVENT", "OFFICIAL_REGISTERED_SHARES_UNPROVEN_PRICE_GAP",
    }:
        return SHARE_UNAVAILABLE
    return PROVIDER_VALUATION_PROXY


def _numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _feature(record: Mapping[str, Any] | None, feature_id: str) -> Mapping[str, Any]:
    context = (record or {}).get("fundamental_feature_context") or {}
    features = context.get("current_features") or (record or {}).get("features") or {}
    item = features.get(feature_id) or {}
    return item if isinstance(item, Mapping) else {}


def _known_basis(value: Any) -> bool:
    """Delegates to the shared contract so "unknown" spellings are recognized in one place."""
    return basis_contract.known(value)


def _ttm_monetary_basis(*, currency: Any, scale: Any, feature_id: str, provider: Any) -> dict[str, Any]:
    """TTM flow basis is never official and lacks retained unit-scale proof.

    The VCI balance-sheet stock verdict does not qualify income-statement flows.
    Retained TTM inputs remain UNKNOWN without their own monetary proof.
    """
    return basis_contract.build_basis(
        currency=currency, scale=scale,
        basis_source=f"financial_analysis_engine_v2 feature={feature_id!r} provider={provider!r}",
    )


def _qualified_ttm(feature_id: str, record: Mapping[str, Any] | None, context_identity: str | None) -> dict[str, Any] | None:
    feature = ((record or {}).get("features") or {}).get(feature_id) or {}
    research = (feature.get("evidence_tier") == dual.EVIDENCE_TIER or any(
        p.get("evidence_tier") == dual.EVIDENCE_TIER for p in feature.get("provider_source_provenance") or []))
    if not research and (feature.get("fitness") != "READY" or not _numeric(feature.get("value"))):
        return None
    lineage = list(feature.get("provider_source_provenance") or [])
    provider = lineage[0].get("provider") if lineage else None
    basis = _ttm_monetary_basis(currency=feature.get("currency"), scale=feature.get("scale"),
                                feature_id=feature_id, provider=provider)
    result = {"status": "READY" if feature.get("fitness") == "READY" else INPUT_BLOCKED,
            "value": feature.get("value"), "method": feature.get("method"),
            "input_periods": list(feature.get("period_identity") or []), "compatibility_class": "QUALIFIED_FINANCIAL_ANALYSIS_V2",
            "blocker_reason_codes": list(feature.get("reason_codes") or []), "ttm_input_source": "NEW_QUALIFIED_TTM_SELECTED",
            "ttm_source_context_identity": context_identity, "ttm_feature_id": feature_id,
            "ttm_provider": provider, "ttm_currency": basis["currency"], "ttm_scale": basis["native_scale"],
            "ttm_fitness": feature.get("fitness"), "ttm_source_conflict": False, "ttm_monetary_basis": basis}
    if research:
        result.update({key: copy.deepcopy(feature[key]) for key in dual.RESEARCH_METHOD_FIELDS if key in feature})
        result.update(compatibility_class=dual.RESEARCH_ONLY_COMPATIBILITY_CLASS,
            authority_effect="OFFLINE_RESEARCH_ONLY", evidence_tier=dual.EVIDENCE_TIER, pit_backtest_eligible=False)
    return result


def _select_ttm(*, old: Mapping[str, Any], qualified: Mapping[str, Any] | None) -> dict[str, Any]:
    old_ready = old.get("status") in READY_STATUSES and _numeric(old.get("value"))
    if qualified and qualified.get("compatibility_class") == dual.RESEARCH_ONLY_COMPATIBILITY_CLASS and old_ready:
        return _select_ttm(old=old, qualified=None)
    if qualified:
        conflict = old_ready and float(old["value"]) != float(qualified["value"])
        result = dict(qualified)
        result["ttm_input_source"] = "BOTH_PRESENT_CONFLICT" if conflict else ("BOTH_PRESENT_NEW_SELECTED" if old_ready else "NEW_QUALIFIED_TTM_SELECTED")
        result["ttm_source_conflict"] = conflict
        result["old_ttm_value"] = old.get("value") if old_ready else None
        return result
    if old_ready:
        old_provider = ((old.get("provider_source_lineage") or [{}])[0]).get("provider")
        old_basis = _ttm_monetary_basis(currency=old.get("currency"), scale=old.get("scale"),
                                        feature_id=str(old.get("feature_id")), provider=old_provider)
        return {**dict(old), "ttm_input_source": "OLD_TTM_FALLBACK_SELECTED", "ttm_source_context_identity": None,
                "ttm_feature_id": old.get("feature_id"), "ttm_provider": old_provider,
                "ttm_currency": old_basis["currency"], "ttm_scale": old_basis["native_scale"], "ttm_fitness": old.get("status"),
                "ttm_source_conflict": False, "ttm_monetary_basis": old_basis}
    no_ttm_basis = _ttm_monetary_basis(currency=None, scale=None, feature_id=str(old.get("feature_id")), provider=None)
    return {**dict(old), "ttm_input_source": "NO_TTM", "ttm_source_context_identity": None,
            "ttm_feature_id": old.get("feature_id"), "ttm_provider": None, "ttm_currency": None,
            "ttm_scale": None, "ttm_fitness": old.get("status"), "ttm_source_conflict": False,
            "ttm_monetary_basis": no_ttm_basis}


def _market_cap_basis_envelope(market_cap: Mapping[str, Any]) -> dict[str, Any]:
    """Reconstruct the market_cap metric's monetary basis from its own flat fields.

    Prefers the richer `monetary_basis` envelope `market_wide_current_valuation_input_
    scaleout.py` attaches when present; falls back to the flat `currency`/`scale` pair
    (and, absent even those, UNKNOWN) so a caller supplying a minimal/synthetic
    market_cap dict -- as tests do -- is judged on exactly the fields it declares.
    """
    envelope = market_cap.get("monetary_basis")
    if isinstance(envelope, Mapping) and envelope.get("basis_status") in basis_contract.BASIS_STATUSES:
        return dict(envelope)
    return basis_contract.build_basis(
        currency=market_cap.get("currency"), scale=market_cap.get("scale"),
        basis_status=market_cap.get("monetary_basis_status"),
        basis_source=str(market_cap.get("monetary_basis_source") or "market_cap.currency/scale"),
    )


def _monetary_basis_compatible(ttm: Mapping[str, Any], market_cap: Mapping[str, Any]) -> tuple[bool, str | None]:
    ttm_basis = ttm.get("ttm_monetary_basis")
    if not isinstance(ttm_basis, Mapping):
        ttm_basis = basis_contract.build_basis(
            currency=ttm.get("ttm_currency"), scale=ttm.get("ttm_scale"),
            basis_source=f"ttm_feature={ttm.get('ttm_feature_id')!r}",
        )
    return basis_contract.compatible(ttm_basis, _market_cap_basis_envelope(market_cap))


def _entity(feature_record: Mapping[str, Any] | None, valuation_record: Mapping[str, Any] | None,
            entity_applicability: Mapping[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    """Resolve method applicability's entity class from every supplied surface.

    The upstream valuation lane's class comes from its own narrower issuer panel, so it is often
    ``unknown`` for issuers the governed current-state authority already classifies. Any known
    class may resolve; two known classes that disagree fail closed as a conflict.
    """
    upstream = (valuation_record or {}).get("entity_class") or (valuation_record or {}).get("entity_type")
    feature = (feature_record or {}).get("entity_class") or (feature_record or {}).get("entity_type")
    governed_status = (entity_applicability or {}).get("applicability_status")
    governed = (entity_applicability or {}).get("entity_class") if governed_status == "RESOLVED" else None
    known = {
        source: value for source, value in (
            ("UPSTREAM_VALUATION_LANE", upstream), ("FEATURE_STORE_RECORD", feature),
            ("GOVERNED_CURRENT_STATE_AUTHORITY", governed),
        ) if isinstance(value, str) and value and value != "unknown"
    }
    detail = {
        "upstream_valuation_lane_entity_class": upstream if isinstance(upstream, str) and upstream else "unknown",
        "governed_applicability_status": governed_status or "NOT_SUPPLIED",
        "governed_authority_tier": (entity_applicability or {}).get("authority_tier"),
        "authority_scope": "CURRENT_STATE_ONLY", "historical_pit_authority": "NOT_ESTABLISHED",
    }
    if governed_status == "CONFLICT" or len(set(known.values())) > 1:
        return "unknown", {**detail, "status": "CONFLICT", "sources": sorted(known), "reason_codes": ["ENTITY_CLASS_CONFLICT"]}
    if known:
        return next(iter(known.values())), {**detail, "status": "RESOLVED", "sources": sorted(known), "reason_codes": []}
    return "unknown", {**detail, "status": "UNRESOLVED", "sources": [], "reason_codes": ["ENTITY_CLASS_UNRESOLVED"]}


def _method_applicability(entity: str, method_id: str) -> str:
    if method_id == MARKET_CAP:
        mapped = _applicability(entity, "market_cap")
    elif method_id in {PE_TTM, PE_EXISTING, PE_REPORTED_PERIOD, "P/E_TOTAL_INCLUDING_NCI"}:
        mapped = _applicability(entity, "P/E")
    elif method_id in {PS_TTM, PS_EXISTING, PS_REPORTED_PERIOD}:
        mapped = _applicability(entity, "P/S")
    elif method_id in {PB, PB_CURRENT_RESEARCH, PB_OFFICIAL_RESEARCH}:
        mapped = _applicability(entity, "P/B")
    elif method_id == EV_EBITDA:
        mapped = _applicability(entity, "EV/EBITDA")
    elif method_id == EV_SALES:
        mapped = _applicability(entity, "EV/Sales")
    else:
        mapped = "BLOCKED_ENTITY_CLASS_UNKNOWN"
    if mapped == "NOT_APPLICABLE":
        return NOT_APPLICABLE
    if mapped in {"BLOCKED_ENTITY_CLASS_UNKNOWN"}:
        return INPUT_BLOCKED
    return APPLICABLE


def _earnings_state(ttm: Mapping[str, Any], profit: Mapping[str, Any]) -> str | None:
    value = ttm.get("value") if ttm.get("status") in READY_STATUSES else None
    if _numeric(value) and value < 0:
        return NEGATIVE_EARNINGS
    if _numeric(value) and value == 0:
        return ZERO_OR_NEAR_ZERO_EARNINGS
    state = profit.get("categorical_state")
    if state == "LOSS_MAKING":
        return TURNAROUND_CONTEXT
    if state == "BREAK_EVEN":
        return ZERO_OR_NEAR_ZERO_EARNINGS
    return None


def _method_shell(method_id: str, *, applicability: str, status: str, value: Any = None,
                  blockers: Sequence[str] = (), extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    row = {
        "method_id": method_id, "applicability": applicability, "status": status,
        "value": value if status in {"RESEARCH_USABLE", "READY"} else None,
        "blocker_reason_codes": list(blockers),
        "is_actionable": False, "target_price": None, "fair_value": None, "probability": None,
    }
    if extra:
        row.update(dict(extra))
    return row


def _ttm_method(*, method_id: str, metric: str, ttm: Mapping[str, Any], market_cap: Mapping[str, Any],
                share_class: str, entity: str, earnings_state: str | None) -> dict[str, Any]:
    applicability = _method_applicability(entity, method_id)
    extra = {
        "period_basis": "TTM_SUM",
        "ttm_method": ttm.get("method"),
        "ttm_status": ttm.get("status"),
        "ttm_compatibility_class": ttm.get("compatibility_class"),
        "input_periods": list(ttm.get("input_periods") or []),
        "ttm_periods": list(ttm.get("input_periods") or []),
        "share_basis": share_class,
        "numerator": "RESEARCH_USABLE_MARKET_CAP",
        "denominator_feature": metric,
        "ttm_input_source": ttm.get("ttm_input_source"), "ttm_source_context_identity": ttm.get("ttm_source_context_identity"),
        "ttm_feature_id": ttm.get("ttm_feature_id"), "ttm_provider": ttm.get("ttm_provider"),
        "ttm_currency": ttm.get("ttm_currency"), "ttm_scale": ttm.get("ttm_scale"), "ttm_fitness": ttm.get("ttm_fitness"),
        "ttm_source_conflict": bool(ttm.get("ttm_source_conflict")),
        "ttm_monetary_basis": ttm.get("ttm_monetary_basis"),
        "market_cap_monetary_basis": _market_cap_basis_envelope(market_cap),
    }
    if ttm.get("compatibility_class") == dual.RESEARCH_ONLY_COMPATIBILITY_CLASS:
        extra.update({key: copy.deepcopy(ttm[key]) for key in dual.RESEARCH_METHOD_FIELDS if key in ttm})
    if applicability == NOT_APPLICABLE:
        return _method_shell(method_id, applicability=applicability, status=NOT_APPLICABLE,
                             blockers=["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], extra=extra)
    ttm_ready = ttm.get("status") in READY_STATUSES and _numeric(ttm.get("value"))
    if method_id == PE_TTM and ttm_ready and ttm["value"] <= 0:
        state = NEGATIVE_EARNINGS if ttm["value"] < 0 else ZERO_OR_NEAR_ZERO_EARNINGS
        return _method_shell(method_id, applicability=applicability, status=PE_NOT_MEANINGFUL,
                             blockers=[state, PE_NOT_MEANINGFUL], extra={**extra, "earnings_state": state})
    if method_id == PE_TTM and not ttm_ready and earnings_state in {NEGATIVE_EARNINGS, ZERO_OR_NEAR_ZERO_EARNINGS, TURNAROUND_CONTEXT}:
        return _method_shell(method_id, applicability=applicability, status=PE_NOT_MEANINGFUL,
                             blockers=[earnings_state, PE_NOT_MEANINGFUL, *(ttm.get("blocker_reason_codes") or [])],
                             extra={**extra, "earnings_state": earnings_state})
    if ttm.get("status") not in READY_STATUSES or not _numeric(ttm.get("value")):
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=list(ttm.get("blocker_reason_codes") or ["TTM_INPUT_UNAVAILABLE"]), extra=extra)
    if market_cap.get("status") not in {"RESEARCH_USABLE", "READY"} or not _numeric(market_cap.get("value")):
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["MARKET_CAP_RESEARCH_INPUT_UNAVAILABLE"], extra=extra)
    if share_class == SHARE_UNAVAILABLE:
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["SHARE_BASIS_UNAVAILABLE"], extra=extra)
    basis_ok, basis_blocker = _monetary_basis_compatible(ttm, market_cap)
    if not basis_ok:
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=[basis_blocker], extra=extra)
    denominator = ttm["value"]
    if method_id == PE_TTM and denominator <= 0:
        state = NEGATIVE_EARNINGS if denominator < 0 else ZERO_OR_NEAR_ZERO_EARNINGS
        return _method_shell(method_id, applicability=applicability, status=PE_NOT_MEANINGFUL,
                             blockers=[state, PE_NOT_MEANINGFUL], extra={**extra, "earnings_state": state})
    if denominator == 0:
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["ZERO_DENOMINATOR"], extra=extra)
    # Normalize each side through its own proven multiplier before dividing (a no-op today,
    # since no multiplier is ever proven -- see `_ttm_monetary_basis`/`_market_cap_monetary_
    # basis` -- but correct once one is: two quantities that share one unproven native scale
    # already divide validly without it, per `monetary_basis_contract.normalize_value`).
    normalized_cap = basis_contract.normalize_value(market_cap["value"], _market_cap_basis_envelope(market_cap))
    normalized_denominator = basis_contract.normalize_value(denominator, ttm.get("ttm_monetary_basis"))
    return _method_shell(
        method_id, applicability=applicability, status="RESEARCH_USABLE",
        value=normalized_cap / normalized_denominator,
        extra={**extra, "formula": "research_usable_market_cap / compatible_ttm_sum",
               "limitations": ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_FOR_TARGET_PRICE",
                               "SHARE_BASIS=" + share_class]},
    )


def _existing_method(method_id: str, metric: Mapping[str, Any], *, entity: str, share_class: str) -> dict[str, Any]:
    applicability = _method_applicability(entity, method_id)
    extra = {
        "period_basis": metric.get("financial_period") or "EXISTING_CURRENT_VALUATION_METHOD",
        "share_basis": share_class,
        "share_identity": metric.get("share_identity"),
        "p3f_method_status": metric.get("p3f_method_status") or metric.get("status"),
        "formula": metric.get("formula"),
        "source_status": metric.get("status"),
        "financial_inputs": metric.get("financial_inputs"),
        "price_representation": metric.get("price_representation"),
        "monetary_compatibility": metric.get("monetary_compatibility"),
        "price_session": metric.get("price_session"),
        "monetary_basis": metric.get("monetary_basis"),
        **{key: metric[key] for key in ("earnings_attribution", "display_label", "headline_pe_policy") if key in metric},
    }
    source_status = metric.get("status")
    if applicability == NOT_APPLICABLE or source_status == "NOT_APPLICABLE":
        return _method_shell(method_id, applicability=NOT_APPLICABLE, status=NOT_APPLICABLE,
                             blockers=list(metric.get("blocked_reasons") or ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]), extra=extra)
    if source_status in {"RESEARCH_USABLE", "READY"} and _numeric(metric.get("value")):
        return _method_shell(method_id, applicability=APPLICABLE, status="RESEARCH_USABLE" if source_status != "READY" else "READY",
                             value=metric["value"], extra=extra)
    return _method_shell(method_id, applicability=applicability if applicability != NOT_APPLICABLE else INPUT_BLOCKED,
                         status=PE_NOT_MEANINGFUL if metric.get("p3f_method_status") == PE_NOT_MEANINGFUL else INPUT_BLOCKED,
                         blockers=list(metric.get("blocked_reasons") or ["VALUATION_INPUT_BLOCKED"]), extra=extra)


def _ev_ebitda(entity: str, existing: Mapping[str, Any] | None) -> dict[str, Any]:
    applicability = _method_applicability(entity, EV_EBITDA)
    extra = {"period_basis": "EXISTING_CURRENT_VALUATION_METHOD", "required_semantics": "COMPATIBLE_ENTERPRISE_VALUE_AND_EXACT_EBITDA"}
    if applicability == NOT_APPLICABLE:
        return _method_shell(EV_EBITDA, applicability=NOT_APPLICABLE, status=NOT_APPLICABLE,
                             blockers=["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], extra=extra)
    blockers = list((existing or {}).get("blocked_reasons") or ["EXACT_EBITDA_COMPARABILITY_NOT_RETAINED"])
    if "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED" not in blockers:
        blockers.append("EXACT_EBITDA_COMPARABILITY_NOT_RETAINED")
    if existing and existing.get("status") in {"RESEARCH_USABLE", "READY"} and _numeric(existing.get("value")):
        return _method_shell(EV_EBITDA, applicability=APPLICABLE, status=existing["status"], value=existing["value"], extra=extra)
    return _method_shell(EV_EBITDA, applicability=APPLICABLE, status=INPUT_BLOCKED, blockers=blockers, extra=extra)


def _latest_readiness_period(calculation_readiness_record: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    periods = (calculation_readiness_record or {}).get("calculation_readiness")
    if not isinstance(periods, list) or not periods:
        return None
    latest = periods[-1]
    return latest if isinstance(latest, Mapping) else None


def readiness_period_blocker(reporting_period: Any, decision_session: str | None) -> str | None:
    """Temporal fitness of a readiness denominator's reporting period for a decision session.

    A current enterprise value divided by a fundamental from years earlier is not a current
    valuation. The bound is the one the operational fundamental bridge already applies
    (``operational_fundamental_context_integration.MAX_COMPLETED_QUARTER_LAG``); a period that ends
    after the decision session is never admitted. ``None`` session keeps the legacy (ungated) call.
    """
    if not decision_session:
        return None
    lag, _, blocker = completed_quarter_lag(reporting_period, decision_session)
    if blocker == "FINANCIAL_SOURCE_PERIOD_UNRESOLVED":
        return "CALCULATION_READINESS_PERIOD_UNRESOLVED"
    if blocker:
        return "CALCULATION_READINESS_PERIOD_AFTER_DECISION_SESSION"
    if lag > MAX_COMPLETED_QUARTER_LAG:
        return "CALCULATION_READINESS_PERIOD_STALE"
    return None


def _calculation_readiness_method(
    *, capability: str, method_id: str, applicability_method_id: str, entity: str,
    calculation_readiness_record: Mapping[str, Any] | None, decision_session: str | None = None,
) -> dict[str, Any]:
    """A method sourced directly from `market_wide_calculation_readiness.py`'s per-period
    verdict -- never re-deriving the formula, only projecting its already-computed value.

    Reuses this module's own `_method_applicability` (same metric concept, same entity gate
    as the pre-existing `EV_EBITDA` method) rather than a second, independent entity-class
    call, so the two EV/EBITDA method identities can never silently disagree on WHICH entities
    the metric applies to -- only on whether a usable number exists for one that does.

    The engine's denominator is ONE reporting period (quarterly payloads, never annualised --
    multiplying a quarter would manufacture a TTM figure), so a usable value is labelled as a
    single-period ratio: comparable only within a same-period peer cohort, not to a TTM multiple.
    """
    applicability = _method_applicability(entity, applicability_method_id)
    period = _latest_readiness_period(calculation_readiness_record)
    extra = {
        "period_basis": period.get("reporting_period") if period else None,
        "source": "market_wide_calculation_readiness/v1",
        "required_semantics": "SIGN_AWARE_CROSS_STATEMENT_COHERENT_CALCULATION_READINESS",
        "denominator_period_semantics": "SINGLE_REPORTING_PERIOD_NOT_ANNUALIZED",
    }
    if applicability == NOT_APPLICABLE:
        return _method_shell(method_id, applicability=NOT_APPLICABLE, status=NOT_APPLICABLE,
                             blockers=["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], extra=extra)
    verdict = period.get(capability) if period else None
    if not isinstance(verdict, Mapping):
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["CALCULATION_READINESS_CONTEXT_UNAVAILABLE"], extra=extra)
    extra["formula"] = verdict.get("formula")
    if verdict.get("readiness") == "not_applicable":
        return _method_shell(method_id, applicability=NOT_APPLICABLE, status=NOT_APPLICABLE,
                             blockers=list(verdict.get("blocked_by") or ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]), extra=extra)
    if verdict.get("readiness") != "ready" or not _numeric(verdict.get("value")):
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=list(verdict.get("blocked_by") or ["CALCULATION_READINESS_NOT_READY"]), extra=extra)
    period_blocker = readiness_period_blocker(extra["period_basis"], decision_session)
    if period_blocker:
        return _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=[period_blocker], extra={**extra, "decision_session": decision_session})
    return _method_shell(
        method_id, applicability=applicability, status="RESEARCH_USABLE", value=verdict["value"],
        extra={**extra, "readiness_status": verdict.get("status"),
               # Own-history is explicitly not available for this method: the upstream
               # canonical_daily_financial_v2_materialization.build_calculation_readiness_context
               # pipeline retains only the LATEST reporting period per ticker (by
               # canonical_financial_bundle_section.build_section's own deliberate "latest period
               # only" contract), so no multi-period series exists here to compute a percentile
               # from. Reported explicitly rather than silently omitted.
               "own_history_status": "UNAVAILABLE_LATEST_PERIOD_ONLY_PIPELINE",
               "limitations": ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_FOR_TARGET_PRICE",
                               "PROVIDER_REPORTED_PRICE_BASIS_NOT_INDEPENDENTLY_VERIFIED",
                               "OWN_HISTORY_UNAVAILABLE_LATEST_PERIOD_ONLY_PIPELINE",
                               "SINGLE_REPORTING_PERIOD_DENOMINATOR_NOT_TTM"]},
    )


_READINESS_EQUIVALENTS = {
    PE_EXISTING: "pe",
    PB: "pb",
    MARKET_CAP: "market_capitalisation",
    EV_EBITDA: "ev_ebitda",
}


def _calculation_readiness_reconciliation(
    methods: Mapping[str, Mapping[str, Any]], readiness_record: Mapping[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """State exactly whether two existing valuation methods are comparable.

    The readiness engine and the retained-current valuation lane may use different
    reporting periods.  A numerical comparison is made only when both name the same
    period and are ready; otherwise the reason is retained rather than silently
    preferring either figure.
    """
    readiness_record = readiness_record or {}
    periods = readiness_record.get("calculation_readiness") or []
    period = periods[-1] if isinstance(periods, list) and periods else {}
    out: dict[str, dict[str, Any]] = {}
    for method_id, current in methods.items():
        readiness_metric = _READINESS_EQUIVALENTS.get(method_id)
        base = {
            "current_research_method_id": method_id,
            "readiness_method_id": readiness_metric,
            "current_research_period": current.get("period_basis"),
            "readiness_reporting_period": period.get("reporting_period") if isinstance(period, Mapping) else None,
            "current_research_value": current.get("value"),
        }
        if readiness_metric is None:
            out[method_id] = {
                **base, "comparison_status": "NOT_SEMANTICALLY_EQUIVALENT",
                "reason": "NO_EQUIVALENT_METHOD_IN_CALCULATION_READINESS_ENGINE",
            }
            continue
        engine = period.get(readiness_metric) if isinstance(period, Mapping) else None
        if not isinstance(engine, Mapping):
            out[method_id] = {
                **base, "comparison_status": "READINESS_CONTEXT_UNAVAILABLE",
                "reason": readiness_record.get("reason") or "READINESS_METHOD_NOT_RETAINED",
            }
            continue
        base.update({
            "readiness_value": engine.get("value"),
            "readiness_state": engine.get("readiness"),
            "readiness_status": engine.get("status"),
            "readiness_blockers": list(engine.get("blocked_by") or []),
        })
        if current.get("status") not in {"RESEARCH_USABLE", "READY"} or not _numeric(current.get("value")):
            out[method_id] = {**base, "comparison_status": "CURRENT_RESEARCH_METHOD_NOT_USABLE",
                              "reason": "CURRENT_RESEARCH_METHOD_BLOCKED_OR_NOT_MEANINGFUL"}
        elif engine.get("readiness") != "ready" or not _numeric(engine.get("value")):
            out[method_id] = {**base, "comparison_status": "READINESS_METHOD_NOT_READY",
                              "reason": engine.get("reason") or "READINESS_METHOD_BLOCKED"}
        elif str(current.get("period_basis")) != str(period.get("reporting_period")):
            out[method_id] = {**base, "comparison_status": "NOT_COMPARABLE_DIFFERENT_REPORTING_PERIOD",
                              "reason": "METHODS_USE_DIFFERENT_RETAINED_REPORTING_PERIODS"}
        else:
            delta = float(current["value"]) - float(engine["value"])
            tolerance = 1e-6 * max(1.0, abs(float(current["value"])), abs(float(engine["value"])))
            out[method_id] = {
                **base,
                "comparison_status": "AGREES_WITHIN_REPRESENTATION_TOLERANCE" if abs(delta) <= tolerance else "MISMATCH_EXPLICIT_REVIEW_REQUIRED",
                "reason": "SAME_PERIOD_DETERMINISTIC_REPRESENTATION_COMPARISON",
                "value_delta": delta,
                "tolerance": tolerance,
            }
    return out


def _official_equity_row(official_equity_facts: Sequence[Mapping[str, Any]] | None, ticker: str,
                         *, cutoff: str | None = None) -> Mapping[str, Any] | None:
    """Newest value-qualified official equity with explicit consolidated scope.

    Missing statement_scope is not treated as consolidated. Currency, scale, period,
    and citation must already be established by the value-level official contract.
    Facts known after the decision cutoff are excluded, and distinct values sharing the
    newest knowledge time and period fail closed instead of following input order.
    """
    from stocklookup_core.financial.official_legacy_precedence import official_is_value_qualified

    eligible = []
    for fact in official_equity_facts or ():
        if str(fact.get("ticker") or "").upper() != ticker:
            continue
        if fact.get("canonical_metric") not in {"shareholders_equity", "total_equity"}:
            continue
        if not official_is_value_qualified(fact, cutoff=cutoff):
            continue
        if fact.get("statement_scope") != "consolidated":
            continue
        if fact.get("currency") != "VND" or not fact.get("unit_scale"):
            continue
        if not (fact.get("document_sha256") or fact.get("citation_id") or fact.get("source_span") or fact.get("citation")):
            continue
        if not fact.get("reporting_period"):
            continue
        eligible.append(fact)
    if not eligible:
        return None
    rank = lambda fact: (str(fact.get("knowledge_available_at") or ""), str(fact.get("period_end") or ""))  # noqa: E731
    newest = max(rank(fact) for fact in eligible)
    tied = [fact for fact in eligible if rank(fact) == newest]
    if len({(fact.get("normalized_value", fact.get("value")), fact.get("reporting_period")) for fact in tied}) != 1:
        return None
    return min(tied, key=lambda fact: json.dumps(fact, sort_keys=True, ensure_ascii=False, default=str))


def _book_value_method(
    *, ticker: str, entity: str, share_class: str, market_cap: Mapping[str, Any],
    equity_rows: Sequence[Mapping[str, Any]] | None, decision_session: str | None,
    verdict: Mapping[str, Any] | None,
    official_equity_facts: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Current-research P/B using a pinned VCI unit verdict and one typed equity stock."""
    applicability = _method_applicability(entity, PB_CURRENT_RESEARCH)
    extra: dict[str, Any] = {"share_basis": share_class,
                             "equity_definition": "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT",
                             "period_basis": "POINT_IN_TIME_BALANCE_SHEET",
                             "source": "FINANCIAL_V2_PINNED_SEMANTIC_ROWS",
                             "monetary_basis_verdict_identity": (verdict or {}).get("artifact_identity"),
                             "market_cap_monetary_basis": _market_cap_basis_envelope(market_cap)}
    if applicability == NOT_APPLICABLE:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=NOT_APPLICABLE, status=NOT_APPLICABLE,
                             blockers=["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], extra=extra)
    if applicability == INPUT_BLOCKED:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=INPUT_BLOCKED, status=INPUT_BLOCKED,
                             blockers=["ENTITY_CLASS_UNRESOLVED"], extra=extra)
    contract = ((verdict or {}).get("semantic_basis_registry") or {}).get("contracts", {}).get("VCI:balance_sheet") or {}
    if (contract.get("verdict") != "PROVIDER_ABSOLUTE_RESEARCH_QUALIFIED"
            or contract.get("currency") != "VND" or contract.get("scale") != "units"
            or contract.get("multiplier_to_vnd") != 1):
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["MONETARY_BASIS_VERDICT_UNAVAILABLE"], extra=extra)
    if market_cap.get("status") not in {"RESEARCH_USABLE", "READY"} or not _numeric(market_cap.get("value")):
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["MARKET_CAP_RESEARCH_INPUT_UNAVAILABLE"], extra=extra)
    if share_class == SHARE_UNAVAILABLE:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["SHARE_BASIS_UNAVAILABLE"], extra=extra)
    if not decision_session:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["BOOK_EQUITY_DECISION_SESSION_UNAVAILABLE"], extra=extra)
    day = date.fromisoformat(decision_session[:10])
    quarter = (day.month - 1) // 3 + 1
    session_index = day.year * 4 + quarter
    candidates: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in equity_rows or ():
        period = str(row.get("native_period_label") or "")
        if (row.get("canonical_metric") == "shareholders_equity"
                and (row.get("source_lineage") or {}).get("provider") == "VCI"
                and row.get("period_semantic_state") == "POINT_IN_TIME_BALANCE_SHEET"
                and re.fullmatch(r"\d{4}-Q[1-4]", period)
                and row.get("period_end") and str(row["period_end"]) <= decision_session[:10]):
            candidates[period].append(row)
    if not candidates:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=["BOOK_EQUITY_UNAVAILABLE"], extra=extra)
    chosen = None
    chosen_period = None
    latest_period = max(candidates)
    for period in sorted(candidates, reverse=True):
        if readiness_period_blocker(period, decision_session):
            continue
        rows = candidates[period]
        usable = [row for row in rows if (row.get("source_status") == "provider_reported"
                  and row.get("lineage_complete") is True and not row.get("source_conflicts")
                  and _numeric(row.get("reported_value"))
                  and (row.get("source_lineage") or {}).get("source_sha256")
                  and (row.get("source_lineage") or {}).get("source_file"))]
        if len(rows) == 1 and len(usable) == 1:
            chosen, chosen_period = usable[0], period
            break
    if chosen is None:
        reason = "BOOK_EQUITY_PERIOD_STALE" if all(readiness_period_blocker(period, decision_session)
                                                     for period in candidates) else "BOOK_EQUITY_SOURCE_CONFLICT_OR_INCOMPLETE"
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=[reason], extra=extra)
    lag = session_index - (int(chosen_period[:4]) * 4 + int(chosen_period[-1]))
    equity_basis = basis_contract.build_basis(
        currency="VND", scale="units", basis_status=basis_contract.RESEARCH_CONTRACT_QUALIFIED,
        multiplier_to_vnd=1, normalized_unit="VND",
        basis_source=f"{verdict['artifact_identity']}:VCI:balance_sheet")
    extra.update({"book_period": chosen_period, "book_period_lag_quarters": lag,
                  "input_periods": [chosen_period], "statement_scope": chosen.get("statement_scope"),
                  "equity_monetary_basis": equity_basis,
                  "equity_lineage": dict(chosen.get("source_lineage") or {}),
                  "equity_source_status": chosen.get("source_status"),
                  "ttm_compatibility_class": f"VCI_TOTAL_OWNERS_EQUITY_CURRENT_RESEARCH:{chosen.get('statement_scope')}"})
    warning = ["LATEST_BALANCE_SHEET_PERIOD_UNUSABLE_EARLIER_PERIOD_USED"] if chosen_period != latest_period else []
    if chosen["reported_value"] <= 0:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status="PB_NOT_MEANINGFUL",
                             blockers=["NON_POSITIVE_BOOK_EQUITY"], extra={**extra, "warnings": warning})
    official = _official_equity_row(official_equity_facts, ticker,
                                    cutoff=f"{decision_session[:10]}T15:00:00+07:00" if decision_session else None)
    equity_value = chosen["reported_value"]
    formula = "research_usable_market_cap / VCI_total_owners_equity"
    if official is not None:
        from stocklookup_core.financial.official_legacy_precedence import EXACT_MATCH, TRUE_CONFLICT, compare_official_and_legacy
        compared = compare_official_and_legacy(
            {**dict(official), "statement_family": "balance_sheet",
             "normalized_value": official.get("normalized_value") or official.get("value"),
             "already_normalized": True},
            {"canonical_metric": "shareholders_equity", "reporting_period": chosen_period,
             "statement_family": "balance_sheet", "statement_scope": chosen.get("statement_scope"),
             "normalized_value": chosen["reported_value"], "already_normalized": True},
        )
        extra["official_legacy_precedence"] = compared["status"]
        extra["official_equity_period"] = official.get("reporting_period")
        extra["legacy_equity_visible"] = True
        extra["legacy_source_status"] = "provider_reported"
        extra["official_becomes_factual_authority"] = compared.get("official_becomes_factual_authority")
        if compared["status"] == TRUE_CONFLICT:
            return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                                 blockers=["OFFICIAL_LEGACY_TRUE_CONFLICT"], extra={**extra, "warnings": warning})
        if compared["status"] == EXACT_MATCH and compared.get("official_becomes_factual_authority"):
            official_value = official.get("normalized_value") or official.get("value")
            if _numeric(official_value) and official_value > 0:
                equity_value = official_value
                formula = "research_usable_market_cap / official_total_owners_equity"
                extra["source"] = "OFFICIAL_QUALIFIED_EQUITY"
                extra["equity_source_status"] = "qualified"
                extra["equity_lineage"] = {
                    "provider": "official_issuer_ir",
                    "document_sha256": official.get("document_sha256"),
                    "source_sha256": official.get("document_sha256"),
                    "source_file": official.get("source_locator"),
                }
    compatible, blocker = basis_contract.compatible(equity_basis, _market_cap_basis_envelope(market_cap))
    if not compatible:
        return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                             blockers=[blocker or "MONETARY_BASIS_INCOMPATIBLE"], extra=extra)
    exact_anchor = any(anchor.get("ticker") == ticker and anchor.get("canonical_metric") == "shareholders_equity"
                       and anchor.get("reporting_period") == chosen_period
                       and anchor.get("classification") == "EXACT_OR_DISPLAY_ROUNDED"
                       for anchor in ((verdict.get("source_reconciliation") or {}).get("shapes") or {}).get("('VCI', 'balance_sheet')", {}).get("anchors", []))
    limitations = ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_FOR_TARGET_PRICE",
                   "NCI_NOT_DEDUCTED", "SHARE_BASIS=" + share_class]
    if not exact_anchor and formula.endswith("VCI_total_owners_equity"):
        limitations.append("PROVIDER_EQUITY_VALUE_NOT_INDEPENDENTLY_RECONCILED")
    value = (basis_contract.normalize_value(market_cap["value"], _market_cap_basis_envelope(market_cap)) /
             basis_contract.normalize_value(equity_value, equity_basis))
    if extra.get("source") != "OFFICIAL_QUALIFIED_EQUITY":
        rights = provider_valuation.load_rights()
        grant_id, reason = provider_valuation.rights_grant(chosen, rights)
        if reason:
            return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status=INPUT_BLOCKED,
                                 blockers=[reason], extra=extra)
        grant = next(g for g in rights["grants"] if g["grant_id"] == grant_id)
        extra.update(tier=provider_valuation.TIER, provider="VCI", reporting_period=chosen_period,
                     period_end=chosen.get("period_end"), period_semantics="POINT_IN_TIME_BALANCE_SHEET",
                     calculation_basis=formula, rights_grant_ids=[grant_id],
                     rights_verification=grant["rights_verification"], attribution=grant["attribution"],
                     distribution_surface="LOCAL", labels=list(provider_valuation.LABELS),
                     source_fact_refs=[dict(chosen.get("source_lineage") or {})],
                     freshness={"completed_quarter_lag": lag, "observation_time_status": "RETAINED_LEGACY_CONTRACT"})
    else:
        extra["tier"] = "QUALIFIED_OFFICIAL"
    return _method_shell(PB_CURRENT_RESEARCH, applicability=applicability, status="RESEARCH_USABLE",
                         value=value, extra={**extra, "formula": formula,
                                             "warnings": warning, "limitations": limitations})


def _official_reported_period_methods(*, ticker: str, entity: str, share_class: str,
                                     market_cap: Mapping[str, Any], decision_session: str | None,
                                     valuation_record: Mapping[str, Any] | None,
                                     facts: Sequence[Mapping[str, Any]] | None) -> dict[str, Any]:
    """Project admitted normalized facts through P3-F, without annualization or substitution.

    A reported-duration multiple is distinct from annual/TTM P/E or P/S. An official
    denominator never upgrades the current issued-share numerator to exact authority.
    Absent facts do not manufacture methods; present-but-ineligible evidence stays visible.
    """
    from stocklookup_core.financial.official_legacy_precedence import official_is_value_qualified
    from stocklookup_core.evidence.temporal_freshness import reporting_period_basis
    from stocklookup_core.valuation import p3f_current_market_valuation as p3f

    definitions = {PE_REPORTED_PERIOD: ("net_income", "P/E"),
                   PS_REPORTED_PERIOD: ("revenue", "P/S"),
                   PB_OFFICIAL_RESEARCH: ("shareholders_equity", "P/B")}
    out = {}
    for method_id, (metric, formula_method) in definitions.items():
        matching = [r for r in facts or () if r.get("ticker") == ticker and r.get("canonical_metric") == metric]
        if not matching:
            continue
        applicability = _method_applicability(entity, method_id)
        extra = {"share_basis": share_class, "source": "RETAINED_OFFICIAL_REPORTED_PERIOD",
                 "denominator_authority": "UNAVAILABLE", "is_actionable": False,
                 "denominator_period_semantics": ("BALANCE_SHEET_INSTANT" if metric == "shareholders_equity"
                                                   else "SINGLE_REPORTING_PERIOD_NOT_ANNUALIZED"),
                 "limitations": ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_PIT",
                                 "NOT_FOR_TARGET_PRICE", "NOT_FOR_SIZING", "NOT_FOR_EXECUTION",
                                 "NO_ANNUALIZATION_OR_TTM", "SHARE_BASIS=" + share_class]}
        # These exact canonical fields are corporate identities. Bank/securities earnings
        # and equity need their distinct parent/total identities, never an alias here.
        if applicability == NOT_APPLICABLE or entity != "corporate":
            out[method_id] = _method_shell(method_id, applicability=NOT_APPLICABLE if applicability == NOT_APPLICABLE else INPUT_BLOCKED,
                status=NOT_APPLICABLE if applicability == NOT_APPLICABLE else INPUT_BLOCKED,
                blockers=["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], extra=extra)
            continue
        eligible = []
        if decision_session:
            cutoff = decision_session[:10] + "T15:00:00+07:00"
            day = date.fromisoformat(decision_session[:10])
            for row in matching:
                if not official_is_value_qualified(row, cutoff=cutoff):
                    continue
                value = row.get("normalized_value")
                if (row.get("already_normalized") is not True or row.get("unit_scale") != 1
                        or row.get("currency") != "VND" or row.get("statement_scope") != "consolidated"
                        or not _numeric(value) or not math.isfinite(value) or row.get("value") != value):
                    continue
                basis = reporting_period_basis(row)
                if (basis["period_end"] is None or basis["time_basis"] != ("INSTANT" if metric == "shareholders_equity" else "DURATION")
                        or (metric != "shareholders_equity" and basis["period_start"] is None)
                        or "MALFORMED_EXPLICIT_PERIOD_BOUNDS" in basis["reason_codes"]
                        or "NATIVE_PERIOD_FAMILY_DURATION_CONFLICT" in basis["reason_codes"]):
                    continue
                end = date.fromisoformat(basis["period_end"])
                # Age the explicit end date, not an inferred issuer fiscal-calendar label.
                lag = day.year * 4 + (day.month - 1) // 3 - (end.year * 4 + (end.month - 1) // 3)
                if end > day or lag > MAX_COMPLETED_QUARTER_LAG:
                    continue
                eligible.append((row, basis))
        if not eligible:
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=["OFFICIAL_REPORTED_PERIOD_INPUT_NOT_ADMITTED"], extra=extra)
            continue
        latest_end = max(b["period_end"] for _, b in eligible)
        latest = [(r, b) for r, b in eligible if b["period_end"] == latest_end]
        keys = {(r["normalized_value"], r["reporting_period"], b["period_start"], b["time_basis"]) for r, b in latest}
        if len(keys) != 1:
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=["OFFICIAL_REPORTED_PERIOD_CONFLICT"], extra=extra)
            continue
        row, period_basis = min(latest, key=lambda pair: json.dumps(pair[0], sort_keys=True, default=str))
        extra.update({"period_basis": row["reporting_period"], "input_periods": [row["reporting_period"]],
                      "source": "OFFICIAL_QUALIFIED_REPORTED_PERIOD", "denominator_authority": "QUALIFIED_OFFICIAL",
                      "statement_scope": row["statement_scope"], "reporting_basis": period_basis,
                      "knowledge_cutoff": cutoff, "denominator_metric": metric,
                      **({"earnings_definition": "REPORTED_TOTAL_NET_INCOME_NOT_PARENT_ATTRIBUTABLE"}
                         if metric == "net_income" else {}),
                      "denominator_value_vnd": row["normalized_value"],
                      "ttm_compatibility_class": "OFFICIAL_REPORTED:" + json.dumps(
                          [row["statement_scope"], period_basis["time_basis"], period_basis["period_start"], latest_end]),
                      "source_fact": {k: row.get(k) for k in (
                          "citation_id", "document_sha256", "source_page", "line_code", "observed_at",
                          "knowledge_available_at", "publication_date", "source_unit_scale", "already_normalized",
                          "reporting_period", "period_start", "period_end", "currency", "unit_scale", "statement_scope")}})
        if (market_cap.get("status") not in {"RESEARCH_USABLE", "READY"} or share_class == SHARE_UNAVAILABLE
                or not _numeric(market_cap.get("value")) or not math.isfinite(market_cap["value"])):
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=["MARKET_CAP_RESEARCH_INPUT_UNAVAILABLE"], extra=extra)
            continue
        financial_basis = basis_contract.build_basis(currency="VND", scale="units",
            basis_status=basis_contract.RESEARCH_CONTRACT_QUALIFIED, multiplier_to_vnd=1,
            normalized_unit="VND", basis_source=str(row.get("citation_id")))
        compatible, blocker = basis_contract.compatible(financial_basis, _market_cap_basis_envelope(market_cap))
        if not compatible:
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=[blocker or "MONETARY_BASIS_INCOMPATIBLE"], extra=extra)
            continue
        cap = basis_contract.normalize_value(market_cap["value"], _market_cap_basis_envelope(market_cap))
        # Reuse the original price and share observations and the existing sole formula
        # owner. Never synthesize a price/share pair from the market-cap number.
        from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _p3f_price, _p3f_shares
        fact = {**row, "source_lineage": extra["source_fact"]}
        price = (valuation_record or {}).get("price_input") or {}
        share = (valuation_record or {}).get("share_basis_input") or {}
        resolved_price = _p3f_price(price)
        resolved_shares = _p3f_shares(share, research=True,
            authoritative=bool(share.get("authoritative_current_market_cap_eligible")))
        if (resolved_price["status"] != "PRICE_READY" or resolved_shares["status"] != "SHARE_BASIS_READY"
                or not _numeric(resolved_price["value"]) or not math.isfinite(resolved_price["value"]) or resolved_price["value"] <= 0
                or not _numeric(resolved_shares["value"]) or not math.isfinite(resolved_shares["value"]) or resolved_shares["value"] <= 0):
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=["MARKET_CAP_RESEARCH_INPUT_UNAVAILABLE"], extra=extra)
            continue
        calculated_row = p3f._evaluate_issuer(
            {"issuer_identity": {"ticker": ticker, "entity_type": entity}, "facts": [fact]},
            price=resolved_price, shares=resolved_shares)
        calculated = calculated_row["methods"]["P/E_TOTAL_INCLUDING_NCI" if metric == "net_income" else formula_method]
        extra.update({"numerator_price_input": dict(price), "numerator_share_basis_input": dict(share)})
        if price.get("session") != decision_session[:10] or calculated_row.get("market_cap") != cap:
            out[method_id] = _method_shell(method_id, applicability=applicability, status=INPUT_BLOCKED,
                blockers=["OFFICIAL_REPORTED_PERIOD_NUMERATOR_IDENTITY_MISMATCH"], extra=extra)
            continue
        ready = calculated["status"] == "VALUATION_READY" and math.isfinite(calculated["value"])
        out[method_id] = _method_shell(method_id, applicability=applicability,
            status="RESEARCH_USABLE" if ready else INPUT_BLOCKED, value=calculated.get("value"),
            blockers=calculated["blockers"], extra={**extra, "formula": calculated.get("formula"),
                "formula_owner": p3f.CONTRACT_VERSION, "numerator_value_vnd": cap,
                "numerator_monetary_basis": _market_cap_basis_envelope(market_cap)})
    return out


def _denominator_integrity_observations(methods: Mapping[str, Mapping[str, Any]], *, entity: str,
                                       earnings_quality: Mapping[str, Any] | None,
                                       corporate_action_lifecycle: str | None,
                                       supplied: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """Provider multiples stay intact. Supplied rows may add a real arithmetic check."""
    if supplied is not None:
        return [dict(item) for item in supplied]
    rows = []
    for method_id, method in methods.items():
        if method_id == MARKET_CAP or method_id in provider_valuation.NEW_METRICS:
            continue
        rows.append({
            "method_id": method_id,
            "provider_multiple": method.get("value"),
            "entity_class": entity,
            "method_applicable": method.get("applicability") == APPLICABLE,
            "corporate_action_lifecycle": corporate_action_lifecycle,
            "earnings_quality": earnings_quality if method_id in {PE_TTM, PE_EXISTING} else None,
        })
    return rows


def evaluate_ticker_valuation(*, ticker: str, feature_record: Mapping[str, Any] | None,
                              valuation_record: Mapping[str, Any] | None,
                              financial_analysis_record: Mapping[str, Any] | None = None,
                              financial_analysis_context_identity: str | None = None,
                              calculation_readiness_record: Mapping[str, Any] | None = None,
                              entity_applicability: Mapping[str, Any] | None = None,
                              decision_session: str | None = None,
                              book_equity_rows: Sequence[Mapping[str, Any]] | None = None,
                              monetary_basis_verdict: Mapping[str, Any] | None = None,
                              official_equity_facts: Sequence[Mapping[str, Any]] | None = None,
                              official_financial_facts: Sequence[Mapping[str, Any]] | None = None,
                              earnings_quality: Mapping[str, Any] | None = None,
                              corporate_action_lifecycle: str | None = None,
                              denominator_observations: Sequence[Mapping[str, Any]] | None = None,
                              dual_reader_research_state: Mapping[str, Any] | None = None,
                              provider_financial_rows: Sequence[Mapping[str, Any]] | None = None,
                              provider_valuation_rights: Mapping[str, Any] | None = None,
                              include_pe_ttm_context: bool = False,
                              official_quality_evidence_root=None,
                              official_quality_component_admitter=None) -> dict[str, Any]:
    entity, entity_detail = _entity(feature_record, valuation_record, entity_applicability)
    share = (valuation_record or {}).get("share_basis_input") or {}
    share_class = share_basis_class(share)
    metrics = (valuation_record or {}).get("metrics") or {}
    market_cap = dict(metrics.get(MARKET_CAP) or {})
    if valuation_record and market_cap and valuation_record.get("price_input") and valuation_record.get("share_basis_input"):
        if valuation_record["price_input"].get("price_basis") == "LAST_TRADE_AS_OF":
            from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _build_metrics
            market_cap = _build_metrics(entity=entity, price=valuation_record["price_input"], share=share,
                                        financial={}, issuer=None)[MARKET_CAP]
        cap_basis = _market_cap_monetary_basis((valuation_record or {}).get("price_input") or {}, share)
        market_cap.update({"monetary_basis": cap_basis, "monetary_basis_status": cap_basis["basis_status"],
                           "monetary_basis_source": cap_basis["basis_source"],
                           "currency": cap_basis["currency"], "scale": cap_basis["native_scale"]})
    # Owner Decision 1 (2026-11-24): total TTM never substitutes for parent TTM.
    # Form-specific canonical identities come from the same owner as annual P/E.
    from stocklookup_core.valuation.p3f_current_market_valuation import parent_profit_metrics, select_pe_profit
    parent_names = parent_profit_metrics(entity)
    parent_metric = next((name for name in parent_names
        if _feature(feature_record, name + "_ttm_sum").get("status") in READY_STATUSES
        or (((financial_analysis_record or {}).get("features") or {}).get(name + "_ttm") or {}).get("fitness") == "READY"),
        parent_names[0] if parent_names else "unmapped_parent_profit")
    total_feature = (((financial_analysis_record or {}).get("features") or {}).get("net_income_ttm") or {})
    old_total = _feature(feature_record, "net_income_ttm_sum")
    standalone_ttm = entity == "corporate" and (
        (total_feature.get("fitness") == "READY" and total_feature.get("statement_scope") in {"standalone", "separate"})
        or (old_total.get("status") in READY_STATUSES and old_total.get("statement_scope") in {"standalone", "separate"}))
    if standalone_ttm:
        parent_metric = "net_income"
    old_parent = _feature(feature_record, parent_metric + "_ttm_sum")
    new_parent = _qualified_ttm(parent_metric + "_ttm", financial_analysis_record, financial_analysis_context_identity)
    if standalone_ttm:
        old_parent = old_parent if old_parent.get("statement_scope") in {"standalone", "separate"} else {}
        new_parent = new_parent if total_feature.get("statement_scope") in {"standalone", "separate"} else None
    ttm_ni = _select_ttm(old=old_parent, qualified=new_parent)
    ttm_rev = _select_ttm(old=_feature(feature_record, "revenue_ttm_sum"),
                          qualified=_qualified_ttm("revenue_ttm", financial_analysis_record, financial_analysis_context_identity))
    earnings_state = _earnings_state(ttm_ni, {})
    methods = {
        PE_TTM: _ttm_method(method_id=PE_TTM, metric=parent_metric + "_ttm_sum", ttm=ttm_ni, market_cap=market_cap,
                            share_class=share_class, entity=entity, earnings_state=earnings_state),
        PS_TTM: _ttm_method(method_id=PS_TTM, metric="revenue_ttm_sum", ttm=ttm_rev, market_cap=market_cap,
                            share_class=share_class, entity=entity, earnings_state=None),
        PE_EXISTING: _existing_method(PE_EXISTING, metrics.get("P/E") or {}, entity=entity, share_class=share_class),
        PS_EXISTING: _existing_method(PS_EXISTING, metrics.get("P/S") or {}, entity=entity, share_class=share_class),
        PB: _existing_method(PB, metrics.get("P/B") or {}, entity=entity, share_class=share_class),
        PB_CURRENT_RESEARCH: _book_value_method(
            ticker=ticker, entity=entity, share_class=share_class, market_cap=market_cap,
            equity_rows=book_equity_rows, decision_session=decision_session,
            verdict=monetary_basis_verdict, official_equity_facts=official_equity_facts),
        EV_SALES: _existing_method(EV_SALES, metrics.get("EV/Sales") or {}, entity=entity, share_class=share_class),
        EV_EBITDA: _ev_ebitda(entity, metrics.get("EV/EBITDA")),
        EV_EBITDA_CALC_READY: _calculation_readiness_method(
            capability="ev_ebitda", method_id=EV_EBITDA_CALC_READY, applicability_method_id=EV_EBITDA,
            entity=entity, calculation_readiness_record=calculation_readiness_record,
            decision_session=decision_session),
        MARKET_CAP: _existing_method(MARKET_CAP, market_cap, entity=entity, share_class=share_class),
    }
    # Attach the date to the cap operand prospectively, preserving earlier retained output.
    if decision_session and decision_session >= "2026-12-30":
        price = (valuation_record or {}).get("price_input") or {}
        observation = share.get("observation_date")
        if (methods[MARKET_CAP]["status"] in READY_STATUSES
                and isinstance(observation, str) and observation <= decision_session
                and price.get("session") == market_cap.get("price_session")
                and _numeric(price.get("value")) and _numeric(share.get("value"))
                and market_cap["value"] == price["value"] * share["value"]):
            methods[MARKET_CAP]["share_basis_date"] = observation
    methods[PE_TTM].update(earnings_attribution="STANDALONE_TOTAL_EQUALS_PARENT" if standalone_ttm else "PARENT_ATTRIBUTABLE",
        display_label="P/E (LN riêng lẻ = LN cổ đông công ty mẹ, TTM)" if standalone_ttm else "P/E (LN cổ đông công ty mẹ, TTM)",
        headline_pe_policy="OWNER_DECISION_1_20261124")
    if methods[PE_TTM]["status"] == INPUT_BLOCKED:
        methods[PE_TTM]["blocker_reason_codes"].append("PARENT_PROFIT_NOT_QUALIFIED")
    annual = methods[PE_EXISTING]
    supplementary = metrics.get("P/E_TOTAL_INCLUDING_NCI")
    # Retained pre-decision inputs remain readable, but their total earnings cannot
    # re-enter the headline through the existing-method compatibility route.
    inputs = annual.get("financial_inputs") or []
    # Existing ready inputs already passed source qualification; revalidate their
    # earnings identity/annual period with the sole denominator selector.
    parent_annual = len(inputs) == 1 and select_pe_profit({"issuer_identity": {"entity_type": entity},
        "facts": [{**r, "qualification_state": "QUALIFIED"} for r in inputs]}) is not None
    if annual.get("headline_pe_policy") != "OWNER_DECISION_1_20261124" and not parent_annual:
        if inputs and all(r.get("canonical_metric") == "net_income" for r in inputs):
            supplementary = {**dict(metrics.get("P/E") or {}), "earnings_attribution": "TOTAL_INCLUDING_NCI",
                "display_label": "P/E toàn tập đoàn (FY" + str(annual.get("period_basis")) + ")"}
        annual.update(status=INPUT_BLOCKED, value=None,
            blocker_reason_codes=sorted(set(annual.get("blocker_reason_codes") or []) | {"PARENT_PROFIT_NOT_QUALIFIED"}))
    annual["headline_pe_policy"] = "OWNER_DECISION_1_20261124"
    annual.setdefault("display_label", "P/E (LN cổ đông công ty mẹ)")
    annual.setdefault("earnings_attribution", "PARENT_ATTRIBUTABLE")
    if parent_annual:
        standalone = all(r.get("statement_scope") in {"standalone", "separate"} for r in inputs)
        annual.update(earnings_attribution="STANDALONE_TOTAL_EQUALS_PARENT" if standalone else "PARENT_ATTRIBUTABLE",
            display_label=("P/E (LN riêng lẻ = LN cổ đông công ty mẹ, FY" if standalone else
                           "P/E (LN cổ đông công ty mẹ, FY") + str(annual.get("period_basis")) + ")")
    if supplementary:
        methods["P/E_TOTAL_INCLUDING_NCI"] = _existing_method("P/E_TOTAL_INCLUDING_NCI", supplementary,
            entity=entity, share_class=share_class)
    methods.update(_official_reported_period_methods(ticker=ticker, entity=entity, share_class=share_class,
        market_cap=market_cap, decision_session=decision_session, valuation_record=valuation_record,
        facts=official_financial_facts))
    if dual_reader_research_state and dual_reader_research_state.get("state") != "CORRUPT_BLOCKED":
        _apply_dual_reader_research_gates(methods, ticker=ticker, share=share,
            valuation_record=valuation_record or {}, financial_analysis_record=financial_analysis_record or {},
            research=dual_reader_research_state, decision_session=decision_session)
    pe_ttm_evidence = None
    if decision_session and (include_pe_ttm_context or decision_session >= "2026-12-02"):
        pe_ttm_evidence = _pe_ttm_context_inputs(
            method=methods[PE_TTM], ttm=ttm_ni, ticker=ticker, entity=entity,
            feature_record=financial_analysis_record, valuation_record=valuation_record or {},
            share=share, market_cap=market_cap, share_class=share_class,
            research=dual_reader_research_state or {}, session=decision_session)
    # D3 is a valuation-local fallback after official/D2 gates, never a V2 engine input.
    # Empty or omitted input preserves older caller shapes and identities exactly.
    if provider_financial_rows:
        provider_valuation.apply(methods, ticker=ticker, entity=entity, session=decision_session,
            rows=provider_financial_rows, share=share, market_cap=market_cap,
            rights=provider_valuation_rights if provider_valuation_rights is not None else provider_valuation.load_rights(),
            semantic_basis_verdict=monetary_basis_verdict, pe_ttm_evidence=pe_ttm_evidence)
    pe_ttm_context = {}
    if pe_ttm_evidence and include_pe_ttm_context:
        from stocklookup_core.valuation import current_valuation_denominator_integrity as quality
        admitted_dual = (dual_reader_research_state or {}).get("admitted_rows_by_ticker", {}).get(ticker, ())
        official_rows = list(admitted_dual)
        if any(candidate["profit"].get("operands") for candidate in pe_ttm_evidence.values()):
            official_rows.extend(quality.admit_official_quality_rows(
                (row for row in official_financial_facts or () if row.get("ticker") == ticker),
                cutoff=f"{decision_session}T15:00:00+07:00", evidence_root=official_quality_evidence_root,
                component_is_admitted=official_quality_component_admitter))
        context = quality.build_pe_ttm_context(pe_ttm_evidence, ticker=ticker, session=decision_session,
            share=share, price=(valuation_record or {}).get("price_input") or {}, market_cap=market_cap,
            official_rows=official_rows)
        if context is not None:
            pe_ttm_context[quality.PE_TTM_CONTEXT_MEMBER] = context
    from stocklookup_core.valuation.current_valuation_denominator_integrity import bind_valuation_consistency
    if decision_session and decision_session >= "2026-12-02":
        bind_valuation_consistency(methods, candidates=pe_ttm_evidence, share=share,
            price=(valuation_record or {}).get("price_input") or {}, market_cap=market_cap, session=decision_session, ticker=ticker)
    # D3 registry methods calculated solely from financials and/or shares.
    price_independent = {"EPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EPS_TTM_WEIGHTED_AVG",
                         "BVPS", "EBITDA", "ROE", "ROA", "ROE_TTM", "ROA_TTM"}
    share_independent = {"ROE", "ROA", "ROE_TTM", "ROA_TTM", "EBITDA", "EPS_TTM_WEIGHTED_AVG"}
    specific_share_blockers = [
        str(code) for code in (share.get("blocked_reasons") or ())
        if str(code).startswith((
            "REGISTRATION_INVALIDATED_BY_SHARE_EVENT:",
            "SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP:",
        ))
    ]
    share_observe_reasons = (
        list(share.get("observe_only_reasons") or ())
        if share.get("screen_eligible") is False else []
    )
    for name, method in methods.items():
        if name not in price_independent:
            label_last_trade(method, market_cap)
        if name not in share_independent:
            if share_observe_reasons and method.get("status") in {"RESEARCH_USABLE", "READY"}:
                method["screen_eligible"] = False
                method["warnings"] = merge_warnings(method.get("warnings"), share_observe_reasons)
                method["limitations"] = list(dict.fromkeys([*(method.get("limitations") or []), *share_observe_reasons]))
                for alt in method.get("basis_alternatives") or ():
                    if isinstance(alt, dict):
                        alt["screen_eligible"] = False
                        alt["warnings"] = merge_warnings(alt.get("warnings"), share_observe_reasons)
            elif specific_share_blockers and method.get("status") in {"INPUT_BLOCKED", "BLOCKED"}:
                method["blocker_reason_codes"] = sorted(
                    set(method.get("blocker_reason_codes") or []) | set(specific_share_blockers)
                )
    readiness_reconciliation = _calculation_readiness_reconciliation(methods, calculation_readiness_record)
    from stocklookup_core.valuation.current_valuation_denominator_integrity import diagnose_methods
    denominator_integrity = diagnose_methods(_denominator_integrity_observations(
        methods, entity=entity, earnings_quality=earnings_quality,
        corporate_action_lifecycle=corporate_action_lifecycle, supplied=denominator_observations,
    ))
    usable = [item for item in methods.values() if item["status"] in {"RESEARCH_USABLE", "READY"}]
    not_meaningful = [item for item in methods.values() if item["status"] == PE_NOT_MEANINGFUL]
    # Earnings yield (section 11): the reciprocal of a usable P/E_TTM. A pure derived
    # convenience field, not a new formula or a peer/history-eligible method -- P/E_TTM
    # already carries its own peer/history context, and inverting it would only duplicate
    # that comparison on a rescaled axis.
    pe_ttm_method = methods[PE_TTM]
    earnings_yield_ttm = (
        {"status": "RESEARCH_USABLE", "value": 1.0 / pe_ttm_method["value"], "basis": "1_DIVIDED_BY_PE_TTM"}
        if pe_ttm_method["status"] == "RESEARCH_USABLE" and _numeric(pe_ttm_method.get("value")) and pe_ttm_method["value"] > 0
        else {"status": "BLOCKED", "value": None, "blocker_reason_codes": list(pe_ttm_method.get("blocker_reason_codes") or ["PE_TTM_NOT_RESEARCH_USABLE"])}
    )
    # FCF yield (section 11): explicitly not built. financial_analysis_engine_v2 only retains
    # a standalone-quarter free_cash_flow_proxy, never a TTM sum (no _ttm_sum call exists for
    # it) -- adding one would be new engine surface inside the regression-locked FA V2 core,
    # not a wiring/join task. Reported as a named, honest residual rather than fabricated.
    fcf_yield_ttm = {"status": "BLOCKED", "value": None, "blocker_reason_codes": ["FCF_TTM_NOT_RETAINED_STANDALONE_QUARTER_PROXY_ONLY"]}
    label_last_trade(earnings_yield_ttm, market_cap)
    label_last_trade(fcf_yield_ttm, market_cap)
    intrinsic_projection = {}
    if "intrinsic_scenario_valuation" in (valuation_record or {}):
        from stocklookup_core.valuation.intrinsic_valuation import consume_current_projection
        intrinsic_projection["intrinsic_scenario_valuation"] = consume_current_projection(
            valuation_record["intrinsic_scenario_valuation"], ticker=ticker, session=decision_session)
    return {
        **intrinsic_projection,
        **pe_ttm_context,
        "ticker": ticker, "entity_class": entity, "entity_applicability": entity_detail, "share_basis": share_class,
        "share_authority": share.get("authority"), "share_status": share.get("status"),
        "share_concept": share.get("share_concept"),
        **({"share_observe_only_reasons": share_observe_reasons} if share_observe_reasons else {}),
        "authoritative_current_market_cap_eligible": bool(share.get("authoritative_current_market_cap_eligible")),
        "earnings_state": earnings_state,
        "denominator_integrity": denominator_integrity,
        "earnings_quality": denominator_integrity["multiples"] and next(
            (item["earnings_quality"] for item in denominator_integrity["multiples"] if item["method_id"] in {PE_TTM, PE_EXISTING}),
            None,
        ),
        "pbt_ttm_context": _qualified_ttm("profit_before_tax_ttm", financial_analysis_record, financial_analysis_context_identity),
        "methods": methods,
        "calculation_readiness_context": dict(calculation_readiness_record or {}),
        "valuation_method_reconciliation": readiness_reconciliation,
        "usable_relative_method_count": sum(item["method_id"] in RELATIVE_METHODS + REPORTED_PERIOD_METHODS and item["status"] in {"RESEARCH_USABLE", "READY"} for item in methods.values()),
        "pe_not_meaningful": bool(not_meaningful),
        "earnings_yield_ttm": earnings_yield_ttm,
        "fcf_yield_ttm": fcf_yield_ttm,
        "implied_expectations": {
            "status": IMPLIED_EXPECTATIONS_UNAVAILABLE,
            "reason": "NO_QUALIFIED_INTRINSIC_OUTPUTS",
            "reverse_dcf_manufactured": False,
        },
        "limitations": sorted({
            "CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NOT_FOR_TARGET_PRICE", "NOT_DCF", "NOT_PIT",
            *(["SHARE_BASIS=" + share_class] if share_class != SHARE_UNAVAILABLE else ["SHARE_BASIS_UNAVAILABLE"]),
            *([PE_NOT_MEANINGFUL] if not_meaningful else []),
        }),
        "has_usable_method": bool(usable or not_meaningful),
    }


#: A statement scope the source never labelled. Two such rows are not proven to share a
#: consolidated/separate basis, so they never enter a cross-issuer peer cohort; the row's own
#: value stays usable (FINANCIAL_V2_ANALYSIS_INPUT_INTEGRITY_V1).
UNPROVEN_STATEMENT_SCOPES = frozenset({None, "", "unknown", "UNKNOWN"})
SCOPE_NOT_PEER_COMPARABLE = "STATEMENT_SCOPE_UNKNOWN_NOT_PEER_COMPARABLE"


def _pe_ttm_context_inputs(*, method, ttm, ticker, entity, feature_record, valuation_record,
                           share, market_cap, share_class, research, session):
    from stocklookup_core.valuation import current_valuation_denominator_integrity as quality

    admitted = research.get("admitted_rows_by_ticker", {}).get(ticker, ())
    features = (feature_record or {}).get("features") or {}
    result = {}
    if method["status"] == "RESEARCH_USABLE" and provider_valuation.numeric(method.get("value")):
        valuation_b = method.get("evidence_tier") == dual.EVIDENCE_TIER
        feature = (features.get(ttm.get("ttm_feature_id")) or {}
                   if ttm.get("ttm_input_source") != "OLD_TTM_FALLBACK_SELECTED" else {})
        profit = quality.ttm_profit({**ttm, "earnings_attribution": method["earnings_attribution"]}, feature,
                                    admitted_parent_rows=admitted)
        result["D4_VALUATION_B" if valuation_b else "RETAINED_TTM"] = {"method": method, "profit": profit}
    # A READY ordinary feature can suppress the overlay in the headline path.
    # Evaluate that already-admitted alternative using its original method gates.
    dual_features = research.get("features_by_ticker", {}).get(ticker, {})
    dual_profit = dual_features.get("attributable_net_income_ttm") or {}
    if "D4_VALUATION_B" not in result and dual_profit.get("fitness") == "READY" and research.get("state") == "ON":
        dual_record = {"features": dual_features}
        operand = _qualified_ttm("attributable_net_income_ttm", dual_record, None)
        alternatives = {PE_TTM: _ttm_method(method_id=PE_TTM, metric="attributable_net_income_ttm_sum",
                        ttm=operand, market_cap=market_cap, share_class=share_class, entity=entity, earnings_state=None)}
        _apply_dual_reader_research_gates(alternatives, ticker=ticker, share=share, valuation_record=valuation_record,
                                        financial_analysis_record=dual_record, research=research, decision_session=session)
        alternate = alternatives[PE_TTM]
        if alternate["status"] == "RESEARCH_USABLE" and provider_valuation.numeric(alternate.get("value")):
            profit = quality.ttm_profit(operand, dual_profit, admitted_parent_rows=admitted)
            result["D4_VALUATION_B"] = {"method": alternate, "profit": profit}
    return result


def _scope_blocks_peers(method: Mapping[str, Any]) -> bool:
    return "statement_scope" in method and method.get("statement_scope") in UNPROVEN_STATEMENT_SCOPES


def _research_peer_isolated(method: Mapping[str, Any]) -> bool:
    codes = [c.get("code") if isinstance(c, Mapping) else c for c in method.get("research_caveats") or []]
    return (method.get("tier") == provider_valuation.TIER
        or method.get("ttm_compatibility_class") == dual.RESEARCH_ONLY_COMPATIBILITY_CLASS
        or method.get("authority_effect") == "OFFLINE_RESEARCH_ONLY"
        or method.get("evidence_tier") == dual.EVIDENCE_TIER
        or "SHARE_COUNT_EQUITY_CONSISTENCY_RISK_UNREGISTERED_CONVERSION" in
            [*(method.get("limitations") or []), *codes])


def _apply_dual_reader_research_gates(methods, *, ticker, share, valuation_record,
        financial_analysis_record, research, decision_session):
    config = research.get("config")
    if not config:
        return
    cutoff = research.get("cutoff")
    affected = ticker in research.get("tickers", [])
    bound = (research.get("caveats_by_ticker") or {}).get(ticker, [])
    price = valuation_record.get("price_input") or {}
    price_session = price.get("session") or price.get("session_date") or price.get("price_session")
    price_blocked = bool(price_session and decision_session and str(price_session)[:10] > decision_session)
    for method_id, method in methods.items():
        is_ttm = method_id in {PE_TTM, PS_TTM}
        feature_id = "attributable_net_income_ttm" if method_id == PE_TTM else "revenue_ttm"
        feature = (financial_analysis_record.get("features") or {}).get(feature_id) or {}
        research_ttm = is_ttm and (method.get("ttm_compatibility_class") == dual.RESEARCH_ONLY_COMPATIBILITY_CLASS
            or (affected and (research.get("integrity_blocked") or feature.get("fitness") != "READY")))
        # A verified ordinary READY provider feature retains baseline precedence.
        if is_ttm and feature.get("fitness") == "READY" and feature.get("evidence_tier") != dual.EVIDENCE_TIER:
            research_ttm = False
        reported = method_id in REPORTED_PERIOD_METHODS
        operands = ([method.get("source_fact") or {}] if reported else [
            {"reporting_period": p.get("reporting_period"),
             "document_sha256": p.get("source_sha256") or p.get("document_sha256")}
            for p in feature.get("provider_source_provenance") or []] if is_ttm else [])
        method_caveats = dual.bind_sha_caveats(ticker=ticker, operands=operands, config=config, cutoff=cutoff)
        if research_ttm:
            method_caveats = method.get("research_caveats") or bound
        is_pb = method_id == PB_CURRENT_RESEARCH and affected
        if not (research_ttm or is_pb or method_caveats):
            continue
        if is_pb:
            method_caveats = bound
        gate = dual.evaluate_share_basis_caveat_gate(ticker=ticker, share_basis_input=share,
            bound_caveats=method_caveats, config=config, cutoff=cutoff)
        method.update(research_caveats=copy.deepcopy(method_caveats), **{key: gate[key] for key in
            ("share_basis_caveats", "share_authority", "share_observation_date", "share_observation_lag_days")})
        labels = [c["code"] for c in [*method_caveats, *gate["share_basis_caveats"]]]
        method["limitations"] = sorted(set(method.get("limitations") or []) | set(labels))
        blockers = gate["pb_blockers"] if is_pb else gate["ttm_blockers"]
        if price_blocked:
            blockers = [*blockers, "PRICE_AFTER_KNOWLEDGE_CUTOFF"]
        if research_ttm:
            method.update(authority_effect="OFFLINE_RESEARCH_ONLY", evidence_tier=dual.EVIDENCE_TIER,
                pit_backtest_eligible=False, ttm_compatibility_class=dual.RESEARCH_ONLY_COMPATIBILITY_CLASS,
                required_research_caveat_codes=sorted({c["code"] for c in method_caveats}))
            method["limitations"] = sorted(set(method["limitations"]) | set(dual.RESEARCH_LIMITATIONS))
            if research.get("integrity_blocked"):
                blockers = [*blockers, research.get("reason") or "DUAL_READER_TTM_RESEARCH_INTEGRITY_BLOCKED"]
            elif ticker in research.get("excluded_tickers", []):
                blockers = [*blockers, "APPROVAL_AFTER_KNOWLEDGE_CUTOFF"]
            elif feature.get("fitness") != "READY":
                blockers = [*blockers, *(feature.get("reason_codes") or ["DUAL_READER_TTM_OPERANDS_UNAVAILABLE"])]
        if blockers:
            method.update(status=INPUT_BLOCKED, value=None,
                blocker_reason_codes=sorted(set(method.get("blocker_reason_codes") or []) | set(blockers)))


def _peer_key(row: Mapping[str, Any], method: Mapping[str, Any]) -> tuple[Any, ...] | None:
    if method.get("screen_eligible") is False or _research_peer_isolated(method):
        return None
    if method.get("method_id") == "P/E_TOTAL_INCLUDING_NCI":
        return None
    if method.get("status") not in {"RESEARCH_USABLE", "READY"} or not _numeric(method.get("value")):
        return None
    if method.get("applicability") != APPLICABLE or _scope_blocks_peers(method):
        return None
    periods = tuple(method.get("input_periods") or [])
    latest = periods[-1] if periods else method.get("period_basis")
    key = (
        method["method_id"],
        row.get("entity_class"),
        method.get("share_basis"),
        method.get("ttm_method") or method.get("period_basis"),
        method.get("ttm_compatibility_class") or "EXISTING_METHOD",
        latest,
        method.get("earnings_attribution") if method["method_id"] in {PE_TTM, PE_EXISTING} else None,
    )
    return (*key, method["share_authority"]) if method.get("share_authority") else key


def _peer_pool(values: list[float]) -> tuple[list[float], float | None, bool]:
    """Prepare one qualified cohort; preserve legacy scans for nonfinite inputs."""
    ordered = all(math.isfinite(value) for value in values)
    pool = sorted(values) if ordered else values
    return pool, median(pool) if len(pool) >= MIN_COHORT_MEMBERS else None, ordered


def _percentile(values: list[float], value: float, *, ordered: bool = False) -> float:
    if ordered:
        left, right = bisect_left(values, value), bisect_right(values, value)
        return (left + 0.5 * (right - left)) / len(values)
    below = sum(item < value for item in values)
    equal = sum(item == value for item in values)
    return (below + 0.5 * equal) / len(values)


def attach_peer_relative(rows: Mapping[str, Mapping[str, Any]], *,
                         cohort_by_ticker: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Same-method peer comparison only; incompatible bases are excluded from the cohort."""
    def comparison_key(ticker, row, method):
        key = _peer_key(row, method)
        if key is not None and cohort_by_ticker is not None:
            cohort = cohort_by_ticker.get(ticker)
            if not cohort:
                return None
            key = (*key, cohort)
        return key

    cohorts: dict[tuple[Any, ...], list[tuple[str, float]]] = defaultdict(list)
    for ticker, row in rows.items():
        for method in (row.get("methods") or {}).values():
            key = comparison_key(ticker, row, method)
            if key is None:
                continue
            cohorts[key].append((ticker, float(method["value"])))
    pools = {key: _peer_pool([v for _, v in members]) for key, members in cohorts.items()}
    for ticker, row in rows.items():
        relatives: dict[str, Any] = {}
        for method_id, method in (row.get("methods") or {}).items():
            key = comparison_key(ticker, row, method)
            if key is None:
                relatives[method_id] = {
                    "status": "NOT_COMPARABLE",
                    "reason": ("OFFLINE_RESEARCH_ONLY_PEER_ISOLATED" if _research_peer_isolated(method)
                               else method.get("status") if method.get("status") != "RESEARCH_USABLE"
                               else SCOPE_NOT_PEER_COMPARABLE if _scope_blocks_peers(method)
                               else "INCOMPATIBLE_OR_UNAVAILABLE_BASIS"),
                    "peer_count": 0, "peer_median": None, "percentile": None,
                    "premium_or_discount_to_peer_median": None,
                    "methodology": "same_method_same_basis_peer_cohort/v1",
                    "minimum_peer_count": MIN_COHORT_MEMBERS,
                }
                continue
            values, mid, ordered = pools[key]
            if len(values) < MIN_COHORT_MEMBERS:
                relatives[method_id] = {
                    "status": "INSUFFICIENT_PEER_COUNT", "reason": "BELOW_MIN_COHORT_MEMBERS",
                    "peer_count": len(values), "peer_median": None, "percentile": None,
                    "premium_or_discount_to_peer_median": None,
                    "methodology": "same_method_same_basis_peer_cohort/v1",
                    "minimum_peer_count": MIN_COHORT_MEMBERS,
                    "percentile_formula": "(below + 0.5 * equal) / n",
                }
                continue
            percentile = _percentile(values, float(method["value"]), ordered=ordered)
            relatives[method_id] = {
                "status": "READY_RESEARCH_ONLY",
                "peer_count": len(values),
                "peer_median": mid,
                "percentile": percentile,
                "premium_or_discount_to_peer_median": (float(method["value"]) / mid - 1) if mid else None,
                "methodology": "same_method_same_basis_peer_cohort/v1",
                "basis": {
                    "method_id": method_id, "entity_class": row.get("entity_class"),
                    "share_basis": method.get("share_basis"), "period_basis": method.get("period_basis"),
                    "compatibility_class": method.get("ttm_compatibility_class"),
                    "ttm_method": method.get("ttm_method"),
                    # The industry/sector cohort when one keyed this comparison; absent means the
                    # cohort is the same-method entity-class pool, not industry peers.
                    **({"cohort": cohort_by_ticker.get(ticker)} if cohort_by_ticker is not None else {}),
                },
                "minimum_peer_count": MIN_COHORT_MEMBERS,
                "percentile_formula": "(below + 0.5 * equal) / n",
            }
        # Market cap (and EV, if ever added here) is size context, never a relative-value input --
        # same invariant current_valuation_research_proxy.py enforces via its own RELATIVE_MULTIPLES
        # allowlist. Without this filter a ticker with zero usable P/E, P/S, P/B, or EV multiples can
        # still be labelled ATTRACTIVE_RELATIVE_RESEARCH purely from a cheap-looking market-cap
        # percentile against its peer cohort -- confirmed live on the 2026-08-28 opportunity_context
        # artifact (440/1699 tickers, 25.9%, had usable_relative_method_count == 0 yet a market-cap-
        # driven ATTRACTIVE_RELATIVE_RESEARCH label).
        attractive = [item for method_id, item in relatives.items() if method_id in RELATIVE_METHODS and item.get("status") == "READY_RESEARCH_ONLY" and _numeric(item.get("percentile")) and item["percentile"] <= 0.25]
        expensive = [item for method_id, item in relatives.items() if method_id in RELATIVE_METHODS and item.get("status") == "READY_RESEARCH_ONLY" and _numeric(item.get("percentile")) and item["percentile"] >= 0.75]
        in_line = [item for method_id, item in relatives.items() if method_id in RELATIVE_METHODS and item.get("status") == "READY_RESEARCH_ONLY"]
        if attractive:
            relative_state = "ATTRACTIVE_RELATIVE_RESEARCH"
        elif expensive and not attractive:
            relative_state = "EXPENSIVE_RELATIVE_RESEARCH"
        elif in_line:
            relative_state = "IN_LINE_RELATIVE_RESEARCH"
        elif row.get("usable_relative_method_count"):
            relative_state = "ABSOLUTE_RESEARCH_ONLY"
        elif row.get("pe_not_meaningful"):
            relative_state = PE_NOT_MEANINGFUL
        else:
            relative_state = "UNAVAILABLE"
        row["peer_relative"] = relatives
        row["relative_research_state"] = relative_state
    return dict(rows)


def _fundamental_peer_key(row: Mapping[str, Any], feature: Mapping[str, Any], feature_id: str) -> tuple[Any, ...] | None:
    if feature.get("status") not in READY_STATUSES or not _numeric(feature.get("value")):
        return None
    if feature.get("compatibility_class") in {None, "BLOCKED_INCOMPATIBLE"}:
        return None
    periods = tuple(feature.get("input_periods") or [])
    latest = periods[-1] if periods else None
    if not latest:
        return None
    return (feature_id, row.get("entity_class"), feature.get("method"), feature.get("compatibility_class"), latest)


FUNDAMENTAL_PEER_FEATURES = (
    "net_margin", "revenue_same_period_yoy", "net_income_same_period_yoy", "equity_to_assets",
)


def attach_fundamental_peers(feature_records: Mapping[str, Mapping[str, Any]],
                             valuation_rows: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Same-method fundamental relative context; ROE/ROA stay excluded unless method identity matches."""
    cohorts: dict[tuple[Any, ...], list[tuple[str, float]]] = defaultdict(list)
    for ticker, record in feature_records.items():
        entity = _entity(record, (valuation_rows.get(ticker) if valuation_rows else None))[0]
        envelope = {"entity_class": entity}
        for feature_id in FUNDAMENTAL_PEER_FEATURES:
            feature = _feature(record, feature_id)
            key = _fundamental_peer_key(envelope, feature, feature_id)
            if key is not None:
                cohorts[key].append((ticker, float(feature["value"])))
    pools = {key: _peer_pool([v for _, v in members]) for key, members in cohorts.items()}
    out: dict[str, dict[str, Any]] = {}
    for ticker, record in feature_records.items():
        entity = _entity(record, (valuation_rows.get(ticker) if valuation_rows else None))[0]
        envelope = {"entity_class": entity}
        relatives: dict[str, Any] = {}
        for feature_id in FUNDAMENTAL_PEER_FEATURES:
            feature = _feature(record, feature_id)
            key = _fundamental_peer_key(envelope, feature, feature_id)
            if key is None:
                relatives[feature_id] = {
                    "status": "NOT_COMPARABLE",
                    "reason": list(feature.get("blocker_reason_codes") or ["FEATURE_NOT_COMPARABLE"]),
                    "peer_count": 0, "method": feature.get("method"),
                    "compatibility_class": feature.get("compatibility_class"),
                }
                continue
            values, mid, ordered = pools[key]
            if len(values) < MIN_COHORT_MEMBERS:
                relatives[feature_id] = {
                    "status": "INSUFFICIENT_PEER_COUNT", "peer_count": len(values),
                    "minimum_peer_count": MIN_COHORT_MEMBERS, "method": feature.get("method"),
                    "compatibility_class": feature.get("compatibility_class"),
                }
                continue
            relatives[feature_id] = {
                "status": "READY_RESEARCH_ONLY", "peer_count": len(values),
                "peer_median": mid,
                "percentile": _percentile(values, float(feature["value"]), ordered=ordered),
                "subject_value": feature["value"],
                "method": feature.get("method"),
                "compatibility_class": feature.get("compatibility_class"),
                "input_periods": list(feature.get("input_periods") or []),
                "percentile_formula": "(below + 0.5 * equal) / n",
                "minimum_peer_count": MIN_COHORT_MEMBERS,
            }
        out[ticker] = relatives
    return out


#: financial_analysis_engine_v2 features this milestone exposes sector/industry peer
#: context for. Deliberately the same already-READY-capable ratios `history_context`
#: targets in that module -- not every feature the engine computes, to keep both
#: additions bounded to metrics that are genuinely usable across a wide cohort.
ENGINE_PEER_FEATURES = (
    "gross_margin", "net_margin", "equity_to_assets", "current_ratio",
    "same_provider_roe_avg_equity", "same_provider_roa_avg_assets",
    "pbt_margin", "cash_to_assets", "debt_to_equity", "debt_to_assets",
)
SECTOR_COHORT_LEVEL = "SECTOR_INDUSTRY_DESCRIPTIVE"
ENTITY_CLASS_COHORT_LEVEL = "ENTITY_CLASS_FALLBACK"


def _engine_cohort(ticker: str, record: Mapping[str, Any], industry_by_ticker: Mapping[str, str] | None) -> tuple[str, str]:
    """(cohort_id, cohort_level): a retained descriptive sector/industry label when one is
    available for this ticker, else the coarser entity-class grouping `attach_peer_relative`
    already uses for valuation. Never a fabricated, inferred, or manually assigned sector --
    absence of a retained label degrades only to the entity-class cohort, never to a guess.
    """
    industry = (industry_by_ticker or {}).get(ticker)
    if isinstance(industry, str) and industry.strip():
        return f"SECTOR:{industry.strip().casefold()}", SECTOR_COHORT_LEVEL
    issuer_type = record.get("issuer_type") or record.get("entity_class") or "unknown"
    return f"ENTITY_CLASS:{issuer_type}", ENTITY_CLASS_COHORT_LEVEL


def _engine_feature(record: Mapping[str, Any] | None, feature_id: str) -> Mapping[str, Any]:
    features = (record or {}).get("features") or {}
    item = features.get(feature_id)
    return item if isinstance(item, Mapping) else {}


def _engine_peer_basis(feature: Mapping[str, Any], issuer_type: str) -> dict[str, Any]:
    providers = sorted({str(p.get("provider")) for p in feature.get("provider_source_provenance") or []})
    return {"issuer_type": issuer_type, "providers": providers, "method": feature.get("method"),
            "scope": list(feature.get("scope") or []), "currency": feature.get("currency"),
            "scale": feature.get("scale"), "period_semantics": list(feature.get("period_semantics") or []),
            "period_identity": list(feature.get("period_identity") or []), "fitness": feature.get("fitness"),
            "source_tier": feature.get("source_tier"), "warnings": list(feature.get("warnings") or [])}


def _engine_peer_key(cohort_id: str, feature: Mapping[str, Any], feature_id: str,
                     issuer_type: str = "corporate") -> tuple[Any, ...] | None:
    if feature.get("fitness") != "READY" or not _numeric(feature.get("value")):
        return None
    import math
    if not math.isfinite(feature["value"]) or not feature.get("method"):
        return None
    periods = tuple(feature.get("period_identity") or [])
    latest = periods[-1] if periods else None
    if not latest or not feature.get("scope") or any(scope in UNPROVEN_STATEMENT_SCOPES for scope in feature["scope"]):
        return None
    basis = _engine_peer_basis(feature, issuer_type)
    if (issuer_type != "corporate" or len(basis["providers"]) != 1
            or not basis_contract.known(basis["providers"][0])
            or not basis["period_semantics"]
            or any(s not in {"STANDALONE_QUARTER", "POINT_IN_TIME_BALANCE_SHEET"}
                   for s in basis["period_semantics"])):
        return None
    return (feature_id, cohort_id, feature.get("method"), tuple(feature.get("scope") or []),
            feature.get("currency"), feature.get("scale"), latest, issuer_type,
            tuple(basis["providers"]), tuple(basis["period_semantics"]))


def attach_engine_fundamental_peers(engine_records: Mapping[str, Mapping[str, Any]],
                                    *, industry_by_ticker: Mapping[str, str] | None = None) -> dict[str, dict[str, Any]]:
    """Sector/industry (falling back to entity-class) peer median/tie-aware percentile/rank
    for a curated set of already-READY `financial_analysis_engine_v2` features.

    Deliberately additive and separate from `attach_fundamental_peers` above, which reads
    the older market-wide fundamental feature store's differently-shaped and differently-
    named features. Compares only rows sharing an identical feature method, cohort, scope,
    currency, scale and latest retained period -- the same same-representation discipline
    the engine itself enforces before computing any one ticker's own value. Missing peers
    (or a subject feature that is not READY) degrade only that one metric's comparison,
    never the ticker's other metrics.
    """
    cohorts: dict[tuple[Any, ...], list[float]] = defaultdict(list)
    cohort_of: dict[str, tuple[str, str]] = {}
    for ticker, record in engine_records.items():
        cohort_id, cohort_level = _engine_cohort(ticker, record or {}, industry_by_ticker)
        cohort_of[ticker] = (cohort_id, cohort_level)
        for feature_id in ENGINE_PEER_FEATURES:
            key = _engine_peer_key(cohort_id, _engine_feature(record, feature_id), feature_id, record.get("issuer_type"))
            if key is not None:
                cohorts[key].append(float(_engine_feature(record, feature_id)["value"]))
    pools = {key: _peer_pool(members) for key, members in cohorts.items()}
    out: dict[str, dict[str, Any]] = {}
    for ticker, record in engine_records.items():
        cohort_id, cohort_level = cohort_of[ticker]
        relatives: dict[str, Any] = {}
        for feature_id in ENGINE_PEER_FEATURES:
            feature = _engine_feature(record, feature_id)
            key = _engine_peer_key(cohort_id, feature, feature_id, record.get("issuer_type"))
            if key is None:
                scope_unproven = (feature.get("fitness") == "READY" and _numeric(feature.get("value"))
                                  and any(scope in UNPROVEN_STATEMENT_SCOPES for scope in (feature.get("scope") or [None])))
                relatives[feature_id] = {
                    "status": "NOT_COMPARABLE",
                    "reason": [SCOPE_NOT_PEER_COMPARABLE] if scope_unproven else list(feature.get("reason_codes") or ["FEATURE_NOT_COMPARABLE"]),
                    "peer_count": 0, "cohort_id": cohort_id, "cohort_level": cohort_level,
                    "method": feature.get("method"), "minimum_peer_count": MIN_COHORT_MEMBERS,
                }
                continue
            values, mid, ordered = pools[key]
            if len(values) < MIN_COHORT_MEMBERS:
                relatives[feature_id] = {
                    "status": "INSUFFICIENT_PEER_COUNT", "peer_count": len(values),
                    "minimum_peer_count": MIN_COHORT_MEMBERS, "cohort_id": cohort_id, "cohort_level": cohort_level,
                    "method": feature.get("method"),
                }
                continue
            subject = float(feature["value"])
            relatives[feature_id] = {
                "status": "READY_RESEARCH_ONLY", "peer_count": len(values),
                "peer_median": mid, "percentile": _percentile(values, subject, ordered=ordered),
                "subject_value": subject, "cohort_id": cohort_id, "cohort_level": cohort_level,
                "method": feature.get("method"), "as_of_period": (feature.get("period_identity") or [None])[-1],
                "percentile_formula": "(below + 0.5 * equal) / n", "minimum_peer_count": MIN_COHORT_MEMBERS,
            }
        for feature_id, relative in relatives.items():
            relative["comparability_basis"] = _engine_peer_basis(_engine_feature(record, feature_id), record.get("issuer_type"))
        out[ticker] = relatives
    return out


def method_availability_state(method: Mapping[str, Any], peer_detail: Mapping[str, Any] | None) -> str:
    """Diagnostic availability for one valuation method -- orthogonal to `status`/`applicability`.

    A usable multiple with a numeric value is AVAILABLE_QUALIFIED only when its own
    peer-relative comparison is itself qualified (enough same-basis peers, see
    `attach_peer_relative`); otherwise it is AVAILABLE_REFERENCE_ONLY -- the multiple is
    real and displayable research context, it just does not support a relative-valuation
    label (ATTRACTIVE/EXPENSIVE_RELATIVE_RESEARCH). PE_NOT_MEANINGFUL retains a genuine
    observed `earnings_state` even though the ratio's own value is deliberately None --
    also AVAILABLE_REFERENCE_ONLY, never NOT_AVAILABLE (the state itself is real evidence).
    Everything else (INPUT_BLOCKED, NOT_APPLICABLE) has no genuine retained value to show.
    """
    if method.get("status") in {"RESEARCH_USABLE", "READY"} and _numeric(method.get("value")):
        if isinstance(peer_detail, Mapping) and peer_detail.get("status") == "READY_RESEARCH_ONLY":
            return AVAILABLE_QUALIFIED
        return AVAILABLE_REFERENCE_ONLY
    if method.get("status") == PE_NOT_MEANINGFUL:
        return AVAILABLE_REFERENCE_ONLY
    return NOT_AVAILABLE


def _valuation_display_summary(methods_view: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Display-oriented rollup: never a target/fair value, never "N absolute valuation models".

    Only counts the true relative-valuation method identities (`RELATIVE_METHODS`) -- market
    cap is size context, not a valuation method, and is deliberately excluded here exactly as
    `attach_peer_relative` excludes it from ATTRACTIVE/EXPENSIVE_RELATIVE_RESEARCH labelling.
    """
    relevant = {method_id: method for method_id, method in methods_view.items() if method_id in RELATIVE_METHODS + REPORTED_PERIOD_METHODS}
    qualified = {mid: m for mid, m in relevant.items() if m.get("availability_state") == AVAILABLE_QUALIFIED}
    reference_only = {mid: m for mid, m in relevant.items() if m.get("availability_state") == AVAILABLE_REFERENCE_ONLY}
    missing = {mid: m for mid, m in relevant.items() if m.get("availability_state") == NOT_AVAILABLE}
    available_count = len(qualified) + len(reference_only)
    if qualified:
        display_state = "PEER_RELATIVE_QUALIFIED"
    elif available_count:
        display_state = "RESEARCH_METHODS_AVAILABLE_NOT_PEER_QUALIFIED"
    else:
        display_state = "NO_VALUATION_METHOD_AVAILABLE"
    return {
        "valuation_display_state": display_state,
        "available_method_count": available_count,
        "qualified_relative_method_count": len(qualified),
        "reference_only_method_count": len(reference_only),
        "missing_method_count": len(missing),
        "summary_reason_codes": sorted({
            code for m in missing.values() for code in (m.get("blocker_reason_codes") or [])
        }),
        "display_note": (
            f"{available_count} valuation method(s) available for research. "
            + ("Peer-relative valuation qualified." if qualified else "Peer-relative valuation not yet qualified.")
        ) if available_count else "No valuation method available for research.",
        "not_intrinsic_fair_value": True,
        "not_dcf_or_target_price": True,
    }


def valuation_axis(*, ticker: str, decision_session: str, valuation_artifact: Mapping[str, Any] | None,
                   feature_store: Mapping[str, Any] | None, row: Mapping[str, Any],
                   freshness: Mapping[str, Any]) -> dict[str, Any]:
    import copy
    usable = axis_is_research_usable(freshness) and (
        row.get("has_usable_method") or row.get("relative_research_state") not in {None, "UNAVAILABLE"}
    )
    last_trade_only = (row.get("methods") or {}).get(MARKET_CAP, {}).get("price_basis") == "LAST_TRADE_AS_OF"
    share_observe_only = bool(row.get("share_observe_only_reasons"))
    if last_trade_only or share_observe_only:
        usable = False
    readiness = "UNAVAILABLE"
    if not axis_is_research_usable(freshness):
        readiness = freshness.get("freshness_status") or UNAVAILABLE
    elif last_trade_only or share_observe_only:
        readiness = "OBSERVE_ONLY"
    elif row.get("usable_relative_method_count") or row.get("methods", {}).get(MARKET_CAP, {}).get("status") in {"RESEARCH_USABLE", "READY"}:
        readiness = "READY_RESEARCH_PROXY"
    elif row.get("pe_not_meaningful"):
        readiness = PE_NOT_MEANINGFUL
    methods_view = {
        method_id: {
            "applicability": method["applicability"], "status": method["status"], "value": method.get("value"),
            "share_basis": method.get("share_basis"), "period_basis": method.get("period_basis"),
            "blocker_reason_codes": method.get("blocker_reason_codes"),
            "ttm_input_source": method.get("ttm_input_source"), "ttm_source_context_identity": method.get("ttm_source_context_identity"),
            "ttm_feature_id": method.get("ttm_feature_id"), "ttm_method": method.get("ttm_method"),
            "ttm_periods": method.get("ttm_periods"),
            "ttm_provider": method.get("ttm_provider"), "ttm_currency": method.get("ttm_currency"),
            "ttm_scale": method.get("ttm_scale"), "ttm_fitness": method.get("ttm_fitness"),
            "ttm_source_conflict": method.get("ttm_source_conflict"),
            "ttm_monetary_basis": method.get("ttm_monetary_basis"),
            "market_cap_monetary_basis": method.get("market_cap_monetary_basis"),
            "equity_monetary_basis": method.get("equity_monetary_basis"),
            "book_period": method.get("book_period"),
            "book_period_lag_quarters": method.get("book_period_lag_quarters"),
            "equity_definition": method.get("equity_definition"),
            "statement_scope": method.get("statement_scope"),
            "limitations": method.get("limitations"),
            **{key: copy.deepcopy(method[key]) for key in provider_valuation.METHOD_FIELDS if key in method},
            **({key: copy.deepcopy(method[key]) for key in LAST_TRADE_FIELDS if key in method}
               if method.get("price_basis") == "LAST_TRADE_AS_OF" else {}),
            **{key: copy.deepcopy(method[key]) for key in ("warnings", "screen_eligible") if key in method},
            **({key: method[key] for key in ("monetary_basis",) if key in method and method[key] is not None}),
            **({key: copy.deepcopy(method[key]) for key in dual.RESEARCH_METHOD_FIELDS if key in method}
               if "research_caveats" in method or _research_peer_isolated(method) else {}),
            "peer_relative": (row.get("peer_relative") or {}).get(method_id),
            "availability_state": method_availability_state(method, (row.get("peer_relative") or {}).get(method_id)),
            **({key: method[key] for key in (
                "reporting_basis", "source_fact", "denominator_period_semantics", "denominator_authority",
                "denominator_metric", "denominator_value_vnd", "numerator_value_vnd", "numerator_monetary_basis",
                "numerator_price_input", "numerator_share_basis_input", "formula", "formula_owner",
                "knowledge_cutoff", "earnings_definition") if key in method}
               if method_id in REPORTED_PERIOD_METHODS else {}),
        }
        for method_id, method in (row.get("methods") or {}).items()
    }
    return {
        **({"intrinsic_scenario_valuation": copy.deepcopy(row["intrinsic_scenario_valuation"])} if "intrinsic_scenario_valuation" in row else {}),
        **({"research_method_families": copy.deepcopy(row["research_method_families"])}
           if "research_method_families" in row else {}),
        **({"bank_kpi_research_context": copy.deepcopy(row["bank_kpi_research_context"])}
           if "bank_kpi_research_context" in row else {}),
        "valuation_summary": _valuation_display_summary(methods_view),
        "readiness": readiness,
        "freshness": dict(freshness),
        "entity_class": row.get("entity_class"),
        "share_basis": row.get("share_basis"),
        **({"share_observe_only_reasons": copy.deepcopy(row["share_observe_only_reasons"])}
           if row.get("share_observe_only_reasons") else {}),
        "earnings_state": row.get("earnings_state"),
        "pbt_ttm_context": row.get("pbt_ttm_context"),
        "applicable_methods": methods_view,
        "absolute_research_context": {
            "usable_relative_method_count": row.get("usable_relative_method_count"),
            "market_cap_status": (row.get("methods") or {}).get(MARKET_CAP, {}).get("status"),
            "implied_expectations": row.get("implied_expectations"),
        },
        "peer_relative_context": {
            "relative_research_state": row.get("relative_research_state"),
            "methods": row.get("peer_relative") or {},
        },
        "valuation_limitations": row.get("limitations") or [],
        "research_usable": bool(usable),
    }


def source_session_for_valuation(valuation_artifact: Mapping[str, Any] | None) -> str | None:
    if not isinstance(valuation_artifact, Mapping):
        return None
    return valuation_artifact.get("valuation_session") or valuation_artifact.get("session")


DIVERGENCE_CONTRACT = "valuation_balance_sheet_divergence_research/v1"
DIVERGENCE_MEMBER = "valuation_balance_sheet_divergence_context"
DIVERGENCE_FEATURES = (
    "cash_to_assets", "debt_to_equity", "debt_to_assets", "pbt_margin", "net_margin",
    "gross_margin", "same_provider_roe_avg_equity", "same_provider_roa_avg_assets",
    "same_provider_roe_eop_proxy", "same_provider_roa_eop_proxy",
    "debt_to_equity_direction", "equity_to_assets_direction",
)


def _research_identity(payload, contract):
    from stocklookup_core.evidence.bounded_json import record_mapping_digest
    body = {k:v for k,v in payload.items() if k not in {"artifact_identity", "artifact_sha256", "requested_at"}}
    digest = record_mapping_digest(body)
    return {"artifact_identity": f"{contract}:{digest}", "artifact_sha256": digest}


def _divergence_pb_blockers(row, method, session):
    reasons = []
    if method.get("screen_eligible") is False:
        if method.get("price_basis") == "LAST_TRADE_AS_OF":
            reasons.append("PRICE_LAST_TRADE_NOT_SESSION")
        else:
            reasons.extend(method.get("warnings") or ["SHARE_BASIS_OBSERVE_ONLY"])
    if row.get("entity_class") != "corporate":
        reasons.append("CORPORATE_DIVERGENCE_NOT_APPLICABLE")
    if (method.get("status") not in {"RESEARCH_USABLE", "READY"}
            or not _numeric(method.get("value")) or not math.isfinite(method.get("value", float("nan")))
            or method.get("value", 0) <= 0):
        reasons.append("USABLE_POSITIVE_RESEARCH_PB_ABSENT")
    scope = method.get("statement_scope")
    if scope in UNPROVEN_STATEMENT_SCOPES or not scope:
        reasons.append("PB_STATEMENT_SCOPE_UNKNOWN")
    if _metric_freshness([method.get("book_period")], decision_session=session)["freshness_status"] != "CURRENT":
        reasons.append("PB_BOOK_PERIOD_NOT_CURRENT_OR_RESOLVED")
    if method.get("input_periods") != [method.get("book_period")]:
        reasons.append("PB_BOOK_PERIOD_IDENTITIES_CONFLICT")
    if method.get("share_basis") not in {EXACT_OR_QUALIFIED, CURRENT_SHARE_RESEARCH_PROXY, PROVIDER_VALUATION_PROXY}:
        reasons.append("PB_SHARE_BASIS_UNAVAILABLE")
    if (not basis_contract.known(method.get("equity_definition")) or method.get("period_basis") != "POINT_IN_TIME_BALANCE_SHEET"):
        reasons.append("PB_EQUITY_DEFINITION_OR_PERIOD_BASIS_UNPROVEN")
    basis, price_basis = method.get("equity_monetary_basis") or {}, method.get("market_cap_monetary_basis") or {}
    if not basis_contract.compatible(basis, price_basis)[0]:
        reasons.append("PB_MONETARY_BASES_INCOMPATIBLE")
    lineage = method.get("equity_lineage") or {}
    if not all(basis_contract.known(lineage.get(k)) for k in ("provider", "source_sha256", "source_file")):
        reasons.append("PB_EQUITY_PROVENANCE_INCOMPLETE")
    return reasons


def _divergence_metric(fid, compact, financial_peer, pb, pb_cohort):
    """Qualify independent ratio observations; never merge monetary operands."""
    feature = (compact.get("feature_fitness") or {}).get(fid) or {}
    source = feature.get("source_feature_context") or {}
    peer = (financial_peer.get("metrics") or {}).get(fid) or {}
    reasons = []
    specialist = compact.get("issuer_type") in {"bank", "securities", "insurance", "finance_company"}
    if compact.get("issuer_type") != "corporate":
        reasons.append("CORPORATE_MEASURE_NOT_APPLICABLE_TO_ISSUER")
    value = source.get("value")
    if feature.get("fitness") != "READY" or not _numeric(value) or not math.isfinite(value):
        reasons.extend(feature.get("reason_codes") or ["QUALIFIED_SAME_PROVIDER_MEASURE_ABSENT"])
    periods, scope = source.get("period_identity") or [], source.get("scope") or []
    if not periods or periods[-1] != pb.get("book_period"):
        reasons.append("FINANCIAL_PERIOD_DIFFERS_FROM_PB_BOOK_PERIOD")
    if scope != [pb.get("statement_scope")] or not scope or scope[0] in UNPROVEN_STATEMENT_SCOPES:
        reasons.append("FINANCIAL_SCOPE_DIFFERS_FROM_PB_OR_UNKNOWN")
    if source.get("currency") and source["currency"] != (pb.get("equity_monetary_basis") or {}).get("currency"):
        reasons.append("KNOWN_REPORTING_CURRENCY_DIFFERS")
    semantics = set(source.get("period_semantics") or [])
    return_method = fid.startswith("same_provider_ro")
    expected_semantics = ({"STANDALONE_QUARTER", "POINT_IN_TIME_BALANCE_SHEET"} if return_method else
        {"STANDALONE_QUARTER"} if fid in {"pbt_margin", "net_margin", "gross_margin"} else {"POINT_IN_TIME_BALANCE_SHEET"})
    if semantics != expected_semantics or not source.get("method") or source.get("feature_id") != fid:
        reasons.append("FINANCIAL_METHOD_OR_PERIOD_SEMANTICS_UNPROVEN")
    if fid.endswith("direction"):
        period = pb.get("book_period") or ""
        prior = f"{int(period[:4])-1}{period[4:]}" if re.fullmatch(r"\d{4}-Q[1-4]", period) else None
        if feature.get("growth_basis") != "POINT_IN_TIME_YOY" or periods != [prior, prior, period, period]:
            reasons.append("FINANCIAL_YOY_DIRECTION_BOUNDARIES_UNPROVEN")
    refs = source.get("source_fact_refs") or []
    if not refs or any(not all(r.get(k) for k in ("provider", "source_sha256", "fact_id")) for r in refs):
        reasons.append("FINANCIAL_SOURCE_FACT_PROVENANCE_INCOMPLETE")
    if fid in {"cash_to_assets", "debt_to_equity", "debt_to_assets", "debt_to_equity_direction", "equity_to_assets_direction"}:
        equity = pb.get("equity_lineage") or {}
        # Direction owners order prior operands first, subject operands last.
        if not refs or any((r.get("provider"), r.get("source_sha256")) !=
                           (equity.get("provider"), equity.get("source_sha256")) for r in refs[-2:]):
            reasons.append("BALANCE_SHEET_SOURCE_NOT_BOUND_TO_PB_EQUITY")
    peer_ready = (not reasons and peer.get("status") == "READY_RESEARCH_ONLY"
                  and peer.get("cohort_id") == pb_cohort
                  and peer.get("subject_value") == value
                  and peer.get("method") == source.get("method")
                  and (peer.get("freshness") or {}).get("freshness_status") == "CURRENT")
    return {"status": "NOT_APPLICABLE" if specialist else "UNKNOWN" if reasons else "AVAILABLE", "value": value if not reasons else None,
        "method": source.get("method"), "reason_codes": sorted(set(reasons)),
        "source_fitness": feature.get("fitness"), "source_feature_context": copy.deepcopy(source),
        "peer_context": copy.deepcopy(peer), "peer_comparison_usable": bool(peer_ready),
        "own_history_context": copy.deepcopy(peer.get("own_history_context") or
            (compact.get("history_context") or {}).get(fid)),
        "comparison_basis": "INDEPENDENT_SAME_PERIOD_SAME_SCOPE_RATIO_NO_MONETARY_OPERAND_MERGE"}


def _divergence_assessment(pb_peer, metrics):
    supports, counters, conditions = [], [], []
    for fid, metric in metrics.items():
        if metric["status"] != "AVAILABLE":
            continue
        value = metric["value"]
        peer = metric["peer_context"]
        if fid in {"cash_to_assets", "debt_to_equity", "debt_to_assets", "pbt_margin", "net_margin"} and metric["peer_comparison_usable"]:
            favorable = value >= peer["peer_median"] if fid in {"cash_to_assets", "pbt_margin", "net_margin"} else value <= peer["peer_median"]
            item = {"metric": fid, "observation": "AT_OR_BETTER_THAN_SECTOR_MEDIAN" if favorable else "WEAKER_THAN_SECTOR_MEDIAN",
                    "value": value, "peer_median": peer["peer_median"], "percentile": peer["percentile"]}
            (supports if favorable else counters).append(item)
        if fid in {"pbt_margin", "net_margin"} and value <= 0:
            counters.append({"metric": fid, "observation": "NON_POSITIVE_REPORTED_MARGIN", "value": value})
        if fid in {"debt_to_equity_direction", "equity_to_assets_direction"}:
            adverse = value > 0 if fid == "debt_to_equity_direction" else value < 0
            if value:
                (counters if adverse else supports).append({"metric": fid,
                    "observation": "BALANCE_SHEET_DETERIORATION_YOY" if adverse else "BALANCE_SHEET_IMPROVEMENT_YOY", "value": value})
            conditions.append({"metric": fid, "condition": "REASSESS_ON_NEXT_QUALIFIED_SAME_SCOPE_YOY_DIRECTION"})
    available = [fid for fid, metric in metrics.items() if metric["status"] == "AVAILABLE"]
    if pb_peer.get("status") != "READY_RESEARCH_ONLY":
        return "UNKNOWN", supports, counters, conditions
    percentile = pb_peer["percentile"]
    low, high = percentile <= .25, percentile >= .75  # Standing valuation owner's quartile boundaries.
    cash_support = any(e["metric"] == "cash_to_assets" for e in supports)
    debt_support = any(e["metric"] == "debt_to_assets" for e in supports)
    profitable = any(metrics[f]["status"] == "AVAILABLE" and metrics[f]["value"] > 0 for f in ("pbt_margin", "net_margin"))
    deterioration = any(e["observation"] in {"BALANCE_SHEET_DETERIORATION_YOY", "NON_POSITIVE_REPORTED_MARGIN"} for e in counters)
    supported = cash_support and debt_support and profitable
    if low:
        assessment = ("LOW_PB_WITH_VALUE_TRAP_WARNINGS" if deterioration else
            "LOW_PB_WITH_CONFLICTING_EVIDENCE" if supports and counters else
            "LOW_PB_WITH_FINANCIAL_SUPPORT" if supported else
            "LOW_PB_WITH_BALANCE_SHEET_RISK" if counters else "LOW_PB_INSUFFICIENT_FINANCIAL_EVIDENCE")
    elif high:
        assessment = "HIGH_PB_WITH_FINANCIAL_SUPPORT" if supported and not counters else (
            "HIGH_PB_WITH_WEAK_OR_CONFLICTING_FINANCIALS" if counters else "HIGH_PB_INSUFFICIENT_FINANCIAL_EVIDENCE")
    else:
        assessment = "MID_RANGE_PB_WITH_FINANCIAL_DIVERGENCE" if counters else "MID_RANGE_PB_WITH_FINANCIAL_CONTEXT"
    if not available:
        assessment = "INSUFFICIENT_FINANCIAL_EVIDENCE"
    conditions.extend([{"metric": PB_CURRENT_RESEARCH, "condition": "REASSESS_IF_SAME_BASIS_SECTOR_PB_QUARTILE_CHANGES"},
        {"metric": "source_fitness", "condition": "REASSESS_ON_SCOPE_PERIOD_SHARE_OR_MONETARY_BASIS_REVISION"}])
    return assessment, supports, counters, conditions


def _multi_period_divergence(metrics, pb_peer, *, specialist=False):
    """Explain engine-owned trajectories without recomputing ratios or voting policy."""
    histories, gaps = {}, {}
    for fid in ("cash_to_assets", "debt_to_assets", "debt_to_equity", "pbt_margin", "net_margin", "gross_margin"):
        metric = metrics[fid]
        trajectory = (metric.get("own_history_context") or {}).get("trajectory")
        if metric["status"] == "AVAILABLE" and trajectory:
            histories[fid] = copy.deepcopy(trajectory)
        else:
            gaps[fid] = metric["reason_codes"] or ["SOURCE_ANCHORED_TRAJECTORY_ABSENT"]
    available = {f:t for f,t in histories.items() if t["status"] == "AVAILABLE"}
    for fid,t in histories.items():
        if t["status"] != "AVAILABLE":
            gaps[fid] = t["reason_codes"]
    worsening = [f for f,t in available.items() if t["assessment"] == "PERSISTENT_DETERIORATION"]
    improving = [f for f,t in available.items() if t["assessment"] in {"RECOVERY", "SUCCESSIVE_IMPROVEMENT"}]
    fluctuating = [f for f,t in available.items() if t["assessment"] == "MIXED_OR_ONE_PERIOD_FLUCTUATION"]
    paired_domains = "cash_to_assets" in available and any(f in available for f in ("debt_to_assets", "debt_to_equity"))
    assessment = ("NOT_APPLICABLE" if specialist else "INSUFFICIENT_EVIDENCE" if not paired_domains else
        "MIXED" if (worsening and improving) or fluctuating else
        "PERSISTENT_DETERIORATION" if worsening else
        "RECOVERY" if any(t["assessment"] == "RECOVERY" for t in available.values()) else
        "SUCCESSIVE_IMPROVEMENT" if improving else "STABLE")
    low = pb_peer.get("status") == "READY_RESEARCH_ONLY" and pb_peer["percentile"] <= .25
    relation = ("DISCOUNT_WITH_PERSISTENT_DETERIORATION" if low and assessment == "PERSISTENT_DETERIORATION" else
        "DISCOUNT_WITH_IMPROVING_TRAJECTORY" if low and assessment in {"RECOVERY", "SUCCESSIVE_IMPROVEMENT"} else
        "DISCOUNT_WITH_CONFLICTING_TRAJECTORIES" if low and assessment == "MIXED" else
        "INSUFFICIENT_EVIDENCE" if not paired_domains or specialist else "FINANCIAL_TRAJECTORY_CONTEXT")
    return {"status": "NOT_APPLICABLE" if specialist else "AVAILABLE" if paired_domains else "UNKNOWN",
        "assessment": assessment, "valuation_relationship": relation, "metric_trajectories": histories,
        "supporting_evidence": [{"metric": f, "observation": available[f]["assessment"]} for f in improving],
        "contradicting_evidence": [{"metric": f, "observation": available[f]["assessment"]} for f in worsening+fluctuating] +
            [{"metric": f, "observation": "SAME_QUARTER_YOY_CONTRADICTS_RECENT_DIRECTION"}
             for f,t in available.items() if t.get("seasonal_confirmation") == "CONTRADICTS_RECENT_DIRECTION"],
        "material_gaps": gaps, "qualified_metric_trajectories": len(available),
        "qualified_observations": sum(len(t["observations"]) for t in available.values()),
        "conditions_to_reassess": ["NEXT_QUALIFIED_SAME_SERIES_QUARTER_CONFIRMS_OR_REVERSES_RECENT_CHANGES",
            "SAME_QUARTER_YOY_CONFIRMATION_FOR_SEASONAL_FLOW_CHANGES", "RESTATEMENT_SCOPE_DEFINITION_OR_UNIT_CHANGE_INVALIDATES_COMPARISON"],
        "explanation": {"PERSISTENT_DETERIORATION": "Repeated adverse changes in qualified financial ratios warrant investigation of persistent weakness.",
            "RECOVERY": "Two successive favorable changes follow earlier weakness in the contiguous retained sequence; recovery remains a research hypothesis.",
            "SUCCESSIVE_IMPROVEMENT": "Qualified ratios improve over successive observations; earlier deterioration is not established.",
            "MIXED": "Financial trajectories conflict or reverse over one period; a uniform deterioration or recovery claim is unsupported.",
            "STABLE": "Recent qualified ratios are unchanged within numerical precision.",
            "NOT_APPLICABLE": "Corporate cash/leverage trajectory rules do not apply to this sector.",
            "INSUFFICIENT_EVIDENCE": "Both cash and leverage need at least three contiguous compatible observations ending at their qualified subject."}[assessment],
        "limitations": ["NON_VOTING_CURRENT_RESEARCH", "NOT_PIT", "NO_TRADE_AUTHORITY", "NO_CAUSAL_OR_MATERIALITY_CLAIM",
            "TWO_SUCCESSIVE_CHANGES_ESTABLISH_REPEAT_OBSERVATIONS_NOT_A_FORECAST", "FLOW_SEASONALITY_REQUIRES_YOY_CONTEXT"],
        "is_actionable": False}


def _trajectory_peer_window(record, fid, session):
    """Select existing engine changes, never recompute a financial measurement."""
    metric = (record.get("financial_measures") or {}).get(fid) or {}
    source = metric.get("source_feature_context") or {}
    trajectory = ((record.get("multi_period_financial_context") or {}).get("metric_trajectories") or {}).get(fid) or {}
    sector = (record.get("valuation") or {}).get("cohort_id")
    if record.get("issuer_type") != "corporate":
        return None, "CORPORATE_TRAJECTORY_PEERS_NOT_APPLICABLE"
    if not sector or not sector.startswith("SECTOR:"):
        return None, "RETAINED_SECTOR_LABEL_ABSENT"
    if metric.get("status") != "AVAILABLE" or trajectory.get("status") != "AVAILABLE":
        return None, "QUALIFIED_MULTI_PERIOD_METRIC_ABSENT"
    periods = trajectory.get("contiguous_periods", [])[-3:]
    quarters = [financial_engine._quarter(p) for p in periods]
    basis = trajectory.get("series_identity") or {}
    semantic = trajectory.get("period_semantic")
    if (len(periods) != 3 or not all(quarters)
            or any(financial_engine._prior_quarter(b) != a for a,b in zip(quarters,quarters[1:]))
            or periods[-1] != trajectory.get("subject_period")
            or periods[-1] != (source.get("period_identity") or [None])[-1]
            or _metric_freshness([periods[-1]], decision_session=session)["freshness_status"] != "CURRENT"):
        return None, "TRAJECTORY_WINDOW_NOT_CURRENT_OR_RESOLVED"
    if (trajectory.get("method") != "source_anchored_ratio_trajectory/v1" or not source.get("method") or source.get("feature_id") != fid
            or not basis_contract.known(basis.get("provider"))
            or not basis_contract.known(basis.get("statement_family"))
            or not basis_contract.known(basis.get("statement_scope"))
            or basis["statement_scope"] in UNPROVEN_STATEMENT_SCOPES
            or source.get("scope") != [basis["statement_scope"]]
            or {p.get("provider") for p in source.get("source_fact_refs", [])} != {basis["provider"]}
            or semantic not in {"POINT_IN_TIME_BALANCE_SHEET", "STANDALONE_QUARTER"}
            or source.get("period_semantics") != [semantic]):
        return None, "TRAJECTORY_ACCOUNTING_OR_METHOD_BASIS_UNPROVEN"
    observations = {o["period"]:o for o in trajectory.get("observations", []) if o.get("period") in periods}
    if len(observations) != 3 or any(not _numeric(o.get("value")) or not math.isfinite(o["value"])
            or len(o.get("source_provenance", [])) != 2
            or any(p.get("provider") != basis["provider"] or not all(p.get(k) for k in ("source_sha256", "source_file", "fact_id"))
                   for p in o["source_provenance"]) for o in observations.values()):
        return None, "TRAJECTORY_OBSERVATION_PROVENANCE_INCOMPLETE"
    if observations[periods[-1]]["value"] != metric.get("value") or source.get("value") != metric.get("value"):
        return None, "TRAJECTORY_SUBJECT_NOT_BOUND_TO_CURRENT_FEATURE"
    changes = {(c.get("from_period"),c.get("to_period")):c for c in trajectory.get("sequential_changes", [])}
    selected = [changes.get(pair) for pair in zip(periods,periods[1:])]
    if any(not c or c.get("comparison_basis") != "SEQUENTIAL_QUARTER" or not _numeric(c.get("ratio_point_change"))
           or not math.isfinite(c["ratio_point_change"]) for c in selected):
        return None, "TWO_ENGINE_OWNED_SEQUENTIAL_CHANGES_ABSENT"
    key = (fid,sector,"corporate",source["method"],trajectory["method"],semantic,tuple(periods),
        *(basis.get(k) for k in ("provider","statement_scope","currency","scale","statement_family")))
    evidence = {"metric":fid,"method":source["method"],"series_identity":basis,
                "observations":[observations[p] for p in periods],"changes":selected}
    return {"key":key,"periods":periods,"changes":selected,"trajectory_assessment":trajectory["assessment"],
        "evidence_sha256":_research_identity(evidence,DIVERGENCE_CONTRACT)["artifact_sha256"],
        "basis": {"sector":sector,"issuer_type":"corporate","metric_method":source["method"],
            "trajectory_method":trajectory["method"],"period_semantic":semantic,
            **{k:v for k,v in basis.items() if k != "ticker"}}}, None


def attach_sector_trajectory_peers(records, *, decision_session):
    """Existing median/percentile owner over same-member, same-window ratio changes.

    The standing minimum includes the subject. A sector sample is descriptive, not
    proof of a sector-wide condition or cause. No entity-class fallback is admitted.
    """
    features = ("cash_to_assets","debt_to_assets","debt_to_equity","pbt_margin","net_margin","gross_margin")
    selected, groups = {}, defaultdict(dict)
    for ticker,record in sorted(records.items()):
        for fid in features:
            window,reason = _trajectory_peer_window(record,fid,decision_session)
            selected[ticker,fid] = window,reason
            if window:
                groups[window["key"]][ticker] = window
    pools = {key:[_peer_pool([w["changes"][i]["ratio_point_change"] for w in members.values()]) for i in (0,1)]
             for key,members in groups.items()}
    for ticker,record in sorted(records.items()):
        comparisons = {}
        for fid in features:
            window,reason = selected[ticker,fid]
            item = {"status":"UNKNOWN","reason_codes":[reason] if reason else [],"minimum_peer_count":MIN_COHORT_MEMBERS,
                "peer_count":0,"peer_count_includes_subject":True,"is_actionable":False}
            comparisons[fid] = item
            if not window:
                continue
            members = groups[window["key"]]
            item.update(peer_count=len(members),periods=window["periods"],comparability_basis=window["basis"],
                peer_members=sorted(members),member_window_evidence_sha256={t:w["evidence_sha256"] for t,w in members.items()},
                subject_trajectory_assessment=window["trajectory_assessment"])
            if len(members) < MIN_COHORT_MEMBERS:
                item["reason_codes"] = ["INSUFFICIENT_COMPATIBLE_SECTOR_TRAJECTORY_PEERS"]
                continue
            intervals = []
            for i,(values,mid,ordered) in enumerate(pools[window["key"]]):
                change = window["changes"][i]
                value = change["ratio_point_change"]
                intervals.append({**change,"peer_median_ratio_point_change":mid,"subject_value":value,
                    "percentile":_percentile(values,value,ordered=ordered),"percentile_formula":"(below + 0.5 * equal) / n"})
            favorable = -1 if fid in {"debt_to_assets","debt_to_equity"} else 1
            sign = lambda x: 0 if math.isclose(x,0,abs_tol=1e-12) else 1 if x*favorable > 0 else -1
            own = [sign(c["subject_value"]) for c in intervals]
            peer = [sign(c["peer_median_ratio_point_change"]) for c in intervals]
            assessment = ("STRENGTHENING_AGAINST_WEAKENING_PEERS" if own == [1,1] and peer == [-1,-1] else
                "STABLE_AGAINST_WEAKENING_PEERS" if own == [0,0] and peer == [-1,-1] else
                "WEAKENING_AGAINST_STABLE_OR_IMPROVING_PEERS" if own == [-1,-1] and min(peer) >= 0 else
                "DETERIORATION_SHARED_WITH_PEER_SAMPLE" if own == peer == [-1,-1] else
                "IMPROVEMENT_SHARED_WITH_PEER_SAMPLE" if own == peer == [1,1] else
                "MIXED_OR_STABLE_COMPARATIVE_EVIDENCE")
            item.update(status="AVAILABLE",assessment=assessment,intervals=intervals,
                favorable_direction="LOWER" if favorable == -1 else "HIGHER")
        usable = {f:c for f,c in comparisons.items() if c["status"] == "AVAILABLE"}
        eligible = "cash_to_assets" in usable and any(f in usable for f in ("debt_to_assets","debt_to_equity"))
        firm_risk = [f for f,c in usable.items() if c["assessment"] == "WEAKENING_AGAINST_STABLE_OR_IMPROVING_PEERS"]
        resilient = [f for f,c in usable.items() if c["assessment"] in {"STRENGTHENING_AGAINST_WEAKENING_PEERS","STABLE_AGAINST_WEAKENING_PEERS"}]
        shared_down = [f for f,c in usable.items() if c["assessment"] == "DETERIORATION_SHARED_WITH_PEER_SAMPLE"]
        shared_up = [f for f,c in usable.items() if c["assessment"] == "IMPROVEMENT_SHARED_WITH_PEER_SAMPLE"]
        specialist = record.get("issuer_type") in {"bank","securities","insurance","finance_company"}
        assessment = ("NOT_APPLICABLE" if specialist else "INSUFFICIENT_EVIDENCE" if not eligible else
            "CONFLICTING_FINANCIAL_RESILIENCE" if (firm_risk or shared_down) and (resilient or shared_up) else
            "COMPANY_SPECIFIC_WEAKNESS" if firm_risk else "RESILIENCE_AGAINST_WEAK_PEERS" if resilient else
            "DETERIORATION_SHARED_WITH_SECTOR_SAMPLE" if shared_down else
            "RECOVERY_OR_IMPROVEMENT_WITH_PEERS" if shared_up else "MIXED_OR_STABLE_COMPARATIVE_EVIDENCE")
        pb_peer = (record.get("valuation") or {}).get("peer_context") or {}
        low = pb_peer.get("status") == "READY_RESEARCH_ONLY" and pb_peer["percentile"] <= .25
        relation = ("DISCOUNT_WITH_COMPANY_SPECIFIC_WEAKNESS_WARNING" if low and assessment == "COMPANY_SPECIFIC_WEAKNESS" else
            "DISCOUNT_WITH_RESILIENCE_COUNTERTHESIS" if low and assessment == "RESILIENCE_AGAINST_WEAK_PEERS" else
            "DISCOUNT_WITH_SHARED_SECTOR_SAMPLE_WEAKNESS" if low and assessment == "DETERIORATION_SHARED_WITH_SECTOR_SAMPLE" else
            "DISCOUNT_WITH_MIXED_OR_OTHER_PEER_CONTEXT" if low and eligible else "SECTOR_RELATIVE_FINANCIAL_CONTEXT" if eligible else "INSUFFICIENT_EVIDENCE")
        record["sector_relative_financial_resilience"] = {"status":"NOT_APPLICABLE" if specialist else "AVAILABLE" if eligible else "UNKNOWN",
            "assessment":assessment,"valuation_relationship":relation,"metric_comparisons":comparisons,
            "qualified_metric_comparisons":len(usable),"qualified_interval_comparisons":2*len(usable),
            "supporting_evidence":[{"metric":f,"observation":usable[f]["assessment"]} for f in resilient+shared_up],
            "contradicting_evidence":[{"metric":f,"observation":usable[f]["assessment"]} for f in firm_risk+shared_down],
            "mixed_evidence":[f for f,c in usable.items() if c["assessment"] == "MIXED_OR_STABLE_COMPARATIVE_EVIDENCE"],
            "material_gaps":{f:c["reason_codes"] for f,c in comparisons.items() if c["status"] != "AVAILABLE"},
            "explanation":"Compares each qualified measure's two successive changes with the median changes of the same compatible retained sector members. Findings identify supported measures; other measures may contradict them. Shared weakness describes this sample and does not establish a sector-wide cause or prove a value trap.",
            "conditions_to_reassess":["NEXT_SAME_BASIS_QUARTER_CONFIRMS_OR_REVERSES_BOTH_COMPANY_AND_PEER_TRAJECTORIES",
                "REASSESS_IF_SECTOR_MEMBERSHIP_OR_ACCOUNTING_SOURCE_METHOD_SCOPE_UNIT_CHANGES",
                "CHECK_SEPARATE_YOY_COUNTEREVIDENCE_AND_MISSING_PROFITABILITY_BEFORE_FORMING_A_THESIS"],
            "limitations":["CURRENT_RESEARCH_ONLY","NON_VOTING","NOT_PIT","NO_INVESTMENT_SCORE_OR_TRADE_AUTHORITY",
                "DESCRIPTIVE_RETAINED_ELIGIBLE_SECTOR_SAMPLE_NOT_ALL_SECTOR_ISSUERS","SUBJECT_INCLUDED_IN_STANDING_PEER_MINIMUM",
                "DEBT_RATIOS_ARE_CORROBORATION_NOT_INDEPENDENT_VOTES","UNKNOWN_SOURCE_MONETARY_UNITS_NOT_UPGRADED"],
            "is_actionable":False}
    return records


def build_balance_sheet_divergence_context(*, rows, financial_product, financial_peers,
        industry_by_ticker, decision_session, source_valuation_identity, source_evaluated_valuation_identity):
    """Non-voting synthesis over existing numerical owners, with per-measure qualification."""
    import copy
    projections, cohorts, pb_blockers = {}, {}, {}
    for ticker, row in sorted(rows.items()):
        method = row.get("methods", {}).get(PB_CURRENT_RESEARCH) or {}
        blockers = _divergence_pb_blockers(row, method, decision_session)
        compact_issuer = (financial_product.get("records", {}).get(ticker) or {}).get("issuer_type")
        if compact_issuer != row.get("entity_class"):
            blockers.append("VALUATION_FINANCIAL_ISSUER_CLASS_MISMATCH")
        sector = (industry_by_ticker or {}).get(ticker)
        if not isinstance(sector, str) or not sector.strip():
            blockers.append("RETAINED_SECTOR_LABEL_ABSENT")
        pb_blockers[ticker] = blockers
        if blockers:
            continue
        cohort = "SECTOR:" + sector.strip().casefold()
        basis = method["equity_monetary_basis"]
        projected = copy.deepcopy(method)
        projected["ttm_compatibility_class"] = json.dumps([method.get("ttm_compatibility_class"),
            method["book_period"], method["statement_scope"], method["equity_definition"], method["equity_lineage"]["provider"],
            basis.get("currency"), basis.get("normalized_unit"), basis.get("native_scale"),
            basis.get("basis_status"), (method.get("market_cap_monetary_basis") or {}).get("basis_status"),
            (method.get("market_cap_monetary_basis") or {}).get("basis_source")], sort_keys=True)
        projections[ticker] = {"entity_class": row["entity_class"], "methods": {PB_CURRENT_RESEARCH: projected}}
        cohorts[ticker] = cohort
    ranked = attach_peer_relative(projections, cohort_by_ticker=cohorts)
    records = {}
    for ticker, row in sorted(rows.items()):
        pb = row.get("methods", {}).get(PB_CURRENT_RESEARCH) or {}
        compact = financial_product.get("records", {}).get(ticker) or {}
        peer = (ranked.get(ticker, {}).get("peer_relative") or {}).get(PB_CURRENT_RESEARCH) or {
            "status": "NOT_COMPARABLE", "reason": pb_blockers[ticker], "peer_count": 0}
        metrics = {fid: _divergence_metric(fid, compact, financial_peers.get(ticker) or {}, pb, cohorts.get(ticker)) for fid in DIVERGENCE_FEATURES}
        if "VALUATION_FINANCIAL_ISSUER_CLASS_MISMATCH" in pb_blockers[ticker]:
            for metric in metrics.values():
                metric.update(status="UNKNOWN", value=None, peer_comparison_usable=False)
                metric["reason_codes"] = sorted(set(metric["reason_codes"]) | {"VALUATION_FINANCIAL_ISSUER_CLASS_MISMATCH"})
        assessment, supports, counters, conditions = _divergence_assessment(peer, metrics)
        specialist = row.get("entity_class") in {"bank", "securities", "insurance", "finance_company"}
        if specialist:
            assessment = "NOT_APPLICABLE"
        explanations = {
            "LOW_PB_WITH_FINANCIAL_SUPPORT": "Lower-quartile research P/B is supported by sector-relative cash/assets and debt/assets plus a positive reported margin. Intrinsic value and future returns remain unestablished.",
            "LOW_PB_WITH_VALUE_TRAP_WARNINGS": "Lower-quartile research P/B coincides with reported deterioration or nonpositive margin. The discount may reflect financial risk; this is a value-trap warning, not proof.",
            "LOW_PB_WITH_CONFLICTING_EVIDENCE": "A low relative P/B contrasts with mixed financial observations. Read both supporting and contradicting measures before treating the discount as attractive.",
            "LOW_PB_WITH_BALANCE_SHEET_RISK": "A low relative P/B accompanies weak financial comparisons. Weak levels alone do not establish deterioration over time.",
            "LOW_PB_INSUFFICIENT_FINANCIAL_EVIDENCE": "The relative P/B discount is observable, but qualified cash, leverage or profitability support is incomplete.",
            "HIGH_PB_WITH_FINANCIAL_SUPPORT": "Higher-quartile research P/B accompanies supportive cash, leverage and profitability observations. These observations do not establish that the premium is justified.",
            "HIGH_PB_WITH_WEAK_OR_CONFLICTING_FINANCIALS": "A higher-quartile research P/B contrasts with weak or conflicting financial observations; review the premium and its counter-evidence.",
            "MID_RANGE_PB_WITH_FINANCIAL_DIVERGENCE": "Research P/B is in the middle half of its compatible sector cohort while financial measures show adverse or conflicting observations.",
            "MID_RANGE_PB_WITH_FINANCIAL_CONTEXT": "Research P/B is in the middle half of its compatible sector cohort; the qualified financial observations provide context without an extreme valuation claim.",
            "NOT_APPLICABLE": "Corporate cash/leverage divergence rules do not apply to this issuer. Its sector-specific financial methods remain separate.",
        }
        trajectory = _multi_period_divergence(metrics, peer, specialist=specialist)
        paired = sum(m["status"] == "AVAILABLE" for m in metrics.values()) if peer.get("status") == "READY_RESEARCH_ONLY" and not specialist else 0
        records[ticker] = {"ticker": ticker, "status": "NOT_APPLICABLE" if specialist else "AVAILABLE" if paired else "UNKNOWN",
            "assessment": assessment, "issuer_type": row.get("entity_class"), "decision_session": decision_session,
            "explanation": explanations.get(assessment, "A suitable valuation/financial pairing is not established. Independent qualified observations remain visible with their gaps."),
            "valuation": {"method_id": PB_CURRENT_RESEARCH, "source_method": copy.deepcopy(pb), "peer_context": peer,
                "cohort_id": cohorts.get(ticker), "history": {"status": "UNKNOWN", "reason": "NO_COMPATIBLE_RETAINED_PB_HISTORY_NOT_FINANCIAL_RATIO_HISTORY"}},
            "financial_measures": metrics, "valid_paired_comparisons": paired,
            "multi_period_financial_context": trajectory,
            "supporting_evidence": supports, "contradicting_evidence": counters,
            "material_gaps": {"valuation": pb_blockers[ticker] + ([] if peer.get("status") == "READY_RESEARCH_ONLY" else ["SUITABLE_PB_PEER_COHORT_UNAVAILABLE"]),
                **{fid: m["reason_codes"] for fid,m in metrics.items() if m["status"] != "AVAILABLE"},
                **{fid+"_peer": ["COMPATIBLE_FINANCIAL_PEER_COMPARISON_UNAVAILABLE"] for fid,m in metrics.items()
                   if fid in ENGINE_PEER_FEATURES and m["status"] == "AVAILABLE" and not m["peer_comparison_usable"]}},
            "conditions_to_reassess": conditions,
            "interpretation": "RELATIVE_RESEARCH_HYPOTHESIS_VALUE_TRAP_WARNING_IS_NOT_PROOF_OR_TRADE_INSTRUCTION",
            "limitations": sorted(set(pb.get("limitations") or []) | {"CURRENT_RESEARCH_ONLY", "NON_VOTING", "NOT_PIT", "NO_INTRINSIC_VALUE_OR_TARGET_PRICE"}),
            "is_actionable": False}
    attach_sector_trajectory_peers(records,decision_session=decision_session)
    payload = {"contract_version": DIVERGENCE_CONTRACT, "decision_session": decision_session,
        "source_valuation_identity": source_valuation_identity, "source_evaluated_valuation_identity": source_evaluated_valuation_identity,
        "source_financial_engine_identity": financial_product.get("source_context_identity"),
        "source_financial_product_identity": financial_product.get("artifact_identity"), "records": records}
    payload["source_financial_peer_materialization_identity"] = next((p.get("source_materialization_identity") for p in financial_peers.values()), None)
    payload["source_sector_mapping_identity"] = _research_identity(dict(industry_by_ticker or {}), "retained_sector_mapping")["artifact_identity"]
    payload.update(_research_identity(payload, DIVERGENCE_CONTRACT))
    return payload


def verified_divergence_records(artifact, financial_product, session):
    """Bind additive research to its verified parent and exact financial product."""
    context = (artifact or {}).get(DIVERGENCE_MEMBER)
    if context is None:
        return {}
    try:
        parent = {k:v for k,v in artifact.items() if k != DIVERGENCE_MEMBER}
        valid = (all(artifact.get(k) == v for k,v in _research_identity(artifact, "canonical_daily_financial_v2_materialization/v1").items())
            and all(context.get(k) == v for k,v in _research_identity(context, DIVERGENCE_CONTRACT).items())
            and isinstance(financial_product, Mapping)
            and financial_product.get("contract_version") == "financial_analysis_product_integration/v1"
            and all(financial_product.get(k) == v for k,v in _research_identity(financial_product, "financial_analysis_product_integration/v1").items())
            and context.get("contract_version") == DIVERGENCE_CONTRACT and context.get("decision_session") == session
            and context.get("source_valuation_identity") == artifact.get("source_valuation_identity")
            and context.get("source_evaluated_valuation_identity") == _research_identity(parent, "canonical_daily_financial_v2_materialization/v1")["artifact_identity"]
            and context.get("source_financial_engine_identity") == artifact.get("source_financial_v2_identity") == (financial_product or {}).get("source_context_identity")
            and context.get("source_financial_product_identity") == (financial_product or {}).get("artifact_identity"))
    except (TypeError, ValueError, KeyError):
        valid = False
    if not valid:
        return {t: {"status": "UNKNOWN", "assessment": "UNKNOWN", "reason_codes": ["DIVERGENCE_SOURCE_BINDING_INVALID", *(context.get("reason_codes") or [])],
            "is_actionable": False} for t in (artifact or {}).get("records", {})}
    return {t: {**copy.deepcopy(r), "source_context_identity": context["artifact_identity"]} for t,r in context["records"].items()}


METRIC_RESEARCH_CONTRACT = "financial_valuation_metric_research/v1"
RETURN_FEATURES = {
    "ROE_AVERAGE_BALANCE": "same_provider_roe_avg_equity",
    "ROA_AVERAGE_BALANCE": "same_provider_roa_avg_assets",
    "ROE_END_PERIOD_PROXY": "same_provider_roe_eop_proxy",
    "ROA_END_PERIOD_PROXY": "same_provider_roa_eop_proxy",
    "ROA_CROSS_PROVIDER_PROXY": "mixed_provider_roa_proxy",
}
ROE_REPORTED_PERIOD = "ROE_REPORTED_PERIOD_END_EQUITY_PROXY"
METRIC_RESEARCH_METHODS = (PE_EXISTING, PE_TTM, PB, PB_CURRENT_RESEARCH, PS_EXISTING, PS_TTM,
                          EV_EBITDA, EV_EBITDA_CALC_READY, *REPORTED_PERIOD_METHODS)


def _metric_freshness(periods: Sequence[str], *, decision_session: str,
                      reporting_basis: Mapping[str, Any] | None = None,
                      price_as_of: Any = None, knowledge_available_at: Any = None) -> dict[str, Any]:
    """Age the financial period. A joined price session is not that period."""
    basis = reporting_basis or {}
    end = basis.get("period_end")
    price = price_as_of or basis.get("price_as_of") or basis.get("price_session")
    knowledge = knowledge_available_at or basis.get("knowledge_available_at")
    period = periods[-1] if periods else basis.get("reporting_period")
    if end:
        try:
            date.fromisoformat(str(end)[:10])
        except (TypeError, ValueError):
            return {"freshness_status": UNAVAILABLE, "reason_codes": ["MALFORMED_EXPLICIT_PERIOD_END"],
                    "period_identity": list(periods), "explicit_period_end": end,
                    "price_as_of": price, "knowledge_available_at": knowledge,
                    "financial_freshness": UNAVAILABLE, "rewritten_as_current": False,
                    "price_session_does_not_set_financial_freshness": True}
    clock = separate_financial_clock(
        financial_period=period, financial_period_end=end, price_as_of=price,
        knowledge_available_at=knowledge, decision_session=decision_session,
        maximum_completed_quarter_lag=MAX_COMPLETED_QUARTER_LAG,
    )
    return {"freshness_status": clock["freshness_status"], "financial_freshness": clock["financial_freshness"],
            "period_identity": list(periods), "explicit_period_end": clock["financial_period_end"],
            "price_as_of": price, "financial_period_end": clock["financial_period_end"],
            "knowledge_available_at": knowledge, "completed_quarter_lag": clock["completed_quarter_lag"],
            "quarters_behind_last_completed": clock["quarters_behind_last_completed"],
            "reason_codes": list(clock["reason_codes"]), "rewritten_as_current": False,
            "price_session_does_not_set_financial_freshness": True,
            "price_session_not_used_as_financial_period_end": clock["price_session_not_used_as_financial_period_end"],
            "research_usable": clock["research_usable"]}


def build_metric_research_context(*, rows: Mapping[str, Mapping[str, Any]],
                                  engine_artifact: Mapping[str, Any], decision_session: str,
                                  source_valuation_identity: str | None = None,
                                  raw_valuation_records: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Opt-in, non-voting publication over existing numerical owners.

    Original valuation/financial records, method identities, peer verdicts and policies are
    untouched. The sole new computation reuses the V2 ratio owner over H1-admitted operands;
    missing current shares cannot suppress a return that does not use shares.
    """
    import copy
    import hashlib
    from stocklookup_core.financial import financial_analysis_engine_v2 as engine
    records = {}
    engine_records = engine_artifact.get("records") or {}
    engine_peers = attach_engine_fundamental_peers(engine_records)
    reported_peer_rows = {}
    for ticker, row in sorted(rows.items()):
        methods, metrics = row.get("methods") or {}, {}
        source_record = engine_records.get(ticker) or {}
        features = source_record.get("features") or {}
        raw = (raw_valuation_records or {}).get(ticker) or {}
        for mid in METRIC_RESEARCH_METHODS:
            source = methods.get(mid) or {"method_id": mid, "status": INPUT_BLOCKED,
                                          "blocker_reason_codes": ["METHOD_INPUT_NOT_RETAINED"]}
            original_fitness = ("NOT_APPLICABLE" if source.get("status") == NOT_APPLICABLE else
                                "READY" if source.get("status") == "READY" else
                                "RESEARCH_PROXY" if source.get("status") == "RESEARCH_USABLE" else "BLOCKED_BY_EVIDENCE")
            periods = list(source.get("input_periods") or source.get("ttm_periods") or [])
            if not periods and source.get("period_basis"):
                periods = [source["period_basis"]]
            freshness = _metric_freshness(periods, decision_session=decision_session,
                                           reporting_basis=source.get("reporting_basis"))
            basis = source.get("source_fact") or {}
            monetary = source.get("equity_monetary_basis") or source.get("ttm_monetary_basis") or {}
            metrics[mid] = {"ticker": ticker, "metric_id": mid, "method": source.get("ttm_method") or source.get("method_id"),
                "value": source.get("value"), "producer_fitness": original_fitness,
                "fitness": original_fitness, "freshness": freshness, "period_identity": periods,
                "statement_scope": source.get("statement_scope"), "currency": source.get("currency") or basis.get("currency") or monetary.get("currency"),
                "scale": source.get("scale") or basis.get("unit_scale") or monetary.get("native_scale"),
                "share_basis": source.get("share_basis") or row.get("share_basis"),
                "observation_time": basis.get("observed_at"), "knowledge_time": basis.get("knowledge_available_at"),
                "formula": source.get("formula"), "formula_owner": source.get("formula_owner") or CONTRACT_VERSION,
                "source_lineage": copy.deepcopy(source), "reason_codes": list(source.get("blocker_reason_codes") or []),
                "limitations": sorted(set(source.get("limitations") or []) | {"CURRENT_RESEARCH_ONLY", "NOT_FOR_EXECUTION", "NOT_PIT"}),
                "peer_context": copy.deepcopy((row.get("peer_relative") or {}).get(mid) or {"status": "NOT_COMPARABLE", "reason": "PEER_CONTEXT_NOT_RETAINED"}),
                "peer_universe": "UPSTREAM_EVALUATED_VALUATION_UNIVERSE",
                "is_actionable": False}
            # The raw observations remain attached separately; never infer a publication date
            # from their period or from this projection's creation time.
            metrics[mid]["numerator_lineage"] = copy.deepcopy({"price_input": raw.get("price_input"), "share_basis_input": raw.get("share_basis_input")})
        for mid, fid in RETURN_FEATURES.items():
            feature = features.get(fid) or {"fitness": "BLOCKED_BY_EVIDENCE", "reason_codes": ["FINANCIAL_ENGINE_FEATURE_NOT_RETAINED"]}
            if row.get("entity_class") != "corporate":
                feature = {"fitness": "NOT_APPLICABLE", "reason_codes": ["CORPORATE_RETURN_NOT_SPECIALIST_IDENTITY"]}
            metrics[mid] = _return_metric_projection(ticker, mid, feature, decision_session=decision_session,
                engine_identity=engine_artifact.get("artifact_identity"),
                peer=(engine_peers.get(ticker) or {}).get(fid),
                knowledge_time=(source_record.get("source_identities") or {}).get("period_semantics_knowledge_time"))
        if row.get("entity_class") != "corporate":
            reported = {"fitness": "NOT_APPLICABLE", "reason_codes": ["CORPORATE_RETURN_NOT_SPECIALIST_IDENTITY"]}
        else:
            reported = engine.reported_period_eop_return(ROE_REPORTED_PERIOD,
                income=methods.get(PE_REPORTED_PERIOD) or {}, balance=methods.get(PB_OFFICIAL_RESEARCH) or {})
        income, equity = methods.get(PE_REPORTED_PERIOD) or {}, methods.get(PB_OFFICIAL_RESEARCH) or {}
        metric = _return_metric_projection(ticker, ROE_REPORTED_PERIOD, reported, decision_session=decision_session,
            engine_identity=engine_artifact.get("artifact_identity"), reporting_basis=income.get("reporting_basis"))
        metric.update({"formula": "reported_total_net_income / reported_total_ending_equity",
                       "formula_owner": engine.CONTRACT_VERSION, "earnings_definition": "REPORTED_TOTAL_NET_INCOME_NOT_PARENT_ATTRIBUTABLE",
                       "equity_definition": "TOTAL_EQUITY_AS_REPORTED_NCI_NOT_DEDUCTED",
                       "operand_lineage": copy.deepcopy({"net_income": income, "ending_equity": equity}),
                       "observation_time": (income.get("source_fact") or {}).get("observed_at"),
                       "knowledge_time": (income.get("source_fact") or {}).get("knowledge_available_at")})
        if any(str(item.get("knowledge_cutoff") or "")[:10] > decision_session
               for item in (income, equity)):
            metric.update(fitness="BLOCKED_BY_EVIDENCE", value=None)
            metric["reason_codes"].append("OPERAND_ADMISSION_AFTER_DECISION_SESSION")
        if metric["fitness"] == "BLOCKED_BY_EVIDENCE":
            metric["reason_codes"] = sorted(set(metric["reason_codes"]) | {
                "INCOME:" + code for code in income.get("blocker_reason_codes") or []
            } | {"EQUITY:" + code for code in equity.get("blocker_reason_codes") or []})
        metrics[ROE_REPORTED_PERIOD] = metric
        peer_method = {"method_id": ROE_REPORTED_PERIOD, "status": "RESEARCH_USABLE" if reported.get("fitness") == "RESEARCH_PROXY" else INPUT_BLOCKED,
            "applicability": APPLICABLE, "value": reported.get("value"), "statement_scope": income.get("statement_scope"),
            "share_basis": "NOT_USED", "input_periods": reported.get("period_identity") or [], "period_basis": reported.get("method"),
            "ttm_compatibility_class": json.dumps(["OFFICIAL_REPORTED_TOTAL_INCOME_TOTAL_EQUITY", income.get("statement_scope"), income.get("reporting_basis")], sort_keys=True)}
        reported_peer_rows[ticker] = {"entity_class": row.get("entity_class"), "methods": {ROE_REPORTED_PERIOD: peer_method}}
        for metric in metrics.values():
            if metric["fitness"] in {"READY", "RESEARCH_PROXY"}:
                if not _numeric(metric.get("value")) or not math.isfinite(metric["value"]):
                    metric.update(fitness="BLOCKED_BY_EVIDENCE", value=None)
                    metric["reason_codes"].append("NONFINITE_OR_MISSING_PRODUCER_RESULT")
                elif "FINANCIAL_PERIOD_AFTER_DECISION_SESSION" in metric["freshness"].get("reason_codes", []):
                    metric.update(fitness="BLOCKED_BY_EVIDENCE", value=None)
                    metric["reason_codes"].append("FINANCIAL_PERIOD_AFTER_DECISION_SESSION")
                elif metric.get("knowledge_time") and str(metric["knowledge_time"])[:10] > decision_session:
                    metric.update(fitness="BLOCKED_BY_EVIDENCE", value=None)
                    metric["reason_codes"].append("SOURCE_KNOWLEDGE_AFTER_DECISION_SESSION")
                elif metric["freshness"]["freshness_status"] == "STALE_BUT_RESEARCH_USABLE":
                    metric["fitness"] = "STALE_BUT_RESEARCH_USABLE"
            metric["reason_codes"] = sorted(set(metric["reason_codes"]))
            if metric["fitness"] in {"BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"}:
                metric["peer_context"] = {"status": "NOT_COMPARABLE", "reason": "METRIC_NOT_ELIGIBLE"}
        final_return = metrics[ROE_REPORTED_PERIOD]
        if final_return["fitness"] not in {"READY", "RESEARCH_PROXY", "STALE_BUT_RESEARCH_USABLE"}:
            peer_method.update(status=INPUT_BLOCKED, value=None)
        records[ticker] = {"ticker": ticker, "entity_class": row.get("entity_class"), "metrics": metrics, "is_actionable": False}
    reported_peer_rows = attach_peer_relative(reported_peer_rows)
    for ticker in records:
        records[ticker]["metrics"][ROE_REPORTED_PERIOD]["peer_context"] = reported_peer_rows[ticker]["peer_relative"][ROE_REPORTED_PERIOD]
        records[ticker]["metrics"][ROE_REPORTED_PERIOD]["peer_universe"] = "SUPPLIED_RESEARCH_COHORT"
    payload = {"contract_version": METRIC_RESEARCH_CONTRACT, "decision_session": decision_session,
               "source_financial_v2_identity": engine_artifact.get("artifact_identity"), "records": records,
               "source_valuation_identity": source_valuation_identity,
               "authority_boundary": {"is_actionable": False, "authority_promoted": False,
                                      "existing_valuation_policy_unchanged": True, "numerical_owner": "Producer"}}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return {**payload, "artifact_sha256": digest, "artifact_identity": METRIC_RESEARCH_CONTRACT + ":" + digest}


def _return_metric_projection(ticker: str, mid: str, feature: Mapping[str, Any], *, decision_session: str,
                              engine_identity: str | None, peer: Mapping[str, Any] | None = None,
                              knowledge_time: str | None = None, reporting_basis: Mapping[str, Any] | None = None) -> dict[str, Any]:
    import copy
    fitness = feature.get("fitness") or "BLOCKED_BY_EVIDENCE"
    # The engine's EOP measure stays the same value; the product correctly names its method
    # as a proxy. Cross-provider unresolved-scale proxies never enter compatible peers.
    if mid.endswith("PROXY") and fitness == "READY":
        fitness = "RESEARCH_PROXY"
    periods = list(feature.get("period_identity") or [])
    reasons = list(feature.get("reason_codes") or [])
    return {"ticker": ticker, "metric_id": mid, "method": feature.get("method"), "value": feature.get("value"),
            "producer_fitness": feature.get("fitness") or "BLOCKED_BY_EVIDENCE", "fitness": fitness,
            "denominator_method": "AVERAGE_PERIOD_BOUNDARIES" if "AVERAGE_BALANCE" in mid else "END_PERIOD_BALANCE",
            "period_identity": periods, "statement_scope": copy.deepcopy(feature.get("scope") or []),
            "currency": feature.get("currency"), "scale": feature.get("scale"), "share_basis": "NOT_USED",
            "observation_time": None, "knowledge_time": knowledge_time,
            "freshness": _metric_freshness(periods, decision_session=decision_session, reporting_basis=reporting_basis),
            "source_context_identity": engine_identity, "source_lineage": copy.deepcopy(feature),
            "reason_codes": reasons, "limitations": sorted(set(feature.get("warnings") or []) | {"CURRENT_RESEARCH_ONLY", "NOT_PIT", "NOT_FOR_EXECUTION"}),
            "peer_context": copy.deepcopy(peer or {"status": "NOT_COMPARABLE", "reason": "METHOD_COMPATIBLE_PEERS_NOT_RETAINED"}),
            "peer_universe": "SUPPLIED_FINANCIAL_ENGINE_UNIVERSE",
            "is_actionable": False}


def freshness_for_valuation(*, decision_session: str, valuation_artifact: Mapping[str, Any] | None) -> dict[str, Any]:
    return classify_valuation_freshness(
        decision_session=decision_session,
        source_session=source_session_for_valuation(valuation_artifact),
        source_artifact_identity=(valuation_artifact or {}).get("artifact_identity"),
    )



def attach_intrinsic_scenario_valuation(rows, inputs, *, assumption_config_identity=None):
    """Add conditional intrinsic/reverse context; preserve every relative method and verdict."""
    import copy
    import stocklookup_core.valuation.intrinsic_valuation as intrinsic
    result = copy.deepcopy(rows)
    for ticker, row in result.items():
        invalid_config = isinstance(assumption_config_identity, str) and ":INVALID:" in assumption_config_identity
        data = {**inputs[ticker], "assumption_sets": {}} if invalid_config else inputs[ticker]
        projection = intrinsic.build_current_scenario_valuation(data)
        projection["assumption_config_identity"] = assumption_config_identity
        if invalid_config:
            projection["limitations"].append("GOVERNED_ASSUMPTION_CONFIG_UNAVAILABLE_OR_INVALID")
            for method in projection["methods"].values():
                for case in method["cases"].values():
                    if case["readiness"] != "NOT_APPLICABLE":
                        case["reason_codes"] = sorted(set(case["reason_codes"]) | {"GOVERNED_ASSUMPTION_CONFIG_UNAVAILABLE_OR_INVALID"})
                        case.pop("case_identity", None)
                        case["case_identity"] = intrinsic.CURRENT_SCENARIO_CONTRACT + ":" + intrinsic.scenario_identity(case)
        projection.pop("projection_identity", None)
        projection["projection_identity"] = intrinsic.CURRENT_SCENARIO_CONTRACT + ":" + intrinsic.scenario_identity(projection)
        row["intrinsic_scenario_valuation"] = projection
    return result
