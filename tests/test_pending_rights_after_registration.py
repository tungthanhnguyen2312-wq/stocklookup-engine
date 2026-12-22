"""Evidence-bound pending rights after a partial official registration."""
import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

from stocklookup_core.financial.market_wide_current_shares_resolver import (
    REGISTRATION_EXCLUDES_PENDING_RIGHTS,
    resolve_market_wide_shares,
)


@pytest.fixture
def runtime(tmp_path):
    evidence = tmp_path / "data" / "official-evidence"
    evidence.mkdir(parents=True)
    (evidence / "share_basis_citations.jsonl").write_text("")
    with closing(sqlite3.connect(tmp_path / "vn_stock.db")) as db:
        db.execute("CREATE TABLE metadata (ticker TEXT, shares_outstanding REAL, updated TEXT)")
        db.execute("INSERT INTO metadata VALUES ('ABB', 1606783948, '2026-12-01')")
        db.execute("CREATE TABLE corporate_event_records (ticker TEXT, event_code TEXT, exright_date TEXT, coverage_status TEXT)")
        db.commit()
    return tmp_path


BONUS_REASON = "Phát hành cổ phiếu để tăng vốn cổ phần từ nguồn vốn chủ sở hữu"


def event(kind, day="2026-12-03", **fields):
    # Same shape as the retained HNX index rows: a date and a type, no ratio, no end date.
    return {"event_type": kind, "event_id": f"{kind}:{day}", "ex_date": day,
            "source": "hnx_official_rights_event_index/v1", **fields}


def registration(**fields):
    return {"source": "vsdc_retained_registration_prototype/v1", "ticker": "ABB",
            "isin": "VN000000ABB9", "shares_after": 1799591238, "shares_change": 192807290,
            "change_direction": "INCREASE", "published_at": "2026-12-18T10:00:00+07:00",
            "content_sha256": "a" * 64, "reason_text": BONUS_REASON, **fields}


def resolve(runtime, events, *regs):
    return resolve_market_wide_shares(
        runtime, "2026-12-22", official_events={"ABB": [*events, *(regs or (registration(),))]},
        known_by=datetime.fromisoformat("2026-12-22T15:00:00+07:00"),
    )["tickers"]["ABB"]


PAIR = [event("RIGHTS"), event("BONUS")]


@pytest.mark.parametrize("free", ["BONUS", "STOCK_DIVIDEND"])
def test_free_share_registration_keeps_same_day_rights_pending(runtime, free):
    result = resolve(runtime, [event("RIGHTS"), event("RIGHTS"), event(free)])
    assert result["value"] == 1799591238
    assert result["screen_eligible"] is False
    assert result["reason"] == REGISTRATION_EXCLUDES_PENDING_RIGHTS
    (evidence,) = result["pending_rights_registration_evidence"]
    assert evidence["event_date"] == "2026-12-03" and evidence["used_as_share_count"] is False


def test_notice_rows_match_on_record_date(runtime):
    rows = [event(kind, day=None, source="vsdc_retained_notice_prototype/v1",
                  notice={"record_date": "2026-12-04", "notice_url": "https://vsdc.vn/vi/ad/1"},
                  withholding_date_inference={"classification": "INFERENCE", "date": "2026-12-04",
                                              "method": "RECORD_DATE_ENTITLEMENT_UPPER_BOUND"})
            for kind in ("RIGHTS", "BONUS")]
    assert resolve(runtime, rows)["reason"] == REGISTRATION_EXCLUDES_PENDING_RIGHTS


@pytest.mark.parametrize("events,regs", [
    ([event("BONUS")], []),
    ([event("RIGHTS")], []),
    ([event("RIGHTS", "2026-10-01"), event("BONUS")], []),
    (PAIR, [registration(reason_text="Chào bán cổ phiếu cho cổ đông hiện hữu")]),
    (PAIR, [registration(reason_text=None)]),
    # Rights registered first, bonus registered later: nothing is pending.
    (PAIR, [registration(), registration(published_at="2026-12-10T10:00:00+07:00", content_sha256="b" * 64,
                                         shares_after=1606783948, reason_text="Chào bán cổ phiếu")]),
])
def test_unproven_or_finished_rights_keep_todays_behaviour(runtime, events, regs):
    result = resolve(runtime, events, *regs)
    assert result["value"] == 1799591238
    assert REGISTRATION_EXCLUDES_PENDING_RIGHTS not in (result.get("observe_only_reasons") or [])


def test_registration_after_known_by_is_not_used(runtime):
    result = resolve(runtime, PAIR, registration(published_at="2026-12-22T16:00:00+07:00"))
    assert result.get("value") != 1799591238


def test_malformed_rows_do_not_crash(runtime):
    result = resolve(runtime, [*PAIR, event("RIGHTS", "not-a-date"), event(None), event("BONUS", notice=[])])
    assert result["reason"] == REGISTRATION_EXCLUDES_PENDING_RIGHTS
