"""Private loan quality from reviewed original filings."""
import json
import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_bank_asset_quality_v1.json"
CREDIT_CONFIG = "reviewed_bank_credit_cost_v1.json"
GROUPS = tuple(f"group_{i}_vnd" for i in range(1, 6))
AMOUNTS = (*GROUPS, "customer_loans_vnd", "outside_groups_vnd", "allowance_vnd")
KEYS = {*AMOUNTS, "ticker", "as_of_date", "page", "source_url", "source_sha256", "review"}


def _read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_bank_asset_quality/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid bank asset quality contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != KEYS:
            raise ValueError("Invalid item keys")
        if (not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["review"] not in ("SINGLE_READING_RECONCILED", "TWO_INDEPENDENT_READINGS")
                or any(type(item[k]) is not int or item[k] < 0 for k in AMOUNTS)
                or type(item["page"]) is not int or item["page"] <= 0
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-fA-F]{64}", item["source_sha256"])):
            raise ValueError("Invalid reviewed bank item")
        day = iso_date(item["as_of_date"])
        if abs(item["customer_loans_vnd"] - sum(item[k] for k in GROUPS)
               - item["outside_groups_vnd"]) > 2_000_000:
            raise ValueError("Loan groups do not reconcile")
        key = (item["ticker"], day)
        if key in seen:
            raise ValueError("Duplicate reviewed bank item")
        seen.add(key)
    return data["items"]


CREDIT_AMOUNTS = (
    "provision_expense_vnd", "provision_expense_prior_vnd", "accrued_interest_vnd",
    "accrued_interest_opening_vnd", "customer_deposits_vnd", "customer_deposits_opening_vnd",
    "demand_deposits_vnd", "demand_deposits_opening_vnd",
)
CREDIT_KEYS = {*CREDIT_AMOUNTS, "write_off_vnd", "pbt_vnd", "pbt_prior_vnd", "ticker",
               "period_start", "period_end", "pages", "source_url", "source_sha256", "review"}


def load_credit_cost(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_bank_credit_cost/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid bank credit cost contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != CREDIT_KEYS:
            raise ValueError("Invalid credit cost item keys")
        write_off = item["write_off_vnd"]
        if (not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["period_start"] != "2026-01-01" or item["period_end"] != "2026-09-30"
                or item["review"] not in ("SINGLE_READING", "TWO_INDEPENDENT_READINGS")
                or any(type(item[k]) is not int or item[k] < 0 for k in CREDIT_AMOUNTS)
                or any(type(item[k]) is not int for k in ("pbt_vnd", "pbt_prior_vnd"))
                or (write_off is not None and (type(write_off) is not int or write_off < 0))
                or not isinstance(item["pages"], str) or not item["pages"].strip()
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-fA-F]{64}", item["source_sha256"])
                or item["ticker"] in seen):
            raise ValueError("Invalid reviewed credit cost item")
        seen.add(item["ticker"])
    return data["items"]


def _divide(numerator, denominator):
    return numerator / denominator if numerator is not None and denominator > 0 else None


def _credit_metrics(item, rows):
    dates = {row["as_of_date"]: row for row in rows}
    current, opening = dates.get("2026-09-30"), dates.get("2025-12-31")
    if item["review"] != "TWO_INDEPENDENT_READINGS" or current is None or opening is None:
        return None
    write_off = item["write_off_vnd"]
    new_npl = (sum(current[k] - opening[k] for k in GROUPS[2:]) + write_off
               if write_off is not None else None)
    provision, prior = item["provision_expense_vnd"], item["provision_expense_prior_vnd"]
    return dict(item, new_npl=new_npl,
                new_npl_ratio=_divide(new_npl, opening["customer_loans_vnd"]),
                provision_burden=_divide(provision, provision + item["pbt_vnd"]),
                provision_burden_prior=_divide(prior, prior + item["pbt_prior_vnd"]),
                casa=_divide(item["demand_deposits_vnd"], item["customer_deposits_vnd"]),
                casa_opening=_divide(item["demand_deposits_opening_vnd"], item["customer_deposits_opening_vnd"]),
                accrued_ratio=_divide(item["accrued_interest_vnd"], current["customer_loans_vnd"]),
                accrued_ratio_opening=_divide(item["accrued_interest_opening_vnd"], opening["customer_loans_vnd"]))


def _ratios(item):
    loans = item["customer_loans_vnd"]
    npl = sum(item[k] for k in GROUPS[2:])
    return dict(item, npl_ratio=npl / loans if loans else None,
                group_2_ratio=item["group_2_vnd"] / loans if loans else None,
                coverage=item["allowance_vnd"] / npl if npl else None)


def summary(items, ticker, session, credit_items=()):
    cutoff = iso_date(session)
    eligible = {}
    for item in items:
        if item["review"] != "TWO_INDEPENDENT_READINGS" or iso_date(item["as_of_date"]) > cutoff:
            continue
        if item["as_of_date"] == "2026-09-30" and session < "2026-11-05":
            continue
        eligible.setdefault(item["ticker"], []).append(item)
    if ticker not in eligible:
        return None
    for rows in eligible.values():
        rows.sort(key=lambda row: row["as_of_date"], reverse=True)
    rows = eligible[ticker]
    current = _ratios(rows[0])
    previous = _ratios(rows[1]) if len(rows) > 1 else None
    ratios = [_ratios(bank[0])["npl_ratio"] for bank in eligible.values()]
    ratios = [ratio for ratio in ratios if ratio is not None]
    ratio = current["npl_ratio"]
    result = dict(current=current, previous=previous,
                rank=1 + sum(other < ratio for other in ratios) if ratio is not None else None,
                count=len(ratios))
    credits = {}
    for item in credit_items:
        metrics = _credit_metrics(item, eligible.get(item["ticker"], []))
        if metrics is not None:
            credits[item["ticker"]] = metrics
    if ticker in credits:
        credit = credits[ticker]
        ratios = [row["new_npl_ratio"] for row in credits.values() if row["new_npl_ratio"] is not None]
        ratio = credit["new_npl_ratio"]
        result["credit_cost"] = dict(credit, rank=1 + sum(other < ratio for other in ratios)
                                     if ratio is not None else None, count=len(ratios))
    return result


def render_block(summary):
    if not summary:
        return ""

    def vn(value, digits):
        return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))

    current, previous = summary["current"], summary["previous"]
    ratio = current["npl_ratio"]
    sentence = "Chưa có tỷ lệ nợ xấu để so sánh"
    if ratio is not None:
        sentence = f"Tỷ lệ nợ xấu là {vn(ratio * 100, 2)}%"
        if previous and previous["npl_ratio"] is not None:
            delta = round(round(ratio * 100, 2) - round(previous["npl_ratio"] * 100, 2), 2)  # as displayed
            direction = "tăng" if delta > 0 else "giảm" if delta < 0 else "không đổi"
            sentence += f", {direction} {vn(abs(delta), 2)} điểm phần trăm so với cuối năm"
    if current["coverage"] is not None and current["coverage"] < 1:
        sentence += ", dự phòng chưa đủ bù nợ xấu"
    parts = ['<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
             'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
             '<h3 style="font-size:1.05rem;margin:0 0 8px">Chất lượng nợ vay</h3>',
             f'<p>{escape(sentence)}.</p>']
    if summary["rank"] is not None:
        parts.append(f'<p>Xếp thứ {escape(str(summary["rank"]))} trên {escape(str(summary["count"]))} '
                     'ngân hàng có số liệu, theo tỷ lệ nợ xấu từ thấp đến cao.</p>')
    rows = [current, previous] if previous else [current]
    parts.append('<table style="width:100%;table-layout:fixed;font-size:.78rem;overflow-wrap:anywhere">'
                 '<thead><tr><th style="width:42%"></th>')
    for row in rows:
        parts.append(f'<th style="text-align:right">{escape(iso_date(row["as_of_date"]).strftime("%d/%m/%Y"))}</th>')
    parts.append('</tr></thead><tbody>')
    for label, key, factor, digits, unit in (
        ("Nợ xấu (nhóm 3-5)", "npl_ratio", 100, 2, "%"),
        ("Nợ cần chú ý (nhóm 2)", "group_2_ratio", 100, 2, "%"),
        ("Dự phòng so với nợ xấu", "coverage", 100, 0, "%"),
        ("Dư nợ cho vay", "customer_loans_vnd", 1e-12, 1, " nghìn tỷ đồng"),
    ):
        parts.append(f'<tr><th style="text-align:left">{escape(label)}</th>')
        for row in rows:
            value = row[key]
            formatted = vn(value * factor, digits) + unit if value is not None else "—"
            parts.append(f'<td style="text-align:right">{escape(formatted)}</td>')
        parts.append('</tr>')
    parts.append('</tbody></table>')
    if "credit_cost" in summary:
        parts.extend(_render_credit_cost(summary["credit_cost"], vn, {row["source_url"] for row in rows}))
    for url, page in dict.fromkeys((row["source_url"], row["page"]) for row in rows):
        if https_url(url):
            parts.append(f'<p><a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                         f'BCTC gốc, trang {escape(str(page))}</a></p>')
    parts.append('<p>Nợ xấu tính từ số in trong thuyết minh; không ảnh hưởng điểm sàng lọc.</p></section>')
    return "".join(parts)


def _render_credit_cost(credit, vn, linked=()):
    parts = []
    write_off, new_npl, ratio = (credit[k] for k in ("write_off_vnd", "new_npl", "new_npl_ratio"))
    if write_off is None:
        parts.append('<p>Báo cáo quý 3 không in số nợ đã xóa trong 9 tháng, nên chưa ước tính được nợ xấu mới phát sinh.</p>')
    elif write_off > 0 and new_npl > 0 and ratio is not None:
        sentence = (f"Trong 9 tháng ngân hàng đã xóa {vn(write_off / 1e12, 1)} nghìn tỷ đồng nợ bằng dự phòng. "
                    f"Nếu tính cả phần này, nợ xấu mới phát sinh ước khoảng {vn(new_npl / 1e12, 1)} nghìn tỷ đồng, "
                    f"bằng {vn(ratio * 100, 2)}% dư nợ đầu năm.")
        parts.append(f'<p>{escape(sentence)}</p>')
    parts.append('<table style="width:100%;table-layout:fixed;font-size:.78rem;overflow-wrap:anywhere">')

    def header(current, prior):
        return ('<tr><th style="width:42%"></th>'
                f'<th style="text-align:right">{escape(current)}</th>'
                f'<th style="text-align:right">{escape(prior)}</th></tr>')

    parts.append('<thead>' + header("9T/2026", "9T/2025") + '</thead><tbody>')
    for label, key, prior in (
        ("Nợ xấu mới phát sinh (ước tính), % dư nợ đầu năm", "new_npl_ratio", None),
        ("Dự phòng so với lợi nhuận trước dự phòng", "provision_burden", "provision_burden_prior"),
        ("Tiền gửi không kỳ hạn, % tổng tiền gửi", "casa", "casa_opening"),
        ("Lãi dự thu so với dư nợ", "accrued_ratio", "accrued_ratio_opening"),
    ):
        if key == "casa":
            parts.append(header("30/09/2026", "31/12/2025"))
        parts.append(f'<tr><th style="text-align:left">{escape(label)}</th>')
        for field in (key, prior):
            value = credit.get(field)
            formatted = "" if field is None else "—"
            if value is not None:
                formatted = vn(value * 100, 2) + "%"
            parts.append(f'<td style="text-align:right">{escape(formatted)}</td>')
        parts.append('</tr>')
    parts.append('</tbody></table>')
    if credit["rank"] is not None:
        parts.append(f'<p>Xếp thứ {escape(str(credit["rank"]))} trên {escape(str(credit["count"]))} '
                     'ngân hàng có số liệu, theo tỷ lệ nợ xấu mới phát sinh từ thấp đến cao.</p>')
    parts.append('<p>Nợ xấu mới phát sinh là ước tính: chưa trừ nợ đã thu hồi hoặc bán.</p>')
    if credit["source_url"] not in linked and https_url(credit["source_url"]):
        parts.append(f'<p><a href="{escape(credit["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer" '
                     f'title="{escape(credit["pages"], quote=True)}">BCTC gốc</a></p>')
    return parts
