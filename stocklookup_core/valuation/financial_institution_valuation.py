"""Conditional P/B-ROE and residual-income valuation for banks, securities and finance companies.

Deterministic and research-only. It never produces a target price and never supplies a
company-specific discount rate, growth rate, payout or probability: those are *user-controlled
assumptions* that must be passed explicitly. With an assumption absent the dependent method is
``ASSUMPTIONS_REQUIRED`` while every assumption-free observation (ROE history, market P/B,
ROE/PB) is still returned, and one method's absence never blocks another.

Methods
* ``justified_pb_gordon``  P/B* = (ROE - g) / (COE - g), valid only for COE > g > -1.
* ``residual_income``      V0 = B0 + sum_t (ROE_t - COE) * B_(t-1) / (1+COE)^t with ROE fading
                           linearly to COE over ``fade_years`` (no terminal excess return) and
                           clean-surplus book growth B_t = B_(t-1) * (1 + ROE_t * (1 - payout)).
* ``market_implied``       the COE (given g) or g (given COE) that the observed market P/B implies.

Industrial EV/EBITDA is never used here (a financial's funding is its raw material, not debt).
Sector overlays (capital adequacy, credit quality, earnings composition) are reported as
provided-or-missing context and never silently assumed.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from stocklookup_core.valuation import long_term_earnings_productivity as lt

CONTRACT = "financial_institution_pb_roe_valuation/v1"
APPLICABLE = {"bank", "securities", "finance_company"}
DEFAULT_SENSITIVITY_STEP = 0.01  # a grid spacing, explicitly not an estimate of any parameter
LIMITATIONS = ("CONDITIONAL_RESEARCH_VALUE_NOT_A_TARGET_PRICE", "ASSUMPTIONS_ARE_USER_CONTROLLED_NOT_COMPANY_ESTIMATES",
               "LATEST_RESTATED_NOT_PIT", "BOOK_VALUE_NOT_ADJUSTED_FOR_CREDIT_QUALITY_OR_INTANGIBLES")

# Sector overlays: the credit/capital/earnings facts a P/B-ROE valuation is conditional on.
SECTOR_CONTEXT = {
    "bank": ("capital_adequacy_ratio", "npl_ratio", "provision_coverage_ratio", "net_interest_margin", "credit_growth_room"),
    "securities": ("proprietary_trading_share_of_earnings", "margin_lending_to_equity", "brokerage_share_of_earnings", "leverage_ratio"),
    "finance_company": ("npl_ratio", "provision_coverage_ratio", "funding_cost_dependence", "leverage_ratio"),
}
ASSUMPTION_NAMES = ("cost_of_equity", "long_term_growth", "payout_ratio", "fade_years", "sustainable_roe_override")
PROPRIETARY_SHARE_FLAG = 0.5  # descriptive flag threshold


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def gordon_justified_pb(roe: float, coe: float, g: float) -> tuple[float | None, str | None]:
    if coe <= g:
        return None, "COST_OF_EQUITY_NOT_ABOVE_GROWTH_GORDON_INVALID"
    if coe <= 0 or g <= -1:
        return None, "INVALID_COST_OF_EQUITY_OR_GROWTH"
    return (roe - g) / (coe - g), None


def residual_income_pb(roe: float, coe: float, payout: float, fade_years: int) -> dict[str, Any]:
    """Value / book from a fading excess-return schedule. Returns the full schedule for audit."""
    book, pv_ri, schedule = 1.0, 0.0, []
    for t in range(1, fade_years + 1):
        roe_t = roe + (coe - roe) * (t / fade_years)
        ri = (roe_t - coe) * book
        pv = ri / (1 + coe) ** t
        pv_ri += pv
        schedule.append({"t": t, "roe": roe_t, "opening_book_per_unit": book, "residual_income": ri, "pv": pv})
        book *= 1 + roe_t * (1 - payout)
    return {"value_over_book": 1.0 + pv_ri, "pv_excess_returns": pv_ri, "schedule": schedule,
            "terminal_policy": "ROE_CONVERGES_TO_COST_OF_EQUITY_NO_TERMINAL_EXCESS_RETURN"}


def axis(center: float, step: float = DEFAULT_SENSITIVITY_STEP, half_points: int = 2) -> list[float]:
    return [round(center + k * step, 10) for k in range(-half_points, half_points + 1)]


def _assumption(supplied: Mapping[str, Any], name: str) -> float | None:
    return _num(supplied.get(name))


def evaluate_financial_institution(*, entity: str, panel: Sequence[Mapping[str, Any]], assumptions: Mapping[str, Any] | None = None,
                                   market: Mapping[str, Any] | None = None, sector_inputs: Mapping[str, Any] | None = None,
                                   sensitivity_step: float = DEFAULT_SENSITIVITY_STEP) -> dict[str, Any]:
    """Evaluate every applicable method independently.

    ``market``: optional ``{"market_cap": number, "price_date": iso, "equity_balance_date": iso}``
    in the panel's unit. ``assumptions``: any of ``ASSUMPTION_NAMES``; nothing is defaulted.
    """
    assumptions, market, sector_inputs = dict(assumptions or {}), dict(market or {}), dict(sector_inputs or {})
    base = {"contract": CONTRACT, "entity": entity, "target_price": None, "limitations": list(LIMITATIONS)}
    if entity not in APPLICABLE:
        reason = ("INSURANCE_REQUIRES_EMBEDDED_VALUE_METHOD_NOT_PB_ROE" if entity == "insurance"
                  else "NOT_A_BANK_SECURITIES_OR_FINANCE_COMPANY")
        return {**base, "status": "NOT_APPLICABLE", "reason": reason, "methods": {}}

    by_year, problems = lt.normalize_panel(panel)
    latest_fy = max((fy for fy, r in by_year.items() if r.get("parent_equity") is not None), default=None)
    book0 = None if latest_fy is None else by_year[latest_fy]["parent_equity"]
    if book0 is None or book0 <= 0:
        return {**base, "status": "INPUT_BLOCKED", "problems": problems,
                "reason": "PARENT_EQUITY_ABSENT" if book0 is None else "NONPOSITIVE_PARENT_EQUITY_PB_ROE_NOT_MEANINGFUL", "methods": {}}

    sustainable = lt.sustainable_roe(panel)
    override = _assumption(assumptions, "sustainable_roe_override")
    roe_s = override if override is not None else sustainable["sustainable_roe"]["value"]
    roe_source = ("USER_OVERRIDE" if override is not None else
                  ("RETAINED_MEDIAN_RECURRING_PARENT_ROE" if roe_s is not None else "UNAVAILABLE"))
    coe, g = _assumption(assumptions, "cost_of_equity"), _assumption(assumptions, "long_term_growth")
    payout, fade = _assumption(assumptions, "payout_ratio"), _assumption(assumptions, "fade_years")

    market_cap = _num(market.get("market_cap"))
    market_pb = None if market_cap is None or market_cap <= 0 else market_cap / book0
    timing = []
    if market.get("price_date") and market.get("equity_balance_date") and market["price_date"] != market["equity_balance_date"]:
        timing.append("PRICE_DATE_DIFFERS_FROM_EQUITY_BALANCE_DATE")

    observations = {"book_equity_fy": latest_fy, "parent_equity": book0, "sustainable_roe": roe_s, "sustainable_roe_source": roe_source,
                    "roe_candidates": sustainable["candidates"], "market_pb": market_pb, "roe_over_market_pb": (None if market_pb in (None, 0) or roe_s is None else roe_s / market_pb),
                    "timing_flags": timing}

    # --- sector overlay (context only; never gates an unrelated method) ---
    context = {name: {"value": _num(sector_inputs.get(name)), "status": "PROVIDED" if _num(sector_inputs.get(name)) is not None else "NOT_PROVIDED"}
               for name in SECTOR_CONTEXT[entity]}
    flags: list[str] = [f"{name.upper()}_NOT_ASSESSED" for name, c in context.items() if c["status"] == "NOT_PROVIDED"]
    years_of_roe = len(sustainable["candidates"]["years"])
    if entity == "securities" and years_of_roe < 5:
        flags.append("ROE_HISTORY_TOO_SHORT_FOR_CYCLE_NORMALIZATION")
    prop = context.get("proprietary_trading_share_of_earnings", {}).get("value")
    if prop is not None and prop >= PROPRIETARY_SHARE_FLAG:
        flags.append("PROPRIETARY_TRADING_DOMINATES_EARNINGS_ROE_HIGHLY_CYCLICAL")
    if roe_s is not None and roe_s < 0:
        flags.append("NEGATIVE_SUSTAINABLE_ROE")
    if g is not None and roe_s is not None and payout is not None and g > roe_s * (1 - payout):
        flags.append("GROWTH_EXCEEDS_INTERNAL_CAPITAL_GENERATION_REQUIRES_EQUITY_RAISING")

    missing = {name: [] for name in ("justified_pb_gordon", "residual_income", "market_implied")}
    if roe_s is None:
        for k in missing: missing[k].append("sustainable_roe")
    if coe is None:
        for k in ("justified_pb_gordon", "residual_income"): missing[k].append("cost_of_equity")
    if g is None: missing["justified_pb_gordon"].append("long_term_growth")
    if payout is None: missing["residual_income"].append("payout_ratio")
    if fade is None: missing["residual_income"].append("fade_years")
    if market_pb is None: missing["market_implied"].append("market_cap")
    if g is None and coe is None: missing["market_implied"].append("cost_of_equity_or_long_term_growth")
    methods: dict[str, dict[str, Any]] = {}

    def need(name: str) -> dict[str, Any] | None:
        gaps = sorted(set(missing[name]))
        return {"status": "ASSUMPTIONS_REQUIRED", "missing": gaps, "value": None} if gaps else None

    # justified P/B (Gordon)
    m = need("justified_pb_gordon")
    if m is None:
        pb, why = gordon_justified_pb(roe_s, coe, g)
        m = ({"status": "INVALID_ASSUMPTION_SET", "reason": why, "value": None} if pb is None else
             {"status": "AVAILABLE", "value": pb, "implied_equity_value": pb * book0, "formula": "(ROE - g) / (COE - g)",
              "premium_of_market_pb_to_justified": None if market_pb is None else market_pb / pb - 1,
              "interpretation": "CONDITIONAL_ON_SUPPLIED_COE_G_AND_SUSTAINABLE_ROE"})
    methods["justified_pb_gordon"] = m

    # residual income
    m = need("residual_income")
    if m is None:
        if fade != int(fade) or fade < 1 or not 0 <= payout <= 1 or coe <= 0:
            m = {"status": "INVALID_ASSUMPTION_SET", "reason": "FADE_YEARS_MUST_BE_INTEGER_GE_1_PAYOUT_IN_0_1_COE_POSITIVE", "value": None}
        else:
            ri = residual_income_pb(roe_s, coe, payout, int(fade))
            m = {"status": "AVAILABLE", "value": ri["value_over_book"], "implied_equity_value": ri["value_over_book"] * book0,
                 "pv_excess_returns_over_book": ri["pv_excess_returns"], "schedule": ri["schedule"], "terminal_policy": ri["terminal_policy"],
                 "premium_of_market_pb_to_justified": None if market_pb is None else market_pb / ri["value_over_book"] - 1,
                 "interpretation": "CONDITIONAL_ON_SUPPLIED_COE_PAYOUT_FADE_AND_SUSTAINABLE_ROE"}
    methods["residual_income"] = m

    # reverse: what the market price implies
    implied: dict[str, Any] = {"status": "ASSUMPTIONS_REQUIRED", "missing": sorted(set(missing["market_implied"])), "value": None}
    if roe_s is not None and market_pb is not None and market_pb > 0:
        out: dict[str, Any] = {}
        if g is not None:
            out["implied_cost_of_equity_given_g"] = g + (roe_s - g) / market_pb
        if coe is not None and abs(market_pb - 1) > 1e-12:
            out["implied_growth_given_coe"] = (market_pb * coe - roe_s) / (market_pb - 1)
        if out:
            implied = {"status": "AVAILABLE", "value": None, **out, "interpretation": "WHAT_THE_MARKET_PRICE_IMPLIES_GIVEN_ONE_USER_ASSUMPTION"}
    methods["market_implied"] = implied

    # sensitivity grids over user-centred axes only
    grids: dict[str, Any] = {}
    if coe is not None and g is not None and roe_s is not None:
        coes, gs = axis(coe, sensitivity_step), axis(g, sensitivity_step)
        grids["justified_pb_gordon_coe_by_growth"] = {
            "row_axis": "cost_of_equity", "col_axis": "long_term_growth", "rows": coes, "cols": gs,
            "cells": [[(lambda r: {"value": r[0], "reason": r[1]})(gordon_justified_pb(roe_s, c, x)) for x in gs] for c in coes],
            "axis_nature": "USER_CENTRED_GRID_SPACING_NOT_AN_ESTIMATE"}
    if coe is not None and payout is not None and fade is not None and roe_s is not None and methods["residual_income"]["status"] == "AVAILABLE":
        coes, roes = axis(coe, sensitivity_step), axis(roe_s, sensitivity_step)
        grids["residual_income_coe_by_roe"] = {
            "row_axis": "cost_of_equity", "col_axis": "sustainable_roe", "rows": coes, "cols": roes,
            "cells": [[{"value": residual_income_pb(r, c, payout, int(fade))["value_over_book"], "reason": None} for r in roes] for c in coes],
            "axis_nature": "USER_CENTRED_GRID_SPACING_NOT_AN_ESTIMATE"}

    available = [k for k, v in methods.items() if v["status"] == "AVAILABLE"]
    return {**base, "status": "AVAILABLE" if len(available) == len(methods) else "PARTIAL" if available else "ASSUMPTIONS_REQUIRED",
            "problems": problems, "observations": observations, "methods": methods, "sensitivity": grids,
            "assumptions": {"supplied": {k: {"value": _assumption(assumptions, k), "source": "USER_CONTROLLED"}
                                         for k in ASSUMPTION_NAMES if _assumption(assumptions, k) is not None},
                            "not_supplied": [k for k in ASSUMPTION_NAMES if _assumption(assumptions, k) is None]},
            "sector_context": {"items": context, "flags": sorted(set(flags)),
                               "note": "CONTEXT_ONLY_NEVER_BLOCKS_A_METHOD_AND_NEVER_ASSUMED"},
            "long_term_context": {"normalized_earnings": lt.normalized_earnings(panel), "abnormal_separation": lt.abnormal_earnings_separation(panel)}}
