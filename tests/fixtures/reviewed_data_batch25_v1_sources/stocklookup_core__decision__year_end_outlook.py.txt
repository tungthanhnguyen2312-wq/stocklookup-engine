"""Private card: the company's own estimate for the full year, and profit plans changed late in the year.

Display only. An estimate is unaudited and said by the company itself; it never feeds a screen or score.
"""
import json
import re
from html import escape

from stocklookup_core.decision.annual_plan import _link
from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_company_debt import _amount, _vn
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_year_end_outlook_v1.json"
SCOPES = {"CONSOLIDATED": " hợp nhất", "COMPANY": "", "UNSTATED": ""}
SOURCES = {"ISSUER": "Trang của công ty", "RESOLUTION": "Nghị quyết", "PRESS": "Báo chí dẫn lời công ty"}
KEYS = {"ticker", "kind", "scope", "pbt_vnd", "other_pbt_vnd", "other_url", "statement_date", "source",
        "source_url", "source_sha256"}


def load(path):
    """other_pbt_vnd is the published nine-month profit for an ESTIMATE and the former plan for a REVISION."""
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "year", "show_until", "items"}
            or data["contract_version"] != "reviewed_year_end_outlook/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or type(data["year"]) is not int or not isinstance(data["items"], list)):
        raise ValueError("Invalid year-end outlook contract")
    iso_date(data["show_until"])
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["kind"] not in ("ESTIMATE", "REVISION") or item["scope"] not in SCOPES
                or (item["ticker"], item["kind"]) in seen or item["source"] not in SOURCES
                or type(item["pbt_vnd"]) is not int or item["pbt_vnd"] <= 0
                or (item["other_pbt_vnd"] is not None and type(item["other_pbt_vnd"]) is not int)
                or (item["other_pbt_vnd"] is None and item["other_url"] is not None)
                or (item["other_url"] is not None and not https_url(item["other_url"]))
                or (item["kind"] == "ESTIMATE" and item["other_pbt_vnd"] is not None and item["other_url"] is None)
                or not https_url(item["source_url"])
                or (item["source_sha256"] is not None and (not isinstance(item["source_sha256"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])))
                or (item["source"] == "RESOLUTION" and item["source_sha256"] is None)
                or iso_date(item["statement_date"]).year != data["year"]):
            raise ValueError("Invalid year-end outlook item")
        seen.add((item["ticker"], item["kind"]))
    return data


def visible(data, session):
    cutoff = iso_date(session)
    if cutoff > iso_date(data["show_until"]):
        return []
    return sorted((item for item in data["items"] if iso_date(item["statement_date"]) <= cutoff),
                  key=lambda item: (item["kind"], item["ticker"]))


def _day(item):
    return iso_date(item["statement_date"]).strftime("%d/%m/%Y")


def _text(item, year):
    value, other, scope = item["pbt_vnd"], item["other_pbt_vnd"], SCOPES[item["scope"]]
    if item["kind"] == "REVISION":
        if other is None:
            return f"Ngày {_day(item)}, kế hoạch lợi nhuận trước thuế{scope} năm {year} được điều chỉnh thành {_amount(value)}."
        verb, to = ("hạ", "xuống") if value < other else ("nâng", "lên")
        change = ("" if other <= 0 else f" (gấp {_vn(value / other, 1)} lần)" if value >= 2 * other
                  else f" ({_vn(abs(value / other - 1) * 100, 0)}%)")
        return (f"Ngày {_day(item)}, kế hoạch lợi nhuận trước thuế{scope} năm {year} được {verb} "
                f"từ {_amount(other)} {to} {_amount(value)}{change}.")
    text = f"Công ty ước lợi nhuận trước thuế{scope} cả năm {year} khoảng {_amount(value)} (công bố {_day(item)})."
    if other is None:
        return text
    if item["scope"] == "UNSTATED":
        return text + (f" Báo cáo 9 tháng ghi {_amount(other)}. Công ty không nói số ước là hợp nhất hay riêng, "
                       "nên không trừ ra quý 4.")
    rest = value - other
    return text + (f" 9 tháng đã đạt {_amount(other)}, tức quý 4 còn khoảng {_amount(rest)}." if rest > 0 else
                   f" 9 tháng đã đạt {_amount(other)}, bằng hoặc cao hơn số ước này.")


def render_block(rows, ticker, year):
    mine = [item for item in rows if item["ticker"] == ticker]
    if not mine:
        return ""
    body = ""
    for item in mine:
        links = _link(item["source_url"], SOURCES[item["source"]])
        if item["kind"] == "ESTIMATE" and item["other_url"]:
            links += " · " + _link(item["other_url"], "Báo cáo 9 tháng")
        body += f"<p>{escape(_text(item, year))}</p><p>{links}</p>"
    note = ("<p>Số ước do công ty tự đưa ra, chưa kiểm toán và có thể thận trọng.</p>"
            if any(item["kind"] == "ESTIMATE" for item in mine) else "")
    return ('<section data-year-end-outlook style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            f'<h3 style="font-size:1.05rem;margin:0 0 8px">Kết quả cả năm {year} theo công ty</h3>{body}{note}</section>')


def render_table(rows, year):
    if not rows:
        return ""
    body = "".join(
        '<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a></td>'
        f'<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">{escape(_text(item, year))}</td></tr>'
        for item in rows)
    estimates = sum(item["kind"] == "ESTIMATE" for item in rows)
    return ('<details class="card mb-4" data-year-end-table style="padding:14px 16px">'
            f'<summary><strong>Công ty ước kết quả cả năm {year}</strong>'
            f' ({estimates} công ty đã nói số ước, {len(rows) - estimates} công ty đổi kế hoạch cuối năm)</summary>'
            '<p style="margin:10px 0">Số do công ty tự đưa ra, chưa kiểm toán. Danh sách này chưa đầy đủ: '
            'công ty không có tên ở đây có thể vẫn đã công bố.</p>'
            f'<table style="width:100%"><tbody>{body}</tbody></table></details>')


def script(rows, year):
    return ("const yearEndTable = " + json.dumps(render_table(rows, year), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !yearEndTable) return;
  const plan = explore.querySelector("[data-annual-plan]");
  if (plan) plan.insertAdjacentHTML("afterend", yearEndTable);
  else explore.insertAdjacentHTML("afterbegin", yearEndTable);
})();
""")
