"""Private loan quality from reviewed original filings."""
import json
import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_bank_asset_quality_v1.json"
GROUPS = tuple(f"group_{i}_vnd" for i in range(1, 6))
AMOUNTS = (*GROUPS, "customer_loans_vnd", "outside_groups_vnd", "allowance_vnd")
KEYS = {*AMOUNTS, "ticker", "as_of_date", "page", "source_url", "source_sha256", "review"}


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)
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


def _ratios(item):
    loans = item["customer_loans_vnd"]
    npl = sum(item[k] for k in GROUPS[2:])
    return dict(item, npl_ratio=npl / loans if loans else None,
                group_2_ratio=item["group_2_vnd"] / loans if loans else None,
                coverage=item["allowance_vnd"] / npl if npl else None)


def summary(items, ticker, session):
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
    return dict(current=current, previous=previous,
                rank=1 + sum(other < ratio for other in ratios) if ratio is not None else None,
                count=len(ratios))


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
    for url, page in dict.fromkeys((row["source_url"], row["page"]) for row in rows):
        if https_url(url):
            parts.append(f'<p><a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                         f'BCTC gốc, trang {escape(str(page))}</a></p>')
    parts.append('<p>Nợ xấu tính từ số in trong thuyết minh; không ảnh hưởng điểm sàng lọc.</p></section>')
    return "".join(parts)
