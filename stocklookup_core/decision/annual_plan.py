"""Private card: nine-month profit against the profit plan the shareholders approved for the year.

Display only. A plan is the company's own target, not a forecast, and never feeds a screen or score.
"""
import json
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_company_debt import _amount, _vn
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_annual_plan_v1.json"
SCOPES = {"CONSOLIDATED": "hợp nhất", "PARENT": "công ty mẹ", "COMPANY": "toàn công ty"}
PROFITS = {"PBT": "trước thuế", "PAT": "sau thuế", "PARENT_PAT": "sau thuế của cổ đông công ty mẹ"}
KEYS = {"ticker", "scope", "profit", "plan_low_vnd", "plan_high_vnd", "actual_9m_vnd", "resolution",
        "resolution_date", "adjusted", "plan_url", "plan_sha256", "actual_published_date",
        "actual_url", "actual_sha256"}


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "year", "show_until", "items"}
            or data["contract_version"] != "reviewed_annual_plan/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or type(data["year"]) is not int or not isinstance(data["items"], list)):
        raise ValueError("Invalid annual plan contract")
    iso_date(data["show_until"])
    seen = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != KEYS
                or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
                or item["ticker"] in seen or item["scope"] not in SCOPES or item["profit"] not in PROFITS
                or any(type(item[k]) is not int or item[k] <= 0 for k in ("plan_low_vnd", "plan_high_vnd"))
                or item["plan_low_vnd"] > item["plan_high_vnd"]
                or type(item["actual_9m_vnd"]) is not int or type(item["adjusted"]) is not bool
                or not isinstance(item["resolution"], str) or not item["resolution"].strip()
                or not https_url(item["plan_url"]) or not https_url(item["actual_url"])
                or any(not isinstance(item[k], str) or not re.fullmatch(r"[0-9a-f]{64}", item[k])
                       for k in ("plan_sha256", "actual_sha256"))):
            raise ValueError("Invalid annual plan item")
        if iso_date(item["resolution_date"]).year != data["year"]:
            raise ValueError("Annual plan from another year")
        iso_date(item["actual_published_date"])
        seen.add(item["ticker"])
    return data


def progress(data, session):
    """[(share of the plan, item)], lowest first; the share uses the lower target when there are two."""
    cutoff = iso_date(session)
    if cutoff > iso_date(data["show_until"]):
        return []
    rows = [(item["actual_9m_vnd"] / item["plan_low_vnd"], item) for item in data["items"]
            if iso_date(item["actual_published_date"]) <= cutoff and iso_date(item["resolution_date"]) <= cutoff]
    return sorted(rows, key=lambda row: (row[0], row[1]["ticker"]))


def _share(value):
    return f"{_vn(value * 100, 0)}%"


def _reach(share, item):
    if item["actual_9m_vnd"] < 0:
        return "lỗ"
    if item["plan_high_vnd"] != item["plan_low_vnd"]:
        return f'{_share(item["actual_9m_vnd"] / item["plan_high_vnd"])} đến {_share(share)}'
    return _share(share)


def _plan(item):
    if item["plan_high_vnd"] != item["plan_low_vnd"]:
        return f'{_amount(item["plan_low_vnd"])} đến {_amount(item["plan_high_vnd"])}'
    return _amount(item["plan_low_vnd"])


def _link(url, label):
    return f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{label}</a>'


def render_table(rows, year):
    if not rows:
        return ""
    body = "".join(
        '<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a></td>'
        f'<td style="vertical-align:top;padding:6px 8px 6px 0;text-align:right"><strong>{_reach(share, item)}</strong></td>'
        '<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">'
        f'{_amount(item["actual_9m_vnd"])} so với {_plan(item)} {PROFITS[item["profit"]]}'
        f'{" (đã điều chỉnh)" if item["adjusted"] else ""}</td></tr>'
        for share, item in rows)
    done = sum(1 for _, item in rows if item["actual_9m_vnd"] >= item["plan_high_vnd"])
    half = sum(1 for share, _ in rows if share < 0.5)
    return ('<details class="card mb-4" data-annual-plan style="padding:14px 16px">'
            f'<summary><strong>Lợi nhuận 9 tháng so với kế hoạch năm {year}</strong>'
            f' ({len(rows)} công ty: {done} đã vượt kế hoạch, {half} chưa được một nửa)</summary>'
            '<p style="margin:10px 0">Kế hoạch do đại hội cổ đông thông qua hoặc hội đồng quản trị điều chỉnh sau đó, '
            'có thể chưa gồm lần điều chỉnh mới nhất. Đây là mục tiêu của công ty, không phải '
            'dự báo: nhiều công ty đặt kế hoạch thấp, còn doanh nghiệp bất động sản thường ghi nhận lợi nhuận dồn vào quý 4.</p>'
            '<table style="width:100%"><thead><tr><th style="text-align:left">Mã</th>'
            '<th style="text-align:right;padding-right:8px">Đạt</th><th style="text-align:left">Lợi nhuận</th></tr></thead>'
            f'<tbody>{body}</tbody></table></details>')


def render_block(rows, ticker, year):
    row = next((row for row in rows if row[1]["ticker"] == ticker), None)
    if row is None:
        return ""
    share, item = row
    profit = f'lợi nhuận {PROFITS[item["profit"]]} {SCOPES[item["scope"]]}'
    if item["actual_9m_vnd"] < 0:
        text = f'9 tháng {profit} âm {_amount(-item["actual_9m_vnd"])}, trong khi kế hoạch cả năm là {_plan(item)}.'
    else:
        text = (f'9 tháng {profit} đạt {_amount(item["actual_9m_vnd"])}, bằng {_reach(share, item)} '
                f'kế hoạch cả năm ({_plan(item)}).')
    adjusted = " Kế hoạch này đã được điều chỉnh trong năm." if item["adjusted"] else ""
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            f'<h3 style="font-size:1.05rem;margin:0 0 8px">Kế hoạch năm {year}</h3>'
            f'<p>{escape(text + adjusted)}</p>'
            '<p>Kế hoạch là mục tiêu của công ty, không phải dự báo.</p>'
            f'<p>{_link(item["plan_url"], "Nghị quyết về kế hoạch năm")} · '
            f'{_link(item["actual_url"], "Kết quả 9 tháng")}</p></section>')


def script(rows, year):
    return ("const annualPlanTable = " + json.dumps(render_table(rows, year), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !annualPlanTable) return;
  const rights = explore.querySelector("[data-upcoming-rights]");
  if (rights) rights.insertAdjacentHTML("afterend", annualPlanTable);
  else explore.insertAdjacentHTML("afterbegin", annualPlanTable);
})();
""")
