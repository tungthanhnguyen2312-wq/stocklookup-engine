"""Private card: recent company announcements that change the business, such as a mine stoppage.

Each sentence is written by a reviewer after reading the signed announcement. Display only: no score,
screen, decision or valuation reads it.
"""
import json
import re
from html import escape
from pathlib import Path

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_company_events_v1.json"
KEYS = {"ticker", "published_date", "text", "page", "source_url", "source_sha256"}
MAX_AGE_DAYS = 90


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_company_events/v1"
            or not _text(data["policy"]) or not isinstance(data["items"], list)):
        raise ValueError("Invalid company events contract")
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or not _text(item["text"])
                # a web page has no page number; a document must name one
                or (item["page"] is None and ".pdf" in str(item["source_url"]).lower())
                or (item["page"] is not None and (type(item["page"]) is not int or item["page"] < 1))
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])
                or (item["ticker"], item["source_sha256"]) in seen):
            raise ValueError("Invalid company events item")
        iso_date(item["published_date"])
        seen.add((item["ticker"], item["source_sha256"]))
    return data["items"]


def visible(items, session):
    """Announcements already public on the session date and at most MAX_AGE_DAYS old, newest first."""
    day = iso_date(session)
    rows = [item for item in items if 0 <= (day - iso_date(item["published_date"])).days <= MAX_AGE_DAYS]
    return sorted(sorted(rows, key=lambda item: item["ticker"]), key=lambda item: item["published_date"], reverse=True)


def load_for_session(root, session):
    """A missing or invalid file shows nothing."""
    try:
        return visible(load(Path(root) / "config" / CONFIG), session)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return []


def _line(item):
    day = iso_date(item["published_date"]).strftime("%d/%m/%Y")
    anchor = f'#page={item["page"]}' if item["page"] else ""
    return (f'{escape(item["text"])} (<a href="{escape(item["source_url"], quote=True)}{anchor}" '
            f'target="_blank" rel="noopener noreferrer">công bố {day}</a>)')


def render_block(rows, ticker):
    mine = [item for item in rows if item["ticker"] == ticker]
    if not mine:
        return ""
    return ('<section data-company-events style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(251,191,36,.6);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Tin quan trọng gần đây</h3>'
            f'<ul>{"".join(f"<li>{_line(item)}</li>" for item in mine)}</ul></section>')


def render_table(rows):
    if not rows:
        return ""
    lines = "".join(
        '<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a></td>'
        f'<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">{_line(item)}</td></tr>' for item in rows)
    return ('<details class="card mb-4" data-company-events-table style="padding:14px 16px">'
            f'<summary><strong>Tin quan trọng gần đây</strong> ({len({item["ticker"] for item in rows})} công ty)</summary>'
            '<p style="margin:10px 0">Đọc từ văn bản của công ty hoặc cơ quan quản lý. Danh sách này chưa đầy đủ.</p>'
            f'<table style="width:100%"><tbody>{lines}</tbody></table></details>')


def script(rows):
    return ("const companyEventsTable = " + json.dumps(render_table(rows), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !companyEventsTable) return;
  const first = explore.querySelector("details.card");
  if (first) first.insertAdjacentHTML("beforebegin", companyEventsTable);
  else explore.insertAdjacentHTML("afterbegin", companyEventsTable);
})();
""")
