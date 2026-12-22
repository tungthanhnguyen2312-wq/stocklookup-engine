"""Focused regression tests for AGY-SHARE-EXDATE-R2-20261223.

Covers:
1. Reviewed exchange ex-right events config & strict loader (schema, allowed HTTPS hosts/subdomains,
   duplicate key rejection, Daily-path degradation to NOT_APPLIED without stopping materialization).
2. Temporal known_by (Vietnam calendar date of published_at) and ex_date <= session filtering.
3. Effects of CASH_DIVIDEND (clears downward gap unless share-changing event on same date),
   STOCK_DIVIDEND / BONUS (withholds stale official or provider count), RIGHTS_ISSUE (visible
   observe-only PENDING_RIGHTS_SHARES_NOT_REGISTERED_OBSERVE_ONLY for official AND provider
   authorities, cleared by registration after not_registered_as_of, stricter Round 1 withhold wins).
4. MBB post-session registration (2026-12-22 16:25 ICT) must not change 2026-12-22 result.
5. Price-witness & cash-event robustness (unreadable/truncated/malformed files skipped & recorded,
   never stop valuation), 60-session / earliest-anchor window bound, 5-field retention, and
   read-at-most-once per materialization.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

import stocklookup_core.financial.market_wide_current_shares_resolver as shares
from stocklookup_core.decision.investment_decision_workspace_projection import _valuation_view
from stocklookup_core.decision.private_local_valuation_index import (
    LOCAL_VALUATION_JS,
    index_record,
)
from stocklookup_core.decision.vowner_research_screen import _normalize_valuation_cell
from stocklookup_core.valuation.current_research_valuation_context import (
    evaluate_ticker_valuation,
    valuation_axis,
)
from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import (
    _build_metrics,
    _price_input,
    _share_from_resolver,
)
from stocklookup_core.valuation.provider_research_valuation import (
    PUBLIC_SURFACE,
    load_rights,
    project_surface,
)

VN_TZ = timezone(timedelta(hours=7))
CUTOFF_1222 = datetime.fromisoformat("2026-12-22T09:14:15.923155+00:00")
EXACT_VI_PENDING_RIGHTS = (
    "Giá đã điều chỉnh theo quyền mua nhưng cổ phiếu mới chưa phát hành xong, "
    "nên vốn hóa và P/E, P/B có thể thấp hơn thực tế."
)


def _runtime(root: Path, metadata, events=()) -> Path:
    evidence = root / "data" / "official-evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "share_basis_citations.jsonl").write_text("", encoding="utf-8")
    conn = sqlite3.connect(root / "vn_stock.db")
    conn.execute("CREATE TABLE metadata (ticker TEXT, exchange TEXT, shares_outstanding REAL, updated TEXT)")
    conn.execute("CREATE TABLE corporate_event_records (ticker TEXT, event_code TEXT, exright_date TEXT, coverage_status TEXT)")
    conn.executemany("INSERT INTO metadata VALUES (?, ?, ?, ?)", metadata)
    conn.executemany("INSERT INTO corporate_event_records VALUES (?, ?, ?, ?)", events)
    conn.commit()
    conn.close()
    return root


def _reg_row(ticker: str, shares_after: int, published_at: str, *, isin: str | None = None) -> dict:
    return {
        "ticker": ticker,
        "isin": isin or f"VN000000{ticker}9",
        "exchange": "HOSE",
        "change_direction": "INCREASE",
        "shares_change": 1000,
        "shares_after": shares_after,
        "share_concept": "ISSUED_SHARES",
        "reason_text": "Phát hành cổ phiếu",
        "reason_class": "STOCK_DIVIDEND",
        "published_at": published_at,
        "knowledge_timezone": "Asia/Ho_Chi_Minh",
        "source_url": "https://vsdc.vn/vi/ad/200382",
        "content_sha256": "a" * 64,
        "retrieved_at": "2026-11-24T02:55:10Z",
        "source": "vsdc_retained_registration_prototype/v1",
        "event_id": "vsdc_registration:" + "a" * 64,
    }


def _bar(day: str, close: float, *, volume: float = 1_000_000, low: float | None = None,
         high: float | None = None, retrieved_at: str | None = None) -> dict:
    return {
        "close": close,
        "low": low if low is not None else close,
        "high": high if high is not None else close,
        "volume": volume,
        "retrieved_at": retrieved_at or f"{day}T15:37:00+07:00",
    }


def _reviewed_row(**overrides) -> dict:
    base = {
        "ticker": "MSB",
        "event_type": "RIGHTS_ISSUE",
        "ex_date": "2026-12-08",
        "ratio_printed": "100:25",
        "source_url": "https://staticfile.hsx.vn/Uploads/UploadDocuments/2518537/sample.pdf",
        "page": 1,
        "published_at": "2026-12-02",
        "shares_registered": False,
        "not_registered_as_of": "2026-12-22",
        "reviewed_by": "test_reviewer",
        "limitation": "Test limitation; never computes adjusted count.",
    }
    base.update(overrides)
    return base


def _write_reviewed(path: Path, rows: list[dict], *, contract_version: str = shares.REVIEWED_EXCHANGE_EVENTS_CONTRACT) -> Path:
    path.write_text(
        json.dumps({"contract_version": contract_version, "events": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _write_ms_file(root: Path, dir_suffix: str, obs_session: str, ticker: str, close: float,
                   *, retrieved_at: str | None = None, raw_text: str | None = None) -> Path:
    d = root / "operations-review" / f"p3f9b-market-wide-exact-session-scaleout-{dir_suffix}"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "multi_source_exact_session_market_evidence.json"
    if raw_text is not None:
        p.write_text(raw_text, encoding="utf-8")
        return p
    payload = {
        "records": {
            ticker: {
                "observations": [
                    {
                        "source": "DNSE",
                        "status": "EXACT_SESSION_OBSERVED",
                        "observed_session": obs_session,
                        "retrieved_at": retrieved_at or f"{obs_session}T15:35:00+07:00",
                        "normalized": {"close_vnd": close, "low_vnd": close, "high_vnd": close, "volume": 500_000},
                    }
                ]
            }
        }
    }
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _write_event_ctx(root: Path, session_str: str, rows: list[dict], *, raw_text: str | None = None) -> Path:
    d = root / "operations-review" / f"current-official-event-context-integration-v1-{session_str.replace('-', '')}"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "current_official_event_context_artifact.json"
    if raw_text is not None:
        p.write_text(raw_text, encoding="utf-8")
        return p
    payload = {
        "contract_version": "current_official_event_context/v1",
        "artifact_identity": f"ctx:{session_str}",
        "research_session": session_str,
        "all_current_universe_event_records": rows,
        "excluded_noncurrent_or_official_only_event_records": [],
    }
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _owner_rows(ticker: str) -> list[dict]:
    base = {
        "ticker": ticker,
        "source_status": "provider_reported",
        "lineage_complete": True,
        "statement_scope": "consolidated",
        "period_end": "2026-09-30",
        "native_period_label": "2026-Q3",
        "knowledge_available_at": "2026-11-01T00:00:00+07:00",
        "knowledge_time_basis": "VENDOR_DATES_ONLY_NOT_PIT",
        "source_class": "V-OWNER",
        "monetary_basis": {
            "currency": "VND", "normalized_unit": "VND", "native_scale": "units",
            "multiplier_to_vnd": 1, "basis_status": "RESEARCH_CONTRACT_QUALIFIED",
            "basis_source": "V_OWNER_EXPLICIT_EXPORT_HEADER",
        },
        "source_lineage": {
            "provider": "VietstockOwner", "source_file": "sha256:" + "1" * 64,
            "source_sha256": "1" * 64, "snapshot_identity": "vowner:test", "fact_id": "f1",
        },
    }
    return [
        {**base, "canonical_metric": "attributable_net_income", "reported_value": 10_000_000_000_000.0,
         "period_start": "2025-10-01", "period_semantic_state": "TTM", "ttm_operand_provenance": ["o1"],
         "source_lineage": {**base["source_lineage"], "fact_id": "f_ni"}},
        {**base, "canonical_metric": "revenue", "reported_value": 80_000_000_000_000.0,
         "period_start": "2025-10-01", "period_semantic_state": "TTM", "ttm_operand_provenance": ["o2"],
         "source_lineage": {**base["source_lineage"], "fact_id": "f_rev"}},
        {**base, "canonical_metric": "parent_equity", "reported_value": 45_000_000_000_000.0,
         "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET",
         "source_lineage": {**base["source_lineage"], "fact_id": "f_peq"}},
        {**base, "canonical_metric": "total_equity", "reported_value": 50_000_000_000_000.0,
         "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET",
         "source_lineage": {**base["source_lineage"], "fact_id": "f_teq"}},
        {**base, "canonical_metric": "total_assets", "reported_value": 150_000_000_000_000.0,
         "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET",
         "source_lineage": {**base["source_lineage"], "fact_id": "f_ast"}},
        {**base, "canonical_metric": "borrowings_and_finance_leases", "reported_value": 20_000_000_000_000.0,
         "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET",
         "source_lineage": {**base["source_lineage"], "fact_id": "f_debt"}},
        {**base, "canonical_metric": "cash_and_cash_equivalents", "reported_value": 10_000_000_000_000.0,
         "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET",
         "source_lineage": {**base["source_lineage"], "fact_id": "f_cash"}},
    ]


def _make_valuation_record(resolved_row: dict, close_kvnd: float) -> dict:
    share = _share_from_resolver(resolved_row, None)
    snapshot = {"resolved_completed_session": "2026-12-22", "source": "DNSE", "snapshot_identity": "snap:test"}
    price = _price_input(
        {"disposition": "EXACT_SESSION_RETAINED",
         "observations": [{"session": "2026-12-22", "close": close_kvnd, "provider": "DNSE"}]},
        snapshot,
    )
    metrics = _build_metrics(entity="corporate", price=price, share=share,
                             financial={"authority": "UNAVAILABLE", "calculation_grade": False}, issuer=None)
    return {"ticker": resolved_row["ticker"], "entity_class": "corporate",
            "price_input": price, "share_basis_input": share,
            "financial_input": {"authority": "UNAVAILABLE", "calculation_grade": False},
            "metrics": metrics}


# ---------------------------------------------------------------------------
# 1. Seed config + strict loader validation + Daily degradation
# ---------------------------------------------------------------------------

def test_reviewed_config_loads_strictly_and_states_only_what_was_read():
    rows = shares.load_reviewed_exchange_ex_right_events()
    by_key = {(r["ticker"], r["event_type"]): r for r in rows}
    assert by_key[("BID", "STOCK_DIVIDEND")]["ex_date"] == "2026-12-08"
    assert by_key[("BID", "STOCK_DIVIDEND")]["ratio_printed"] == "100:17,9636"
    assert by_key[("MSB", "RIGHTS_ISSUE")]["ex_date"] == "2026-12-08"
    assert by_key[("NVL", "RIGHTS_ISSUE")]["published_at"] == "2026-10-23"
    assert by_key[("CMG", "STOCK_DIVIDEND")]["ex_date"] == "2026-12-23"
    assert by_key[("DHC", "BONUS")]["ex_date"] == "2026-12-24"
    for ticker in ("MSH", "SIP", "SJD", "VHC", "VMD", "PTC"):
        assert (ticker, "CASH_DIVIDEND") in by_key
    for row in rows:
        # A cash dividend says nothing about registration, and nobody but the reviewer is named.
        if row["event_type"] == "CASH_DIVIDEND":
            assert row["shares_registered"] is None
        assert not row["reviewed_by"].startswith("owner_")


@pytest.mark.parametrize("bad_url", [
    "http://staticfile.hsx.vn/doc.pdf",
    "https://example.com/doc.pdf",
    "https://hsx.vn/doc.pdf",
    "https://evil-hsx.vn/doc.pdf",
    "https://vsdc.vn.evil.com/doc.pdf",
    "https://user:pass@vsdc.vn/doc.pdf",
    "https://www.hsx.vn",
    "https://www.hsx.vn/",
])
def test_strict_loader_rejects_disallowed_urls(tmp_path, bad_url):
    p = _write_reviewed(tmp_path / "bad_url.json", [_reviewed_row(source_url=bad_url)])
    with pytest.raises(shares.ReviewedExchangeEventsError):
        shares.load_reviewed_exchange_ex_right_events(p)


@pytest.mark.parametrize("good_url", [
    "https://staticfile.hsx.vn/Uploads/doc.pdf",
    "https://cdn.staticfile.hsx.vn/Uploads/doc.pdf",
    "https://www.hsx.vn/Modules/Listed/Web/NewsView",
    "https://hnx.vn/vi-vn/thong-bao.html",
    "https://api.hnx.vn/v1/doc.pdf",
    "https://vsdc.vn/vi/ad/200382",
    "https://portal.vsdc.vn/vi/ad/200382",
])
def test_strict_loader_accepts_allowed_https_hosts_and_subdomains(tmp_path, good_url):
    p = _write_reviewed(tmp_path / "ok.json", [_reviewed_row(source_url=good_url)])
    assert len(shares.load_reviewed_exchange_ex_right_events(p)) == 1


@pytest.mark.parametrize("mutation", [
    {"event_type": "SPLIT"},
    {"ticker": "msb"},
    {"ex_date": "2026-12-8"},
    {"published_at": "2026-12-02T09:00:00+07:00"},
    {"page": 0},
    {"page": True},
    {"shares_registered": "false"},
    {"not_registered_as_of": "not-a-date"},
    {"ratio_printed": "   "},
    {"reviewed_by": ""},
    {"limitation": ""},
    {"extra_field": 1},
])
def test_strict_loader_rejects_malformed_rows_and_duplicates(tmp_path, mutation):
    p = _write_reviewed(tmp_path / "bad_row.json", [_reviewed_row(**mutation)])
    with pytest.raises(shares.ReviewedExchangeEventsError):
        shares.load_reviewed_exchange_ex_right_events(p)

    dup = _write_reviewed(tmp_path / "dup.json", [_reviewed_row(), _reviewed_row(ratio_printed="100:26")])
    with pytest.raises(shares.ReviewedExchangeEventsError, match="DUPLICATE_REVIEWED_EVENT_KEY"):
        shares.load_reviewed_exchange_ex_right_events(dup)


def test_daily_wrapper_degrades_malformed_or_duplicate_to_not_applied(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{truncated", encoding="utf-8")
    res_bad = shares.retained_reviewed_exchange_ex_right_events(bad, session_date="2026-12-22", known_by=CUTOFF_1222)
    assert res_bad["status"] == "NOT_APPLIED"
    assert "REVIEWED_EVENTS_LOAD_ERROR" in res_bad["reason"]
    assert res_bad["events"] == {}

    dup = _write_reviewed(tmp_path / "dup.json", [_reviewed_row(), _reviewed_row()])
    res_dup = shares.retained_reviewed_exchange_ex_right_events(dup, session_date="2026-12-22", known_by=CUTOFF_1222)
    assert res_dup["status"] == "NOT_APPLIED"
    assert "DUPLICATE_REVIEWED_EVENT_KEY" in res_dup["reason"]
    assert res_dup["events"] == {}


def test_reviewed_events_known_by_vn_date_and_session_ex_date_filtering(tmp_path):
    p = _write_reviewed(tmp_path / "ev.json", [
        _reviewed_row(ticker="MSB", published_at="2026-12-02", ex_date="2026-12-08"),
    ])
    # 2026-12-01T16:59:59Z == 2026-12-01T23:59:59+07:00 -> before VN date 2026-12-02 -> excluded
    before_vn = datetime(2026, 12, 1, 16, 59, 59, tzinfo=timezone.utc)
    assert shares.retained_reviewed_exchange_ex_right_events(p, session_date="2026-12-22", known_by=before_vn)["events"] == {}
    # 2026-12-01T17:00:00Z == 2026-12-02T00:00:00+07:00 -> on VN date 2026-12-02 -> included (if ex_date <= session)
    on_vn = datetime(2026, 12, 1, 17, 0, 0, tzinfo=timezone.utc)
    assert "MSB" in shares.retained_reviewed_exchange_ex_right_events(p, session_date="2026-12-08", known_by=on_vn)["events"]
    # Session before ex_date -> excluded
    assert shares.retained_reviewed_exchange_ex_right_events(p, session_date="2026-12-07", known_by=CUTOFF_1222)["events"] == {}


# ---------------------------------------------------------------------------
# 2. Effects: CASH_DIVIDEND, STOCK_DIVIDEND/BONUS, RIGHTS_ISSUE (official & provider)
# ---------------------------------------------------------------------------

def test_reviewed_cash_dividend_clears_gap_unless_share_changing_same_date(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("MSH", "HOSE", 112_521_020.0, "2026-08-14"),
            ("MIX", "HOSE", 50_000_000.0, "2026-08-14"),
        ],
    )
    closes = {
        "MSH": {"2026-11-25": _bar("2026-11-25", 40.0), "2026-11-26": _bar("2026-11-26", 33.4)},
        "MIX": {"2026-11-25": _bar("2026-11-25", 40.0), "2026-11-26": _bar("2026-11-26", 33.4)},
    }
    reviewed = [
        _reviewed_row(ticker="MSH", event_type="CASH_DIVIDEND", ex_date="2026-11-26",
                      ratio_printed="40%", published_at="2026-11-18",
                      shares_registered=None, not_registered_as_of=None),
        _reviewed_row(ticker="MIX", event_type="CASH_DIVIDEND", ex_date="2026-11-26",
                      ratio_printed="20%", published_at="2026-11-18",
                      shares_registered=None, not_registered_as_of=None),
        _reviewed_row(ticker="MIX", event_type="RIGHTS_ISSUE", ex_date="2026-11-26",
                      ratio_printed="10:2", published_at="2026-11-18",
                      shares_registered=False, not_registered_as_of="2026-12-22"),
    ]
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", known_by=CUTOFF_1222, daily_closes=closes,
        calendar_sessions=["2026-11-25", "2026-11-26"], reviewed_events=reviewed,
    )
    assert res["tickers"]["MSH"]["value"] == 112_521_020
    assert res["tickers"]["MSH"]["authority"] == "provider_reported_lagged"
    # MIX has BOTH cash dividend and RIGHTS_ISSUE on 2026-11-26 -> cash MUST NOT clear gap -> withheld!
    assert res["tickers"]["MIX"]["value"] is None
    assert res["tickers"]["MIX"]["authority"] == "provider_reported_stale"


def test_reviewed_stock_dividend_and_bonus_withhold_and_clear_on_newer_registration(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("BID", "HOSE", 7_280_065_210.0, "2026-08-14"),
            ("BON", "HOSE", 100_000_000.0, "2026-08-14"),
            ("CLR", "HOSE", 100_000_000.0, "2026-08-14"),
            ("PRV", "HOSE", 50_000_000.0, "2026-08-14"),
        ],
    )
    official_events = {
        "BID": [_reg_row("BID", 7_778_229_473, "2026-09-18T14:20:05+07:00")],
        # Unrelated registration published AFTER ex_date but <= not_registered_as_of -> still withheld!
        "BON": [_reg_row("BON", 105_000_000, "2026-12-15T14:00:00+07:00")],
        # Registration published AFTER not_registered_as_of -> cleared!
        "CLR": [_reg_row("CLR", 120_000_000, "2026-12-23T14:00:00+07:00")],
    }
    reviewed = [
        _reviewed_row(ticker="BID", event_type="STOCK_DIVIDEND", ex_date="2026-12-08",
                      ratio_printed="100:17,9636", published_at="2026-12-02",
                      shares_registered=False, not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="BON", event_type="BONUS", ex_date="2026-12-01",
                      ratio_printed="100:20", published_at="2026-11-25",
                      shares_registered=False, not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="CLR", event_type="BONUS", ex_date="2026-12-01",
                      ratio_printed="100:20", published_at="2026-11-25",
                      shares_registered=False, not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="PRV", event_type="STOCK_DIVIDEND", ex_date="2026-12-05",
                      ratio_printed="100:10", published_at="2026-11-28",
                      shares_registered=False, not_registered_as_of="2026-12-22"),
    ]
    res = shares.resolve_market_wide_shares(
        root, "2026-12-23", official_events=official_events,
        known_by=datetime(2026, 12, 23, 23, 59, tzinfo=VN_TZ), reviewed_events=reviewed,
    )
    assert res["tickers"]["BID"]["value"] is None
    assert res["tickers"]["BID"]["status"] == "registration_invalidated_by_share_event"
    assert res["tickers"]["BID"]["reason"].startswith(shares.REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX + ":")
    assert res["tickers"]["BON"]["value"] is None
    assert res["tickers"]["BON"]["status"] == "registration_invalidated_by_share_event"
    assert res["tickers"]["CLR"]["value"] == 120_000_000
    assert res["tickers"]["CLR"]["status"] == "dated_official_registration"
    assert res["tickers"]["PRV"]["value"] is None
    assert res["tickers"]["PRV"]["authority"] == "provider_reported_stale"


def test_reviewed_rights_issue_observe_only_official_and_provider_cleared_and_stricter_wins(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("MSB", "HOSE", 3_120_000_000.0, "2026-08-14"),  # official reg, rights pending -> observe-only
            ("NVL", "HOSE", 2_402_067_972.0, "2026-08-14"),  # official reg (unrelated later bond conv) -> observe-only
            ("PRV", "HOSE", 500_000_000.0, "2026-08-14"),    # provider lagged, rights pending -> observe-only
            ("CLR", "HOSE", 500_000_000.0, "2026-08-14"),    # cleared by registration after not_registered_as_of
            ("STR", "HOSE", 500_000_000.0, "2026-08-14"),    # already withheld by Round 1 price gap -> stricter wins
        ],
    )
    official_events = {
        "MSB": [_reg_row("MSB", 3_744_000_000, "2026-10-05T16:28:50+07:00", isin="VN000000MSB0")],
        "NVL": [_reg_row("NVL", 2_403_805_052, "2026-11-02T16:26:54+07:00", isin="VN000000NVL0")],
        "CLR": [_reg_row("CLR", 625_000_000, "2026-12-23T10:00:00+07:00", isin="VN000000CLR0")],
        "STR": [_reg_row("STR", 550_000_000, "2026-10-05T10:00:00+07:00", isin="VN000000STR0")],
    }
    closes = {
        "MSB": {"2026-12-07": _bar("2026-12-07", 12.0), "2026-12-08": _bar("2026-12-08", 11.4)},  # inside band
        "STR": {"2026-12-07": _bar("2026-12-07", 20.0), "2026-12-08": _bar("2026-12-08", 16.0)},  # -20% gap -> withheld
    }
    reviewed = [
        _reviewed_row(ticker="MSB", ex_date="2026-12-08", published_at="2026-12-02", not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="NVL", ex_date="2026-09-30", published_at="2026-10-23", ratio_printed="3:1", not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="PRV", ex_date="2026-12-08", published_at="2026-12-02", not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="CLR", ex_date="2026-12-08", published_at="2026-12-02", not_registered_as_of="2026-12-22"),
        _reviewed_row(ticker="STR", ex_date="2026-12-08", published_at="2026-12-02", not_registered_as_of="2026-12-22"),
    ]
    res = shares.resolve_market_wide_shares(
        root, "2026-12-23", official_events=official_events,
        known_by=datetime(2026, 12, 23, 23, 59, tzinfo=VN_TZ),
        daily_closes=closes, calendar_sessions=["2026-12-07", "2026-12-08"],
        reviewed_events=reviewed,
    )["tickers"]

    # MSB & NVL (official): visible + observe-only
    for tk, expected_val in (("MSB", 3_744_000_000), ("NVL", 2_403_805_052)):
        assert res[tk]["value"] == expected_val
        assert res[tk]["status"] == "dated_official_registration_pending_rights_observe_only"
        assert res[tk]["screen_eligible"] is False
        assert res[tk]["observe_only_reasons"] == [shares.PENDING_RIGHTS_OBSERVE_ONLY]
        ev = res[tk]["reviewed_ex_right_event_evidence"][0]
        assert ev["used_as_share_count"] is False and ev["inferred_share_count"] is None and ev["inferred_ratio"] is None

    # PRV (provider authority): visible + observe-only
    assert res["PRV"]["authority"] == "provider_reported_lagged"
    assert res["PRV"]["value"] == 500_000_000
    assert res["PRV"]["screen_eligible"] is False
    assert res["PRV"]["observe_only_reasons"] == [shares.PENDING_RIGHTS_OBSERVE_ONLY]

    # CLR (registration after not_registered_as_of): cleared!
    assert res["CLR"]["value"] == 625_000_000
    assert res["CLR"]["status"] == "dated_official_registration"
    assert res["CLR"].get("screen_eligible") is not False
    assert "observe_only_reasons" not in res["CLR"]

    # STR (Round 1 already withheld via price gap): stricter withheld result wins!
    assert res["STR"]["value"] is None
    assert res["STR"]["status"] == "registration_unproven_after_price_gap"

    # End-to-end downstream consumers for BOTH official (MSB) and provider (PRV)
    rights = load_rights()
    for tk, expected_status in (
        ("MSB", "OFFICIAL_REGISTERED_SHARES_PENDING_RIGHTS_OBSERVE_ONLY"),
        ("PRV", "PROVIDER_REPORTED_LAGGED"),
    ):
        val = _make_valuation_record(res[tk], 12.0)
        assert val["share_basis_input"]["status"] == expected_status
        assert val["share_basis_input"]["screen_eligible"] is False
        assert val["metrics"]["market_cap"]["value"] > 0
        assert val["metrics"]["market_cap"]["screen_eligible"] is False

        ctx = evaluate_ticker_valuation(
            ticker=tk, feature_record=None, valuation_record=val,
            decision_session="2026-12-22", provider_financial_rows=_owner_rows(tk),
            provider_valuation_rights=rights,
        )
        assert ctx["share_observe_only_reasons"] == [shares.PENDING_RIGHTS_OBSERVE_ONLY]
        for mid in ("market_cap", "P/E_TTM", "P/B", "BVPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EV/Sales"):
            m = ctx["methods"][mid]
            assert m["status"] == "RESEARCH_USABLE" and m["value"] > 0
            assert m["screen_eligible"] is False
            assert shares.PENDING_RIGHTS_OBSERVE_ONLY in m["warnings"]
        for mid in ("ROE_TTM", "ROA_TTM"):
            assert ctx["methods"][mid]["status"] == "RESEARCH_USABLE"
            assert ctx["methods"][mid].get("screen_eligible") is not False

        idx = index_record(tk, ctx, rights=rights)
        assert shares.PENDING_RIGHTS_OBSERVE_ONLY in idx["row_warnings"]
        for col in ("pe_ttm", "pb", "eps_ttm", "bvps", "ev_sales"):
            cell = idx["metrics"][col]
            assert cell["value"] > 0 and cell["screen_eligible"] is False
            sc = _normalize_valuation_cell(cell)
            assert sc["observe_only"] is True and sc["screen_eligible"] is False and sc["value"] > 0
        for col in ("roe_ttm", "roa_ttm"):
            assert idx["metrics"][col]["value"] > 0 and idx["metrics"][col]["screen_eligible"] is True

        axis = valuation_axis(
            ticker=tk, decision_session="2026-12-22", valuation_artifact=None,
            feature_store=None, row=ctx, freshness={"freshness_status": "CURRENT", "source_session": "2026-12-22"},
        )
        assert axis["readiness"] == "OBSERVE_ONLY" and axis["research_usable"] is False
        ws = _valuation_view({"valuation": axis})
        assert ws["share_observe_only_reasons"] == [shares.PENDING_RIGHTS_OBSERVE_ONLY]
        pub = project_surface(ws, surface=PUBLIC_SURFACE, rights=rights)
        assert pub["share_observe_only_reasons"] == [shares.PENDING_RIGHTS_OBSERVE_ONLY]

    assert shares.PENDING_RIGHTS_OBSERVE_ONLY in LOCAL_VALUATION_JS
    assert EXACT_VI_PENDING_RIGHTS in LOCAL_VALUATION_JS


# ---------------------------------------------------------------------------
# 3. MBB post-session registration (2026-12-22 16:25 ICT) must not change 2026-12-22
# ---------------------------------------------------------------------------

def test_mbb_post_session_1625_ict_registration_does_not_change_2026_12_22(tmp_path):
    root = _runtime(tmp_path / "rt", [("MBB", "HOSE", 10_068_749_885.0, "2026-08-14")])
    reg_before = _reg_row("MBB", 10_068_749_885, "2026-10-21T10:16:10+07:00", isin="VN000000MBB5")
    reg_post_session = _reg_row("MBB", 10_068_749_885 + 199_880_715, "2026-12-22T16:25:00+07:00", isin="VN000000MBB5")
    reg_post_session["shares_change"] = 199_880_715

    without_late = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events={"MBB": [reg_before]}, known_by=CUTOFF_1222,
    )["tickers"]["MBB"]
    with_late = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events={"MBB": [reg_before, reg_post_session]}, known_by=CUTOFF_1222,
    )["tickers"]["MBB"]
    assert without_late == with_late
    assert with_late["value"] == 10_068_749_885
    assert with_late["status"] == "dated_official_registration"
    assert with_late.get("screen_eligible") is not False


# ---------------------------------------------------------------------------
# 4. Robustness, bounding, 5 fields, and read-at-most-once
# ---------------------------------------------------------------------------

def test_unreadable_price_witness_and_cash_context_are_skipped_and_recorded(tmp_path):
    _write_ms_file(tmp_path, "20261218", "2026-12-18", "AAA", 20.0)
    _write_ms_file(tmp_path, "20261221", "2026-12-21", "AAA", 20.0, raw_text='{"records": {"AAA": truncated')
    _write_ms_file(tmp_path, "20261222", "2026-12-22", "AAA", 20.5)

    closes = shares.retained_unadjusted_daily_closes([tmp_path], "2026-12-22", known_by=CUTOFF_1222)
    assert closes["status"] == "APPLIED"
    assert closes["sessions_retained"] == ["2026-12-18", "2026-12-22"]
    assert closes["skipped_unreadable_count"] == 1
    assert "20261221" in closes["skipped_unreadable_files"][0]["file"]
    # Exactly the five fields retained per bar
    bar = closes["closes"]["AAA"]["2026-12-22"]
    assert set(bar.keys()) == {"close", "low", "high", "volume", "retrieved_at"}

    # Cash event context: one malformed, one valid -> skips malformed, continues
    _write_event_ctx(tmp_path, "2026-12-18", [
        {"ticker": "AAA", "event_type": "CASH_DIVIDEND", "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
         "ex_date": "2026-12-18", "official_observed_at": "2026-12-18T10:00:00Z"},
    ])
    _write_event_ctx(tmp_path, "2026-12-21", [], raw_text="not valid json!!!")
    cash = shares.retained_official_cash_dividend_events([tmp_path], "2026-12-22", known_by=CUTOFF_1222)
    assert cash["status"] == "APPLIED"
    assert "AAA" in cash["events"]
    assert cash["skipped_unreadable_count"] == 1
    assert "20261221" in cash["skipped_unreadable_files"][0]["file"]


def test_price_witness_window_bound_60_session_cap_and_earliest_date_bound(tmp_path):
    start = date(2026, 9, 1)
    for i in range(70):
        d = start + timedelta(days=i)
        iso = d.isoformat()
        _write_ms_file(tmp_path, iso.replace("-", ""), iso, "AAA", 10.0)
    last_iso = (start + timedelta(days=69)).isoformat()
    cutoff = datetime(2026, 12, 31, 23, 59, tzinfo=VN_TZ)

    # Without a tighter earliest_relevant_date: capped at 60 latest sessions
    capped = shares.retained_unadjusted_daily_closes([tmp_path], last_iso, known_by=cutoff)
    assert capped["files_read"] == 60
    assert capped["window_bound"]["policy"] == "LATEST_RETAINED_SESSIONS_CAP"
    assert capped["window_bound"]["max_sessions"] == 60
    assert capped["window_bound"]["files_excluded_by_bound"] == 10

    # With earliest_relevant_date = 5 days before last_iso: only 6 files (1 prior + 5 after) read!
    tight_anchor = (start + timedelta(days=64)).isoformat()
    bounded = shares.retained_unadjusted_daily_closes(
        [tmp_path], last_iso, known_by=cutoff, earliest_relevant_date=tight_anchor,
    )
    assert bounded["files_read"] == 6
    assert bounded["window_bound"]["policy"] == "EARLIEST_RELEVANT_DATE_BOUND"
    assert bounded["window_bound"]["files_excluded_by_bound"] == 64


def test_materialize_skips_bad_witness_degrades_bad_reviewed_and_reads_each_file_once(tmp_path, monkeypatch):
    from tools import derive_market_wide_current_valuation_input_scaleout as runner
    from stocklookup_core.evidence import official_source_registry as registry

    ev_root = tmp_path / "retained"
    cash_root = tmp_path / "cash_only"
    rt = _runtime(tmp_path / "rt", [("AAA", "HOSE", 1_000_000.0, "2026-08-14")])
    ctx_path = _write_event_ctx(ev_root, "2026-12-22", [
        {"ticker": "AAA", "event_type": "CASH_DIVIDEND", "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
         "ex_date": "2026-12-22", "official_observed_at": "2026-12-22T08:00:00Z"},
    ])
    ms_ok = _write_ms_file(ev_root, "20261221", "2026-12-21", "AAA", 20.0)
    ms_bad = _write_ms_file(ev_root, "20261222", "2026-12-22", "AAA", 20.0, raw_text="{bad")
    _write_event_ctx(cash_root, "2026-12-21", [], raw_text="{bad cash")
    bad_reviewed = tmp_path / "bad_reviewed.json"
    bad_reviewed.write_text('{"contract_version": "wrong", "events": []}', encoding="utf-8")

    # Track every open() call on retained files to verify at-most-once reads
    open_counts: dict[Path, int] = {}
    orig_open = Path.open

    def tracking_open(self, *args, **kwargs):
        resolved = self.resolve()
        if resolved in {ctx_path.resolve(), ms_ok.resolve(), ms_bad.resolve()}:
            open_counts[resolved] = open_counts.get(resolved, 0) + 1
        return orig_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", tracking_open)
    reg = registry.load_registry()
    reg["feature_flags"]["vsdc_hose_share_staleness_prototype"] = False
    monkeypatch.setattr(registry, "load_registry", lambda: reg)
    monkeypatch.setattr(runner, "_verify_sources", lambda *a: None)
    monkeypatch.setattr(runner, "official_event_windows", lambda *a, **kw: {})
    monkeypatch.setattr(runner, "attach_shadow_proxy_valuation", lambda **kw: kw["authoritative_artifact"])

    def fake_build(**kw):
        return {
            "valuation_session": "2026-12-22",
            "coverage": {
                "universe_denominator": 1, "denominator_reconciles": True,
                "unexplained_denominator_drift": 0, "price_ready": 1,
                "share_authority_tiers": {}, "research_share_eligible": 1, "share_ready": 0,
                "financial_authority_tiers": {}, "entity_classes": {},
                "metric_ready_counts": {}, "metric_research_usable_counts": {},
                "metric_blocked_counts": {}, "metric_not_applicable_counts": {},
                "blocked_reason_counts": {}, "sector_archetype_breakdown": {},
            },
            "value_strategy_readiness": {},
            "authority_boundary": {},
            "records": {},
        }

    monkeypatch.setattr(runner, "build_current_valuation_artifact", fake_build)
    monkeypatch.setattr(runner, "_load", lambda p: {"resolved_completed_session": "2026-12-22", "retained_snapshot_session": "2026-12-22"})

    art = runner.materialize(
        tmp_path / "out" / "val.json",
        price=tmp_path / "price.json",
        fundamental=tmp_path / "fund.json",
        shares=tmp_path / "shares.json",
        p3e=tmp_path / "p3e.json",
        official_universe=None,
        runtime_root=rt,
        report=tmp_path / "out" / "rep.json",
        official_event_roots=[ev_root],
        official_event_context=ctx_path,
        known_by=CUTOFF_1222,
        reviewed_events_path=bad_reviewed,
    )
    inv = art["retained_provider_share_inventory"]
    assert inv["reviewed_exchange_ex_right_events"]["status"] == "NOT_APPLIED"
    assert "CONTRACT_VERSION_MISMATCH" in inv["reviewed_exchange_ex_right_events"]["reason"]
    pw = inv["price_band_witness"]
    assert pw["skipped_unreadable_count"] == 1
    assert "20261222" in pw["skipped_unreadable_files"][0]["file"]
    assert pw["cash_dividend_tickers_retained"] == 1
    # Every retained file read at most ONCE (ctx_path reused for both share+cash+event_windows!)
    for tracked, count in open_counts.items():
        assert count <= 1, (tracked, count)
    assert open_counts.get(ctx_path.resolve()) == 1

    # Also test malformed cash_event_roots does not stop materialization and records skipped file
    art_cash = runner.materialize(
        tmp_path / "out" / "val2.json",
        price=tmp_path / "price.json",
        fundamental=tmp_path / "fund.json",
        shares=tmp_path / "shares.json",
        p3e=tmp_path / "p3e.json",
        official_universe=None,
        runtime_root=rt,
        report=tmp_path / "out" / "rep2.json",
        official_event_roots=[ev_root],
        cash_event_roots=[cash_root],
        known_by=CUTOFF_1222,
        reviewed_events_path=bad_reviewed,
    )
    pw2 = art_cash["retained_provider_share_inventory"]["price_band_witness"]
    assert pw2["cash_skipped_unreadable_count"] == 1
    assert "20261221" in pw2["cash_skipped_unreadable_files"][0]["file"]
