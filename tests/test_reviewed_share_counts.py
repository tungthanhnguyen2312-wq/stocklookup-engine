import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import reviewed_share_counts as shares
from stocklookup_core.decision import reviewed_ttm_profit as profit

CONFIG = Path(__file__).resolve().parents[1] / "config" / shares.CONFIG
SESSION = "2026-12-23"


def record(**change):
    base = {"share_status": "PROVIDER_REPORTED_STALE",
            "methods": {"market_cap": {"price_session": SESSION, "value": None}},
            "calculation_readiness_context": {"calculation_readiness": [
                {"market_capitalisation": {"terms": {"session_price": 27100.0}}}]}}
    return {**base, **change}


def item():
    return shares.by_ticker(shares.load(CONFIG), SESSION)["PLX"]


def test_market_cap_uses_session_price_and_reviewed_count():
    out = shares.market_values(record(), item(), SESSION)
    assert out["market_cap_vnd"] == 27100.0 * 1_293_878_081
    assert out["price_vnd"] == 27100.0 and out["share_status"] == shares.STATUS
    assert out["reviewed_share_count"]["effective_date"] == "2026-09-16"


@pytest.mark.parametrize("change", [
    {"share_status": "OFFICIAL_REGISTERED_SHARES"}, {"share_status": "PROVIDER_REPORTED_LAGGED"},
    {"methods": {"market_cap": {"price_session": "2026-12-22", "value": None}}},
    {"methods": {"market_cap": {"price_session": SESSION, "value": 1.0}}},
    {"calculation_readiness_context": {"calculation_readiness": []}},
    {"calculation_readiness_context": {"calculation_readiness": [{"market_capitalisation": {"terms": {"session_price": None}}}]}},
])
def test_nothing_is_filled_when_the_engine_count_is_current_or_price_is_missing(change):
    assert shares.market_values(record(**change), item(), SESSION) == {}


def test_sessions_outside_the_reviewed_window_are_left_alone():
    data = shares.load(CONFIG)
    assert "HAX" not in shares.by_ticker(data, "2026-12-22") and "HAX" in shares.by_ticker(data, SESSION)
    assert shares.by_ticker(data, "2027-02-01") == {}


@pytest.mark.parametrize("change", [{"common_shares_outstanding": 0}, {"common_shares_outstanding": True},
                                    {"source_url": "http://x"}, {"effective_date": "2027-01-01"}, {"extra": 1}])
def test_invalid_items_are_refused(tmp_path, change):
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["items"][0].update(change)
    path = tmp_path / shares.CONFIG
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        shares.load(path)


def payload(row):
    return {"session": SESSION, "status": "AVAILABLE", "coverage": {"roe_ttm": 0, "pe_ttm": 0},
            "screen_eligible_coverage": {"roe_ttm": 0, "pe_ttm": 0}, "rows": [row]}


def test_company_without_a_price_still_gets_roe_but_no_price_ratio():
    data = profit.load(CONFIG.with_name(profit.CONFIG))
    ticker = next(i["ticker"] for i in data["items"] if profit.ttm(i) > 0 and i["parent_equity_vnd"] > 0)
    out = payload({"ticker": ticker, "metrics": {"pe_ttm": None, "pb": None}})
    profit.apply(out, copy.deepcopy(data))
    metrics = out["rows"][0]["metrics"]
    assert metrics["roe_ttm"]["value"] > 0 and metrics["roe_ttm"]["screen_eligible"] is False
    assert metrics["pe_ttm"] is None and metrics["pb"] is None and "eps_ttm" not in metrics
    assert out["coverage"] == {"roe_ttm": 1, "pe_ttm": 0}


def test_reviewed_count_feeds_price_ratios():
    data = profit.load(CONFIG.with_name(profit.CONFIG))
    plx = next(i for i in data["items"] if i["ticker"] == "PLX")
    row = {"ticker": "PLX", "row_warnings": [], "metrics": {"pe_ttm": {"value": None, "status": "INPUT_BLOCKED"},
                                                              "pb": {"value": None, "status": "INPUT_BLOCKED"}}}
    row.update(shares.market_values(record(), item(), SESSION))
    out = payload(row)
    profit.apply(out, data)
    metrics = out["rows"][0]["metrics"]
    assert metrics["pe_ttm"]["value"] == pytest.approx(27100.0 * 1_293_878_081 / profit.ttm(plx))
    assert metrics["pe_ttm"]["share_basis_date"] == "2026-09-16" and metrics["pb"]["screen_eligible"] is False


def test_a_later_issuer_notice_settles_two_disagreeing_official_counts():
    cap = {"price_session": SESSION, "value": None, "blocker_reason_codes": [shares.CONFLICT]}
    out = shares.market_values(record(share_status="OFFICIAL_REGISTERED_SHARES", methods={"market_cap": cap}),
                               item(), SESSION)
    assert out["share_status"] == shares.STATUS and out["market_cap_vnd"] > 0


def _lagged_row(**change):
    def cell(value, **extra):
        return {"value": value, "screen_eligible": True, "screen_ineligible_reasons": [],
                "share_basis_date": "2026-08-14", **extra}

    return {"ticker": "AAA", "share_status": shares.LAGGED, "price_vnd": 10_000.0, "market_cap_vnd": 1e12,
            "metrics": {"pe_ttm": cell(10.0), "pb": cell(1.0), "eps_ttm": cell(1000.0),
                        "bvps": cell(10_000.0, share_count_used=100_000_000), "roe_ttm": cell(0.1),
                        "ev_sales": cell(2.0, method="EV/Sales")}, **change}


def test_completed_issue_replaces_a_lagged_provider_count():
    item = {"ticker": "AAA", "common_shares_outstanding": 125_000_000, "effective_date": "2026-12-20",
            "checked_through": "2026-12-21", "source_url": "https://example.com/a.pdf", "basis_vi": "x"}
    row = _lagged_row()
    assert shares.replace_lagged_count(row, item) is True
    metrics = row["metrics"]
    assert row["market_cap_vnd"] == 1.25e12 and row["share_status"] == shares.STATUS
    assert (metrics["pe_ttm"]["value"], metrics["pb"]["value"]) == (12.5, 1.25)
    assert (metrics["eps_ttm"]["value"], metrics["bvps"]["value"]) == (800.0, 8000.0)
    assert metrics["bvps"]["share_count_used"] == 125_000_000
    assert metrics["ev_sales"]["value"] is None and metrics["roe_ttm"]["screen_eligible"] is True
    assert all(metrics[k]["screen_ineligible_reasons"] == [shares.ISSUED_AFTER_REPORT]
               for k in ("pe_ttm", "pb", "eps_ttm", "bvps"))
    unchanged = ((_lagged_row(), {**item, "common_shares_outstanding": 100_900_000}),
                 (_lagged_row(), {**item, "effective_date": "2026-08-14"}),
                 (_lagged_row(share_status="OFFICIAL_REGISTERED_SHARES"), item),
                 (_lagged_row(market_cap_vnd=None), item))
    for other, entry in unchanged:
        before = repr(other)
        assert shares.replace_lagged_count(other, entry) is False and repr(other) == before


def test_subsidiary_held_shares_replace_higher_provider_count():
    item = shares.by_ticker(shares.load(CONFIG), SESSION)["QNS"]
    price, issued = 50_000.0, 367_648_153
    cell = lambda value, **more: {"value": value, "screen_eligible": True, "screen_ineligible_reasons": [],
                                  "share_basis_date": "2026-11-13", **more}
    row = _lagged_row(ticker="QNS", price_vnd=price, market_cap_vnd=price * issued,
                      metrics={"pe_ttm": cell(10.0), "pb": cell(1.5), "eps_ttm": cell(5_000.0),
                               "bvps": cell(33_333.33, share_count_used=issued), "ev_sales": cell(2.0)})
    assert shares.replace_lagged_count(row, item) is True
    factor, metrics = 312_113_548 / issued, row["metrics"]
    assert row["market_cap_vnd"] == price * 312_113_548
    assert metrics["pe_ttm"]["value"] == pytest.approx(10.0 * factor)
    assert metrics["pb"]["value"] == pytest.approx(1.5 * factor)
    assert metrics["eps_ttm"]["value"] == pytest.approx(5_000.0 / factor)
    assert metrics["bvps"]["value"] == pytest.approx(33_333.33 / factor)
    assert metrics["bvps"]["share_count_used"] == 312_113_548
    assert all(metrics[k]["screen_eligible"] and not metrics[k]["screen_ineligible_reasons"]
               for k in ("pe_ttm", "pb", "eps_ttm", "bvps"))
    assert metrics["ev_sales"]["blocker_reason_codes"] == [shares.HELD_INSIDE_GROUP]
    # A cancellation after the report is not in its equity: the earlier rule still applies.
    later = _lagged_row(ticker="QNS", price_vnd=price, market_cap_vnd=price * issued, metrics={"pb": cell(1.5)})
    assert shares.replace_lagged_count(later, {**item, "effective_date": "2026-12-21"}) is True
    assert later["metrics"]["pb"]["screen_ineligible_reasons"] == [shares.ISSUED_AFTER_REPORT]
    newer = _lagged_row(ticker="QNS", price_vnd=price, market_cap_vnd=price * issued,
                        metrics={"pe_ttm": {**cell(10.0), "share_basis_date": "2026-12-29"}})
    assert shares.replace_lagged_count(newer, item) is False
