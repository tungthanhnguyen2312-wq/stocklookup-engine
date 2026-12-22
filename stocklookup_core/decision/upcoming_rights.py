"""Private card: dividends and share rights whose dates are still ahead, read on VSDC/HOSE notices.

Display only. It never adjusts a price or a share count and never feeds a screen or score.
"""
import json
import re
from datetime import timedelta
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_upcoming_rights_v1.json"
KINDS = ("CASH_DIVIDEND", "STOCK_DIVIDEND", "BONUS_ISSUE", "RIGHTS_ISSUE")
DATES = ("ex_date", "record_date", "payment_date", "subscription_from", "subscription_to")
KEYS = {"ticker", "kind", "cash_vnd", "ratio", "issue_price_vnd", *DATES,
        "notice_date", "source_url", "source_sha256"}
NUMBER = r"\d+(?:\.\d+)?"


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "covers_to", "closed_days", "items"}
            or data["contract_version"] != "reviewed_upcoming_rights/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid upcoming rights contract")
    iso_date(data["covers_to"])
    if not isinstance(data["closed_days"], list):
        raise ValueError("Invalid closed days")
    closed = frozenset(iso_date(day) for day in data["closed_days"])
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != KEYS or item["kind"] not in KINDS:
            raise ValueError("Invalid upcoming rights keys")
        cash, ratio, price = item["cash_vnd"], item["ratio"], item["issue_price_vnd"]
        dates = {name: iso_date(item[name]) for name in DATES if item[name] is not None}
        iso_date(item["notice_date"])
        if (not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or "record_date" not in dates
                or (item["kind"] == "CASH_DIVIDEND") != (type(cash) in (int, float) and cash > 0)
                or (cash is not None and "payment_date" not in dates)
                or (item["kind"] == "RIGHTS_ISSUE") != ("subscription_to" in dates)
                or (ratio is not None and (not isinstance(ratio, str)
                                           or not re.fullmatch(f"{NUMBER}:{NUMBER}", ratio)))
                or (ratio is None and item["kind"] in ("STOCK_DIVIDEND", "BONUS_ISSUE"))
                or (price is not None and (type(price) is not int or price <= 0))
                or ("ex_date" in dates and dates["ex_date"] >= dates["record_date"])
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
            raise ValueError("Invalid upcoming rights item")
        key = (item["ticker"], item["kind"], item["record_date"], item["payment_date"])
        if key in seen:
            raise ValueError("Duplicate upcoming rights item")
        seen.add(key)
    return data["items"], closed


def _step(day, direction, closed):
    day += timedelta(days=direction)
    while day.weekday() > 4 or day in closed:
        day += timedelta(days=direction)
    return day


def upcoming(items, session, closed=frozenset()):
    """Events still ahead of the session: [(still_open, next_date, item)], soonest first."""
    cutoff = iso_date(session)
    next_session = _step(cutoff, 1, closed)
    rows = []
    for item in items:
        if iso_date(item["notice_date"]) > cutoff:
            continue
        record_day = iso_date(item["record_date"])
        printed = iso_date(item["ex_date"]) if item["ex_date"] is not None else None
        # The right needs a purchase before the ex-date: the session just before the record date when
        # the notice does not print one.
        ex_day = printed or _step(record_day, -1, closed)
        end = item["subscription_to"] or item["payment_date"]
        if ex_day > next_session:
            rows.append((True, printed or record_day, item))
        elif end is not None and iso_date(end) > cutoff:
            rows.append((False, iso_date(end), item))
        elif end is None and record_day > cutoff:
            rows.append((False, record_day, item))
    return sorted(rows, key=lambda row: (not row[0], row[1], row[2]["ticker"]))


def _day(value):
    return "/".join(reversed(str(value).split("-")))


def _number(value):
    text = f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return text.translate(str.maketrans(",.", ".,"))


def _ratio(item):
    def exact(part):
        whole, _, decimals = part.partition(".")
        return _number(int(whole)) + ("," + decimals if decimals else "")

    return tuple(exact(part) for part in item["ratio"].split(":"))


def describe(item):
    if item["kind"] == "CASH_DIVIDEND":
        text = f'Cổ tức tiền {_number(item["cash_vnd"])} đồng mỗi cổ phiếu, trả ngày {_day(item["payment_date"])}'
    elif item["kind"] == "RIGHTS_ISSUE":
        text = "Quyền mua cổ phiếu mới"
        if item["ratio"] is not None:
            have, get = _ratio(item)
            text += f": có {have} cổ phiếu được mua {get}"
        if item["issue_price_vnd"] is not None:
            text += f', giá {_number(item["issue_price_vnd"])} đồng'
        text += f'. Hạn đăng ký và nộp tiền {_day(item["subscription_to"])}'
    else:
        have, get = _ratio(item)
        label = "Cổ tức bằng cổ phiếu" if item["kind"] == "STOCK_DIVIDEND" else "Cổ phiếu thưởng"
        text = f"{label}: có {have} cổ phiếu nhận thêm {get}"
    if item["ex_date"] is not None:
        return f'{text}. Giao dịch không hưởng quyền từ {_day(item["ex_date"])}'
    return f'{text}. Ngày chốt danh sách {_day(item["record_date"])}'


def _source(item):
    return (f'<a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            'Thông báo gốc</a>')


def render_table(rows):
    if not rows:
        return ""

    def body(open_rows):
        return "".join(
            f'<tr><td style="vertical-align:top;padding:6px 10px 6px 0;white-space:nowrap">'
            f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a><br>'
            f'<small>{_day(day)[:5]}</small></td>'
            f'<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">{escape(describe(item))}. '
            f'{_source(item)}</td></tr>'
            for still_open, day, item in rows if still_open is open_rows)

    parts = []
    for flag, title in ((True, "Còn kịp mua để nhận quyền"), (False, "Đã qua hạn mua, sắp trả hoặc sắp hết hạn nộp tiền")):
        html = body(flag)
        if html:
            parts.append(f'<h4 style="font-size:.95rem;margin:12px 0 4px">{title}</h4>'
                         f'<table style="width:100%"><tbody>{html}</tbody></table>')
    count = sum(1 for row in rows if row[0])
    latest = max(row[2]["notice_date"] for row in rows)
    return ('<details class="card mb-4" data-upcoming-rights style="padding:14px 16px">'
            f'<summary><strong>{len(rows)} đợt cổ tức và quyền mua sắp tới</strong>'
            f' ({count} đợt còn kịp mua để nhận quyền)</summary>'
            f'<p style="margin:10px 0">Đọc từ thông báo của VSDC và HOSE đến ngày {_day(latest)}, có thể chưa đủ mọi mã. '
            'Giá thường bị điều chỉnh giảm tương ứng trong ngày giao dịch không hưởng quyền.</p>'
            + "".join(parts) + "</details>")


def render_block(rows, ticker):
    own = [row for row in rows if row[2]["ticker"] == ticker]
    if not own:
        return ""
    lines = "".join(
        f'<li>{escape(describe(item))}. {"Còn kịp mua để nhận quyền. " if still_open else ""}{_source(item)}</li>'
        for still_open, _, item in own)
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Cổ tức và quyền mua sắp tới</h3>'
            f'<ul>{lines}</ul></section>')


def script(rows):
    return ("const upcomingRightsTable = " + json.dumps(render_table(rows), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (explore && upcomingRightsTable) explore.insertAdjacentHTML("afterbegin", upcomingRightsTable);
})();
""")
