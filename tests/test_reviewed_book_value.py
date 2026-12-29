import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import reviewed_book_value as book

CONFIG = Path(__file__).resolve().parents[1] / "config" / book.CONFIG
ITEM = {"ticker": "AAA", "period_end": "2026-09-30", "scope": "consolidated", "total_equity_vnd": 1_100_000,
        "minority_interest_vnd": 100_000, "source_url": "https://example.com/a.pdf", "page": 5}
DATA = {"contract_version": "reviewed_book_value/v1", "policy": "x", "read_date": "2026-12-25", "items": [ITEM]}


def payload(session="2026-12-25", **row):
    cell = {"value": 9.0, "status": "RESEARCH_USABLE", "period_end": "2026-03-31", "screen_eligible": True,
            "provider": "VietstockOwner", "warnings": []}
    return {"status": "AVAILABLE", "session": session, "rows": [
        {"ticker": "AAA", "price_vnd": 20.0, "market_cap_vnd": 2_000_000.0,
         "metrics": {"pb": dict(cell), "bvps": dict(cell)}, **row}]}


def test_older_book_value_is_renewed_and_passes_the_age_gate():
    data = payload()
    assert book.apply(data, DATA) == {"pb": 1, "bvps": 1}
    metrics = lvi.apply_period_age(data)["rows"][0]["metrics"]
    assert metrics["pb"]["value"] == 2.0 and metrics["bvps"]["value"] == 10.0
    assert metrics["pb"]["provider"] == "BCTC gốc" and metrics["pb"]["reporting_period"] == "2026-Q3"
    assert metrics["pb"]["screen_eligible"] is True


def test_newer_missing_or_early_values_are_left_alone():
    newer = payload()
    for cell in newer["rows"][0]["metrics"].values():
        cell["period_end"] = "2026-09-30"
    empty = payload(metrics={"pb": {"value": None}, "bvps": None})
    for data in (newer, empty, payload(session="2026-12-24")):
        before = copy.deepcopy(data)
        assert book.apply(data, DATA) == {"pb": 0, "bvps": 0} and data == before


def test_book_refresh_uses_one_count_for_both_ratios():
    data = payload()
    metrics = data["rows"][0]["metrics"]
    metrics["pb"]["share_basis_date"] = "2026-09-30"
    metrics["bvps"].update(share_count_used=50_000, share_basis_date="2026-06-30")
    book.apply(data, DATA)
    assert metrics["bvps"]["share_count_used"] == 100_000
    assert metrics["bvps"]["share_basis_date"] == metrics["pb"]["share_basis_date"]
    assert metrics["pb"]["value"] * metrics["bvps"]["value"] == 20.0


def test_bvps_without_a_market_cap_uses_the_engine_share_count():
    data = payload(market_cap_vnd=None)
    data["rows"][0]["metrics"]["bvps"]["share_count_used"] = 50_000
    assert book.apply(data, DATA) == {"pb": 0, "bvps": 1}
    assert data["rows"][0]["metrics"]["bvps"]["value"] == 20.0


@pytest.mark.parametrize("change", [{"scope": "x"}, {"total_equity_vnd": 1.0}, {"total_equity_vnd": 100_000},
                                    {"period_end": "2026-09-29"}, {"source_url": "http://a"}, {"page": 0}])
def test_invalid_items_are_refused(tmp_path, change):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({**DATA, "items": [{**ITEM, **change}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        book.load(path)


def test_committed_config_loads():
    assert len(book.load(CONFIG)["items"]) >= 39


def test_mixed_periods_are_not_paired():
    data = payload()
    metrics = data["rows"][0]["metrics"]
    metrics["pb"].update(period_end="2026-09-30", value=3.0)
    book.apply(data, DATA)
    assert not metrics["bvps"]["screen_eligible"] and metrics["bvps"]["value"] is None


def test_pb_bvps_mismatch_keeps_existing_reasons():
    for cap in (None, 2_000_000):
        row = payload(market_cap_vnd=cap)["rows"][0]
        pb, bvps = row["metrics"]["pb"], row["metrics"]["bvps"]
        pb.update(period_end="2026-09-30", screen_eligible=False,
                  screen_ineligible_reasons=["PRICE_BASIS_UNPROVEN", "SHARED"])
        bvps.update(period_end="2026-06-30", screen_eligible=False,
                    screen_ineligible_reasons=["BVPS_ONLY", "SHARED"], blocker_reason_codes=["EARLIER_BLOCKER"])
        book.check_pair(row)
        assert bvps["screen_ineligible_reasons"] == [
            "BVPS_ONLY", "SHARED", "PRICE_BASIS_UNPROVEN", "PB_BVPS_BASIS_MISMATCH"]
        assert not bvps["screen_eligible"]
        if cap is not None:
            assert bvps["value"] is None
            assert bvps["blocker_reason_codes"] == ["EARLIER_BLOCKER", "PB_BVPS_BASIS_MISMATCH"]


def test_check_pair_recomputes_coverage_merges_reasons_and_syncs_none_share_date():
    # (4a) coverage and coverage_by_method reflect blocked bvps after check_pair + apply_period_age
    data = {
        **payload(),
        "coverage": {k: (1 if k in ("pb", "bvps") else 0) for k in lvi.COLUMN_KEYS},
        "screen_eligible_coverage": {k: (1 if k in ("pb", "bvps") else 0) for k in lvi.COLUMN_KEYS},
        "coverage_by_method": {"pb:P/B": 1, "bvps:BVPS": 1},
    }
    data["rows"][0]["metrics"]["pb"].update(period_end="2026-09-30", value=2.0, method="P/B")
    data["rows"][0]["metrics"]["bvps"].update(period_end="2026-06-30", value=10.0, method="BVPS")
    book.check_pair(data["rows"][0])
    out = lvi.apply_period_age(data)
    assert out["rows"][0]["metrics"]["bvps"]["value"] is None
    assert out["coverage"]["bvps"] == 0
    assert out["screen_eligible_coverage"]["bvps"] == 0
    assert "bvps:BVPS" not in out["coverage_by_method"]

    # (4b) check_pair merges bvps's own reasons with pb's reasons without duplicates
    row_b = payload()["rows"][0]
    row_b["metrics"]["pb"].update(value=None, screen_eligible=False, screen_ineligible_reasons=["PB_ONLY", "SHARED"])
    row_b["metrics"]["bvps"].update(screen_eligible=False, screen_ineligible_reasons=["BVPS_ONLY", "SHARED"])
    book.check_pair(row_b)
    assert row_b["metrics"]["bvps"]["screen_ineligible_reasons"] == ["BVPS_ONLY", "SHARED", "PB_ONLY"]

    # (4c) book.apply syncs share_basis_date=None from pb so check_pair does not wipe freshly renewed bvps
    data_c = payload()
    metrics_c = data_c["rows"][0]["metrics"]
    metrics_c["pb"]["share_basis_date"] = None
    metrics_c["bvps"].update(share_count_used=50_000, share_basis_date="2026-06-30")
    counts = book.apply(data_c, DATA)
    assert counts == {"pb": 1, "bvps": 1}
    assert metrics_c["bvps"]["value"] == 10.0
    assert metrics_c["bvps"]["share_basis_date"] is None
