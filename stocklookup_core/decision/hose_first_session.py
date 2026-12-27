"""Private overlay: HOSE's own reference prices for the 299 codes that move from HNX on 28/12/2026.

A code that did not trade in the last HNX session has no session price, so the engine gives it no market cap. HOSE
printed a reference price and a listed share count for every code; they fill that gap for display only, never for a
screen, and only when the engine does not already question the company's share count.
"""
import re

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "hose_first_session_reference_v1.json"
KEYS = {"contract_version", "policy", "notice_number", "notice_date", "first_session", "show_until", "band",
        "source_url", "source_sha256", "items"}
SHARE_STATUSES = ("PROVIDER_REPORTED_LAGGED", "OFFICIAL_REGISTERED_SHARES")
REASON = "PRICE_IS_HOSE_REFERENCE_NOT_A_TRADE"


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != KEYS or data["contract_version"] != "hose_first_session_reference/v1"
            or not iso_date(data["notice_date"]) < iso_date(data["first_session"]) <= iso_date(data["show_until"])
            or data["band"] != 0.07 or not https_url(data["source_url"]) or not isinstance(data["items"], dict)
            or not re.fullmatch(r"[0-9a-f]{64}", str(data["source_sha256"]))):
        raise ValueError("Invalid HOSE reference contract")
    for ticker, item in data["items"].items():
        if (not re.fullmatch(r"[A-Z0-9]{3}", ticker) or not isinstance(item, list) or len(item) != 2
                or any(type(v) is not int for v in item) or item[0] < 100_000 or not 100 <= item[1] < 10_000_000):
            raise ValueError("Invalid HOSE reference item")
    return data


def price_range(reference, band=0.07):
    """Floor and ceiling on the HOSE price steps: the ceiling rounds down and the floor rounds up."""
    def step(value):
        return 10 if value < 10_000 else 50 if value < 50_000 else 100

    percent = round(band * 100)
    high, low = reference * (100 + percent), reference * (100 - percent)
    up, down = step(high // 100) * 100, step(low // 100) * 100
    return -(-low // down) * down // 100, high // up * up // 100


def first_session_note(data, ticker, session):
    if not data["notice_date"] <= session <= data["first_session"] or ticker not in data["items"]:
        return None
    reference = data["items"][ticker][1]
    low, high = price_range(reference, data["band"])
    return {"date": data["first_session"], "reference_price_vnd": reference,
            "floor_vnd": low, "ceiling_vnd": high, "source_url": data["source_url"]}


def apply(payload, data):
    """Mark every moving code and price the ones without a session price; returns both counts."""
    counts = {"marked": 0, "priced": 0}
    session = iso_date(payload["session"])
    if payload.get("status") != "AVAILABLE" or not iso_date(data["notice_date"]) <= session <= iso_date(data["show_until"]):
        return counts
    for row in payload["rows"]:
        listed, reference = data["items"].get(row["ticker"], (None, None))
        if listed is None:
            continue
        note = first_session_note(data, row["ticker"], payload["session"])
        if note:
            row["hose_first_session"] = note
            counts["marked"] += 1
        if row.get("market_cap_vnd") or row.get("price_vnd") or row.get("share_status") not in SHARE_STATUSES \
                or row.get("row_warnings") or row.get("review_hold") or row.get("price_basis_review"):
            continue
        row.update(price_vnd=float(reference), market_cap_vnd=float(reference) * listed,
                   price_source={"kind": "HOSE_REFERENCE_PRICE", "date": data["first_session"],
                                 "listed_shares": listed, "source_url": data["source_url"]})
        counts["priced"] += 1
    return counts


def keep_out_of_screens(payload):
    """Runs after the overlays that use the market cap."""
    for row in payload.get("rows") or ():
        if (row.get("price_source") or {}).get("kind") != "HOSE_REFERENCE_PRICE":
            continue
        for name in ("pe_ttm", "pb", "ev_sales"):
            cell = row["metrics"].get(name)
            if cell and cell.get("value") is not None:
                cell.update(screen_eligible=False, is_actionable=False, screen_ineligible_reasons=list(dict.fromkeys(
                    [*(cell.get("screen_ineligible_reasons") or ()), REASON])))
