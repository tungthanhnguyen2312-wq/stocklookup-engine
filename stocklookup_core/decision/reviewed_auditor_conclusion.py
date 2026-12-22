"""Private card: auditor conclusions that need attention, read on the original report."""
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_auditor_conclusions_v1.json"
LABELS = {
    "DISCLAIMER": "Kiểm toán từ chối đưa ra kết luận",
    "QUALIFIED": "Kiểm toán đưa ra kết luận ngoại trừ",
    "EMPHASIS": "Kiểm toán chấp nhận báo cáo, kèm đoạn nhấn mạnh",
}
KEYS = {"ticker", "report_name", "period_end", "conclusion", "going_concern_doubt", "auditor",
        "signed_date", "available_from", "points", "page", "source_url", "source_sha256", "review"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_auditor_conclusion/v1"
            or not _text(data["policy"]) or not isinstance(data["items"], list)):
        raise ValueError("Invalid auditor conclusion contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != KEYS:
            raise ValueError("Invalid auditor conclusion keys")
        if (not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["conclusion"] not in LABELS
                or type(item["going_concern_doubt"]) is not bool
                or item["review"] not in ("SINGLE_READING", "TWO_READINGS_ON_ORIGINAL")
                or not _text(item["report_name"]) or not _text(item["auditor"])
                or not isinstance(item["points"], list) or not item["points"]
                or not all(_text(point) for point in item["points"])
                or type(item["page"]) is not int or item["page"] <= 0
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
            raise ValueError("Invalid auditor conclusion item")
        key = (item["ticker"], iso_date(item["period_end"]))
        if not key[1] <= iso_date(item["signed_date"]) <= iso_date(item["available_from"]) or key in seen:
            raise ValueError("Invalid dates or duplicate auditor conclusion")
        seen.add(key)
    return data["items"]


def summary(items, ticker, session):
    cutoff = iso_date(session)
    eligible = [item for item in items if item["ticker"] == ticker
                and item["review"] == "TWO_READINGS_ON_ORIGINAL"
                and iso_date(item["available_from"]) <= cutoff]
    return max(eligible, key=lambda item: item["period_end"]) if eligible else None


def render_block(item):
    if not item:
        return ""
    headline = LABELS[item["conclusion"]]
    if item["going_concern_doubt"]:
        headline += ", nêu nghi ngờ đáng kể về khả năng hoạt động liên tục"
    day = ".".join(reversed(item["signed_date"].split("-"))).replace(".", "/")
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(248,113,113,.65);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Ý kiến kiểm toán</h3>'
            f'<p><strong>{escape(headline)}.</strong></p><ul>'
            + "".join(f"<li>{escape(point)}</li>" for point in item["points"])
            + f'</ul><p>{escape(item["report_name"])}, {escape(item["auditor"])} ký ngày {day}. '
            f'<a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'Báo cáo gốc, trang {item["page"]}</a></p></section>')


MARGIN_CONFIG = "hose_margin_ineligible_v1.json"
HNX_MARGIN_CONFIG = "hnx_margin_ineligible_v1.json"
MARGIN_CONFIGS = (MARGIN_CONFIG, HNX_MARGIN_CONFIG)
MARGIN_EXCHANGES = {"hose_margin_ineligible/v2": "HOSE", "hnx_margin_ineligible/v1": "HNX"}
SEVERE_MARGIN_REASONS = ("CONTROL", "RESTRICTED", "SUSPENDED")
MARGIN_REASONS = {
    "WARNING": "cổ phiếu thuộc diện cảnh báo",
    "CONTROL": "cổ phiếu thuộc diện kiểm soát",
    "RESTRICTED": "cổ phiếu thuộc diện hạn chế giao dịch",
    "SUSPENDED": "cổ phiếu thuộc diện đình chỉ giao dịch",
    "AUDIT": "báo cáo 6 tháng 2026 không được kiểm toán chấp nhận toàn phần",
    "LOSS": "lỗ sau thuế trong báo cáo soát xét 6 tháng 2026",
    "LOSS_2025": "lỗ sau thuế trong báo cáo tài chính năm 2025",
    "LATE": "chậm công bố báo cáo soát xét 6 tháng 2026",
    "NEW_LISTING": "niêm yết chưa đủ 6 tháng",
    "TAX": "cơ quan thuế kết luận công ty vi phạm pháp luật thuế",
    "WAITING": "chưa đủ 6 tháng kể từ khi bị đưa vào danh sách",
}


def load_margin_list(path):
    data = _read_json(path)
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "notice", "as_of", "source_url", "source_sha256",
                             "reasons", "status_notes"}
            or data["contract_version"] not in MARGIN_EXCHANGES
            or not _text(data["policy"]) or not _text(data["notice"])
            or not https_url(data["source_url"])
            or not isinstance(data["source_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", data["source_sha256"])
            or not isinstance(data["reasons"], dict)
            or not all(re.fullmatch(r"[A-Z0-9]+", ticker) and reason in MARGIN_REASONS
                       for ticker, reason in data["reasons"].items())
            or not isinstance(data["status_notes"], dict)
            or not all(ticker in data["reasons"] and isinstance(note, dict)
                       and set(note) == {"effective_from", "text", "notice", "source_url"}
                       and _text(note["text"]) and _text(note["notice"]) and https_url(note["source_url"])
                       for ticker, note in data["status_notes"].items())):
        raise ValueError("Invalid margin list")
    iso_date(data["as_of"])
    for note in data["status_notes"].values():
        iso_date(note["effective_from"])
    return data


def render_margin_block(data, ticker, session):
    reason = data["reasons"].get(ticker)
    if reason is None or iso_date(data["as_of"]) > iso_date(session):
        return ""
    day = "/".join(reversed(data["as_of"].split("-")))
    exchange = MARGIN_EXCHANGES[data["contract_version"]]
    source = f'Thông báo {data["notice"]}' if exchange == "HOSE" else data["notice"]
    note = data["status_notes"].get(ticker)
    latest = "Trạng thái có thể đã thay đổi sau ngày này. "
    if note is not None and iso_date(note["effective_from"]) <= iso_date(session):
        latest = (f'<strong>{escape(note["text"])}</strong> '
                  f'(<a href="{escape(note["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                  f'{escape(note["notice"])}</a>). ')
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(251,191,36,.6);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Không được giao dịch ký quỹ</h3>'
            f'<p>Theo danh sách {exchange} công bố ngày {day}. Lý do: {escape(MARGIN_REASONS[reason])}. '
            f'{latest}'
            f'<a href="{escape(data["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{escape(source)}</a></p></section>')
