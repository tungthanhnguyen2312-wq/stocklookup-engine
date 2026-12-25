"""Private summary: one list of the warnings already shown on each dossier's reviewed cards.

Reads the same reviewed configs with the same date gates. It adds no judgement and never feeds a
screen, score or valuation. Listing age is not a warning about the company, so NEW_LISTING is left out.
"""
import json
from html import escape
from pathlib import Path

from stocklookup_core.decision import audit_file_review, market_exit, trading_status
from stocklookup_core.decision import reviewed_auditor_conclusion as auditor
from stocklookup_core.decision import reviewed_company_debt as debt
from stocklookup_core.decision import reviewed_ttm_profit as profit
from stocklookup_core.decision.reviewed_one_off_earnings import iso_date

LOW_CASH_COVER = 0.10
ERRORS = (OSError, ValueError, TypeError, OverflowError, RecursionError)


def collect(repo_root, session):
    """{ticker: [{"severe": bool, "text": str}]}, severe first. A missing or invalid config adds nothing."""
    root = Path(repo_root) / "config"
    found = {}

    def add(ticker, severe, text):
        found.setdefault(ticker, []).append({"severe": severe, "text": text})

    try:
        exited = market_exit.visible(market_exit.load(root / market_exit.CONFIG), session)
        for ticker, item in exited.items():
            add(ticker, True, market_exit.text(item))
    except ERRORS:
        exited = {}
    try:
        items = auditor.load(root / auditor.CONFIG)
        for ticker in sorted({item["ticker"] for item in items}):
            item = auditor.summary(items, ticker, session)
            if item:
                text = auditor.LABELS[item["conclusion"]]
                if item["going_concern_doubt"]:
                    text += ", nêu nghi ngờ về khả năng hoạt động liên tục"
                add(ticker, item["conclusion"] != "EMPHASIS" or item["going_concern_doubt"],
                    f'{text} ({item["report_name"][0].lower()}{item["report_name"][1:]})')
    except ERRORS:
        pass
    try:
        reviews = audit_file_review.load(root / audit_file_review.CONFIG)
        for ticker, item in sorted(audit_file_review.visible(reviews, session).items()):
            add(ticker, True, audit_file_review.text(item))
    except ERRORS:
        pass
    for name in auditor.MARGIN_CONFIGS:
        try:
            data = auditor.load_margin_list(root / name)
            if iso_date(data["as_of"]) <= iso_date(session):
                exchange = auditor.MARGIN_EXCHANGES[data["contract_version"]]
                day = "/".join(reversed(data["as_of"].split("-")))
                for ticker, reason in data["reasons"].items():
                    note = data["status_notes"].get(ticker)
                    if note and iso_date(note["effective_from"]) <= iso_date(session):
                        add(ticker, True, note["text"].rstrip("."))
                    elif reason not in ("NEW_LISTING", "WAITING"):
                        add(ticker, reason in auditor.SEVERE_MARGIN_REASONS,
                            f"{exchange} không cho giao dịch ký quỹ: {auditor.MARGIN_REASONS[reason]} (danh sách {day})")
        except ERRORS:
            pass
    try:
        statuses = trading_status.visible(trading_status.load(root / trading_status.CONFIG), session)
        for ticker, item in sorted(statuses.items()):
            if ticker not in exited:
                add(ticker, trading_status.is_severe(item), trading_status.text(item))
    except ERRORS:
        pass
    try:
        items = debt.load(root / debt.CONFIG)
        for ticker in sorted({item["ticker"] for item in items}):
            row = debt.summary(items, ticker, session)
            if not row:
                continue
            day = "/".join(reversed(row["as_of_date"].split("-")))
            if row["overdue_principal_vnd"]:
                add(ticker, True, f'{debt._amount(row["overdue_principal_vnd"])} nợ gốc đã đáo hạn ({day})')
            if row["cash_cover"] is not None and row["cash_cover"] < LOW_CASH_COVER:
                other = row["short_term_htm_vnd"]
                extra = f', chưa tính {debt._amount(other)} đầu tư ngắn hạn giữ đến ngày đáo hạn' if other else ""
                add(ticker, False, f'Tiền mặt {"" if 0 < row["cash_cover"] < 0.01 else "bằng "}'
                                   f'{debt._share(row["cash_cover"])} nợ vay phải trả trong 12 tháng ({day}){extra}')
    except ERRORS:
        pass
    try:
        for item in profit.load(root / profit.CONFIG)["items"]:
            published = iso_date(item["published_date"])
            if item["parent_equity_vnd"] < 0 and published <= iso_date(session):
                day = "/".join(reversed(item["published_date"].split("-")))
                add(item["ticker"], True, f'Vốn chủ sở hữu âm {debt._amount(-item["parent_equity_vnd"])} '
                                          f"(báo cáo công bố ngày {day})")
    except ERRORS:
        pass
    return {ticker: sorted(rows, key=lambda row: not row["severe"]) for ticker, rows in found.items()}


def holdings_alerts(warnings, held):
    return [{"ticker": ticker, "kind": "FILING_WARNING", "severity": "WARN" if row["severe"] else "INFO",
             "summary": row["text"]}
            for ticker in held for row in warnings.get(ticker, ())]


def render_table(warnings):
    if not warnings:
        return ""
    order = sorted(warnings, key=lambda ticker: (not warnings[ticker][0]["severe"], ticker))
    severe = sum(1 for ticker in order if warnings[ticker][0]["severe"])
    rows = "".join(
        f'<tr><td style="vertical-align:top;padding:6px 10px 6px 0"><a href="investment-workspace.html?ticker={ticker}'
        f'&amp;view=dossier">{ticker}</a></td><td style="padding:6px 0;white-space:normal;overflow-wrap:anywhere">'
        + "<br>".join(f'<strong>{escape(row["text"])}</strong>' if row["severe"] else escape(row["text"])
                      for row in warnings[ticker]) + "</td></tr>"
        for ticker in order)
    return ('<details class="card mb-4" data-filing-warnings style="padding:14px 16px">'
            f'<summary><strong>{len(order)} mã có cảnh báo từ báo cáo tài chính hoặc thông báo của sở giao dịch</strong>'
            f' ({severe} mã cần chú ý nhất, in đậm)</summary>'
            '<p style="margin:10px 0">Chỉ gồm các mã đã đọc báo cáo gốc hoặc có trong danh sách của HOSE, HNX. '
            'Mã không có tên ở đây chưa chắc đã an toàn. Bấm vào mã để xem nguồn.</p>'
            f'<table style="width:100%"><tbody>{rows}</tbody></table></details>')


def script(warnings):
    """Adds the table to Explore and a mark beside each warned ticker in its three tables."""
    marks = {ticker: {"severe": rows[0]["severe"], "text": ". ".join(row["text"] for row in rows)}
             for ticker, rows in warnings.items()}
    return ("const filingWarningTable = " + json.dumps(render_table(warnings), ensure_ascii=False)
            + ";\nconst filingWarningMarks = " + json.dumps(marks, ensure_ascii=False) + ";\n" + r"""
(function () {
  const explore = document.getElementById("ws-view-explore");
  if (!explore || !filingWarningTable) return;
  explore.insertAdjacentHTML("afterbegin", filingWarningTable);
  function mark() {
    explore.querySelectorAll("tr[data-lv-ticker], tr[data-vs-ticker], tr[data-vt-ticker]").forEach((row) => {
      const ticker = row.dataset.lvTicker || row.dataset.vsTicker || row.dataset.vtTicker;
      const link = row.querySelector("td.sticky-col a");
      if (!link || row.querySelector("[data-filing-mark]") ||
          !Object.prototype.hasOwnProperty.call(filingWarningMarks, ticker)) return;
      const item = filingWarningMarks[ticker];
      const sign = document.createElement("span");
      sign.dataset.filingMark = ticker;
      sign.textContent = " ⚠";
      sign.title = item.text;
      sign.setAttribute("role", "img");
      sign.setAttribute("aria-label", "Cảnh báo: " + item.text);
      sign.style.color = item.severe ? "#f87171" : "#fbbf24";
      link.after(sign);
    });
  }
  mark();
  new MutationObserver(mark).observe(explore, {childList: true, subtree: true});
})();
""")
