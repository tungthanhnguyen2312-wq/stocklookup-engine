"""Private card: things printed in a quarterly statement that the usual ratios do not show.

Each sentence is written by a reviewer after reading the original page. It is display only: no score,
screen, decision or valuation reads it.
"""
import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_statement_findings_v1.json"
KEYS = {"ticker", "period_end", "available_from", "source_url", "source_sha256", "points"}
MAX_AGE_DAYS = 150  # the next quarter's statement replaces it


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_statement_findings/v1"
            or not _text(data["policy"]) or not isinstance(data["items"], list)):
        raise ValueError("Invalid statement findings contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["ticker"] in seen
                or iso_date(item["period_end"]) > iso_date(item["available_from"])
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])
                or not isinstance(item["points"], list) or not item["points"]
                or not all(isinstance(p, dict) and set(p) == {"text", "page"} and _text(p["text"])
                           and type(p["page"]) is int and p["page"] > 0 for p in item["points"])):
            raise ValueError("Invalid statement findings item")
        seen.add(item["ticker"])
    return data["items"]


def by_ticker(items, session):
    day = iso_date(session)
    return {item["ticker"]: item for item in items if iso_date(item["available_from"]) <= day
            and (day - iso_date(item["period_end"])).days <= MAX_AGE_DAYS}


def load_for_session(root, session):
    """{ticker: item} for one session. A missing or invalid file shows nothing."""
    try:
        return by_ticker(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {}


def _link(item, page):
    return (f'<a href="{escape(item["source_url"], quote=True)}#page={page}" target="_blank" '
            f'rel="noopener noreferrer">trang {page}</a>')


def render_points(item):
    return "".join(f'<li>{escape(p["text"])} ({_link(item, p["page"])})</li>' for p in item["points"])


def render_block(item):
    if not item:
        return ""
    day = "/".join(reversed(item["period_end"].split("-")))
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(251,191,36,.6);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Cần xem thêm trong báo cáo quý</h3>'
            f"<ul>{render_points(item)}</ul><p>Theo báo cáo tài chính gốc đến {day}.</p></section>")
