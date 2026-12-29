"""Recent company announcements shown on the private company page and Explore list."""
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import company_events as events

CONFIG = Path(__file__).resolve().parents[1] / "config" / events.CONFIG
ITEM = {"ticker": "AAA", "published_date": "2026-12-23", "text": "Tạm dừng mỏ <b>", "page": 1,
        "source_url": "https://example.com/a.pdf", "source_sha256": "a" * 64}


def write(tmp_path, *items):
    path = tmp_path / events.CONFIG
    path.write_text(json.dumps({"contract_version": "reviewed_company_events/v1", "policy": "x",
                                "items": list(items)}), encoding="utf-8")
    return path


@pytest.mark.parametrize("day, age, status", [
    ("2026-08-28", 1, "Gần đây"),
    ("2026-08-29", 1, "Gần đây"),
    ("2026-09-02", 1, "Gần đây"),
    ("2026-09-03", 0, "Gần đây"),
    ("2026-09-04", None, "Sắp tới"),
    ("2026-06-05", 61, "Gần đây"),
    ("2026-06-04", 62, "Đã lâu"),
    (None, None, "Chưa xác minh ngày"),
    ("2026-02-30", None, "Chưa xác minh ngày"),
])
def test_event_timing(day, age, status):
    session = "2026-09-03"
    calendar = events.calendar_for_session(CONFIG.parents[1], session)
    timing = events.event_timing(day, session, calendar)
    assert (timing["age_in_sessions"], timing["status"]) == (age, status)
    assert timing["event_date"] == (None if status == "Chưa xác minh ngày" else day)


def test_reviewed_news_uses_market_sessions_without_share_prices():
    session = "2026-09-03"
    calendar = events.calendar_for_session(CONFIG.parents[1], session)
    rows = events.visible([{**ITEM, "published_date": "2026-08-28"}], session, calendar=calendar)
    assert "Gần đây · 1 phiên" in events.render_block(rows, "AAA")
    assert events.event_timing("2026-08-28", session, {})["age_in_sessions"] is None


def test_shipped_config_loads_and_shows_every_ticker():
    items = events.load(CONFIG)
    rows = events.visible(items, max(item["published_date"] for item in items))
    assert rows and all(events.render_block(rows, item["ticker"]) for item in rows)
    assert all(len(item["text"]) <= 300 for item in items)


def test_text_is_escaped_and_linked(tmp_path):
    rows = events.visible(events.load(write(tmp_path, ITEM)), "2026-12-24")
    html = events.render_block(rows, "AAA")
    assert "&lt;b&gt;" in html and "a.pdf#page=1" in html and "công bố 23/12/2026" in html
    assert events.render_block(rows, "BBB") == ""
    assert "1 công ty" in events.render_table(rows) and events.render_table([]) == ""


@pytest.mark.parametrize("session", ["2026-12-22", "2027-04-01"])
def test_not_shown_before_publication_or_when_old(session):
    assert events.visible([ITEM], session) == []


@pytest.mark.parametrize("change", [{"text": " "}, {"page": 0}, {"page": 1.0}, {"source_url": "http://x"},
                                    {"source_sha256": "z"}, {"extra": 1}, {"published_date": "x"}])
def test_invalid_items_are_refused(tmp_path, change):
    with pytest.raises((ValueError, TypeError)):
        events.load(write(tmp_path, {**ITEM, **change}))


def test_same_document_is_listed_once(tmp_path):
    with pytest.raises(ValueError):
        events.load(write(tmp_path, ITEM, ITEM))


def test_missing_file_shows_nothing(tmp_path):
    assert events.load_for_session(tmp_path, "2026-12-24") == []


def test_a_web_page_needs_no_page_number_but_a_document_does(tmp_path):
    path = tmp_path / "events.json"
    web = dict(ITEM, page=None, source_url="https://example.test/tin")
    path.write_text(json.dumps({"contract_version": "reviewed_company_events/v1", "policy": "p", "items": [web]}), encoding="utf-8")
    assert "#page=" not in events.render_block(events.load(path), "AAA")
    path.write_text(json.dumps({"contract_version": "reviewed_company_events/v1", "policy": "p",
                                "items": [dict(web, source_url="https://example.test/a.pdf")]}), encoding="utf-8")
    with pytest.raises(ValueError):
        events.load(path)


@pytest.mark.parametrize("raw", ["[[]]", "{", "[" * 1200 + "]" * 1200, "{}", "[]", "null"],
                         ids=["array", "broken", "deep", "empty_obj", "empty_arr", "null"])
def test_bad_optional_calendar(tmp_path, raw):
    path = tmp_path / "calendar.json"
    path.write_text(raw)
    calendar = events.calendar_for_session(tmp_path, "2026-09-03", static_path=path)
    timing = events.event_timing("2026-09-02", "2026-09-03", calendar)
    assert timing["age_in_sessions"] is None and timing["timing_unavailable_reason"] == "EVENT_CALENDAR_INVALID"


def test_vietnam_midnight():
    timing = events.event_timing("2026-09-02T17:10:00Z", "2026-09-03", {})
    assert timing["event_date"] == "2026-09-03" and timing["age_in_sessions"] == 0


def test_bad_receipt_with_valid_static_calendar(tmp_path, monkeypatch):
    receipts = tmp_path / "operations-review/prospective-calendar-evidence-v1/receipts"
    receipts.mkdir(parents=True)
    (receipts / "bad.json").write_text("{")
    from stocklookup_core.evidence import prospective_pit_capture_retention as retention

    monkeypatch.setattr(retention, "historical_paths", lambda *args: [receipts / "bad.json"])
    static = CONFIG.parent / "governed_trading_session_calendar_v1.json"
    calendar = events.calendar_for_session(tmp_path, "2026-09-03", static_path=static)
    assert calendar["timing_unavailable_reason"] == "EVENT_CALENDAR_INVALID"


def test_calendar_chooses_first_governed_root_with_receipts(tmp_path, monkeypatch):
    import hashlib

    from stocklookup_core.evidence.evidence_roots import OPERATION_OUTPUT_ROOT_ENV, RETAINED_EVIDENCE_ROOT_ENV
    from tools.register_working_dates_receipt import register

    checkout, output, retained = (tmp_path / name for name in ("checkout", "output", "retained"))
    namespace = "operations-review/prospective-calendar-evidence-v1/receipts"
    for root in (checkout, output, retained):
        (root / namespace).mkdir(parents=True)
    (output / namespace / "receipt.json").mkdir()
    monkeypatch.setenv(OPERATION_OUTPUT_ROOT_ENV, str(output))
    monkeypatch.setenv(RETAINED_EVIDENCE_ROOT_ENV, str(retained))
    raw = b'{"workingDates":["2026-12-29","2026-12-30"]}'
    source = tmp_path / "working-dates.json"
    source.write_bytes(raw)

    def add_receipt(root):
        register(source, source_sha256=hashlib.sha256(raw).hexdigest(),
                 retrieved_at="2026-12-29T09:00:00+07:00", documentation_sha256="a" * 64,
                 documentation_known_at="2026-10-02T03:40:02+00:00", destination_root=root)

    add_receipt(retained)
    anchor = output / "operations-review/daily-research-session-operations-v1"
    selected = events.calendar_receipt_root(checkout, anchor)
    assert selected == retained
    assert "2026-12-30" in events.calendar_for_session(selected, "2026-12-30")["sessions"]
    (output / namespace / "receipt.json").rmdir()
    add_receipt(output)
    assert events.calendar_receipt_root(checkout, anchor) == output
    assert events.calendar_receipt_root(checkout) == retained
