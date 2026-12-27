"""Private card: shares under suspension, trading restriction, control, warning or delisting notice.

Read on the linked exchange notice. Statuses are as of the notice date and may have changed.
Display only: never feeds a screen, score, valuation or public surface.
"""
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_trading_status_v1.json"
EXCHANGES = {"UPCOM": "UPCoM", "HNX": "HNX", "HOSE": "HOSE"}
ORDER = ("SUSPENDED", "RESTRICTED", "DELISTING_NOTICE", "CONTROLLED", "WARNED")
RANK = {kind: index for index, kind in enumerate(ORDER)}
SEVERE = frozenset({"SUSPENDED", "RESTRICTED", "DELISTING_NOTICE"})
KEYS = {"ticker", "exchange", "notice_number", "notice_date", "source_url", "statuses"}
STATUS_KEYS = {"kind", "decision_number", "decision_date", "reason_vi"}
LEAD = {
    "SUSPENDED": "Cổ phiếu bị đình chỉ giao dịch",
    "RESTRICTED": "Cổ phiếu bị hạn chế giao dịch",
    "DELISTING_NOTICE": "Cổ phiếu có lưu ý khả năng hủy niêm yết bắt buộc",
    "CONTROLLED": "Cổ phiếu thuộc diện kiểm soát",
    "WARNED": "Cổ phiếu thuộc diện cảnh báo",
}
LABELS = {
    "SUSPENDED": "Đình chỉ giao dịch",
    "RESTRICTED": "Hạn chế giao dịch",
    "DELISTING_NOTICE": "Lưu ý khả năng hủy niêm yết bắt buộc",
    "CONTROLLED": "Diện kiểm soát",
    "WARNED": "Diện cảnh báo",
}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_trading_status/v1"
            or not _text(data["policy"])
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid trading status contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) - {"lifted_date"} != KEYS
                or not isinstance(item["ticker"], str)
                or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"]) or item["ticker"] in seen
                or item["exchange"] not in EXCHANGES
                or not _text(item["notice_number"])
                or not https_url(item["source_url"])
                or not isinstance(item["statuses"], list) or not item["statuses"]):
            raise ValueError("Invalid trading status item")
        notice_day = iso_date(item["notice_date"])
        lifted = item.get("lifted_date")
        if lifted is not None and iso_date(lifted) < notice_day:
            raise ValueError("Invalid lifted date")
        seen_kinds = set()
        for status in item["statuses"]:
            if (not isinstance(status, dict) or set(status) != STATUS_KEYS
                    or status["kind"] not in RANK or status["kind"] in seen_kinds
                    or not _text(status["decision_number"])
                    or (status["reason_vi"] is not None and not _text(status["reason_vi"]))
                    or iso_date(status["decision_date"]) > notice_day):
                raise ValueError("Invalid trading status entry")
            seen_kinds.add(status["kind"])
        seen.add(item["ticker"])
    return data["items"]


def ordered_statuses(item):
    return sorted(item["statuses"], key=lambda status: RANK[status["kind"]])


def is_severe(item):
    return ordered_statuses(item)[0]["kind"] in SEVERE


def visible(items, session):
    day = iso_date(session)
    return {
        item["ticker"]: item
        for item in items
        if iso_date(item["notice_date"]) <= day
        and (item.get("lifted_date") is None or day < iso_date(item["lifted_date"]))
    }


def text(item):
    statuses = ordered_statuses(item)
    lead = LEAD[statuses[0]["kind"]]
    others = [LABELS[status["kind"]].lower() for status in statuses[1:]]
    extra = f"; kèm {', '.join(others)}" if others else ""
    day = f"{iso_date(item['notice_date']):%d/%m/%Y}"
    return f"{lead} trên {EXCHANGES[item['exchange']]}{extra}. Theo thông báo ngày {day}"


def render_block(item, *, suspended_transfer=False):
    if not item:
        return ""
    statuses = ordered_statuses(item)
    exchange = EXCHANGES[item["exchange"]]
    lead = f'{LEAD[statuses[0]["kind"]]} trên {exchange}.'
    if suspended_transfer:
        lead = ("Cổ phiếu đang bị đình chỉ giao dịch theo thông báo của HNX, "
                "nên chưa có phiên giao dịch đầu tiên trên HOSE.")
    day = f"{iso_date(item['notice_date']):%d/%m/%Y}"
    border = "rgba(248,113,113,.7)" if is_severe(item) else "rgba(251,191,36,.7)"
    rows = []
    for status in statuses:
        decision_day = f"{iso_date(status['decision_date']):%d/%m/%Y}"
        reason = status["reason_vi"].strip().rstrip(".") if status["reason_vi"] is not None else "thông báo không nêu lý do"
        rows.append(
            f'<li><strong>{escape(LABELS[status["kind"]])}</strong> '
            f'(số {escape(status["decision_number"])} ngày {decision_day}): {escape(reason)}.</li>'
        )
    return (f'<section data-trading-status style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
            f'padding:14px 16px;border:1px solid {border};border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Tình trạng giao dịch trên sàn</h3>'
            f'<p><strong>{escape(lead)}</strong> '
            f'Theo thông báo ngày {day}:</p>'
            f'<ul>{"".join(rows)}</ul>'
            f'<p><a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'Thông báo của {escape(exchange)} số {escape(item["notice_number"])} ngày {day}</a>. '
            'Tình trạng có thể đã thay đổi sau ngày thông báo.</p></section>')
