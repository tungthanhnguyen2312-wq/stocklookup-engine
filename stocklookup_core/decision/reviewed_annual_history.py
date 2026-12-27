"""Private card: multi-year annual financial history read from original filings.

Display only: no score, screen, decision or valuation reads it.
"""
from __future__ import annotations

import calendar
from collections.abc import Mapping
import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date
from stocklookup_core.decision.reviewed_revenue_breakdown import _day, _text, _vn

CONFIG = "reviewed_annual_history_v1.json"
CONTRACT_VERSION = "reviewed_annual_history/v1"
POLICY = (
    "Private display only. Multi-year annual financial history read from original filings; "
    "no score, screen, decision or valuation reads it."
)
# The source is older than the reading: a row read over the weekend may show with Friday's session.
READ_AFTER_SESSION_DAYS = 3
KEYS = {"ticker", "checked_on", "years"}
YEAR_KEYS = {
    "fiscal_year",
    "period_end",
    "scope",
    "revenue_vnd",
    "gross_profit_vnd",
    "parent_profit_vnd",
    "operating_cash_flow_vnd",
    "equity_vnd",
    "minority_vnd",
    "borrowings_vnd",
    "restated",
    "source_url",
    "page",
}
INT_KEYS = (
    "revenue_vnd",
    "gross_profit_vnd",
    "parent_profit_vnd",
    "operating_cash_flow_vnd",
    "equity_vnd",
    "minority_vnd",
    "borrowings_vnd",
)
SCOPES = ("CONSOLIDATED", "SEPARATE")
SCOPE_LABELS = {
    "CONSOLIDATED": "Số liệu hợp nhất",
    "SEPARATE": "Số liệu của riêng công ty",
}
MIN_YEARS = 3
MAX_YEARS = 6
_YEAR_WORDS = {3: "Ba", 4: "Bốn", 5: "Năm", 6: "Sáu"}
_DASH = "–"


def _twelve_months_apart(prev_end, curr_end) -> bool:
    if curr_end.year != prev_end.year + 1 or curr_end.month != prev_end.month:
        return False
    if curr_end.day == prev_end.day:
        return True
    if curr_end.month == 2:
        prev_last = calendar.monthrange(prev_end.year, 2)[1]
        curr_last = calendar.monthrange(curr_end.year, 2)[1]
        return prev_end.day == prev_last and curr_end.day == curr_last
    return False


def validate_item(item) -> dict:
    if not isinstance(item, dict) or set(item) != KEYS:
        raise ValueError("Invalid annual history item keys")
    ticker = item["ticker"]
    if not isinstance(ticker, str) or not re.fullmatch(r"[A-Z0-9]+", ticker):
        raise ValueError("Invalid annual history ticker")
    checked_date = iso_date(item["checked_on"])
    years = item["years"]
    if not isinstance(years, list) or not MIN_YEARS <= len(years) <= MAX_YEARS:
        raise ValueError("Invalid annual history year count")

    prev_fy = None
    prev_end = None
    expected_scope = None
    for year in years:
        if not isinstance(year, dict) or set(year) != YEAR_KEYS:
            raise ValueError("Invalid annual history year keys")
        fy = year["fiscal_year"]
        if type(fy) is not int or fy <= 0:
            raise ValueError("Invalid annual history fiscal_year")
        end = iso_date(year["period_end"])
        if end.year not in (fy, fy + 1):
            raise ValueError("Annual history period_end does not belong to fiscal_year")
        if end > checked_date:
            raise ValueError("Annual history period_end after checked_on")
        scope = year["scope"]
        if scope not in SCOPES:
            raise ValueError("Invalid annual history scope")
        if expected_scope is None:
            expected_scope = scope
        elif scope != expected_scope:
            raise ValueError("Mixed scope in annual history")

        non_null = 0
        for key in INT_KEYS:
            val = year[key]
            if val is not None:
                if type(val) is not int:
                    raise ValueError(f"Invalid annual history {key}")
                non_null += 1
        if non_null < 3:
            raise ValueError("Annual history year needs at least three non-null amounts")

        revenue = year["revenue_vnd"]
        gross_profit = year["gross_profit_vnd"]
        equity = year["equity_vnd"]
        borrowings = year["borrowings_vnd"]
        if revenue is not None and revenue < 0:
            raise ValueError("Annual history revenue_vnd must be non-negative")
        if borrowings is not None and borrowings < 0:
            raise ValueError("Annual history borrowings_vnd must be non-negative")
        if gross_profit is not None and revenue is not None and gross_profit > revenue:
            raise ValueError("Annual history gross_profit_vnd exceeds revenue_vnd")

        if type(year["restated"]) is not bool:
            raise ValueError("Invalid annual history restated")
        if not https_url(year["source_url"]):
            raise ValueError("Invalid annual history source_url")
        if type(year["page"]) is not int or year["page"] <= 0:
            raise ValueError("Invalid annual history page")

        if prev_fy is not None and fy != prev_fy + 1:
            raise ValueError("Annual history fiscal years must be consecutive ascending")
        if prev_end is not None and not _twelve_months_apart(prev_end, end):
            raise ValueError("Annual history period_end dates must be twelve months apart")
        prev_fy = fy
        prev_end = end
    return item


def validate_payload(data) -> list[dict]:
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != CONTRACT_VERSION
            or not _text(data["policy"])
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid annual history contract")
    seen: set[str] = set()
    for item in data["items"]:
        validate_item(item)
        if item["ticker"] in seen:
            raise ValueError("Duplicate annual history ticker")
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
    }


def load_for_session(root, session) -> dict[str, dict]:
    """{ticker: item} for one session. A missing or invalid file shows nothing."""
    try:
        return by_ticker(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {}


def _debt_to_equity(year: dict) -> float | None:
    borrowings = year["borrowings_vnd"]
    equity = year["equity_vnd"]
    if borrowings is None or equity is None or equity <= 0:
        return None
    value = round(borrowings / equity, 6)
    return 0.0 if value == 0 else value


def summary(item) -> dict:
    """Compact factual summary of a validated annual history item (past facts only)."""
    validate_item(item)
    years = item["years"]
    first, last = years[0], years[-1]

    rev0, rev1 = first["revenue_vnd"], last["revenue_vnd"]
    if rev0 is not None and rev1 is not None and rev0 > 0 and rev1 > 0:
        cagr = round((rev1 / rev0) ** (1 / (len(years) - 1)) - 1, 6)
        revenue_cagr: float | None = 0.0 if cagr == 0 else cagr
    else:
        revenue_cagr = None

    revenue_up_years = 0
    revenue_compared_years = 0
    for prev, curr in zip(years, years[1:]):
        prev_rev = prev["revenue_vnd"]
        curr_rev = curr["revenue_vnd"]
        if prev_rev is not None and curr_rev is not None:
            revenue_compared_years += 1
            if curr_rev > prev_rev:
                revenue_up_years += 1

    profit_years = 0
    profit_known_years = 0
    cash_flow_positive_years = 0
    cash_flow_known_years = 0
    for year in years:
        profit = year["parent_profit_vnd"]
        if profit is not None:
            profit_known_years += 1
            if profit > 0:
                profit_years += 1
        ocf = year["operating_cash_flow_vnd"]
        if ocf is not None:
            cash_flow_known_years += 1
            if ocf > 0:
                cash_flow_positive_years += 1

    return {
        "first_year": first["fiscal_year"],
        "last_year": last["fiscal_year"],
        "years": len(years),
        "revenue_cagr": revenue_cagr,
        "revenue_up_years": revenue_up_years,
        "revenue_compared_years": revenue_compared_years,
        "profit_years": profit_years,
        "profit_known_years": profit_known_years,
        "cash_flow_positive_years": cash_flow_positive_years,
        "cash_flow_known_years": cash_flow_known_years,
        "debt_to_equity_first": _debt_to_equity(first),
        "debt_to_equity_last": _debt_to_equity(last),
    }


def attach_summaries(local_valuation, by_ticker) -> int:
    """Attach annual_history summaries to matching private valuation rows.

    Returns the number of rows updated. Malformed items leave rows untouched,
    and no other key on any row is modified.
    """
    if not isinstance(local_valuation, dict) or not isinstance(by_ticker, Mapping):
        return 0
    rows = local_valuation.get("rows")
    if not isinstance(rows, list):
        return 0
    count = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        ticker = row.get("ticker")
        if not isinstance(ticker, str) or ticker not in by_ticker:
            continue
        try:
            item_summary = summary(by_ticker[ticker])
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            continue
        row["annual_history"] = item_summary
        count += 1
    return count


def _no_negative_zero(text: str) -> str:
    return text[1:] if text.startswith("-") and not text.strip("-0,.") else text


def _billions(value_vnd: int | None) -> str:
    if value_vnd is None:
        return _DASH
    # two digits below 100 million, so that a small loss keeps its sign
    digits = 0 if not value_vnd or abs(value_vnd) >= 10**10 else 1 if abs(value_vnd) >= 10**8 else 2
    return _no_negative_zero(_vn(value_vnd / 1e9, digits))


def _ratio_pct(numerator: int | None, denominator: int | None) -> str:
    if numerator is None or denominator is None or denominator <= 0:
        return _DASH
    return f"{_no_negative_zero(_vn(numerator / denominator * 100, 1))}%"


# Why cash and profit differ from year to year, for the provider industry labels where that is normal.
_CASH_TIMING_NOTES = {
    "Bất động sản": (
        "Công ty bất động sản thường chi tiền cho dự án và thu tiền của người mua trước khi ghi doanh thu, "
        "nên dòng tiền và lợi nhuận từng năm hay lệch nhau."
    ),
    "Xây dựng và Vật liệu": (
        "Với nhà thầu xây dựng, tiền thường về chậm hơn doanh thu ghi theo tiến độ, "
        "nên dòng tiền và lợi nhuận từng năm hay lệch nhau."
    ),
}


def _summary_sentences(years: list[dict], industry: str | None = None) -> list[str]:
    notes: list[str] = []
    first, last = years[0], years[-1]

    # 1. Compound annual revenue growth (only when both first and last > 0).
    rev0, rev1 = first["revenue_vnd"], last["revenue_vnd"]
    if rev0 is not None and rev1 is not None and rev0 > 0 and rev1 > 0:
        span = len(years) - 1
        cagr = (rev1 / rev0) ** (1 / span) - 1
        pct_str = _vn(abs(cagr) * 100, 1)
        if pct_str == "0,0":
            notes.append(
                f"Từ năm {first['fiscal_year']} đến {last['fiscal_year']}, doanh thu gần như không đổi ({pct_str}%/năm)."
            )
        elif cagr > 0:
            notes.append(
                f"Từ năm {first['fiscal_year']} đến {last['fiscal_year']}, doanh thu tăng bình quân {pct_str}%/năm."
            )
        else:
            notes.append(
                f"Từ năm {first['fiscal_year']} đến {last['fiscal_year']}, doanh thu giảm bình quân {pct_str}%/năm."
            )

    # Gross margin moved by five percentage points or more between the first and the last year.
    g0, g1 = first["gross_profit_vnd"], last["gross_profit_vnd"]
    if g0 is not None and g1 is not None and rev0 is not None and rev1 is not None and rev0 > 0 and rev1 > 0:
        if abs(g1 * rev0 - g0 * rev1) * 20 >= rev0 * rev1:
            moved = "tăng" if g1 * rev0 > g0 * rev1 else "giảm"
            notes.append(
                f"Biên lãi gộp {moved} từ {_ratio_pct(g0, rev0)} năm {first['fiscal_year']} "
                f"{'lên' if moved == 'tăng' else 'xuống'} {_ratio_pct(g1, rev1)} năm {last['fiscal_year']}."
            )

    # 2. Years where operating cash flow was below parent profit or negative.
    comparable = [
        y for y in years
        if y["operating_cash_flow_vnd"] is not None
        and (y["operating_cash_flow_vnd"] < 0 or y["parent_profit_vnd"] is not None)
    ]
    if comparable:
        weak_count = sum(
            1 for y in comparable
            if y["operating_cash_flow_vnd"] < 0
            or (y["parent_profit_vnd"] is not None and y["operating_cash_flow_vnd"] < y["parent_profit_vnd"])
        )
        if weak_count > 0:
            negative = sum(y["operating_cash_flow_vnd"] < 0 for y in comparable)
            notes.append(
                f"Có {weak_count}/{len(comparable)} năm dòng tiền kinh doanh thấp hơn lợi nhuận của cổ đông công ty mẹ hoặc âm"
                + (f", trong đó {negative} năm âm." if negative else ".")
            )
        else:
            notes.append(
                f"Trong cả {len(comparable)} năm có số liệu, dòng tiền kinh doanh đều không âm và không thấp hơn lợi nhuận của cổ đông công ty mẹ."
            )
        if all(y["operating_cash_flow_vnd"] is not None and y["parent_profit_vnd"] is not None for y in years):
            cash = _billions(sum(y["operating_cash_flow_vnd"] for y in years))
            profit = _billions(sum(y["parent_profit_vnd"] for y in years))
            notes.append(
                f"Cộng cả {len(years)} năm: dòng tiền kinh doanh {cash} tỷ đồng, "
                f"lợi nhuận của cổ đông công ty mẹ {profit} tỷ đồng."
            )
        if weak_count > 0 and industry in _CASH_TIMING_NOTES:
            notes.append(_CASH_TIMING_NOTES[industry])

    # 3. Borrowings / equity changed by 10 percentage points or more (exact integer check).
    b0, e0 = first["borrowings_vnd"], first["equity_vnd"]
    b1, e1 = last["borrowings_vnd"], last["equity_vnd"]
    if b0 is not None and e0 is not None and e0 > 0 and b1 is not None and e1 is not None and e1 > 0:
        diff_num = b1 * e0 - b0 * e1
        denom = e0 * e1
        if abs(diff_num) * 10 >= denom:
            start_pct = _vn(b0 / e0 * 100, 1)
            end_pct = _vn(b1 / e1 * 100, 1)
            if diff_num > 0:
                notes.append(
                    f"Nợ vay / vốn chủ sở hữu tăng từ {start_pct}% năm {first['fiscal_year']} lên {end_pct}% năm {last['fiscal_year']}."
                )
            else:
                notes.append(
                    f"Nợ vay / vốn chủ sở hữu giảm từ {start_pct}% năm {first['fiscal_year']} xuống {end_pct}% năm {last['fiscal_year']}."
                )

    # 4. A quarter or more of equity belongs to the other owners of the subsidiaries.
    minority = last["minority_vnd"]
    if minority is not None and e1 is not None and e1 > 0 and minority * 4 >= e1:
        notes.append(
            f"Cuối năm {last['fiscal_year']}, {_ratio_pct(minority, e1)} vốn chủ sở hữu thuộc về cổ đông khác ở các công ty con, "
            "không thuộc cổ đông của mã này."
        )

    return notes


def _title(years):
    return f"{_YEAR_WORDS[len(years)]} năm gần đây"


def preview(item):
    years = item["years"]
    first, last = years[0], years[-1]
    profit = _billions(last["parent_profit_vnd"])
    value = profit if last["parent_profit_vnd"] is None else f"{profit} tỷ đồng"
    return (f"{_title(years)} · {first['fiscal_year']}–{last['fiscal_year']} · "
            f"Lợi nhuận của cổ đông công ty mẹ {last['fiscal_year']} {value}")


def render_block(item, industry: str | None = None) -> str:
    if not item:
        return ""
    years = item["years"]
    title = _title(years)
    sticky_style = (
        "position:sticky;left:0;z-index:1;background:var(--surface,Canvas);"
        "text-align:left;padding:6px 10px 6px 0;min-width:112px;max-width:140px;"
        "vertical-align:top;border-bottom:1px solid rgba(148,163,184,.25)"
    )
    cell_style = (
        "text-align:right;padding:6px 8px;white-space:nowrap;vertical-align:top;"
        "border-bottom:1px solid rgba(148,163,184,.25)"
    )
    head_cell_style = (
        "text-align:right;padding:6px 8px;white-space:nowrap;vertical-align:bottom;"
        "border-bottom:1px solid rgba(148,163,184,.45)"
    )
    head_sticky_style = (
        "position:sticky;left:0;z-index:1;background:var(--surface,Canvas);"
        "text-align:left;padding:6px 10px 6px 0;min-width:112px;max-width:140px;"
        "vertical-align:bottom;border-bottom:1px solid rgba(148,163,184,.45)"
    )

    header_cols = []
    for y in years:
        label = f"<div>{escape(str(y['fiscal_year']))}</div>"
        if not y["period_end"].endswith("-12-31"):
            label += f'<div style="font-size:.72em;font-weight:400">đến {_day(y["period_end"])}</div>'
        if y["restated"]:
            label += '<div style="font-size:.72em;font-weight:400">điều chỉnh lại</div>'
        header_cols.append(f'<th scope="col" style="{head_cell_style}">{label}</th>')

    rows_spec = (
        ("Doanh thu", [_billions(y["revenue_vnd"]) for y in years]),
        ("Biên lãi gộp", [_ratio_pct(y["gross_profit_vnd"], y["revenue_vnd"]) for y in years]),
        ("Lợi nhuận của cổ đông công ty mẹ", [_billions(y["parent_profit_vnd"]) for y in years]),
        ("Dòng tiền kinh doanh", [_billions(y["operating_cash_flow_vnd"]) for y in years]),
        ("Nợ vay / vốn chủ sở hữu", [_ratio_pct(y["borrowings_vnd"], y["equity_vnd"]) for y in years]),
    )
    body_rows = []
    for row_label, values in rows_spec:
        cells = "".join(f'<td style="{cell_style}">{escape(v)}</td>' for v in values)
        body_rows.append(
            f'<tr><th scope="row" style="{sticky_style};font-weight:400">{escape(row_label)}</th>{cells}</tr>'
        )

    source_cells = []
    for y in years:
        page_text = escape(str(y["page"]))
        url = y.get("source_url")
        if https_url(url):
            link = (
                f'<a href="{escape(url, quote=True)}#page={page_text}" '
                f'target="_blank" rel="noopener noreferrer">tr. {page_text}</a>'
            )
        else:
            link = f"tr. {page_text}"
        source_cells.append(f'<td style="{cell_style};border-bottom:none;font-size:.78em">{link}</td>')
    source_row = (
        f'<tr><th scope="row" style="{sticky_style};border-bottom:none;font-weight:400;font-size:.78em">'
        f'Nguồn gốc</th>{"".join(source_cells)}</tr>'
    )

    notes_html = "".join(f'<p style="margin:4px 0 0">{escape(note)}</p>' for note in _summary_sentences(years, industry))
    scope_label = SCOPE_LABELS.get(years[0]["scope"], years[0]["scope"])
    footer = f"Đơn vị: tỷ đồng (trừ dòng %). {scope_label}, kiểm tra ngày {_day(item['checked_on'])}."

    return (
        '<section data-annual-history-card style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
        'padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">'
        f'<h3 style="font-size:1.05rem;margin:0 0 8px">{escape(title)}</h3>'
        '<div style="overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%">'
        '<table style="border-collapse:separate;border-spacing:0;width:100%;font-size:.82rem;line-height:1.35">'
        f'<thead><tr><th scope="col" style="{head_sticky_style}">Chỉ tiêu</th>{"".join(header_cols)}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        f'<tfoot>{source_row}</tfoot>'
        '</table></div>'
        + notes_html
        + f'<p style="margin:6px 0 0;font-size:.82rem">{escape(footer)}</p>'
        + "</section>"
    )
