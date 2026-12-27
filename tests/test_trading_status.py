import copy
import json
import re
from pathlib import Path

import pytest

from _reviewed_blocks import reviewed_blocks
from stocklookup_core.decision import filing_warnings, market_exit, trading_status
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / trading_status.CONFIG

STATUS = {
    "kind": "RESTRICTED",
    "decision_number": "782/QĐ-SGDHCM",
    "decision_date": "2026-10-14",
    "reason_vi": "chậm nộp báo cáo soát xét bán niên 2026 quá 45 ngày",
}
ITEM = {
    "ticker": "AAA",
    "exchange": "HOSE",
    "notice_number": "1756/SGDHCM-NY",
    "notice_date": "2026-10-21",
    "source_url": "https://a.vn/notice.pdf?a=1&b=2",
    "lifted_date": None,
    "statuses": [STATUS],
}


def _write_config(tmp_path, *items, contract_version="reviewed_trading_status/v1", policy="Private display only."):
    path = tmp_path / trading_status.CONFIG
    payload = {"contract_version": contract_version, "policy": policy, "items": list(items)}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _load(tmp_path, *items):
    return trading_status.load(_write_config(tmp_path, *items))


def _mounted_blocks(tmp_path, repo_root, session):
    site = tmp_path / f"site-{session}"
    (site / "assets/js").mkdir(parents=True, exist_ok=True)
    (site / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    _mount_reviewed_one_off_block(site, {"session": session, "rows": []}, repo_root=repo_root)
    return reviewed_blocks(site)


def test_moved_suspensions_and_validated_closes(tmp_path, monkeypatch):
    from stocklookup_core.decision import price_position_card

    def load(root, session, *, trades):
        trades.update({"CAP": {session: 32.7}, "ECI": {session: 10}, "HBS": {"2026-12-28": 12}})
        return {}

    monkeypatch.setattr(price_position_card, "load", load)
    blocks = _mounted_blocks(tmp_path, ROOT, "2026-12-29")
    for ticker in ("BNA", "GKM"):
        html = blocks[ticker]
        assert html.count("Cổ phiếu đang bị đình chỉ giao dịch theo thông báo của HNX") == 1
        assert "HOSE bắt đầu tính" not in html and "Phiên đầu tại HOSE" not in html
    for ticker in ("ECI", "HBS"):
        assert "data-trading-status" not in blocks[ticker]
    assert "Giá đóng cửa ngày 29/12/2026: 10.000 đồng." in blocks["ECI"]
    assert "Giá đóng cửa ngày" not in blocks["HBS"]
    assert "Giá đóng cửa ngày 29/12/2026: 32.700 đồng." in blocks["CAP"]


def test_repository_rows_are_valid_and_in_summary_list():
    items = trading_status.load(CONFIG)
    assert {item["ticker"] for item in items} >= {"ABS", "BNA", "ECI", "FID", "GKM", "TTF"}
    assert set(trading_status.visible(items, "2026-08-19")) == {"ABS", "VE3"}
    shown = trading_status.visible(items, "2026-12-23")
    assert "TTF" in shown

    found = filing_warnings.collect(ROOT, "2026-12-23")
    for ticker, item in shown.items():
        block = trading_status.render_block(item)
        assert "data-trading-status" in block
        assert "Theo thông báo ngày " in block
        assert "Tình trạng có thể đã thay đổi sau ngày thông báo." in block
        assert not re.search(r"\b(mua|khuyến nghị|buy|sell)\b", block, re.IGNORECASE)
        assert {"severe": trading_status.is_severe(item), "text": trading_status.text(item)} in found[ticker]


@pytest.mark.parametrize("change", [
    {"ticker": "AA"},
    {"ticker": "aaa"},
    {"exchange": "NYSE"},
    {"notice_number": " "},
    {"notice_date": "21/10/2026"},
    {"source_url": "http://a.vn/notice.pdf"},
    {"source_url": "https://a.vn/bad url.pdf"},
    {"lifted_date": "2026-10-20"},
    {"lifted_date": "22/10/2026"},
    {"statuses": []},
    {"extra": 1},
])
def test_bad_items_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        _load(tmp_path, ITEM | change)


@pytest.mark.parametrize("status_change", [
    {"kind": "DELISTED"},
    {"decision_number": ""},
    {"decision_date": "2026-10-22"},
    {"decision_date": "14/10/2026"},
    {"reason_vi": ""},
    {"reason_vi": "   "},
    {"reason_vi": 123},
    {"extra": 1},
])
def test_bad_status_entries_are_refused(tmp_path, status_change):
    bad = copy.deepcopy(ITEM)
    bad["statuses"] = [STATUS | status_change]
    with pytest.raises(ValueError):
        _load(tmp_path, bad)


def test_duplicate_ticker_duplicate_kind_and_bad_contract_are_refused(tmp_path):
    with pytest.raises(ValueError):
        _load(tmp_path, ITEM, ITEM)
    dup_kind = copy.deepcopy(ITEM)
    dup_kind["statuses"] = [STATUS, STATUS | {"decision_number": "783/QĐ-SGDHCM"}]
    with pytest.raises(ValueError):
        _load(tmp_path, dup_kind)
    with pytest.raises(ValueError):
        trading_status.load(_write_config(tmp_path, ITEM, contract_version="reviewed_trading_status/v2"))
    with pytest.raises(ValueError):
        trading_status.load(_write_config(tmp_path, ITEM, policy="  "))
    raw = tmp_path / "dup_key.json"
    raw.write_text('{"contract_version":"reviewed_trading_status/v1","contract_version":"reviewed_trading_status/v1","policy":"x","items":[]}', encoding="utf-8")
    with pytest.raises(ValueError):
        trading_status.load(raw)


def test_severity_ordering_and_null_reason(tmp_path):
    reversed_statuses = [
        {"kind": "WARNED", "decision_number": "1/QĐ", "decision_date": "2026-01-01", "reason_vi": "lý do cảnh báo"},
        {"kind": "CONTROLLED", "decision_number": "2/QĐ", "decision_date": "2026-02-01", "reason_vi": "lý do kiểm soát"},
        {"kind": "DELISTING_NOTICE", "decision_number": "3/TB", "decision_date": "2026-03-01", "reason_vi": "lý do lưu ý hủy niêm yết"},
        {"kind": "RESTRICTED", "decision_number": "4/QĐ", "decision_date": "2026-04-01", "reason_vi": None},
        {"kind": "SUSPENDED", "decision_number": "5/QĐ", "decision_date": "2026-05-01", "reason_vi": "lý do đình chỉ"},
    ]
    item = _load(tmp_path, ITEM | {"statuses": reversed_statuses})[0]
    assert [s["kind"] for s in trading_status.ordered_statuses(item)] == list(trading_status.ORDER)
    line = trading_status.text(item)
    assert line.startswith("Cổ phiếu bị đình chỉ giao dịch trên HOSE")
    assert "Theo thông báo ngày 21/10/2026" in line
    block = trading_status.render_block(item)
    positions = [
        block.index("Đình chỉ giao dịch"),
        block.index("Hạn chế giao dịch"),
        block.index("Lưu ý khả năng hủy niêm yết bắt buộc"),
        block.index("Diện kiểm soát"),
        block.index("Diện cảnh báo"),
    ]
    assert positions == sorted(positions)
    assert "thông báo không nêu lý do." in block
    assert trading_status.render_block(None) == ""

    ttf = trading_status.visible(trading_status.load(CONFIG), "2026-10-21")["TTF"]
    assert [s["kind"] for s in trading_status.ordered_statuses(ttf)] == ["RESTRICTED", "DELISTING_NOTICE", "WARNED"]
    ttf_block = trading_status.render_block(ttf)
    assert "Cổ phiếu bị hạn chế giao dịch trên HOSE." in ttf_block
    assert ttf_block.count("thông báo không nêu lý do.") == 2


def test_session_before_notice_and_lifted_date(tmp_path):
    omitted_lifted = {k: v for k, v in ITEM.items() if k != "lifted_date"}
    loaded_open = _load(tmp_path, omitted_lifted)
    assert trading_status.visible(loaded_open, "2026-10-20") == {}
    assert "AAA" in trading_status.visible(loaded_open, "2026-10-21")
    assert "AAA" in trading_status.visible(loaded_open, "2027-01-01")

    loaded_lifted = _load(tmp_path, ITEM | {"lifted_date": "2026-11-01"})
    assert trading_status.visible(loaded_lifted, "2026-10-20") == {}
    assert "AAA" in trading_status.visible(loaded_lifted, "2026-10-21")
    assert "AAA" in trading_status.visible(loaded_lifted, "2026-10-31")
    assert trading_status.visible(loaded_lifted, "2026-11-01") == {}
    assert trading_status.visible(loaded_lifted, "2026-11-02") == {}


def test_html_escaping(tmp_path):
    evil = ITEM | {
        "notice_number": '1<script>"&',
        "source_url": "https://a.vn/doc.pdf?a=1&b=2",
        "statuses": [{
            "kind": "WARNED",
            "decision_number": "2<b>&'\"</b>",
            "decision_date": "2026-10-20",
            "reason_vi": '<img src=x onerror="alert(1)"> & kiểm tra',
        }],
    }
    block = trading_status.render_block(_load(tmp_path, evil)[0])
    assert "<script>" not in block and "<img" not in block and "<b>" not in block
    assert "1&lt;script&gt;&quot;&amp;" in block
    assert "2&lt;b&gt;&amp;&#x27;&quot;&lt;/b&gt;" in block
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt; &amp; kiểm tra" in block
    assert "doc.pdf?a=1&amp;b=2" in block


def test_market_exit_takes_precedence_and_summary_severity(tmp_path):
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    (repo / "config" / market_exit.CONFIG).write_text(json.dumps({
        "contract_version": "reviewed_market_exits/v1",
        "policy": "Private display only.",
        "items": [{
            "ticker": "AAA",
            "exchange": "HOSE",
            "effective_date": "2026-11-10",
            "notice_date": "2026-11-01",
            "source": "EXCHANGE",
            "source_url": "https://a.vn/exit.pdf",
        }],
    }), encoding="utf-8")
    (repo / "config" / trading_status.CONFIG).write_text(json.dumps({
        "contract_version": "reviewed_trading_status/v1",
        "policy": "Private display only.",
        "items": [
            ITEM,
            ITEM | {
                "ticker": "BBB",
                "lifted_date": "2026-11-05",
                "statuses": [{
                    "kind": "CONTROLLED",
                    "decision_number": "10/QĐ",
                    "decision_date": "2026-10-20",
                    "reason_vi": "kiểm toán ngoại trừ hai năm",
                }],
            },
            ITEM | {
                "ticker": "CCC",
                "statuses": [{
                    "kind": "WARNED",
                    "decision_number": "11/QĐ",
                    "decision_date": "2026-10-20",
                    "reason_vi": "chậm nộp báo cáo",
                }],
            },
            ITEM | {
                "ticker": "DDD",
                "statuses": [{
                    "kind": "DELISTING_NOTICE",
                    "decision_number": "12/TB",
                    "decision_date": "2026-10-20",
                    "reason_vi": "lưu ý khả năng hủy niêm yết bắt buộc",
                }],
            },
        ],
    }, ensure_ascii=False), encoding="utf-8")

    # Before market exit effective_date: AAA shows trading status card and severe warning.
    before_blocks = _mounted_blocks(tmp_path, repo, "2026-11-01")
    assert "data-trading-status" in before_blocks["AAA"] and "data-market-exit" not in before_blocks["AAA"]
    assert "data-trading-status" in before_blocks["BBB"]
    before_warnings = filing_warnings.collect(repo, "2026-11-01")
    assert before_warnings["AAA"] == [{"severe": True, "text": trading_status.text(ITEM)}]
    assert before_warnings["BBB"][0]["severe"] is False
    assert before_warnings["CCC"][0]["severe"] is False
    assert before_warnings["DDD"][0]["severe"] is True

    # On market exit effective_date (and after BBB lifted_date):
    # AAA shows market exit card ONLY; BBB is lifted; CCC stays non-severe; DDD stays severe.
    after_blocks = _mounted_blocks(tmp_path, repo, "2026-11-10")
    assert "data-market-exit" in after_blocks["AAA"] and "data-trading-status" not in after_blocks["AAA"]
    assert "BBB" not in after_blocks
    assert "data-trading-status" in after_blocks["CCC"]
    after_warnings = filing_warnings.collect(repo, "2026-11-10")
    assert len(after_warnings["AAA"]) == 1 and "hủy giao dịch" in after_warnings["AAA"][0]["text"]
    assert "BBB" not in after_warnings
    assert after_warnings["CCC"][0]["severe"] is False
    assert after_warnings["DDD"][0]["severe"] is True

    # Real repository mount: TTF mounts trading status card ahead of lower-priority cards.
    real_blocks = _mounted_blocks(tmp_path, ROOT, "2026-12-23")
    for ticker in ("ABS", "BNA", "ECI", "FID", "GKM", "TTF"):
        assert "data-trading-status" in real_blocks[ticker]
    if "Ý kiến kiểm toán" in real_blocks["TTF"]:
        assert real_blocks["TTF"].index("data-trading-status") < real_blocks["TTF"].index("Ý kiến kiểm toán")
