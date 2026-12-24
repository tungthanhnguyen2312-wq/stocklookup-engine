"""Findings printed in quarterly statements, shown on the private company page and Explore list."""
import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import clean_value_list as clean
from stocklookup_core.decision import reviewed_statement_findings as findings

CONFIG = Path(__file__).resolve().parents[1] / "config" / findings.CONFIG
ITEM = {"ticker": "AAA", "period_end": "2026-09-30", "available_from": "2026-10-30",
        "source_url": "https://example.com/a.pdf", "source_sha256": "a" * 64,
        "points": [{"text": "Phải thu tăng 53% trong khi doanh thu giảm 12% <b>", "page": 3}]}


def write(tmp_path, item):
    path = tmp_path / findings.CONFIG
    path.write_text(json.dumps({"contract_version": "reviewed_statement_findings/v1", "policy": "x",
                                "items": [item]}), encoding="utf-8")
    return path


def test_shipped_config_loads():
    for item in findings.load(CONFIG):
        assert len(item["points"]) <= 3 and all(len(p["text"]) <= 260 for p in item["points"])


def test_block_escapes_text_and_links_to_the_page(tmp_path):
    items = findings.load(write(tmp_path, ITEM))
    html = findings.render_block(findings.by_ticker(items, "2026-12-23")["AAA"])
    assert "&lt;b&gt;" in html and "a.pdf#page=3" in html and "30/09/2026" in html
    assert findings.render_block(None) == ""


@pytest.mark.parametrize("session", ["2026-10-29", "2027-03-01"])
def test_not_shown_before_publication_or_when_old(session):
    assert findings.by_ticker([ITEM], session) == {}


@pytest.mark.parametrize("change", [{"points": []}, {"points": [{"text": "", "page": 1}]}, {"extra": 1},
                                    {"points": [{"text": "x", "page": 0}]}, {"source_url": "http://x"},
                                    {"available_from": "2026-09-01"}, {"source_sha256": "z"}])
def test_invalid_items_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        findings.load(write(tmp_path, {**copy.deepcopy(ITEM), **change}))


def test_explore_list_shows_the_finding_and_counts_it():
    row = {"ticker": "AAA", "pe": 6.5, "pb": 0.9, "roe": 0.15, "growth": 0.2, "cash_to_profit": 0.8,
           "net_debt": 0, "equity": 1, "market_cap": None}
    html = clean.render_table([row], {"AAA": ITEM})
    assert "1 mã có điểm cần xem thêm" in html and "Phải thu tăng 53%" in html
    assert "điểm cần xem thêm" not in clean.render_table([row])


def test_brief_lists_findings_of_held_and_unresolved_tickers_only():
    from stocklookup_core.decision import private_owner_surface as pos
    found = {t: {"ticker": t, "points": [{"text": "x", "page": 1}], "source_url": "https://a.vn/x.pdf"}
             for t in ("AAA", "BBB", "CCC")}
    brief = pos.build_private_owner_brief(
        session="2026-12-23", home_summary={}, cockpit={}, screener={}, brief_artifact={}, bundle_sections={},
        holdings_info={"confirmed": [{"ticker": "AAA"}], "unresolved": [{"ticker": "BBB"}]},
        owner_focus_tickers=(), statement_findings=found)
    assert [f["ticker"] for f in brief["question_2_holdings"]["statement_findings"]] == ["AAA", "BBB"]


def test_missing_file_shows_nothing(tmp_path):
    from stocklookup_core.decision import reviewed_statement_findings as findings
    assert findings.load_for_session(tmp_path, "2026-12-23") == {}
