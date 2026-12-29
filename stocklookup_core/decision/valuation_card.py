"""Plain-language valuation card for one company page (PRIVATE surface only).

Display only: it repeats values already computed in the local valuation index and never
computes, ranks or qualifies anything itself.
"""
from __future__ import annotations

import re
from datetime import date
from html import escape
from math import isfinite

from stocklookup_core.decision.reviewed_one_off_earnings import https_url

_METRICS = (
    ("pe_ttm", "P/E", 1, 1, ""),
    ("pb", "P/B", 2, 1, ""),
    ("roe_ttm", "ROE", 1, 100, "%"),
    ("roa_ttm", "ROA", 1, 100, "%"),
    ("eps_ttm", "Lãi mỗi cổ phiếu (EPS)", 0, 1, " đ"),
    ("bvps", "Giá trị sổ sách/CP", 0, 1, " đ"),
    ("ev_sales", "EV/Doanh thu", 2, 1, ""),
)
_SOURCES = {"BCTC gốc": "báo cáo tài chính gốc", "official_issuer_ir": "công bố của công ty",
            "VietstockOwner": "Vietstock", "AlgolabOwner": "Algolab"}
_NOTES = (
    ("EARNINGS_QUALITY:REVIEWED_ONE_OFF_ITEMS",
     "Lợi nhuận có khoản một lần lớn, nên P/E và ROE không phản ánh hoạt động thường xuyên."),
    ("EARNINGS_QUALITY:LAST_YEAR_Q4_OVER_HALF",
     "Hơn nửa lợi nhuận bốn quý nằm ở quý 4 năm trước. P/E có thể đổi mạnh khi công ty công bố quý 4 năm nay."),
    ("EARNINGS_QUALITY:SINGLE_QUARTER_PROFIT_SPIKE", "Lợi nhuận tăng vọt trong một quý."),
    ("EARNINGS_QUALITY:EARNINGS_NOT_BACKED_BY_CASH",
     "Tiền thu từ kinh doanh thấp hơn nhiều so với lợi nhuận."),
    ("PENDING_RIGHTS", "Công ty có đợt phát hành cổ phiếu chưa đăng ký xong, nên vốn hóa có thể sẽ đổi."),
    ("UNLISTED_CLASS", "Công ty có cổ phiếu chưa niêm yết, đã tính trong vốn hóa."),
    ("SHARES_REDUCED_AFTER_REPORT",
     "Số cổ phiếu lưu hành đã giảm sau kỳ báo cáo. Vốn hóa dùng số cổ phiếu mới."),
    ("SHARES_ISSUED_AFTER_REPORT",
     "Công ty phát hành thêm cổ phiếu sau kỳ báo cáo. Vốn hóa đã tính số cổ phiếu mới, vốn chủ thì chưa."),
    ("REVIEWED_SHARE_COUNT_MISMATCH",
     "Số cổ phiếu từ nguồn dữ liệu không khớp với số đã đối chiếu từ công bố của công ty."),
    ("PB_BVPS_BASIS_MISMATCH",
     "Giá trị sổ sách mỗi cổ phiếu không khớp cơ sở với P/B nên tạm ẩn."),
    ("PE_EPS_TTM_BASIS_INCONSISTENT", "P/E và lãi mỗi cổ phiếu lấy từ hai cách tính khác nhau, không nên ghép với nhau."),
    ("PRICE_BASIS_UNPROVEN", "Chưa chắc giá đã được điều chỉnh đúng sau các đợt chia cổ tức, phát hành thêm."),
)
_STALE_DAYS = 200
_STALE_TRADE_DAYS = 30
_MAX_ROE = 10  # beyond 1,000% the equity is close to zero and the ratio says nothing


def _vn(number, digits):
    return f"{number:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def _day(value):
    return "/".join(reversed(str(value).split("-")))


def _value(row, key):
    return _number(((row.get("metrics") or {}).get(key) or {}).get("value"))


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) else None


def _age(session, day):
    try:
        return (date.fromisoformat(str(session)[:10]) - date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 0


def _period_end(cell):
    """The cell's own end date, or the last day of the year or quarter it names."""
    named = re.fullmatch(r"(\d{4})(?:-Q([1-4]))?", str(cell.get("reporting_period") or ""))
    if cell.get("period_end") or not named:
        return cell.get("period_end")
    return f"{named[1]}-{('03-31', '06-30', '09-30', '12-31')[int(named[2] or 4) - 1]}"


def render_block(row, session, *, fallback_close=None):
    cells = row.get("metrics") or {}
    shown = [(key, label, digits, factor, unit, _value(row, key))
             for key, label, digits, factor, unit in _METRICS]
    negative_equity = (_value(row, "bvps") or 0) < 0
    if negative_equity:  # a loss over negative equity would read as a positive return
        shown = [item for item in shown if item[0] != "roe_ttm"]
    tiny_equity = not negative_equity and abs(_value(row, "roe_ttm") or 0) > _MAX_ROE
    losing = any((_value(row, k) or 0) < 0 for k in ("eps_ttm", "roa_ttm", *(() if negative_equity else ("roe_ttm",))))
    present = [item for item in shown if item[5] is not None]
    if not present and not row.get("hose_first_session") and fallback_close is None:
        return ""
    tiles = []
    for key, label, digits, factor, unit, value in shown:
        if key == "roe_ttm" and tiny_equity:
            text = "Không có ý nghĩa"
        elif value is not None:
            text = _vn(value * factor, digits) + unit
        elif key == "pe_ttm" and losing:
            text = "Đang lỗ"
        elif key == "pb" and negative_equity:
            text = "Vốn chủ âm"
        elif key in ("pe_ttm", "pb"):
            text = "Chưa có"
        else:
            continue
        tiles.append('<div style="min-width:0"><small>' + escape(label) + "</small><br><strong>"
                     + escape(text) + "</strong></div>")
    lines = []
    if fallback_close is not None:
        lines.append(f"Giá đóng cửa ngày {escape(_day(session))}: {_vn(fallback_close, 0)} đồng.")
    price, cap = _number(row.get("price_vnd")), _number(row.get("market_cap_vnd"))
    traded = next((c["last_trade_session"] for c in cells.values() if c and c.get("last_trade_session")), None)
    if price and cap:
        when = f", giao dịch gần nhất ngày {escape(_day(traded))}" if traded else ""
        if (row.get("price_source") or {}).get("kind") == "HOSE_REFERENCE_PRICE":
            reference_day = escape(_day(row["price_source"]["date"]))
            lines.append("Nguồn dữ liệu chưa có giá khớp lệnh. Định giá tạm dùng giá tham chiếu "
                         f"{_vn(price, 0)} đồng do HOSE công bố cho ngày {reference_day}. "
                         f"Vốn hóa {_vn(cap / 1e9, 0)} tỷ đồng, tính trên số cổ phiếu niêm yết.")
        else:
            lines.append(f"Giá {_vn(price, 0)} đồng{when}. Vốn hóa {_vn(cap / 1e9, 0)} tỷ đồng.")
    sales = row.get("reviewed_revenue")
    if sales:
        change = sales.get("ytd_growth", sales.get("fiscal_growth"))
        trend = "" if change is None else (f"gấp {_vn(change + 1, 1)} lần" if change > 2 else f"tăng {_vn(change * 100, 0)}%" if change >= .005 else f"giảm {_vn(-change * 100, 0)}%"
                 if change <= -.005 else "gần như không đổi")
        months = f"{sales['fiscal_months']} tháng đầu năm tài chính" if "fiscal_months" in sales else "9 tháng đầu năm"
        lines.append(f"Doanh thu bốn quý gần nhất {_vn(sales['ttm_vnd'] / 1e9, 0)} tỷ đồng"
                     + (f"; {months} {trend} {'' if change > 2 else 'so với '}cùng kỳ." if trend else "."))
        if "ytd_gross_margin" in sales:
            now, before = (_vn(sales[k] * 100, 1) for k in ("ytd_gross_margin", "prior_ytd_gross_margin"))
            lines.append(f"Biên lãi gộp 9 tháng {now}%, cùng kỳ {before}%. Đây là phần doanh thu còn lại sau giá vốn.")
    first = row.get("hose_first_session")
    if first:
        limit = ""
        if str(session)[:10] == first["date"] and traded in (None, first["date"]):
            limit = {first["ceiling_vnd"]: " Giá đóng cửa bằng giá trần.",
                     first["floor_vnd"]: " Giá đóng cửa bằng giá sàn."}.get(price, "")
        lines.append(f'Phiên đầu tại HOSE ngày {escape(_day(first["date"]))}: giá tham chiếu '
                     f'{_vn(first["reference_price_vnd"], 0)} đồng, sàn {_vn(first["floor_vnd"], 0)}, '
                     f'trần {_vn(first["ceiling_vnd"], 0)}. Phiên này chỉ khớp lệnh lô chẵn '
                     f'(<a href="{escape(first["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                     f"thông báo của HOSE</a>).{limit}")
    groups = {}
    for key, label, *_ in present:
        cell = cells[key]
        groups.setdefault((_period_end(cell), cell.get("provider")), []).append((label, cell))
    old = False
    for (end, provider), members in groups.items():
        source = escape(_SOURCES.get(provider, provider or "số liệu tổng hợp"))
        url = members[0][1].get("source_url")
        if url and https_url(url):
            source = (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                      f"{source}</a>")
        names = "" if len(groups) == 1 else escape(", ".join(label for label, _ in members)) + ": "
        if end:
            lines.append(f"{names}{'số' if names else 'Số'} liệu đến {escape(_day(end))}, theo {source}.")
            old = old or _age(session, end) > _STALE_DAYS
        else:
            lines.append(f"{names}{'theo' if names else 'Theo'} {source}.")
    codes = list(row.get("row_warnings") or ())
    for item in present:
        cell = cells[item[0]]
        codes += list(cell.get("warnings") or ()) + list(cell.get("screen_ineligible_reasons") or ())
    notes = [text for marker, text in _NOTES if any(marker in code for code in codes)]
    if traded and _age(session, traded) > _STALE_TRADE_DAYS:
        notes.insert(0, f"Cổ phiếu không có giao dịch từ sau ngày {_day(traded)}, nên giá và định giá có thể đã cũ.")
    if tiny_equity:
        notes.insert(0, "Vốn chủ sở hữu gần bằng 0 so với lãi hoặc lỗ bốn quý, nên ROE không có ý nghĩa.")
    if old:
        notes.insert(0, "Có số liệu cũ hơn hai quý, cần đối chiếu báo cáo mới.")
    return ('<section data-valuation-card style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Định giá</h3>'
            '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px;margin:0 0 10px">'
            + "".join(tiles) + "</div>"
            + "".join(f'<p style="margin:0 0 4px">{line}</p>' for line in lines)
            + ('<ul style="margin:8px 0 0">' + "".join(f"<li>{escape(n)}</li>" for n in notes) + "</ul>" if notes else "")
            + "</section>")
