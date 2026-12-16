"""Bounded, secret-blind DNSE OpenAPI market-data capability qualification probe.

Source-qualification tooling only -- see
`operations-review/dnse_market_data_source_qualification_*.md` for the
milestone this supports. This tool never reads `secrets.env`; it consumes
`DNSE_API_KEY`/`DNSE_API_SECRET` or `LIVESPEED_API_KEY`/`LIVESPEED_API_SECRET`
from the process environment only (see `dnse_access.py`), and every response
it writes or prints is redacted first (see `dnse_market_data.py`).

Three probe modes:
  --probe auth    Phase C: the single smallest authenticated read-only call
                   (`/market/working-dates`). Stops here regardless of result.
  --probe matrix  Phase D: the auth check, then -- only if it passes -- the
                   full bounded capability plan across HPG/VNM/QNS and
                   VNINDEX/VN30. A failed auth check stops the run before any
                   further authenticated call is attempted.
  --probe pit     Bid-ask/foreign-flow follow-on milestone: the auth check,
                   then a small bounded set of calls specifically aimed at
                   testing point-in-time semantics (does a historical-window
                   query return genuinely different, correctly-scoped data,
                   or always just the current state?) and T-board depth
                   existence. Writes to its own evidence subdirectory so it
                   never overwrites the general-qualification evidence.
  --probe foreign-value
                   Foreign-value pipeline integration milestone: the auth
                   check, then 15 bounded foreign_trading calls (3 tickers x
                   the same 5 already-cross-checked trading sessions) feeding
                   tools/ingest_dnse_foreign_flow.py. Its own evidence
                   subdirectory.
  --probe price-basis
                   OHLC corporate-action price-basis qualification milestone:
                   the auth check, then exactly 2 bounded resolution="1D" ohlc
                   calls, one per already-qualified corporate-action event
                   (HPG 2026-05-25 10% stock dividend, VCB 2026-07-23 450 VND
                   cash dividend -- both from the retained corporate_event_records
                   store, not discovered here), each spanning a small fixed
                   window of trading sessions before/at/after the event's own
                   ex-date. Its own evidence subdirectory. Read-only OHLC only;
                   no trading/account endpoint is reachable from this module.
  --probe current-state
                   DNSE current-state price-only analytics milestone: the auth
                   check, then exactly 1 bounded resolution="1D" ohlc call for
                   HPG (the only production-universe ticker with its own
                   retained DNSE price-basis evidence event -- see
                   dnse_ohlc_price_basis_capability.EVIDENCE_QUALIFIED_TICKERS),
                   spanning a modest ~19-session window (2026-07-14 to
                   2026-08-07, deliberately under the 20-item redaction-cap
                   threshold -- see CURRENT_STATE_WINDOW) that excludes the
                   2026-05-25 stock dividend event window already used for
                   qualification, so this is a plain, uneventful current-state
                   window. Its own evidence subdirectory. Read-only OHLC only.
  --probe index-return-series
                   DNSE index return-series qualification milestone: the auth
                   check, then exactly 2 bounded resolution="1D" ohlc calls for
                   VNINDEX (type="INDEX"), both requesting the *same* 19-session
                   window already used for HPG (2026-07-14 to 2026-08-07) --
                   deliberately identical, not two different windows, so the
                   two responses can be compared byte-for-byte as a direct
                   empirical test of whether DNSE's index history is
                   deterministic across repeated queries. Its own evidence
                   subdirectory. Read-only OHLC only; VN30 is not queried here
                   (structural evidence for it already exists from the general
                   qualification pass).

A failed auth check stops any mode before further authenticated calls.
Without --live, prints the call plan and makes no network request at all.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.acquisition.dnse_access import credential_status, credentials_for_request  # noqa: E402
from stocklookup_core.acquisition.dnse_market_data import request_capability, top_level_schema  # noqa: E402
from stocklookup_core.acquisition import vn_time  # noqa: E402

CREDENTIAL_INJECTION_REQUIRED = "DNSE_CREDENTIAL_INJECTION_REQUIRED"

TICKERS: tuple[str, ...] = ("HPG", "VNM", "QNS")
INDEX_SYMBOLS: tuple[str, ...] = ("VNINDEX", "VN30")

# operations-review/ is the workspace-level governance/evidence authority (see
# AGENT_WORKING_CONTRACT.md's "sole canonical location" note) -- one directory
# above this Producer repo's own root, not the untracked same-named folder
# that has accumulated inside stock-core-private itself.
DEFAULT_OUT_DIR = ROOT.parent / "operations-review" / "dnse-market-data-qualification-20260810"
PIT_OUT_DIR = ROOT.parent / "operations-review" / "dnse-bid-ask-foreign-flow-qualification-20260810"
FOREIGN_VALUE_OUT_DIR = ROOT.parent / "operations-review" / "dnse-foreign-value-integration-20260810"
PRICE_BASIS_OUT_DIR = ROOT.parent / "operations-review" / "dnse-ohlc-price-basis-qualification-20260810"
CURRENT_STATE_OUT_DIR = ROOT.parent / "operations-review" / "dnse-current-state-price-analytics-20260810"
INDEX_RETURN_SERIES_OUT_DIR = ROOT.parent / "operations-review" / "dnse-index-return-series-qualification-20260810"

_AUTH_CHECK_CALL = {"capability": "working_dates", "symbol": None, "query": {}}

# The general qualification pass (2026-08-10) found a fully closed prior session
# at 2026-08-07 with real vn_stock.db-cross-checked data -- reused here as the
# fixed "past session" reference point for point-in-time testing, rather than
# re-deriving a new one, so this stays a small bounded addition to that pass.
PAST_SESSION_DATE = "2026-08-07"


def _epoch(dt) -> int:
    return int(dt.timestamp())


def _session_window_epoch(date_str: str) -> tuple[int, int]:
    """The [00:00, 23:59:59] Asia/Ho_Chi_Minh window for a calendar date, as
    epoch seconds -- a same-day-sized window, which is what every history
    endpoint accepted in the general qualification pass."""
    from datetime import datetime

    start = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=vn_time.VN_TZ)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return _epoch(start), _epoch(end)


def build_call_plan() -> list[dict[str, Any]]:
    """A fixed, explicit, bounded call plan -- not an open-ended sweep. Every
    entry is auditable by reading this function; nothing here expands based
    on a prior response."""
    now = vn_time.vn_now()
    to_short, from_short = _epoch(now), _epoch(now - timedelta(days=2))
    to_wide, from_wide = _epoch(now), _epoch(now - timedelta(days=10))
    # expected-price and foreign-trading rejected the 10-day window with
    # "range exceeds maximum time range" (observed 2026-08-10); both are
    # intraday-shaped concepts (indicative auction price; a trading day's
    # foreign flow), so a same-day window is the natural bounded retry.
    to_intraday, from_intraday = _epoch(now), _epoch(now - timedelta(days=1))

    plan: list[dict[str, Any]] = [dict(_AUTH_CHECK_CALL, family_note="calendar")]
    plan.append({"capability": "trading_session", "symbol": None, "query": {}})

    for symbol in (*TICKERS, "VNINDEX"):
        plan.append({"capability": "security_definition", "symbol": symbol, "query": {}})
    plan.append({"capability": "instruments", "symbol": None,
                 "query": {"symbol": ",".join(TICKERS)}})
    plan.append({"capability": "instruments", "symbol": None,
                 "query": {"indexName": "VN30"}})

    plan.append({"capability": "ohlc", "symbol": None,
                 "query": {"type": "STOCK", "symbol": "HPG", "resolution": "1",
                           "from": from_short, "to": to_short}})
    for symbol in TICKERS:
        plan.append({"capability": "ohlc", "symbol": None,
                     "query": {"type": "STOCK", "symbol": symbol, "resolution": "D",
                               "from": from_wide, "to": to_wide}})
    # resolution="D" came back all-null (accepted, zero rows) for every ticker
    # on the first pass (observed 2026-08-10) -- one bounded alternate-token
    # retry for the daily-bar resolution string, HPG only.
    plan.append({"capability": "ohlc", "symbol": None,
                 "query": {"type": "STOCK", "symbol": "HPG", "resolution": "1D",
                           "from": from_wide, "to": to_wide}})
    for symbol in INDEX_SYMBOLS:
        plan.append({"capability": "ohlc", "symbol": None,
                     "query": {"type": "INDEX", "symbol": symbol, "resolution": "D",
                               "from": from_wide, "to": to_wide}})

    for symbol in TICKERS:
        plan.append({"capability": "trades_latest", "symbol": symbol, "query": {}})
    # trades/quotes history rejected a call with no "from" ("missing timestamp
    # param 'from'"), then rejected a 2-day window ("range exceeds maximum
    # time range", both observed 2026-08-10) -- one further bounded retry at
    # the same same-day window that worked for expected-price/foreign-trading.
    plan.append({"capability": "trades_history", "symbol": "HPG",
                 "query": {"limit": 20, "order": "DESC", "from": from_intraday, "to": to_intraday}})

    for symbol in TICKERS:
        plan.append({"capability": "quotes_latest", "symbol": symbol, "query": {}})
    plan.append({"capability": "quotes_history", "symbol": "HPG",
                 "query": {"limit": 5, "order": "DESC", "from": from_intraday, "to": to_intraday}})

    for symbol in TICKERS:
        plan.append({"capability": "close_price", "symbol": symbol, "query": {}})
    plan.append({"capability": "expected_price", "symbol": "HPG",
                 "query": {"limit": 5, "order": "DESC", "from": from_intraday, "to": to_intraday}})

    for symbol in TICKERS:
        plan.append({"capability": "foreign_trading", "symbol": symbol,
                     "query": {"limit": 5, "order": "DESC", "from": from_intraday, "to": to_intraday}})
    return plan


def build_point_in_time_call_plan() -> list[dict[str, Any]]:
    """A small, fixed, bounded plan answering exactly two open questions from
    the general qualification pass: (1) does a "historical" quotes/foreign-
    trading query genuinely return a different, correctly-scoped past state,
    or always just today's current state relabelled; (2) does bid/ask depth
    exist on a T-board (the put-through/negotiated hypothesis's boards), or
    only on G-boards. Reuses PAST_SESSION_DATE as the one prior closed
    session already cross-checked against vn_stock.db in the prior milestone.
    """
    now = vn_time.vn_now()
    to_recent, from_recent = _epoch(now), _epoch(now - timedelta(minutes=90))
    from_early, to_early = _epoch(
        now.replace(hour=9, minute=0, second=0, microsecond=0)
    ), _epoch(now.replace(hour=10, minute=30, second=0, microsecond=0))
    from_past, to_past = _session_window_epoch(PAST_SESSION_DATE)

    plan: list[dict[str, Any]] = [dict(_AUTH_CHECK_CALL, family_note="calendar")]

    # (2) T-board depth existence -- explicit boardId, never tried in the
    # general pass (which only ever omitted boardId).
    plan.append({"capability": "quotes_latest", "symbol": "HPG", "query": {"boardId": "T1"}})

    # (1) point-in-time: three quotes-history windows for the same ticker --
    # "recent" (last 90 min), "early-today" (session open), and "past-session"
    # (the fully closed 2026-08-07 day). If early-today and recent return
    # different book contents, same-day time-scoping is real. If past-session
    # returns 2026-08-07-shaped data (not today's), cross-session point-in-time
    # is real; if it 400s, errors, or silently returns today's book, it is not.
    plan.append({"capability": "quotes_history", "symbol": "HPG",
                 "query": {"limit": 5, "order": "DESC", "from": from_recent, "to": to_recent},
                 "pit_label": "recent_90min"})
    plan.append({"capability": "quotes_history", "symbol": "HPG",
                 "query": {"limit": 5, "order": "ASC", "from": from_early, "to": to_early},
                 "pit_label": "early_today"})
    plan.append({"capability": "quotes_history", "symbol": "HPG",
                 "query": {"limit": 5, "order": "DESC", "from": from_past, "to": to_past},
                 "pit_label": "past_session_2026_08_07"})

    # (1) same test for foreign-trading, all three tickers, past session only
    # -- the general pass already has today's window for all three, so only
    # the past-session leg is new.
    for symbol in TICKERS:
        plan.append({"capability": "foreign_trading", "symbol": symbol,
                     "query": {"limit": 5, "order": "DESC", "from": from_past, "to": to_past},
                     "pit_label": "past_session_2026_08_07"})
    return plan


# The same 5 consecutive trading sessions already exactly cross-checked against
# vn_stock.db's VCI-sourced OHLCV series for HPG in the general qualification pass
# (2026-08-03 through 2026-08-07) -- reused here rather than picking a new window,
# so the foreign-value pilot lands on dates already independently proven to be 5
# real, consecutive, gap-free HOSE trading sessions.
FOREIGN_VALUE_SESSION_DATES: tuple[str, ...] = (
    "2026-08-03", "2026-08-04", "2026-08-05", "2026-08-06", "2026-08-07",
)


def build_foreign_value_call_plan() -> list[dict[str, Any]]:
    """Foreign-flow-value integration milestone: one bounded `foreign_trading`
    call per (ticker, session) pair -- 3 tickers x 5 sessions = 15 calls, each
    scoped to a single closed trading day (the only window size the general
    pass found the endpoint accepts for a past date). Not a sweep: every date
    is one of the 5 fixed FOREIGN_VALUE_SESSION_DATES, every ticker one of the
    3 fixed TICKERS -- nothing here expands from a prior response.

    order="DESC" is deliberate, not arbitrary: order="ASC" was tried first
    (2026-08-10) and returned zero rows, HTTP 200, for all 15 calls including
    a session (2026-08-07) that returns real rows under DESC -- an observed
    DNSE API quirk, not a data-absence finding. DESC also happens to be what
    this milestone needs anyway: the first (most recent) row in a DESC page
    carries that session's final, most-complete cumulative total* fields.
    """
    plan: list[dict[str, Any]] = [dict(_AUTH_CHECK_CALL, family_note="calendar")]
    for session_date in FOREIGN_VALUE_SESSION_DATES:
        from_ts, to_ts = _session_window_epoch(session_date)
        for symbol in TICKERS:
            plan.append({"capability": "foreign_trading", "symbol": symbol,
                         "query": {"limit": 5, "order": "DESC", "from": from_ts, "to": to_ts},
                         "pit_label": f"session_{session_date.replace('-', '_')}"})
    return plan


# DNSE OHLC corporate-action price-basis qualification milestone (2026-08-10). Both
# events are already retained under qualified corporate-action authority
# (vn_stock.db's corporate_event_records, provider VCI, revision_status="observed")
# and independently cited by the closed VCI price-basis investigation
# (docs/DECISIONS.md, "The VCI historical series is not the as-quoted series") --
# reused as-is, not discovered from provider data. window_from/window_to are
# real vn_stock.db trading dates spanning 5+ sessions before and after each
# ticker's own exright_date, read once from vn_stock.db (never inferred).
PRICE_BASIS_EVENTS: tuple[dict[str, str], ...] = (
    {
        "ticker": "HPG", "event_code": "ISS", "exright_date": "2026-05-25",
        "exercise_ratio": "0.1",  # 10% stock dividend: new_shares = old_shares * 1.1
        "window_from": "2026-05-15", "window_to": "2026-06-03",
    },
    {
        "ticker": "VCB", "event_code": "DIV", "exright_date": "2026-07-23",
        "value_per_share_vnd": "450.0",  # cash dividend, absolute VND/share
        "window_from": "2026-07-13", "window_to": "2026-07-31",
    },
)


def _date_window_epoch(date_from: str, date_to: str) -> tuple[int, int]:
    """[00:00 date_from, 23:59:59 date_to] Asia/Ho_Chi_Minh, as epoch seconds --
    the same multi-day-window shape already proven to work for ohlc's
    resolution="1D" token (unlike the same-day-only history endpoints)."""
    from datetime import datetime

    start = datetime.strptime(date_from, "%Y-%m-%d").replace(tzinfo=vn_time.VN_TZ)
    end = (datetime.strptime(date_to, "%Y-%m-%d").replace(tzinfo=vn_time.VN_TZ)
          + timedelta(days=1) - timedelta(seconds=1))
    return _epoch(start), _epoch(end)


def build_price_basis_call_plan() -> list[dict[str, Any]]:
    """Exactly 2 bounded ohlc calls beyond the mandatory auth check -- one per
    PRICE_BASIS_EVENTS entry, resolution="1D" (the only working daily-bar
    token; "D" is accepted but returns null/empty per the general
    qualification pass). No sweep, no per-session calls, no ticker or event
    added beyond the fixed two already selected under qualified corporate-
    action authority."""
    plan: list[dict[str, Any]] = [dict(_AUTH_CHECK_CALL, family_note="calendar")]
    for event in PRICE_BASIS_EVENTS:
        from_ts, to_ts = _date_window_epoch(event["window_from"], event["window_to"])
        plan.append({"capability": "ohlc", "symbol": None,
                     "query": {"type": "STOCK", "symbol": event["ticker"], "resolution": "1D",
                               "from": from_ts, "to": to_ts},
                     "pit_label": f"price_basis_{event['ticker']}_{event['exright_date'].replace('-', '_')}"})
    return plan


# DNSE current-state price-only analytics milestone (2026-08-10). HPG is the only
# production-universe ticker with its own retained DNSE OHLC price-basis evidence
# event (dnse_ohlc_price_basis_capability.EVIDENCE_QUALIFIED_TICKERS) -- VCB also
# qualifies but is not a Stock Lookup production-universe ticker, and this
# milestone's own evidence needs no new VCB call (the already-retained
# price-basis evidence is reused directly by the offline shadow-report step).
# window_from/window_to are real vn_stock.db trading dates (19 sessions,
# confirmed gap-free for HPG) chosen to deliberately NOT overlap the
# 2026-05-25 stock-dividend event window already used for price-basis
# qualification, so this is a plain, uneventful current-state window -- not a
# re-run of that qualification. Deliberately kept under 20 sessions: a wider
# window's o/h/l/c/t/v arrays each exceed dnse_market_data._bound_large_lists()'s
# 20-item cap and get replaced with a {"list_truncated": True, ...} summary in
# the *retained* evidence file (the live response itself is unaffected) --
# confirmed empirically during this milestone (a first attempt at a 37-session
# window produced unusable truncated evidence).
CURRENT_STATE_TICKER = "HPG"
CURRENT_STATE_WINDOW = {"from": "2026-07-14", "to": "2026-08-07"}


def build_current_state_call_plan() -> list[dict[str, Any]]:
    """Exactly 1 bounded ohlc call beyond the mandatory auth check -- HPG only,
    resolution="1D" (the only working daily-bar token), CURRENT_STATE_WINDOW.
    No sweep, no other ticker: VCB's already-retained price-basis evidence is
    reused offline instead of being re-fetched."""
    from_ts, to_ts = _date_window_epoch(CURRENT_STATE_WINDOW["from"], CURRENT_STATE_WINDOW["to"])
    return [
        dict(_AUTH_CHECK_CALL, family_note="calendar"),
        {"capability": "ohlc", "symbol": None,
         "query": {"type": "STOCK", "symbol": CURRENT_STATE_TICKER, "resolution": "1D",
                   "from": from_ts, "to": to_ts},
         "pit_label": f"current_state_{CURRENT_STATE_TICKER}_{CURRENT_STATE_WINDOW['from'].replace('-', '_')}"
                      f"_{CURRENT_STATE_WINDOW['to'].replace('-', '_')}"},
    ]


# DNSE index return-series qualification milestone (2026-08-10). VNINDEX only
# (Step 3: one qualified benchmark is sufficient; VN30 is not queried here).
# Deliberately reuses CURRENT_STATE_WINDOW's exact dates so the same
# vn_stock.db-confirmed 19-session, gap-free, sub-20-item calendar already
# proven for HPG applies here too, without re-deriving a second window.
INDEX_RETURN_SERIES_BENCHMARK = "VNINDEX"
INDEX_RETURN_SERIES_WINDOW = dict(CURRENT_STATE_WINDOW)


def build_index_return_series_call_plan() -> list[dict[str, Any]]:
    """Auth check, then exactly 2 *identical* bounded ohlc calls for VNINDEX --
    same window requested twice, deliberately, to empirically test whether
    DNSE's index history is deterministic across repeated queries (Step 5
    item 8), not to compare two different periods."""
    from_ts, to_ts = _date_window_epoch(
        INDEX_RETURN_SERIES_WINDOW["from"], INDEX_RETURN_SERIES_WINDOW["to"]
    )
    query = {"type": "INDEX", "symbol": INDEX_RETURN_SERIES_BENCHMARK, "resolution": "1D",
             "from": from_ts, "to": to_ts}
    label = (f"index_return_series_{INDEX_RETURN_SERIES_BENCHMARK}_"
             f"{INDEX_RETURN_SERIES_WINDOW['from'].replace('-', '_')}_"
             f"{INDEX_RETURN_SERIES_WINDOW['to'].replace('-', '_')}")
    return [
        dict(_AUTH_CHECK_CALL, family_note="calendar"),
        {"capability": "ohlc", "symbol": None, "query": dict(query), "pit_label": f"{label}_call_1"},
        {"capability": "ohlc", "symbol": None, "query": dict(query), "pit_label": f"{label}_call_2"},
    ]


def _run_one(entry: dict[str, Any], api_key: str, api_secret: str) -> dict[str, Any]:
    result = request_capability(
        entry["capability"], api_key=api_key, api_secret=api_secret,
        symbol=entry.get("symbol"), query=entry.get("query"),
    )
    if result.get("ok") and "body_redacted" in result:
        result["schema"] = top_level_schema(result["body_redacted"])
    if "pit_label" in entry:
        result["pit_label"] = entry["pit_label"]
    return result


_PLAN_BY_MODE = {
    "matrix": build_call_plan,
    "pit": build_point_in_time_call_plan,
    "foreign-value": build_foreign_value_call_plan,
    "price-basis": build_price_basis_call_plan,
    "current-state": build_current_state_call_plan,
    "index-return-series": build_index_return_series_call_plan,
}


def run(mode: str, *, out_dir: Path) -> dict[str, Any]:
    creds = credentials_for_request()
    if creds is None:
        return {"status": CREDENTIAL_INJECTION_REQUIRED}
    api_key, api_secret = creds

    auth_result = _run_one(_AUTH_CHECK_CALL, api_key, api_secret)
    generated_at = vn_time.vn_now_iso()
    if not auth_result.get("ok"):
        report = {
            "status": "DNSE_AUTHENTICATION_FAIL",
            "generated_at": generated_at,
            "auth_check": auth_result,
            "results": [auth_result],
        }
        _write_evidence(out_dir, report)
        return report

    if mode == "auth":
        report = {
            "status": "DNSE_AUTHENTICATION_PASS",
            "generated_at": generated_at,
            "auth_check": auth_result,
            "results": [auth_result],
        }
        _write_evidence(out_dir, report)
        return report

    # mode in {"matrix", "pit"}: auth already passed above; run the rest of
    # the selected bounded plan ([0] is the same working_dates call already run).
    results = [auth_result]
    for entry in _PLAN_BY_MODE[mode]()[1:]:
        results.append(_run_one(entry, api_key, api_secret))

    ok_count = sum(1 for r in results if r.get("ok"))
    report = {
        "status": "DNSE_AUTHENTICATION_PASS",
        "generated_at": generated_at,
        "call_count": len(results),
        "ok_count": ok_count,
        "failed_count": len(results) - ok_count,
        "auth_check": auth_result,
        "results": results,
    }
    _write_evidence(out_dir, report)
    return report


def _write_evidence(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "probe_results.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )


def _summary(report: dict[str, Any]) -> dict[str, Any]:
    """The compact, always-safe-to-print form -- full bodies stay in the evidence file."""
    by_family: dict[str, dict[str, int]] = {}
    by_pit_label: dict[str, dict[str, Any]] = {}
    for r in report.get("results", []):
        fam = r.get("family", "auth")
        bucket = by_family.setdefault(fam, {"ok": 0, "failed": 0})
        bucket["ok" if r.get("ok") else "failed"] += 1
        if "pit_label" in r:
            by_pit_label[f'{r["pit_label"]}:{r["capability"]}:{r.get("endpoint")}'] = {
                "ok": r.get("ok"), "http_status": r.get("http_status"),
                "error_code": r.get("error_code"),
            }
    summary = {
        "status": report["status"],
        "generated_at": report.get("generated_at"),
        "call_count": report.get("call_count", len(report.get("results", []))),
        "ok_count": report.get("ok_count"),
        "failed_count": report.get("failed_count"),
        "by_family": by_family,
        "auth_http_status": report.get("auth_check", {}).get("http_status"),
        "auth_error_code": report.get("auth_check", {}).get("error_code"),
    }
    if by_pit_label:
        summary["by_pit_label"] = by_pit_label
    return summary


_DEFAULT_OUT_DIR_BY_MODE = {
    "auth": DEFAULT_OUT_DIR,
    "matrix": DEFAULT_OUT_DIR,
    "pit": PIT_OUT_DIR,
    "foreign-value": FOREIGN_VALUE_OUT_DIR,
    "price-basis": PRICE_BASIS_OUT_DIR,
    "current-state": CURRENT_STATE_OUT_DIR,
    "index-return-series": INDEX_RETURN_SERIES_OUT_DIR,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",
                         help="Actually call the network. Without this, only the call plan is printed.")
    parser.add_argument("--probe",
                         choices=("auth", "matrix", "pit", "foreign-value", "price-basis", "current-state",
                                  "index-return-series"),
                         default="auth")
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args(argv)
    out_dir = Path(args.out_dir) if args.out_dir else _DEFAULT_OUT_DIR_BY_MODE[args.probe]

    if not args.live:
        plan = _PLAN_BY_MODE.get(args.probe, lambda: [dict(_AUTH_CHECK_CALL)])()
        print(json.dumps({"dry_run": True, "probe": args.probe,
                          "call_plan": plan}, indent=2, sort_keys=True, default=str))
        return 0

    if credential_status()["configured"] is False:
        print(CREDENTIAL_INJECTION_REQUIRED)
        return 2

    report = run(args.probe, out_dir=out_dir)
    print(json.dumps(_summary(report), indent=2, sort_keys=True))
    if report["status"] == CREDENTIAL_INJECTION_REQUIRED:
        return 2
    if report["status"] == "DNSE_AUTHENTICATION_FAIL":
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
