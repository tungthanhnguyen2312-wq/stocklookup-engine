"""Private overlay: parent equity read from a newer filing for companies whose retained book value is old.

Only an existing P/B or BVPS from an earlier period is renewed, on the price and share basis the engine already
qualified for that cell. Nothing is filled in for a company the engine could not value.
"""
import re

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_book_value_v1.json"
KEYS = {"ticker", "period_end", "scope", "total_equity_vnd", "minority_interest_vnd", "source_url", "page"}
SCOPES = ("consolidated", "company", "combined")


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "read_date", "items"}
            or data["contract_version"] != "reviewed_book_value/v1" or not isinstance(data["items"], list)
            or not isinstance(data["policy"], str) or not data["policy"].strip()):
        raise ValueError("Invalid book value contract")
    read, seen = iso_date(data["read_date"]), set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS or not isinstance(item["ticker"], str)
                or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"]) or item["ticker"] in seen
                or item["scope"] not in SCOPES or not iso_date(item["period_end"]) < read
                or not re.fullmatch(r"\d{4}-(03-31|06-30|09-30|12-31)", item["period_end"])
                or any(type(item[k]) is not int for k in ("total_equity_vnd", "minority_interest_vnd", "page"))
                or item["total_equity_vnd"] - item["minority_interest_vnd"] <= 0 or item["page"] < 1
                or not https_url(item["source_url"])):
            raise ValueError("Invalid book value item")
        seen.add(item["ticker"])
    return data


def apply(payload, data):
    """Renew older P/B and BVPS cells in place; returns the number of cells changed per column."""
    counts = {"pb": 0, "bvps": 0}
    if payload.get("status") != "AVAILABLE" or iso_date(payload["session"]) < iso_date(data["read_date"]):
        return counts
    items = {item["ticker"]: item for item in data["items"]}
    for row in payload["rows"]:
        item = items.get(row["ticker"])
        if item is None:
            continue
        equity = item["total_equity_vnd"] - item["minority_interest_vnd"]
        price, cap, metrics = row.get("price_vnd"), row.get("market_cap_vnd"), row["metrics"]
        # P/B and BVPS must use the same count when both are renewed from this filing.
        shares = round(cap / price) if cap and price else (metrics.get("bvps") or {}).get("share_count_used")
        for name, value, basis in (
                ("pb", cap / equity if cap else None, "current_market_cap / reported_equity"),
                ("bvps", equity / shares if shares else None,
                 "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED")):
            old = metrics.get(name) or {}
            if value is None or old.get("value") is None or not old.get("period_end") \
                    or old["period_end"] >= item["period_end"]:
                continue
            period = f"{item['period_end'][:4]}-Q{int(item['period_end'][5:7]) // 3}"
            metrics[name] = {**{k: v for k, v in old.items() if k != "algolab_snapshot_identity"},
                             "value": value, "tier": "REVIEWED_ORIGINAL_FILING", "provider": "BCTC gốc", "label": None,
                             "calculation_basis": basis, "statement_scope": item["scope"],
                             "earnings_attribution": None, "equity_basis": "PARENT_EQUITY_EXCLUDES_NCI",
                             "period_end": item["period_end"], "reporting_period": period, "period_basis": period,
                             "source_url": item["source_url"]}
            if name == "bvps":
                metrics[name]["share_count_used"] = shares
                pb = metrics.get("pb") or {}
                if cap and price and pb.get("share_basis_date"):
                    metrics[name]["share_basis_date"] = pb["share_basis_date"]
            counts[name] += 1
    return counts
