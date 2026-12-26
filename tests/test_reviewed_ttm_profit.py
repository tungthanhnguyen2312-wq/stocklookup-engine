import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import reviewed_ttm_profit as bridge

CONFIG = Path(__file__).resolve().parents[1] / "config" / bridge.CONFIG
ITEM = {"ticker": "AAA", "scope": "consolidated", "parent_pat_fy_vnd": 100, "parent_pat_ytd_vnd": 90,
        "parent_pat_prior_ytd_vnd": 70, "parent_equity_vnd": 600, "published_date": "2026-10-30",
        "fy_url": "https://example.com/fy.pdf", "fy_sha256": "a" * 64,
        "ytd_url": "https://example.com/q3.pdf", "ytd_sha256": "b" * 64}


def config(tmp_path, *items, **over):
    data = {**json.loads(CONFIG.read_text(encoding="utf-8")), "items": list(items), **over}
    path = tmp_path / bridge.CONFIG
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def payload(**over):
    pb = {"value": 2.4, "status": "RESEARCH_USABLE", "period_end": "2026-03-31", "share_basis_date": "2026-10-07",
          "warnings": [], "screen_eligible": True, "screen_ineligible_reasons": []}
    blocked = {"value": None, "status": "INPUT_BLOCKED"}
    row = {"ticker": "AAA", "market_cap_vnd": 1200.0, "price_vnd": 10.0,
           "metrics": {"pe_ttm": dict(blocked), "eps_ttm": dict(blocked), "roe_ttm": dict(blocked), "pb": pb}, **over}
    keys = ("pe_ttm", "pb", "eps_ttm", "roe_ttm")
    return {"status": "AVAILABLE", "session": "2026-12-22", "rows": [row],
            "coverage": dict.fromkeys(keys, 0), "screen_eligible_coverage": dict.fromkeys(keys, 0)}


def run(tmp_path, data=None, item=ITEM):
    data = data or payload()
    return bridge.apply(data, bridge.load(config(tmp_path, item))), data["rows"][0]["metrics"], data


def test_live_config_loads():
    bridge.load(CONFIG)


def test_bridge_fills_empty_cells_and_keeps_them_out_of_screens(tmp_path):
    counts, cells, data = run(tmp_path)
    assert cells["pe_ttm"]["value"] == 10.0          # 1200 / (100 + 90 - 70)
    assert cells["eps_ttm"]["value"] == 1.0          # 120 profit over 120 shares
    assert cells["roe_ttm"]["value"] == 0.2
    assert cells["pb"]["value"] == 2.0 and cells["pb"]["screen_eligible"] is True
    assert cells["bvps"]["value"] == 5.0 and cells["bvps"]["period_end"] == cells["pb"]["period_end"]
    for key in ("pe_ttm", "eps_ttm", "roe_ttm"):
        assert cells[key]["screen_eligible"] is False
        assert bridge.OBSERVE_ONLY in cells[key]["screen_ineligible_reasons"]
    assert data["coverage"] == dict.fromkeys(data["coverage"], 1)
    assert data["screen_eligible_coverage"] == {"pe_ttm": 0, "pb": 1, "eps_ttm": 0, "roe_ttm": 0}
    assert counts == {"pe_ttm": 1, "eps_ttm": 1, "roe_ttm": 1, "pb": 1, "loss_making": 0}


def test_existing_values_and_newer_equity_win(tmp_path):
    data = payload()
    cells = data["rows"][0]["metrics"]
    cells["pe_ttm"] = {"value": 7.0, "status": "RESEARCH_USABLE"}
    cells["pb"]["period_end"] = "2026-09-30"
    run(tmp_path, data)
    assert cells["pe_ttm"]["value"] == 7.0 and cells["pb"]["value"] == 2.4 and "bvps" not in cells


def test_loss_has_no_multiple(tmp_path):
    counts, cells, _ = run(tmp_path, item={**ITEM, "parent_pat_ytd_vnd": -50})
    assert cells["pe_ttm"]["value"] is None and cells["pe_ttm"]["status"] == "PE_NOT_MEANINGFUL"
    assert cells["eps_ttm"]["value"] < 0 and counts["loss_making"] == 1


@pytest.mark.parametrize("change", [{"market_cap_vnd": None}, {"market_cap_vnd": 0.0}, {"ticker": "BBB"}])
def test_no_price_ratio_without_a_qualified_price_and_share_basis(tmp_path, change):
    data = payload(**change)
    before = copy.deepcopy(data["rows"])
    run(tmp_path, data)
    if "ticker" not in change:  # ROE needs neither a price nor a share count
        assert data["rows"][0]["metrics"].pop("roe_ttm")["value"] > 0
        before[0]["metrics"].pop("roe_ttm")
    assert data["rows"] == before


def test_not_applicable_status_and_unusable_pb_stay(tmp_path):
    data = payload()
    data["rows"][0]["metrics"]["roe_ttm"]["status"] = "NOT_APPLICABLE"
    run(tmp_path, data)
    assert data["rows"][0]["metrics"]["roe_ttm"]["value"] is None
    data = payload()
    data["rows"][0]["metrics"]["pb"]["value"] = None
    run(tmp_path, data)
    assert data["rows"][0]["metrics"]["pe_ttm"]["value"] is None


@pytest.mark.parametrize("session", ["2026-10-29", "2027-04-01"])
def test_no_lookahead_and_no_stale_display(tmp_path, session):
    data = {**payload(), "session": session}
    counts, cells, _ = run(tmp_path, data)
    assert cells["pe_ttm"]["value"] is None and not any(counts.values())


@pytest.mark.parametrize("key,value", [
    ("ticker", "aaa"), ("scope", "other"), ("parent_pat_fy_vnd", 1.5), ("parent_equity_vnd", True),
    ("published_date", "2026-09-30"), ("fy_url", "http://example.com"), ("ytd_sha256", "B" * 64), ("extra", 1)])
def test_loader_rejects(tmp_path, key, value):
    with pytest.raises(ValueError):
        bridge.load(config(tmp_path, {**ITEM, key: value}))


def test_loader_rejects_duplicates_and_wrong_period(tmp_path):
    with pytest.raises(ValueError):
        bridge.load(config(tmp_path, ITEM, ITEM))
    with pytest.raises(ValueError):
        bridge.load(config(tmp_path, ITEM, reporting_period="2026-Q2"))


def test_index_row_carries_only_a_qualified_market_cap():
    good = {"status": "RESEARCH_USABLE", "value": 1200, "monetary_basis": {"normalized_unit": "VND"},
            "price_representation": {"canonical_unit": "vnd_per_share", "canonical_value": "10.0"}}
    assert lvi._market_values({"market_cap": good}) == {"market_cap_vnd": 1200.0, "price_vnd": 10.0}
    assert lvi._market_values({"market_cap": {**good, "status": "INPUT_BLOCKED"}}) == {}
    assert lvi._market_values({"market_cap": {**good, "monetary_basis": {}}}) == {}
    assert lvi._market_values({}) == {}


@pytest.mark.parametrize("gain,start,flagged", [(25, "2026-01-01", True), (24, "2026-01-01", False), (25, "2024-01-01", False)])
def test_large_one_off_gain_is_the_first_reason(tmp_path, gain, start, flagged):
    group = {"pbt_period_vnd": 100, "gains_total_vnd": gain, "period_start": start,
             "period_end": start[:4] + "-09-30"}
    _, cells, _ = run(tmp_path, payload(earnings_quality={"reviewed_one_off_items": [group]}))
    reasons = cells["pe_ttm"]["screen_ineligible_reasons"]
    assert reasons == ([bridge.ONE_OFF] if flagged else []) + [bridge.OBSERVE_ONLY]
    assert bridge.ONE_OFF == lvi.EQ_REVIEWED_ONE_OFF
    # A company without a price keeps the same warning on its ROE.
    _, cells, _ = run(tmp_path, payload(market_cap_vnd=None, price_vnd=None, earnings_quality={"reviewed_one_off_items": [group]}))
    assert (bridge.ONE_OFF in cells["roe_ttm"]["screen_ineligible_reasons"]) is flagged


@pytest.mark.parametrize("year,flagged", [(131, True), (130, False)])
def test_last_year_fourth_quarter_over_half_is_flagged(tmp_path, year, flagged):
    # Q4 = year - 70; the other three quarters add up to 60.
    item = {**ITEM, "parent_pat_fy_vnd": year, "parent_pat_ytd_vnd": 60}
    _, cells, _ = run(tmp_path, item=item)
    assert cells["pe_ttm"]["screen_ineligible_reasons"] == ([bridge.Q4_HEAVY] if flagged else []) + [bridge.OBSERVE_ONLY]
    assert bridge.Q4_HEAVY in Path(lvi.__file__).read_text(encoding="utf-8")


def no_pb(status, **over):
    data = payload(share_status="PROVIDER_REPORTED_LAGGED", row_warnings=[], **over)
    data["rows"][0]["metrics"]["pb"] = {"value": None, "status": status, "method": "P/B"}
    return data


def test_qualified_market_cap_stands_without_a_pb(tmp_path):
    data = no_pb("NOT_APPLICABLE")  # insurers: the engine has no P/B method for them
    counts, cells, _ = run(tmp_path, data)
    assert cells["pe_ttm"]["value"] == 1200.0 / bridge.ttm(ITEM) and cells["pe_ttm"]["screen_eligible"] is False
    assert cells["pe_ttm"]["screen_ineligible_reasons"].count(bridge.OBSERVE_ONLY) == 1
    assert cells["pb"]["value"] is None and "bvps" not in cells and counts["pb"] == 0
    data = no_pb("INPUT_BLOCKED")
    cells = run(tmp_path, data)[1]
    assert cells["pb"]["value"] == 2.0 and cells["pb"]["screen_eligible"] is False


@pytest.mark.parametrize("change", [{"share_status": "OFFICIAL_REGISTERED_SHARES_PENDING_RIGHTS_OBSERVE_ONLY"},
                                    {"row_warnings": ["X"]}, {"review_hold": "x"}, {"price_basis_review": "x"}])
def test_market_cap_under_review_does_not_stand_alone(tmp_path, change):
    data = no_pb("NOT_APPLICABLE")
    data["rows"][0].update(change)
    before = copy.deepcopy(data["rows"])
    run(tmp_path, data)
    assert data["rows"] == before


def test_other_fiscal_year_end(tmp_path):
    item = {**ITEM, "fiscal_year_end": "06-30"}
    cells = run(tmp_path, item=item)[1]
    assert cells["pe_ttm"]["value"] == 1200.0 / bridge.ttm(item)
    assert "fiscal year ends 06-30" in cells["pe_ttm"]["calculation_basis"]
    assert bridge.Q4_HEAVY not in cells["pe_ttm"]["screen_ineligible_reasons"]
    closed = {**ITEM, "fiscal_year_end": "09-30", "parent_pat_ytd_vnd": 0, "parent_pat_prior_ytd_vnd": 0}
    assert run(tmp_path, item=closed)[1]["pe_ttm"]["value"] == 1200.0 / ITEM["parent_pat_fy_vnd"]


@pytest.mark.parametrize("change", [{"fiscal_year_end": "12-31"}, {"fiscal_year_end": "09-30"},
                                    {"fiscal_year_end": None}])
def test_loader_rejects_wrong_fiscal_year(tmp_path, change):
    with pytest.raises(ValueError):
        bridge.load(config(tmp_path, {**ITEM, **change}))


@pytest.mark.parametrize("change,expected", [({}, 24.0), ({"share_count_used": None}, 6.0), ({"period_end": "2026-09-30"}, 6.0)])
def test_book_value_without_a_price_uses_the_newer_equity(tmp_path, change, expected):
    data = payload(market_cap_vnd=None, price_vnd=None)
    metrics = data["rows"][0]["metrics"]
    metrics["pb"] = {"value": None, "status": "INPUT_BLOCKED"}
    metrics["bvps"] = {"value": 6.0, "status": "RESEARCH_USABLE", "period_end": "2026-03-31", "share_count_used": 25,
                       "share_basis_date": "2026-08-14", "screen_eligible": True, "screen_ineligible_reasons": [], **change}
    _, metrics, _ = run(tmp_path, data)
    assert metrics["bvps"]["value"] == expected
    assert metrics["pb"]["value"] is None


def test_negative_equity_does_not_replace_the_book_value(tmp_path):
    data = payload(market_cap_vnd=None, price_vnd=None)
    data["rows"][0]["metrics"]["bvps"] = {"value": 6.0, "status": "RESEARCH_USABLE", "period_end": "2026-03-31", "share_count_used": 25}
    _, metrics, _ = run(tmp_path, data, {**ITEM, "parent_equity_vnd": -5})
    assert metrics["bvps"]["value"] == 6.0
