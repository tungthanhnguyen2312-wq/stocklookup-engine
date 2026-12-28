"""Private overlay: common shares outstanding read from an issuer notice when the retained count is stale.

Fills a missing market cap, and restates one built on a lagged provider count. A company whose price already
went ex-rights or ex-bonus while the new shares are not issued yet does not belong in the config.
"""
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
QUARTER_ENDS = ("03-31", "06-30", "09-30", "12-31")
MIN_CHANGE = 0.01
CONFLICT = "VSDC_REGISTERED_COUNT_BELOW_LATER_EXCHANGE_CIRCULATING_COUNT"
KEYS = {"ticker", "common_shares_outstanding", "effective_date", "checked_through", "source_url", "basis_vi"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "show_until", "items"}
            or data["contract_version"] != "reviewed_share_counts/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip() or not isinstance(data["items"], list)):
        raise ValueError("Invalid share count contract")
    until, seen = iso_date(data["show_until"]), set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["ticker"] in seen or type(item["common_shares_outstanding"]) is not int
                or item["common_shares_outstanding"] <= 0 or not https_url(item["source_url"])
                or not isinstance(item["basis_vi"], str) or not item["basis_vi"].strip()
                or not iso_date(item["effective_date"]) <= iso_date(item["checked_through"]) < until):
            raise ValueError("Invalid share count item")
        seen.add(item["ticker"])
    return data


def by_ticker(data, session):
    """Items that apply to this session."""
    day = iso_date(session)
    if day > iso_date(data["show_until"]):
        return {}
    return {item["ticker"]: item for item in data["items"] if iso_date(item["effective_date"]) <= day}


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
            "share_status": STATUS, "reviewed_share_count": {key: item[key] for key in sorted(KEYS - {"ticker"})}}


def replace_lagged_count(row, item):
    """Restate a row whose provider count misses a completed issue of more than 1%.

    The last report's equity and debt do not include that issue, so every share-based ratio leaves the screens.
    A lower count read from the report itself is different: its equity already leaves those shares out, so the
    restated ratios stay in the screens, and a later provider date does not make the issued count right.
    """
    price, cap, metrics = row.get("price_vnd"), row.get("market_cap_vnd"), row["metrics"]
    dates = [cell["share_basis_date"] for cell in metrics.values() if cell and cell.get("share_basis_date")]
    if row.get("share_status") != LAGGED or not price or not cap or not dates:
        return False
    factor = item["common_shares_outstanding"] * price / cap
    held = factor < 1 and item["effective_date"][5:] in QUARTER_ENDS
    known = max(dates) <= item["checked_through"] if held else max(dates) < item["effective_date"]
    if not known or abs(factor - 1) <= MIN_CHANGE:
        return False
    row.update(market_cap_vnd=float(price) * item["common_shares_outstanding"], share_status=STATUS,
               reviewed_share_count={key: item[key] for key in sorted(KEYS - {"ticker"})})
    for name, scale in (("pe_ttm", factor), ("pb", factor), ("eps_ttm", 1 / factor), ("bvps", 1 / factor),
                        ("ev_sales", None)):
        cell = metrics.get(name)
        if not cell or cell.get("value") is None:
            continue
        if scale is None:  # enterprise value cannot be restated from the ratio alone
            metrics[name] = {"value": None, "status": "INPUT_BLOCKED", "method": cell.get("method"),
                             "blocker_reason_codes": [HELD_INSIDE_GROUP if held else ISSUED_AFTER_REPORT]}
            continue
        cell.update(value=cell["value"] * scale, share_basis_date=item["effective_date"])
        if not held:
            cell.update(screen_eligible=False, screen_ineligible_reasons=[
                *(cell.get("screen_ineligible_reasons") or ()), ISSUED_AFTER_REPORT])
        if "share_count_used" in cell:
            cell["share_count_used"] = item["common_shares_outstanding"]
    return True
