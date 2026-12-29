"""HNX listed shares -> HOSE (2026-12-23 / 24-25 / 28): effective-dated venue and scheduled absence.

Synthetic fixtures only. Representative cases across 2026-12-23, 24, 25 and 28: cohort and
non-cohort securities, UPCoM and HOSE names, genuine missing data, master overlap and conflicts.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from collections import Counter

import pytest

import stocklookup_core.evidence.scheduled_venue_transfer as vt
import stocklookup_core.decision.integrated_decision_prospective_feedback as feedback
import stocklookup_core.evidence.prospective_decision_retention as decision_retention
import stocklookup_core.evidence.prospective_pit_capture_retention as pit_retention
from stocklookup_core.decision import canonical_dashboard_runtime_release as runtime_release

COHORT = "PVS"        # HNX listed on the 2026-12-18 retained official list
UNAFFECTED_HOSE = "HPG"
UNAFFECTED_UPCOM = "BSR"
NOT_LISTED = "ZZZ"

# Market sessions stay market sessions: 24 and 25 December are trading days for HOSE/UPCoM.
CHAIN = ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23",
         "2026-12-24", "2026-12-25", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04",
         "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08", "2027-01-11", "2027-01-12", "2027-01-13",
         "2027-01-14", "2027-01-15", "2027-01-18", "2027-01-19", "2027-01-20", "2027-01-21", "2027-01-22"]
NO_TRADING = {"2026-12-24", "2026-12-25"}


def _observations(*, skip=()):
    return {day: {"session": day, "close": 100.0 + i, "price_basis": "RAW_AS_TRADED", "retained_snapshot_identity": f"s:{day}"}
            for i, day in enumerate(CHAIN) if day not in skip}


def _document():
    return json.loads(next(vt.CONFIG_DIR.glob("*.json")).read_text(encoding="utf-8"))


def _write(tmp_path, name, document):
    (tmp_path / name).write_text(json.dumps(document), encoding="utf-8")


# --- schedule and membership ------------------------------------------------------------------

def test_official_schedule_and_cohort_are_bound():
    (transfer,) = vt.active_transfers()
    assert transfer.from_exchange == "HNX" and transfer.to_exchange == "HOSE"
    assert transfer.last_from_exchange_session == "2026-12-23"
    assert transfer.scheduled_no_trading_sessions == frozenset(NO_TRADING)
    assert transfer.first_to_exchange_session == "2026-12-28"
    assert len(transfer.tickers) == 299 and COHORT in transfer.tickers
    assert not {UNAFFECTED_HOSE, UNAFFECTED_UPCOM, NOT_LISTED} & transfer.tickers
    assert transfer.membership_status == "RULE_DERIVED_PENDING_HOSE_MASTER_CONFIRMATION"


@pytest.mark.parametrize("session, state, exchange", [
    ("2026-12-23", vt.PRE_TRANSFER, "HNX"),
    ("2026-12-24", vt.SCHEDULED_NO_TRADING, "HNX"),
    ("2026-12-25", vt.SCHEDULED_NO_TRADING, "HNX"),
    ("2026-12-26", vt.TRANSFER_GAP_NON_SESSION, "HNX"),
    ("2026-12-28", vt.POST_TRANSFER_EXPECTED, "HOSE"),
    ("2027-03-02", vt.POST_TRANSFER_EXPECTED, "HOSE"),
])
def test_effective_dated_venue_for_cohort_hnx_evidence(session, state, exchange):
    result = vt.venue_state(COHORT, session, "HNX_LISTED")
    assert result["state"] == state and result["effective_exchange"] == exchange
    assert result["evidence_exchange"] == "HNX"  # evidence is reported, never rewritten


def test_scheduled_absence_is_security_and_session_level_only():
    assert vt.scheduled_no_trading(COHORT, "2026-12-24") == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert vt.scheduled_no_trading(COHORT.lower(), "2026-12-25") == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    for session in ("2026-12-23", "2026-12-28", "2026-12-29"):
        assert vt.scheduled_no_trading(COHORT, session) is None
    for ticker in (UNAFFECTED_HOSE, UNAFFECTED_UPCOM, NOT_LISTED, None, ""):
        assert vt.scheduled_no_trading(ticker, "2026-12-24") is None


def test_unaffected_and_already_moved_evidence_is_authoritative():
    assert vt.effective_exchange(UNAFFECTED_UPCOM, "2026-12-28", "UPCOM") == "UPCOM"
    assert vt.effective_exchange(UNAFFECTED_HOSE, "2026-12-24", "HSX") == "HOSE"
    # A delayed or early destination observation is taken as observed.
    assert vt.venue_state(COHORT, "2026-12-23", "HOSE")["state"] == vt.NOT_IN_SCOPE
    # A cohort ticker observed on UPCoM is a genuine conflict with the schedule, not relabelled.
    assert vt.effective_exchange(COHORT, "2026-12-28", "UPCOM") == "UPCOM"
    # Exchange spelling outside the vocabulary stays unknown (no delisting inferred here).
    assert vt.effective_exchange(NOT_LISTED, "2026-12-28", "OTC") is None


@pytest.mark.parametrize("session, exchanges, expected", [
    ("2026-12-28", {"HNX", "HOSE"}, "HOSE"),
    ("2026-12-29", {"HOSE", "HNX"}, "HOSE"),
    ("2026-12-23", {"HNX", "HOSE"}, "HNX"),
    ("2026-12-24", {"HNX", "HOSE"}, None),
    ("2026-12-28", {"HNX", "UPCOM"}, None),
    ("2026-12-28", {"HOSE"}, None),
])
def test_master_overlap_binds_once_to_scheduled_venue(session, exchanges, expected):
    assert vt.overlap_preferred_exchange(COHORT, session, exchanges) == expected
    assert vt.overlap_preferred_exchange(UNAFFECTED_HOSE, session, exchanges) is None


@pytest.mark.parametrize("mutate, reason", [
    (lambda d: d["membership"]["tickers"].append("AAA0"), "TICKERS"),
    (lambda d: d["membership"].update(tickers_sha256="0" * 64), "TICKERS_DIGEST_MISMATCH"),
    (lambda d: d.update(scheduled_no_trading_sessions=["2026-12-29"]), "SCHEDULE_INVALID"),
    (lambda d: d.update(to_exchange="HNX"), "VENUES_INVALID"),
    (lambda d: d.update(contract_version="x"), "CONTRACT_MISMATCH"),
])
def test_tampered_definition_fails_closed(tmp_path, mutate, reason):
    document = _document()
    mutate(document)
    _write(tmp_path, "t.json", document)
    with pytest.raises(vt.ScheduledVenueTransferError, match=reason):
        vt.load_transfers(tmp_path)


def test_overlapping_cohorts_are_refused(tmp_path):
    _write(tmp_path, "a.json", _document())
    _write(tmp_path, "b.json", _document())
    with pytest.raises(vt.ScheduledVenueTransferError, match="TRANSFER_COHORTS_OVERLAP"):
        vt.load_transfers(tmp_path)


def test_committed_definition_digest_matches_tickers():
    document = _document()
    tickers = document["membership"]["tickers"]
    assert hashlib.sha256(json.dumps(tickers, separators=(",", ":")).encode()).hexdigest() == document["membership"]["tickers_sha256"]


# --- prospective feedback: no fill, no shift, explained absence -------------------------------

def _horizon(ticker, start, n, observations):
    return feedback._forward_horizon(as_of_session=start, horizon_sessions=n, chain=CHAIN, observations=observations, ticker=ticker)


def test_target_on_scheduled_day_is_explained_not_shifted():
    observations = _observations(skip=NO_TRADING)
    result = _horizon(COHORT, "2026-12-23", 1, observations)
    assert result["status"] == feedback.PRICE_NOT_RETAINED
    assert result["series_fitness"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert result["end_session"] == result["future_session"] == "2026-12-24"  # never the next traded day
    assert result["return"] is None and result["end_price"] is None
    assert decision_retention._maturity_diagnosis(result) == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING


def test_horizon_across_transfer_matures_on_real_closes():
    observations = _observations(skip=NO_TRADING)
    result = _horizon(COHORT, "2026-12-23", 3, observations)  # T+3 market sessions = 2026-12-28
    assert result["status"] == feedback.MATURE and result["end_session"] == "2026-12-28"
    assert result["return"] == pytest.approx(observations["2026-12-28"]["close"] / observations["2026-12-23"]["close"] - 1)


def test_t0_on_scheduled_day_is_explained():
    result = _horizon(COHORT, "2026-12-24", 3, _observations(skip=NO_TRADING))
    assert result["status"] == feedback.PRICE_NOT_RETAINED
    assert result["series_fitness"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING


@pytest.mark.parametrize("ticker, start, n, skip", [
    (UNAFFECTED_HOSE, "2026-12-23", 1, NO_TRADING),       # a HOSE name missing on 24 Dec is a real gap
    (UNAFFECTED_UPCOM, "2026-12-23", 2, NO_TRADING),      # UPCoM is unaffected
    (COHORT, "2026-12-23", 4, {"2026-12-29"}),            # cohort name missing on a normal day
    (COHORT, "2026-12-22", 1, {"2026-12-23"}),            # last HNX session is a normal session
])
def test_genuine_missing_observations_stay_visible(ticker, start, n, skip):
    result = _horizon(ticker, start, n, _observations(skip=skip))
    assert result["status"] == feedback.PRICE_NOT_RETAINED and result["series_fitness"] == "EXACT_CLOSE_MISSING"
    assert decision_retention._maturity_diagnosis(result) == "FUTURE_CLOSE_NOT_RETAINED"


def test_close_path_counts_but_never_fills_scheduled_days():
    record = {"ticker": COHORT, "as_of_session": "2026-12-21"}
    snapshots = {day: {"resolved_completed_session": day, "snapshot_identity": f"s:{day}",
                       "records": {COHORT: {"observations": [obs]}, UNAFFECTED_HOSE: {"observations": [obs]}}}
                 for day, obs in _observations(skip=NO_TRADING).items()}
    outcome = feedback.evaluate_decision_forward_outcome(decision_record=record, p3f9b_snapshot=None,
                                                         governed_chain=CHAIN, retained_session_snapshots=snapshots)
    path = outcome["close_path"]
    assert path["status"] == feedback.MATURE
    assert path["sessions_observed"] == 18 and path["scheduled_no_trading_sessions"] == 2
    assert outcome["horizons"]["forward_close_return_3"]["series_fitness"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert outcome["close_path_by_horizon"]["close_excursion_5"]["scheduled_no_trading_sessions"] == 2
    # The same gaps for an unaffected security never mature silently.
    other = feedback.evaluate_decision_forward_outcome(decision_record={"ticker": UNAFFECTED_HOSE, "as_of_session": "2026-12-21"},
                                                       p3f9b_snapshot=None, governed_chain=CHAIN, retained_session_snapshots=snapshots)
    assert other["close_path"]["status"] != feedback.MATURE and "scheduled_no_trading_sessions" not in other["close_path"]
    assert other["horizons"]["forward_close_return_3"]["series_fitness"] == "EXACT_CLOSE_MISSING"


def test_shared_calendar_keeps_fixed_targets_and_isolates_unaffected_ticker(monkeypatch):
    transfer = vt.VenueTransfer(
        transfer_id="synthetic", from_exchange="HNX", to_exchange="HOSE",
        scope_listing_codes=frozenset({"HNX_LISTED"}), last_from_exchange_session="2026-12-23",
        scheduled_no_trading_sessions=frozenset(NO_TRADING), first_to_exchange_session="2026-12-28",
        tickers=frozenset({"XAA", "XBB"}), membership_status="synthetic",
    )
    monkeypatch.setattr(vt, "active_transfers", lambda: (transfer,))
    start = "2026-12-21"
    chain = CHAIN[CHAIN.index(start):][:21]
    bands = {"HNX": 0.10, "HOSE": 0.07, "UPCOM": 0.15}

    def evaluate(venues):
        snapshots = {}
        for day in chain:
            records = {}
            for ticker, origin in venues.items():
                if vt.scheduled_no_trading(ticker, day):
                    continue
                exchange = vt.effective_exchange(ticker, day, origin)
                close = 107.0 if ticker == "XAA" and day >= "2026-12-28" else 100.0
                records[ticker] = {"observations": [{
                    "session": day, "close": close, "price_basis": "RAW_AS_TRADED",
                    "exchange": exchange, "exchange_limit_pct": bands[exchange],
                }]}
            snapshots[day] = {"resolved_completed_session": day, "snapshot_identity": f"s:{day}",
                              "records": records}
        outcomes = {
            ticker: feedback.evaluate_decision_forward_outcome(
                decision_record={"ticker": ticker, "as_of_session": start}, p3f9b_snapshot=None,
                governed_chain=chain, retained_session_snapshots=snapshots,
            )
            for ticker in venues
        }
        return snapshots, outcomes

    snapshots, mixed = evaluate({"XAA": "HNX", "XBB": "HNX", "XCC": "UPCOM"})
    _, alone = evaluate({"XCC": "UPCOM"})
    assert mixed["XCC"] == alone["XCC"]
    assert mixed["XCC"]["close_path"]["sessions_observed"] == 20
    for day in NO_TRADING:
        assert set(snapshots[day]["records"]) == {"XCC"}

    target = mixed["XBB"]["horizons"]["forward_close_return_3"]
    assert target["end_session"] == "2026-12-24"
    assert target["status"] == feedback.PRICE_NOT_RETAINED
    assert target["series_fitness"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert target["end_price"] is None and target["return"] is None

    horizon = mixed["XAA"]["horizons"]["forward_close_return_5"]
    assert horizon["status"] == feedback.MATURE
    assert horizon["end_session"] == "2026-12-28"
    assert horizon["end_price"] == 107.0
    assert horizon["return"] == pytest.approx(0.07)
    path = mixed["XAA"]["close_path"]
    assert path["sessions_observed"] == 18
    assert path["scheduled_no_trading_sessions"] == 2


def test_horizon_without_ticker_keeps_prior_behavior():
    result = feedback._forward_horizon(as_of_session="2026-12-23", horizon_sessions=1, chain=CHAIN,
                                       observations=_observations(skip=NO_TRADING))
    assert result["series_fitness"] == "EXACT_CLOSE_MISSING"


# --- dashboard display venue -----------------------------------------------------------------

@pytest.mark.parametrize("value, ticker, session, expected", [
    ("HNX_LISTED", COHORT, "2026-12-23", "HNX"),
    ("HNX_LISTED", COHORT, "2026-12-24", "HNX"),
    ("HNX_LISTED", COHORT, "2026-12-28", "HSX"),
    ("HNX_LISTED", NOT_LISTED, "2026-12-28", "HNX"),
    ("HNX_LISTED", None, None, "HNX"),          # previously fell through to DELISTED
    ("UPCOM", UNAFFECTED_UPCOM, "2026-12-28", "UPCOM"),
    ("HOSE", UNAFFECTED_HOSE, "2026-12-24", "HSX"),
    ("HOSE", COHORT, "2026-12-23", "HSX"),       # observed destination evidence is kept
    (None, NOT_LISTED, "2026-12-28", "DELISTED"),  # unchanged: no official listing evidence at all
])
def test_dashboard_display_exchange(value, ticker, session, expected):
    assert runtime_release._exchange(value, ticker=ticker, session=session) == expected


def _snapshot_rows(session, destination_listing):
    tickers = (COHORT, UNAFFECTED_UPCOM, UNAFFECTED_HOSE)
    listing = {COHORT: "HNX_LISTED", UNAFFECTED_UPCOM: "UPCOM", UNAFFECTED_HOSE: "HOSE"}
    rows, _live = runtime_release.exact_session_snapshot_rows(
        session,
        descriptive={"records": {t: {} for t in tickers}}, tactical={"records": {}},
        official_universe={"records": {t: {"exchange_or_market": listing[t]} for t in tickers}},
        exact_snapshot={"records": {t: {"observations": [{"session": session, "close": 10.0}]} for t in tickers}},
        destination_listing=destination_listing)
    return {row["ticker"]: row for row in rows}


def test_dashboard_label_when_destination_master_does_not_list_the_security():
    rows = _snapshot_rows("2026-12-28", frozenset({UNAFFECTED_HOSE}))
    assert rows[COHORT]["exchange"] == "HSX"
    assert rows[COHORT]["live_universe_reason"] == vt.PENDING_DESTINATION_CONFIRMATION
    assert rows[COHORT]["listing_exchange"] == "HNX_LISTED"  # evidence is never rewritten
    assert _snapshot_rows("2026-12-28", None)[COHORT]["live_universe_reason"] == vt.PENDING_DESTINATION_CONFIRMATION


def test_dashboard_plain_hose_once_destination_master_lists_the_security():
    rows = _snapshot_rows("2026-12-28", frozenset({COHORT, UNAFFECTED_HOSE}))
    assert rows[COHORT]["exchange"] == "HSX" and rows[COHORT]["live_universe_reason"] == ""


@pytest.mark.parametrize("session", ["2026-12-23", "2026-12-24", "2026-12-28"])
def test_dashboard_upcom_hose_and_pre_transfer_rows_are_unchanged(session):
    rows = _snapshot_rows(session, None)
    assert rows[UNAFFECTED_UPCOM]["exchange"] == "UPCOM" and rows[UNAFFECTED_UPCOM]["live_universe_reason"] == ""
    assert rows[UNAFFECTED_HOSE]["exchange"] == "HSX" and rows[UNAFFECTED_HOSE]["live_universe_reason"] == ""
    if session < "2026-12-28":
        assert rows[COHORT]["exchange"] == "HNX" and rows[COHORT]["live_universe_reason"] == ""


def _listing_source(base, name, known_at, rows, written=None):
    path = base / runtime_release._LISTING_SOURCE_GLOB.replace("*.json", name + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "artifact_identity": runtime_release._LISTING_SOURCE_KIND + ":" + name,
        "records": [{"knowledge_available_at": known_at,
                     "current_universe_projection": {"ticker": t, "exchange_or_market": e}} for t, e in rows]}),
        encoding="utf-8")
    stamp = datetime.fromisoformat((written or known_at).replace("Z", "+00:00")).timestamp()
    os.utime(path, (stamp, stamp))


def test_destination_listing_reads_only_the_sessions_own_master(tmp_path, monkeypatch):
    monkeypatch.delenv("STOCK_LOOKUP_OPERATION_OUTPUT_ROOT", raising=False)
    monkeypatch.delenv("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", raising=False)
    _listing_source(tmp_path, "a", "2026-12-28T08:42:00Z", [(COHORT, "HNX_LISTED"), (UNAFFECTED_HOSE, "HOSE")])
    _listing_source(tmp_path, "b", "2026-12-29T08:42:00Z", [(COHORT, "HOSE")])  # a later session's master
    assert runtime_release.scheduled_destination_listing(tmp_path, "2026-12-28") == frozenset({UNAFFECTED_HOSE})
    assert runtime_release.scheduled_destination_listing(tmp_path, "2026-12-29") == frozenset({COHORT})
    assert runtime_release.scheduled_destination_listing(tmp_path, "2026-12-30") is None
    assert runtime_release.scheduled_destination_listing(tmp_path, "2026-12-23") is None  # never read before the move


def test_destination_listing_skips_artifacts_written_before_the_session(tmp_path, monkeypatch):
    monkeypatch.delenv("STOCK_LOOKUP_OPERATION_OUTPUT_ROOT", raising=False)
    monkeypatch.delenv("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", raising=False)
    _listing_source(tmp_path, "old", "2026-12-28T08:42:00Z", [(COHORT, "HOSE")], written="2026-12-18T08:42:00Z")
    assert runtime_release.scheduled_destination_listing(tmp_path, "2026-12-28") is None


# --- PIT readiness: depth survives scheduled days, genuine gaps still break it -----------------

class _Calendar:
    windows = ()

    def supported(self, _session):
        return False

    def support(self, _session):
        return None


class _Chain:
    contract_version = "test_chain/v1"
    first_complete_capture_session = CHAIN[0]
    calendar = _Calendar()

    def __init__(self, sessions):
        self.sessions = list(sessions)

    def __len__(self):
        return len(self.sessions)

    def window_ending(self, latest, n):
        index = self.sessions.index(latest)
        return self.sessions[max(0, index - n + 1):index + 1]

    def gaps(self):
        return []


def _pit_row(ticker, day, exchange):
    return {"ticker": ticker, "session": day, "exchange": exchange, "listing_binding_class": "SAME_SESSION_POSITIVE",
            "representation_tier": "NATIVE_UNIT_DOCUMENTATION_MISSING", "representation_fingerprint": "f", "receipt_artifact_identity": "r",
            "receipt_id": "r"}


def _readiness(monkeypatch, rows):
    sessions = CHAIN[:CHAIN.index("2026-12-29") + 1]
    index = pit_retention.CaptureIndex.__new__(pit_retention.CaptureIndex)
    index.root, index.cutoff = pit_retention.Path("."), "2026-12-30T02:00:00Z"
    index.chain = _Chain(sessions)
    index.rows, index.verifications, index.mismatch_receipts = rows, {"r": []}, set()
    index.scans, index.legacy_count = Counter(), 0
    monkeypatch.setattr(pit_retention.retention, "_verified", lambda path: {"artifact_identity": "r"})
    monkeypatch.setattr(pit_retention.capture, "effective_receipt", lambda receipt, rows, cutoff: {})
    monkeypatch.setattr(pit_retention.capture, "raw_use_state", lambda *a, **k: {"official_match_status": "UNVERIFIED", "allowed_uses": []})
    monkeypatch.setattr(pit_retention, "registered_outcome_horizons", lambda: [1])
    return index.readiness(session=sessions[-1]), sessions


def test_pit_depth_survives_scheduled_days_and_breaks_on_real_gaps(monkeypatch):
    sessions = CHAIN[:CHAIN.index("2026-12-29") + 1]

    def rows_for(ticker, skip, moved):
        return {day: _pit_row(ticker, day, "HOSE" if moved and day >= "2026-12-28" else "HNX")
                for day in sessions if day not in skip}

    rows = {COHORT: rows_for(COHORT, NO_TRADING, True),
            UNAFFECTED_HOSE: rows_for(UNAFFECTED_HOSE, NO_TRADING, False)}
    readiness, sessions = _readiness(monkeypatch, rows)
    cohort = readiness["per_ticker"][COHORT]
    assert cohort["contiguous_capture_depth"] == len(sessions) - 2   # two skipped, none filled
    assert cohort["positive_listing_depth"] == len(sessions) - 2
    assert cohort["scheduled_no_trading_sessions_skipped"] == 2
    assert cohort["exchange"] == "HOSE"
    hose = readiness["per_ticker"][UNAFFECTED_HOSE]
    assert hose["contiguous_capture_depth"] == 2 and "scheduled_no_trading_sessions_skipped" not in hose
    assert readiness["scheduled_no_trading_skips"]["ticker_session_skips"] == 2
    assert readiness["top_exclusion_reasons"]["MISSING_EXACT_SESSION_CAPTURE"] >= 1


def test_pit_readiness_shape_unchanged_without_scheduled_days(monkeypatch):
    sessions = CHAIN[:CHAIN.index("2026-12-29") + 1]
    rows = {UNAFFECTED_HOSE: {day: _pit_row(UNAFFECTED_HOSE, day, "HOSE") for day in sessions}}
    readiness, _ = _readiness(monkeypatch, rows)
    assert "scheduled_no_trading_skips" not in readiness
    assert readiness["per_ticker"][UNAFFECTED_HOSE]["contiguous_capture_depth"] == len(sessions)


# --- scheduled suspension label on snapshot, screener cards, and private surface ---------------

COHORT_UNEXPECTED = "CEO"  # second cohort member, used when a bar is unexpectedly present on 24/12
EXPECTED_NOTE_VN = "Tạm nghỉ giao dịch 24–25/12 để chuyển từ HNX sang HOSE; giao dịch lại 28/12."
PRICED_NOTE_VN = EXPECTED_NOTE_VN + " Giá hiển thị là giá đóng cửa 23/12."


def _suspension_snapshot_rows(session):
    listing = {
        COHORT: "HNX_LISTED",
        UNAFFECTED_HOSE: "HOSE",
        COHORT_UNEXPECTED: "HNX_LISTED",
        NOT_LISTED: "UPCOM",
    }
    bars = {
        UNAFFECTED_HOSE: [{"session": session, "close": 19.0}],
        COHORT_UNEXPECTED: [{"session": session, "close": 12.3}],
    }
    if session != "2026-12-24":
        bars[COHORT] = [{"session": session, "close": 25.3}]
    rows, live = runtime_release.exact_session_snapshot_rows(
        session,
        descriptive={"records": {t: {} for t in listing}},
        tactical={"records": {}},
        official_universe={"records": {t: {"exchange_or_market": ex} for t, ex in listing.items()}},
        exact_snapshot={"records": {t: {"observations": bars.get(t, [])} for t in listing}},
    )
    return {row["ticker"]: row for row in rows}, {row["ticker"] for row in live}


def test_scheduled_suspension_note_is_derived_from_schedule_not_hardcoded(tmp_path):
    assert vt.scheduled_no_trading_note(COHORT, "2026-12-24") == EXPECTED_NOTE_VN
    assert vt.scheduled_no_trading_note(COHORT, "2026-12-25") == EXPECTED_NOTE_VN
    assert vt.scheduled_no_trading_note(COHORT, "2026-12-24", price_as_of="2026-12-23") == PRICED_NOTE_VN
    # No trade on 23/12: the older price keeps its own date.
    assert vt.scheduled_no_trading_note(COHORT, "2026-12-24", price_as_of="2026-12-18").endswith("đóng cửa 18/12.")
    for session in ("2026-12-23", "2026-12-28"):
        assert vt.scheduled_no_trading_note(COHORT, session) is None
    for ticker in (UNAFFECTED_HOSE, UNAFFECTED_UPCOM, NOT_LISTED):
        assert vt.scheduled_no_trading_note(ticker, "2026-12-24") is None

    document = _document()
    document["last_from_exchange_session"] = "2027-01-05"
    document["scheduled_no_trading_sessions"] = ["2027-01-06", "2027-01-07"]
    document["first_to_exchange_session"] = "2027-01-08"
    _write(tmp_path, "shifted.json", document)
    shifted = vt.load_transfers(tmp_path)
    assert vt.scheduled_no_trading_note(COHORT, "2027-01-06", shifted) == (
        "Tạm nghỉ giao dịch 6–7/1 để chuyển từ HNX sang HOSE; giao dịch lại 8/1."
    )
    assert vt.scheduled_no_trading_note(COHORT, "2026-12-24", shifted) is None


def test_runtime_snapshot_marks_scheduled_suspension_without_inventing_a_bar():
    rows, live = _suspension_snapshot_rows("2026-12-24")

    pvs = rows[COHORT]
    assert pvs["close"] == "" and pvs["date"] == "" and pvs["latest_price_date"] == ""
    assert pvs["is_live"] == "false" and COHORT not in live
    assert pvs["exchange"] == "HNX" and pvs["listing_exchange"] == "HNX_LISTED"
    assert pvs["live_universe_reason"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert pvs["canonical_observation_status"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING

    hpg = rows[UNAFFECTED_HOSE]
    assert hpg["close"] == 19.0 and hpg["is_live"] == "true" and UNAFFECTED_HOSE in live
    assert hpg["live_universe_reason"] == ""
    assert hpg["canonical_observation_status"] == "EXACT_SESSION_RETAINED"

    # Cohort stock with an unexpectedly present bar on 24/12 keeps its observed bar and no suspension label.
    unexpected = rows[COHORT_UNEXPECTED]
    assert unexpected["close"] == 12.3 and unexpected["is_live"] == "true" and COHORT_UNEXPECTED in live
    assert unexpected["live_universe_reason"] == ""
    assert unexpected["canonical_observation_status"] == "EXACT_SESSION_RETAINED"

    # Non-cohort stock with a genuinely missing bar keeps the old wording unchanged.
    missing = rows[NOT_LISTED]
    assert missing["close"] == "" and missing["is_live"] == "false" and NOT_LISTED not in live
    assert missing["live_universe_reason"] == ""
    assert missing["canonical_observation_status"] == "UNAVAILABLE_NO_EXACT_SESSION_OBSERVATION"


def test_screener_cards_and_private_surface_show_suspension_note_only_when_applicable():
    from stocklookup_core.decision import private_owner_surface as pos
    from stocklookup_core.decision import screener_master_projection as smp

    rows_24, _ = _suspension_snapshot_rows("2026-12-24")
    screener_24 = smp.build_projection(
        snapshot_rows=list(rows_24.values()),
        requested_at="2026-12-24T17:00:00+07:00",
        as_of_session="2026-12-24",
    )
    cards = screener_24["cards"]
    assert cards[COHORT]["price"]["status"] == smp.PRICE_UNAVAILABLE
    assert cards[COHORT]["price"]["value"] is None
    assert cards[COHORT]["price"]["reason"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert cards[COHORT]["price"]["scheduled_no_trading_note"] == EXPECTED_NOTE_VN

    assert cards[UNAFFECTED_HOSE]["price"]["value"] == 19.0
    assert "scheduled_no_trading_note" not in cards[UNAFFECTED_HOSE]["price"]

    assert cards[COHORT_UNEXPECTED]["price"]["value"] == 12.3
    assert "scheduled_no_trading_note" not in cards[COHORT_UNEXPECTED]["price"]

    assert cards[NOT_LISTED]["price"]["reason"] == "UNAVAILABLE_NO_EXACT_SESSION_OBSERVATION"
    assert "scheduled_no_trading_note" not in cards[NOT_LISTED]["price"]

    # Private owner surface records (used by holdings & owner focus cards).
    def _rec(ticker, card, session="2026-12-24"):
        return pos._build_ticker_delta_record(
            ticker,
            session=session,
            screener_card=card,
            brief_watchlist_row=None,
            transition_row=None,
            bundle_ctx=None,
            pe_eq_record=None,
            position_info=None,
            rights={},
        )

    pvs_pt = _rec(COHORT, cards[COHORT])["price_and_technical"]
    assert pvs_pt["close"] is None
    assert pvs_pt["price_reason"] == vt.SCHEDULED_VENUE_TRANSFER_NO_TRADING
    assert pvs_pt["scheduled_no_trading_note"] == EXPECTED_NOTE_VN

    # Carried 23/12 close on a 24/12 card keeps its 23/12 date alongside the suspension note.
    carried_card = {"price": {"status": smp.PRICE_AVAILABLE, "value": 25.3, "as_of": "2026-12-23", "freshness": smp.STALE_BUT_RESEARCH_USABLE}}
    carried_pt = _rec(COHORT, carried_card)["price_and_technical"]
    assert carried_pt["close"] == 25.3 and carried_pt["price_as_of"] == "2026-12-23"
    assert carried_pt["scheduled_no_trading_note"] == PRICED_NOTE_VN

    hpg_pt = _rec(UNAFFECTED_HOSE, cards[UNAFFECTED_HOSE])["price_and_technical"]
    assert "scheduled_no_trading_note" not in hpg_pt
    ceo_pt = _rec(COHORT_UNEXPECTED, cards[COHORT_UNEXPECTED])["price_and_technical"]
    assert "scheduled_no_trading_note" not in ceo_pt
    zzz_pt = _rec(NOT_LISTED, cards[NOT_LISTED])["price_and_technical"]
    assert "scheduled_no_trading_note" not in zzz_pt

    assert "pt.scheduled_no_trading_note" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "pt.price_as_of" in pos._PRIVATE_OWNER_HOLDINGS_JS


@pytest.mark.parametrize("session", ["2026-12-23", "2026-12-28"])
def test_pre_and_post_transfer_sessions_unchanged(session):
    from stocklookup_core.decision import private_owner_surface as pos
    from stocklookup_core.decision import screener_master_projection as smp

    rows, live = _suspension_snapshot_rows(session)
    assert COHORT in live and rows[COHORT]["close"] == 25.3
    assert rows[COHORT]["canonical_observation_status"] == "EXACT_SESSION_RETAINED"
    expected_reason = vt.PENDING_DESTINATION_CONFIRMATION if session == "2026-12-28" else ""
    assert rows[COHORT]["live_universe_reason"] == expected_reason

    screener = smp.build_projection(
        snapshot_rows=list(rows.values()),
        requested_at=f"{session}T17:00:00+07:00",
        as_of_session=session,
    )
    assert "scheduled_no_trading_note" not in screener["cards"][COHORT]["price"]
    pt = pos._build_ticker_delta_record(
        COHORT,
        session=session,
        screener_card=screener["cards"][COHORT],
        brief_watchlist_row=None,
        transition_row=None,
        bundle_ctx=None,
        pe_eq_record=None,
        position_info=None,
        rights={},
    )["price_and_technical"]
    assert "scheduled_no_trading_note" not in pt
    assert "price_reason" not in pt


def test_company_page_notice_only_on_suspension_days():
    from stocklookup_core.evidence import scheduled_venue_transfer as module

    ticker = sorted(module.active_transfers()[0].tickers)[0]
    html = module.render_no_trading_block(ticker, "2026-12-25")
    assert "Tạm nghỉ giao dịch 24–25/12" in html and "giao dịch lại 28/12" in html
    for session in ("2026-12-23", "2026-12-28", None):
        assert module.render_no_trading_block(ticker, session) == ""
    assert module.render_no_trading_block("HPG", "2026-12-25") == ""


@pytest.mark.parametrize("days, exchange, band", [
    (["2026-12-22", "2026-12-23"], "HNX", 10),
    (["2026-12-28", "2026-12-29"], "HOSE", 7),
])
def test_produced_price_gap_uses_session_venue_and_band(days, exchange, band):
    from stocklookup_core.financial.market_wide_current_shares_resolver import _price_gap_witness

    bars = {day: {"close": close, "volume": 100, "retrieved_at": day + "T16:00:00+07:00"}
            for day, close in zip(days, (100, 130))}
    witness = _price_gap_witness(
        COHORT, bars, anchor_date=datetime.fromisoformat(days[0]).date(),
        session_on=datetime.fromisoformat(days[1]).date(), known_by=datetime.fromisoformat(days[1] + "T18:00:00+07:00"),
        raw_exchange="HOSE", cash_ex_dates=set(), share_ex_dates=set(), suspended_dates=set(),
        cal_idx={day: i for i, day in enumerate(days)})
    assert (witness["venue"], witness["venue_band_pct"]) == (exchange, band)
