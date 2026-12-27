"""Private dossier display of reviewed share registrations."""
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import company_events, registered_trades as trades
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ITEM = {"ticker": "AAA", "published_date": "2026-12-23", "holder_type": "MAJOR_SHAREHOLDER",
        "holder_name": None, "side": "SELL", "new_shares": False, "shares": 5000000, "percent_outstanding": 2.1,
        "from_date": "2026-12-29", "to_date": "2027-01-27", "page": 2,
        "source_url": "https://example.test/a.PDF?x=1&y=2", "source_sha256": "a" * 64}


def write(root, *items):
    path = root / "config" / trades.CONFIG
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"contract_version": "reviewed_registered_trades/v1", "policy": "x",
                                "items": list(items)}), encoding="utf-8")
    return path


def test_shipped_config_shows_every_item_and_names_private_placements():
    rows = trades.load_for_session(Path(__file__).resolve().parents[1], "2026-12-25")
    assert len(rows) == 21
    html = trades.render_block(rows, "NVB")
    assert html.count("<li>") == html.count("không mua trên sàn") == 6
    assert "không mua trên sàn" not in trades.render_block(rows, "NLG")


@pytest.mark.parametrize("change", [
    {"ticker": "aaa"}, {"published_date": "2026-02-30"}, {"holder_type": []}, {"holder_type": "OTHER"},
    {"holder_name": 1}, {"holder_name": " "}, {"side": "buy"}, {"shares": True}, {"new_shares": True}, {"new_shares": None}, {"shares": 1.0},
    {"shares": 0}, {"shares": -1}, {"percent_outstanding": False}, {"percent_outstanding": "2"},
    {"percent_outstanding": 0}, {"percent_outstanding": -1}, {"percent_outstanding": 100.1},
    {"percent_outstanding": float("nan")}, {"from_date": "2027-01-28"}, {"to_date": None},
    {"page": None}, {"page": True}, {"page": 0}, {"page": 1.0}, {"source_url": "http://example.test"},
    {"source_sha256": "bad"}, {"extra": 1},
])
def test_invalid_item_hides_whole_file(tmp_path, change):
    path = write(tmp_path, ITEM, {**ITEM, **change})
    with pytest.raises(ValueError):
        trades.load(path)
    assert trades.load_for_session(tmp_path, "2026-12-23") == []


def test_missing_corrupt_and_duplicate(tmp_path):
    assert trades.load_for_session(tmp_path, "2026-12-23") == []
    path = write(tmp_path, ITEM, ITEM)
    with pytest.raises(ValueError):
        trades.load(path)
    path.write_text("{", encoding="utf-8")
    assert trades.load_for_session(tmp_path, "2026-12-23") == []


@pytest.mark.parametrize("session,shown", [("2026-12-22", False), ("2026-12-23", True),
                                          ("2026-12-29", True), ("2027-01-27", True), ("2027-01-28", False)])
def test_session_edges(session, shown):
    assert trades.visible([ITEM], session) == ([ITEM] if shown else [])


def test_rendering(tmp_path):
    web = dict(ITEM, holder_type="INSIDER", side="BUY", holder_name="<b>A & B</b>",
               page=None, source_url="https://example.test/news", percent_outstanding=None)
    related = dict(web, holder_type="RELATED_PERSON", percent_outstanding=100)
    rows = trades.load(write(tmp_path, ITEM, web, related))
    html = trades.render_block(rows, "AAA")
    assert "Cổ đông lớn đăng ký bán 5.000.000 cổ phiếu (2,1% vốn) từ 29/12/2026 đến 27/01/2027." in html
    assert "a.PDF?x=1&amp;y=2#page=2" in html and "Công bố ngày 23/12/2026" in html
    assert "Người nội bộ (&lt;b&gt;A &amp; B&lt;/b&gt;) đăng ký mua" in html and "<b>" not in html
    assert "Người có liên quan" in html and "(100% vốn)" in html
    assert html.count("#page=") == html.count("ý định") == 1
    assert "overflow-wrap:anywhere" in html and trades.render_block(rows, "BBB") == ""


def test_private_dossier_only(tmp_path):
    write(tmp_path, ITEM)
    event = {key: ITEM[key] for key in company_events.KEYS if key != "text" and key in ITEM}
    (tmp_path / "config" / company_events.CONFIG).write_text(json.dumps({
        "contract_version": "reviewed_company_events/v1", "policy": "x", "items": [dict(event, text="Tin")]}),
        encoding="utf-8")
    (tmp_path / "assets/js").mkdir(parents=True)
    (tmp_path / "investment-workspace.html").write_text(f"{MOUNT_ANCHOR}</div></body>", encoding="utf-8")
    valuation = {"session": "2026-12-23", "rows": []}
    _mount_reviewed_one_off_block(tmp_path, valuation, repo_root=tmp_path)
    js = (tmp_path / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    first, script = js.split("\n", 1)
    blocks = json.loads(first.removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))
    assert "</section><section data-registered-trades" in blocks["AAA"]
    assert blocks["AAA"].index("data-company-events") < blocks["AAA"].index("data-registered-trades")
    assert "5.000.000" not in script and 'querySelector("[data-registered-trades]")?.remove()' in script
    assert valuation == {"session": "2026-12-23", "rows": []}
    core = Path(__file__).resolve().parents[1] / "stocklookup_core"
    assert {path.name for path in core.rglob("*.py") if "registered_trades" in path.read_text(
        encoding="utf-8")} == {"private_owner_surface.py", "registered_trades.py"}
