"""Private card: short plain-language description of what a company does.

Display only: no score, screen, decision or valuation reads it.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date
from stocklookup_core.decision.reviewed_revenue_breakdown import _day, _text

CONFIG = "reviewed_company_profile_v1.json"
CONTRACT_VERSION = "reviewed_company_profile/v1"
POLICY = (
    "Private display only. Short company descriptions read from original filings, "
    "company sites or exchanges; no score, screen, decision or valuation reads it."
)
# The source is older than the reading: a row read over the weekend may show with Friday's session.
READ_AFTER_SESSION_DAYS = 3
KEYS = {
    "ticker",
    "name",
    "what_it_does",
    "main_assets",
    "source_url",
    "source_kind",
    "page",
    "checked_on",
}
SOURCE_KINDS = ("FILING", "COMPANY_SITE", "EXCHANGE")
SOURCE_LABELS = {
    "FILING": "tài liệu công bố gốc",
    "COMPANY_SITE": "trang web công ty",
    "EXCHANGE": "trang công bố của sở giao dịch",
}
MAX_WHAT_IT_DOES = 220
MAX_MAIN_ASSETS = 160
MAX_AGE_DAYS = 400
_BANNED_PHRASES = (
    ("hàng đầu", re.compile(r"(?<!\w)hàng\s+đầu(?!\s+tư)(?!\w)")),
    ("số 1", re.compile(r"(?<!\w)số\s+1(?!\w)")),
    ("uy tín", re.compile(r"(?<!\w)uy\s+tín(?!\w)")),
    ("tốt nhất", re.compile(r"(?<!\w)tốt\s+nhất(?!\w)")),
)


def validate_item(item) -> dict:
    if not isinstance(item, dict) or set(item) != KEYS:
        raise ValueError("Invalid company profile item keys")
    ticker = item["ticker"]
    if not isinstance(ticker, str) or not re.fullmatch(r"[A-Z0-9]+", ticker):
        raise ValueError("Invalid company profile ticker")
    if not _text(item["name"]):
        raise ValueError("Invalid company profile name")
    what_it_does = item["what_it_does"]
    if not _text(what_it_does) or len(what_it_does) > MAX_WHAT_IT_DOES:
        raise ValueError("Invalid company profile what_it_does")
    if "%" in what_it_does:
        raise ValueError("Promotional or numeric what_it_does must not contain '%'")
    lowered = what_it_does.casefold()
    for phrase, pattern in _BANNED_PHRASES:
        if pattern.search(lowered):
            raise ValueError(f"Promotional wording not allowed in what_it_does: {phrase}")
    main_assets = item["main_assets"]
    if not isinstance(main_assets, str) or len(main_assets) > MAX_MAIN_ASSETS:
        raise ValueError("Invalid company profile main_assets")
    if not https_url(item["source_url"]) or "." not in (urlsplit(item["source_url"]).hostname or ""):
        raise ValueError("Invalid company profile source_url")
    source_kind = item["source_kind"]
    if source_kind not in SOURCE_KINDS:
        raise ValueError("Invalid company profile source_kind")
    page = item["page"]
    if page is None:
        if source_kind == "FILING":
            raise ValueError("Company profile page is required for FILING")
    elif type(page) is not int or page <= 0:
        raise ValueError("Invalid company profile page")
    iso_date(item["checked_on"])
    return item


def validate_payload(data) -> list[dict]:
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != CONTRACT_VERSION
            or not _text(data["policy"])
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid company profile contract")
    seen: set[str] = set()
    for item in data["items"]:
        validate_item(item)
        if item["ticker"] in seen:
            raise ValueError("Duplicate company profile ticker")
        seen.add(item["ticker"])
    return data["items"]


def load(path) -> list[dict]:
    return validate_payload(_read_json(path))


def by_ticker(items, session) -> dict[str, dict]:
    day = iso_date(session)
    return {
        item["ticker"]: item
        for item in items
        if (iso_date(item["checked_on"]) - day).days <= READ_AFTER_SESSION_DAYS
        and (day - iso_date(item["checked_on"])).days <= MAX_AGE_DAYS
    }


def load_for_session(root, session) -> dict[str, dict]:
    """{ticker: item} for one session. A missing or invalid file shows nothing."""
    try:
        return by_ticker(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {}


def attach_company_names(payload, items_by_ticker) -> dict[str, int]:
    """Attach company_name to private index rows when a valid profile exists."""
    count = 0
    for row in payload.get("rows") or ():
        item = items_by_ticker.get(row.get("ticker"))
        if item and _text(item.get("name")):
            row["company_name"] = item["name"].strip()
            count += 1
    return {"companies": count}


_TITLE = "Công ty làm gì"


def preview(item):
    activity = item["what_it_does"].strip()
    sentence = re.split(r"(?<=[.!?])\s+", activity, maxsplit=1)[0]
    if len(sentence) > 120:
        sentence = sentence[:121].rsplit(maxsplit=1)[0] + "…"
    return f"{_TITLE} · {sentence}"


def render_block(item) -> str:
    if not item:
        return ""
    name = item["name"].strip()
    what_it_does = item["what_it_does"].strip()
    main_assets = item["main_assets"].strip()
    source_kind = item["source_kind"]
    source_label = SOURCE_LABELS.get(source_kind, source_kind)
    page = item.get("page")
    if page is not None:
        link_text = f"{source_label}, trang {page}"
        fragment = f"#page={escape(str(page))}"
    else:
        link_text = source_label
        fragment = ""
    source_url = item.get("source_url")
    if https_url(source_url):
        source_html = (
            f'<a href="{escape(source_url, quote=True)}{fragment}" '
            f'target="_blank" rel="noopener noreferrer">{escape(link_text)}</a>'
        )
    else:
        source_html = escape(link_text)

    parts = [
        '<section data-company-profile-card style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
        'padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">',
        f'<h3 style="font-size:1.05rem;margin:0 0 8px">{_TITLE}</h3>',
        f'<p style="margin:0 0 6px"><strong>{escape(name)}</strong></p>',
        f'<p style="margin:0 0 6px">{escape(what_it_does)}</p>',
    ]
    if main_assets:
        parts.append(f'<p style="margin:0 0 6px">Sản phẩm, tài sản, dự án tiêu biểu: {escape(main_assets)}</p>')
    parts.append(f'<p style="margin:4px 0 0">Theo {source_html}, kiểm tra ngày {escape(_day(item["checked_on"]))}.</p>')
    parts.append("</section>")
    return "".join(parts)
