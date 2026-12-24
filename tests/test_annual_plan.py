import json
from pathlib import Path

import pytest

from stocklookup_core.decision import annual_plan as plan

CONFIG = Path(__file__).resolve().parents[1] / "config" / plan.CONFIG


def item(**changes):
    row = {"ticker": "AAA", "scope": "CONSOLIDATED", "profit": "PBT", "plan_low_vnd": 1_000 * 10**9,
           "plan_high_vnd": 1_000 * 10**9, "actual_9m_vnd": 800 * 10**9, "resolution": "01/NQ",
           "resolution_date": "2026-04-20", "adjusted": False, "plan_url": "https://a.vn/p.pdf",
           "plan_sha256": "a" * 64, "actual_published_date": "2026-10-30", "actual_url": "https://a.vn/r.pdf",
           "actual_sha256": "b" * 64}
    return row | changes


def data(*items):
    return {"contract_version": "reviewed_annual_plan/v1", "policy": "x", "year": 2026,
            "show_until": "2027-03-31", "items": list(items)}


def load(tmp_path, *items):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(data(*items)), encoding="utf-8")
    return plan.load(path)


def test_repository_rows_are_valid_and_visible():
    loaded = plan.load(CONFIG)
    assert len(plan.progress(loaded, "2026-12-22")) == len(loaded["items"]) > 0


@pytest.mark.parametrize("change", [
    {"plan_low_vnd": 0}, {"plan_low_vnd": 2 * 10**12}, {"actual_9m_vnd": 1.5}, {"scope": "X"}, {"profit": "NET"},
    {"plan_url": "http://a.vn/p.pdf"}, {"actual_sha256": "b"}, {"resolution_date": "2025-04-20"},
    {"resolution": " "}, {"adjusted": "no"}, {"extra": 1}])
def test_bad_rows_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        load(tmp_path, item(**change))


def test_duplicate_ticker_is_refused(tmp_path):
    with pytest.raises(ValueError):
        load(tmp_path, item(), item())


def test_nothing_from_the_future_or_after_the_window(tmp_path):
    loaded = load(tmp_path, item())
    assert plan.progress(loaded, "2026-10-29") == []
    assert len(plan.progress(loaded, "2026-10-30")) == 1
    assert plan.progress(loaded, "2027-04-01") == []


def test_text_for_normal_two_target_loss_and_adjusted(tmp_path):
    rows = plan.progress(load(
        tmp_path, item(), item(ticker="BBB", plan_high_vnd=1_600 * 10**9), item(ticker="CCC", actual_9m_vnd=-5 * 10**9),
        item(ticker="DDD", actual_9m_vnd=1_100 * 10**9, profit="PAT", scope="PARENT", adjusted=True)), "2026-12-22")
    assert [row[1]["ticker"] for row in rows] == ["CCC", "AAA", "BBB", "DDD"]
    text = {row[1]["ticker"]: plan.render_block(rows, row[1]["ticker"], 2026) for row in rows}
    assert "đạt 800 tỷ đồng, bằng 80% kế hoạch cả năm (1,0 nghìn tỷ đồng)" in text["AAA"]
    assert "bằng 50% đến 80% kế hoạch cả năm (1,0 nghìn tỷ đồng đến 1,6 nghìn tỷ đồng)" in text["BBB"]
    assert "âm 5,0 tỷ đồng" in text["CCC"] and "%" not in text["CCC"].split("<p>")[1]
    assert "sau thuế công ty mẹ" in text["DDD"] and "đã được điều chỉnh" in text["DDD"]
    table = plan.render_table(rows, 2026)
    assert "4 công ty: 1 đã vượt kế hoạch, 1 chưa được một nửa" in table
    assert plan.render_block(rows, "ZZZ", 2026) == "" and plan.render_table([], 2026) == ""


def test_the_shipped_plans_load_and_show_a_card():
    from pathlib import Path

    from stocklookup_core.decision import annual_plan

    data = annual_plan.load(Path(__file__).resolve().parents[1] / "config" / annual_plan.CONFIG)
    rows = annual_plan.progress(data, data["show_until"])
    assert rows and len(rows) == len(data["items"])
    assert all(annual_plan.render_block(rows, item["ticker"], data["year"]) for _, item in rows)
