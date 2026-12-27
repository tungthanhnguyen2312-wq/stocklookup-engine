"""Reviewed share registrations for the private dossier only."""
import re
from decimal import Decimal
from html import escape
from pathlib import Path
from urllib.parse import unquote

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date
from stocklookup_core.decision.upcoming_rights import _day, _number

CONFIG = "reviewed_registered_trades_v1.json"
HOLDERS = {"INSIDER": "Người nội bộ", "RELATED_PERSON": "Người có liên quan của người nội bộ",
           "MAJOR_SHAREHOLDER": "Cổ đông lớn"}
SIDES = {"BUY": "mua", "SELL": "bán"}
KEYS = {"ticker", "published_date", "holder_type", "holder_name", "side", "new_shares", "shares",
        "percent_outstanding", "from_date", "to_date", "page", "source_url", "source_sha256"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_registered_trades/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid registered trades contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != KEYS:
            raise ValueError("Invalid registered trades keys")
        name, percent, page = item["holder_name"], item["percent_outstanding"], item["page"]
        iso_date(item["published_date"])
        if (not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or not isinstance(item["holder_type"], str) or item["holder_type"] not in HOLDERS
                or not isinstance(item["side"], str) or item["side"] not in SIDES
                or (name is not None and (not isinstance(name, str) or not name.strip()))
                # new_shares: bought from the company in a private placement, not on the market
                or type(item["new_shares"]) is not bool or (item["new_shares"] and item["side"] != "BUY")
                or type(item["shares"]) is not int or item["shares"] <= 0
                or (percent is not None and (type(percent) not in (int, float) or not 0 < percent <= 100))
                or iso_date(item["from_date"]) > iso_date(item["to_date"])
                or not https_url(item["source_url"])
                or (page is None and ".pdf" in unquote(item["source_url"]).lower())
                or (page is not None and (type(page) is not int or page < 1))
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
            raise ValueError("Invalid registered trade")
        # A single notice can cover several holders or transactions.
        key = (item["ticker"], item["source_sha256"], item["holder_type"], name, item["side"],
               item["shares"], item["from_date"], item["to_date"])
        if key in seen:
            raise ValueError("Duplicate registered trade")
        seen.add(key)
    return data["items"]


def visible(items, session):
    day = iso_date(session)
    rows = [item for item in items if iso_date(item["published_date"]) <= day <= iso_date(item["to_date"])]
    return sorted(rows, key=lambda item: item["published_date"], reverse=True)


def load_for_session(root, session):
    try:
        return visible(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return []


def _line(item):
    holder = HOLDERS[item["holder_type"]]
    if item["holder_name"]:
        holder += f' ({item["holder_name"]})'
    text = f'{holder} đăng ký {SIDES[item["side"]]} {_number(item["shares"])} cổ phiếu'
    if item["new_shares"]:
        text += " phát hành riêng lẻ (mua trực tiếp từ công ty, không mua trên sàn)"
    percent = item["percent_outstanding"]
    if percent is not None:
        text += f' ({format(Decimal(str(percent)), "f").replace(".", ",")}% vốn)'
    text += f' từ {_day(item["from_date"])} đến {_day(item["to_date"])}.'
    url = item["source_url"]
    if item["page"]:
        url = url.partition("#")[0] + f'#page={item["page"]}'
    return (f'{escape(text)} <a href="{escape(url)}" target="_blank" rel="noopener noreferrer">'
            f'Công bố ngày {_day(item["published_date"])}</a>')


def render_block(rows, ticker):
    mine = [item for item in rows if item["ticker"] == ticker]
    if not mine:
        return ""
    return ('<section data-registered-trades style="overflow-wrap:anywhere;white-space:normal;min-width:0;'
            'margin:0 0 16px;padding:14px 16px;border:1px solid rgba(148,163,184,.6);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Đăng ký giao dịch cổ phiếu</h3>'
            f'<ul style="padding-left:18px">{"".join(f"<li>{_line(item)}</li>" for item in mine)}</ul>'
            '<p style="margin:0">Đăng ký thể hiện ý định giao dịch. Người đăng ký có thể không thực hiện '
            'đầy đủ giao dịch.</p></section>')
