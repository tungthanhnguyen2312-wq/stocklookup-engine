import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import reviewed_revenue as revenue
from stocklookup_core.decision import reviewed_company_debt, reviewed_ttm_profit, valuation_card

CONFIG = Path(__file__).resolve().parents[1] / "config"
DATA = {"contract_version": "reviewed_revenue/v1", "policy": "x", "period_end": "2026-09-30", "items": {"AAA": [1000, 900, 800, 50, 250, 180, 200]}}
PROFIT = {"show_until": "2027-01-31", "reporting_period": "2026-Q3", "items": [
    {"ticker": "AAA", "published_date": "2026-10-20", "scope": "consolidated", "ytd_url": "https://example.com/a.pdf"}]}
DEBT = [{"ticker": "AAA", "as_of_date": "2026-09-30", "published_date": "2026-10-20", "short_term_debt_vnd": 300,
         "long_term_debt_vnd": 100, "cash_vnd": 150}]


def run(session="2026-12-25", debt=None, profit=None, old=None, **row):
    payload = {"status": "AVAILABLE", "session": session, "coverage": {"ev_sales": 0},
               "screen_eligible_coverage": {"ev_sales": 0}, "rows": [
                   {"ticker": "AAA", "entity_class": "corporate", "market_cap_vnd": 1950.0, "metrics": {
                       "pb": {"value": 1.0, "period_end": "2026-09-30", "screen_eligible": True,
                              "screen_ineligible_reasons": []}, "ev_sales": old}, **row}]}
    counts = revenue.apply(payload, DATA, {**PROFIT, "items": [{**PROFIT["items"][0], **(profit or {})}]},
                           [{**DEBT[0], **(debt or {})}])
    return counts["ev_sales"], payload


def test_value_uses_four_quarters_and_the_engine_definition_of_ev():
    count, payload = run(old={"value": 9.9, "reporting_period": "2024", "period_end": None})
    cell = payload["rows"][0]["metrics"]["ev_sales"]
    assert count == 1 and cell["value"] == (1950 + 300 + 100 - 150 + 50) / 1100
    assert cell["screen_eligible"] is True and payload["screen_eligible_coverage"]["ev_sales"] == 1
    text = valuation_card.render_block({**payload["rows"][0], "price_vnd": 10.0}, "2026-12-25")
    assert "Biên lãi gộp 9 tháng 20,0%, cùng kỳ 25,0%." in text
    assert "9 tháng đầu năm tăng 12%" in text and "EV/Doanh thu" in text


@pytest.mark.parametrize("change", [
    {"old": {"value": 2.0, "period_end": "2026-09-30"}}, {"entity_class": "bank"}, {"market_cap_vnd": None},
    {"debt": {"cash_vnd": None}}, {"debt": {"cash_vnd": 9000}}, {"debt": {"as_of_date": "2026-06-30"}},
    {"profit": {"fiscal_year_end": "09-30"}}, {"profit": {"published_date": "2026-12-26"}},
    {"session": "2027-02-01"}])
def test_missing_newer_or_unusable_inputs_leave_the_cell_alone(change):
    count, payload = run(**change)
    assert count == 0 and payload["rows"][0]["metrics"]["ev_sales"] == change.get("old")


def test_unread_minority_interest_shows_revenue_but_no_ratio(monkeypatch):
    monkeypatch.setitem(DATA["items"], "AAA", [1000, 900, 800, None, 250, 180, 200])
    count, payload = run()
    assert count == 0 and payload["rows"][0]["reviewed_revenue"]["ttm_vnd"] == 1100


def test_very_large_growth_is_written_as_a_multiple():
    row = {**run()[1]["rows"][0], "price_vnd": 10.0}
    row["reviewed_revenue"] = {**row["reviewed_revenue"], "ytd_growth": 9.5}
    assert "9 tháng đầu năm gấp 10,5 lần cùng kỳ." in valuation_card.render_block(row, "2026-12-25")


def test_margin_beyond_the_revenue_itself_is_not_shown(monkeypatch):
    monkeypatch.setitem(DATA["items"], "AAA", [1000, 900, 800, 0, 250, -1000, 200])
    assert "ytd_gross_margin" not in run()[1]["rows"][0]["reviewed_revenue"]


def test_unqualified_price_basis_stays_out_of_the_screens():
    count, payload = run(metrics={"pb": {"value": 1.0, "period_end": "2026-06-30", "screen_eligible": True}})
    cell = payload["rows"][0]["metrics"]["ev_sales"]
    assert count == 1 and cell["screen_eligible"] is False and cell["screen_ineligible_reasons"] == [revenue.OBSERVE_ONLY]


@pytest.mark.parametrize("item", [
    [1, 2, 3], [1000, 900, 800, 0], [1000, 900, 0, 0, 1, 1, 0], [1000.0, 900, 800, 0, 1, 1, 1],
    [799, 900, 800, 0, 1, 1, 1], [0, 0, 0, 0, 0, 0, 0], [1000, 900, 800, 1.5, 1, 1, 1], [1000, 900, 800, 0, 1, 901, 1]])
def test_invalid_items_are_refused(tmp_path, item):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({**copy.deepcopy(DATA), "items": {"AAA": item}}), encoding="utf-8")
    with pytest.raises(ValueError):
        revenue.load(path)


def test_company_without_a_reviewed_profit_uses_the_filing_of_its_debt():
    payload = run()[1]
    payload["rows"][0]["metrics"]["ev_sales"] = None
    owed = [{**DEBT[0], "source_url": "https://example.com/debt.pdf"}]
    assert revenue.apply(payload, DATA, {**PROFIT, "items": []}, owed)["ev_sales"] == 1
    assert payload["rows"][0]["metrics"]["ev_sales"]["source_url"] == "https://example.com/debt.pdf"


def test_committed_rows_all_have_a_reviewed_filing():
    items = revenue.load(CONFIG / revenue.CONFIG)["items"]
    profits = {i["ticker"]: i for i in reviewed_ttm_profit.load(CONFIG / reviewed_ttm_profit.CONFIG)["items"]}
    debts = {i["ticker"] for i in reviewed_company_debt.load(CONFIG / reviewed_company_debt.CONFIG)}
    assert set(items) <= set(profits) | debts
    assert not [t for t, i in items.items() if (i[1] == 0) != (profits.get(t, {}).get("fiscal_year_end") == "09-30")]


@pytest.mark.parametrize("year_end, item, ttm, wording", [
    ("06-30", [1000, 300, 200, 50, 250, 60, 40], 1100, "3 tháng đầu năm tài chính tăng 50% so với cùng kỳ."),
    ("09-30", [1000, 0, 0, 50, 250, 0, 0], 1000, "tỷ đồng.")])
def test_other_fiscal_years_give_a_ratio_but_no_nine_month_growth(monkeypatch, tmp_path, year_end, item, ttm, wording):
    monkeypatch.setitem(DATA["items"], "AAA", item)
    path = tmp_path / "x.json"
    path.write_text(json.dumps(DATA), encoding="utf-8")
    assert revenue.load(path)["items"]["AAA"] == item
    count, payload = run(profit={"fiscal_year_end": year_end})
    row = payload["rows"][0]
    assert count == 1 and row["metrics"]["ev_sales"]["value"] == (1950 + 300 + 100 - 150 + 50) / ttm
    assert row["reviewed_revenue"]["ttm_vnd"] == ttm and "ytd_growth" not in row["reviewed_revenue"]
    text = valuation_card.render_block({**row, "price_vnd": 10.0}, "2026-12-25")
    assert wording in text and "9 tháng đầu năm" not in text


def test_refused_count_cannot_feed_ev_sales():
    from stocklookup_core.decision import reviewed_share_counts as shares

    item = shares.by_ticker(shares.load(CONFIG / shares.CONFIG), "2026-12-25")["HDC"]
    row = {"share_status": shares.LAGGED, "price_vnd": 10000, "market_cap_vnd": 2297124430000,
           "market_cap_share_basis_date": "2026-12-25",
           "metrics": {"pb": {"value": 1, "screen_eligible": True, "period_end": DATA["period_end"]},
                       "ev_sales": {"share_basis_date": "2026-12-25"}}}
    assert not shares.replace_lagged_count(row, item)
    row["price_vnd"] = 1e-6
    row["market_cap_vnd"] = row["price_vnd"] * 229712443
    count, payload = run(**row)
    assert payload["screen_eligible_coverage"]["ev_sales"] == 0


def test_reviewed_ev_sales_uses_market_cap_share_date_only():
    from stocklookup_core.decision import private_local_valuation_index as index
    from stocklookup_core.decision import reviewed_share_counts as shares
    from stocklookup_core.valuation.current_research_valuation_context import evaluate_ticker_valuation
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _build_metrics

    item = {"ticker": "AAA", "common_shares_outstanding": 250, "effective_date": "2026-12-25",
            "checked_through": "2026-12-25"}
    session = "2026-12-30"
    price = {"status": "PRICE_READY", "session": session, "value": 10, "price_unit": "vnd_per_share",
             "price_representation": {"contract_id": "DNSE:ohlc_1D:VN_LISTED_EQUITY:kvnd_to_vnd/v1",
                                      "canonical_value": 10, "canonical_unit": "vnd_per_share"}}
    for basis, expected in (("2026-12-25", 0), (None, 0), ("2026-12-26", 1)):
        share = {"authority": "provider_reported_lagged", "status": shares.LAGGED, "research_proxy_eligible": True,
                 "value": 195, "observation_date": basis, "retained_evidence": {"unit": "shares"}}
        retained = {"entity_class": "corporate", "share_basis_input": share, "price_input": price,
                    "metrics": _build_metrics(entity="corporate", price=price, share=share, financial={}, issuer=None)}
        evaluated = evaluate_ticker_valuation(
            ticker="AAA", feature_record=None, valuation_record=retained, decision_session=session)
        row = {**index.index_record("AAA", evaluated, rights={}), "metrics": {
            "pb": {"value": 1.0, "period_end": DATA["period_end"], "screen_eligible": True,
                   "share_basis_date": "2026-08-14"},
            "ev_sales": {"value": 2.0, "share_basis_date": "2026-12-26", "screen_eligible": True},
        }}
        assert not shares.replace_lagged_count(row, item)
        count, payload = run(session=session, **row)
        assert count == expected
        assert payload["screen_eligible_coverage"]["ev_sales"] == expected
        cell = payload["rows"][0]["metrics"]["ev_sales"]
        if basis is None:
            assert cell["value"] is None and not cell["screen_eligible"]
        elif expected:
            assert cell["share_basis_date"] == basis
