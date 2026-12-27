"""Private Explore list: low P/E companies whose original filings show none of the usual warning signs.

A filter over values already reviewed and shown on each company page. It computes no score, and it
never feeds a screen, decision or valuation. Banks, brokers and insurers are left out because
operating cash flow and debt do not mean the same thing there.
"""
import json
from html import escape
from urllib.parse import quote

from stocklookup_core.decision import reviewed_company_debt as debt
from stocklookup_core.decision import reviewed_statement_findings as findings_card
from stocklookup_core.decision import reviewed_ttm_profit as profit
from stocklookup_core.decision.reviewed_one_off_earnings import iso_date

MAX_PE = 10
MIN_ROE = 0.10
MIN_CASH_TO_PROFIT = 0.5
MAX_NET_DEBT_TO_EQUITY = 0.5
ONE_OFF_SHARE = 0.25
Q4_HEAVY = "EARNINGS_QUALITY:LAST_YEAR_Q4_OVER_HALF"
OLD_PRICE = "PRICE_LAST_TRADE_NOT_SESSION"


def _value(row, key):
    value = ((row.get("metrics") or {}).get(key) or {}).get("value")
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _one_off(row):
    return any(group["pbt_period_vnd"] <= 0 or group["gains_total_vnd"] >= ONE_OFF_SHARE * group["pbt_period_vnd"]
               for group in (row.get("earnings_quality") or {}).get("reviewed_one_off_items") or ())


def select(profit_data, debt_items, valuation_rows, warnings, session):
    """Rows that pass every test, lowest P/E first. A missing input fails the test."""
    day = iso_date(session)
    if day > iso_date(profit_data["show_until"]):
        return []
    profits = {item["ticker"]: item for item in profit_data["items"] if iso_date(item["published_date"]) <= day}
    found = []
    for row in valuation_rows or ():
        ticker, cell = row["ticker"], (row.get("metrics") or {}).get("pe_ttm") or {}
        item, owed = profits.get(ticker), debt.summary(debt_items, ticker, session)
        pe, roe = _value(row, "pe_ttm"), _value(row, "roe_ttm")
        if (row.get("entity_class") != "corporate" or item is None or not owed or pe is None or roe is None
                or not 0 < pe <= MAX_PE or roe < MIN_ROE or item["parent_equity_vnd"] <= 0
                or row.get("review_hold") or row.get("price_basis_review") or row.get("row_warnings")
                or cell.get("warnings") or Q4_HEAVY in (cell.get("screen_ineligible_reasons") or ())
                or (row.get("profit_mix_hint") or {}).get("flags")
                or row.get("price_source")  # a reference price is not a trade
                or _one_off(row) or ticker in warnings):
            continue
        now, before = item["parent_pat_ytd_vnd"], item["parent_pat_prior_ytd_vnd"]
        cash, pbt = owed["operating_cash_flow_9m_vnd"], owed["pbt_9m_vnd"]
        held = [owed[key] for key in ("short_term_debt_vnd", "long_term_debt_vnd", "cash_vnd")]
        if owed.get("flow_months", 9) != 9:  # the list speaks of nine-month growth
            continue
        if before <= 0 or now < before or cash is None or not pbt or pbt <= 0 or None in held:
            continue
        net_debt = held[0] + held[1] - held[2] - (owed["short_term_htm_vnd"] or 0)
        if cash < MIN_CASH_TO_PROFIT * pbt or net_debt > MAX_NET_DEBT_TO_EQUITY * item["parent_equity_vnd"]:
            continue
        found.append({"ticker": ticker, "pe": pe, "pb": _value(row, "pb"), "roe": roe, "growth": now / before - 1,
                      "cash_to_profit": cash / pbt, "net_debt": net_debt, "equity": item["parent_equity_vnd"],
                      "market_cap": row.get("market_cap_vnd")})
    return sorted(found, key=lambda x: (x["pe"], x["ticker"]))


def _vn(number, digits=1):
    return f"{number:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def _sentence(row):
    growth = (f"Lãi 9 tháng gấp {_vn(row['growth'] + 1)} lần cùng kỳ." if row["growth"] >= 1 else
              f"Lãi 9 tháng tăng {_vn(row['growth'] * 100, 0)}%." if row["growth"] >= 0.005 else
              "Lãi 9 tháng bằng cùng kỳ.")
    ratio = row["cash_to_profit"]
    cash = (f" Tiền từ kinh doanh gấp {_vn(ratio)} lần lãi trước thuế." if ratio >= 2 else
            f" Tiền từ kinh doanh bằng {_vn(ratio * 100, 0)}% lãi trước thuế.")
    owed = (f" Nợ vay trừ tiền và đầu tư giữ đến hạn: {debt._amount(row['net_debt'])}." if row["net_debt"] > 0 else
            f" Tiền và đầu tư giữ đến hạn nhiều hơn nợ vay {debt._amount(-row['net_debt'])}." if row["net_debt"] < 0 else "")
    if -row["net_debt"] > row["equity"]:
        owed += " Số tiền này lớn hơn vốn chủ, nên có thể gồm tiền khách hàng ứng trước, không phải tiền dư."
    size = f" Vốn hóa {debt._amount(row['market_cap'])}." if row["market_cap"] else ""
    return growth + cash + owed + size


def _context(group, middles, history):
    lines = []
    if group:
        values = [f"{label} {_vn(middles[key], digits)}"
                  for key, label, digits in (("pe_ttm", "P/E", 1), ("pb", "P/B", 2)) if key in middles]
        lines.append(escape(group) + (" · Mức giữa nhóm " + " · ".join(values) if values else ""))
    facts = []
    for key, label in (("parent_profit_vnd", "Lãi của cổ đông công ty mẹ"),
                       ("operating_cash_flow_vnd", "Dòng tiền kinh doanh")):
        reported = [year[key] for year in history.get("years", ()) if year.get(key) is not None]
        if reported:
            facts.append(f"{label} dương {sum(value > 0 for value in reported)}/{len(reported)} năm")
    if facts:
        lines.append(" · ".join(facts))
    return "".join("<br>" + line for line in lines)


def render_table(rows, findings=None, comparisons=None, history=None):
    if not rows:
        return ""
    findings = findings or {}
    noted = sum(row["ticker"] in findings for row in rows)
    comparisons = comparisons if comparisons and history else {}
    groups = sorted({comparisons[row["ticker"]][0] for row in rows if row["ticker"] in comparisons})
    control = ""
    if groups:
        options = "".join(f"<option>{escape(group)}</option>" for group in groups)
        control = ('<label>Nhóm kinh doanh <select data-clean-group style="max-width:100%">'
                   '<option value="">Tất cả</option>' + options + '</select></label>')
    body = "".join(
        f'<tr data-group="{escape(group)}"><td style="vertical-align:top;padding:6px 12px 6px 0;white-space:nowrap">'
        f'<a href="investment-workspace.html?ticker={quote(row["ticker"], safe="")}&amp;view=dossier">{escape(row["ticker"])}</a></td>'
        '<td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">'
        f'<strong>P/E {_vn(row["pe"])}</strong> · '
        + (f'P/B {_vn(row["pb"], 2)} · ' if row["pb"] is not None else "")
        + f'ROE {_vn(row["roe"] * 100, 0)}%{_context(group, middles, history.get(row["ticker"], {})) if comparisons else ""}<br>{escape(_sentence(row))}'
        + (f'<ul style="margin:4px 0 0;padding-left:18px">{findings_card.render_points(findings[row["ticker"]])}</ul>'
           if row["ticker"] in findings else "")
        + "</td></tr>" for row in rows
        for group, middles in [comparisons.get(row["ticker"], ("", {}))])
    return ('<details class="card mb-4" data-clean-value-list style="padding:14px 16px;min-width:0;overflow-wrap:anywhere">'
            f"<summary><strong>P/E thấp, đạt các điều kiện về lãi, tiền và nợ</strong> ({len(rows)} mã"
            + (f", {noted} mã có điểm cần xem thêm" if noted else "") + ")</summary>"
            f'<p style="margin:10px 0">Mỗi mã đạt đủ các điều kiện: P/E từ {MAX_PE} trở xuống, '
            f"ROE từ {MIN_ROE * 100:.0f}%, lãi 9 tháng không giảm, tiền từ kinh doanh từ {MIN_CASH_TO_PROFIT * 100:.0f}% "
            f"lãi trước thuế, nợ vay trừ tiền và đầu tư giữ đến hạn không quá {MAX_NET_DEBT_TO_EQUITY * 100:.0f}% vốn chủ, "
            "không có lãi một lần lớn đã biết, không có cảnh báo của kiểm toán hoặc sở giao dịch, và có giao dịch trong phiên.</p>"
            '<p style="margin:10px 0">Xếp theo P/E, không phải thứ tự nên mua. P/E thấp thường có lý do: lợi nhuận '
            "có thể đang ở đỉnh chu kỳ hoặc cổ phiếu ít người mua bán. Không gồm ngân hàng, chứng khoán, bảo hiểm.</p>"
            + control + f'<table style="width:100%;table-layout:fixed"><col style="width:5em"><tbody>{body}</tbody></table></details>')


def build(repo_root, session, valuation_rows, warnings):
    config = repo_root / "config"
    return select(profit.load(config / profit.CONFIG), debt.load(config / debt.CONFIG), valuation_rows, warnings, session)


def script(rows, findings=None, comparisons=None, history=None):
    return ("const cleanValueTable = " + json.dumps(render_table(rows, findings, comparisons, history), ensure_ascii=False).replace("<", "\\u003c") + r""";
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !cleanValueTable) return;
  const warned = explore.querySelector("[data-filing-warnings]");
  if (warned) warned.insertAdjacentHTML("afterend", cleanValueTable);
  else explore.insertAdjacentHTML("afterbegin", cleanValueTable);
  const filter = explore.querySelector("[data-clean-group]");
  if (filter) filter.addEventListener("change", function () {
    for (const row of filter.closest("details").querySelectorAll("tr[data-group]")) {
      row.hidden = !!filter.value && row.dataset.group !== filter.value;
    }
  });
})();
""")
