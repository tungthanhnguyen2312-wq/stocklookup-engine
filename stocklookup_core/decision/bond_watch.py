"""Private card: corporate bonds paid late, and corporate bonds that mature soon.

Display only. A late payment holds on the date printed in the issuer's notice and may have been settled since.
"""
import json
import re
from html import escape

from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_company_debt import _amount, _vn
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

CONFIG = "reviewed_bond_watch_v1.json"
COMMON = {"ticker", "issuer", "bond_code", "source_url", "source_sha256"}
LATE = COMMON | {"principal_unpaid_vnd", "interest_unpaid_vnd", "as_of"}
DUE = COMMON | {"outstanding", "currency", "issue_date", "maturity_date"}


def _common(item, keys, seen):
    if (not isinstance(item, dict) or set(item) != keys
            or not isinstance(item["ticker"], str) or not re.fullmatch(r"[A-Z0-9]{3}", item["ticker"])
            or not isinstance(item["issuer"], str)
            or not isinstance(item["bond_code"], str) or not re.fullmatch(r"[A-Z0-9.]{6,20}", item["bond_code"])
            or item["bond_code"] in seen or not https_url(item["source_url"])
            or not isinstance(item["source_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
        raise ValueError("Invalid bond item")
    seen.add(item["bond_code"])


def load(path):
    data = _read_json(path)
    if (not isinstance(data, dict)
            or set(data) != {"contract_version", "policy", "checked_date", "maturity_until", "late", "due"}
            or data["contract_version"] != "reviewed_bond_watch/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["late"], list) or not isinstance(data["due"], list)):
        raise ValueError("Invalid bond watch contract")
    iso_date(data["checked_date"])
    until = iso_date(data["maturity_until"])
    seen = set()
    for item in data["late"]:
        _common(item, LATE, seen)
        amounts = [item["principal_unpaid_vnd"], item["interest_unpaid_vnd"]]
        if all(x is None for x in amounts) or any(x is not None and (type(x) is not int or x <= 0) for x in amounts):
            raise ValueError("Invalid late payment")
        iso_date(item["as_of"])
    seen = set()
    for item in data["due"]:
        _common(item, DUE, seen)
        if (type(item["outstanding"]) is not int or item["outstanding"] <= 0 or item["currency"] not in ("VND", "USD")
                or not iso_date(item["issue_date"]) < iso_date(item["maturity_date"]) <= until):
            raise ValueError("Invalid maturity")
    return data


def select(data, session):
    """(late rows newest notice first, rows maturing on or after the session)."""
    cutoff = iso_date(session)
    late = [x for x in data["late"] if iso_date(x["as_of"]) <= cutoff]
    due = [x for x in data["due"] if iso_date(x["issue_date"]) <= cutoff <= iso_date(x["maturity_date"])]
    late.sort(key=lambda x: (x["as_of"], x["ticker"], x["bond_code"]), reverse=True)
    due.sort(key=lambda x: (x["maturity_date"], x["ticker"], x["bond_code"]))
    return late, due


def _day(text):
    return iso_date(text).strftime("%d/%m/%Y")


def _money(item):
    if item["currency"] == "USD":
        return f'{_vn(item["outstanding"] / 10**6, 0)} triệu USD'
    return _amount(item["outstanding"])


def _unpaid(item):
    parts = [f"{_amount(item[key])} tiền {name}" for key, name in
             (("principal_unpaid_vnd", "gốc"), ("interest_unpaid_vnd", "lãi")) if item[key] is not None]
    return " và ".join(parts)


def _link(item, label):
    return (f'<a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{escape(label)}</a>')


def _issuer(item):
    return f' (công ty con {escape(item["issuer"])})' if item["issuer"] else ""


def _ticker(item):
    return f'<a href="investment-workspace.html?ticker={item["ticker"]}&amp;view=dossier">{item["ticker"]}</a>'


def _table(rows):
    return ('<table style="width:100%"><tbody>' + "".join(
        f'<tr><td style="vertical-align:top;padding:6px 8px 6px 0;white-space:nowrap">{ticker}</td>'
        f'<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">{text}</td></tr>'
        for ticker, text in rows) + "</tbody></table>")


def render_table(late, due, checked):
    if not late and not due:
        return ""
    late_names, due_names = len({x["ticker"] for x in late}), len({x["ticker"] for x in due})
    late_rows = [(_ticker(x), f'<strong>Chưa trả {_unpaid(x)}</strong>, tính đến {_day(x["as_of"])}{_issuer(x)} · '
                  + _link(x, x["bond_code"])) for x in late]
    due_rows = [(_ticker(x), f'<strong>{_day(x["maturity_date"])}</strong>: {_money(x)}{_issuer(x)} · '
                 + _link(x, x["bond_code"])) for x in due]
    return ('<details class="card mb-4" data-bond-watch style="padding:14px 16px">'
            '<summary><strong>Trái phiếu chậm trả và sắp đến hạn</strong>'
            f' ({late_names} công ty có khoản chậm trả, {due_names} công ty có lô đến hạn trước 1/7/2027)'
            '</summary>'
            + ('<h3 style="font-size:1rem;margin:12px 0 4px">Chậm trả</h3>'
               '<p style="margin:0 0 6px">Số theo thông báo của công ty tại ngày ghi bên cạnh, có thể đã trả thêm sau đó. '
               'Danh sách chưa đầy đủ.</p>' + _table(late_rows) if late else "")
            + ('<h3 style="font-size:1rem;margin:16px 0 4px">Sắp đến hạn</h3>'
               f'<p style="margin:0 0 6px">Dư nợ gốc theo danh mục trái phiếu của HNX (xem ngày {_day(checked)}) hoặc số đăng ký tại VSDC. '
               'Chưa gồm ngân hàng và công ty chứng khoán.</p>' + _table(due_rows) if due else "")
            + "</details>")


def render_block(late, due, ticker):
    late, due = ([x for x in rows if x["ticker"] == ticker] for rows in (late, due))
    if not late and not due:
        return ""
    items = [f'<li>Chưa trả {_unpaid(x)} của lô {_link(x, x["bond_code"])}{_issuer(x)}, tính đến {_day(x["as_of"])}.</li>'
             for x in late]
    items += [f'<li>Lô {_link(x, x["bond_code"])}{_issuer(x)} đến hạn {_day(x["maturity_date"])}, còn {_money(x)}.</li>'
              for x in due]
    note = "<p>Khoản chậm trả có thể đã được trả thêm sau ngày ghi trong thông báo.</p>" if late else ""
    return ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            f'border:1px solid {"rgba(234,179,8,.6)" if late else "rgba(148,163,184,.45)"};border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Trái phiếu</h3>'
            f'<ul>{"".join(items)}</ul>{note}</section>')


def script(late, due, checked):
    return ("const bondWatchTable = " + json.dumps(render_table(late, due, checked), ensure_ascii=False) + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !bondWatchTable) return;
  const before = explore.querySelector("[data-annual-plan]") || explore.querySelector("[data-upcoming-rights]");
  if (before) before.insertAdjacentHTML("afterend", bondWatchTable);
  else explore.insertAdjacentHTML("afterbegin", bondWatchTable);
})();
""")
