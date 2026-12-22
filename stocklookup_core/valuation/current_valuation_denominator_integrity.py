"""Deterministic integrity diagnostics for current valuation inputs.

Provider multiples stay provider multiples. An arithmetic check such as
price / supplied EPS is a diagnostic. It never replaces the reported multiple
and never becomes a target price, probability, or recommendation.

Sector-specialist instruments are not forced through a generic industrial
multiple. Missing evidence blocks only the uses that depend on the missing field.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import combinations
from typing import Any, Mapping, Sequence

from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT, contains_raw_export, contains_vietstock
from stocklookup_core.evidence.current_share_authority import COMMON_OUTSTANDING

CONTRACT_VERSION = "current_valuation_denominator_integrity/v1"

CONSISTENT = "CONSISTENT"
INCONSISTENT_DENOMINATOR = "INCONSISTENT_DENOMINATOR"
PERIOD_MISMATCH = "PERIOD_MISMATCH"
SHARE_BASIS_MISMATCH = "SHARE_BASIS_MISMATCH"
CORPORATE_ACTION_PENDING = "CORPORATE_ACTION_PENDING"
EARNINGS_SEMANTICS_UNQUALIFIED = "EARNINGS_SEMANTICS_UNQUALIFIED"
NOT_COMPARABLE = "NOT_COMPARABLE"
INSUFFICIENT_INPUT = "INSUFFICIENT_INPUT"
UNKNOWN = "UNKNOWN"

INTEGRITY_STATES = (
    CONSISTENT, INCONSISTENT_DENOMINATOR, PERIOD_MISMATCH, SHARE_BASIS_MISMATCH,
    CORPORATE_ACTION_PENDING, EARNINGS_SEMANTICS_UNQUALIFIED, NOT_COMPARABLE,
    INSUFFICIENT_INPUT, UNKNOWN,
)

NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE = "NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE"
RECURRING_EARNINGS_QUALIFIED = "RECURRING_EARNINGS_QUALIFIED"
EARNINGS_QUALITY_UNKNOWN = "UNKNOWN"

STRICT_ALLOWED = "RESEARCH_PRESENTATION_ONLY"
STRICT_QUARANTINED = "STRICT_VALUATION_QUARANTINED"

CLAIM_FACT = "FACT"
CLAIM_DATA_WARNING = "DATA_WARNING"
CLAIM_INFERENCE = "INFERENCE"
CLAIM_MISSING = "MISSING"
CLAIM_STALE = "STALE"
CLAIM_PROXY = "PROXY"
CLAIM_CONFLICT = "CONFLICT"
CLAIM_CLASSES = (
    CLAIM_FACT, CLAIM_DATA_WARNING, CLAIM_INFERENCE, CLAIM_MISSING,
    CLAIM_STALE, CLAIM_PROXY, CLAIM_CONFLICT,
)

# Relative band for comparing a provider multiple with an independently
# computed arithmetic multiple. Outside this band the denominator is reported
# inconsistent. The provider value is left unchanged either way.
_CONSISTENCY_RELATIVE_BAND = 0.01

_EARNINGS_MULTIPLES = frozenset({"P/E", "PE", "PE_TTM", "P/E_TTM"})
_SPECIALIST_ENTITIES = frozenset({"bank", "securities", "securities_company", "insurance", "finance_company"})
_GENERIC_INDUSTRIAL_ONLY = frozenset({"EV/EBITDA", "EV/Sales"})

_NON_RECURRING_FLAGS = frozenset({
    "disposal_gain", "disposal_loss", "unusual_provision", "one_time_gain", "one_time_loss",
    "accounting_restatement", "extraordinary_corporate_action", "non_recurring_component",
})


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value):
        return None
    return float(value)


def _same(left: Any, right: Any) -> bool | None:
    """True/False when both sides are present. None when either side is absent."""
    if left in (None, "", UNKNOWN) or right in (None, "", UNKNOWN):
        return None
    return str(left) == str(right)


def classify_earnings_quality(evidence: Mapping[str, Any] | None) -> dict[str, Any]:
    """Expose non-recurring risk without inventing a recurring earnings number.

    A qualified recurring decomposition is reported only when the evidence
    already says the decomposition exists. Otherwise a flagged component, or an
    explicit possibility, yields NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE.
    """
    payload = dict(evidence or {})
    flags = {str(item) for item in (payload.get("component_flags") or [])}
    present = flags & _NON_RECURRING_FLAGS
    possible = bool(payload.get("non_recurring_possible"))
    qualified = payload.get("recurring_decomposition_qualified") is True
    if present or possible:
        status = NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE
    elif qualified:
        status = RECURRING_EARNINGS_QUALIFIED
    elif payload:
        status = EARNINGS_SEMANTICS_UNQUALIFIED
    else:
        status = EARNINGS_QUALITY_UNKNOWN
    recurring_value = payload.get("recurring_earnings") if qualified and not present and not possible else None
    return {
        "contract_version": CONTRACT_VERSION,
        "status": status,
        "component_flags": sorted(present),
        "provenance": list(payload.get("provenance") or []),
        "recurring_earnings": recurring_value,
        "recurring_earnings_invented": False,
        "strict_recurring_multiple_allowed": status == RECURRING_EARNINGS_QUALIFIED,
        "allowed_uses": ["research_context", "earnings_quality_warning"],
        "prohibited_uses": ["recurring_pe_conclusion", "target_price", "recommendation"],
    }


def diagnose_multiple(observation: Mapping[str, Any]) -> dict[str, Any]:
    """Compare one supplied multiple with arithmetic only when the semantics allow it."""
    method = str(observation.get("method_id") or "UNKNOWN")
    provider = _number(observation.get("provider_multiple"))
    price = _number(observation.get("price"))
    denominator = _number(observation.get("denominator"))
    entity = str(observation.get("entity_class") or "unknown")
    applicable = observation.get("method_applicable")
    if applicable is None:
        applicable = not (entity in _SPECIALIST_ENTITIES and method in _GENERIC_INDUSTRIAL_ONLY)
    earnings = classify_earnings_quality(observation.get("earnings_quality"))
    reasons: list[str] = []
    arithmetic = None
    status = UNKNOWN

    units_comparable = _same(observation.get("price_unit"), observation.get("denominator_unit"))
    currency_comparable = _same(observation.get("price_currency"), observation.get("denominator_currency"))
    if units_comparable is False or currency_comparable is False:
        status = NOT_COMPARABLE
        reasons.append("UNIT_OR_CURRENCY_NOT_COMPARABLE")
    elif applicable is False:
        status = NOT_COMPARABLE
        reasons.append("SECTOR_SPECIALIST_METHOD_NOT_APPLICABLE")
    elif observation.get("corporate_action_lifecycle") == "PENDING":
        status = CORPORATE_ACTION_PENDING
        reasons.append("CORPORATE_ACTION_PENDING_SHARE_BASIS_NOT_EXECUTED")
    elif _same(observation.get("price_share_basis"), observation.get("denominator_share_basis")) is False:
        status = SHARE_BASIS_MISMATCH
        reasons.append("PRICE_AND_DENOMINATOR_SHARE_BASIS_DIFFER")
    elif _same(observation.get("price_period"), observation.get("denominator_period")) is False:
        status = PERIOD_MISMATCH
        reasons.append("PRICE_AND_DENOMINATOR_PERIOD_DIFFER")
    elif method in _EARNINGS_MULTIPLES and earnings["status"] in {
        EARNINGS_SEMANTICS_UNQUALIFIED, NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE, EARNINGS_QUALITY_UNKNOWN,
    } and observation.get("require_qualified_earnings") is True:
        status = EARNINGS_SEMANTICS_UNQUALIFIED
        reasons.append(earnings["status"])
    elif price is None or denominator is None or denominator == 0:
        if provider is None and price is None and denominator is None:
            status = INSUFFICIENT_INPUT
            reasons.append("PRICE_DENOMINATOR_AND_PROVIDER_MULTIPLE_ABSENT")
        elif price is None or denominator is None or denominator == 0:
            status = INSUFFICIENT_INPUT if provider is None else UNKNOWN
            reasons.append("ARITHMETIC_INPUT_INSUFFICIENT")
            if provider is not None and status == UNKNOWN:
                reasons.append("PROVIDER_MULTIPLE_RETAINED_WITHOUT_ARITHMETIC_CHECK")
        else:
            status = INSUFFICIENT_INPUT
    else:
        arithmetic = price / denominator
        if provider is None:
            status = UNKNOWN
            reasons.append("PROVIDER_MULTIPLE_ABSENT_ARITHMETIC_NOT_SUBSTITUTED")
        else:
            scale = max(abs(provider), 1e-12)
            if abs(provider - arithmetic) / scale <= _CONSISTENCY_RELATIVE_BAND:
                status = CONSISTENT
            else:
                status = INCONSISTENT_DENOMINATOR
                reasons.append("PROVIDER_MULTIPLE_DIFFERS_FROM_PRICE_OVER_SUPPLIED_DENOMINATOR")

    quarantine = status in {
        INCONSISTENT_DENOMINATOR, PERIOD_MISMATCH, SHARE_BASIS_MISMATCH,
        CORPORATE_ACTION_PENDING, EARNINGS_SEMANTICS_UNQUALIFIED, NOT_COMPARABLE, UNKNOWN,
    }
    if method in _EARNINGS_MULTIPLES and earnings["status"] == NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE:
        quarantine = True
        reasons.append(NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE)
    if status not in INTEGRITY_STATES:
        status = UNKNOWN
    return {
        "contract_version": CONTRACT_VERSION,
        "method_id": method,
        "status": status,
        "provider_multiple": provider,
        "arithmetic_multiple": arithmetic,
        "provider_multiple_replaced": False,
        "strict_valuation_use": STRICT_QUARANTINED if quarantine or status == INSUFFICIENT_INPUT else STRICT_ALLOWED,
        "research_presentation_allowed": status != NOT_COMPARABLE,
        "reason_codes": reasons,
        "earnings_quality": earnings,
        "is_actionable": False,
        "target_price": None,
        "probability": None,
    }


def diagnose_methods(observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    rows = [diagnose_multiple(item) for item in observations]
    counts = Counter(row["status"] for row in rows)
    return {
        "contract_version": CONTRACT_VERSION,
        "multiples": rows,
        "status_counts": dict(sorted(counts.items())),
        "any_strict_quarantine": any(row["strict_valuation_use"] == STRICT_QUARANTINED for row in rows),
        "provider_multiples_replaced": 0,
    }


_PLANNED_LIFECYCLES = frozenset({"PLANNED", "PROPOSED", "ANNOUNCED", "APPROVED", "CONFIRMED_UPCOMING"})
_EXECUTED_LIFECYCLES = frozenset({"EXECUTED", "REGISTERED", "SHARES_OUTSTANDING_EFFECTIVE", "CONFIRMED_RECENT"})


def project_corporate_event_binding(event: Mapping[str, Any]) -> dict[str, Any]:
    """Project an already-qualified event. Never infer an ex-date or executed shares."""
    lifecycle = str(event.get("lifecycle") or event.get("event_status") or UNKNOWN)
    planned = lifecycle in _PLANNED_LIFECYCLES
    executed = lifecycle in _EXECUTED_LIFECYCLES and event.get("execution_evidence_qualified") is True
    ex_date = event.get("ex_date") if event.get("ex_date_qualified") is True else None
    share_delta = event.get("share_delta") if executed else None
    return {
        "contract_version": CONTRACT_VERSION,
        "event_type": event.get("event_type"),
        "event_status": lifecycle,
        "event_date": event.get("event_date"),
        "knowledge_date": event.get("known_at") or event.get("announcement_date"),
        "record_date": event.get("record_date") if event.get("record_date_qualified") is True else None,
        "ex_date": ex_date,
        "ex_date_inferred": False,
        "lifecycle": "EXECUTED" if executed else "PLANNED" if planned else lifecycle,
        "affected_share_basis": event.get("affected_share_basis") or UNKNOWN,
        "dilution_status": event.get("dilution_status") or ("DILUTION_POSSIBLE" if planned and event.get("event_type") in {"ISSUANCE", "RIGHTS"} else UNKNOWN),
        "planned_shares_converted_to_executed": False,
        "executed_share_delta": share_delta,
        "valuation_impact_class": event.get("valuation_impact_class") or UNKNOWN,
        "freshness": event.get("freshness") or UNKNOWN,
        "evidence_tier": event.get("evidence_tier") or UNKNOWN,
        "issuer_route_promoted": False,
    }


def qualify_share_basis_for_price_session(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Decide whether a share count may sit under a price session.

    ``market_cap / price`` is a cross-check only. A plan is not issued shares.
    A missing official ex-date keeps continuity blocked. A restated price is not
    the original price when the price basis is unqualified.
    """
    lifecycle = str(evidence.get("lifecycle") or evidence.get("event_status") or UNKNOWN)
    reasons: list[str] = []
    shares = evidence.get("shares")
    if evidence.get("market_cap") is not None and evidence.get("price") is not None and shares is None:
        reasons.append("SHARE_AUTHORITY_NOT_INFERRED_FROM_MARKET_CAP_OVER_PRICE")
    if evidence.get("price_basis") == "ADJUSTED_RETROSPECTIVE":
        reasons.append("RESTATED_PRICE_IS_NOT_ORIGINAL_PRICE")
    if evidence.get("share_continuity_evidence") is not True:
        reasons.append("CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN")
    if lifecycle in _PLANNED_LIFECYCLES or evidence.get("execution_evidence_qualified") is not True:
        reasons.append("PLANNED_OR_UNEXECUTED_ACTION_IS_NOT_SHARES_OUTSTANDING")
    ex_date = evidence.get("ex_date") if evidence.get("ex_date_qualified") is True else None
    effective = evidence.get("effective_date") if evidence.get("effective_date_qualified") is True else None
    if ex_date is None:
        reasons.append("MISSING_EXPLICIT_OFFICIAL_EX_DATE")
    session = str(evidence.get("price_session") or "")[:10]
    if effective and session and str(effective) > session:
        reasons.append("EFFECTIVE_DATE_AFTER_PRICE_SESSION")
    usable = not reasons and lifecycle in _EXECUTED_LIFECYCLES and shares is not None
    return {
        "contract_version": CONTRACT_VERSION,
        "lifecycle": lifecycle,
        "shares": shares if usable else None,
        "share_authority": "QUALIFIED_EFFECTIVE_SHARES" if usable else "BLOCKED",
        "share_continuity": "QUALIFIED" if usable else "BLOCKED",
        "ex_date": ex_date,
        "ex_date_inferred": False,
        "effective_date": effective if usable or "EFFECTIVE_DATE_AFTER_PRICE_SESSION" in reasons else None,
        "planned_shares_converted_to_executed": False,
        "market_cap_over_price_used_as_shares": False,
        "original_price": None if "RESTATED_PRICE_IS_NOT_ORIGINAL_PRICE" in reasons else evidence.get("price"),
        "reason_codes": reasons,
        "is_actionable": False,
    }


def classify_claim(field: Mapping[str, Any] | None) -> str:
    """One claim class for a supplied field. Absence is MISSING, not a fact."""
    if not field:
        return CLAIM_MISSING
    if field.get("conflict") is True:
        return CLAIM_CONFLICT
    if field.get("stale") is True:
        return CLAIM_STALE
    if field.get("proxy") is True:
        return CLAIM_PROXY
    if field.get("warning") is True:
        return CLAIM_DATA_WARNING
    if field.get("inference") is True:
        return CLAIM_INFERENCE
    if field.get("present") is True or field.get("value") is not None:
        return CLAIM_FACT
    return CLAIM_MISSING


def dependent_use_blocked(claim: str, *, use_requires_field: bool) -> bool:
    """Missing or conflicted evidence blocks only uses that require the field."""
    if not use_requires_field:
        return False
    return claim in {CLAIM_MISSING, CLAIM_CONFLICT, CLAIM_STALE}


def classify_coverage_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """One universe member. Low coverage stays visible as its own state."""
    fundamentals = str(row.get("fundamentals") or "NO_EVIDENCE")
    valuation = str(row.get("valuation") or "NO_EVIDENCE")
    corporate_intelligence = str(row.get("corporate_intelligence") or "NO_EVIDENCE")
    corporate_action = str(row.get("corporate_action") or "NOT_RELEVANT")
    specialist = bool(row.get("sector_specialist_required"))
    valuation_state = "QUARANTINED" if valuation == "QUARANTINED" else "USABLE" if valuation == "USABLE" else "UNAVAILABLE"
    return {
        "ticker": row.get("ticker"),
        "fundamentals": fundamentals if fundamentals in {"QUALIFIED_CURRENT", "RETAINED_STALE", "NO_EVIDENCE"} else "NO_EVIDENCE",
        "valuation": valuation_state,
        "corporate_intelligence": corporate_intelligence if corporate_intelligence in {"CURRENT", "HISTORICAL", "NO_EVIDENCE"} else "NO_EVIDENCE",
        "corporate_action": corporate_action if corporate_action in {"RELEVANT", "NOT_RELEVANT"} else "NOT_RELEVANT",
        "sector_specialist_required": specialist,
        "evidence": "NO_EVIDENCE" if fundamentals == "NO_EVIDENCE" and valuation_state == "UNAVAILABLE" and corporate_intelligence == "NO_EVIDENCE" else "SOME_EVIDENCE",
    }


def summarize_coverage(rows: Sequence[Mapping[str, Any]], *, universe_denominator: int | None = None) -> dict[str, Any]:
    classified = [classify_coverage_row(row) for row in rows]
    denominator = universe_denominator if universe_denominator is not None else len(classified)
    counts = Counter()
    for row in classified:
        counts["fundamentals_" + row["fundamentals"]] += 1
        counts["valuation_" + row["valuation"]] += 1
        counts["corporate_intelligence_" + row["corporate_intelligence"]] += 1
        counts["corporate_action_" + row["corporate_action"]] += 1
        if row["sector_specialist_required"]:
            counts["sector_specialist_required"] += 1
        if row["evidence"] == "NO_EVIDENCE":
            counts["no_evidence"] += 1
    missing_from_supply = max(0, denominator - len(classified))
    counts["no_evidence"] += missing_from_supply
    return {
        "contract_version": CONTRACT_VERSION,
        "universe_denominator": denominator,
        "classified_rows": len(classified),
        "unclassified_universe_members": missing_from_supply,
        "counts": dict(sorted(counts.items())),
        "low_coverage_visible": True,
        "authority_effect": "NONE",
    }


# Earnings-basis and quality beside an already-usable P/E TTM method.
PE_TTM_CONTEXT_MEMBER = "pe_ttm_basis_and_earnings_quality"
PE_TTM_CONTEXT_CONTRACT = "pe_ttm_basis_and_earnings_quality/v1"
NON_RECURRING_THRESHOLD_PCT = 10
WEIGHTED_AVERAGE_GAP_THRESHOLD_PCT = 2

COMPONENTS = ("other_income", "disposal_gains", "investment_property_disposal_result",
              "fx_gains", "provision_reversals")
PE_TTM_QUALITY_FIELDS = ("operating_cash_flow", "net_income", "revenue", "total_assets", "receivables", *COMPONENTS)
ASSURANCE = {"audited", "reviewed", "unaudited"}
SCOPES = {"consolidated": "consolidated", "separate": "separate", "standalone": "separate"}
BRIDGE = "official_fy_plus_h1_minus_prior_h1/v2"
OWNER_BRIDGE = "R3b_FY_PREV_PLUS_YTD_CUR_MINUS_YTD_PREV"
METHOD_FIELDS = ("status", "method_id", "value", "tier", "provider", "rights_grant_ids",
                 "earnings_window", "earnings_line", "statement_scope", "reporting_vintage",
                 "restatement_resolution", "knowledge_clock", "knowledge_available_at", "period_age_days",
                 "market_cap_basis", "share_basis", "price_session", "fact_refs", "quality_metrics", "share_flags", "warnings", "normalized_pe")


def _finite_number(value: Any) -> bool:
    return _number(value) is not None


def _day(value: Any) -> str | None:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def _known_by(value: Any, cutoff: str) -> bool:
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return stamp.utcoffset() is not None and stamp <= datetime.fromisoformat(cutoff)
    except ValueError:
        return False


def _fact_refs(rows) -> list[dict]:
    refs = {tuple((key, ref[key]) for key in ("source_sha256", "fact_id", "citation_id")
                  if isinstance(ref.get(key), str) and ref[key])
            for row in rows for ref in row.get("source_fact_refs") or ()}
    return [dict(ref) for ref in sorted(refs) if ref]


def _vintages(rows) -> list[dict]:
    by_identity = {}
    for row in rows:
        assurance = row.get("assurance")
        vintage = {"reporting_period": row.get("reporting_period"),
                   "assurance": assurance if assurance in ASSURANCE else None,
                   "report_date": _day(row.get("report_date")),
                   "vendor_disclosure_date": _day(row.get("vendor_disclosure_date")),
                   "knowledge_available_at": row.get("knowledge_available_at")}
        by_identity[json.dumps(vintage, sort_keys=True)] = vintage
    return list(by_identity[key] for key in sorted(by_identity))


def _measure(value=None, *, reason=None, rows=(), **metadata) -> dict:
    if reason:
        return {"status": "UNAVAILABLE", "reason": reason}
    if isinstance(value, (int, float)) and not isinstance(value, bool) and not _finite_number(value):
        return {"status": "UNAVAILABLE", "reason": "NONFINITE_RESULT"}
    return {"status": "AVAILABLE", "value": value, "fact_refs": _fact_refs(rows), **metadata}


def _one(rows):
    """Use a redundant fact only when its amount and reporting vintage agree."""
    if not rows or any(not _finite_number(r.get("value")) for r in rows) or len({(r["value"], json.dumps(r.get("reporting_vintages"), sort_keys=True))
                         for r in rows}) != 1:
        return None
    return min(rows, key=lambda r: json.dumps(_fact_refs([r]), sort_keys=True))


def _compatible_flow(row, anchor):
    return (row.get("period_start"), row.get("period_end"), row.get("period_semantics"),
            row.get("method"), _vintages(row.get("reporting_vintages") or ())) == (
                anchor.get("period_start"), anchor.get("period_end"), "TTM",
                anchor.get("method"), _vintages(anchor.get("reporting_vintages") or ()))


def quality_metrics(anchor, rows, *, period_components=()) -> dict:
    """Use one scope, currency and scale. Each unavailable operand has its own reason."""
    scope = anchor.get("statement_scope")
    available = {field: [row for row in rows.get(field, ())
                         if scope in SCOPES and row.get("statement_scope") == scope
                         and anchor.get("currency") in {"VND", "USD"} and row.get("currency") == anchor["currency"]
                         and anchor.get("scale") == row.get("scale") == "units"]
                 for field in PE_TTM_QUALITY_FIELDS}
    cfo = _one([row for row in available["operating_cash_flow"] if _compatible_flow(row, anchor)])
    total = _one([row for row in available["net_income"] if _compatible_flow(row, anchor)])
    profit = total if total is not None else anchor
    line = "TOTAL_PROFIT_AFTER_TAX" if total is not None else anchor.get("earnings_line")
    start, end = _day(anchor.get("period_start")), _day(anchor.get("period_end"))
    previous_end = (date.fromisoformat(start) - timedelta(days=1)).isoformat() if start else None

    def balance(metric, day):
        return _one([row for row in available[metric] if day and row.get("period_end") == day
                     and row.get("period_semantics") == "POINT_IN_TIME_BALANCE_SHEET"])

    if cfo is None:
        conversion = _measure(reason="COMPATIBLE_OPERATING_CASH_FLOW_TTM_UNAVAILABLE")
    elif line is None or not _finite_number(profit.get("value")):
        conversion = _measure(reason="COMPATIBLE_NET_PROFIT_TTM_UNAVAILABLE")
    elif profit["value"] == 0:
        conversion = _measure(reason="ZERO_NET_PROFIT_TTM")
    else:
        conversion = _measure(cfo["value"] / profit["value"], rows=(cfo, profit), net_profit_line=line)

    assets_before, assets_after = balance("total_assets", previous_end), balance("total_assets", end)
    if cfo is None or not _finite_number(profit.get("value")) or line is None:
        accruals = _measure(reason="TTM_PROFIT_OR_CASH_FLOW_UNAVAILABLE")
    elif not assets_before or not assets_after:
        accruals = _measure(reason="MATCHED_BEGINNING_AND_ENDING_TOTAL_ASSETS_UNAVAILABLE")
    elif min(assets_before["value"], assets_after["value"]) <= 0:
        accruals = _measure(reason="NONPOSITIVE_TOTAL_ASSETS")
    else:
        mean_assets = assets_before["value"] / 2 + assets_after["value"] / 2
        accruals = _measure((profit["value"] - cfo["value"]) / mean_assets,
                           rows=(profit, cfo, assets_before, assets_after), net_profit_line=line)

    now_receivables, prior_receivables = balance("receivables", end), balance("receivables", previous_end)
    now_revenue = _one([row for row in available["revenue"] if _compatible_flow(row, anchor)])
    prior_start = f"{int(start[:4]) - 1}{start[4:]}" if start else None
    prior_revenue = _one([row for row in available["revenue"] if prior_start and
                          (row.get("period_start"), row.get("period_end"), row.get("period_semantics"),
                           row.get("method")) == (prior_start, previous_end, "TTM", anchor.get("method"))])
    if not now_receivables or not prior_receivables:
        growth = _measure(reason="MATCHED_RECEIVABLES_BALANCES_UNAVAILABLE")
    elif not now_revenue or not prior_revenue:
        growth = _measure(reason="MATCHED_CURRENT_AND_PRIOR_REVENUE_TTM_UNAVAILABLE")
    elif (min(prior_receivables["value"], prior_revenue["value"]) <= 0
          or min(now_receivables["value"], now_revenue["value"]) < 0):
        growth = _measure(reason="INVALID_GROWTH_BASE_OR_CURRENT_VALUE")
    else:
        rec_pct = 100 * (now_receivables["value"] / prior_receivables["value"] - 1)
        rev_pct = 100 * (now_revenue["value"] / prior_revenue["value"] - 1)
        growth = _measure(rec_pct - rev_pct, rows=(now_receivables, prior_receivables, now_revenue, prior_revenue),
                          receivables_growth_pct=rec_pct, revenue_growth_pct=rev_pct, unit="percentage_points")

    pairs = list(period_components)
    if anchor.get("earnings_line") == "PARENT_ATTRIBUTABLE":
        for field in COMPONENTS:
            part = _one([row for row in available[field] if _compatible_flow(row, anchor)])
            if part is not None:
                pairs.append((field, part, anchor))
    screened = []
    for field, part, parent in pairs:
        if not parent["value"]:
            continue
        pct = 100 * part["value"] / abs(parent["value"])
        if _finite_number(pct):
            screened.append({"metric": field, "period_end": parent["period_end"],
                             "reporting_period": parent.get("reporting_period"), "pct_of_abs_parent_pat": pct,
                             "fact_refs": _fact_refs((part, parent))})
    candidates = [item for item in screened if item["pct_of_abs_parent_pat"] > NON_RECURRING_THRESHOLD_PCT]
    nonrecurring = ({"status": "AVAILABLE", "value": bool(candidates), "threshold_pct": NON_RECURRING_THRESHOLD_PCT,
                     "flag": "NON_RECURRING_CANDIDATE" if candidates else None, "screened_lines": screened,
                     "coverage": "RETAINED_MATCHED_LINES_ONLY"}
                    if screened else _measure(reason="MATCHED_GAIN_LINES_AND_NONZERO_PARENT_PAT_UNAVAILABLE"))
    return {"cfo_to_net_profit_ttm": conversion, "accruals_ratio_ttm": accruals,
            "receivables_growth_vs_revenue_growth": growth, "non_recurring_candidate": nonrecurring}


def _official_part(row: Mapping) -> dict:
    return {"value": row["normalized_value"], "currency": row["currency"], "scale": "units",
            **{k: row.get(k) for k in ("period_start", "period_end", "statement_scope", "reporting_period")},
            "document_sha256": row["document_sha256"], "comparative_basis": row.get("comparative_basis"),
            "source_fact_refs": [{"source_sha256": row["document_sha256"], "citation_id": row["citation_id"]}]}


def _same_statement(left, right):
    return all(left.get(key) == right.get(key) for key in (
        "document_sha256", "period_start", "period_end", "statement_scope", "currency", "comparative_basis"))


def ttm_profit(ttm, feature, *, admitted_parent_rows=()):
    """Describe the exact P/E denominator already selected by the valuation engine."""
    refs = feature.get("provider_source_provenance") or ttm.get("provider_source_lineage") or ()
    scopes = feature.get("scope") or [ttm.get("statement_scope")]
    profit = {"value": ttm.get("value"), "method": ttm.get("method"), "input_periods": ttm.get("input_periods"),
              "earnings_line": ttm.get("earnings_attribution"), "statement_scope": scopes[0] if len(scopes) == 1 else None,
              "currency": ttm.get("ttm_currency"), "scale": ttm.get("ttm_scale"), "provider": ttm.get("ttm_provider"),
              "period_start": ttm.get("period_start"), "period_end": ttm.get("period_end"),
              "source_fact_refs": refs}
    if ttm.get("method") != BRIDGE:
        return profit
    by_ref = {(r["reporting_period"], r["document_sha256"], r["citation_id"]): r for r in admitted_parent_rows}
    rows = [by_ref.get((p.get("reporting_period"), p.get("source_sha256"), p.get("citation_id"))) for p in refs]
    if len(rows) != 3 or any(row is None for row in rows):
        return profit
    annual, current, prior = rows
    start = (date.fromisoformat(prior["period_end"]) + timedelta(days=1)).isoformat()
    return {**profit, "period_start": start, "period_end": current["period_end"],
            "operands": [_official_part(row) for row in rows], "knowledge_clock": "RETAINED_ADMISSION_CLOCK",
            "freshness": {"knowledge_available_at": feature.get("knowledge_available_at")},
            "restatement_resolution": "PINNED_FILING_OPERANDS",
            "reporting_vintages": [{"reporting_period": r["reporting_period"],
                                   "assurance": r.get("audit_or_review_status"),
                                   "report_date": r.get("report_date"),
                                   "knowledge_available_at": r.get("knowledge_available_at")} for r in (annual, current, prior)]}


def admit_official_quality_rows(rows, *, cutoff, evidence_root=None, component_is_admitted=None):
    from stocklookup_core.evidence.official_document_qualification import admit_retained_financial_fact

    result = []
    for row in rows:
        field = row.get("canonical_metric")
        if (field not in PE_TTM_QUALITY_FIELDS or row.get("currency") not in {"VND", "USD"}
                or row.get("unit_scale") != 1 or isinstance(row.get("unit_scale"), bool)
                or not _finite_number(row.get("normalized_value"))):
            continue
        if field == "investment_property_disposal_result" and (
                component_is_admitted is None or not component_is_admitted(row)):
            continue
        if admit_retained_financial_fact(row, cutoff=cutoff, evidence_root=evidence_root)["state"] == "ADMITTED":
            result.append(row)
    return result


def _official_quality(anchor, operands, admitted):
    """Build exact companion flows only from the same three D4 statement sets."""
    if not operands:
        return {}, []
    fields = {}
    for field in ("operating_cash_flow", "revenue", "net_income"):
        pool = [_official_part(row) for row in admitted if row["canonical_metric"] == field]
        parts = [_one([row for row in pool if _same_statement(part, row)]) for part in operands]
        if all(parts):
            annual, current, prior = parts
            fields[field] = [{**anchor, "value": annual["value"] + current["value"] - prior["value"],
                              "source_fact_refs": _fact_refs(parts)}]
    for field in ("total_assets", "receivables"):
        fields[field] = [{**_official_part(row), "period_semantics": "POINT_IN_TIME_BALANCE_SHEET"}
                         for row in admitted if row["canonical_metric"] == field
                         and row["document_sha256"] in {r["document_sha256"] for r in operands}]
    # A cash-flow reconciliation adjustment alone never proves a provision reversal.
    pairs = []
    if anchor["earnings_line"] == "PARENT_ATTRIBUTABLE":
        for field in COMPONENTS:
            pool = [_official_part(row) for row in admitted if row["canonical_metric"] == field]
            for parent in operands[:2]:
                part = _one([row for row in pool if _same_statement(row, parent)])
                if part is not None:
                    pairs.append((field, part, parent))
    return fields, pairs


def _share_context(share, *, end, price_session):
    retained = share.get("retained_evidence") or {}
    concept = share.get("share_concept")
    effective = _day(retained.get("effective_at"))
    observed = _day(share.get("observation_date"))
    if concept in {COMMON_OUTSTANDING, "current_common_shares_outstanding"}:
        basis_type = ("CURRENT_OUTSTANDING" if share.get("authoritative_current_market_cap_eligible") else
                      "OUTSTANDING_AT_PERIOD_END" if end and effective == end else "DATED_OUTSTANDING")
    elif concept in {"ISSUED_SHARES", "issued_shares"}:
        basis_type = "ISSUED_SHARES_PROXY"
    elif concept == "weighted_average_basic_shares":
        basis_type = "WEIGHTED_AVERAGE_BASIC"
    else:
        basis_type = None
    as_of = price_session if basis_type == "CURRENT_OUTSTANDING" else effective
    return {"type": basis_type, "concept": concept, "authority": share.get("authority"),
            "as_of": as_of, "observation_date": observed, "source_identity": share.get("source_artifact_identity")}


def share_flags(share, *, end, price_session, cutoff, weighted_average):
    retained = share.get("retained_evidence") or {}
    lineage = retained.get("lineage")
    point = share.get("official_share_observation") or (
        lineage.get("official_common") if isinstance(lineage, Mapping) else None) or {}
    current_proven = (share.get("authoritative_current_market_cap_eligible") is True and
                      retained.get("coverage_through_session") is True and retained.get("as_of_session") == price_session and
                      share.get("share_concept") == COMMON_OUTSTANDING and _finite_number(share.get("value")) and share["value"] > 0)
    end_proven = (end and point.get("qualification_state") == "QUALIFIED" and point.get("identity") == COMMON_OUTSTANDING
                  and point.get("unit") == "shares" and point.get("share_class") == "common_outstanding"
                  and _day(point.get("effective_date")) == end and point.get("citation_id")
                  and _finite_number(point.get("value")) and point["value"] > 0
                  and _known_by(point.get("knowledge_available_at"), cutoff))
    start_ref = point.get("citation_id")
    after = None
    if end_proven and price_session and price_session > end:
        if current_proven:
            after = (price_session, share["value"], share.get("source_artifact_identity"), "CURRENT_OUTSTANDING")
        else:
            # An admitted executed result proves a dated point even if the chain
            # has not reconciled that result through the price session.
            events = [event for event in retained.get("subsequent_qualified_share_changing_events") or ()
                      if event.get("disposition") == "EXECUTED_WITH_RESULTING_SHARES"
                      and (execution := _day(event.get("execution_date"))) and end < execution <= price_session
                      and (known := _day(event.get("known_on"))) and known < cutoff[:10]
                      and event.get("event_id") and _finite_number(event.get("resulting_shares")) and event["resulting_shares"] > 0]
            if events:
                latest = max(event["execution_date"] for event in events)
                day_events = [event for event in events if event["execution_date"] == latest]
                if len({event["resulting_shares"] for event in day_events}) == 1:
                    event = min(day_events, key=lambda item: str(item["event_id"]))
                    after = (latest, event["resulting_shares"], event["event_id"], "EXECUTED_RESULTING_SHARES_POINT")
    if after:
        as_of, count, source, comparison_basis = after
        pct = 100 * (count - point["value"]) / point["value"]
        dilution = _measure(count > point["value"], change_pct=pct, period_end=end, comparison_date=as_of,
                            basis=comparison_basis, source_identities=[start_ref, source])
    else:
        dilution = _measure(reason="COMPARABLE_PERIOD_END_AND_CURRENT_OUTSTANDING_SHARES_UNAVAILABLE")
    if not weighted_average:
        gap = _measure(reason="ADMITTED_WEIGHTED_AVERAGE_BASIC_SHARES_UNAVAILABLE")
    elif (not _finite_number(weighted_average.get("value")) or weighted_average["value"] <= 0
          or not end_proven or weighted_average.get("period_end") != end):
        gap = _measure(reason="MATCHED_PERIOD_END_OUTSTANDING_SHARES_UNAVAILABLE")
    else:
        pct = 100 * abs(weighted_average["value"] - point["value"]) / point["value"]
        gap = _measure(pct, rows=(weighted_average,), flag="WEIGHTED_AVERAGE_OUTSTANDING_GAP" if
                       pct > WEIGHTED_AVERAGE_GAP_THRESHOLD_PCT else None,
                       threshold_pct=WEIGHTED_AVERAGE_GAP_THRESHOLD_PCT, period_end=end,
                       outstanding_citation_id=start_ref)
    return {"dilution_since_period_end": dilution, "weighted_average_vs_outstanding": gap}


def _terms(profit):
    if profit.get("operands"):
        return [{"reporting_period": row["reporting_period"], "coefficient": sign}
                for row, sign in zip(profit["operands"], (1, 1, -1))]
    if profit.get("method") == OWNER_BRIDGE:
        periods = sorted({row["reporting_period"] for row in profit["reporting_vintages"]})
        return [{"reporting_period": period, "coefficient":
                 -1 if period[:4] < profit["period_end"][:4] and not period.endswith("-FY") else 1} for period in periods]
    return [{"reporting_period": period, "coefficient": 1}
            for period in profit.get("quarters_used") or profit.get("input_periods") or
            sorted({row["reporting_period"] for row in profit.get("reporting_vintages", ()) if row.get("reporting_period")})]


def _gap(left, right, *, reason):
    if not _finite_number(left) or not _finite_number(right) or left <= 0 or right <= 0:
        return _measure(reason=reason)
    # Scale first to retain finite arithmetic and compare without a preferred baseline.
    larger = max(left, right)
    ratio = min(left, right) / larger
    return _measure(200 * (1 - ratio) / (1 + ratio))



# One percent accommodates display rounding; it never establishes source authority.
VALUATION_CONSISTENCY_TOLERANCE = 0.01


def explicit_ttm_window(method, profit=None):
    """Use retained period fields only; a bare TTM_SUM is not a window."""
    profit = profit or {}
    start = _day(profit.get("period_start") or method.get("period_start"))
    end = _day(profit.get("period_end") or method.get("period_end"))
    quarters = list(profit.get("quarters_used") or method.get("quarters_used") or
                    profit.get("input_periods") or method.get("input_periods") or [])
    return {"status": "EXPLICIT" if end else "UNAVAILABLE", "start": start, "end": end,
            "quarters_or_input_periods": quarters,
            "reason": None if end else "EXPLICIT_TTM_PERIOD_END_UNAVAILABLE"}


def bind_valuation_consistency(methods, *, candidates=None, share, price, market_cap, session, ticker=None):
    """Describe coherence without changing reported values or choosing a newer tier."""
    pe = methods.get("P/E_TTM")
    if not isinstance(pe, dict):
        return
    pe["warnings"] = non_recurring_research_warnings(ticker, session=session)
    pe["normalized_pe"] = {"status": "UNAVAILABLE", "value": None,
                           "reason": "NO_ADMITTED_TAX_AND_NCI_NORMALIZATION_BRIDGE"}
    profit = next((c["profit"] for c in (candidates or {}).values()
                   if c.get("method") is pe), {})
    pe["earnings_window"] = explicit_ttm_window(pe, profit)
    if pe["earnings_window"]["end"]:
        pe["period_end"] = pe["earnings_window"]["end"]
        pe["period_start"] = pe["earnings_window"]["start"]
    pe["display_label"] = "P/E reported TTM through " + (pe["earnings_window"]["end"] or "UNAVAILABLE")
    eps = methods.get("EPS_TTM_PROXY_CURRENT_SHARES") or {}
    eps_window = explicit_ttm_window(eps)
    if isinstance(eps, dict) and eps:
        eps["earnings_window"] = eps_window
    reasons, missing = [], []
    end, eps_end = pe["earnings_window"]["end"], eps_window["end"]
    if not end or not eps_end:
        missing.append("EXPLICIT_TTM_WINDOW_UNAVAILABLE")
    elif end != eps_end or (pe["earnings_window"]["start"] and eps_window["start"] and
                           pe["earnings_window"]["start"] != eps_window["start"]):
        reasons.append("PE_EPS_TTM_WINDOW_MISMATCH")
    if pe.get("statement_scope") and eps.get("statement_scope") and pe["statement_scope"] != eps["statement_scope"]:
        reasons.append("PE_EPS_STATEMENT_SCOPE_MISMATCH")
    values = [pe.get("value"), eps.get("value"), price.get("value"), market_cap.get("value"), share.get("value")]
    price_gap = cap_gap = None
    if all(_finite_number(v) and v > 0 for v in values):
        pv, ev, close, cap, shares = values
        price_gap = abs(pv * ev / close - 1)
        cap_gap = abs(cap / (close * shares) - 1)
        if not _finite_number(price_gap) or price_gap > VALUATION_CONSISTENCY_TOLERANCE:
            reasons.append("PE_TIMES_EPS_PRICE_MISMATCH")
        if not _finite_number(cap_gap) or cap_gap > VALUATION_CONSISTENCY_TOLERANCE:
            reasons.append("MARKET_CAP_PRICE_SHARE_MISMATCH")
    else:
        missing.append("POSITIVE_PE_EPS_PRICE_CAP_SHARES_REQUIRED")
    if price.get("price_unit") != "vnd_per_share" or price.get("currency") != "VND":
        missing.append("CANONICAL_PRICE_MONETARY_BASIS_UNAVAILABLE")
    cap_basis = market_cap.get("monetary_basis") or {}
    if cap_basis.get("currency") != "VND" or cap_basis.get("multiplier_to_vnd") != 1:
        missing.append("MARKET_CAP_MONETARY_BASIS_UNAVAILABLE")
    if price.get("session") != session:
        missing.append("SAME_SESSION_PRICE_UNAVAILABLE")
    if (share.get("retained_evidence") or {}).get("unit") != "shares":
        missing.append("SHARE_UNIT_UNAVAILABLE")
    # Compare retained share identities, not lane-specific display aliases.
    pe_share = pe.get("share_authority") or pe.get("share_basis")
    eps_share = eps.get("share_authority") or eps.get("share_basis")
    if pe_share == "CURRENT_SHARE_RESEARCH_PROXY":
        pe_share = share.get("authority")
    if pe_share and eps_share and pe_share != eps_share:
        reasons.append("PE_EPS_SHARE_BASIS_MISMATCH")
    elif not pe_share or not eps_share:
        missing.append("PE_EPS_SHARE_BASIS_UNAVAILABLE")
    alternatives = pe.get("basis_alternatives") or []
    for alternative in alternatives:
        alt_end = alternative.get("period_end")
        if end and alt_end and end < alt_end:
            reasons.append("HEADLINE_TTM_WINDOW_OLDER_THAN_PROVIDER_CANDIDATE")
    pe["valuation_consistency"] = {
        "status": "INCONSISTENT" if reasons else "NOT_CHECKABLE" if missing else "COHERENT",
        "coherent_pair": not reasons and not missing, "reason_codes": sorted(set(reasons + missing)),
        "relative_tolerance": VALUATION_CONSISTENCY_TOLERANCE,
        "pe_times_eps_price_relative_gap": price_gap if _finite_number(price_gap) else None,
        "market_cap_price_shares_relative_gap": cap_gap if _finite_number(cap_gap) else None,
        "pe_window": pe["earnings_window"], "eps_window": eps_window,
        "price_session": price.get("session"), "share_basis": share.get("authority"),
        "share_observation_date": share.get("observation_date"),
        "authority_effect": "NONE_REPORTED_VALUES_AND_TIER_PRECEDENCE_UNCHANGED"}


# Research leads are data (config/non_recurring_research_leads.json), not code: any
# ticker may carry them, each only from its available_from_session. They are not
# admitted note facts or adjustment operands; no amount is ever used.
NON_RECURRING_RESEARCH_LEADS_PATH = "config/non_recurring_research_leads.json"


def _research_leads() -> list[dict]:
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / NON_RECURRING_RESEARCH_LEADS_PATH
    try:
        payload = json.loads(path.read_bytes())
    except FileNotFoundError:
        return []
    if payload.get("schema") != "non_recurring_research_leads/v1":
        raise ValueError("NON_RECURRING_RESEARCH_LEADS_SCHEMA_INVALID")
    return [lead for lead in payload.get("leads") or ()
            if isinstance(lead.get("ticker"), str) and _day(lead.get("available_from_session"))
            and isinstance(lead.get("source_pointer"), str) and lead["source_pointer"]]


def non_recurring_research_warnings(ticker, *, session):
    # Never backdate a lead into sessions before it was available.
    day = _day(session)
    if not day:
        return []
    return [{"code": "non_recurring_research_candidate", "source_pointer": lead["source_pointer"],
             "evidence_status": "RESEARCH_CANDIDATE_NOT_ADMITTED", "never_adjust_multiples": True}
            for lead in _research_leads()
            if lead["ticker"] == ticker and day >= _day(lead["available_from_session"])]


def build_pe_ttm_context(candidates, *, ticker, session, share, price, market_cap, official_rows=()):
    if not candidates or not _day(session):
        return None
    cutoff = f"{session}T15:00:00+07:00"
    price_session = _day(price.get("session"))
    methods, inputs = {}, {}
    for key, candidate in sorted(candidates.items()):
        source, profit = candidate["method"], candidate["profit"]
        end, start = _day(profit.get("period_end")), _day(profit.get("period_start"))
        share_basis = _share_context(share, end=end, price_session=price_session)
        rows, period_components = candidate.get("quality_rows") or {}, ()
        operands = profit.get("operands") or ()
        if operands:
            rows, period_components = _official_quality(profit, operands, official_rows)
        weighted = candidate.get("weighted_average")
        grants = sorted({gid for row in (profit, weighted or {}, *[r for group in rows.values() for r in group])
                         for gid in row.get("rights_grant_ids") or ()})
        methods[key] = {"status": "RESEARCH_USABLE", "method_id": key, "value": source["value"],
                        "tier": source.get("tier") or source.get("evidence_tier"), "provider": profit.get("provider"),
                        "rights_grant_ids": grants,
                        "earnings_window": {"method": profit.get("method"), "start": start, "end": end,
                                            "operands": _terms(profit)},
                        "earnings_line": profit.get("earnings_line"), "statement_scope": SCOPES.get(profit.get("statement_scope")),
                        "reporting_vintage": _vintages(profit.get("reporting_vintages") or ()),
                        "restatement_resolution": profit.get("restatement_resolution"),
                        "knowledge_clock": profit.get("knowledge_clock"),
                        "knowledge_available_at": (profit.get("freshness") or {}).get("knowledge_available_at"),
                        "period_age_days": (date.fromisoformat(session) - date.fromisoformat(end)).days if end else None,
                        "market_cap_basis": {"formula": "SESSION_CLOSE_X_SHARE_BASIS",
                                             "price_source_identity": price.get("source_snapshot_identity"),
                                             "currency": (market_cap.get("monetary_basis") or {}).get("currency"),
                                             "scale": (market_cap.get("monetary_basis") or {}).get("native_scale")},
                        "share_basis": share_basis, "price_session": price_session, "fact_refs": _fact_refs((profit,)),
                        "quality_metrics": quality_metrics(profit, rows, period_components=period_components),
                        "warnings": non_recurring_research_warnings(ticker, session=session),
                        "normalized_pe": {"status": "UNAVAILABLE", "value": None,
                                          "reason": "NO_ADMITTED_TAX_AND_NCI_NORMALIZATION_BRIDGE"},
                        "share_flags": share_flags(share, end=end, price_session=price_session, cutoff=cutoff,
                                                   weighted_average=weighted)}
        inputs[key] = profit
    comparisons = []
    for left, right in combinations(methods, 2):
        first, second = methods[left], methods[right]
        left_profit, right_profit = inputs[left], inputs[right]
        comparable = (left_profit.get("currency") in {"VND", "USD"} and
                      left_profit.get("currency") == right_profit.get("currency") and
                      left_profit.get("scale") == right_profit.get("scale") == "units")
        differences = [field for field in ("earnings_window", "earnings_line", "statement_scope",
                       "reporting_vintage", "restatement_resolution", "knowledge_clock",
                       "market_cap_basis", "share_basis", "price_session") if first[field] != second[field]]
        # Both P/E lanes consume the same K2 market-cap input. The retained share
        # count only describes that operand, even when it is a dated issued proxy.
        share_count = share.get("value") if (share.get("retained_evidence") or {}).get("unit") == "shares" else None
        comparisons.append({"methods": [left, right], "basis_differences": differences,
                            "earnings_gap_pct": _gap(left_profit.get("value") if comparable else None, right_profit.get("value"),
                                                     reason="COMPATIBLE_EARNINGS_AMOUNTS_UNAVAILABLE"),
                            "share_gap_pct": _gap(share_count, share_count, reason="VALUATION_SHARE_OPERANDS_UNAVAILABLE")})
    return {"contract_version": PE_TTM_CONTEXT_CONTRACT, "status": "AVAILABLE", "ticker": ticker, "session": session,
            "methods": methods, "comparisons": comparisons,
            "assessment_limits": {
                "cycle_position": "UNKNOWN", "accounting_policy_changes": "UNKNOWN",
                "restatement_consistency": "UNKNOWN", "recurring_earnings": "UNKNOWN",
                "reason": "ADMITTED_LINE_METRICS_DO_NOT_ESTABLISH_NOTE_LEVEL_OR_THROUGH_CYCLE_CONCLUSIONS",
                "normalized_earnings": "UNAVAILABLE_NO_EVIDENCE_BOUND_TAX_AND_NCI_ADJUSTMENT",
            }, "is_actionable": False, "historical_pit_eligible": False}


def project_pe_ttm_context(block, *, surface, rights):
    """Publish status only or a grant-checked, derived-only private context."""
    if surface == "PUBLIC_DASHBOARD":
        return {"status": "AVAILABLE" if block.get("status") == "AVAILABLE" else "UNAVAILABLE",
                "distribution_status": "STATUS_ONLY"}
    if (block.get("contract_version") != PE_TTM_CONTEXT_CONTRACT or not isinstance(block.get("methods"), Mapping)
            or not isinstance(block.get("comparisons"), list) or contains_raw_export(block)):
        return {"status": "UNAVAILABLE", "reason": "PE_TTM_CONTEXT_UNQUALIFIED"}
    grants = {g.get("grant_id"): g for g in rights.get("grants") or ()}
    methods = {}
    for name, method in block["methods"].items():
        if not isinstance(method, Mapping):
            continue
        ids = method.get("rights_grant_ids") or []
        if ((surface == "PRIVATE_AI_HANDOFF" and
             (name == "D3_ALGOLAB_OWNER" or method.get("provider") == "AlgolabOwner"))
                or (method.get("tier") == "PROVIDER_RESEARCH" and not ids)
                or (contains_vietstock(method) and OWNER_GRANT not in ids)
                or any(grants.get(gid, {}).get("status") != "REVIEWED_ALLOWED" or
                       (grants[gid].get("surfaces") or {}).get(surface) != "ALLOWED" for gid in ids)):
            methods[name] = {"status": "UNAVAILABLE", "reason": "DERIVED_RESEARCH_RIGHTS_UNAVAILABLE"}
        else:
            methods[name] = {field: method[field] for field in METHOD_FIELDS if field in method}
    result = {field: block.get(field) for field in ("contract_version", "status", "ticker", "session")}
    result.update(is_actionable=False, historical_pit_eligible=False)
    result["assessment_limits"] = {
        "cycle_position": "UNKNOWN", "accounting_policy_changes": "UNKNOWN",
        "restatement_consistency": "UNKNOWN", "recurring_earnings": "UNKNOWN",
        "normalized_earnings": "UNAVAILABLE_NO_EVIDENCE_BOUND_TAX_AND_NCI_ADJUSTMENT",
    }
    result["methods"] = methods
    result["comparisons"] = [{key: row[key] for key in ("methods", "basis_differences", "earnings_gap_pct", "share_gap_pct")
                             if key in row}
                             for row in block["comparisons"] if isinstance(row, Mapping)
                             and isinstance(row.get("methods"), list) and len(row["methods"]) == 2
                             and all(methods.get(name, {}).get("status") == "RESEARCH_USABLE" for name in row["methods"])]
    return result


def pe_ttm_handoff_context(artifact, *, raw_valuation, session):
    """Select the session's K6 contexts using the operation's sealed K2 input."""
    raw = raw_valuation or {}
    raw_identity = raw.get("artifact_identity")
    identity = artifact.get("artifact_identity")
    if (artifact.get("contract_version") != "current_research_valuation_context/v1"
            or not identity or not raw_identity or artifact.get("source_valuation_identity") != raw_identity
            or raw.get("valuation_session") != session):
        return None
    records = {}
    for ticker, valuation in (artifact.get("records") or {}).items():
        block = valuation.get(PE_TTM_CONTEXT_MEMBER)
        if (isinstance(block, Mapping) and block.get("contract_version") == PE_TTM_CONTEXT_CONTRACT
                and block.get("ticker") == ticker and block.get("session") == session):
            records[ticker] = block
    return {"source_evaluated_valuation_identity": identity, "records": records} if records else None
