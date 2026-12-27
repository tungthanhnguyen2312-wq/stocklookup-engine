"""Tests for the PRIVATE official HOSE ADTV20 ticker dossier card (invented numbers only)."""
from __future__ import annotations

import ast
import copy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import tracemalloc

import pytest

from stocklookup_core.decision import official_adtv_card as card
from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.evidence import official_exchange_trading_statistics as official
from stocklookup_core.evidence import scheduled_venue_transfer as venue_transfer
from stocklookup_core.evidence.governed_trading_session_calendar import (
    CALENDAR_SOURCE_KIND,
    calendar_from_sessions,
)
from stocklookup_core.evidence.prospective_market_evidence_retention import (
    retain_working_dates_calendar,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_ADVICE = ("mua", "bán", "nên", "khuyến nghị", "tránh")


def _weekdays(start: str, end: str, *, holidays: set[str] | None = None) -> list[str]:
    cur = date.fromisoformat(start)
    stop = date.fromisoformat(end)
    skip = holidays or set()
    out: list[str] = []
    while cur <= stop:
        iso = cur.isoformat()
        if cur.weekday() < 5 and iso not in skip:
            out.append(iso)
        cur += timedelta(days=1)
    return out


# Synthetic governed calendar covering late Nov 2026 through late Jan 2027 (with holidays 24/11 & 01/01).
SESSIONS = _weekdays("2026-11-20", "2027-01-28", holidays={"2026-11-24", "2027-01-01"})


def _calendar(sessions: list[str] = SESSIONS):
    return calendar_from_sessions(
        sessions,
        source={"kind": CALENDAR_SOURCE_KIND, "scope": "synthetic_test_governed_calendar"},
    )


def _retain_pit_calendar(root: Path, sessions: list[str] = SESSIONS) -> None:
    raw = json.dumps({"workingDates": list(sessions)}).encode("utf-8")
    first = sessions[0]
    retain_working_dates_calendar(
        raw,
        retrieved_at=f"{first}T02:00:00Z",
        documentation_sha256="a" * 64,
        documentation_retrieved_at=f"{first}T02:05:00Z",
        root=root,
    )


def _hose_row(
    symbol: str,
    session_iso: str,
    *,
    main_val: int,
    odd_val: int = 0,
    pt_val: int = 0,
    pt_odd_val: int = 0,
    main_vol: int = 1000,
    odd_vol: int = 0,
    pt_vol: int = 0,
    pt_odd_vol: int = 0,
    total_val_override: int | None = None,
) -> dict:
    d = date.fromisoformat(session_iso)
    epoch = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
    total_vol = main_vol + odd_vol + pt_vol + pt_odd_vol
    total_val = (main_val + odd_val + pt_val + pt_odd_val) if total_val_override is None else total_val_override
    return {
        "symbol": symbol,
        "reportDate": epoch,
        "month": d.month,
        "year": d.year,
        "mainVolume": main_vol,
        "mainValue": main_val,
        "oddlotvolume": odd_vol,
        "oddlotvalue": odd_val,
        "bigLotVolume": pt_vol,
        "bigLotValue": pt_val,
        "bigLotVolume_OL": pt_odd_vol,
        "bigLotValue_OL": pt_odd_val,
        "totalShare": total_vol,
        "totalValue": total_val,
    }


def _hose_payload_bytes(symbol: str, rows: list[dict]) -> bytes:
    payload = {
        "success": True,
        "data": {
            "paging": {"pageIndex": 1, "pageSize": 20, "totalCount": len(rows), "totalPages": 1},
            "list": rows,
        },
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _write_acquisition(
    root: Path,
    acq_session: str,
    entries: list[tuple[str, bytes, dict]],
    *,
    partial_only: bool = False,
) -> Path:
    """Write a synthetic retained official acquisition directory.

    Each entry is ``(ticker, raw_bytes, extra_ledger_fields)``.
    """
    acq_dir = root / card.PRIVATE_DIR / f"official-exchange-liquidity-acquisition-v1-{acq_session.replace('-', '')}"
    raw_dir = acq_dir / "probe" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for idx, (ticker, body, extra) in enumerate(entries):
        exchange = extra.get("exchange", official.HOSE)
        request = extra.get("request") or (
            official.hose_request(ticker, page=1)
            if exchange == official.HOSE
            else official.hnx_request(ticker, exchange=exchange, rows=60)
        )
        digest = hashlib.sha256(body).hexdigest()
        if extra.get("write_raw", True):
            (raw_dir / f"{digest}.bin").write_bytes(body)
        ledger_entry = {
            "index": idx,
            "plan_index": extra.get("plan_index", idx),
            "request": request,
            "outcome": extra.get("outcome", "OK"),
            "http_status": 200,
            "sha256": extra.get("sha256_override", digest),
            "bytes": extra.get("bytes_override", len(body)),
            "retrieved_at": f"{acq_session}T08:10:00+00:00",
        }
        lines.append(json.dumps(ledger_entry, ensure_ascii=False, sort_keys=True))
    ledger_name = "request_ledger.partial.jsonl" if partial_only else "request_ledger.jsonl"
    (acq_dir / "probe" / ledger_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return acq_dir


def test_exact_20_sessions_and_matched_all_excludes_put_through(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window = SESSIONS[idx - 19 : idx + 1]
    assert len(window) == 20
    # 19 sessions with 10.0B round-lot + 0.5B odd-lot + 99.0B put-through (excluded!),
    # plus 1 published zero-volume session -> exact mean = (19 * 10.5B + 0) / 20 = 9.975B -> 10,0 tỷ đồng/phiên.
    rows = [
        _hose_row("ABC", d, main_val=10_000_000_000, odd_val=500_000_000, pt_val=99_000_000_000, pt_vol=500)
        for d in window[:-1]
    ] + [_hose_row("ABC", window[-1], main_val=0, odd_val=0, main_vol=0)]
    _write_acquisition(tmp_path, "2026-12-22", [("ABC", _hose_payload_bytes("ABC", rows), {})])

    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"ABC"}
    item = cards["ABC"]
    assert item["status"] == card.STATUS_AVAILABLE
    assert item["cutoff_session"] == "2026-12-22"
    assert item["sessions_count"] == 20
    assert item["adtv20_vnd"] == "9975000000.00"
    assert item["text"] == "Giá trị khớp lệnh bình quân 20 phiên đến 22/12/2026: 10,0 tỷ đồng/phiên (nguồn: HOSE)."
    assert "23/12/2026" not in item["text"]
    html = card.render_block(item)
    assert "data-official-adtv-card" in html
    assert item["text"] in html


def test_19_sessions_and_gap_and_integrity_failure_fail_closed(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window20 = SESSIONS[idx - 19 : idx + 1]
    # ONLY19: 19 consecutive sessions -> fail closed (no card).
    rows_19 = [_hose_row("ONLY19", d, main_val=5_000_000_000) for d in window20[1:]]
    # GAPPED: 20 rows, but skips window20[10] and includes one older session -> fail closed (no card).
    gapped_dates = [SESSIONS[idx - 20]] + [d for i, d in enumerate(window20) if i != 10]
    assert len(gapped_dates) == 20
    rows_gap = [_hose_row("GAPPED", d, main_val=5_000_000_000) for d in gapped_dates]
    # BADSUM: 20 sessions, one row fails component sum to total -> fail closed (no card).
    rows_badsum = [_hose_row("BADSUM", d, main_val=5_000_000_000) for d in window20[:-1]] + [
        _hose_row("BADSUM", window20[-1], main_val=5_000_000_000, total_val_override=1)
    ]
    # OK20: valid control ticker in the same acquisition.
    rows_ok = [_hose_row("OK20", d, main_val=1_234_500_000_000) for d in window20]

    _write_acquisition(
        tmp_path,
        "2026-12-22",
        [
            ("ONLY19", _hose_payload_bytes("ONLY19", rows_19), {}),
            ("GAPPED", _hose_payload_bytes("GAPPED", rows_gap), {}),
            ("BADSUM", _hose_payload_bytes("BADSUM", rows_badsum), {}),
            ("OK20", _hose_payload_bytes("OK20", rows_ok), {}),
        ],
    )

    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"OK20"}
    assert cards["OK20"]["text"] == "Giá trị khớp lệnh bình quân 20 phiên đến 22/12/2026: 1.234,5 tỷ đồng/phiên (nguồn: HOSE)."


def test_hash_mismatch_fails_closed_per_ticker_without_fallback_to_older(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    window21 = SESSIONS[idx - 20 : idx]

    bad_bytes = _hose_payload_bytes("TAMPER", [_hose_row("TAMPER", d, main_val=2_000_000_000) for d in window22])
    good_bytes = _hose_payload_bytes("VALID", [_hose_row("VALID", d, main_val=4_500_000_000) for d in window22])
    acq22 = _write_acquisition(
        tmp_path,
        "2026-12-22",
        [
            ("TAMPER", bad_bytes, {}),
            ("VALID", good_bytes, {}),
        ],
    )
    # Tamper the retained raw bytes for TAMPER after writing the ledger.
    tamper_sha = hashlib.sha256(bad_bytes).hexdigest()
    (acq22 / "probe" / "raw" / f"{tamper_sha}.bin").write_bytes(bad_bytes + b" ")

    # Even if an older acquisition had valid bytes for TAMPER, it must NOT paper over the hash mismatch.
    old_bytes = _hose_payload_bytes("TAMPER", [_hose_row("TAMPER", d, main_val=2_000_000_000) for d in window21])
    _write_acquisition(tmp_path, "2026-12-21", [("TAMPER", old_bytes, {})])

    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"VALID"}
    assert "4,5 tỷ đồng/phiên" in cards["VALID"]["text"]


def test_partial_ledger_is_ignored(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    window23 = SESSIONS[idx - 18 : idx + 2]

    # Partial-only acquisition on 2026-12-23 must be ignored.
    _write_acquisition(
        tmp_path,
        "2026-12-23",
        [("PARTIAL", _hose_payload_bytes("PARTIAL", [_hose_row("PARTIAL", d, main_val=8_000_000_000) for d in window23]), {})],
        partial_only=True,
    )
    assert card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar()) == {}

    # When an earlier completed acquisition exists, it is selected instead of the partial one.
    _write_acquisition(
        tmp_path,
        "2026-12-22",
        [("DONE22", _hose_payload_bytes("DONE22", [_hose_row("DONE22", d, main_val=6_000_000_000) for d in window22]), {})],
    )
    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"DONE22"}
    assert cards["DONE22"]["cutoff_session"] == "2026-12-22"


def test_two_acquisitions_with_different_cutoffs_and_carried_resting_shard(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    window21 = SESSIONS[idx - 20 : idx]

    # Acq 2026-12-22 has active shard ACT (22/12) and carried resting shard ZZCAR (21/12).
    # Acq 2026-12-21 has resting shard REST (21/12, not in 22/12 ledger) and older ACT (must NOT overwrite 22/12).
    _write_acquisition(
        tmp_path,
        "2026-12-22",
        [
            ("ACT", _hose_payload_bytes("ACT", [_hose_row("ACT", d, main_val=15_000_000_000) for d in window22]), {"plan_index": 0}),
            ("ZZCAR", _hose_payload_bytes("ZZCAR", [_hose_row("ZZCAR", d, main_val=7_200_000_000) for d in window21]), {"plan_index": -1}),
        ],
    )
    _write_acquisition(
        tmp_path,
        "2026-12-21",
        [
            ("ACT", _hose_payload_bytes("ACT", [_hose_row("ACT", d, main_val=1_000_000_000) for d in window21]), {"plan_index": 0}),
            ("REST", _hose_payload_bytes("REST", [_hose_row("REST", d, main_val=3_400_000_000) for d in window21]), {"plan_index": 1}),
        ],
    )

    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"ACT", "ZZCAR", "REST"}
    assert cards["ACT"]["cutoff_session"] == "2026-12-22"
    assert cards["ACT"]["text"] == "Giá trị khớp lệnh bình quân 20 phiên đến 22/12/2026: 15,0 tỷ đồng/phiên (nguồn: HOSE)."
    assert cards["ZZCAR"]["cutoff_session"] == "2026-12-21"
    assert cards["ZZCAR"]["text"] == "Giá trị khớp lệnh bình quân 20 phiên đến 21/12/2026: 7,2 tỷ đồng/phiên (nguồn: HOSE)."
    assert cards["REST"]["cutoff_session"] == "2026-12-21"
    assert cards["REST"]["text"] == "Giá trị khớp lệnh bình quân 20 phiên đến 21/12/2026: 3,4 tỷ đồng/phiên (nguồn: HOSE)."
    for item in cards.values():
        assert "23/12/2026" not in item["text"]


def test_too_old_and_future_session_acquisitions_are_ignored(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    window23 = SESSIONS[idx - 18 : idx + 2]

    _write_acquisition(
        tmp_path,
        "2026-12-22",
        [("AAA", _hose_payload_bytes("AAA", [_hose_row("AAA", d, main_val=9_000_000_000) for d in window22]), {})],
    )
    # 10 calendar days older (2027-01-01 - 2026-12-22 == 10): still eligible.
    assert set(card.collect("2027-01-01", retained_root=tmp_path, calendar=_calendar())) == {"AAA"}
    # 11 calendar days older (2027-01-02 - 2026-12-22 == 11): too old -> ignored.
    assert card.collect("2027-01-02", retained_root=tmp_path, calendar=_calendar()) == {}

    # Future acquisition (2026-12-23 > dashboard session 2026-12-22): ignored; 2026-12-22 is used instead.
    _write_acquisition(
        tmp_path,
        "2026-12-23",
        [("FUT", _hose_payload_bytes("FUT", [_hose_row("FUT", d, main_val=50_000_000_000) for d in window23]), {})],
    )
    cards = card.collect("2026-12-22", retained_root=tmp_path, calendar=_calendar())
    assert set(cards) == {"AAA"}
    assert "FUT" not in cards
    # Dashboard session earlier than ALL acquisitions -> empty.
    assert card.collect("2026-12-21", retained_root=tmp_path, calendar=_calendar()) == {}


@pytest.mark.parametrize("count", [1, 2])
def test_first_hose_sessions_use_only_matched_value(tmp_path, count):
    days = [d for d in SESSIONS if d >= "2026-12-28"][:count]
    rows = [_hose_row("CAP", "2026-12-23", main_val=90_000_000_000)]
    rows.extend(_hose_row("CAP", day, main_val=i * 2_000_000_000, pt_val=10_000_000_000)
                for i, day in enumerate(days, 1))
    _write_acquisition(tmp_path, days[-1], [("CAP", _hose_payload_bytes("CAP", rows), {})])
    item = card.collect(days[-1], retained_root=tmp_path, calendar=_calendar())["CAP"]
    assert item["average_vnd"] == f"{(count + 1) * 1_000_000_000}.00"
    assert item["adtv20_vnd"] is None
    assert f"bình quân {count} phiên" in item["text"]


def test_transfer_dossier_without_valuation_or_liquidity(tmp_path):
    page = tmp_path / "investment-workspace.html"
    page.write_text(f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")
    index = {"session": "2026-12-25", "rows": []}
    pos._mount_reviewed_one_off_block(tmp_path, index, repo_root=REPO_ROOT, retained_evidence_root=tmp_path)
    js = (tmp_path / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks = json.loads(js.split("const reviewedOneOffBlocks = ", 1)[1].split(";\n", 1)[0])
    assert index["rows"] == []
    for ticker in ("CAP", "ECI", "HBS"):
        html = blocks[ticker]
        assert "Phiên đầu tại HOSE ngày 28/12/2026" in html
        assert "Vốn hóa" not in html
        assert "HOSE bắt đầu tính từ phiên đầu tiên ngày 28/12/2026." in html
    assert "giao dịch lại" not in blocks["ECI"] + blocks["HBS"]
    assert "data-official-adtv-card" not in blocks.get("HPG", "")
    assert not card.pending_block(venue_transfer.transfer_for("CAP"), "2026-12-23")


def test_moved_hnx_to_hose_code_never_joins_history_and_unlocks_at_20_hose_sessions(tmp_path):
    # Pick a real ticker from the 2026-12-28 HNX->HOSE transfer cohort.
    transfer = venue_transfer.active_transfers()[0]
    assert transfer.from_exchange == "HNX"
    assert transfer.to_exchange == "HOSE"
    assert transfer.first_to_exchange_session == "2026-12-28"
    moved_ticker = sorted(transfer.tickers)[0]

    # Case 1: 5 HOSE sessions since 28/12/2026 (28, 29, 30, 31/12 and 04/01) PLUS 15 pre-move rows
    # AND a carried HNX ledger entry -> MUST ignore HNX and pre-move rows, report 5/20 sessions, NO ADTV20!
    idx_5 = SESSIONS.index("2027-01-04")
    mixed_20 = SESSIONS[idx_5 - 19 : idx_5 + 1]
    assert sum(d >= "2026-12-28" for d in mixed_20) == 5
    hnx_html = b"<html><table></table></html>"
    dir_5 = tmp_path / "case5"
    _write_acquisition(
        dir_5,
        "2027-01-04",
        [
            (moved_ticker, _hose_payload_bytes(moved_ticker, [_hose_row(moved_ticker, d, main_val=20_000_000_000) for d in mixed_20]), {}),
            (moved_ticker, hnx_html, {"exchange": official.HNX, "plan_index": -1}),
        ],
    )
    cards_5 = card.collect("2027-01-05", retained_root=dir_5, calendar=_calendar())
    assert set(cards_5) == {moved_ticker}
    item_5 = cards_5[moved_ticker]
    assert item_5["status"] == card.STATUS_MOVED_PARTIAL
    assert item_5["sessions_count"] == 5
    assert item_5["adtv20_vnd"] is None
    assert item_5["cutoff_session"] == "2027-01-04"
    assert "bình quân 5 phiên" in item_5["text"]
    assert "20,0 tỷ đồng/phiên (nguồn: HOSE)" in item_5["text"]

    # Case 2: 19 HOSE sessions since 28/12/2026 (28/12/2026..22/01/2027) -> still 19/20, no ADTV20!
    post_move = [d for d in SESSIONS if d >= "2026-12-28"]
    assert post_move[18] == "2027-01-22"
    assert post_move[19] == "2027-01-25"
    dir_19 = tmp_path / "case19"
    _write_acquisition(
        dir_19,
        "2027-01-22",
        [(moved_ticker, _hose_payload_bytes(moved_ticker, [_hose_row(moved_ticker, d, main_val=12_000_000_000) for d in post_move[:19]]), {})],
    )
    cards_19 = card.collect("2027-01-25", retained_root=dir_19, calendar=_calendar())
    assert cards_19[moved_ticker]["status"] == card.STATUS_MOVED_PARTIAL
    assert cards_19[moved_ticker]["sessions_count"] == 19
    assert "bình quân 19 phiên" in cards_19[moved_ticker]["text"]
    assert "12,0 tỷ đồng/phiên" in cards_19[moved_ticker]["text"]
    assert cards_19[moved_ticker]["adtv20_vnd"] is None

    # Case 3: 20th HOSE session (25/01/2027) -> unlocks exact ADTV20!
    dir_20 = tmp_path / "case20"
    _write_acquisition(
        dir_20,
        "2027-01-25",
        [(moved_ticker, _hose_payload_bytes(moved_ticker, [_hose_row(moved_ticker, d, main_val=12_300_000_000) for d in post_move[:20]]), {})],
    )
    cards_20 = card.collect("2027-01-26", retained_root=dir_20, calendar=_calendar())
    assert cards_20[moved_ticker]["status"] == card.STATUS_AVAILABLE
    assert cards_20[moved_ticker]["sessions_count"] == 20
    assert cards_20[moved_ticker]["cutoff_session"] == "2027-01-25"
    assert (
        cards_20[moved_ticker]["text"]
        == "Giá trị khớp lệnh bình quân 20 phiên đến 25/01/2027: 12,3 tỷ đồng/phiên (nguồn: HOSE)."
    )


def test_escaping_and_empty_inputs():
    evil = card.render_block({"status": card.STATUS_AVAILABLE, "text": '<script>alert(1)</script> & "<b>x</b>"'})
    assert "<script>" not in evil and "<b>" not in evil
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;&lt;b&gt;x&lt;/b&gt;&quot;" in evil
    assert card.render_block(None) == ""
    assert card.render_block({}) == ""
    assert card.render_block({"text": "   "}) == ""
    assert card.collect("not-a-date", retained_root=REPO_ROOT) == {}
    assert card.collect("2026-12-23", retained_root=None) == {}


def test_private_dossier_mount_isolation_and_failsoft(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    retained = tmp_path / "retained"
    _retain_pit_calendar(retained, SESSIONS)
    _write_acquisition(
        retained,
        "2026-12-22",
        [
            ("HPG", _hose_payload_bytes("HPG", [_hose_row("HPG", d, main_val=123_400_000_000) for d in window22]), {}),
            ("NOEVID", _hose_payload_bytes("NOEVID", [_hose_row("NOEVID", d, main_val=1_000_000_000) for d in window22[1:]]), {}),
        ],
    )

    local_valuation = {
        "session": "2026-12-23",
        "rows": [
            {
                "ticker": "HPG",
                "price_vnd": 25000.0,
                "market_cap_vnd": 150_000_000_000_000.0,
                "row_warnings": [],
                "metrics": {"pb": {"value": 1.2, "period_end": "2026-09-30", "provider": "BCTC gốc", "warnings": []}},
            },
            {
                "ticker": "NOEVID",
                "price_vnd": 10000.0,
                "market_cap_vnd": 1_000_000_000_000.0,
                "row_warnings": [],
                "metrics": {},
            },
        ],
    }
    before = copy.deepcopy(local_valuation)

    dest = tmp_path / "private_dashboard"
    dest.mkdir()
    (dest / "investment-workspace.html").write_text(f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")

    pos._mount_reviewed_one_off_block(
        dest,
        local_valuation,
        repo_root=REPO_ROOT,
        session="2026-12-23",
        retained_evidence_root=retained,
    )

    # local_valuation is never mutated (never leaks into valuation, screens, scores, or briefs).
    assert local_valuation == before

    js = (dest / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks_json = js.split("const reviewedOneOffBlocks = ", 1)[1].split(";\n", 1)[0]
    blocks = json.loads(blocks_json)

    assert "data-official-adtv-card" in blocks.get("HPG", "")
    assert "Giá trị khớp lệnh bình quân 20 phiên đến 22/12/2026: 123,4 tỷ đồng/phiên (nguồn: HOSE)." in blocks["HPG"]
    assert "23/12/2026" not in blocks["HPG"]
    assert "data-valuation-card" in blocks["HPG"]
    # No evidence -> no card at all (no noise for every ticker).
    assert "NOEVID" not in blocks

    # Plain descriptive text only: no buy/sell/recommendation words in our card.
    adtv_match = re.search(r"<section data-official-adtv-card.*?</section>", blocks["HPG"])
    assert adtv_match is not None
    lowered = f" {adtv_match.group(0).lower()} "
    for bad in FORBIDDEN_ADVICE:
        assert not re.search(rf"\b{bad}\b", lowered)

    # Isolation: ONLY private_owner_surface.py may import official_adtv_card in product/tool code.
    importers: set[str] = set()
    for folder in ("stocklookup_core", "tools"):
        for path in (REPO_ROOT / folder).rglob("*.py"):
            if path.name == "official_adtv_card.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any("official_adtv_card" in a.name for a in node.names):
                    importers.add(path.relative_to(REPO_ROOT).as_posix())
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    names = [a.name for a in node.names]
                    if "official_adtv_card" in mod or "official_adtv_card" in names:
                        importers.add(path.relative_to(REPO_ROOT).as_posix())
    assert importers == {"stocklookup_core/decision/private_owner_surface.py"}


def test_corrupt_ledger_never_breaks_dashboard_mount(tmp_path):
    acq_dir = tmp_path / "retained" / card.PRIVATE_DIR / "official-exchange-liquidity-acquisition-v1-20261222" / "probe"
    acq_dir.mkdir(parents=True)
    (acq_dir / "request_ledger.jsonl").write_text("{not valid json\n", encoding="utf-8")

    local_valuation = {
        "session": "2026-12-23",
        "rows": [
            {
                "ticker": "HPG",
                "price_vnd": 25000.0,
                "market_cap_vnd": 150_000_000_000_000.0,
                "row_warnings": [],
                "metrics": {"pb": {"value": 1.2, "period_end": "2026-09-30", "provider": "BCTC gốc", "warnings": []}},
            },
        ],
    }
    dest = tmp_path / "private_dashboard"
    dest.mkdir()
    (dest / "investment-workspace.html").write_text(f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")

    pos._mount_reviewed_one_off_block(
        dest,
        local_valuation,
        repo_root=REPO_ROOT,
        session="2026-12-23",
        retained_evidence_root=tmp_path / "retained",
    )
    js = (dest / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks_json = js.split("const reviewedOneOffBlocks = ", 1)[1].split(";\n", 1)[0]
    blocks = json.loads(blocks_json)
    assert "data-valuation-card" in blocks["HPG"]
    assert "data-official-adtv-card" not in blocks["HPG"]


def test_synthetic_351_response_performance_and_memory_budget(tmp_path):
    idx = SESSIONS.index("2026-12-22")
    window22 = SESSIONS[idx - 19 : idx + 1]
    entries = []
    for n in range(351):
        sym = f"S{n:03d}"
        rows = [_hose_row(sym, d, main_val=(n + 1) * 100_000_000, odd_val=50_000_000) for d in window22]
        entries.append((sym, _hose_payload_bytes(sym, rows), {}))
    _write_acquisition(tmp_path, "2026-12-22", entries)

    cal = _calendar()
    t0 = time.perf_counter()
    cards = card.collect("2026-12-23", retained_root=tmp_path, calendar=cal)
    elapsed = time.perf_counter() - t0

    tracemalloc.start()
    try:
        cards_mem = card.collect("2026-12-23", retained_root=tmp_path, calendar=cal)
        _current, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert len(cards) == 351 and len(cards_mem) == 351
    assert elapsed < 5.0, f"Exceeded 5s budget: {elapsed:.3f}s"
    assert peak_bytes < 100 * 1024 * 1024, f"Exceeded 100 MB budget: {peak_bytes / (1024 * 1024):.2f} MB"


def test_small_values_use_million_and_daily_folder_is_never_read(tmp_path):
    assert card._amount_vi(card.Decimal("24000000")) == "24 triệu"
    assert card._amount_vi(card.Decimal("1500000000")) == "1,5 tỷ"
    (tmp_path / "operations-review" / "official-exchange-liquidity-acquisition-v1-20261222").mkdir(parents=True)
    assert card.PRIVATE_DIR != "operations-review"
    assert card.collect("2026-12-23", retained_root=tmp_path) == {}


def test_row_published_after_the_cutoff_is_ignored_and_carried_code_keeps_its_date(tmp_path):
    sessions = _weekdays("2026-10-26", "2027-01-28", holidays={"2026-11-24", "2027-01-01"})
    at = sessions.index("2026-12-22")
    late = sessions[at - 19:at + 1] + ["2026-12-23"]
    for behind, shown in ((3, True), (6, False)):
        root = tmp_path / str(behind)
        carried = sessions[at - behind - 19:at - behind + 1]
        _write_acquisition(root, "2026-12-22", [
            ("LAT", _hose_payload_bytes("LAT", [_hose_row("LAT", d, main_val=2_000_000_000) for d in late]), {}),
            ("OLD", _hose_payload_bytes("OLD", [_hose_row("OLD", d, main_val=3_000_000_000) for d in carried]), {}),
        ])
        cards = card.collect("2026-12-23", retained_root=root, calendar=_calendar(sessions))
        assert cards["LAT"]["cutoff_session"] == "2026-12-22"
        assert ("OLD" in cards) is shown
        if shown:
            assert cards["OLD"]["cutoff_session"] == carried[-1]
