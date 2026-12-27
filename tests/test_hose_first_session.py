import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import hose_first_session as hose
from stocklookup_core.decision import valuation_card
from stocklookup_core.evidence import scheduled_venue_transfer as svt

CONFIG = Path(__file__).resolve().parents[1] / "config" / hose.CONFIG
DATA = {**hose.load(CONFIG), "items": {"AAA": [1_000_000, 15_600]}}


def payload(session="2026-12-25", **row):
    return {"status": "AVAILABLE", "session": session, "rows": [
        {"ticker": "AAA", "share_status": "PROVIDER_REPORTED_LAGGED", "metrics": {}, **row}, {"ticker": "BBB", "metrics": {}}]}


def test_committed_table_covers_exactly_the_moving_codes():
    cohort = next(t for t in svt.active_transfers() if t.transfer_id == "HNX_LISTED_SHARES_TO_HOSE_20261228")
    assert set(hose.load(CONFIG)["items"]) == set(cohort.tickers)


def test_unpriced_code_gets_the_reference_price_outside_the_screens():
    data = payload()
    assert hose.apply(data, DATA) == {"marked": 1, "priced": 1}
    row = data["rows"][0]
    assert row["price_vnd"] == 15_600 and row["market_cap_vnd"] == 15_600_000_000
    row["metrics"]["pb"] = {"value": 1.0, "screen_eligible": True}
    hose.keep_out_of_screens(data)
    assert row["metrics"]["pb"]["screen_eligible"] is False
    text = valuation_card.render_block(row, "2026-12-25")
    assert ("Nguồn dữ liệu chưa có giá khớp lệnh. Định giá tạm dùng giá tham chiếu "
            "15.600 đồng do HOSE công bố cho ngày 28/12/2026.") in text
    assert "sàn 14.550, trần 16.650" in text
    assert "price_vnd" not in data["rows"][1]


@pytest.mark.parametrize("row", [{"price_vnd": 15_000.0, "market_cap_vnd": 1.5e10}, {"review_hold": {"x": 1}},
                                 {"share_status": "PROVIDER_REPORTED_STALE"}])
def test_traded_or_questioned_codes_are_only_marked(row):
    data = payload(**row)
    assert hose.apply(data, DATA) == {"marked": 1, "priced": 0}
    assert data["rows"][0].get("price_vnd") == row.get("price_vnd")


def test_the_note_ends_after_the_first_session_and_the_price_after_the_window():
    assert hose.apply(payload("2026-12-28"), DATA) == {"marked": 1, "priced": 1}
    later = payload("2026-12-29")
    assert hose.apply(later, DATA) == {"marked": 0, "priced": 1}
    later["rows"][0]["metrics"]["pb"] = {"value": 1.0}
    assert "15.600 đồng do HOSE công bố cho ngày 28/12/2026." in valuation_card.render_block(later["rows"][0], later["session"])
    for session in ("2026-12-24", "2027-01-04"):
        data = payload(session)
        before = copy.deepcopy(data)
        assert hose.apply(data, DATA) == {"marked": 0, "priced": 0} and data == before


def test_unindexed_close_keeps_ratios_missing_after_first_session():
    text = valuation_card.render_block({}, "2026-12-29", fallback_close=32700)
    assert "Giá đóng cửa ngày 29/12/2026: 32.700 đồng." in text
    assert text.count("Chưa có") == 2


@pytest.mark.parametrize("reference,expected", [(1_100, (1_030, 1_170)), (9_400, (8_750, 10_050)), (10_000, (9_300, 10_700)),
                                                (47_000, (43_750, 50_200)), (260_000, (241_800, 278_200))])
def test_price_range_uses_the_exchange_steps(reference, expected):
    assert hose.price_range(reference) == expected


@pytest.mark.parametrize("price,traded,expected", [
    (16_650.0, None, "Giá đóng cửa bằng giá trần."), (14_550.0, "2026-12-28", "Giá đóng cửa bằng giá sàn."),
    (16_650.0, "2026-12-23", None), (16_000.0, None, None)])
def test_first_session_close_at_a_limit_is_named(price, traded, expected):
    data = payload("2026-12-28", price_vnd=price, market_cap_vnd=1.6e10,
                   metrics={"pb": {"value": 1.0, "last_trade_session": traded}})
    hose.apply(data, DATA)
    text = valuation_card.render_block(data["rows"][0], "2026-12-28")
    assert "sàn 14.550, trần 16.650" in text
    assert expected in text if expected else "Giá đóng cửa bằng" not in text


@pytest.mark.parametrize("change", [{"items": {"AAA": [1, 15_600]}}, {"items": {"AAA": [1_000_000, 1.5]}}, {"band": 0.1},
                                    {"show_until": "2026-12-27"}, {"source_url": "http://a"}])
def test_invalid_tables_are_refused(tmp_path, change):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({**DATA, **change}), encoding="utf-8")
    with pytest.raises(ValueError):
        hose.load(path)
