import json
from pathlib import Path

import pytest

from stocklookup_core.decision import year_end_outlook as outlook

CONFIG = Path(__file__).resolve().parents[1] / "config" / outlook.CONFIG
B = 10**9


def item(**changes):
    return {"ticker": "AAA", "kind": "ESTIMATE", "scope": "CONSOLIDATED", "pbt_vnd": 1_000 * B,
            "other_pbt_vnd": 800 * B, "other_url": "https://a.vn/q3.pdf", "statement_date": "2026-12-10",
            "source": "ISSUER", "source_url": "https://a.vn/tin", "source_sha256": None} | changes


def load(tmp_path, *items):
    path = tmp_path / "o.json"
    path.write_text(json.dumps({"contract_version": "reviewed_year_end_outlook/v1", "policy": "x", "year": 2026,
                                "show_until": "2027-02-15", "items": list(items)}), encoding="utf-8")
    return outlook.load(path)


def text(tmp_path, **changes):
    return outlook.render_block(outlook.visible(load(tmp_path, item(**changes)), "2026-12-23"), "AAA", 2026)


def test_repository_rows_are_valid_and_visible():
    data = outlook.load(CONFIG)
    assert len(outlook.visible(data, "2026-12-23")) == len(data["items"]) > 0


@pytest.mark.parametrize("change", [
    {"pbt_vnd": 0}, {"pbt_vnd": 1.5}, {"scope": "X"}, {"kind": "PLAN"}, {"source": "BLOG"}, {"extra": 1},
    {"source_url": "http://a.vn"}, {"other_url": None}, {"other_pbt_vnd": None}, {"statement_date": "2025-12-10"},
    {"source": "RESOLUTION"}, {"source_sha256": "a"}])
def test_bad_rows_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        load(tmp_path, item(**change))


def test_same_ticker_only_once_per_kind(tmp_path):
    with pytest.raises(ValueError):
        load(tmp_path, item(), item())
    assert len(load(tmp_path, item(), item(kind="REVISION", other_url=None))["items"]) == 2


def test_nothing_from_the_future_or_after_the_window(tmp_path):
    data = load(tmp_path, item())
    assert outlook.visible(data, "2026-12-09") == [] == outlook.visible(data, "2027-02-16")
    assert len(outlook.visible(data, "2026-12-10")) == 1


def test_estimate_text(tmp_path):
    assert "quý 4 còn khoảng 200 tỷ đồng" in text(tmp_path)
    assert "bằng hoặc cao hơn" in text(tmp_path, other_pbt_vnd=1_100 * B)
    unstated = text(tmp_path, scope="UNSTATED")
    assert "không trừ ra quý 4" in unstated and "còn khoảng" not in unstated
    assert "9 tháng" not in text(tmp_path, other_pbt_vnd=None, other_url=None)


def test_revision_text_and_table(tmp_path):
    down = text(tmp_path, kind="REVISION", other_pbt_vnd=2_000 * B, other_url=None)
    assert "được hạ từ 2,0 nghìn tỷ đồng xuống 1,0 nghìn tỷ đồng (50%)" in down and "chưa kiểm toán" not in down
    assert "được nâng từ 800 tỷ đồng lên" in text(tmp_path, kind="REVISION", other_url=None)
    assert "được điều chỉnh thành" in text(tmp_path, kind="REVISION", other_pbt_vnd=None, other_url=None)
    table = outlook.render_table(outlook.visible(load(tmp_path, item()), "2026-12-23"), 2026)
    assert "1 công ty đã nói số ước, 0 công ty đổi kế hoạch" in table
    assert outlook.render_table([], 2026) == "" == outlook.render_block([], "AAA", 2026)
