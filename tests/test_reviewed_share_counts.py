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
                                    {"source_url": "http://x"}, {"effective_date": "2027-01-01"}, {"extra": 1},
                                    {"treasury_shares": True}, {"group_held_shares": 0},
                                    {"treasury_shares": 10, "group_held_shares": 20}])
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
            "market_cap_share_basis_date": "2026-08-14",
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
    refused = _lagged_row()
    assert not shares.replace_lagged_count(refused, {**item, "effective_date": "2026-08-14"})
    assert refused["market_cap_vnd"] == 1e12 and not refused["metrics"]["ev_sales"]["screen_eligible"]
    unchanged = ((_lagged_row(), {**item, "common_shares_outstanding": 100_900_000}),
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
    cancellation = {k: v for k, v in item.items() if k != "group_held_shares"}
    assert shares.replace_lagged_count(later, {**cancellation, "effective_date": "2026-12-21"}) is True
    assert later["metrics"]["pb"]["screen_ineligible_reasons"] == [shares.REDUCED_AFTER_REPORT]
    newer = _lagged_row(ticker="QNS", price_vnd=price, market_cap_vnd=price * issued,
                        market_cap_share_basis_date="2026-12-29",
                        metrics={"pe_ttm": {**cell(10.0), "share_basis_date": "2026-12-29"}})
    assert shares.replace_lagged_count(newer, item) is False


def test_treasury_exclusion_needs_an_exact_match_and_keeps_screen_eligibility():
    sed = shares.by_ticker(shares.load(CONFIG), SESSION)["SED"]
    row = _lagged_row(ticker="SED", market_cap_vnd=100_000_000_000)
    row["metrics"]["bvps"]["share_count_used"] = 10_000_000
    other = copy.deepcopy(row)
    other["market_cap_vnd"] += other["price_vnd"]
    assert not shares.replace_lagged_count(other, sed)
    assert shares.replace_lagged_count(row, sed)
    assert row["market_cap_vnd"] == 9_271_800 * row["price_vnd"]
    assert row["metrics"]["ev_sales"]["blocker_reason_codes"] == [shares.TREASURY]
    assert all(row["metrics"][k]["screen_eligible"] for k in ("eps_ttm", "pe_ttm", "pb", "bvps"))
    assert not shares.replace_lagged_count(row, sed)


@pytest.mark.parametrize("undated", [("pb", "bvps"), ("pb",), ("pe_ttm", "pb", "eps_ttm", "bvps")])
def test_undated_ratio_is_not_scaled_for_a_completed_issue(undated):
    item = {"ticker": "AAA", "common_shares_outstanding": 125_000_000, "effective_date": "2026-12-20",
            "checked_through": "2026-12-21", "source_url": "https://example.com/a.pdf", "basis_vi": "x"}
    row = _lagged_row()
    for name in undated:
        row["metrics"][name]["share_basis_date"] = None
    before = {name: row["metrics"][name]["value"] for name in ("pe_ttm", "pb", "eps_ttm", "bvps")}
    assert not shares.replace_lagged_count(row, item)
    assert before == {name: row["metrics"][name]["value"] for name in before}
    assert row["market_cap_basis_conflict"] == "REVIEWED_SHARE_COUNT_MISMATCH"
    assert not row["metrics"]["ev_sales"]["screen_eligible"]


def test_bvps_already_on_outstanding_shares_is_not_adjusted_twice():
    sed = shares.by_ticker(shares.load(CONFIG), SESSION)["SED"]
    row = _lagged_row(ticker="SED", market_cap_vnd=100_000_000_000)
    row["metrics"]["bvps"].update(share_count_used=9_271_800, value=4321.0)
    row["metrics"]["pb"].update(screen_eligible=False, screen_ineligible_reasons=["PRICE_BASIS_UNPROVEN"])
    assert shares.replace_lagged_count(row, sed)
    assert row["metrics"]["bvps"]["value"] == 4321.0
    assert not row["metrics"]["bvps"]["screen_eligible"]
    assert row["metrics"]["pb"]["screen_ineligible_reasons"] == ["PRICE_BASIS_UNPROVEN"]


def test_qns_rebuilds_ev_from_filed_inputs_after_share_correction():
    from stocklookup_core.decision import reviewed_book_value as book, reviewed_company_debt as debt
    from stocklookup_core.decision import reviewed_revenue as revenue

    session = "2026-12-28"
    item = shares.by_ticker(shares.load(CONFIG), session)["QNS"]
    row = _lagged_row(ticker="QNS", entity_class="corporate", market_cap_vnd=367_648_153 * 10_000)
    row["metrics"]["bvps"]["share_count_used"] = 367_648_153
    for name in ("pb", "bvps"):
        row["metrics"][name]["period_end"] = "2026-06-30"
    out = {**payload(row), "session": session}
    assert shares.replace_lagged_count(row, item)
    assert row["metrics"]["ev_sales"]["value"] is None
    book.apply(out, book.load(CONFIG.with_name(book.CONFIG)))
    inputs = (revenue.load(CONFIG.with_name(revenue.CONFIG)), profit.load(CONFIG.with_name(profit.CONFIG)),
              debt.load(CONFIG.with_name(debt.CONFIG)))
    bad = copy.deepcopy(out)
    bad["rows"][0]["market_cap_vnd"] += 10_000
    assert revenue.apply(bad, *inputs)["ev_sales"] == 0
    assert revenue.apply(out, *inputs)["ev_sales"] == 1
    ev = 312_113_548 * 10_000 + 3_182_851_673_510 - 192_131_168_220
    cell = row["metrics"]["ev_sales"]
    assert cell["value"] == pytest.approx(ev / 11_827_971_539_410)
    assert cell["share_basis_date"] == "2026-09-30" and cell["screen_eligible"]
    assert row["metrics"]["pb"]["value"] * row["metrics"]["bvps"]["value"] == pytest.approx(10_000)


def test_qns_publication_cutoff():
    data = shares.load(CONFIG)
    assert "QNS" not in shares.by_ticker(data, "2026-10-25")
    assert "QNS" in shares.by_ticker(data, "2026-10-26")
    assert "RIC" not in shares.by_ticker(data, "2026-10-20")
    assert "HDC" in shares.by_ticker(data, "2026-12-25")


def test_replace_lagged_count_merges_bvps_and_pb_reasons_without_duplicates():
    item = {"ticker": "AAA", "common_shares_outstanding": 125_000_000, "effective_date": "2026-12-20",
            "checked_through": "2026-12-21", "source_url": "https://example.com/a.pdf", "basis_vi": "x"}
    row = _lagged_row()
    row["metrics"]["pb"] = {"value": None, "status": "INPUT_BLOCKED", "blocker_reason_codes": ["NO_EQUITY"]}
    row["metrics"]["bvps"]["screen_ineligible_reasons"] = ["BVPS_OWN"]
    assert shares.replace_lagged_count(row, item) is True
    assert row["metrics"]["bvps"]["screen_eligible"] is False
    assert row["metrics"]["bvps"]["screen_ineligible_reasons"] == ["BVPS_OWN", shares.ISSUED_AFTER_REPORT]


def test_outdated_reviewed_share_count_leaves_newer_row_untouched_and_codes_explained():
    from stocklookup_core.decision import private_local_valuation_index as lvi, valuation_card

    # 1. Exclusion item older than provider share_basis_date (> checked_through)
    exclusion_item = {
        "ticker": "AAA", "common_shares_outstanding": 90_000_000, "group_held_shares": 10_000_000,
        "effective_date": "2026-09-30", "checked_through": "2026-12-28",
        "source_url": "https://example.com/a.pdf", "basis_vi": "x",
    }
    row_ex = _lagged_row(market_cap_vnd=1_200_000_000_000.0, market_cap_share_basis_date="2027-01-08")
    for cell in row_ex["metrics"].values():
        cell["share_basis_date"] = "2027-01-08"
    before_ex = copy.deepcopy(row_ex)
    assert shares.replace_lagged_count(row_ex, exclusion_item) is False
    assert row_ex == before_ex

    # 2. Non-exclusion item older than provider share_basis_date (> checked_through)
    change_item = {
        "ticker": "AAA", "common_shares_outstanding": 125_000_000,
        "effective_date": "2026-12-25", "checked_through": "2026-12-25",
        "source_url": "https://example.com/a.pdf", "basis_vi": "x",
    }
    row_chg = _lagged_row(market_cap_vnd=1_400_000_000_000.0, market_cap_share_basis_date="2027-01-08")
    for cell in row_chg["metrics"].values():
        cell["share_basis_date"] = "2027-01-08"
    before_chg = copy.deepcopy(row_chg)
    assert shares.replace_lagged_count(row_chg, change_item) is False
    assert row_chg == before_chg

    # 3. Plain Vietnamese explanations exist for both codes
    note_codes = {code for code, _ in valuation_card._NOTES}
    for code in ("REVIEWED_SHARE_COUNT_MISMATCH", "PB_BVPS_BASIS_MISMATCH"):
        assert code in lvi.LOCAL_VALUATION_JS
        assert code in note_codes
