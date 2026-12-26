"""Private card: codes on the exchange's list of shares that cannot be bought on margin. Display only."""
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "margin_ineligible_v1.json"
KEYS = {"contract_version", "policy", "exchange", "list_label", "published_date", "show_until", "source_url",
        "transfer_notice_url", "items"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != KEYS or data["contract_version"] != "margin_ineligible/v1"
            or not iso_date(data["published_date"]) < iso_date(data["show_until"])
            or not https_url(data["source_url"]) or not https_url(data["transfer_notice_url"])
            or any(not isinstance(data[k], str) or not data[k].strip() for k in ("policy", "exchange", "list_label"))
            or not isinstance(data["items"], dict) or not data["items"]
            or any(not re.fullmatch(r"[A-Z0-9]{3}", t) or not isinstance(r, str) or not r.strip()
                   for t, r in data["items"].items())):
        raise ValueError("Invalid margin list")
    return data


def blocks(data, session):
    if not iso_date(data["published_date"]) <= iso_date(session) <= iso_date(data["show_until"]):
        return {}
    day = f"{iso_date(data['published_date']):%d/%m/%Y}"
    return {ticker: (
        '<section data-margin-ineligible style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
        'border:1px solid rgba(251,191,36,.7);border-radius:12px">'
        '<h3 style="font-size:1.05rem;margin:0 0 8px">Không được mua ký quỹ</h3>'
        f'<p>Lý do Sở nêu: {escape(reason.rstrip("."))}.</p>'
        f'<p><a href="{escape(data["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'Danh sách {escape(data["list_label"])} của {escape(data["exchange"])}, công bố ngày {day}</a>. '
        f'<a href="{escape(data["transfer_notice_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
        'HOSE giữ nguyên danh sách này</a> khi nhận mã từ HNX. Danh sách có thể đã thay đổi sau ngày công bố.</p></section>')
        for ticker, reason in data["items"].items()}
