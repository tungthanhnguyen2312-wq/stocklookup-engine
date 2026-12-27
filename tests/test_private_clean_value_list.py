"""The Explore list of low P/E companies with nothing alarming in the original filings."""
import copy

import pytest

from stocklookup_core.decision import clean_value_list as clean

SESSION = "2026-12-23"
PROFIT = {"show_until": "2027-01-31", "items": [
    {"ticker": "AAA", "published_date": "2026-10-20", "parent_pat_ytd_vnd": 120, "parent_pat_prior_ytd_vnd": 100,
     "parent_equity_vnd": 1000}]}
DEBT = [{"ticker": "AAA", "as_of_date": "2026-09-30", "published_date": "2026-10-20", "short_term_debt_vnd": 300,
         "long_term_debt_vnd": 100, "cash_vnd": 150, "short_term_htm_vnd": 50, "operating_cash_flow_9m_vnd": 120,
         "pbt_9m_vnd": 150, "overdue_principal_vnd": None}]
ROW = {"ticker": "AAA", "entity_class": "corporate", "market_cap_vnd": 5e11, "row_warnings": [], "review_hold": None,
       "price_basis_review": None, "earnings_quality": {}, "profit_mix_hint": {"flags": []},
       "metrics": {"pe_ttm": {"value": 6.5, "warnings": [], "screen_ineligible_reasons": []},
                   "pb": {"value": 0.9}, "roe_ttm": {"value": 0.15}}}


@pytest.fixture(autouse=True)
def plain_debt(monkeypatch):
    monkeypatch.setattr(clean.debt, "summary",
                        lambda items, ticker, session: next((i for i in items if i["ticker"] == ticker), None))


def run(change=lambda profit, owed, row: None, warnings=()):
    profit, owed, row = copy.deepcopy(PROFIT), copy.deepcopy(DEBT), copy.deepcopy(ROW)
    change(profit["items"][0], owed[0], row)
    return clean.select(profit, owed, [row], set(warnings), SESSION)


def test_passing_company_is_listed_in_plain_words():
    rows = run()
    html = clean.render_table(rows)
    assert [r["ticker"] for r in rows] == ["AAA"]
    assert "P/E 6,5" in html and "P/B 0,90" in html and "ROE 15%" in html
    assert "Lãi 9 tháng tăng 20%" in html and "bằng 80% lãi trước thuế" in html
    assert "không phải thứ tự nên mua" in html


@pytest.mark.parametrize("change", [
    lambda p, d, r: r["metrics"]["pe_ttm"].update(value=10.1),
    lambda p, d, r: r["metrics"]["pe_ttm"].update(value=None),
    lambda p, d, r: r["metrics"]["pe_ttm"].update(warnings=[clean.OLD_PRICE]),
    lambda p, d, r: r["metrics"]["pe_ttm"].update(screen_ineligible_reasons=[clean.Q4_HEAVY]),
    lambda p, d, r: r["metrics"]["roe_ttm"].update(value=0.09),
    lambda p, d, r: r.update(entity_class="bank"),
    lambda p, d, r: r.update(review_hold="X"),
    lambda p, d, r: r.update(row_warnings=["X"]),
    lambda p, d, r: r.update(price_source={"kind": "HOSE_REFERENCE_PRICE"}),
    lambda p, d, r: r["profit_mix_hint"].update(flags=["X"]),
    lambda p, d, r: r["earnings_quality"].update(
        reviewed_one_off_items=[{"pbt_period_vnd": 100, "gains_total_vnd": 25}]),
    lambda p, d, r: p.update(parent_pat_ytd_vnd=99),
    lambda p, d, r: p.update(published_date="2026-12-24"),
    lambda p, d, r: d.update(operating_cash_flow_9m_vnd=74),
    lambda p, d, r: d.update(operating_cash_flow_9m_vnd=None),
    lambda p, d, r: d.update(long_term_debt_vnd=None),
    lambda p, d, r: d.update(long_term_debt_vnd=401),
])
def test_any_failed_or_missing_test_leaves_the_company_out(change):
    assert run(change) == []


def test_warned_company_and_expired_data_are_left_out():
    assert run(warnings=["AAA"]) == []
    assert clean.select(PROFIT, DEBT, [ROW], set(), "2027-02-01") == []


def test_cash_above_equity_is_explained():
    rows = run(lambda p, d, r: d.update(cash_vnd=2000, operating_cash_flow_9m_vnd=1500))
    text = clean._sentence(rows[0])
    assert "gấp 10,0 lần" in text and "tiền khách hàng ứng trước" in text


def test_empty_list_adds_nothing():
    assert clean.render_table([]) == ""
    assert 'const cleanValueTable = "";' in clean.script([])


def test_only_nine_month_figures_enter_a_nine_month_list():
    assert run() and not run(lambda p, d, r: d.update(flow_months=6))


def test_held_to_maturity_investments_are_named_when_they_outweigh_the_debt():
    def change(profit, owed, row):
        owed.update(short_term_debt_vnd=300 * 10**9, long_term_debt_vnd=0, cash_vnd=200 * 10**9,
                    short_term_htm_vnd=150 * 10**9)
        profit["parent_equity_vnd"] = 10**12
    assert "Tiền và đầu tư giữ đến hạn nhiều hơn nợ vay 50 tỷ đồng." in clean.render_table(run(change))


def test_group_filter_and_independent_year_counts():
    rows = run() + [dict(run()[0], ticker="BBB")]
    group = 'A < B & "C"'
    comparisons = {"AAA": (group, {"pe_ttm": 8.1, "pb": 1.25}), "BBB": ("Khác", {})}
    history = {"AAA": {"years": [
        {"parent_profit_vnd": 1, "operating_cash_flow_vnd": None},
        {"parent_profit_vnd": 0, "operating_cash_flow_vnd": 1},
        {"parent_profit_vnd": None, "operating_cash_flow_vnd": -1},
        {"parent_profit_vnd": None, "operating_cash_flow_vnd": 2}]}}
    html = clean.render_table(rows, None, comparisons, history)
    assert 'data-group="A &lt; B &amp; &quot;C&quot;"' in html
    assert "<option>A &lt; B &amp; &quot;C&quot;</option>" in html
    assert "Mức giữa nhóm P/E 8,1 · P/B 1,25" in html
    assert "Lãi của cổ đông công ty mẹ dương 1/2 năm" in html
    assert "Dòng tiền kinh doanh dương 2/3 năm" in html
    assert "dương" not in html.split("ticker=BBB")[1]
    assert html.count("Mức giữa nhóm") == 1
    assert "row.dataset.group !== filter.value" in clean.script(rows, None, comparisons, history)
    assert clean.render_table(rows, None, {}, history) == clean.render_table(rows)
    assert clean.render_table(rows, None, comparisons, {}) == clean.render_table(rows)
