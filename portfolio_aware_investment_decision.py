"""Portfolio-Aware Decision And Risk Sizing (PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1).

Joins a private, local-only portfolio state (`private_portfolio_context.py`'s
``portfolio_snapshot/v1``, which itself embeds an ``account_snapshot/v1`` and an
already owner/system-default-resolved ``portfolio_policy/v1``) against a finished
``integrated_investment_decision_product/v1`` per-ticker record, and emits a
``portfolio_aware_investment_decision/v1`` record.

Guiding boundary (unchanged from `integrated_investment_decision_product.py`'s own
Guiding Principle 5): security attractiveness stays strictly separate from portfolio
fit. This module never mutates ``research_action_posture``, never invents a stop
price, never emits a forced-liquidation instruction, and never fabricates a
positive expected utility for new margin. See
``docs/portfolio_aware_decision_and_risk_contract.md`` for the full design
rationale, taxonomy, and worked examples.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Mapping, Sequence

CONTRACT_VERSION = "portfolio_aware_investment_decision/v1"
PORTFOLIO_STATE_CONTRACT = "portfolio_state/v1"
MILESTONE = "PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1"

POSITION_STATES = frozenset({"NOT_HELD", "HELD", "HELD_ABOVE_POLICY_CAP", "EXCLUDED_INACTIVE"})
POSITION_LANES = frozenset({"CORE", "TACTICAL", "UNSPECIFIED"})
ADD_ELIGIBLE_POSTURES = frozenset({"INITIATE_ON_BREAKOUT", "ACCUMULATE_ON_RETEST"})
AVOID_LIKE_POSTURES = frozenset({"AVOID", "REDUCE"})

PORTFOLIO_ACTION_RESEARCH_STATES = frozenset({
    "NOT_EVALUATED",
    "EXCLUDED_FROM_ACTIVE_PORTFOLIO",
    "INSUFFICIENT_FOR_PORTFOLIO_DECISION",
    "OVER_LIMIT_REVIEW",
    "HOLD_EXISTING_NO_ACTION",
    "AVOID_NO_PORTFOLIO_ACTION",
    "NO_ADD",
    "ADD_ELIGIBLE_SIZING_UNAVAILABLE",
    "ADD_WITHIN_RISK_CEILING",
})

# First-match-wins priority for `binding_constraint`. MARGIN_DEBT is deliberately
# never a binding_constraint value in V1: an existing margin-debt breach is a
# standing portfolio-risk fact (reported via `margin_debt_constraint`) but does not
# by itself block a specific new *cash*-funded add -- it would conflate an
# unrelated funding source with this ticker's own risk-policy eligibility.
BINDING_CONSTRAINT_PRIORITY = ("RISK_BUDGET", "SINGLE_POSITION", "SECTOR", "GROSS_EXPOSURE", "CASH_RESERVE")

NEW_MARGIN_ECONOMIC_STATES = frozenset({
    "NOT_APPLICABLE_NO_MARGIN_CAPACITY",
    "UNQUALIFIED_NO_RATE_BASIS",
    "RATE_EXCEEDS_POLICY_NOT_JUSTIFIED",
    "UNQUALIFIED_NO_REWARD_BASIS",
})

_EPS = 1e-9


# ── Canonical identity ────────────────────────────────────────────────────────

def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


_IDENTITY_EXCLUDED = {"artifact_sha256", "artifact_identity", "requested_at"}


def content_identity(payload: Mapping[str, Any]) -> dict[str, str]:
    body = {key: value for key, value in payload.items() if key not in _IDENTITY_EXCLUDED}
    digest = _sha256(body)
    return {"artifact_sha256": digest, "artifact_identity": f"{CONTRACT_VERSION}:{digest}"}


def _identity(kind: str, payload: Mapping[str, Any]) -> dict[str, str]:
    body = {key: value for key, value in payload.items() if key not in _IDENTITY_EXCLUDED}
    digest = _sha256(body)
    return {"artifact_sha256": digest, "artifact_identity": f"{kind}:{digest}"}


def _decision_identity(record: Mapping[str, Any]) -> str:
    fields = {
        "ticker": record.get("ticker"),
        "as_of_session": record.get("as_of_session"),
        "policy_version": "v1",
        "security_research_action_posture": record.get("security_research_action_posture"),
        "portfolio_action_research": record.get("portfolio_action_research"),
        "position_state": record.get("position_state"),
        "position_lane": record.get("position_lane"),
        "portfolio_risk_quantity_ceiling": record.get("portfolio_risk_quantity_ceiling"),
        "binding_constraint": record.get("binding_constraint"),
        "evidence_lineage": record.get("evidence_lineage"),
    }
    return f"portfolio_decision:{record.get('ticker')}:{_sha256(fields)[:16]}"


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ── Portfolio state derivation (PRIVATE PORTFOLIO STATE box) ──────────────────

def _resolve_lane_context(current_quantity: float, lanes_input: Mapping[str, Any]) -> tuple[dict[str, float], str]:
    if not lanes_input:
        return ({"UNSPECIFIED": current_quantity} if current_quantity else {}), "NO_LANE_INPUT_ALL_UNSPECIFIED"
    lanes: dict[str, float] = {}
    total = 0.0
    for lane, qty in lanes_input.items():
        lane_name = str(lane).upper()
        if lane_name not in POSITION_LANES:
            continue
        value = _num(qty) or 0.0
        lanes[lane_name] = lanes.get(lane_name, 0.0) + value
        total += value
    remainder = round(current_quantity - total, 6)
    if remainder > 1e-6:
        lanes["UNSPECIFIED"] = lanes.get("UNSPECIFIED", 0.0) + remainder
        return lanes, "PARTIAL_OR_INCONSISTENT"
    if remainder < -1e-6:
        return lanes, "PARTIAL_OR_INCONSISTENT"
    return lanes, "RECONCILED"


def derive_portfolio_state(
    *,
    portfolio_snapshot: Mapping[str, Any] | None,
    prices: Mapping[str, Any] | None = None,
    sector_by_ticker: Mapping[str, Any] | None = None,
    position_lanes: Mapping[str, Mapping[str, Any]] | None = None,
    excluded_tickers: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Read-only projection of a private ``portfolio_snapshot/v1`` into decision-ready state.

    ``portfolio_snapshot`` is never mutated and never re-derived; every value below
    is read straight from its ``positions`` / ``account_snapshot`` / ``portfolio_policy``
    sub-contracts. A missing or not-yet-imported snapshot (the honest
    ``OWNER_INPUT_NOT_PRESENT`` case) returns ``status: "NOT_PROVIDED"`` rather than
    raising, so a caller with no real workbook still gets a well-formed state.
    """
    prices_map = {str(ticker).upper(): _num(value) for ticker, value in (prices or {}).items()}
    sectors = {str(ticker).upper(): sector for ticker, sector in (sector_by_ticker or {}).items()}
    lanes_by_ticker = position_lanes or {}
    excluded = {str(ticker).upper() for ticker in (excluded_tickers or [])}

    if not isinstance(portfolio_snapshot, Mapping) or "positions" not in portfolio_snapshot:
        return {
            "schema_version": "portfolio_state_v1",
            "contract_version": PORTFOLIO_STATE_CONTRACT,
            "status": "NOT_PROVIDED",
            "reason": "PRIVATE_PORTFOLIO_STATE_NOT_PROVIDED",
            "as_of_date": None,
            "positions": {},
            "prices": prices_map,
            "sector_by_ticker": sectors,
            "effective_nav": None,
            "nav_basis": "UNAVAILABLE",
            "nav_reconciliation": None,
            "cash_available": None,
            "cash_reserved": None,
            "margin_debt": None,
            "margin_available_minimum": None,
            "margin_available_maximum": None,
            "annual_margin_rate_percent": None,
            "effective_policy": {},
            "sector_weights": {},
            "gross_exposure_weight": None,
            "source_identities": {"portfolio_snapshot_identity": None},
        }

    account_fields = ((portfolio_snapshot.get("account_snapshot") or {}).get("fields")) or {}
    policy = portfolio_snapshot.get("portfolio_policy") or {}
    effective_policy = {key: _num(value) for key, value in (policy.get("effective_fields") or {}).items()}

    cash_available = _num(account_fields.get("cash_available"))
    cash_reserved = _num(account_fields.get("cash_reserved"))
    margin_debt = _num(account_fields.get("margin_debt"))
    margin_min = _num(account_fields.get("margin_available_minimum"))
    margin_max = _num(account_fields.get("margin_available_maximum"))
    annual_margin_rate_percent = _num(account_fields.get("annual_margin_rate_percent"))
    broker_nav = _num(account_fields.get("net_asset_value"))

    positions: dict[str, dict[str, Any]] = {}
    priced_market_value_sum = 0.0
    for row in portfolio_snapshot.get("positions") or []:
        ticker = str(row.get("ticker") or "").upper()
        if not ticker:
            continue
        quantity = _num(row.get("current_quantity")) or 0.0
        price = prices_map.get(ticker)
        market_value = quantity * price if price is not None else None
        if market_value is not None:
            priced_market_value_sum += market_value
        lane_context, lane_reconciliation = _resolve_lane_context(quantity, lanes_by_ticker.get(ticker) or {})
        positions[ticker] = {
            "ticker": ticker,
            "current_quantity": quantity,
            "current_price": price,
            "current_market_value": market_value,
            "cost_basis_per_share": _num(row.get("current_position_cost_basis_per_share")),
            "sector": sectors.get(ticker),
            "is_active": ticker not in excluded,
            "existing_position_lane_context": lane_context,
            "lane_reconciliation": lane_reconciliation,
        }

    computed_nav = (cash_available + priced_market_value_sum - (margin_debt or 0.0)) if cash_available is not None else None
    if broker_nav is not None:
        effective_nav, nav_basis = broker_nav, "NAV_BROKER_REPORTED"
    elif computed_nav is not None:
        effective_nav, nav_basis = computed_nav, "NAV_COMPUTED_FROM_CASH_AND_MARKED_POSITIONS"
    else:
        effective_nav, nav_basis = None, "UNAVAILABLE"

    nav_reconciliation = None
    if broker_nav is not None and computed_nav is not None:
        diff = abs(broker_nav - computed_nav)
        relative = (diff / broker_nav) if broker_nav else None
        nav_reconciliation = {
            "broker_nav": broker_nav, "computed_nav": computed_nav,
            "absolute_difference": diff, "relative_difference": relative,
            "status": "RECONCILED" if (relative is not None and relative <= 0.01) else "WARNING",
        }

    sector_weights: dict[str, float] = {}
    for pos in positions.values():
        if not pos["is_active"] or pos["current_market_value"] is None or not effective_nav:
            pos["current_weight"] = None
            pos["current_weight_status"] = "UNAVAILABLE_NO_PRICE_OR_NAV" if pos["is_active"] else "EXCLUDED_INACTIVE"
            continue
        weight = pos["current_market_value"] / effective_nav
        pos["current_weight"] = weight
        pos["current_weight_status"] = "AVAILABLE"
        if pos["sector"]:
            sector_weights[pos["sector"]] = sector_weights.get(pos["sector"], 0.0) + weight

    gross_exposure_weight = None
    if effective_nav:
        gross_exposure_weight = sum(
            (pos["current_market_value"] or 0.0) for pos in positions.values() if pos["is_active"]
        ) / effective_nav

    return {
        "schema_version": "portfolio_state_v1",
        "contract_version": PORTFOLIO_STATE_CONTRACT,
        "status": "AVAILABLE",
        "as_of_date": portfolio_snapshot.get("snapshot_as_of_date"),
        "positions": positions,
        "prices": prices_map,
        "sector_by_ticker": sectors,
        "effective_nav": effective_nav,
        "nav_basis": nav_basis,
        "nav_reconciliation": nav_reconciliation,
        "cash_available": cash_available,
        "cash_reserved": cash_reserved,
        "margin_debt": margin_debt,
        "margin_available_minimum": margin_min,
        "margin_available_maximum": margin_max,
        "annual_margin_rate_percent": annual_margin_rate_percent,
        "effective_policy": effective_policy,
        "sector_weights": sector_weights,
        "gross_exposure_weight": gross_exposure_weight,
        "source_identities": {"portfolio_snapshot_identity": portfolio_snapshot.get("artifact_identity")},
    }


# ── Constraint evaluation ──────────────────────────────────────────────────────

def _weight_constraint(*, observed_weight: float | None, limit: float | None, effective_nav: float | None, entry_price: float | None) -> dict[str, Any]:
    if limit is None or observed_weight is None or not effective_nav:
        return {"status": "UNAVAILABLE", "observed_weight": observed_weight, "limit": limit,
                "remaining_weight": None, "remaining_notional": None, "remaining_quantity": None}
    remaining_weight = max(0.0, limit - observed_weight)
    remaining_notional = remaining_weight * effective_nav
    remaining_quantity = math.floor(remaining_notional / entry_price) if entry_price and entry_price > 0 else None
    if observed_weight > limit + _EPS:
        status = "LIMIT_BREACH"
    elif observed_weight >= limit - _EPS:
        status = "AT_LIMIT"
    else:
        status = "WITHIN_LIMIT"
    return {"status": status, "observed_weight": observed_weight, "limit": limit,
            "remaining_weight": remaining_weight, "remaining_notional": remaining_notional,
            "remaining_quantity": remaining_quantity}


def _floor_amount_constraint(*, observed_amount: float | None, floor_fraction: float | None, effective_nav: float | None) -> dict[str, Any]:
    """Breach when ``observed_amount`` falls below ``floor_fraction * effective_nav`` (cash reserve)."""
    if floor_fraction is None or observed_amount is None or not effective_nav:
        return {"status": "UNAVAILABLE", "observed_amount": observed_amount, "limit_amount": None, "remaining_amount": None}
    limit_amount = floor_fraction * effective_nav
    remaining_amount = observed_amount - limit_amount
    if observed_amount < limit_amount - _EPS:
        status = "LIMIT_BREACH"
    elif observed_amount <= limit_amount + _EPS:
        status = "AT_LIMIT"
    else:
        status = "WITHIN_LIMIT"
    return {"status": status, "observed_amount": observed_amount, "limit_amount": limit_amount, "remaining_amount": remaining_amount}


def _ceiling_amount_constraint(*, observed_amount: float | None, cap_fraction: float | None, effective_nav: float | None) -> dict[str, Any]:
    """Breach when ``observed_amount`` exceeds ``cap_fraction * effective_nav`` (margin debt)."""
    if cap_fraction is None or observed_amount is None or not effective_nav:
        return {"status": "UNAVAILABLE", "observed_amount": observed_amount, "limit_amount": None, "remaining_amount": None}
    limit_amount = cap_fraction * effective_nav
    remaining_amount = max(0.0, limit_amount - observed_amount)
    if observed_amount > limit_amount + _EPS:
        status = "LIMIT_BREACH"
    elif observed_amount >= limit_amount - _EPS:
        status = "AT_LIMIT"
    else:
        status = "WITHIN_LIMIT"
    return {"status": status, "observed_amount": observed_amount, "limit_amount": limit_amount, "remaining_amount": remaining_amount}


# ── Risk sizing ─────────────────────────────────────────────────────────────

def _compute_risk_sizing(*, entry_price: float | None, invalidation_price: float | None, effective_nav: float | None, risk_budget_fraction: float | None) -> dict[str, Any]:
    if invalidation_price is None:
        return {"status": "UNAVAILABLE_MISSING_INVALIDATION", "per_share_downside": None, "risk_budget_amount": None, "risk_budget_quantity": None}
    if entry_price is None:
        return {"status": "UNAVAILABLE_MISSING_ENTRY_PRICE", "per_share_downside": None, "risk_budget_amount": None, "risk_budget_quantity": None}
    if not effective_nav:
        return {"status": "UNAVAILABLE_MISSING_NAV", "per_share_downside": None, "risk_budget_amount": None, "risk_budget_quantity": None}
    if risk_budget_fraction is None:
        return {"status": "UNAVAILABLE_MISSING_RISK_BUDGET_POLICY", "per_share_downside": None, "risk_budget_amount": None, "risk_budget_quantity": None}
    per_share_downside = abs(entry_price - invalidation_price)
    if per_share_downside <= 0:
        return {"status": "UNAVAILABLE_DEGENERATE_DOWNSIDE", "per_share_downside": 0.0, "risk_budget_amount": None, "risk_budget_quantity": None}
    risk_budget_amount = effective_nav * risk_budget_fraction
    risk_budget_quantity = max(0, math.floor(risk_budget_amount / per_share_downside))
    return {"status": "AVAILABLE", "per_share_downside": per_share_downside,
            "risk_budget_amount": risk_budget_amount, "risk_budget_quantity": risk_budget_quantity}


def _evaluate_margin_economics(*, margin_capacity_maximum: float | None, annual_margin_rate_percent: float | None, max_margin_rate_policy: float | None) -> str:
    if not margin_capacity_maximum or margin_capacity_maximum <= 0:
        return "NOT_APPLICABLE_NO_MARGIN_CAPACITY"
    if annual_margin_rate_percent is None:
        return "UNQUALIFIED_NO_RATE_BASIS"
    if max_margin_rate_policy is not None and annual_margin_rate_percent > max_margin_rate_policy + _EPS:
        return "RATE_EXCEEDS_POLICY_NOT_JUSTIFIED"
    # Capacity exists and the rate (if known) is within policy, but nothing upstream
    # in this repository supplies a qualified numeric reward/upside basis to compare
    # against financing cost -- see docs/portfolio_aware_decision_and_risk_contract.md.
    return "UNQUALIFIED_NO_REWARD_BASIS"


# ── Portfolio action research decision ─────────────────────────────────────────

def _decide_portfolio_action_research(
    *, posture: str, position_state: str, add_eligible: bool,
    single_constraint: Mapping[str, Any], sector_constraint: Mapping[str, Any], gross_constraint: Mapping[str, Any],
    cash_reserve_constraint: Mapping[str, Any], risk_sizing: Mapping[str, Any],
    portfolio_risk_quantity_ceiling: int | None, tightest_name: str | None,
) -> tuple[str, str, str]:
    if position_state == "EXCLUDED_INACTIVE":
        return "EXCLUDED_FROM_ACTIVE_PORTFOLIO", "NOT_APPLICABLE", "NONE"
    if posture == "INSUFFICIENT_CURRENT_RESEARCH":
        return "INSUFFICIENT_FOR_PORTFOLIO_DECISION", "NOT_APPLICABLE", "NONE"

    if not add_eligible:
        if position_state in ("HELD", "HELD_ABOVE_POLICY_CAP"):
            if position_state == "HELD_ABOVE_POLICY_CAP":
                return "OVER_LIMIT_REVIEW", "NOT_APPLICABLE", "SINGLE_POSITION"
            return "HOLD_EXISTING_NO_ACTION", "NOT_APPLICABLE", "NONE"
        if posture in AVOID_LIKE_POSTURES:
            return "AVOID_NO_PORTFOLIO_ACTION", "NOT_APPLICABLE", "NONE"
        return "NO_ADD", "NOT_APPLICABLE", "NONE"

    # Add-eligible posture (INITIATE_ON_BREAKOUT / ACCUMULATE_ON_RETEST) from here.
    if position_state == "HELD_ABOVE_POLICY_CAP":
        return "OVER_LIMIT_REVIEW", "BLOCKED_BY_CONSTRAINT", "SINGLE_POSITION"

    breached: list[str] = []
    if single_constraint.get("status") == "LIMIT_BREACH":
        breached.append("SINGLE_POSITION")
    if sector_constraint.get("status") == "LIMIT_BREACH":
        breached.append("SECTOR")
    if gross_constraint.get("status") == "LIMIT_BREACH":
        breached.append("GROSS_EXPOSURE")
    if cash_reserve_constraint.get("status") == "LIMIT_BREACH":
        breached.append("CASH_RESERVE")
    if risk_sizing.get("status") == "AVAILABLE" and (risk_sizing.get("risk_budget_quantity") or 0) <= 0:
        breached.append("RISK_BUDGET")
    if breached:
        binding = next(name for name in BINDING_CONSTRAINT_PRIORITY if name in breached)
        return "NO_ADD", "BLOCKED_BY_CONSTRAINT", binding

    if risk_sizing.get("status") != "AVAILABLE":
        return "ADD_ELIGIBLE_SIZING_UNAVAILABLE", "SIZING_UNAVAILABLE", "NONE"

    if portfolio_risk_quantity_ceiling is not None and portfolio_risk_quantity_ceiling <= 0:
        binding = tightest_name if tightest_name in BINDING_CONSTRAINT_PRIORITY else "RISK_BUDGET"
        return "NO_ADD", "BLOCKED_BY_CONSTRAINT", binding

    return "ADD_WITHIN_RISK_CEILING", "ELIGIBLE_TO_SIZE", "NONE"


# ── Narrative (deterministic, template-based -- no invented facts) ────────────

def _build_narrative(
    *, posture: str, position_state: str, single_constraint: Mapping[str, Any], sector_constraint: Mapping[str, Any],
    gross_constraint: Mapping[str, Any], cash_reserve_constraint: Mapping[str, Any], margin_debt_constraint: Mapping[str, Any],
    risk_sizing: Mapping[str, Any], entry_basis: str, security_decision: Mapping[str, Any],
) -> tuple[list[str], list[str], list[str], list[str]]:
    support: list[str] = []
    counter: list[str] = []
    uncertainties: list[str] = []
    would_change: list[str] = []

    if posture in ADD_ELIGIBLE_POSTURES:
        support.append(f"SECURITY_POSTURE_ADD_ELIGIBLE:{posture}")

    if single_constraint.get("status") == "WITHIN_LIMIT":
        support.append("SINGLE_POSITION_CAPACITY_AVAILABLE")
    elif single_constraint.get("status") == "LIMIT_BREACH":
        counter.append("SINGLE_POSITION_CAP_BREACHED")
        would_change.append("Single-position weight dropping back under the policy cap would clear this constraint.")

    if sector_constraint.get("status") == "UNCONSTRAINED":
        uncertainties.append("SECTOR_MAP_OR_POLICY_UNAVAILABLE")
        would_change.append("A governed sector mapping and a sector policy cap would allow the sector constraint to be evaluated.")
    elif sector_constraint.get("status") == "LIMIT_BREACH":
        counter.append("SECTOR_CAP_BREACHED")
        would_change.append("Sector weight dropping back under the policy cap would clear this constraint.")
    elif sector_constraint.get("status") == "WITHIN_LIMIT":
        support.append("SECTOR_CAPACITY_AVAILABLE")

    if gross_constraint.get("status") == "LIMIT_BREACH":
        counter.append("GROSS_EXPOSURE_CAP_BREACHED")
        would_change.append("Gross exposure dropping back under the policy cap would clear this constraint.")
    elif gross_constraint.get("status") == "WITHIN_LIMIT":
        support.append("GROSS_EXPOSURE_CAPACITY_AVAILABLE")

    if cash_reserve_constraint.get("status") == "LIMIT_BREACH":
        counter.append("CASH_RESERVE_ALREADY_BELOW_POLICY_FLOOR")
        would_change.append("Cash available rising back above the minimum reserve floor would clear this constraint.")
    elif cash_reserve_constraint.get("status") == "WITHIN_LIMIT":
        support.append("CASH_RESERVE_WITHIN_LIMIT")

    if margin_debt_constraint.get("status") == "LIMIT_BREACH":
        uncertainties.append("MARGIN_DEBT_ALREADY_ABOVE_POLICY_CAP")

    sizing_status = risk_sizing.get("status")
    if sizing_status == "UNAVAILABLE_MISSING_INVALIDATION":
        counter.append("INVALIDATION_LEVEL_MISSING")
        would_change.append("A structural invalidation level from the security decision would make risk-based sizing computable.")
    elif sizing_status == "UNAVAILABLE_MISSING_ENTRY_PRICE":
        counter.append("ENTRY_REFERENCE_PRICE_MISSING")
        would_change.append("A trigger level or current market price would make risk-based sizing computable.")
    elif sizing_status == "UNAVAILABLE_MISSING_NAV":
        uncertainties.append("EFFECTIVE_NAV_UNAVAILABLE")
        would_change.append("A broker-reported NAV, or priced positions plus cash, would make sizing and weight checks computable.")
    elif sizing_status == "UNAVAILABLE_DEGENERATE_DOWNSIDE":
        uncertainties.append("ENTRY_PRICE_EQUALS_INVALIDATION_PRICE")
    elif sizing_status == "UNAVAILABLE_MISSING_RISK_BUDGET_POLICY":
        uncertainties.append("RISK_BUDGET_POLICY_FIELD_UNAVAILABLE")

    if entry_basis == "CURRENT_MARKET_PRICE_FALLBACK":
        uncertainties.append("ENTRY_REFERENCE_PRICE_IS_CURRENT_MARKET_PRICE_NOT_A_TRIGGER_LEVEL")
    elif entry_basis == "UNAVAILABLE":
        uncertainties.append("ENTRY_REFERENCE_PRICE_UNAVAILABLE")

    if position_state == "HELD_ABOVE_POLICY_CAP":
        counter.append("EXISTING_POSITION_ABOVE_SINGLE_POSITION_CAP")
        would_change.append("This is a review flag, not a sell instruction; NAV growth or weight reduction elsewhere would clear it.")

    counter.extend(f"SECURITY_LEVEL:{item}" for item in (security_decision.get("counter_thesis") or [])[:5])

    dedupe = lambda items: list(dict.fromkeys(items))
    return dedupe(support), dedupe(counter), dedupe(uncertainties), dedupe(would_change)


# ── Per-ticker builder ─────────────────────────────────────────────────────────

_UNAVAILABLE_WEIGHT_CONSTRAINT = {"status": "UNAVAILABLE", "observed_weight": None, "limit": None,
                                  "remaining_weight": None, "remaining_notional": None, "remaining_quantity": None}
_UNAVAILABLE_AMOUNT_CONSTRAINT = {"status": "UNAVAILABLE", "observed_amount": None, "limit_amount": None, "remaining_amount": None}
_AUTHORITY_BOUNDARY = {
    "is_actionable": False,
    "security_attractiveness_separate_from_portfolio_fit": True,
    "no_forced_liquidation": True,
    "no_execution_authority": True,
    "no_fabricated_stop_price": True,
    "no_fabricated_margin_justification": True,
}


def _not_evaluated_record(*, ticker: str, security_decision: Mapping[str, Any], posture: str, position_lane: str | None) -> dict[str, Any]:
    trigger = security_decision.get("trigger") or {}
    invalidation = security_decision.get("invalidation") or {}
    trigger_level = trigger.get("trigger_level")
    return {
        "ticker": ticker,
        "as_of_session": security_decision.get("as_of_session"),
        "security_research_action_posture": posture,
        "portfolio_action_research": "NOT_EVALUATED",
        "position_state": "NOT_HELD",
        "position_lane": position_lane if position_lane in POSITION_LANES else "UNSPECIFIED",
        "existing_position_lane_context": {},
        "current_quantity": None,
        "current_weight": None,
        "current_weight_status": "UNAVAILABLE",
        "incremental_action_state": "NOT_APPLICABLE",
        "entry_reference_price": trigger_level,
        "entry_reference_price_basis": "TRIGGER_LEVEL" if trigger_level is not None else "UNAVAILABLE",
        "portfolio_risk_quantity_ceiling": None,
        "portfolio_risk_notional_ceiling": None,
        "risk_sizing_status": "UNAVAILABLE_PORTFOLIO_STATE_NOT_PROVIDED",
        "risk_sizing_context": {"status": "UNAVAILABLE_PORTFOLIO_STATE_NOT_PROVIDED"},
        "execution_qualified_quantity": None,
        "execution_qualified_quantity_status": "NOT_EVALUATED",
        "execution_qualified_quantity_reason": "EXACT_LIQUIDITY_INPUTS_NOT_QUALIFIED",
        "cash_funding_capacity": {"status": "UNAVAILABLE", "cash_available": None, "cash_reserve_floor": None,
                                   "deployable_cash": None, "max_cash_fundable_quantity": None},
        "margin_capacity_minimum": None,
        "margin_capacity_maximum": None,
        "margin_capacity_status": "UNAVAILABLE",
        "new_margin_economic_status": "NOT_APPLICABLE_NO_MARGIN_CAPACITY",
        "financing_cost_context": None,
        "single_position_constraint": _UNAVAILABLE_WEIGHT_CONSTRAINT,
        "sector_constraint": _UNAVAILABLE_WEIGHT_CONSTRAINT,
        "gross_exposure_constraint": _UNAVAILABLE_WEIGHT_CONSTRAINT,
        "cash_reserve_constraint": _UNAVAILABLE_AMOUNT_CONSTRAINT,
        "margin_debt_constraint": _UNAVAILABLE_AMOUNT_CONSTRAINT,
        "risk_budget_constraint": {"status": "UNAVAILABLE_PORTFOLIO_STATE_NOT_PROVIDED", "risk_budget_fraction": None,
                                    "risk_budget_amount": None, "per_share_downside": None, "remaining_quantity": None},
        "binding_constraint": "NONE",
        "trigger": trigger,
        "invalidation": invalidation,
        "security_counter_thesis": security_decision.get("counter_thesis") or [],
        "portfolio_thesis_support": [],
        "portfolio_counter_thesis": ["PRIVATE_PORTFOLIO_STATE_NOT_PROVIDED"],
        "material_uncertainties": ["PRIVATE_PORTFOLIO_STATE_NOT_PROVIDED"],
        "what_would_change_view": [
            "Importing a portfolio workbook (private_portfolio_context.import_workbook) would make portfolio-aware evaluation possible.",
        ],
        "evidence_lineage": {"portfolio_state_identity": None, "security_decision_identity": security_decision.get("decision_identity")},
        "authority_boundary": dict(_AUTHORITY_BOUNDARY),
    }


def build_ticker_portfolio_aware_decision(
    *, ticker: str, portfolio_state: Mapping[str, Any], security_decision: Mapping[str, Any] | None,
    position_lane: str | None = None,
) -> dict[str, Any]:
    ticker = str(ticker).upper()
    security_decision = security_decision or {}
    posture = security_decision.get("research_action_posture") or "INSUFFICIENT_CURRENT_RESEARCH"

    if portfolio_state.get("status") != "AVAILABLE":
        record = _not_evaluated_record(ticker=ticker, security_decision=security_decision, posture=posture, position_lane=position_lane)
        record["portfolio_decision_identity"] = _decision_identity(record)
        return record

    trigger = security_decision.get("trigger") or {}
    invalidation = security_decision.get("invalidation") or {}

    default_pos = {
        "current_quantity": 0.0, "current_price": (portfolio_state.get("prices") or {}).get(ticker),
        "current_market_value": 0.0, "current_weight": 0.0 if portfolio_state.get("effective_nav") else None,
        "current_weight_status": "AVAILABLE" if portfolio_state.get("effective_nav") else "UNAVAILABLE_NO_PRICE_OR_NAV",
        "sector": (portfolio_state.get("sector_by_ticker") or {}).get(ticker),
        "is_active": True, "existing_position_lane_context": {}, "lane_reconciliation": "NO_LANE_INPUT_ALL_UNSPECIFIED",
    }
    pos = (portfolio_state.get("positions") or {}).get(ticker) or default_pos
    current_quantity = pos.get("current_quantity") or 0.0
    is_active = pos.get("is_active", True)

    effective_policy = portfolio_state.get("effective_policy") or {}
    max_single = effective_policy.get("max_single_position_weight")
    max_sector = effective_policy.get("max_sector_weight")
    max_gross = effective_policy.get("max_gross_exposure_to_nav")
    min_cash_reserve = effective_policy.get("minimum_cash_reserve_to_nav")
    max_margin_debt = effective_policy.get("max_margin_debt_to_nav")
    risk_budget_fraction = effective_policy.get("risk_budget_per_investment_decision_to_nav")
    max_margin_rate_policy = effective_policy.get("max_margin_rate_percent_for_new_leveraged_exposure")

    effective_nav = portfolio_state.get("effective_nav")

    if not is_active:
        position_state = "EXCLUDED_INACTIVE"
    elif current_quantity > 0:
        weight = pos.get("current_weight")
        position_state = "HELD_ABOVE_POLICY_CAP" if (max_single is not None and weight is not None and weight > max_single + _EPS) else "HELD"
    else:
        position_state = "NOT_HELD"

    add_eligible = posture in ADD_ELIGIBLE_POSTURES

    entry_price = trigger.get("trigger_level")
    entry_basis = "TRIGGER_LEVEL"
    if entry_price is None:
        entry_price = pos.get("current_price")
        entry_basis = "CURRENT_MARKET_PRICE_FALLBACK" if entry_price is not None else "UNAVAILABLE"
    invalidation_price = invalidation.get("invalidation_level")

    single_constraint = _weight_constraint(observed_weight=pos.get("current_weight"), limit=max_single, effective_nav=effective_nav, entry_price=entry_price)

    sector = pos.get("sector")
    if sector is None or max_sector is None:
        sector_constraint = {"status": "UNCONSTRAINED", "reason": "SECTOR_MAP_OR_POLICY_UNAVAILABLE",
                              "observed_weight": None, "limit": max_sector,
                              "remaining_weight": None, "remaining_notional": None, "remaining_quantity": None}
    else:
        sector_weight = (portfolio_state.get("sector_weights") or {}).get(sector, 0.0)
        sector_constraint = _weight_constraint(observed_weight=sector_weight, limit=max_sector, effective_nav=effective_nav, entry_price=entry_price)

    gross_constraint = _weight_constraint(observed_weight=portfolio_state.get("gross_exposure_weight"), limit=max_gross, effective_nav=effective_nav, entry_price=entry_price)
    cash_reserve_constraint = _floor_amount_constraint(observed_amount=portfolio_state.get("cash_available"), floor_fraction=min_cash_reserve, effective_nav=effective_nav)
    margin_debt_constraint = _ceiling_amount_constraint(observed_amount=portfolio_state.get("margin_debt"), cap_fraction=max_margin_debt, effective_nav=effective_nav)

    risk_sizing = _compute_risk_sizing(entry_price=entry_price, invalidation_price=invalidation_price, effective_nav=effective_nav, risk_budget_fraction=risk_budget_fraction)

    ceiling_candidates = [
        ("RISK_BUDGET", risk_sizing.get("risk_budget_quantity")),
        ("SINGLE_POSITION", single_constraint.get("remaining_quantity")),
        ("SECTOR", sector_constraint.get("remaining_quantity")),
        ("GROSS_EXPOSURE", gross_constraint.get("remaining_quantity")),
    ]
    numeric_candidates = [(name, value) for name, value in ceiling_candidates if value is not None]
    portfolio_risk_quantity_ceiling = None
    tightest_name = None
    if risk_sizing.get("status") == "AVAILABLE" and numeric_candidates:
        tightest_name, tightest_value = min(numeric_candidates, key=lambda pair: pair[1])
        portfolio_risk_quantity_ceiling = max(0, math.floor(tightest_value))
    portfolio_risk_notional_ceiling = (
        portfolio_risk_quantity_ceiling * entry_price
        if (portfolio_risk_quantity_ceiling is not None and entry_price is not None) else None
    )

    cash_available = portfolio_state.get("cash_available")
    cash_reserve_floor = (min_cash_reserve * effective_nav) if (min_cash_reserve is not None and effective_nav) else None
    deployable_cash = None
    max_cash_fundable_quantity = None
    if cash_available is not None and cash_reserve_floor is not None:
        deployable_cash = max(0.0, cash_available - cash_reserve_floor)
        if entry_price:
            max_cash_fundable_quantity = math.floor(deployable_cash / entry_price)
    cash_funding_capacity = {
        "status": "AVAILABLE" if deployable_cash is not None else "UNAVAILABLE",
        "cash_available": cash_available, "cash_reserve_floor": cash_reserve_floor,
        "deployable_cash": deployable_cash, "max_cash_fundable_quantity": max_cash_fundable_quantity,
    }

    margin_min = portfolio_state.get("margin_available_minimum")
    margin_max = portfolio_state.get("margin_available_maximum")
    margin_capacity_status = "AVAILABLE" if (margin_min is not None or margin_max is not None) else "UNAVAILABLE"
    annual_margin_rate_percent = portfolio_state.get("annual_margin_rate_percent")
    new_margin_economic_status = _evaluate_margin_economics(
        margin_capacity_maximum=margin_max, annual_margin_rate_percent=annual_margin_rate_percent, max_margin_rate_policy=max_margin_rate_policy,
    )
    financing_cost_context = None
    if portfolio_risk_quantity_ceiling and entry_price and annual_margin_rate_percent is not None:
        financing_cost_context = {
            "estimated_annual_financing_cost_for_ceiling_quantity": portfolio_risk_quantity_ceiling * entry_price * annual_margin_rate_percent / 100.0,
            "basis": "DESCRIPTIVE_ONLY_NOT_ECONOMIC_JUSTIFICATION",
        }

    portfolio_action_research, incremental_action_state, binding_constraint = _decide_portfolio_action_research(
        posture=posture, position_state=position_state, add_eligible=add_eligible,
        single_constraint=single_constraint, sector_constraint=sector_constraint, gross_constraint=gross_constraint,
        cash_reserve_constraint=cash_reserve_constraint, risk_sizing=risk_sizing,
        portfolio_risk_quantity_ceiling=portfolio_risk_quantity_ceiling, tightest_name=tightest_name,
    )

    lane = position_lane if position_lane in POSITION_LANES else ("TACTICAL" if add_eligible else "UNSPECIFIED")

    thesis_support, portfolio_counter_thesis, uncertainties, what_would_change = _build_narrative(
        posture=posture, position_state=position_state, single_constraint=single_constraint, sector_constraint=sector_constraint,
        gross_constraint=gross_constraint, cash_reserve_constraint=cash_reserve_constraint, margin_debt_constraint=margin_debt_constraint,
        risk_sizing=risk_sizing, entry_basis=entry_basis, security_decision=security_decision,
    )

    record: dict[str, Any] = {
        "ticker": ticker,
        "as_of_session": security_decision.get("as_of_session") or portfolio_state.get("as_of_date"),
        "security_research_action_posture": posture,
        "portfolio_action_research": portfolio_action_research,
        "position_state": position_state,
        "position_lane": lane,
        "existing_position_lane_context": pos.get("existing_position_lane_context") or {},
        "current_quantity": current_quantity,
        "current_weight": pos.get("current_weight"),
        "current_weight_status": pos.get("current_weight_status"),
        "incremental_action_state": incremental_action_state,
        "entry_reference_price": entry_price,
        "entry_reference_price_basis": entry_basis,
        "portfolio_risk_quantity_ceiling": portfolio_risk_quantity_ceiling,
        "portfolio_risk_notional_ceiling": portfolio_risk_notional_ceiling,
        "risk_sizing_status": risk_sizing.get("status"),
        "risk_sizing_context": risk_sizing,
        "execution_qualified_quantity": None,
        "execution_qualified_quantity_status": "NOT_EVALUATED",
        "execution_qualified_quantity_reason": "EXACT_LIQUIDITY_INPUTS_NOT_QUALIFIED",
        "cash_funding_capacity": cash_funding_capacity,
        "margin_capacity_minimum": margin_min,
        "margin_capacity_maximum": margin_max,
        "margin_capacity_status": margin_capacity_status,
        "new_margin_economic_status": new_margin_economic_status,
        "financing_cost_context": financing_cost_context,
        "single_position_constraint": single_constraint,
        "sector_constraint": sector_constraint,
        "gross_exposure_constraint": gross_constraint,
        "cash_reserve_constraint": cash_reserve_constraint,
        "margin_debt_constraint": margin_debt_constraint,
        "risk_budget_constraint": {
            "status": risk_sizing.get("status"), "risk_budget_fraction": risk_budget_fraction,
            "risk_budget_amount": risk_sizing.get("risk_budget_amount"), "per_share_downside": risk_sizing.get("per_share_downside"),
            "remaining_quantity": risk_sizing.get("risk_budget_quantity"),
        },
        "binding_constraint": binding_constraint,
        "trigger": trigger,
        "invalidation": invalidation,
        "security_counter_thesis": security_decision.get("counter_thesis") or [],
        "portfolio_thesis_support": thesis_support,
        "portfolio_counter_thesis": portfolio_counter_thesis,
        "material_uncertainties": list(dict.fromkeys(uncertainties + (security_decision.get("material_uncertainties") or [])[:5])),
        "what_would_change_view": what_would_change,
        "evidence_lineage": {
            "portfolio_state_identity": (portfolio_state.get("source_identities") or {}).get("portfolio_snapshot_identity"),
            "security_decision_identity": security_decision.get("decision_identity"),
        },
        "authority_boundary": dict(_AUTHORITY_BOUNDARY),
    }
    record["portfolio_decision_identity"] = _decision_identity(record)
    return record


# ── Market-wide artifact builder ───────────────────────────────────────────────

def build_artifact(
    *, session: str, requested_at: str, portfolio_state: Mapping[str, Any],
    integrated_decision_artifact: Mapping[str, Any], position_lanes_by_ticker: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    records_in = integrated_decision_artifact.get("records") or {}
    lanes_by_ticker = position_lanes_by_ticker or {}
    records: dict[str, Any] = {}
    action_counts: dict[str, int] = {}
    binding_counts: dict[str, int] = {}
    for ticker in sorted(records_in):
        record = build_ticker_portfolio_aware_decision(
            ticker=ticker, portfolio_state=portfolio_state, security_decision=records_in[ticker],
            position_lane=lanes_by_ticker.get(ticker),
        )
        records[ticker] = record
        action = record["portfolio_action_research"]
        binding = record["binding_constraint"]
        action_counts[action] = action_counts.get(action, 0) + 1
        binding_counts[binding] = binding_counts.get(binding, 0) + 1

    artifact: dict[str, Any] = {
        "schema_version": "1.0.0",
        "contract_version": CONTRACT_VERSION,
        "milestone": MILESTONE,
        "session": session,
        "requested_at": requested_at,
        "records": records,
        "coverage": {
            "security_denominator": len(records_in),
            "portfolio_state_status": portfolio_state.get("status"),
            "by_portfolio_action_research": dict(sorted(action_counts.items())),
            "by_binding_constraint": dict(sorted(binding_counts.items())),
        },
        "source_artifact_identities": {
            "portfolio_state_identity": (portfolio_state.get("source_identities") or {}).get("portfolio_snapshot_identity"),
            "integrated_investment_decision_product_identity": integrated_decision_artifact.get("artifact_identity"),
        },
        "authority_boundary": {
            "is_actionable": False,
            "security_attractiveness_separate_from_portfolio_fit": True,
            "no_forced_liquidation": True,
        },
    }
    artifact.update(content_identity(artifact))
    return artifact


# ── Isolated Daily-path adapter (demonstration only; never imported by canonical_post_close_pipeline.py) ──

def project_portfolio_fit_for_integrated_decision(portfolio_state: Mapping[str, Any], ticker: str) -> dict[str, Any]:
    """Shape one ticker's portfolio state into the ad hoc ``portfolio_record`` shape
    ``integrated_investment_decision_product.build_ticker_integrated_decision()`` already
    accepts (``is_held`` / ``concentration_flag`` / ``sector_overlap`` / ``status``) --
    the same shape that feeds the existing ``PORTFOLIO_FIT`` evidence axis.

    Demonstration/adapter only. ``canonical_post_close_pipeline.py`` never passes
    ``portfolio_record=`` today (confirmed by inspection), so this function is not
    imported by, and does not change the behavior of, any file on the frozen `main`
    candidate. It exists so an isolated test can demonstrate the join is possible.
    """
    ticker = str(ticker).upper()
    if portfolio_state.get("status") != "AVAILABLE":
        return {"status": "NOT_PROVIDED", "is_held": False,
                "policy_note": "No explicit portfolio supplied; security attractiveness is independently evaluated."}
    pos = (portfolio_state.get("positions") or {}).get(ticker) or {}
    is_held = bool(pos and (pos.get("current_quantity") or 0) > 0 and pos.get("is_active", True))
    weight = pos.get("current_weight")
    max_single = (portfolio_state.get("effective_policy") or {}).get("max_single_position_weight")
    concentration_flag = bool(weight is not None and max_single is not None and weight > max_single + _EPS)
    sector = pos.get("sector") or (portfolio_state.get("sector_by_ticker") or {}).get(ticker)
    sector_weight = (portfolio_state.get("sector_weights") or {}).get(sector) if sector else None
    max_sector = (portfolio_state.get("effective_policy") or {}).get("max_sector_weight")
    sector_overlap = bool(sector_weight is not None and max_sector is not None and sector_weight > max_sector + _EPS)
    return {"status": "AVAILABLE", "is_held": is_held, "concentration_flag": concentration_flag, "sector_overlap": sector_overlap}
