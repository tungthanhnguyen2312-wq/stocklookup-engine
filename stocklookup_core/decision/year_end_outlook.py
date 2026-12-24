"""Private card: the company's own estimate for the full year, late plan changes, and its plan for next year.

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
BASES = {"PBT": "trước thuế", "PAT": "sau thuế"}
SOURCES = {"ISSUER": "Trang của công ty", "RESOLUTION": "Nghị quyết", "PRESS": "Báo chí dẫn lời công ty"}
NEXT_NOTE = ("Kế hoạch này chưa được đại hội cổ đông thông qua. Nhiều công ty đặt kế hoạch thấp hơn mức họ thực sự kỳ vọng, "
             "nên kế hoạch giảm không có nghĩa lợi nhuận chắc chắn giảm.")
KEYS = {"ticker", "kind", "scope", "pbt_vnd", "other_pbt_vnd", "other_url", "statement_date", "source",
        "source_url", "source_sha256"}


def load(path):
    """other_pbt_vnd is the published nine-month profit for an ESTIMATE, the former plan for a REVISION and this
    year's plan printed in the same document for a NEXT_PLAN. The optional basis "PAT" marks both amounts as
    profit after tax, for documents that print nothing else."""
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "year", "show_until", "items"}
            or data["contract_version"] != "reviewed_year_end_outlook/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or type(data["year"]) is not int or not isinstance(data["items"], list)):
        raise ValueError("Invalid year-end outlook contract")
    iso_date(data["show_until"])
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) - {"basis"} != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["kind"] not in ("ESTIMATE", "REVISION", "NEXT_PLAN") or item["scope"] not in SCOPES
                or (item["ticker"], item["kind"]) in seen or item["source"] not in SOURCES
                or type(item["pbt_vnd"]) is not int or item["pbt_vnd"] == 0
                or item.get("basis", "PBT") not in BASES
                or (item["other_pbt_vnd"] is not None and type(item["other_pbt_vnd"]) is not int)
                or (item["other_pbt_vnd"] is None and item["other_url"] is not None)
                or (item["other_url"] is not None and not https_url(item["other_url"]))
                or (item["kind"] == "ESTIMATE" and item["other_pbt_vnd"] is not None and item["other_url"] is None)
                or (item["kind"] == "NEXT_PLAN" and item["other_url"] is not None)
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


def _signed(value, other):
    """Say lãi or lỗ as soon as either side of a plan change is a loss."""
    if value >= 0 and (other is None or other >= 0):
        return _amount(value)
    return f"{'lỗ' if value < 0 else 'lãi'} {_amount(abs(value))}"


def _profit(item):
    return f'lợi nhuận {BASES[item.get("basis", "PBT")]}{SCOPES[item["scope"]]}'


def _day(item):
    return iso_date(item["statement_date"]).strftime("%d/%m/%Y")


def _estimate(rows, plan):
    """This year's own estimate on the same scope and tax basis, the like-for-like base for next year's plan."""
    return next((item["pbt_vnd"] for item in rows if item["kind"] == "ESTIMATE" and item["ticker"] == plan["ticker"]
                 and item["scope"] == plan["scope"] and item.get("basis") == plan.get("basis")), None)


def _against(value, base, name):
    if base is None or base <= 0 or value < 0:
        return ""
    if value >= 2 * base:
        return f" gấp {_vn(value / base, 1)} lần {name} ({_amount(base)})"
    share = round(abs(value / base - 1) * 100)
    return (f" bằng {name} ({_amount(base)})" if share == 0 else
            f" {'cao' if value > base else 'thấp'} hơn {share}% so với {name} ({_amount(base)})")


def _next_text(item, year, estimate):
    parts = [part for part in (_against(item["pbt_vnd"], estimate, f"số công ty ước cho năm {year}"),
                               _against(item["pbt_vnd"], item["other_pbt_vnd"], f"kế hoạch năm {year}")) if part]
    if estimate is not None and estimate < 0:
        parts.insert(0, f" trong khi công ty ước năm {year} lỗ {_amount(-estimate)}")
    return (f"Kế hoạch {_profit(item)} năm {year + 1} là {_signed(item['pbt_vnd'], None)} "
            f"(công bố {_day(item)})" + ("," + " và".join(parts) if parts else "") + ".")


def _text(item, year, estimate=None):
    if item["kind"] == "NEXT_PLAN":
        return _next_text(item, year, estimate)
    value, other, profit = item["pbt_vnd"], item["other_pbt_vnd"], _profit(item)
    if item["kind"] == "REVISION":
        if other is None:
            return f"Ngày {_day(item)}, kế hoạch {profit} năm {year} được điều chỉnh thành {_signed(value, None)}."
        verb, to = ("hạ", "xuống") if value < other else ("nâng", "lên")
        change = ("" if other <= 0 or value < 0 else f" (gấp {_vn(value / other, 1)} lần)" if value >= 2 * other
                  else f" ({_vn(abs(value / other - 1) * 100, 0)}%)")
        return (f"Ngày {_day(item)}, kế hoạch {profit} năm {year} được {verb} "
                f"từ {_signed(other, value)} {to} {_signed(value, other)}{change}.")
    text = f"Công ty ước {profit} cả năm {year} khoảng {_signed(value, None)} (công bố {_day(item)})."
    if other is None:
        return text
    if item["scope"] == "UNSTATED":
        return text + (f" Báo cáo 9 tháng ghi {_signed(other, None)}. Công ty không nói số ước là hợp nhất hay riêng, "
                       "nên không trừ ra quý 4.")
    if value < 0 or other < 0:
        return text + f" 9 tháng {_signed(other, value)}."
    rest = value - other
    return text + (f" 9 tháng đã đạt {_amount(other)}, tức quý 4 còn khoảng {_amount(rest)}." if rest > 0 else
                   f" 9 tháng đã đạt {_amount(other)}, bằng hoặc cao hơn số ước này.")


def _heading(mine, year):
    kinds = {item["kind"] for item in mine}
    return (f"Kế hoạch năm {year + 1} của công ty" if kinds == {"NEXT_PLAN"} else
            f"Kết quả cả năm {year}" + (f" và kế hoạch {year + 1}" if "NEXT_PLAN" in kinds else "") + " theo công ty")


def render_block(rows, ticker, year):
    mine = [item for item in rows if item["ticker"] == ticker]
    if not mine:
        return ""
    body = ""
    for item in mine:
        links = _link(item["source_url"], SOURCES[item["source"]])
        if item["kind"] == "ESTIMATE" and item["other_url"]:
            links += " · " + _link(item["other_url"], "Báo cáo 9 tháng")
        body += f"<p>{escape(_text(item, year, _estimate(rows, item)))}</p><p>{links}</p>"
    kinds = {item["kind"] for item in mine}
    note = ("<p>Số ước do công ty tự đưa ra, chưa kiểm toán và có thể thận trọng.</p>" if "ESTIMATE" in kinds else "")
    if "NEXT_PLAN" in kinds:
        note += f"<p>{NEXT_NOTE}</p>"
    return ('<section data-year-end-outlook style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            f'<h3 style="font-size:1.05rem;margin:0 0 8px">{_heading(mine, year)}</h3>{body}{note}</section>')


def _lines(rows, shown, year):
    return "".join(
        '<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a></td>'
        '<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">'
        f'{escape(_text(item, year, _estimate(rows, item)))}</td></tr>' for item in shown)


def render_table(rows, year):
    now = [item for item in rows if item["kind"] != "NEXT_PLAN"]
    ahead = [item for item in rows if item["kind"] == "NEXT_PLAN"]
    html = ""
    if now:
        estimates = sum(item["kind"] == "ESTIMATE" for item in now)
        html = ('<details class="card mb-4" data-year-end-table style="padding:14px 16px">'
                f'<summary><strong>Công ty ước kết quả cả năm {year}</strong>'
                f' ({estimates} công ty đã nói số ước, {len(now) - estimates} công ty đổi kế hoạch cuối năm)</summary>'
                '<p style="margin:10px 0">Số do công ty tự đưa ra, chưa kiểm toán. Danh sách này chưa đầy đủ: '
                'công ty không có tên ở đây có thể vẫn đã công bố.</p>'
                f'<table style="width:100%"><tbody>{_lines(rows, now, year)}</tbody></table></details>')
    if ahead:
        lower = sum(base is not None and item["pbt_vnd"] < base
                    for item, base in ((item, _estimate(rows, item)) for item in ahead))
        html += ('<details class="card mb-4" data-next-plan-table style="padding:14px 16px">'
                 f'<summary><strong>Kế hoạch lợi nhuận năm {year + 1}</strong> ({len(ahead)} công ty đã nói'
                 + (f", {lower} đặt thấp hơn số ước năm {year}" if lower else "") + ')</summary>'
                 f'<p style="margin:10px 0">{NEXT_NOTE} Danh sách này chưa đầy đủ.</p>'
                 f'<table style="width:100%"><tbody>{_lines(rows, ahead, year)}</tbody></table></details>')
    return html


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
