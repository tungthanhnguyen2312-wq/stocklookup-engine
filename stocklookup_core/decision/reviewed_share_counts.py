"""Private overlay: common shares outstanding read from an issuer notice when the retained count is stale.

Fills a missing market cap, and restates one built on a lagged provider count. A company whose price already
went ex-rights or ex-bonus while the new shares are not issued yet does not belong in the config.
"""
import math
import re

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_share_counts_v1.json"
STATUS = "REVIEWED_ISSUER_SHARES"
STALE = ("PROVIDER_REPORTED_STALE", "OFFICIAL_REGISTERED_SHARES_STALE_EVENT")
# Two official counts disagree, so the engine withholds the market cap; a later issuer notice settles it.
# The provider count is older than an issue the company has already completed.
LAGGED = "PROVIDER_REPORTED_LAGGED"
ISSUED_AFTER_REPORT = "SHARES_ISSUED_AFTER_REPORT"
# The provider counts every issued share, including the parent's own shares held inside the group.
HELD_INSIDE_GROUP = "SHARES_HELD_INSIDE_GROUP"
TREASURY = "TREASURY_SHARES_EXCLUDED"
REDUCED_AFTER_REPORT = "SHARES_REDUCED_AFTER_REPORT"
EXCLUSIONS = {"group_held_shares": HELD_INSIDE_GROUP, "treasury_shares": TREASURY}
MIN_CHANGE = 0.01
CONFLICT = "VSDC_REGISTERED_COUNT_BELOW_LATER_EXCHANGE_CIRCULATING_COUNT"
CAP_SHARE_BASIS_UNAVAILABLE = "PROVIDER_SHARE_BASIS_UNAVAILABLE"
KEYS = {"ticker", "common_shares_outstanding", "effective_date", "checked_through", "source_url", "basis_vi"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "show_until", "items"}
            or data["contract_version"] != "reviewed_share_counts/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip() or not isinstance(data["items"], list)):
        raise ValueError("Invalid share count contract")
    until, seen = iso_date(data["show_until"]), set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) - EXCLUSIONS.keys() - {"published_date"} != KEYS
                or len(set(item) & EXCLUSIONS.keys()) > 1
                or any(type(item[k]) is not int or item[k] <= 0 for k in EXCLUSIONS if k in item)
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["ticker"] in seen or type(item["common_shares_outstanding"]) is not int
                or item["common_shares_outstanding"] <= 0 or not https_url(item["source_url"])
                or not isinstance(item["basis_vi"], str) or not item["basis_vi"].strip()
                or not iso_date(item["effective_date"]) <= iso_date(item["checked_through"]) < until
                or not iso_date(item.get("published_date", item["effective_date"])) <= iso_date(item["checked_through"])):
            raise ValueError("Invalid share count item")
        seen.add(item["ticker"])
    return data


def by_ticker(data, session):
    """Items that apply to this session."""
    day = iso_date(session)
    if day > iso_date(data["show_until"]):
        return {}
    return {item["ticker"]: item for item in data["items"]
            if iso_date(item["effective_date"]) <= day and iso_date(item.get("published_date", item["effective_date"])) <= day}


def market_values(record, item, session):
    """Market cap from this session's close and the reviewed count; {} when the engine's own count is not stale."""
    cap = (record.get("methods") or {}).get("market_cap") or {}
    if record.get("share_status") not in STALE and CONFLICT not in (cap.get("blocker_reason_codes") or ()):
        return {}
    try:
        block = record["calculation_readiness_context"]["calculation_readiness"][0]["market_capitalisation"]
        price = block["terms"]["session_price"]
    except (KeyError, IndexError, TypeError):
        return {}
    if cap.get("price_session") != session or cap.get("value") is not None \
            or isinstance(price, bool) or not isinstance(price, (int, float)) or not 0 < price < 10_000_000:
        return {}
    return {"market_cap_vnd": float(price) * item["common_shares_outstanding"], "price_vnd": float(price),
            "share_status": STATUS, "reviewed_share_count": {key: item[key] for key in sorted(item) if key != "ticker"}}


def replace_lagged_count(row, item):
    """Restate a lagged count for a completed change or a documented exclusion.

    A later capital change can leave the last report's equity and debt out of date. An exclusion already
    reflected in the report preserves the existing eligibility of each ratio.
    """
    price, cap, metrics = row.get("price_vnd"), row.get("market_cap_vnd"), row["metrics"]
    if row.get("share_status") != LAGGED or not cap:
        return False
    try:
        cap_date = iso_date(row.get("market_cap_share_basis_date"))
    except ValueError:
        cap_date = None
    if cap_date is None or not price:
        row["market_cap_basis_conflict"] = CAP_SHARE_BASIS_UNAVAILABLE
        ev = metrics.get("ev_sales")
        if ev and ev.get("value") is not None:
            ev.update(value=None, status="INPUT_BLOCKED", screen_eligible=False, is_actionable=False,
                      blocker_reason_codes=[*(ev.get("blocker_reason_codes") or ()), CAP_SHARE_BASIS_UNAVAILABLE],
                      screen_ineligible_reasons=[*(ev.get("screen_ineligible_reasons") or ()), CAP_SHARE_BASIS_UNAVAILABLE])
        return False
    # An entry only checked through an earlier date cannot judge a newer provider count.
    if cap_date > iso_date(item["checked_through"]):
        return False
    count = item["common_shares_outstanding"]
    factor = count * price / cap
    exclusion = next((key for key in EXCLUSIONS if key in item), None)
    if not math.isclose(cap / price, count, rel_tol=0, abs_tol=0.01) and (exclusion or abs(factor - 1) > MIN_CHANGE):
        row["market_cap_basis_conflict"] = "REVIEWED_SHARE_COUNT_MISMATCH"
        ev = metrics.get("ev_sales")
        if ev and ev.get("value") is not None:
            ev.update(screen_eligible=False, screen_ineligible_reasons=[
                *(ev.get("screen_ineligible_reasons") or ()), row["market_cap_basis_conflict"]])
    # Restating the paired ratios also requires their own dates to fit the reviewed evidence.
    paired = [metrics.get(name) or {} for name in ("pe_ttm", "pb", "eps_ttm", "bvps")]
    paired_date = max(cell.get("share_basis_date") or "" for cell in paired)
    if paired_date > item["checked_through"]:
        return False
    if exclusion:
        # A filing date alone cannot distinguish a buyback from a count that includes own shares.
        issued = count + item[exclusion]
        if not math.isclose(cap / price, issued, rel_tol=0, abs_tol=0.01):
            return False
        reason = EXCLUSIONS[exclusion]
    else:
        if (cap_date >= iso_date(item["effective_date"]) or paired_date >= item["effective_date"]
                or abs(factor - 1) <= MIN_CHANGE):
            return False
        # A ratio without a date may already use the new count; scaling it again would inflate it.
        if any(cell.get("value") is not None and not cell.get("share_basis_date") for cell in paired):
            return False
        reason = ISSUED_AFTER_REPORT if factor > 1 else REDUCED_AFTER_REPORT
    row.pop("market_cap_basis_conflict", None)
    row.update(market_cap_vnd=float(price) * item["common_shares_outstanding"], share_status=STATUS,
               market_cap_share_basis_date=item["effective_date"],
               reviewed_share_count={key: item[key] for key in sorted(item) if key != "ticker"})
    for name, scale in (("pe_ttm", factor), ("pb", factor), ("eps_ttm", 1 / factor), ("bvps", 1 / factor),
                        ("ev_sales", None)):
        cell = metrics.get(name)
        if not cell or cell.get("value") is None:
            continue
        if scale is None:  # enterprise value cannot be restated from the ratio alone
            metrics[name] = {"value": None, "status": "INPUT_BLOCKED", "method": cell.get("method"),
                             "blocker_reason_codes": [reason]}
            continue
        if name == "bvps" and cell.get("share_count_used"):
            # BVPS can already be on the outstanding count when the cap still uses issued shares.
            scale = cell["share_count_used"] / count
        cell.update(value=cell["value"] * scale, share_basis_date=item["effective_date"])
        if not exclusion:
            cell.update(screen_eligible=False, screen_ineligible_reasons=[
                *(cell.get("screen_ineligible_reasons") or ()), reason])
        if "share_count_used" in cell:
            cell["share_count_used"] = item["common_shares_outstanding"]
    pb, bvps = metrics.get("pb") or {}, metrics.get("bvps") or {}
    if bvps.get("value") is not None and not pb.get("screen_eligible"):
        reasons = list(dict.fromkeys([
            *(bvps.get("screen_ineligible_reasons") or ()),
            *(pb.get("screen_ineligible_reasons") or ()),
        ]))
        bvps.update(screen_eligible=False, screen_ineligible_reasons=reasons)
    return True
