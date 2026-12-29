"""Private overlay: EV/Sales from net revenue, debt and cash read in the original filings.

Net revenue was accepted only where net revenue - cost of sales = gross profit holds on the printed page, in the same
column as the parent profit already reviewed for that period. EV follows the engine: market cap + interest-bearing
debt + minority interest at book value - cash and cash equivalents; term deposits are not deducted. Minority interest was
accepted only where total equity minus it equals the parent equity already reviewed; it is null where that failed.
For a fiscal year that does not end on 31/12 the "year to date" is that of the fiscal year; both are 0 when it has just closed.
"""
import re

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json

CONFIG = "reviewed_revenue_v1.json"
FIELDS = ("revenue_fy_vnd", "revenue_ytd_vnd", "revenue_prior_ytd_vnd", "minority_interest_vnd",
          "gross_profit_fy_vnd", "gross_profit_ytd_vnd", "gross_profit_prior_ytd_vnd")
OBSERVE_ONLY = "REVIEWED_REVENUE_WITHOUT_QUALIFIED_PRICE_BASIS"


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "period_end", "items"}
            or data["contract_version"] != "reviewed_revenue/v1" or data["period_end"] != "2026-09-30"
            or not isinstance(data["policy"], str) or not isinstance(data["items"], dict)):
        raise ValueError("Invalid revenue contract")
    for ticker, item in data["items"].items():
        if (not re.fullmatch(r"[A-Z0-9]{3}", ticker) or not isinstance(item, list) or len(item) != len(FIELDS)
                or any(type(v) is not int or v < 0 for v in item[:3]) or not item[0] or item[0] < item[2]
                or (item[1] == 0) != (item[2] == 0)
                or item[3] is not None and type(item[3]) is not int
                or any(type(g) is not int or g > v for g, v in zip(item[4:], item[:3]))):
            raise ValueError("Invalid revenue item")
    return data


def apply(payload, data, profit_data, debt_items):
    """Fill or renew EV/Sales in place; returns the number of cells written."""
    counts = {"ev_sales": 0}
    if payload.get("status") != "AVAILABLE" or not data["period_end"] < payload["session"] <= profit_data["show_until"]:
        return counts
    profits = {i["ticker"]: i for i in profit_data["items"]}
    debts = {i["ticker"]: i for i in debt_items
             if i["as_of_date"] == data["period_end"] and i["published_date"] <= payload["session"]}
    for row in payload["rows"]:
        ticker, metrics = row["ticker"], row["metrics"]
        item, owed = data["items"].get(ticker), debts.get(ticker)
        # a company whose profit comes from another source has only the filing its debt was read in
        profit = profits.get(ticker) or owed and {**owed, "scope": "consolidated", "ytd_url": owed["source_url"]}
        cap, old = row.get("market_cap_vnd"), metrics.get("ev_sales") or {}
        if (not item or not profit or not owed or not cap or row.get("entity_class") != "corporate"
                or profit["published_date"] > payload["session"]):
            continue
        fy, ytd, prior, minority, _, gross, gross_prior = item
        # months of the current fiscal year up to the period end: 9 for a calendar year, 0 for a year that has just closed
        months = (int(data["period_end"][5:7]) - int(profit.get("fiscal_year_end", "12-31")[:2])) % 12
        if (months == 0) != (ytd == 0):
            continue
        revenue = fy + ytd - prior
        row["reviewed_revenue"] = {"ttm_vnd": revenue}
        if months == 9:
            row["reviewed_revenue"]["ytd_growth"] = ytd / prior - 1
            margins = gross / ytd, gross_prior / prior
            if max(map(abs, margins)) <= 1:  # beyond that the revenue is too small for a margin to mean anything
                row["reviewed_revenue"]["ytd_gross_margin"], row["reviewed_revenue"]["prior_ytd_gross_margin"] = margins
        elif months:  # kept apart: the screens compare the same nine months of every company
            row["reviewed_revenue"].update(fiscal_months=months, fiscal_growth=ytd / prior - 1)
        held = [owed[k] for k in ("short_term_debt_vnd", "long_term_debt_vnd", "cash_vnd")] + [minority]
        if None in held or (old.get("value") is not None and (old.get("period_end") or "") >= data["period_end"]):
            continue
        reviewed = row.get("reviewed_share_count")
        if row.get("market_cap_basis_conflict"):
            continue
        if reviewed and (not row.get("price_vnd") or cap != row["price_vnd"] * reviewed["common_shares_outstanding"]):
            continue
        value = (cap + held[0] + held[1] - held[2] + minority) / revenue
        if not 0 < value <= 100:  # net cash above the market cap, or a company with almost no revenue
            continue
        pb = metrics.get("pb") or {}
        qualified = pb.get("value") is not None and pb.get("period_end") == data["period_end"]
        metrics["ev_sales"] = {
            **{k: pb[k] for k in ("warnings", "price_basis", "last_trade_session", "price_age_sessions",
                                  "price_freshness") if qualified and k in pb},
            "value": value, "status": "RESEARCH_USABLE", "method": "EV/Sales", "tier": "REVIEWED_ORIGINAL_FILING",
            "provider": "BCTC gốc", "label": None, "calculation_basis": "research_EV / TTM_revenue",
            "statement_scope": profit["scope"], "earnings_attribution": None, "period_end": data["period_end"],
            "reporting_period": profit_data["reporting_period"], "period_basis": profit_data["reporting_period"],
            "source_url": profit["ytd_url"], "is_actionable": False,
            "screen_eligible": bool(qualified and pb.get("screen_eligible")),
            "screen_ineligible_reasons": list(pb.get("screen_ineligible_reasons") or ()) if qualified else [OBSERVE_ONLY]}
        metrics["ev_sales"].setdefault("warnings", [])
        if reviewed:
            metrics["ev_sales"]["share_basis_date"] = reviewed["effective_date"]
        elif row.get("market_cap_share_basis_date"):
            metrics["ev_sales"]["share_basis_date"] = row["market_cap_share_basis_date"]
        counts["ev_sales"] += 1
    for name, eligible in (("coverage", False), ("screen_eligible_coverage", True)):
        if "ev_sales" in (payload.get(name) or {}):
            payload[name]["ev_sales"] = sum(
                1 for row in payload["rows"] if (row["metrics"].get("ev_sales") or {}).get("value") is not None
                and (not eligible or row["metrics"]["ev_sales"].get("screen_eligible") is True))
    return counts
