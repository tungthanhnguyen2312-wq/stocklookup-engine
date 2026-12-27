"""Private debt and cash context from reviewed original filings."""
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_company_debt_v1.json"
STOCKS = ("short_term_debt_vnd", "long_term_debt_vnd", "cash_vnd", "short_term_htm_vnd")
OPTIONAL_STOCKS = ("bonds_due_12m_vnd", "overdue_principal_vnd", "overdue_extended_vnd")
KEYS = {*STOCKS, *OPTIONAL_STOCKS, "operating_cash_flow_9m_vnd", "pbt_9m_vnd",
        "ticker", "as_of_date", "overdue_page", "pages", "source_url", "source_sha256",
        "published_date", "review"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_company_debt/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid company debt contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) - {"notes", "flow_months"} != KEYS:
            raise ValueError("Invalid company debt keys")
        page = item["overdue_page"]
        principal = item["overdue_principal_vnd"]
        cash_flow = item["operating_cash_flow_9m_vnd"]
        notes = item.get("notes", ["-"])
        if (not isinstance(notes, list) or not notes
                or not all(isinstance(note, str) and note.strip() for note in notes)
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["review"] not in ("SINGLE_READING", "TWO_INDEPENDENT_READINGS")
                or any(type(item[k]) is not int or item[k] < 0 for k in STOCKS)
                or any(item[k] is not None and (type(item[k]) is not int or item[k] < 0)
                       for k in OPTIONAL_STOCKS)
                or (cash_flow is not None and type(cash_flow) is not int)
                or type(item["pbt_9m_vnd"]) is not int
                # a fiscal year that does not end in December prints 3, 6 or 12 months at this date
                or type(item.get("flow_months", 9)) is not int or item.get("flow_months", 9) not in (3, 6, 9, 12)
                or (page is not None and (type(page) is not int or page <= 0))
                or (principal is not None and page is None)
                or (principal is None and (page is not None or item["overdue_extended_vnd"] is not None))
                or not isinstance(item["pages"], str) or not item["pages"].strip()
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-fA-F]{64}", item["source_sha256"])):
            raise ValueError("Invalid reviewed debt item")
        day = iso_date(item["as_of_date"])
        published = iso_date(item["published_date"])
        key = (item["ticker"], day)
        if published < day or key in seen:
            raise ValueError("Invalid publication date or duplicate debt item")
        seen.add(key)
    return data["items"]


def summary(items, ticker, session):
    cutoff = iso_date(session)
    eligible = [row for row in items if row["ticker"] == ticker
                and row["review"] == "TWO_INDEPENDENT_READINGS"
                and iso_date(row["as_of_date"]) <= cutoff
                and iso_date(row["published_date"]) <= cutoff]
    if not eligible:
        return None
    item = max(eligible, key=lambda row: row["as_of_date"])
    short = item["short_term_debt_vnd"]
    total = short + item["long_term_debt_vnd"]
    return dict(item, total_debt_vnd=total, short_share=short / total if total else None,
                cash_cover=item["cash_vnd"] / short if short else None)


def attach(payload, items):
    """Give each ordinary company of the private index its debt, cash and cash flow, for reading and filtering only."""
    owned = {}
    for item in items:
        owned.setdefault(item["ticker"], []).append(item)
    count = 0
    for row in payload["rows"]:
        item = row.get("entity_class") == "corporate" and summary(owned.get(row["ticker"], ()), row["ticker"], payload["session"])
        if not item:
            continue
        pb, cap = (row.get("metrics") or {}).get("pb") or {}, row.get("market_cap_vnd")
        same_day = pb.get("period_end") == item["as_of_date"] and (pb.get("value") or 0) > 0 and cap
        cash = item["cash_vnd"] + item["short_term_htm_vnd"]
        row["reviewed_debt"] = {
            "as_of": item["as_of_date"], "flow_months": item.get("flow_months", 9),
            "total_debt_vnd": item["total_debt_vnd"], "cash_vnd": cash,
            # equity of the parent's shareholders, as the P/B of the same balance sheet uses it
            "net_debt_to_equity": (item["total_debt_vnd"] - cash) / (cap / pb["value"]) if same_day else None,
            "operating_cash_flow_vnd": item["operating_cash_flow_9m_vnd"], "pbt_vnd": item["pbt_9m_vnd"]}
        count += 1
    return {"companies": count}


def _vn(value, digits):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def _amount(value):
    if abs(value) >= 10**12:
        return f"{_vn(value / 10**12, 1)} nghìn tỷ đồng"
    # two digits below 100 million, so that a small amount never reads as 0,0
    digits = 0 if not value or abs(value) >= 10**10 else 1 if abs(value) >= 10**8 else 2
    return f"{_vn(value / 10**9, digits)} tỷ đồng"


def _share(value):
    if 0.99 < value < 1:
        return "hơn 99%"  # rounding would say 100%, that is, all of it
    return "dưới 1%" if 0 < value < 0.01 else f"{_vn(value * 100, 0)}%"


def _cash_lines(row):
    """What the reported figures already say when they are read together; no view on the company."""
    lines = []
    months = row.get("flow_months", 9)
    period = f"{months} tháng" + (" đầu năm" if months == 9 else " từ đầu năm tài chính")
    cash_flow, profit = row["operating_cash_flow_9m_vnd"], row["pbt_9m_vnd"]
    net_debt = row["total_debt_vnd"] - row["cash_vnd"] - row["short_term_htm_vnd"]
    if cash_flow is not None and profit is not None and cash_flow < 0 < profit and net_debt > 0:
        lines.append(f"{period.capitalize()} có lãi trước thuế {_amount(profit)} nhưng dòng tiền kinh doanh âm "
                     f"{_amount(-cash_flow)}, trong khi nợ vay vẫn lớn hơn tiền và đầu tư giữ đến hạn.")
    bonds = row["bonds_due_12m_vnd"]
    if bonds and bonds > row["cash_vnd"] + row["short_term_htm_vnd"]:
        lines.append(f"Trái phiếu đến hạn trong 12 tháng ({_amount(bonds)}) lớn hơn tiền và đầu tư giữ đến hạn đang có.")
    return lines


def render_block(summary):
    if not summary:
        return ""
    row = summary
    sentence = f"Nợ vay {_amount(row['total_debt_vnd'])}"
    if row["short_share"] is not None:
        sentence += f", trong đó {_share(row['short_share'])} phải trả trong 12 tháng"
    sentence += f". Tiền mặt {_amount(row['cash_vnd'])}"
    if row["cash_cover"] is not None:
        sentence += (f", {'' if 0 < row['cash_cover'] < 0.01 else 'bằng '}{_share(row['cash_cover'])} nợ ngắn hạn")
    else:
        sentence += ". Không có nợ vay ngắn hạn"
    parts = ['<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
             'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
             '<h3 style="font-size:1.05rem;margin:0 0 8px">Nợ vay và tiền mặt</h3>',
             f'<p>{escape(sentence)}.</p>']
    parts.extend(f'<p>{escape(line)}</p>' for line in _cash_lines(row))
    if row["overdue_principal_vnd"] is not None:
        warning = f"Báo cáo ghi {_amount(row['overdue_principal_vnd'])} nợ gốc đã đáo hạn"
        if row["overdue_extended_vnd"] is not None:
            warning += f"; bên cho vay mới đồng ý gia hạn {_amount(row['overdue_extended_vnd'])}"
        warning += f" (trang {row['overdue_page']})."
        parts.append(f'<p><strong>{escape(warning)}</strong></p>')
    parts.extend(f'<p><strong>{escape(note)}</strong></p>' for note in row.get("notes", ()))
    parts.append('<table style="width:100%;table-layout:fixed;font-size:.78rem;overflow-wrap:anywhere">'
                 '<tbody>')
    months = row.get("flow_months", 9)
    period = f"{months} tháng" + ("" if months == 9 else " từ đầu năm tài chính")
    for label, key in (
        ("Vay ngắn hạn", "short_term_debt_vnd"),
        ("Vay dài hạn", "long_term_debt_vnd"),
        ("Trái phiếu đến hạn trong 12 tháng", "bonds_due_12m_vnd"),
        ("Tiền và tương đương tiền", "cash_vnd"),
        ("Đầu tư nắm giữ đến ngày đáo hạn, ngắn hạn", "short_term_htm_vnd"),
        (f"Dòng tiền kinh doanh {period}", "operating_cash_flow_9m_vnd"),
        (f"Lợi nhuận trước thuế {period}", "pbt_9m_vnd"),
    ):
        value = row[key]
        if key == "bonds_due_12m_vnd" and value is None:
            continue
        formatted = _amount(value) if value is not None else f"Báo cáo không in số {period}"
        parts.append(f'<tr><th style="text-align:left;width:55%">{escape(label)}</th>'
                     f'<td style="text-align:right">{escape(formatted)}</td></tr>')
    parts.append('</tbody></table><p>Khoản đầu tư nắm giữ đến ngày đáo hạn có thể gồm cả tiền cho vay, '
                 'nên không cộng vào tiền mặt.</p>')
    if https_url(row["source_url"]):
        parts.append(f'<p><a href="{escape(row["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                     'BCTC gốc</a></p>')
    parts.append('</section>')
    return "".join(parts)
