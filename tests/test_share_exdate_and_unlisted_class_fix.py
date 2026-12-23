"""Focused regression tests for AGY-SHARE-EXDATE-FIX-20261223.

Covers:
1. Post-registration share-changing event invalidation across every lane (ledger, official events,
   VSDC entitlement notices), including L2 corroborated registrations and boundary dates.
2. Unadjusted daily-close price-band witness (BID-like), same-day retrieval proof, cash-dividend
   clearing, resumption/first-day exclusion, UPCoM VWAP bounds, and HNX->HOSE venue transfer.
3. Unlisted share class observe-only hold (MSN-like) vs rights awaiting listing (MBB-like).
4. Unknown/naive known_by fail-closed guards.
5. End-to-end consumer reaction across valuation artifact, current research valuation context,
   private LOCAL valuation index (with Vietnamese explanations), V-OWNER research screen,
   workspace projection, and public surface projection.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import stocklookup_core.financial.market_wide_current_shares_resolver as shares
from stocklookup_core.decision.investment_decision_workspace_projection import _valuation_view
from stocklookup_core.decision.private_local_valuation_index import (
    LOCAL_VALUATION_JS,
    index_record,
)
from stocklookup_core.decision.vowner_research_screen import _normalize_valuation_cell
from stocklookup_core.evidence.scheduled_venue_transfer import VenueTransfer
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
CUTOFF_1222 = datetime(2026, 12, 22, 23, 59, 59, tzinfo=VN_TZ)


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
         high: float | None = None, retrieved_at: str | None = None, **extra) -> dict:
    return {
        "close": close,
        "low": low if low is not None else close,
        "high": high if high is not None else close,
        "volume": volume,
        "retrieved_at": retrieved_at or f"{day}T15:37:00+07:00",
        "source": "multi_source_exact_session_market_evidence/v1",
        **extra,
    }


# ---------------------------------------------------------------------------
# 1. Post-registration share-changing event across all lanes + boundary dates
# ---------------------------------------------------------------------------

def test_post_registration_event_invalidates_across_all_lanes_and_l2(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("LGR", "HOSE", 1000.0, "2026-08-14"),   # ledger ISS after reg
            ("OFC", "HNX", 1000.0, "2026-08-14"),    # official context BONUS after reg
            ("NTC", "HOSE", 1000.0, "2026-08-14"),   # VSDC entitlement notice after reg
            ("L2T", "HOSE", 1000.0, "2026-08-14"),   # L2 corroborated pre-obs reg + later event
        ],
        events=[("LGR", "ISS", "2026-12-08", "complete")],
    )
    events = {
        "LGR": [_reg_row("LGR", 2000, "2026-09-18T14:20:05+07:00")],
        "OFC": [
            _reg_row("OFC", 2000, "2026-08-26T10:00:00+07:00"),
            {"event_id": "OFC:BONUS:2026-12-17", "event_type": "BONUS", "ex_date": "2026-12-17",
             "source": "hnx_official_rights_event_index/v1", "official_observed_at": "2026-12-22T08:42:25Z"},
        ],
        "NTC": [
            _reg_row("NTC", 2000, "2026-09-18T14:20:05+07:00"),
            {"event_id": "vsdc_notice:123", "event_type": "STOCK_DIVIDEND", "ex_date": None,
             "source": "vsdc_retained_notice_prototype/v1", "source_url": "https://vsdc.vn/vi/ad/209999",
             "content_sha256": "b" * 64, "retrieved_at": "2026-12-10T08:00:00Z",
             "withholding_date_inference": {
                 "date": "2026-12-09", "classification": "INFERENCE",
                 "method": "RECORD_DATE_ENTITLEMENT_UPPER_BOUND",
             }},
        ],
        "L2T": [
            _reg_row("L2T", 2500, "2026-07-03T16:54:35+07:00"),  # pre-observation L2 path
            {"event_id": "L2T:RIGHTS:2026-12-08", "event_type": "RIGHTS", "ex_date": "2026-12-08",
             "source": "hnx_official_rights_event_index/v1", "official_observed_at": "2026-12-22T08:42:25Z"},
        ],
    }
    exchange = {
        "L2T": {"value": 2500, "field": "exchange_outstanding_volume",
                "known_at": "2026-12-22T08:42:32Z", "source": "hose_public_stock_master/v1"},
    }
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events=events, exchange_observations=exchange, known_by=CUTOFF_1222,
    )
    for tk, expected_ex, expected_reg in (
        ("LGR", "2026-12-08", "2026-09-18"),
        ("OFC", "2026-12-17", "2026-08-26"),
        ("NTC", "2026-12-09", "2026-09-18"),
        ("L2T", "2026-12-08", "2026-07-03"),
    ):
        row = res["tickers"][tk]
        assert row["authority"] == "official_registered_shares"
        assert row["value"] is None
        assert row["status"] == "registration_invalidated_by_share_event"
        assert expected_ex in row["reason"] and expected_reg in row["reason"]
        assert row["reason"].startswith(shares.REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX + ":")
        assert row["post_registration_share_events"]


def test_event_date_boundaries_on_after_before_and_no_event(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("EXON", "HOSE", 1000.0, "2026-08-14"),   # event exactly on session -> invalidate
            ("AFT", "HOSE", 1000.0, "2026-08-14"),    # event after session -> keep
            ("BEF", "HOSE", 1000.0, "2026-08-14"),    # event before registration -> keep
            ("CLN", "HOSE", 1000.0, "2026-08-14"),    # no event -> keep
        ],
    )
    events = {
        "EXON": [
            _reg_row("EXON", 2000, "2026-09-18T14:20:05+07:00"),
            {"event_id": "EXON:BONUS:2026-12-22", "event_type": "BONUS", "ex_date": "2026-12-22",
             "source": "hnx_official_rights_event_index/v1"},
        ],
        "AFT": [
            _reg_row("AFT", 2000, "2026-09-18T14:20:05+07:00"),
            {"event_id": "AFT:STOCK_DIVIDEND:2026-12-23", "event_type": "STOCK_DIVIDEND", "ex_date": "2026-12-23",
             "source": "hnx_official_rights_event_index/v1"},
        ],
        "BEF": [
            _reg_row("BEF", 2000, "2026-11-09T14:20:05+07:00"),
            {"event_id": "BEF:BONUS:2026-10-20", "event_type": "BONUS", "ex_date": "2026-10-20",
             "source": "hnx_official_rights_event_index/v1"},
        ],
        "CLN": [_reg_row("CLN", 2000, "2026-09-18T14:20:05+07:00")],
    }
    res = shares.resolve_market_wide_shares(root, "2026-12-22", official_events=events, known_by=CUTOFF_1222)
    assert res["tickers"]["EXON"]["value"] is None
    assert "ex_date=2026-12-22" in res["tickers"]["EXON"]["reason"]
    assert res["tickers"]["AFT"]["value"] == 2000 and res["tickers"]["AFT"]["status"] == "dated_official_registration"
    assert res["tickers"]["BEF"]["value"] == 2000 and res["tickers"]["BEF"]["status"] == "dated_official_registration"
    assert res["tickers"]["CLN"]["value"] == 2000 and res["tickers"]["CLN"]["status"] == "dated_official_registration"


# ---------------------------------------------------------------------------
# 2. Price witness: BID-like, cash dividend gap, resumption, venue change, unadjusted proof
# ---------------------------------------------------------------------------

def test_bid_like_price_witness_marks_unproven_without_inferring_ratio(tmp_path):
    root = _runtime(tmp_path / "rt", [("BID", "HSX", 7_280_065_210.0, "2026-08-14")])
    events = {"BID": [_reg_row("BID", 7_778_229_473, "2026-09-18T14:20:05+07:00")]}
    closes = {
        "BID": {
            "2026-12-07": _bar("2026-12-07", 29.35),
            "2026-12-08": _bar("2026-12-08", 24.50),  # -16.52% > HOSE 7% + 0.5%
        }
    }
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events=events, known_by=CUTOFF_1222,
        daily_closes=closes, calendar_sessions=["2026-12-07", "2026-12-08"],
    )
    row = res["tickers"]["BID"]
    assert row["authority"] == "official_registered_shares"
    assert row["value"] is None
    assert row["status"] == "registration_unproven_after_price_gap"
    assert row["reason"].startswith(shares.PRICE_GAP_SHARE_UNPROVEN_PREFIX + ":")
    assert "2026-12-08" in row["reason"] and "2026-09-18" in row["reason"]
    ev = row["price_witness_evidence"]
    assert ev["used_as_share_count"] is False
    assert ev["inferred_share_count"] is None
    assert ev["inferred_ratio"] is None
    assert ev["venue"] == "HOSE" and ev["venue_band_pct"] == 7

    # Back-adjusted / next-day-retrieved close fails the unadjusted proof -> must NOT trigger
    later_closes = {
        "BID": {
            "2026-12-07": _bar("2026-12-07", 29.35, retrieved_at="2026-12-08T15:37:00+07:00"),
            "2026-12-08": _bar("2026-12-08", 24.50),
        }
    }
    res_adj = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events=events, known_by=CUTOFF_1222,
        daily_closes=later_closes, calendar_sessions=["2026-12-07", "2026-12-08"],
    )
    assert res_adj["tickers"]["BID"]["value"] == 7_778_229_473


def test_cash_dividend_clears_downward_gap_unless_share_event_or_late_known(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("CSH", "HNX", 1_000_000.0, "2026-08-14"),
            ("UNC", "HNX", 1_000_000.0, "2026-08-14"),
            ("LAT", "HNX", 1_000_000.0, "2026-08-14"),
        ],
    )
    closes = {
        tk: {"2026-12-10": _bar("2026-12-10", 10.80), "2026-12-11": _bar("2026-12-11", 9.50)}
        for tk in ("CSH", "UNC", "LAT")
    }
    cash = {
        "CSH": [{"event_type": "CASH_DIVIDEND", "ex_date": "2026-12-11", "official_observed_at": "2026-12-11T10:00:00Z"}],
        "LAT": [{"event_type": "CASH_DIVIDEND", "ex_date": "2026-12-11", "official_observed_at": "2026-12-23T10:00:00Z"}],
    }
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", known_by=CUTOFF_1222, daily_closes=closes, cash_events=cash,
        calendar_sessions=["2026-12-10", "2026-12-11"],
    )
    assert res["tickers"]["CSH"]["value"] == 1_000_000  # cleared by explaining cash dividend
    assert res["tickers"]["UNC"]["value"] is None and res["tickers"]["UNC"]["authority"] == "provider_reported_stale"
    assert res["tickers"]["LAT"]["value"] is None  # future-known cash dividend cannot clear


def test_unread_cash_dividend_cannot_explain_a_drop_only_new_shares_can(tmp_path):
    """TMB 2026-12-22: cash dividend and a 100:183 bonus on one ex-date, 85.0 to 23.6."""
    root = _runtime(tmp_path / "rt", [
        ("TMB", "HNX", 15_000_000.0, "2026-08-14"),
        ("CFM", "HNX", 1_000_000.0, "2026-08-14"),
        ("BIG", "HNX", 1_000_000.0, "2026-08-14"),
    ])
    closes = {
        tk: {"2026-12-21": _bar("2026-12-21", before), "2026-12-22": _bar("2026-12-22", after)}
        for tk, before, after in (("TMB", 85.0, 23.6), ("CFM", 11.6, 9.7), ("BIG", 85.0, 23.6))
    }
    cash = {tk: [{"event_type": "CASH_DIVIDEND", "ex_date": "2026-12-22",
                  "official_observed_at": "2026-12-21T08:42:47Z"}] for tk in ("TMB", "CFM")}
    read_notice = [{
        "ticker": "BIG", "event_type": "CASH_DIVIDEND", "ex_date": "2026-12-22",
        "published_at": "2026-12-15", "ratio_printed": "55,000 VND/share",
        "shares_registered": None, "not_registered_as_of": None}]
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", known_by=CUTOFF_1222, daily_closes=closes, cash_events=cash,
        calendar_sessions=["2026-12-21", "2026-12-22"], reviewed_events=read_notice,
    )["tickers"]
    assert res["TMB"]["value"] is None and res["TMB"]["authority"] == "provider_reported_stale"
    assert res["CFM"]["value"] == 1_000_000  # an ordinary cash dividend still explains its gap
    assert res["BIG"]["value"] == 1_000_000  # a large cash dividend counts once the notice was read


def test_venue_change_hnx_to_hose_uses_date_valid_band_and_ignores_transfer_debut(tmp_path):
    transfer = VenueTransfer(
        transfer_id="HNX_TO_HOSE_TEST",
        from_exchange="HNX",
        to_exchange="HOSE",
        scope_listing_codes=frozenset({"HNX"}),
        last_from_exchange_session="2026-12-23",
        scheduled_no_trading_sessions=frozenset({"2026-12-24", "2026-12-25"}),
        first_to_exchange_session="2026-12-28",
        tickers=frozenset({"MVT"}),
        membership_status="CONFIRMED",
    )
    root = _runtime(tmp_path / "rt", [("MVT", "HNX", 10_000_000.0, "2026-08-14")])
    cal = ["2026-12-22", "2026-12-23", "2026-12-28", "2026-12-29"]

    # 1) -9% on 2026-12-23 (still HNX, 10% band): legal, NOT flagged!
    closes_hnx = {
        "MVT": {
            "2026-12-22": _bar("2026-12-22", 20.0),
            "2026-12-23": _bar("2026-12-23", 18.2),  # -9.0% within HNX 10%
        }
    }
    res_hnx = shares.resolve_market_wide_shares(
        root, "2026-12-23", known_by=datetime(2026, 12, 23, 23, 59, tzinfo=VN_TZ),
        daily_closes=closes_hnx, calendar_sessions=cal, venue_transfers=(transfer,),
    )
    assert res_hnx["tickers"]["MVT"]["value"] == 10_000_000

    # 2) -15% on 2026-12-28 (first HOSE session after venue transfer): venue changed -> NOT flagged!
    closes_debut = {
        "MVT": {
            "2026-12-23": _bar("2026-12-23", 20.0),
            "2026-12-28": _bar("2026-12-28", 17.0),
        }
    }
    res_debut = shares.resolve_market_wide_shares(
        root, "2026-12-28", known_by=datetime(2026, 12, 28, 23, 59, tzinfo=VN_TZ),
        daily_closes=closes_debut, calendar_sessions=cal, venue_transfers=(transfer,),
    )
    assert res_debut["tickers"]["MVT"]["value"] == 10_000_000

    # 3) -9% on 2026-12-29 (now HOSE, 7% band): beyond HOSE 7% + 0.5% -> FLAGGED!
    closes_hose = {
        "MVT": {
            "2026-12-28": _bar("2026-12-28", 20.0),
            "2026-12-29": _bar("2026-12-29", 18.2),  # -9.0% > HOSE 7.5%
        }
    }
    res_hose = shares.resolve_market_wide_shares(
        root, "2026-12-29", known_by=datetime(2026, 12, 29, 23, 59, tzinfo=VN_TZ),
        daily_closes=closes_hose, calendar_sessions=cal, venue_transfers=(transfer,),
    )
    row = res_hose["tickers"]["MVT"]
    assert row["value"] is None and row["authority"] == "provider_reported_stale"
    assert row["price_witness_evidence"]["venue"] == "HOSE"
    assert row["price_witness_evidence"]["venue_band_pct"] == 7


def test_upcom_vwap_bounds_and_resumption_not_flagged(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [("UPC", "UPCOM", 5_000_000.0, "2026-08-14"), ("RSP", "HOSE", 5_000_000.0, "2026-08-14")],
    )
    # UPCoM: close 5.60 -> 4.70 (-16.07%), but prev low was 5.30 -> 4.70 is only -11.32% vs low (VWAP legal)
    # RSP: non-consecutive sessions (resumption after halt) -> NOT flagged
    closes = {
        "UPC": {
            "2026-11-18": _bar("2026-11-18", 5.60, low=5.30, high=5.60),
            "2026-11-19": _bar("2026-11-19", 4.70),
        },
        "RSP": {
            "2026-11-16": _bar("2026-11-16", 20.0),
            "2026-11-19": _bar("2026-11-19", 16.0),  # skipped Nov 17-18 -> resumption
        },
    }
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", known_by=CUTOFF_1222, daily_closes=closes,
        calendar_sessions=["2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19"],
    )
    assert res["tickers"]["UPC"]["value"] == 5_000_000
    assert res["tickers"]["RSP"]["value"] == 5_000_000


def test_unknown_or_naive_known_by_fails_closed(tmp_path):
    root = _runtime(tmp_path / "rt", [("BID", "HOSE", 1000.0, "2026-08-14")])
    with pytest.raises(ValueError, match="VSDC_REGISTRATION_KNOWN_BY_REQUIRED"):
        shares.resolve_market_wide_shares(
            root, "2026-12-22",
            official_events={"BID": [_reg_row("BID", 2000, "2026-09-18T14:20:05+07:00")]},
            known_by=None,
        )
    with pytest.raises(ValueError, match="PRICE_WITNESS_KNOWN_BY_REQUIRED"):
        shares.resolve_market_wide_shares(
            root, "2026-12-22",
            daily_closes={"BID": {"2026-12-07": _bar("2026-12-07", 29.35)}},
            known_by=None,
        )
    with pytest.raises(ValueError, match="PRICE_WITNESS_KNOWN_BY_REQUIRES_TIMEZONE"):
        shares.retained_unadjusted_daily_closes([tmp_path], "2026-12-22", known_by=datetime(2026, 12, 22, 17, 0))
    with pytest.raises(ValueError, match="OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE"):
        shares.retained_official_cash_dividend_events([tmp_path], "2026-12-22", known_by=datetime(2026, 12, 22, 17, 0))


# ---------------------------------------------------------------------------
# 3. Unlisted share class (MSN-like) vs rights awaiting listing (MBB-like)
# ---------------------------------------------------------------------------

def test_msn_unlisted_class_observe_only_while_mbb_stays_screen_eligible(tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("MSN", "HOSE", 1_460_374_611.0, "2026-08-14"),
            ("MBB", "HOSE", 10_068_749_885.0, "2026-08-14"),
        ],
    )
    events = {
        "MSN": [_reg_row("MSN", 1_534_951_081, "2026-07-03T16:54:35+07:00", isin="VN000000MSN0")],
        "MBB": [_reg_row("MBB", 10_068_749_885, "2026-10-21T10:16:10+07:00", isin="VN000000MBB5")],
    }
    exchange = {
        "MSN": {
            "value": 1_534_951_081, "listing_registration_volume": 1_460_374_611,
            "field": "exchange_outstanding_volume", "known_at": "2026-12-22T08:42:32Z",
            "source": "hose_public_stock_master/v1",
        },
        "MBB": {
            "value": 10_068_749_885, "listing_registration_volume": 9_263_249_895,
            "field": "exchange_outstanding_volume", "known_at": "2026-12-22T08:42:32Z",
            "source": "hose_public_stock_master/v1",
        },
    }
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events=events, exchange_observations=exchange, known_by=CUTOFF_1222,
    )
    msn = res["tickers"]["MSN"]
    assert msn["authority"] == "official_registered_shares"
    assert msn["value"] == 1_534_951_081  # kept visible
    assert msn["status"] == "dated_official_registration_unlisted_class_observe_only"
    assert msn["screen_eligible"] is False
    assert msn["observe_only_reasons"] == [shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY]
    assert msn["unlisted_share_class_evidence"]["used_as_share_count"] is False

    mbb = res["tickers"]["MBB"]
    assert mbb["authority"] == "official_registered_shares"
    assert mbb["value"] == 10_068_749_885
    assert mbb["status"] == "dated_official_registration"
    assert mbb.get("screen_eligible") is not False
    assert "observe_only_reasons" not in mbb


# ---------------------------------------------------------------------------
# 4. End-to-end consumer reaction: valuation, index, screen, private & public projections
# ---------------------------------------------------------------------------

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


def test_every_consumer_reacts_to_missing_count_and_unlisted_class(monkeypatch, tmp_path):
    root = _runtime(
        tmp_path / "rt",
        [
            ("BID", "HOSE", 7_280_065_210.0, "2026-08-14"),
            ("MSN", "HOSE", 1_460_374_611.0, "2026-08-14"),
        ],
    )
    events = {
        "BID": [_reg_row("BID", 7_778_229_473, "2026-09-18T14:20:05+07:00", isin="VN000000BID9")],
        "MSN": [_reg_row("MSN", 1_534_951_081, "2026-07-03T16:54:35+07:00", isin="VN000000MSN0")],
    }
    exchange = {
        "MSN": {
            "value": 1_534_951_081, "listing_registration_volume": 1_460_374_611,
            "field": "exchange_outstanding_volume", "known_at": "2026-12-22T08:42:32Z",
            "source": "hose_public_stock_master/v1",
        },
    }
    closes = {
        "BID": {"2026-12-07": _bar("2026-12-07", 29.35), "2026-12-08": _bar("2026-12-08", 24.50)},
    }
    resolved = shares.resolve_market_wide_shares(
        root, "2026-12-22", official_events=events, exchange_observations=exchange,
        known_by=CUTOFF_1222, daily_closes=closes, calendar_sessions=["2026-12-07", "2026-12-08"],
    )["tickers"]
    rights = load_rights()

    # --- BID: missing share count -> share-based metrics withheld with reason; ROE/ROA stay ---
    bid_val = _make_valuation_record(resolved["BID"], 23.65)
    assert bid_val["metrics"]["market_cap"]["value"] is None
    assert bid_val["metrics"]["market_cap"]["status"] == "BLOCKED"
    assert any(r.startswith(shares.PRICE_GAP_SHARE_UNPROVEN_PREFIX + ":") for r in bid_val["metrics"]["market_cap"]["blocked_reasons"])

    bid_ctx = evaluate_ticker_valuation(
        ticker="BID", feature_record=None, valuation_record=bid_val,
        decision_session="2026-12-22", provider_financial_rows=_owner_rows("BID"),
        provider_valuation_rights=rights,
    )
    for mid in ("market_cap", "P/E_TTM", "P/B", "BVPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EV/Sales"):
        m = bid_ctx["methods"][mid]
        assert m["value"] is None and m["status"] != "RESEARCH_USABLE", mid
        assert any(r.startswith(shares.PRICE_GAP_SHARE_UNPROVEN_PREFIX + ":") for r in (m.get("blocker_reason_codes") or [])), (mid, m)
    for mid in ("ROE_TTM", "ROA_TTM"):
        assert bid_ctx["methods"][mid]["status"] == "RESEARCH_USABLE" and bid_ctx["methods"][mid]["value"] > 0

    bid_idx = index_record("BID", bid_ctx, rights=rights)
    assert bid_idx["share_status"] == "OFFICIAL_REGISTERED_SHARES_UNPROVEN_PRICE_GAP"
    for col in ("pe_ttm", "pb", "eps_ttm", "bvps", "ev_sales"):
        assert bid_idx["metrics"][col]["value"] is None
        assert any(r.startswith(shares.PRICE_GAP_SHARE_UNPROVEN_PREFIX + ":") for r in bid_idx["metrics"][col]["blocker_reason_codes"])
    for col in ("roe_ttm", "roa_ttm"):
        assert bid_idx["metrics"][col]["value"] > 0 and bid_idx["metrics"][col]["screen_eligible"] is True

    # --- MSN: unlisted share class -> visible values, observe-only & not screen-eligible; ROE/ROA stay eligible ---
    msn_val = _make_valuation_record(resolved["MSN"], 63.10)
    assert msn_val["metrics"]["market_cap"]["value"] > 0
    assert msn_val["metrics"]["market_cap"]["screen_eligible"] is False

    msn_ctx = evaluate_ticker_valuation(
        ticker="MSN", feature_record=None, valuation_record=msn_val,
        decision_session="2026-12-22", provider_financial_rows=_owner_rows("MSN"),
        provider_valuation_rights=rights,
    )
    assert msn_ctx["share_status"] == "OFFICIAL_REGISTERED_SHARES_UNLISTED_CLASS_OBSERVE_ONLY"
    assert msn_ctx["share_observe_only_reasons"] == [shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY]
    for mid in ("market_cap", "P/E_TTM", "P/B", "BVPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EV/Sales"):
        m = msn_ctx["methods"][mid]
        assert m["status"] == "RESEARCH_USABLE" and m["value"] > 0
        assert m["screen_eligible"] is False
        assert shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY in m["warnings"]
    for mid in ("ROE_TTM", "ROA_TTM"):
        assert msn_ctx["methods"][mid]["status"] == "RESEARCH_USABLE"
        assert msn_ctx["methods"][mid].get("screen_eligible") is not False

    # 2026-12-23 Daily failure: a structured research-lead warning on P/E_TTM must merge with the share labels.
    from stocklookup_core.valuation import current_valuation_denominator_integrity as integrity
    with monkeypatch.context() as patched:
        patched.setattr(integrity, "_research_leads", lambda: [
            {"ticker": "MSN", "available_from_session": "2026-12-02", "source_pointer": "task: note"}])
        lead_ctx = evaluate_ticker_valuation(
            ticker="MSN", feature_record=None, valuation_record=msn_val,
            decision_session="2026-12-22", provider_financial_rows=_owner_rows("MSN"),
            provider_valuation_rights=rights,
        )
    lead_warnings = lead_ctx["methods"]["P/E_TTM"]["warnings"]
    assert [w["code"] for w in lead_warnings if isinstance(w, dict)] == ["non_recurring_research_candidate"]
    assert shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY in lead_warnings
    assert lead_ctx["methods"]["P/E_TTM"]["value"] == msn_ctx["methods"]["P/E_TTM"]["value"]

    # Private LOCAL valuation index + V-OWNER screen
    msn_idx = index_record("MSN", msn_ctx, rights=rights)
    assert shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY in msn_idx["row_warnings"]
    for col in ("pe_ttm", "pb", "eps_ttm", "bvps", "ev_sales"):
        cell = msn_idx["metrics"][col]
        assert cell["value"] > 0 and cell["screen_eligible"] is False
        assert any(shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY in r for r in cell["screen_ineligible_reasons"])
        sc = _normalize_valuation_cell(cell)
        assert sc["observe_only"] is True and sc["screen_eligible"] is False and sc["value"] > 0
    for col in ("roe_ttm", "roa_ttm"):
        assert msn_idx["metrics"][col]["value"] > 0 and msn_idx["metrics"][col]["screen_eligible"] is True

    # Workspace & Public projection
    freshness = {"freshness_status": "CURRENT", "source_session": "2026-12-22"}
    axis = valuation_axis(
        ticker="MSN", decision_session="2026-12-22", valuation_artifact=None,
        feature_store=None, row=msn_ctx, freshness=freshness,
    )
    assert axis["readiness"] == "OBSERVE_ONLY"
    assert axis["research_usable"] is False
    assert axis["applicable_methods"]["P/E_TTM"]["screen_eligible"] is False
    ws_val = _valuation_view({"valuation": axis})
    assert ws_val["readiness"] == "OBSERVE_ONLY"
    assert ws_val["share_observe_only_reasons"] == [shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY]
    assert ws_val["method_diagnostics"]["P/E_TTM"]["screen_eligible"] is False

    pub = project_surface(ws_val, surface=PUBLIC_SURFACE, rights=rights)
    assert pub["share_observe_only_reasons"] == [shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY]
    assert pub["method_diagnostics"]["P/E_TTM"]["value"] is None
    assert pub["method_diagnostics"]["market_cap"]["screen_eligible"] is False

    # Vietnamese explanations present in LOCAL_VALUATION_JS for all three reason codes
    for code in (
        shares.UNLISTED_SHARE_CLASS_OBSERVE_ONLY,
        shares.REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX,
        shares.PRICE_GAP_SHARE_UNPROVEN_PREFIX,
    ):
        assert code in LOCAL_VALUATION_JS


def _transfer():
    return VenueTransfer(
        transfer_id="HNX_TO_HOSE_TEST", from_exchange="HNX", to_exchange="HOSE",
        scope_listing_codes=frozenset({"HNX"}), last_from_exchange_session="2026-12-23",
        scheduled_no_trading_sessions=frozenset({"2026-12-24", "2026-12-25"}),
        first_to_exchange_session="2026-12-28", tickers=frozenset({"MVT"}), membership_status="CONFIRMED")


def test_new_hose_master_row_does_not_relabel_sessions_before_the_transfer(tmp_path):
    root = _runtime(tmp_path / "rt", [("MVT", "HOSE", 10_000_000.0, "2026-08-14")])
    closes = {"MVT": {"2026-12-22": _bar("2026-12-22", 20.0), "2026-12-23": _bar("2026-12-23", 18.2)}}
    res = shares.resolve_market_wide_shares(
        root, "2026-12-28", known_by=datetime(2026, 12, 28, 23, 59, tzinfo=VN_TZ), daily_closes=closes,
        calendar_sessions=["2026-12-22", "2026-12-23", "2026-12-28"], venue_transfers=(_transfer(),),
        exchanges={"MVT": "HOSE"})
    assert res["tickers"]["MVT"]["value"] == 10_000_000  # -9% was legal on HNX


def test_upcom_gap_needs_the_previous_range(tmp_path):
    root = _runtime(tmp_path / "rt", [("UPC", "UPCOM", 5_000_000.0, "2026-08-14")])
    bar = _bar("2026-12-10", 100.0)
    bar["low"] = None
    closes = {"UPC": {"2026-12-10": bar, "2026-12-11": _bar("2026-12-11", 80.0)}}
    res = shares.resolve_market_wide_shares(
        root, "2026-12-22", known_by=CUTOFF_1222, daily_closes=closes,
        calendar_sessions=["2026-12-10", "2026-12-11"])
    assert res["tickers"]["UPC"]["value"] == 5_000_000


@pytest.mark.parametrize("known_day,observed,pending", [
    (10, "2026-08-14", False),  # the 22/12 registration status was not known on 10/12
    (22, "2026-08-14", True),
    (23, "2026-12-23", True),   # a refreshed provider count is not a registration
])
def test_pending_rights_status_is_dated_and_only_a_registration_ends_it(tmp_path, known_day, observed, pending):
    root = _runtime(tmp_path / "rt", [("RGT", "HOSE", 5_000_000.0, observed)])
    row = {"ticker": "RGT", "event_type": "RIGHTS_ISSUE", "ex_date": "2026-12-08", "ratio_printed": "2:1",
           "published_at": "2026-12-02", "shares_registered": False, "not_registered_as_of": "2026-12-22"}
    res = shares.resolve_market_wide_shares(
        root, f"2026-12-{known_day}", known_by=datetime(2026, 12, known_day, 23, 0, tzinfo=VN_TZ),
        reviewed_events=[row])["tickers"]["RGT"]
    assert (res.get("screen_eligible") is False) is pending
