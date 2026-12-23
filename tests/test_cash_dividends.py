import json

import pytest

from stocklookup_core.decision import cash_dividends as cd

URL = "https://vsdc.vn/vi/ad/1"


def item(ticker="AAA", cash=1000, record="2026-06-01", pay="2026-06-20", notice="2026-05-15"):
    return {"ticker": ticker, "cash_vnd": cash, "record_date": record, "payment_date": pay,
            "notice_date": notice, "source_url": URL, "source_sha256": "a" * 64}


def data(items, events=(), start="2025-12-01"):
    return {"contract_version": "vsdc_cash_dividends/v1", "policy": "x", "covers_from": start,
            "covers_to": "2026-12-23", "items": list(items), "share_events": list(events)}


def loaded(tmp_path, value):
    path = tmp_path / cd.CONFIG
    path.write_text(json.dumps(value), encoding="utf-8")
    return cd.load(path)


def row(ticker="AAA", price=20000.0, eps=4000.0):
    return {"ticker": ticker, "price_vnd": price, "metrics": {"eps_ttm": {"value": eps}}}


def test_window_yield_and_payout(tmp_path):
    d = loaded(tmp_path, data([item(), item(record="2026-11-01", cash=500.5), item(record="2025-12-23"),
                               item(record="2027-01-04", notice="2026-12-20")]))
    s = cd.summaries(d, "2026-12-23", [row()])["AAA"]
    assert [i["record_date"] for i in s["items"]] == ["2026-11-01", "2026-06-01"]
    assert s["yield"] == pytest.approx(1500.5 / 20000) and s["payout"] == pytest.approx(1500.5 / 4000)
    html = cd.render_block(s)
    assert "(2 đợt)" in html and "7,5% giá hiện tại" in html and "500,5 đồng" in html
    assert "AAA" in cd.render_table({"AAA": s})


def test_notice_published_after_the_session_is_not_used(tmp_path):
    d = loaded(tmp_path, data([item(record="2026-06-01", notice="2026-05-15")]))
    assert cd.summaries(d, "2026-05-14", []) == {}


def test_short_coverage_shows_nothing(tmp_path):
    d = loaded(tmp_path, data([item()], start="2026-02-01"))
    assert cd.summaries(d, "2026-12-23", [row()]) == {}


def test_later_free_shares_dilute_the_total(tmp_path):
    event = {"ticker": "AAA", "record_date": "2026-08-01", "new_per_old": 0.25, "source_url": URL}
    s = cd.summaries(loaded(tmp_path, data([item()], [event])), "2026-12-23", [row()])["AAA"]
    assert s["total_vnd"] == pytest.approx(800) and "quy về số cổ phiếu" in cd.render_block(s)
    before = dict(event, record_date="2026-06-01")
    assert cd.summaries(loaded(tmp_path, data([item()], [before])), "2026-12-23", [row()])["AAA"]["total_vnd"] == 1000


def test_unreadable_free_share_ratio_blocks_the_yield(tmp_path):
    event = {"ticker": "AAA", "record_date": "2026-08-01", "new_per_old": None, "source_url": URL}
    s = cd.summaries(loaded(tmp_path, data([item()], [event])), "2026-12-23", [row()])["AAA"]
    assert s["yield"] is None and s["payout"] is None and "không tính tỷ suất" in cd.render_block(s)
    assert cd.render_table({"AAA": s}) == ""


def test_payout_above_profit_is_said(tmp_path):
    s = cd.summaries(loaded(tmp_path, data([item(cash=5000)])), "2026-12-23", [row()])["AAA"]
    assert "Trả nhiều hơn số lãi" in cd.render_block(s)
    loss = cd.summaries(loaded(tmp_path, data([item()])), "2026-12-23", [row(eps=-10.0)])["AAA"]
    assert loss["payout"] is None and loss["yield"] == pytest.approx(.05)


@pytest.mark.parametrize("change", [{"cash_vnd": 0}, {"cash_vnd": True}, {"source_url": "http://x"},
                                    {"record_date": "2026-13-01"}, {"ticker": "AAAA"}])
def test_bad_rows_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        loaded(tmp_path, data([dict(item(), **change)]))


def test_shipped_notices_load_and_match_what_the_owner_would_read():
    from pathlib import Path
    d = cd.load(Path(__file__).parents[1] / "config" / cd.CONFIG)
    result = cd.summaries(d, "2026-12-23", [row("VNM", 60000.0, 4000.0)])
    assert [i["cash_vnd"] for i in result["VNM"]["items"]] == [1500, 2500, 1850]
    assert [i["cash_vnd"] for i in result["DGC"]["items"]] == [8000, 3000]  # total of its two parts, once
    assert "SVC" in result and all(i["cash_vnd"] != 350 for i in result["SVC"]["items"])  # cancelled record date
    assert len(result) > 700
