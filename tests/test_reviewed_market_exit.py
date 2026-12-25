import json
from pathlib import Path

import pytest

from stocklookup_core.decision import filing_warnings, market_exit

ROOT = Path(__file__).resolve().parents[1]
ITEM = {"ticker": "AAA", "exchange": "HOSE", "effective_date": "2026-02-10", "notice_date": "2026-02-01", "source": "PRESS",
        "source_url": "https://a.vn/x?a=1&b=2"}


def load(tmp_path, *items):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({"contract_version": "reviewed_market_exits/v1", "policy": "x", "items": list(items)}),
                    encoding="utf-8")
    return market_exit.load(path)


def test_repository_rows_are_valid_and_warn():
    items = market_exit.load(ROOT / "config" / market_exit.CONFIG)
    # A confirmed exit may be recorded before its day; on the last recorded day every row warns.
    found = filing_warnings.collect(ROOT, max(item["effective_date"] for item in items))
    assert "KPF" not in market_exit.visible(items, "2026-12-28")
    for item in items:
        assert found[item["ticker"]][0] == {"severe": True, "text": market_exit.text(item)}


@pytest.mark.parametrize("change", [{"ticker": "AA"}, {"exchange": "NYSE"}, {"source": "BLOG"}, {"source_url": "http://a.vn"},
                                    {"notice_date": "2026-02-11"}, {"effective_date": "10/02/2026"}, {"extra": 1}])
def test_bad_rows_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        load(tmp_path, ITEM | change)


def test_shown_from_the_effective_day_only(tmp_path):
    items = load(tmp_path, ITEM)
    assert market_exit.visible(items, "2026-02-09") == {}
    block = market_exit.render_block(market_exit.visible(items, "2026-02-10")["AAA"])
    assert "HOSE từ ngày 10/02/2026" in block and "số cũ" in block and "a=1&amp;b=2" in block
    with pytest.raises(ValueError):
        load(tmp_path, ITEM, ITEM)


def test_depository_notice_is_not_called_the_last_trading_day():
    line = market_exit.text(ITEM | {"source": "VSDC"})
    assert "đã rời HOSE" in line and "VSDC hủy đăng ký chứng khoán từ ngày 10/02/2026" in line and "hủy giao dịch" not in line
