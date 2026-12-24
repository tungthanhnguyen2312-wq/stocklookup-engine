"""Private card: a company whose shares no longer trade on any exchange, from the notice or report it was read in.

Old ratios stay on the page of such a company, so the page must say first that the shares left the market.
"""
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_market_exits_v1.json"
EXCHANGES = {"UPCOM": "UPCoM", "HNX": "HNX", "HOSE": "HOSE"}
SOURCES = {"EXCHANGE": "Thông báo của sở giao dịch", "VSDC": "Thông báo của VSDC", "PRESS": "Tin đăng"}
KEYS = {"ticker", "exchange", "effective_date", "notice_date", "source", "source_url"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_market_exits/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid market exit contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS or not isinstance(item["ticker"], str)
                or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"]) or item["ticker"] in seen
                or item["exchange"] not in EXCHANGES or item["source"] not in SOURCES
                or not https_url(item["source_url"])
                or iso_date(item["notice_date"]) > iso_date(item["effective_date"])):
            raise ValueError("Invalid market exit item")
        seen.add(item["ticker"])
    return data["items"]


def visible(items, session):
    return {item["ticker"]: item for item in items if iso_date(item["effective_date"]) <= iso_date(session)}


def text(item):
    if item["source"] == "VSDC":  # the notice dates the end of registration, some days after the last trading day
        return (f"Cổ phiếu đã rời {EXCHANGES[item['exchange']]}; VSDC hủy đăng ký chứng khoán từ ngày "
                f"{iso_date(item['effective_date']):%d/%m/%Y}")
    return (f"Cổ phiếu đã bị hủy giao dịch trên {EXCHANGES[item['exchange']]} từ ngày "
            f"{iso_date(item['effective_date']):%d/%m/%Y}")


def render_block(item):
    return ('<section data-market-exit style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(248,113,113,.7);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Không còn giao dịch trên sàn</h3>'
            f'<p><strong>{escape(text(item))}.</strong> Giá, định giá và các nhận định khác trên trang này là số cũ.</p>'
            f'<p><a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{SOURCES[item["source"]]} ngày {iso_date(item["notice_date"]):%d/%m/%Y}</a></p></section>')
