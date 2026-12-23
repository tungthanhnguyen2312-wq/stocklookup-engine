"""Private card: cash dividends whose record date fell in the last twelve months, from VSDC notices.

Display only. A past dividend is not a promise; it never feeds a screen or score.
"""
import json
import re
from datetime import date
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_company_debt import _vn
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date
from stocklookup_core.decision.upcoming_rights import _day, _number

CONFIG = "vsdc_cash_dividends_v1.json"
KEYS = {"ticker", "cash_vnd", "record_date", "payment_date", "notice_date", "source_url", "source_sha256"}
SHARE_KEYS = {"ticker", "record_date", "new_per_old", "source_url"}
TABLE_MIN_YIELD = 0.05


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "covers_from", "covers_to", "items", "share_events"}
            or data["contract_version"] != "vsdc_cash_dividends/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list) or not isinstance(data["share_events"], list)
            or iso_date(data["covers_from"]) >= iso_date(data["covers_to"])):
        raise ValueError("Invalid cash dividend contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or type(item["cash_vnd"]) not in (int, float) or not 0 < item["cash_vnd"] < 1_000_000
                or not https_url(item["source_url"]) or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
            raise ValueError("Invalid cash dividend item")
        iso_date(item["record_date"])
        iso_date(item["notice_date"])
        if item["payment_date"] is not None:
            iso_date(item["payment_date"])
        key = (item["ticker"], item["record_date"], item["cash_vnd"], item["payment_date"])
        if key in seen:
            raise ValueError("Duplicate cash dividend item")
        seen.add(key)
    for event in data["share_events"]:
        if (not isinstance(event, dict) or set(event) != SHARE_KEYS
                or not isinstance(event["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", event["ticker"])
                or (event["new_per_old"] is not None
                    and (type(event["new_per_old"]) not in (int, float) or not 0 < event["new_per_old"] < 100))
                or not https_url(event["source_url"])):
            raise ValueError("Invalid share event")
        iso_date(event["record_date"])
    return data


def _year_before(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return date(day.year - 1, 2, 28)


def summaries(data, session, valuation_rows=()):
    """Per ticker: payments in the twelve months to the session, their sum on today's share count and the yield."""
    cutoff = iso_date(session)
    start = _year_before(cutoff)
    if iso_date(data["covers_from"]) > start:
        return {}  # a shorter window would understate every total
    price = {row["ticker"]: row for row in valuation_rows or ()}
    out = {}
    for item in data["items"]:
        if start < iso_date(item["record_date"]) <= cutoff and iso_date(item["notice_date"]) <= cutoff:
            out.setdefault(item["ticker"], []).append(item)
    result = {}
    for ticker, items in out.items():
        items.sort(key=lambda item: (item["record_date"], item["payment_date"] or ""), reverse=True)
        events = [e for e in data["share_events"] if e["ticker"] == ticker
                  and iso_date(e["record_date"]) <= cutoff]
        total, adjusted, unknown = 0.0, False, False
        for item in items:
            value = item["cash_vnd"]
            for event in events:
                # Free shares handed out later split the same payout over more shares.
                if event["record_date"] > item["record_date"]:
                    if event["new_per_old"] is None:
                        unknown = True
                    else:
                        value, adjusted = value / (1 + event["new_per_old"]), True
            total += value
        row = price.get(ticker) or {}
        close = row.get("price_vnd")
        eps = ((row.get("metrics") or {}).get("eps_ttm") or {}).get("value")
        good = isinstance(close, (int, float)) and close > 0 and not unknown
        result[ticker] = {
            "items": items, "total_vnd": total, "adjusted": adjusted, "share_change_unknown": unknown,
            "yield": total / close if good else None,
            "payout": total / eps if isinstance(eps, (int, float)) and eps > 0 and not unknown else None}
    return result


def _sentence(summary):
    count = len(summary["items"])
    text = (f'{_number(round(summary["total_vnd"]))} đồng mỗi cổ phiếu trong 12 tháng'
            + (f" ({count} đợt)" if count > 1 else ""))
    if summary["yield"] is not None:
        text += f', bằng {_vn(summary["yield"] * 100, 1)}% giá hiện tại'
    if summary["payout"] is not None:
        text += f' và {_vn(summary["payout"] * 100, 0)}% lợi nhuận bốn quý gần nhất'
    text += "."
    if summary["payout"] is not None and summary["payout"] > 1:
        text += " Trả nhiều hơn số lãi, khó giữ mức này nếu lợi nhuận không tăng."
    return text


def render_block(summary):
    if not summary:
        return ""
    lines = "".join(
        f'<li>{_number(item["cash_vnd"])} đồng, chốt danh sách {_day(item["record_date"])}'
        + (f', trả {_day(item["payment_date"])}' if item["payment_date"] else "")
        + f' · <a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
          'Thông báo VSDC</a></li>' for item in summary["items"])
    notes = ""
    if summary["share_change_unknown"]:
        notes = ("<p>Sau các đợt trả này công ty còn chia thêm cổ phiếu mà thông báo không đọc được tỷ lệ, "
                 "nên không tính tỷ suất.</p>")
    elif summary["adjusted"]:
        notes = "<p>Tổng đã quy về số cổ phiếu sau các đợt chia cổ phiếu, nên thấp hơn tổng các dòng dưới đây.</p>"
    return ('<section data-cash-dividends style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Cổ tức tiền mặt 12 tháng qua</h3>'
            f"<p>{escape(_sentence(summary))}</p>{notes}<ul>{lines}</ul>"
            "<p>Chưa trừ thuế. Cổ tức đã trả không bảo đảm năm sau còn trả.</p></section>")


def render_table(result):
    rows = sorted(((s["yield"], ticker, s) for ticker, s in result.items()
                   if s["yield"] is not None and s["yield"] >= TABLE_MIN_YIELD), key=lambda r: (-r[0], r[1]))
    if not rows:
        return ""
    body = "".join(
        '<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={ticker}&amp;view=dossier">{ticker}</a><br>'
        f"<small>{_vn(value * 100, 1)}%</small></td>"
        f'<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">{escape(_sentence(summary))}</td></tr>'
        for value, ticker, summary in rows)
    return ('<details class="card mb-4" data-cash-dividend-table style="padding:14px 16px">'
            f"<summary><strong>Cổ tức tiền mặt từ {_vn(TABLE_MIN_YIELD * 100, 0)}% giá trở lên</strong>"
            f" ({len(rows)} mã, tính 12 tháng qua)</summary>"
            '<p style="margin:10px 0">Tính theo ngày chốt danh sách trên thông báo VSDC, chưa trừ thuế. '
            "Tỷ suất cao có thể do giá đã giảm mạnh hoặc công ty trả một lần, nên xem kèm tỷ lệ trên lợi nhuận.</p>"
            f'<table style="width:100%"><tbody>{body}</tbody></table></details>')


def script(result):
    return ("const cashDividendTable = " + json.dumps(render_table(result), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !cashDividendTable) return;
  const rights = explore.querySelector("[data-upcoming-rights]");
  if (rights) rights.insertAdjacentHTML("afterend", cashDividendTable);
  else explore.insertAdjacentHTML("afterbegin", cashDividendTable);
})();
""")
