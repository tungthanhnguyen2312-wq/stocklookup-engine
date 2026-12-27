"""Private card: where a company's revenue comes from, read from original filings.

Display only: no score, screen, decision or valuation reads it.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_revenue_breakdown_v1.json"
CONTRACT_VERSION = "reviewed_revenue_breakdown/v1"
POLICY = (
    "Private display only. Revenue breakdown read from original filings; "
    "no score, screen, decision or valuation reads it."
)
KEYS = {
    "ticker",
    "period_end",
    "months",
    "quarter_only",
    "available_from",
    "source_url",
    "source_sha256",
    "page",
    "basis",
    "total_vnd",
    "prior_total_vnd",
    "lines",
}
LINE_KEYS = {"name", "vnd", "prior_vnd"}
BASES = ("PRODUCT", "SEGMENT", "REGION")
VALID_MONTHS = (3, 6, 9, 12)
MAX_AGE_DAYS = 150  # the next quarter's statement replaces it

_NEGATIVE_LINE_MARKERS = (
    "loại trừ",
    "giảm trừ",
    "điều chỉnh",
    "chiết khấu",
    "trả lại",
    "giảm giá",
    "nội bộ",
)


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_explained_negative(name: str) -> bool:
    lower = name.strip().casefold()
    return any(marker in lower for marker in _NEGATIVE_LINE_MARKERS)


def is_other(name: str) -> bool:
    lower = name.strip().casefold()
    return lower == "khác" or lower.endswith(" khác")


_is_other = is_other


def validate_item(item) -> dict:
    if not isinstance(item, dict) or set(item) != KEYS:
        raise ValueError("Invalid revenue breakdown item keys")
    ticker = item["ticker"]
    if not isinstance(ticker, str) or not re.fullmatch(r"[A-Z0-9]+", ticker):
        raise ValueError("Invalid revenue breakdown ticker")
    period_end = iso_date(item["period_end"])
    available_from = iso_date(item["available_from"])
    if period_end > available_from:
        raise ValueError("Invalid revenue breakdown dates")
    if type(item["months"]) is not int or item["months"] not in VALID_MONTHS:
        raise ValueError("Invalid revenue breakdown months")
    if type(item["quarter_only"]) is not bool:
        raise ValueError("Invalid revenue breakdown quarter_only")
    if not https_url(item["source_url"]):
        raise ValueError("Invalid revenue breakdown source_url")
    if not isinstance(item["source_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"]):
        raise ValueError("Invalid revenue breakdown source_sha256")
    if type(item["page"]) is not int or item["page"] <= 0:
        raise ValueError("Invalid revenue breakdown page")
    if item["basis"] not in BASES:
        raise ValueError("Invalid revenue breakdown basis")
    total_vnd = item["total_vnd"]
    prior_total = item["prior_total_vnd"]
    if type(total_vnd) is not int or total_vnd <= 0:
        raise ValueError("Invalid revenue breakdown total_vnd")
    if prior_total is not None and (type(prior_total) is not int or prior_total < 0):
        raise ValueError("Invalid revenue breakdown prior_total_vnd")
    lines = item["lines"]
    if not isinstance(lines, list) or not 2 <= len(lines) <= 6:
        raise ValueError("Invalid revenue breakdown line count")
    seen_names: set[str] = set()
    cur_sum = 0
    prior_sum = 0
    for line in lines:
        if not isinstance(line, dict) or set(line) != LINE_KEYS:
            raise ValueError("Invalid revenue breakdown line keys")
        if not _text(line["name"]):
            raise ValueError("Invalid revenue breakdown line name")
        key = line["name"].strip().casefold()
        if key in seen_names:
            raise ValueError("Duplicate revenue breakdown line name")
        seen_names.add(key)
        vnd = line["vnd"]
        prior_vnd = line["prior_vnd"]
        if type(vnd) is not int:
            raise ValueError("Invalid revenue breakdown line vnd")
        if prior_total is None:
            if prior_vnd is not None:
                raise ValueError("Line prior_vnd must be null when prior_total_vnd is null")
        else:
            if type(prior_vnd) is not int:
                raise ValueError("Invalid revenue breakdown line prior_vnd")
        if (vnd < 0 or (prior_vnd is not None and prior_vnd < 0)) and not is_explained_negative(line["name"]):
            raise ValueError("Unexplained negative revenue breakdown line")
        cur_sum += vnd
        if prior_vnd is not None:
            prior_sum += prior_vnd
    if cur_sum != total_vnd:
        raise ValueError("Revenue breakdown lines do not sum to total_vnd")
    if prior_total is not None and prior_sum != prior_total:
        raise ValueError("Revenue breakdown prior lines do not sum to prior_total_vnd")
    return item


def validate_payload(data) -> list[dict]:
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != CONTRACT_VERSION
            or not _text(data["policy"])
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid revenue breakdown contract")
    seen: set[str] = set()
    for item in data["items"]:
        validate_item(item)
        if item["ticker"] in seen:
            raise ValueError("Duplicate revenue breakdown ticker")
        seen.add(item["ticker"])
    return data["items"]


def load(path) -> list[dict]:
    return validate_payload(_read_json(path))


def by_ticker(items, session) -> dict[str, dict]:
    day = iso_date(session)
    return {
        item["ticker"]: item
        for item in items
        if iso_date(item["available_from"]) <= day
        and (day - iso_date(item["period_end"])).days <= MAX_AGE_DAYS
    }


def load_for_session(root, session) -> dict[str, dict]:
    """{ticker: item} for one session. A missing or invalid file shows nothing."""
    try:
        return by_ticker(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {}


def _vn(number: float, digits: int) -> str:
    return f"{number:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def _day(value: str) -> str:
    return "/".join(reversed(str(value).split("-")))


def _amount(value_vnd: int) -> str:
    if abs(value_vnd) < 10**9:
        digits = 1 if 0 < abs(value_vnd) < 10**7 else 0
        return f"{_vn(value_vnd / 1e6, digits)} triệu đồng"
    digits = 1 if abs(value_vnd) < 10**10 else 0
    return f"{_vn(value_vnd / 1e9, digits)} tỷ đồng"


def _change_text(current: int, prior: int | None) -> str:
    if prior is None or current < 0 or prior < 0:
        return ""
    if prior == 0:
        return "mới có" if current > 0 else ""
    change = current / prior - 1
    if change > 2:
        return f"gấp {_vn(change + 1, 1)} lần"
    pct = round(change * 100)
    if pct > 0:
        return f"+{_vn(pct, 0)}%"
    if pct < 0:
        return f"{_vn(pct, 0)}%"
    return "0%"


def _period_text(period_end: str, months: int, quarter_only: bool = False) -> str:
    end = iso_date(period_end)
    if quarter_only:
        quarter = (end.month - 1) // 3 + 1
        return f"Quý {quarter}/{end.year}"
    if months == 12:
        return f"Cả năm tài chính (đến {_day(period_end)})"
    if months == end.month:
        return f"{months} tháng đầu năm {end.year}"
    return f"{months} tháng đầu năm tài chính (đến {_day(period_end)})"


def _sorted_lines(lines: list[dict]) -> list[dict]:
    def sort_key(line: dict):
        group = 2 if line["vnd"] < 0 else (1 if is_other(line["name"]) else 0)
        return (group, -line["vnd"], line["name"])

    return sorted(lines, key=sort_key)


def _largest_share_shift_sentence(
    lines: list[dict],
    total_vnd: int,
    prior_total_vnd: int | None,
    *,
    quarter_only: bool = False,
) -> str:
    if not prior_total_vnd or prior_total_vnd <= 0:
        return ""
    best = None
    for line in lines:
        prior_vnd = line["prior_vnd"]
        if prior_vnd is None:
            continue
        # Exact check for |cur_share - prior_share| >= 5 percentage points.
        diff_num = line["vnd"] * prior_total_vnd - prior_vnd * total_vnd
        if abs(diff_num) * 100 < 5 * total_vnd * prior_total_vnd:
            continue
        rank = (abs(diff_num), not is_other(line["name"]), diff_num > 0, line["vnd"], line["name"])
        if best is None or rank > best[0]:
            best = (rank, line, diff_num)
    if best is None:
        return ""
    _, line, diff_num = best
    cur_pct = _vn(line["vnd"] / total_vnd * 100, 1)
    prior_pct = _vn(line["prior_vnd"] / prior_total_vnd * 100, 1)
    comparison = "cùng quý năm trước" if quarter_only else "cùng kỳ"
    if diff_num > 0:
        return f"Tỷ trọng của {line['name']} tăng từ {prior_pct}% lên {cur_pct}% so với {comparison}."
    return f"Tỷ trọng của {line['name']} giảm từ {prior_pct}% xuống {cur_pct}% so với {comparison}."


def nine_month_net(root) -> dict[tuple[str, str], int]:
    """{(ticker, period end): net revenue of the nine months} of the income statement; empty when unavailable."""
    from stocklookup_core.decision import reviewed_revenue

    try:
        data = reviewed_revenue.load(Path(root) / "config" / reviewed_revenue.CONFIG)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {}
    return {(ticker, data["period_end"]): row[1] for ticker, row in data["items"].items()}


def _before_deductions_sentence(item, net_vnd) -> str:
    """Notes often list revenue before returns, discounts and eliminations; the other cards use net revenue."""
    if not net_vnd or item["quarter_only"] or item["months"] != 9 or item["total_vnd"] * 100 <= net_vnd * 101:
        return ""
    return ("Tổng này chưa trừ hàng trả lại, chiết khấu hoặc phần loại trừ. "
            f"Doanh thu thuần trên báo cáo kết quả là {_amount(net_vnd)}.")


_TITLE = "Doanh thu đến từ đâu"


def _share_text(line, total_vnd):
    return f'{_vn(line["vnd"] / total_vnd * 100, 1)}%'


def preview(item):
    largest = max(item["lines"], key=lambda line: line["vnd"])
    share = _share_text(largest, item["total_vnd"])
    return f"{_TITLE} · {largest['name']} {share}"


def render_block(item, net_vnd=None) -> str:
    if not item:
        return ""
    total_vnd = item["total_vnd"]
    prior_total = item["prior_total_vnd"]
    quarter_only = bool(item.get("quarter_only"))
    lines = _sorted_lines(item["lines"])

    rows_html = []
    for line in lines:
        share = line["vnd"] / total_vnd * 100
        width = max(0.0, min(100.0, share))
        share_text = _share_text(line, total_vnd)
        amount_text = _amount(line["vnd"])
        change = _change_text(line["vnd"], line["prior_vnd"])
        meta = f"<strong>{escape(share_text)}</strong> · {escape(amount_text)}"
        if change:
            meta += f" ({escape(change)})"
        rows_html.append(
            '<div style="margin:0 0 10px;min-width:0">'
            '<div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;flex-wrap:wrap">'
            f'<span style="min-width:0">{escape(line["name"])}</span>'
            f'<span style="white-space:nowrap">{meta}</span>'
            "</div>"
            '<div style="height:6px;background:rgba(148,163,184,.2);border-radius:3px;margin-top:4px;overflow:hidden">'
            f'<div style="height:100%;width:{width:.1f}%;background:rgba(100,116,139,.65);border-radius:3px"></div>'
            "</div></div>"
        )

    notes = [note] if (note := _before_deductions_sentence(item, net_vnd)) else []
    dominant = max(
        (line for line in lines if line["vnd"] * 100 >= total_vnd * 80),
        key=lambda line: line["vnd"],
        default=None,
    )
    if dominant is not None:
        notes.append(f"Gần như toàn bộ doanh thu đến từ {dominant['name']}.")
    shift = _largest_share_shift_sentence(lines, total_vnd, prior_total, quarter_only=quarter_only)
    if shift:
        notes.append(shift)

    total_text = _amount(total_vnd)
    total_change = _change_text(total_vnd, prior_total)
    total_line = f'Tổng: <strong>{escape(total_text)}</strong>'
    if total_change:
        if quarter_only:
            if total_change.startswith("gấp "):
                change_label = f"{total_change} cùng quý năm trước"
            elif total_change == "mới có":
                change_label = total_change
            else:
                change_label = f"{total_change} so với cùng quý năm trước"
        else:
            change_label = total_change
        total_line += f" ({escape(change_label)})"
    total_line += "."

    period_text = _period_text(item["period_end"], item["months"], quarter_only)
    page_text = escape(str(item["page"]))
    source_url = item.get("source_url")
    if https_url(source_url):
        source_html = (
            f'<a href="{escape(source_url, quote=True)}#page={page_text}" '
            f'target="_blank" rel="noopener noreferrer">báo cáo tài chính gốc, trang {page_text}</a>'
        )
    else:
        source_html = f"báo cáo tài chính gốc, trang {page_text}"

    notes_html = "".join(f'<p style="margin:0 0 4px">{escape(note)}</p>' for note in notes)
    return (
        '<section data-revenue-breakdown-card style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
        'padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">'
        f'<h3 style="font-size:1.05rem;margin:0 0 8px">{_TITLE}</h3>'
        + "".join(rows_html)
        + f'<p style="margin:6px 0 4px">{total_line}</p>'
        + notes_html
        + f'<p style="margin:4px 0 0">{escape(period_text)}, theo {source_html}.</p>'
        + "</section>"
    )
