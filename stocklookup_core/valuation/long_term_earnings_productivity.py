"""Long-term earnings and capital productivity over a normalized annual parent panel.

Pure, deterministic and research-only. It reads a caller-supplied panel of annual records
(consistent unit, ordinarily billion VND) and returns structured measurements with explicit
status, reason and limitations. It performs no I/O, produces no target price, and never
invents an input: a measurement whose operands are absent is ``UNAVAILABLE`` with a reason,
and one missing measurement never blocks an unrelated one.

Record keys (all optional except ``fy``): ``parent_pat``, ``parent_equity`` (period end),
``abnormal_parent_pat`` (caller-estimated after-tax non-recurring parent profit; positive
= gain), ``sales``, ``cfo``, ``capex`` (outflow as a positive number), ``debt``, ``cash``.

Knowledge-time limit: the panel is latest-restated history (``LATEST_RESTATED_NOT_PIT``);
nothing here is point-in-time or audit authority.
"""
from __future__ import annotations

import math
from statistics import median
from typing import Any, Mapping, Sequence

CONTRACT = "long_term_earnings_productivity/v1"
LIMITATIONS = ("LATEST_RESTATED_NOT_PIT", "RESEARCH_ONLY_NO_TARGET_PRICE", "NOT_AUDIT_OR_PIT_AUTHORITY")
# Descriptive thresholds (documented heuristics, not company estimates).
ABNORMAL_DOMINANCE_SHARE = 0.5
CV_STABLE, CV_CYCLICAL = 0.25, 0.75
DEFAULT_WINDOW, MIN_YEARS = 5, 3


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _m(value: float | None = None, reason: str | None = None, status: str | None = None, **extra: Any) -> dict[str, Any]:
    out = {"value": value, "status": status or ("VALID" if value is not None else "UNAVAILABLE"), "reason": reason if value is None else None}
    out.update(extra)
    return out


def normalize_panel(panel: Sequence[Mapping[str, Any]]) -> tuple[dict[int, dict[str, Any]], list[str]]:
    """Index by integer fiscal year. Duplicate years are refused (never silently merged)."""
    by_year: dict[int, dict[str, Any]] = {}
    problems: list[str] = []
    for record in panel or ():
        fy = record.get("fy") if isinstance(record, Mapping) else None
        if isinstance(fy, bool) or not isinstance(fy, int):
            problems.append("PANEL_RECORD_WITHOUT_INTEGER_FY")
            continue
        if fy in by_year:
            problems.append(f"PANEL_DUPLICATE_FY_{fy}")
            by_year[fy] = {"fy": fy, "_conflict": True}
            continue
        by_year[fy] = {k: (_num(v) if k != "fy" else v) for k, v in record.items()}
    return {fy: r for fy, r in by_year.items() if not r.get("_conflict")}, sorted(set(problems))


def _window(years: Sequence[int], window: int) -> list[int]:
    return sorted(years)[-window:]


def roe_series(panel: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Parent ROE per year on average parent equity, reported and abnormal-adjusted."""
    by_year, problems = normalize_panel(panel)
    rows = []
    for fy in sorted(by_year):
        r, prev = by_year[fy], by_year.get(fy - 1) or {}
        pat, eq, eq_prev = r.get("parent_pat"), r.get("parent_equity"), prev.get("parent_equity")
        abnormal = r.get("abnormal_parent_pat")
        row: dict[str, Any] = {"fy": fy, "basis": None, "roe_reported": None, "roe_recurring": None, "reason": None}
        if pat is None or eq is None:
            row["reason"] = "PARENT_PAT_OR_EQUITY_ABSENT"
        elif eq <= 0 or (eq_prev is not None and eq_prev <= 0):
            row["reason"] = "NONPOSITIVE_PARENT_EQUITY_ROE_NOT_MEANINGFUL"
        else:
            if eq_prev is not None:
                denom, row["basis"] = (eq + eq_prev) / 2, "AVERAGE_OF_OPENING_AND_CLOSING_PARENT_EQUITY"
            else:
                denom, row["basis"] = eq, "CLOSING_PARENT_EQUITY_PROXY_NO_PRIOR_YEAR"
            row["roe_reported"] = pat / denom
            if abnormal is not None:
                row["roe_recurring"] = (pat - abnormal) / denom
        rows.append(row)
    return {"contract": CONTRACT, "series": rows, "problems": problems}


def normalized_earnings(panel: Sequence[Mapping[str, Any]], *, window: int = DEFAULT_WINDOW, min_years: int = MIN_YEARS) -> dict[str, Any]:
    """Cycle-normalized parent earnings: median of recurring (abnormal-removed) profit.

    Where no abnormal estimate is supplied for a year the reported profit is used and the
    year is counted as ``reported_unseparated`` -- the result never claims separation it lacks.
    """
    by_year, problems = normalize_panel(panel)
    years = _window([fy for fy, r in by_year.items() if r.get("parent_pat") is not None], window)
    if len(years) < min_years:
        return {"contract": CONTRACT, "normalized_parent_pat": _m(reason=f"FEWER_THAN_{min_years}_YEARS_OF_PARENT_PAT"),
                "years_used": years, "problems": problems, "limitations": list(LIMITATIONS)}
    recurring, reported, separated, unseparated = [], [], [], []
    for fy in years:
        pat, ab = by_year[fy]["parent_pat"], by_year[fy].get("abnormal_parent_pat")
        reported.append(pat)
        if ab is None:
            recurring.append(pat); unseparated.append(fy)
        else:
            recurring.append(pat - ab); separated.append(fy)
    mean = sum(recurring) / len(recurring)
    sd = math.sqrt(sum((x - mean) ** 2 for x in recurring) / len(recurring))
    cv = (sd / abs(mean)) if mean else None
    cls = (None if cv is None else "STABLE" if cv < CV_STABLE else "MODERATELY_VARIABLE" if cv < CV_CYCLICAL else "HIGHLY_CYCLICAL")
    flags = []
    if unseparated:
        flags.append("ABNORMAL_ITEMS_NOT_SEPARATED_FOR_" + "_".join(map(str, unseparated)))
    if any(r < 0 for r in recurring):
        flags.append("LOSS_YEAR_IN_WINDOW")
    return {"contract": CONTRACT, "years_used": years, "problems": problems, "limitations": list(LIMITATIONS),
            "normalized_parent_pat": _m(median(recurring), status="VALID" if not unseparated else "PROXY",
                                         method="MEDIAN_OF_RECURRING_PARENT_PAT"),
            "mean_recurring_parent_pat": _m(mean), "reported_median_parent_pat": _m(median(reported)),
            "coefficient_of_variation": _m(cv, reason="ZERO_MEAN_EARNINGS"), "earnings_variability_class": cls,
            "variability_thresholds": {"stable_below": CV_STABLE, "highly_cyclical_from": CV_CYCLICAL, "nature": "DESCRIPTIVE_HEURISTIC"},
            "loss_years": [fy for fy, r in zip(years, recurring) if r < 0],
            "abnormal_separated_years": separated, "flags": flags}


def abnormal_earnings_separation(panel: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Per-year recurring vs abnormal parent profit, flagging years where abnormal items dominate."""
    by_year, problems = normalize_panel(panel)
    rows = []
    for fy in sorted(by_year):
        pat, ab = by_year[fy].get("parent_pat"), by_year[fy].get("abnormal_parent_pat")
        if pat is None:
            continue
        if ab is None:
            rows.append({"fy": fy, "status": "UNSEPARATED", "reported": pat, "recurring": None, "abnormal": None,
                         "abnormal_share_of_reported": None, "flag": "ABNORMAL_ITEMS_NOT_PROVIDED"})
            continue
        share = None if pat == 0 else abs(ab) / abs(pat)
        rows.append({"fy": fy, "status": "SEPARATED", "reported": pat, "recurring": pat - ab, "abnormal": ab,
                     "abnormal_share_of_reported": share,
                     "flag": "ABNORMAL_DOMINATES_REPORTED_PROFIT" if share is not None and share >= ABNORMAL_DOMINANCE_SHARE else None})
    return {"contract": CONTRACT, "years": rows, "problems": problems, "dominance_share_threshold": ABNORMAL_DOMINANCE_SHARE,
            "limitations": list(LIMITATIONS) + ["ABNORMAL_AMOUNTS_ARE_CALLER_SUPPLIED_ESTIMATES"]}


def incremental_equity_productivity(panel: Sequence[Mapping[str, Any]], *, start_fy: int, end_fy: int) -> dict[str, Any]:
    """Change in recurring parent profit per unit of parent equity added with a one-year lag.

    ``(profit[end] - profit[start]) / (equity[end-1] - equity[start-1])``: capital in place at
    the end of the prior year is what can earn this year's profit. Equity added through new
    share issuance is included on purpose (it is capital deployed); that is stated, not hidden.
    """
    by_year, problems = normalize_panel(panel)

    def recurring(fy: int) -> float | None:
        r = by_year.get(fy) or {}
        pat = r.get("parent_pat")
        return None if pat is None else pat - (r.get("abnormal_parent_pat") or 0.0)

    if end_fy <= start_fy:
        return {"contract": CONTRACT, "incremental_roe": _m(reason="END_FY_MUST_EXCEED_START_FY"), "problems": problems}
    p0, p1 = recurring(start_fy), recurring(end_fy)
    e0, e1 = (by_year.get(start_fy - 1) or {}).get("parent_equity"), (by_year.get(end_fy - 1) or {}).get("parent_equity")
    window = {"start_fy": start_fy, "end_fy": end_fy}
    if None in (p0, p1, e0, e1):
        return {"contract": CONTRACT, "window": window, "problems": problems,
                "incremental_roe": _m(reason="PROFIT_OR_LAGGED_EQUITY_ABSENT_FOR_WINDOW"), "limitations": list(LIMITATIONS)}
    d_eq, d_pat = e1 - e0, p1 - p0
    if d_eq <= 0:
        return {"contract": CONTRACT, "window": window, "problems": problems, "delta_recurring_pat": d_pat, "delta_parent_equity": d_eq,
                "incremental_roe": _m(reason="NO_NET_EQUITY_ADDED_IN_WINDOW", status="NOT_MEANINGFUL"), "limitations": list(LIMITATIONS)}
    return {"contract": CONTRACT, "window": window, "problems": problems, "delta_recurring_pat": d_pat, "delta_parent_equity": d_eq,
            "incremental_roe": _m(d_pat / d_eq, method="DELTA_RECURRING_PAT_OVER_LAGGED_DELTA_PARENT_EQUITY"),
            "limitations": list(LIMITATIONS) + ["INCLUDES_EQUITY_RAISED_BY_SHARE_ISSUANCE", "TWO_POINT_ESTIMATE_SENSITIVE_TO_ENDPOINT_YEARS"]}


def investment_deficit_diagnosis(panel: Sequence[Mapping[str, Any]], *, fy: int | None = None) -> dict[str, Any]:
    """Separate a productive investment phase from financial deterioration, with the evidence used.

    Deterministic rule table over the latest (or given) year and its predecessor:
    * FINANCIAL_DETERIORATION: negative operating cash flow with falling recurring profit, or
      net debt rising while recurring profit falls.
    * PRODUCTIVE_INVESTMENT_PHASE: free cash flow negative because capex exceeds operating cash
      flow while CFO is positive, recurring profit does not fall, and net debt rise (if any) is
      not accompanied by falling profit.
    * NO_DEFICIT / INDETERMINATE otherwise. Missing operands yield UNAVAILABLE, never a guess.
    """
    by_year, problems = normalize_panel(panel)
    if not by_year:
        return {"contract": CONTRACT, "classification": "UNAVAILABLE", "reasons": ["EMPTY_PANEL"], "problems": problems}
    fy = fy if fy is not None else max(by_year)
    cur, prev = by_year.get(fy) or {}, by_year.get(fy - 1) or {}
    cfo, capex = cur.get("cfo"), cur.get("capex")
    if cfo is None or capex is None:
        return {"contract": CONTRACT, "fy": fy, "classification": "UNAVAILABLE", "reasons": ["CFO_OR_CAPEX_ABSENT"], "problems": problems,
                "limitations": list(LIMITATIONS)}
    fcf = cfo - abs(capex)
    rec = lambda r: None if r.get("parent_pat") is None else r["parent_pat"] - (r.get("abnormal_parent_pat") or 0.0)
    p_now, p_prev = rec(cur), rec(prev)
    nd = lambda r: None if r.get("debt") is None or r.get("cash") is None else r["debt"] - r["cash"]
    nd_now, nd_prev = nd(cur), nd(prev)
    profit_falling = None if p_now is None or p_prev is None else p_now < p_prev
    debt_rising = None if nd_now is None or nd_prev is None else nd_now > nd_prev
    evidence = {"fcf": fcf, "cfo": cfo, "capex": abs(capex), "recurring_profit": p_now, "prior_recurring_profit": p_prev,
                "net_debt": nd_now, "prior_net_debt": nd_prev, "profit_falling": profit_falling, "net_debt_rising": debt_rising}
    reasons: list[str] = []
    if fcf >= 0:
        cls = "NO_FREE_CASH_FLOW_DEFICIT"
    elif cfo < 0 and profit_falling is True:
        cls, reasons = "FINANCIAL_DETERIORATION", ["NEGATIVE_CFO_WITH_FALLING_RECURRING_PROFIT"]
    elif debt_rising is True and profit_falling is True:
        cls, reasons = "FINANCIAL_DETERIORATION", ["NET_DEBT_RISING_WITH_FALLING_RECURRING_PROFIT"]
    elif cfo > 0 and profit_falling is False:
        cls, reasons = "PRODUCTIVE_INVESTMENT_PHASE", ["CAPEX_EXCEEDS_POSITIVE_CFO", "RECURRING_PROFIT_NOT_FALLING"]
    else:
        cls, reasons = "INDETERMINATE", ["PROFIT_TREND_OR_DEBT_TREND_UNAVAILABLE_OR_MIXED"]
    return {"contract": CONTRACT, "fy": fy, "classification": cls, "reasons": reasons, "evidence": evidence, "problems": problems,
            "limitations": list(LIMITATIONS) + ["CLASSIFICATION_DOES_NOT_ASSESS_RETURN_ON_THE_NEW_CAPITAL"]}


def sustainable_roe(panel: Sequence[Mapping[str, Any]], *, window: int = DEFAULT_WINDOW, min_years: int = MIN_YEARS) -> dict[str, Any]:
    """Through-cycle ROE candidate: median recurring parent ROE over up to ``window`` valid years.

    Years with only the reported (unseparated) ROE use it and demote the result to PROXY.
    """
    series = roe_series(panel)["series"]
    usable = []
    for row in series:
        roe = row["roe_recurring"] if row["roe_recurring"] is not None else row["roe_reported"]
        if roe is not None:
            usable.append((row["fy"], roe, row["roe_recurring"] is None, row["basis"] != "AVERAGE_OF_OPENING_AND_CLOSING_PARENT_EQUITY"))
    usable = usable[-window:]
    latest = next((r for r in reversed(series) if r["roe_reported"] is not None), None)
    candidates = {"latest_reported": None if latest is None else latest["roe_reported"],
                  "median_recurring": None, "mean_recurring": None, "min": None, "max": None, "years": [u[0] for u in usable]}
    if len(usable) < min_years:
        return {"contract": CONTRACT, "sustainable_roe": _m(reason=f"FEWER_THAN_{min_years}_VALID_ROE_YEARS"), "candidates": candidates,
                "limitations": list(LIMITATIONS)}
    vals = [u[1] for u in usable]
    candidates.update(median_recurring=median(vals), mean_recurring=sum(vals) / len(vals), min=min(vals), max=max(vals))
    unsep = [u[0] for u in usable if u[2]]
    closing_proxy = [u[0] for u in usable if u[3]]
    return {"contract": CONTRACT, "candidates": candidates, "limitations": list(LIMITATIONS),
            "sustainable_roe": _m(median(vals), status="VALID" if not (unsep or closing_proxy) else "PROXY",
                                  method="MEDIAN_RECURRING_PARENT_ROE", unseparated_years=unsep,
                                  closing_equity_proxy_years=closing_proxy)}


def long_term_profile(panel: Sequence[Mapping[str, Any]], *, entity_class: str = "corporate") -> dict[str, Any]:
    """Single consumer-facing bundle. Each member is independent; one failing never blocks another."""
    by_year, _ = normalize_panel(panel)
    years = sorted(by_year)
    out: dict[str, Any] = {"contract": CONTRACT, "entity_class": entity_class, "unit_note": "UNIT_AS_SUPPLIED_BY_CALLER",
                           "roe": roe_series(panel), "normalized_earnings": normalized_earnings(panel),
                           "abnormal_separation": abnormal_earnings_separation(panel), "sustainable_roe": sustainable_roe(panel),
                           "limitations": list(LIMITATIONS)}
    out["incremental_equity_productivity"] = (incremental_equity_productivity(panel, start_fy=years[-4] if len(years) >= 4 else years[0], end_fy=years[-1])
                                              if len(years) >= 2 else {"incremental_roe": _m(reason="FEWER_THAN_2_YEARS")})
    if entity_class == "corporate":
        out["investment_deficit_diagnosis"] = investment_deficit_diagnosis(panel)
    else:
        out["investment_deficit_diagnosis"] = {"contract": CONTRACT, "classification": "NOT_APPLICABLE",
                                               "reasons": ["CFO_CAPEX_FRAMEWORK_NOT_MEANINGFUL_FOR_FINANCIAL_INSTITUTIONS"]}
    return out
