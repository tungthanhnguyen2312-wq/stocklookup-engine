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

Economic validity: every method refuses economically invalid solutions with an explicit status
(``ECONOMICALLY_INVALID``, ``INVALID_ASSUMPTION_SET``, ``INCONSISTENT_ASSUMPTION``,
``NOT_MEANINGFUL_NONPOSITIVE_VALUE``); an algebraic result is kept only as ``algebraic_diagnostic``.
A method fed a PROXY sustainable ROE reports ``AVAILABLE_PROXY`` (never a cleaner status than its
input) and lists the proxy years. Inputs carrying a declared unit / fiscal scope / equity basis that
disagree are refused with ``INPUT_MISMATCH``. Output is private research only.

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
MAX_FADE_YEARS = 100  # a computation bound, not an estimate
USE_RESTRICTION = lt.USE_RESTRICTION
AVAILABLE_STATES = ("AVAILABLE", "AVAILABLE_PROXY")
CAPITAL_LIMITATION = "SECTOR_CAPITAL_CONSTRAINT_NOT_MODELLED_GROWTH_NOT_CAPPED_BY_CAPITAL_ADEQUACY_OR_LEVERAGE"


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def gordon_justified_pb(roe: float, coe: float, g: float) -> tuple[float | None, str | None]:
    """Justified P/B. Refused unless COE > 0, g > -1 and COE > g; nonpositive results are refused too."""
    if coe <= 0 or g <= -1:
        return None, "INVALID_COST_OF_EQUITY_OR_GROWTH"
    if coe <= g:
        return None, "COST_OF_EQUITY_NOT_ABOVE_GROWTH_GORDON_INVALID"
    pb = (roe - g) / (coe - g)
    if not math.isfinite(pb):
        return None, "NON_FINITE_RESULT"
    if pb <= 0:
        return None, "NONPOSITIVE_JUSTIFIED_PB_NOT_MEANINGFUL"
    return pb, None


def residual_income_pb(roe: float, coe: float, payout: float, fade_years: int) -> dict[str, Any]:
    """Value / book from a fading excess-return schedule. Returns the full schedule for audit.

    Never raises: invalid inputs, a book value that becomes nonpositive (the path stops there), a
    nonpositive or non-finite result give ``status`` != AVAILABLE and ``value_over_book`` None.
    """
    policy = "ROE_CONVERGES_TO_COST_OF_EQUITY_NO_TERMINAL_EXCESS_RETURN"
    bad = lambda status, **x: {"status": status, "value_over_book": None, "pv_excess_returns": None, "schedule": x.pop("schedule", []),
                               "terminal_policy": policy, **x}
    if coe <= 0 or not 0 <= payout <= 1 or not isinstance(fade_years, int) or not 1 <= fade_years <= MAX_FADE_YEARS:
        return bad("INVALID_ASSUMPTION_SET", reason="COE_POSITIVE_PAYOUT_IN_0_1_FADE_YEARS_INTEGER_1_TO_%d" % MAX_FADE_YEARS)
    book, pv_ri, schedule = 1.0, 0.0, []
    try:
        for t in range(1, fade_years + 1):
            roe_t = roe + (coe - roe) * (t / fade_years)
            ri = (roe_t - coe) * book
            pv = ri / (1 + coe) ** t
            pv_ri += pv
            schedule.append({"t": t, "roe": roe_t, "opening_book_per_unit": book, "residual_income": ri, "pv": pv})
            book *= 1 + roe_t * (1 - payout)
            if book <= 0 or not math.isfinite(book):
                return bad("BOOK_VALUE_NONPOSITIVE_PATH_STOPPED", reason=f"BOOK_NONPOSITIVE_AFTER_YEAR_{t}", schedule=schedule)
    except (OverflowError, ZeroDivisionError):
        return bad("NON_FINITE_RESULT", reason="ARITHMETIC_OVERFLOW", schedule=schedule)
    value = 1.0 + pv_ri
    if not math.isfinite(value):
        return bad("NON_FINITE_RESULT", reason="NON_FINITE_VALUE", schedule=schedule)
    if value <= 0:
        return bad("NOT_MEANINGFUL_NONPOSITIVE_VALUE", reason="NONPOSITIVE_VALUE_OVER_BOOK", schedule=schedule, algebraic_diagnostic=value)
    return {"status": "AVAILABLE", "value_over_book": value, "pv_excess_returns": pv_ri, "schedule": schedule, "terminal_policy": policy}


def implied_cost_of_equity(roe: float, g: float, market_pb: float) -> dict[str, Any]:
    """COE = g + (ROE - g) / PB. Valid only when the result is above both g and zero."""
    if g <= -1:
        return {"status": "INVALID_ASSUMPTION_SET", "value": None, "reason": "GROWTH_NOT_ABOVE_MINUS_ONE"}
    coe = g + (roe - g) / market_pb
    if not math.isfinite(coe):
        return {"status": "ECONOMICALLY_INVALID", "value": None, "reason": "NON_FINITE_RESULT"}
    if coe <= g or coe <= 0:
        return {"status": "ECONOMICALLY_INVALID", "value": None, "algebraic_diagnostic": coe,
                "reason": "IMPLIED_COST_OF_EQUITY_NOT_ABOVE_GROWTH" if coe <= g else "IMPLIED_COST_OF_EQUITY_NONPOSITIVE"}
    return {"status": "AVAILABLE", "value": coe, "reason": None}


def implied_growth(roe: float, coe: float, market_pb: float) -> dict[str, Any]:
    """g = (PB*COE - ROE) / (PB - 1). Valid only when -1 < g < COE (Gordon requires COE > g)."""
    if coe <= 0:
        return {"status": "INVALID_ASSUMPTION_SET", "value": None, "reason": "COST_OF_EQUITY_NOT_POSITIVE"}
    if abs(market_pb - 1) <= 1e-12:
        return {"status": "NOT_DEFINED", "value": None, "reason": "MARKET_PB_EQUALS_ONE_GROWTH_NOT_IDENTIFIED"}
    g = (market_pb * coe - roe) / (market_pb - 1)
    if not math.isfinite(g):
        return {"status": "ECONOMICALLY_INVALID", "value": None, "reason": "NON_FINITE_RESULT"}
    if g >= coe or g <= -1:
        return {"status": "ECONOMICALLY_INVALID", "value": None, "algebraic_diagnostic": g,
                "reason": "IMPLIED_GROWTH_NOT_BELOW_COST_OF_EQUITY" if g >= coe else "IMPLIED_GROWTH_NOT_ABOVE_MINUS_ONE"}
    return {"status": "AVAILABLE", "value": g, "reason": None}


def axis(center: float, step: float = DEFAULT_SENSITIVITY_STEP, half_points: int = 2) -> list[float]:
    return [round(center + k * step, 10) for k in range(-half_points, half_points + 1)]


def _assumption(supplied: Mapping[str, Any], name: str) -> float | None:
    return _num(supplied.get(name))


PRIVATE_USE_SCOPES = {"LOCAL", "PRIVATE", "PRIVATE_AI_HANDOFF", "PRIVATE_CONSUMER"}


def _text(value: Any) -> str | None:
    return value.strip().upper() or None if isinstance(value, str) else None


def _identity_mismatches(ident: Mapping[str, Any], market: Mapping[str, Any]) -> list[str]:
    """Reasons the panel and market inputs may not be combined (empty list = may combine)."""
    reasons = list(ident["mismatch_problems"])
    for key in lt.IDENTITY_KEYS:
        panel_v, market_v = ident[key], _text(market.get(key))
        if panel_v and market_v and panel_v != market_v:
            reasons.append(f"{key.upper()}_MISMATCH_PANEL_{panel_v}_VS_MARKET_{market_v}")
    for basis in (ident["equity_basis"], _text(market.get("equity_basis"))):
        if basis and basis != "PARENT":
            reasons.append(f"EQUITY_BASIS_{basis}_NOT_PARENT_BUT_PARENT_EQUITY_IS_THE_BOOK_DENOMINATOR")
    scopes = set(ident["use_scopes"]) | ({_text(market.get("use_scope"))} - {None})
    if scopes - PRIVATE_USE_SCOPES:
        reasons.append("USE_SCOPE_NOT_PRIVATE_" + "_".join(sorted(scopes - PRIVATE_USE_SCOPES)))
    return sorted(set(reasons))


def _valid_fade(fade: float | None) -> bool:
    return fade is not None and fade == int(fade) and 1 <= fade <= MAX_FADE_YEARS


def evaluate_financial_institution(*, entity: str, panel: Sequence[Mapping[str, Any]], assumptions: Mapping[str, Any] | None = None,
                                   market: Mapping[str, Any] | None = None, sector_inputs: Mapping[str, Any] | None = None,
                                   sensitivity_step: float = DEFAULT_SENSITIVITY_STEP) -> dict[str, Any]:
    """Evaluate every applicable method independently.

    ``market``: optional ``{"market_cap": number, "price_date": iso, "equity_balance_date": iso,
    "unit", "fiscal_scope", "equity_basis", "evidence_id", "use_scope"}`` in the panel's unit.
    ``assumptions``: any of ``ASSUMPTION_NAMES``; nothing is defaulted.
    """
    assumptions, market, sector_inputs = dict(assumptions or {}), dict(market or {}), dict(sector_inputs or {})
    base = {"contract": CONTRACT, "entity": entity, "target_price": None, "limitations": list(LIMITATIONS) + [CAPITAL_LIMITATION],
            "use_restriction": USE_RESTRICTION}
    if entity not in APPLICABLE:
        reason = ("INSURANCE_REQUIRES_EMBEDDED_VALUE_METHOD_NOT_PB_ROE" if entity == "insurance"
                  else "NOT_A_BANK_SECURITIES_OR_FINANCE_COMPANY")
        return {**base, "status": "NOT_APPLICABLE", "reason": reason, "methods": {}}

    by_year, problems = lt.normalize_panel(panel)
    ident = lt.panel_identity(panel)
    mismatches = _identity_mismatches(ident, market)
    if mismatches:
        return {**base, "status": "INPUT_MISMATCH", "reason": "INPUTS_WITH_MISMATCHED_UNIT_SCOPE_BASIS_OR_USE_REFUSED",
                "mismatches": mismatches, "problems": problems, "methods": {}}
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
    roe_meta = sustainable["sustainable_roe"]
    roe_status = "USER_OVERRIDE" if override is not None else (roe_meta["status"] if roe_s is not None else "UNAVAILABLE")
    proxy = roe_status == "PROXY"
    input_quality: dict[str, Any] = {"sustainable_roe_status": roe_status, "sustainable_roe_source": roe_source,
                                     "unseparated_years": [] if override is not None else list(roe_meta.get("unseparated_years") or []),
                                     "closing_equity_proxy_years": [] if override is not None else list(roe_meta.get("closing_equity_proxy_years") or []),
                                     "book_value_basis": "CLOSING_PARENT_EQUITY_OF_LATEST_FY"}
    quality_limits = ["BOOK_VALUE_IS_CLOSING_NOT_AVERAGE_EQUITY"]
    if input_quality["unseparated_years"]:
        quality_limits.append("ABNORMAL_ITEMS_NOT_SEPARATED_FOR_ROE_YEARS_" + "_".join(map(str, input_quality["unseparated_years"])))
    if input_quality["closing_equity_proxy_years"]:
        quality_limits.append("CLOSING_EQUITY_USED_INSTEAD_OF_AVERAGE_FOR_ROE_YEARS_" + "_".join(map(str, input_quality["closing_equity_proxy_years"])))
    if proxy:
        quality_limits.append("SUSTAINABLE_ROE_IS_PROXY_METHOD_STATUS_CANNOT_BE_CLEANER")
    input_quality["limitations"] = quality_limits

    coe, g = _assumption(assumptions, "cost_of_equity"), _assumption(assumptions, "long_term_growth")
    payout, fade = _assumption(assumptions, "payout_ratio"), _assumption(assumptions, "fade_years")

    market_cap = _num(market.get("market_cap"))
    market_pb = None if market_cap is None or market_cap <= 0 else market_cap / book0
    timing = []
    if market.get("price_date") and market.get("equity_balance_date") and market["price_date"] != market["equity_balance_date"]:
        timing.append("PRICE_DATE_DIFFERS_FROM_EQUITY_BALANCE_DATE")
    identity_flags = [f"{k.upper()}_NOT_DECLARED" for k in lt.IDENTITY_KEYS if ident[k] is None]
    if market_cap is not None and not market.get("price_date"):
        identity_flags.append("MARKET_PRICE_DATE_NOT_PROVIDED")
    if not ident["evidence_ids"] and not market.get("evidence_id"):
        identity_flags.append("EVIDENCE_IDENTITY_NOT_PROVIDED")
    if market_cap is not None and (ident["unit"] is None or _text(market.get("unit")) is None):
        identity_flags.append("UNIT_MATCH_BETWEEN_PANEL_AND_MARKET_NOT_VERIFIED")
    input_identity = {"unit": ident["unit"] or _text(market.get("unit")), "fiscal_scope": ident["fiscal_scope"] or _text(market.get("fiscal_scope")),
                      "equity_basis": "PARENT", "market_price_date": market.get("price_date"),
                      "equity_balance_date": market.get("equity_balance_date"),
                      "evidence_ids": sorted(set(ident["evidence_ids"]) | ({str(market["evidence_id"])} if market.get("evidence_id") else set())),
                      "flags": identity_flags}

    observations = {"book_equity_fy": latest_fy, "parent_equity": book0, "sustainable_roe": roe_s, "sustainable_roe_source": roe_source,
                    "sustainable_roe_status": roe_status,
                    "roe_candidates": sustainable["candidates"], "market_pb": market_pb, "roe_over_market_pb": (None if market_pb in (None, 0) or roe_s is None else roe_s / market_pb),
                    "timing_flags": timing}

    # --- sector overlay (context only; never gates an unrelated method) ---
    context = {name: {"value": _num(sector_inputs.get(name)), "status": "PROVIDED" if _num(sector_inputs.get(name)) is not None else "NOT_PROVIDED"}
               for name in SECTOR_CONTEXT[entity]}
    flags: list[str] = [f"{name.upper()}_NOT_ASSESSED" for name, c in context.items() if c["status"] == "NOT_PROVIDED"]
    flags.append("SECTOR_CAPITAL_CONSTRAINT_NOT_MODELLED")
    years_of_roe = len(sustainable["candidates"]["years"])
    if entity == "securities" and years_of_roe < 5:
        flags.append("ROE_HISTORY_TOO_SHORT_FOR_CYCLE_NORMALIZATION")
    prop = context.get("proprietary_trading_share_of_earnings", {}).get("value")
    if prop is not None and prop >= PROPRIETARY_SHARE_FLAG:
        flags.append("PROPRIETARY_TRADING_DOMINATES_EARNINGS_ROE_HIGHLY_CYCLICAL")
    if roe_s is not None and roe_s < 0:
        flags.append("NEGATIVE_SUSTAINABLE_ROE")
    payout_ok = payout is not None and 0 <= payout <= 1
    if payout is not None and not payout_ok:
        flags.append("PAYOUT_RATIO_OUTSIDE_0_1_INVALID_ASSUMPTION")
    growth_inconsistent = bool(g is not None and roe_s is not None and payout_ok and g > roe_s * (1 - payout) + 1e-12)
    if growth_inconsistent:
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

    def premium(pb: float | None) -> float | None:
        return None if market_pb is None or pb is None or pb <= 0 else market_pb / pb - 1

    # justified P/B (Gordon)
    m = need("justified_pb_gordon")
    if m is None:
        pb, why = gordon_justified_pb(roe_s, coe, g)
        algebraic = (roe_s - g) / (coe - g) if coe != g else None
        if pb is None and why == "NONPOSITIVE_JUSTIFIED_PB_NOT_MEANINGFUL":
            m = {"status": "NOT_MEANINGFUL_NONPOSITIVE_VALUE", "reason": why, "value": None, "algebraic_diagnostic": algebraic}
        elif pb is None:
            m = {"status": "INVALID_ASSUMPTION_SET", "reason": why, "value": None}
        elif growth_inconsistent:
            m = {"status": "INCONSISTENT_ASSUMPTION", "reason": "GROWTH_EXCEEDS_ROE_TIMES_RETENTION_NOT_SELF_FUNDABLE", "value": None,
                 "algebraic_diagnostic": pb, "sustainable_growth_ceiling": roe_s * (1 - payout)}
        else:
            m = {"status": "AVAILABLE", "value": pb, "implied_equity_value": pb * book0, "formula": "(ROE - g) / (COE - g)",
                 "premium_of_market_pb_to_justified": premium(pb),
                 "interpretation": "CONDITIONAL_ON_SUPPLIED_COE_G_AND_SUSTAINABLE_ROE"}
    methods["justified_pb_gordon"] = m

    # residual income
    m = need("residual_income")
    if m is None:
        if not _valid_fade(fade):
            m = {"status": "INVALID_ASSUMPTION_SET", "reason": f"FADE_YEARS_MUST_BE_INTEGER_1_TO_{MAX_FADE_YEARS}", "value": None}
        else:
            ri = residual_income_pb(roe_s, coe, payout, int(fade))
            if ri["status"] != "AVAILABLE":
                m = {"status": ri["status"], "reason": ri.get("reason"), "value": None, "schedule": ri["schedule"],
                     "algebraic_diagnostic": ri.get("algebraic_diagnostic")}
            else:
                m = {"status": "AVAILABLE", "value": ri["value_over_book"], "implied_equity_value": ri["value_over_book"] * book0,
                     "pv_excess_returns_over_book": ri["pv_excess_returns"], "schedule": ri["schedule"], "terminal_policy": ri["terminal_policy"],
                     "premium_of_market_pb_to_justified": premium(ri["value_over_book"]),
                     "interpretation": "CONDITIONAL_ON_SUPPLIED_COE_PAYOUT_FADE_AND_SUSTAINABLE_ROE"}
    methods["residual_income"] = m

    # reverse: what the market price implies (economically invalid solutions are never AVAILABLE)
    implied: dict[str, Any] = {"status": "ASSUMPTIONS_REQUIRED", "missing": sorted(set(missing["market_implied"])), "value": None}
    if roe_s is not None and market_pb is not None:
        details: dict[str, Any] = {}
        if g is not None:
            details["implied_cost_of_equity_given_g"] = implied_cost_of_equity(roe_s, g, market_pb)
        if coe is not None:
            details["implied_growth_given_coe"] = implied_growth(roe_s, coe, market_pb)
        if details:
            valid = {k: d["value"] for k, d in details.items() if d["status"] == "AVAILABLE"}
            statuses = [d["status"] for d in details.values()]
            top = ("AVAILABLE" if valid else "ECONOMICALLY_INVALID" if "ECONOMICALLY_INVALID" in statuses else statuses[0])
            implied = {"status": top, "value": None, "implied_cost_of_equity_given_g": valid.get("implied_cost_of_equity_given_g"),
                       "implied_growth_given_coe": valid.get("implied_growth_given_coe"), "details": details,
                       "interpretation": "WHAT_THE_MARKET_PRICE_IMPLIES_GIVEN_ONE_USER_ASSUMPTION"}
    methods["market_implied"] = implied

    # propagate input quality and limitations into every method: never a cleaner status than the input
    for k, v in methods.items():
        if v["status"] == "AVAILABLE" and proxy:
            v["status"] = "AVAILABLE_PROXY"
        v["input_quality"] = input_quality
        v["limitations"] = quality_limits + [CAPITAL_LIMITATION]

    # sensitivity grids over user-centred axes only; an invalid cell carries a status and no number
    grids: dict[str, Any] = {}
    step = _num(sensitivity_step)
    if step is None or step <= 0:
        grids = {"status": "INVALID_SENSITIVITY_STEP"} if (coe is not None and roe_s is not None) else {}
    else:
        def cell(res: float | None, reason: str | None, diag: float | None = None) -> dict[str, Any]:
            ok = res is not None and math.isfinite(res) and res > 0
            return {"value": res if ok else None, "status": "AVAILABLE_PROXY" if ok and proxy else "AVAILABLE" if ok else "INVALID_CELL",
                    "reason": None if ok else (reason or "NONPOSITIVE_OR_NON_FINITE_VALUE"), "algebraic_diagnostic": None if ok else diag}

        def gordon_cell(c: float, x: float) -> dict[str, Any]:
            pb, why = gordon_justified_pb(roe_s, c, x)
            return cell(pb, why, (roe_s - x) / (c - x) if c != x else None)

        def ri_cell(r: float, c: float) -> dict[str, Any]:
            res = residual_income_pb(r, c, payout, int(fade))
            return cell(res["value_over_book"], res.get("reason") or res["status"], res.get("algebraic_diagnostic"))

        if coe is not None and g is not None and roe_s is not None:
            coes, gs = axis(coe, step), axis(g, step)
            grids["justified_pb_gordon_coe_by_growth"] = {
                "row_axis": "cost_of_equity", "col_axis": "long_term_growth", "rows": coes, "cols": gs,
                "cells": [[gordon_cell(c, x) for x in gs] for c in coes], "input_quality": input_quality,
                "axis_nature": "USER_CENTRED_GRID_SPACING_NOT_AN_ESTIMATE"}
        if coe is not None and payout_ok and _valid_fade(fade) and roe_s is not None:
            coes, roes = axis(coe, step), axis(roe_s, step)
            grids["residual_income_coe_by_roe"] = {
                "row_axis": "cost_of_equity", "col_axis": "sustainable_roe", "rows": coes, "cols": roes,
                "cells": [[ri_cell(r, c) for r in roes] for c in coes], "input_quality": input_quality,
                "axis_nature": "USER_CENTRED_GRID_SPACING_NOT_AN_ESTIMATE"}

    available = [k for k, v in methods.items() if v["status"] in AVAILABLE_STATES]
    waiting = any(v["status"] == "ASSUMPTIONS_REQUIRED" for v in methods.values())
    if len(available) == len(methods):
        status = "AVAILABLE_PROXY" if proxy else "AVAILABLE"
    elif available:
        status = "PARTIAL"
    else:
        status = "ASSUMPTIONS_REQUIRED" if waiting else "NO_VALID_METHOD"
    return {**base, "status": status, "data_quality_status": "PROXY" if proxy else roe_status,
            "problems": problems, "observations": observations, "input_identity": input_identity, "input_quality": input_quality,
            "methods": methods, "sensitivity": grids,
            "assumptions": {"supplied": {k: {"value": _assumption(assumptions, k), "source": "USER_CONTROLLED"}
                                         for k in ASSUMPTION_NAMES if _assumption(assumptions, k) is not None},
                            "not_supplied": [k for k in ASSUMPTION_NAMES if _assumption(assumptions, k) is None]},
            "sector_context": {"items": context, "flags": sorted(set(flags)),
                               "note": "CONTEXT_ONLY_NEVER_BLOCKS_A_METHOD_AND_NEVER_ASSUMED"},
            "long_term_context": {"normalized_earnings": lt.normalized_earnings(panel), "abnormal_separation": lt.abnormal_earnings_separation(panel)}}
