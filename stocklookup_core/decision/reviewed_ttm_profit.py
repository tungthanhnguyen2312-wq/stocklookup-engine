"""Private overlay: trailing twelve month parent profit bridged from two original filings.

TTM = full year 2025 (audited) + nine months 2026 - nine months 2025 (as printed in the Q3/2026 report).
A company whose fiscal year does not end on 31/12 carries ``fiscal_year_end``: its last full fiscal year + the current
fiscal year to date - the same months a year earlier. When that fiscal year closed on ``period_end`` the last two are 0.
Fills only empty P/E, EPS and ROE cells, and a P/B and book value whose equity is older than the bridge. Quarterly
earnings-quality checks are not possible on this bridge, so the earnings cells are never screen-eligible.
"""
import re

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, inside_ttm, iso_date

CONFIG = "reviewed_ttm_profit_v1.json"
PROVIDER = "BCTC gốc"
TIER = "REVIEWED_ORIGINAL_FILING"
OBSERVE_ONLY = "EARNINGS_QUALITY:REVIEWED_TTM_BRIDGE_ONLY"
ONE_OFF = "EARNINGS_QUALITY:REVIEWED_ONE_OFF_ITEMS"
Q4_HEAVY = "EARNINGS_QUALITY:LAST_YEAR_Q4_OVER_HALF"
MONEY = ("parent_pat_fy_vnd", "parent_pat_ytd_vnd", "parent_pat_prior_ytd_vnd")
KEYS = {"ticker", "scope", *MONEY, "parent_equity_vnd", "published_date", "fy_url", "fy_sha256",
        "ytd_url", "ytd_sha256"}
FISCAL_YEAR_ENDS = ("03-31", "06-30", "09-30")  # optional "fiscal_year_end"; absent means 31/12


def _fiscal_year_ok(item, end):
    closed = item["fiscal_year_end"] == f"{end:%m-%d}"
    return item["fiscal_year_end"] in FISCAL_YEAR_ENDS and (
        not closed or item.get("parent_pat_ytd_vnd") == item.get("parent_pat_prior_ytd_vnd") == 0)


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "period_end", "reporting_period", "show_until", "items"}
            or data["contract_version"] != "reviewed_ttm_profit/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["reporting_period"], str)
            or not re.fullmatch(r"20\d\d-Q[1-3]", data["reporting_period"])
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid TTM profit contract")
    end = iso_date(data["period_end"])
    if data["reporting_period"] != f"{end.year}-Q{(end.month + 2) // 3}" or iso_date(data["show_until"]) <= end:
        raise ValueError("Invalid TTM profit period")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) - {"fiscal_year_end"} != KEYS
                or ("fiscal_year_end" in item and not _fiscal_year_ok(item, end))
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["ticker"] in seen or item["scope"] not in ("consolidated", "company")
                or any(type(item[k]) is not int for k in (*MONEY, "parent_equity_vnd"))
                or not https_url(item["fy_url"]) or not https_url(item["ytd_url"])
                or any(not isinstance(item[k], str) or not re.fullmatch(r"[0-9a-f]{64}", item[k])
                       for k in ("fy_sha256", "ytd_sha256"))
                or iso_date(item["published_date"]) <= end):
            raise ValueError("Invalid TTM profit item")
        seen.add(item["ticker"])
    return data


def ttm(item):
    return item["parent_pat_fy_vnd"] + item["parent_pat_ytd_vnd"] - item["parent_pat_prior_ytd_vnd"]


def _cell(data, item, base, value, method, basis, **extra):
    cell = {"value": value, "status": "RESEARCH_USABLE", "method": method, "tier": TIER, "provider": PROVIDER,
            "label": None, "calculation_basis": basis, "statement_scope": item["scope"],
            "earnings_attribution": "PARENT_ATTRIBUTABLE", "period_end": data["period_end"],
            "reporting_period": data["reporting_period"], "period_basis": data["reporting_period"],
            "share_basis_date": base.get("share_basis_date"), "warnings": list(base.get("warnings") or []),
            "source_url": item["ytd_url"], "prior_year_source_url": item["fy_url"], **extra}
    for key in ("price_basis", "last_trade_session", "price_age_sessions", "price_freshness"):
        if key in base:
            cell[key] = base[key]
    return cell


# Share bases whose market cap may stand on its own when the engine has no P/B (insurers, unclassified companies).
SHARE_STATUSES = ("PROVIDER_REPORTED_LAGGED", "OFFICIAL_REGISTERED_SHARES", "REVIEWED_ISSUER_SHARES")


def _without_pb(row):
    """Basis for a row that has a qualified market cap but no P/B; None when anything about it is under review."""
    if row.get("share_status") not in SHARE_STATUSES or row.get("row_warnings") or row.get("review_hold") \
            or row.get("price_basis_review"):
        return None
    return {"status": (row["metrics"].get("pb") or {}).get("status"), "screen_eligible": False, "is_actionable": False,
            "share_basis_date": (row.get("reviewed_share_count") or {}).get("effective_date"),
            "screen_ineligible_reasons": [OBSERVE_ONLY]}


def _one_off(row, data):
    return any(group["pbt_period_vnd"] > 0 and group["gains_total_vnd"] * 4 >= group["pbt_period_vnd"]
               and inside_ttm(group, data["reporting_period"])
               for group in (row.get("earnings_quality") or {}).get("reviewed_one_off_items") or ())


def _without_market_cap(item, row, data, counts):
    """No usable price or share count this session: ROE needs neither, and a loss is a loss."""
    metrics = row["metrics"]
    profit, equity = ttm(item), item["parent_equity_vnd"]
    roe, pe = metrics.get("roe_ttm") or {}, metrics.get("pe_ttm") or {}
    if equity > 0 and roe.get("value") is None and roe.get("status") in (None, "INPUT_BLOCKED"):
        metrics["roe_ttm"] = _cell(data, item, {}, profit / equity, "ROE_TTM", "TTM_parent_profit / ending_equity_PROXY",
                                   screen_eligible=False, is_actionable=False,
                                   screen_ineligible_reasons=[*([ONE_OFF] if _one_off(row, data) else []), OBSERVE_ONLY])
        counts["roe_ttm"] += 1
    # The engine divides its latest equity by the current share count. After a capital raise that equity can be older
    # than the count (HU1: Q1 equity over 25 million shares), so the newer reviewed equity takes its place.
    old = metrics.get("bvps") or {}
    shares = old.get("share_count_used")
    if equity > 0 and shares and old.get("value") is not None and (old.get("period_end") or "") < data["period_end"]:
        metrics["bvps"] = _cell(data, item, old, equity / shares, "BVPS",
                                "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED",
                                equity_basis="PARENT_EQUITY_EXCLUDES_NCI", share_count_used=shares,
                                **{k: old[k] for k in ("screen_eligible", "screen_ineligible_reasons",
                                                       "is_actionable") if k in old})
    if profit <= 0 and pe.get("value") is None and pe.get("status") in (None, "INPUT_BLOCKED"):
        metrics["pe_ttm"] = {"value": None, "status": "PE_NOT_MEANINGFUL", "method": "P/E_TTM",
                             "blocker_reason_codes": ["REVIEWED_TTM_LOSS"]}
        counts["loss_making"] += 1


def apply(payload, data):
    """Mutate the index payload in place; returns the number of cells filled per column."""
    counts = {"pe_ttm": 0, "eps_ttm": 0, "roe_ttm": 0, "pb": 0, "loss_making": 0}
    session = iso_date(payload["session"])
    if payload.get("status") != "AVAILABLE" or session > iso_date(data["show_until"]):
        return counts
    items = {item["ticker"]: item for item in data["items"] if iso_date(item["published_date"]) <= session}
    for row in payload["rows"]:
        item, cap, metrics = items.get(row["ticker"]), row.get("market_cap_vnd"), row["metrics"]
        pb = metrics.get("pb") or {}
        # The price and share basis are the ones already qualified for this company's P/B, or for its market cap.
        if item is not None and cap and pb.get("value") is None:
            pb = _without_pb(row)
        if item is not None and not cap:
            _without_market_cap(item, row, data, counts)
            continue
        if item is None or not cap or cap <= 0 or pb is None:
            continue
        equity, profit = item["parent_equity_vnd"], ttm(item)
        one_off = _one_off(row, data)
        # The bridge does give one single quarter: last year's Q4 = full year - nine months.
        # Only a calendar year gives it: other year ends leave two or four quarters in the difference.
        q4_heavy = "fiscal_year_end" not in item and 2 * (item["parent_pat_fy_vnd"] - item["parent_pat_prior_ytd_vnd"]) > profit > 0
        observe = {"screen_eligible": False, "is_actionable": False,
                   "screen_ineligible_reasons": [*([ONE_OFF] if one_off else []), *([Q4_HEAVY] if q4_heavy else []), OBSERVE_ONLY,
                                                 *(r for r in pb.get("screen_ineligible_reasons") or [] if r != OBSERVE_ONLY)]}

        def empty(name):
            cell = metrics.get(name) or {}
            return cell.get("value") is None and cell.get("status") in (None, "INPUT_BLOCKED")

        def put(name, value, method, basis):
            metrics[name] = _cell(data, item, pb, value, method, basis, **observe)
            counts[name] += 1

        if empty("pe_ttm"):
            if profit > 0:
                put("pe_ttm", cap / profit, "P/E_TTM", "current_market_cap / (FY2025 + 9M2026 - 9M2025) parent profit"
                    if "fiscal_year_end" not in item else
                    f"current_market_cap / parent profit of four quarters to {data['period_end']} "
                    f"(fiscal year ends {item['fiscal_year_end']})")
            else:
                metrics["pe_ttm"] = {"value": None, "status": "PE_NOT_MEANINGFUL", "method": "P/E_TTM",
                                     "blocker_reason_codes": ["REVIEWED_TTM_LOSS"]}
                counts["loss_making"] += 1
        price = row.get("price_vnd")
        if empty("eps_ttm") and price and price > 0:
            put("eps_ttm", profit * price / cap, "EPS_TTM_PROXY_CURRENT_SHARES",
                "TTM_parent_profit / current_share_count_NOT_WEIGHTED_AVERAGE")
        if equity > 0:
            if empty("roe_ttm"):
                put("roe_ttm", profit / equity, "ROE_TTM", "TTM_parent_profit / ending_equity_PROXY")
            if pb.get("status") != "NOT_APPLICABLE" and (pb.get("period_end") or "") < data["period_end"]:
                metrics["pb"] = _cell(data, item, pb, cap / equity, "P/B", "current_market_cap / reported_equity",
                                      equity_basis="PARENT_EQUITY_EXCLUDES_NCI",
                                      **{k: pb[k] for k in ("screen_eligible", "screen_ineligible_reasons",
                                                            "is_actionable") if k in pb})
                counts["pb"] += 1
                old = metrics.get("bvps") or {}
                if price and price > 0 and (old.get("period_end") or "") < data["period_end"]:
                    metrics["bvps"] = _cell(data, item, pb, equity * price / cap, "BVPS",
                                            "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED",
                                            share_count_used=round(cap / price),
                                            equity_basis="PARENT_EQUITY_EXCLUDES_NCI",
                                            **{k: pb[k] for k in ("screen_eligible", "screen_ineligible_reasons",
                                                                  "is_actionable") if k in pb})
    for name, eligible in (("coverage", False), ("screen_eligible_coverage", True)):
        for key in payload[name]:
            payload[name][key] = sum(
                1 for row in payload["rows"] if (row["metrics"].get(key) or {}).get("value") is not None
                and (not eligible or row["metrics"][key].get("screen_eligible") is True))
    return counts
