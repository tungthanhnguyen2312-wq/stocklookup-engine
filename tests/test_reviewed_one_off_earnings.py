import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import reviewed_one_off_earnings as reviewed
from stocklookup_core.decision.private_owner_surface import render_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / reviewed.CONFIG
SESSION = "2026-12-22"


def write_config(tmp_path, items):
    path = tmp_path / "config" / reviewed.CONFIG
    path.parent.mkdir(exist_ok=True)
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["items"] = items
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("key,value", [
    ("amount_vnd", 0), ("amount_vnd", True), ("amount_vnd", 1.5),
    ("period_start", "2026-1-01"), ("period_end", "2025-12-31"),
    ("published_date", "2026-09-01"), ("source_url", "http://example.com"),
    ("source_sha256", "x" * 64), ("effect", "OTHER"), ("extra", 0),
    ("pbt_period_vnd", True), ("page", 0),
])
def test_loader_rejects(tmp_path, key, value):
    item = reviewed.load_reviewed_one_off_items(CONFIG)[0]
    item[key] = value
    with pytest.raises(ValueError):
        reviewed.load_reviewed_one_off_items(write_config(tmp_path, [item]))


def test_duplicate_and_missing(tmp_path):
    item = reviewed.load_reviewed_one_off_items(CONFIG)[0]
    with pytest.raises(ValueError):
        reviewed.load_reviewed_one_off_items(write_config(tmp_path, [item, item]))
    del item["page"]
    with pytest.raises(ValueError):
        reviewed.load_reviewed_one_off_items(write_config(tmp_path, [item]))


def test_kdh_and_lookahead():
    items = reviewed.load_reviewed_one_off_items(CONFIG)
    assert reviewed.one_off_summary(items, "KDH", "2026-10-29") == []
    group, = reviewed.one_off_summary(items, "KDH", "2026-10-30")
    assert round(group["gain_share_of_pbt"] * 100, 1) == 97.3
    assert reviewed.inside_ttm(group, "2026-Q3")
    assert reviewed.inside_ttm(group, "2026-Q4")
    assert not reviewed.inside_ttm(group, "2026-Q2")
    assert not reviewed.inside_ttm(group, "2027-Q1")


def test_pdr_periods_separate():
    items = reviewed.load_reviewed_one_off_items(CONFIG)
    pdr = [r for r in items if r["ticker"] == "PDR" and r["period_start"] == "2026-07-01"]
    nine_month = dict(pdr[0], period_start="2026-01-01", amount_vnd=100)
    groups = reviewed.one_off_summary(pdr + [nine_month], "PDR", SESSION)
    assert len(groups) == 2
    assert groups[0]["gains_total_vnd"] == 100
    assert groups[1]["gains_total_vnd"] == 709107318272
    assert groups[1]["losses_total_vnd"] == 174170000000


def payload():
    metrics = {name: dict(value=10, provider="AlgolabOwner" if i % 2 else "VietstockOwner",
                          reporting_period="2026-Q3", screen_eligible=True)
               for i, name in enumerate(lvi.TTM_EARNINGS_COLUMNS)}
    return dict(status="AVAILABLE", session=SESSION, rows=[dict(ticker="KDH", metrics=metrics)])


@pytest.mark.parametrize("amount,pbt,blocked", [(25,100,True), (24,100,False), (25,-100,False), (25,0,False)])
def test_overlay_threshold(tmp_path, amount, pbt, blocked):
    item = dict(reviewed.load_reviewed_one_off_items(CONFIG)[0], amount_vnd=amount, pbt_period_vnd=pbt)
    write_config(tmp_path, [item])
    out = lvi.apply_reviewed_one_off_earnings(payload(), repo_root=tmp_path)
    row = out["rows"][0]
    for name in lvi.TTM_EARNINGS_COLUMNS:
        cell = row["metrics"][name]
        assert cell["value"] == 10
        assert cell["screen_eligible"] is not blocked
        assert (lvi.EQ_REVIEWED_ONE_OFF in cell.get("screen_ineligible_reasons", [])) is blocked
        assert out["screen_eligible_coverage"][name] == int(not blocked)
    group, = row["earnings_quality"]["reviewed_one_off_items"]
    assert group["gain_share_of_pbt"] == (amount / pbt if pbt > 0 else None)
    assert out["earnings_quality_overlay"]["reviewed_one_off_items"]["cells_flagged"] == 4 * blocked


def test_overlay_outside_window_and_invalid_config(tmp_path):
    write_config(tmp_path, reviewed.load_reviewed_one_off_items(CONFIG))
    source = payload()
    source["rows"][0]["metrics"]["pe_ttm"]["reporting_period"] = "2026-Q2"
    out = lvi.apply_reviewed_one_off_earnings(source, repo_root=tmp_path)
    assert out["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"]
    (tmp_path / "config" / reviewed.CONFIG).write_text("{", encoding="utf-8")
    out = lvi.apply_reviewed_one_off_earnings(source, repo_root=tmp_path)
    assert out["earnings_quality_overlay"]["reviewed_one_off_items"]["status"] == "NOT_APPLIED"
    assert out["earnings_quality_overlay"]["reviewed_one_off_items"]["reason"]
    assert out["rows"] == source["rows"]


def test_html_escaping():
    group, = reviewed.one_off_summary(reviewed.load_reviewed_one_off_items(CONFIG), "KDH", SESSION)
    group = copy.deepcopy(group)
    group["items"][0]["label_vi"] = '<script>alert("bad")</script>'
    group["items"][0]["source_url"] = "javascript:alert(1)"
    html = render_reviewed_one_off_block([group])
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "javascript:" not in html
    assert "97,3%" in html


def test_ratio_above_one_and_period_names_read_in_vietnamese():
    from stocklookup_core.decision.reviewed_one_off_earnings import period_label

    items = reviewed.load_reviewed_one_off_items(CONFIG)
    html = render_reviewed_one_off_block(reviewed.one_off_summary(items, "PDR", "2026-12-22"))
    assert "Quý 3/2026" in html and "gấp 4,5 lần lợi nhuận trước thuế" in html
    assert "chi phí, lỗ một lần 174,2 tỷ đồng" in html
    assert period_label("2026-01-01", "2026-09-30") == "9 tháng đầu năm 2026"
    assert period_label("2026-02-01", "2026-04-30") == "01/02/2026 đến 30/04/2026"
