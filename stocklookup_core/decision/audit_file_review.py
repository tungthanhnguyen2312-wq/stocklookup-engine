"""Private card: the State Securities Commission found a company's audit file unsatisfactory.

Each item was read on the Commission's letter. Display only: no score, screen or valuation reads it.
It is about the auditor's evidence and does not show that the company's figures are wrong.
"""
import re
from datetime import date
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_audit_file_reviews_v1.json"
KEYS = {"ticker", "fiscal_year", "auditor", "letter", "letter_date", "published_date", "page",
        "source_url", "source_sha256"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_audit_file_reviews/v1"
            or not _text(data["policy"]) or not isinstance(data["items"], list)):
        raise ValueError("Invalid audit file review contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or type(item["fiscal_year"]) is not int or not _text(item["auditor"]) or not _text(item["letter"])
                or type(item["page"]) is not int or item["page"] < 1 or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])
                or (item["ticker"], item["fiscal_year"]) in seen
                or not date(item["fiscal_year"], 12, 31) < iso_date(item["letter_date"])
                <= iso_date(item["published_date"])):
            raise ValueError("Invalid audit file review item")
        seen.add((item["ticker"], item["fiscal_year"]))
    return data["items"]


def visible(items, session):
    """{ticker: item} from publication until the next year's audited report is due (30 April)."""
    day = iso_date(session)
    return {item["ticker"]: item for item in sorted(items, key=lambda item: item["fiscal_year"])
            if iso_date(item["published_date"]) <= day <= date(item["fiscal_year"] + 2, 4, 30)}


def text(item):
    return f'Ủy ban Chứng khoán đánh giá hồ sơ kiểm toán năm {item["fiscal_year"]} không đạt yêu cầu'


def render_block(item):
    if not item:
        return ""
    day = iso_date(item["letter_date"]).strftime("%d/%m/%Y")
    return ('<section data-audit-file-review style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
            'padding:14px 16px;border:1px solid rgba(248,113,113,.65);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Chất lượng kiểm toán</h3>'
            f'<p><strong>{escape(text(item))}.</strong></p>'
            f'<p>Lý do: kiểm toán viên ({escape(item["auditor"])}) chưa thu thập đủ bằng chứng cho ý kiến của mình. '
            'Các kiểm toán viên ký báo cáo đã bị đình chỉ tư cách kiểm toán trong lĩnh vực chứng khoán.</p>'
            f'<p>Điều này không có nghĩa số liệu chắc chắn sai. P/E và ROE bốn quý có dùng số năm '
            f'{item["fiscal_year"]} nên cần thận trọng. '
            f'<a href="{escape(item["source_url"], quote=True)}#page={item["page"]}" target="_blank" '
            f'rel="noopener noreferrer">Công văn {escape(item["letter"])} ngày {day}</a></p></section>')
