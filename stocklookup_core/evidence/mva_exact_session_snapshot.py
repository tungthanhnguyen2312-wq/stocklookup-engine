"""Fail-closed DNSE-only exact-session shadow snapshot for MVA.

This module is deliberately separate from the dashboard runtime database.  It
materializes a bounded, immutable observation envelope which may feed shadow
research only; it never promotes a price basis or writes production data.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Callable, Mapping

from stocklookup_core.acquisition.dnse_bulk_market_data import fetch_capability_raw
from stocklookup_core.evidence.field_identity import stable_id
from stocklookup_core.evidence.freshness_history import latest_completed_market_day

VN_TZ = timezone(timedelta(hours=7))
LOOKBACK_SESSIONS = 20
EXACT_SESSION_OHLC_LOOKBACK_CALENDAR_DAYS = 365
CONTRACT_VERSION = "p3f9_exact_session_mva_snapshot/v2"
REQUIRED_ENVELOPE = {
    "is_actionable_for_execution": False,
    "pit_backtest_eligible": False,
    "liquidity_sizing_authority": "BLOCKED",
    "valuation_scope": "CURRENT_DESCRIPTIVE_ONLY",
}


def canonical_candidates(runtime_root: Path) -> list[str]:
    """Read, but never mutate, the existing canonical-candidate mapping."""
    database = runtime_root / "vn_stock.db"
    connection = sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        return [str(row[0]).upper() for row in connection.execute("SELECT ticker FROM metadata ORDER BY ticker")]
    finally:
        connection.close()


def resolved_completed_session(requested_at: datetime) -> str:
    local = requested_at.astimezone(VN_TZ) if requested_at.tzinfo else requested_at.replace(tzinfo=VN_TZ)
    return latest_completed_market_day(local).isoformat()


def _row_date(epoch: Any) -> str | None:
    if isinstance(epoch, bool) or not isinstance(epoch, (int, float)):
        return None
    return datetime.fromtimestamp(epoch, tz=timezone.utc).astimezone(VN_TZ).date().isoformat()


def _observation_rows(body: Mapping[str, Any], *, requested_session: str, query: Mapping[str, Any], retrieved_at: str) -> tuple[list[dict[str, Any]], str | None]:
    arrays = {key: body.get(key) for key in ("t", "o", "h", "l", "c", "v")}
    if any(not isinstance(value, list) for value in arrays.values()):
        return [], "MALFORMED_RESPONSE"
    sizes = {len(value) for value in arrays.values()}
    if len(sizes) != 1:
        return [], "MALFORMED_RESPONSE"
    rows: list[dict[str, Any]] = []
    for index, epoch in enumerate(arrays["t"]):
        session = _row_date(epoch)
        close = arrays["c"][index]
        volume = arrays["v"][index]
        if session is None or isinstance(close, bool) or not isinstance(close, (int, float)) or isinstance(volume, bool) or not isinstance(volume, (int, float)):
            continue
        rows.append({
            "session": session, "open": arrays["o"][index], "high": arrays["h"][index], "low": arrays["l"][index],
            "close": close, "volume": int(volume), "provider": "DNSE", "dataset": "DNSE_OHLC_1D",
            "field_identity": {"open": "DNSE_OHLC.open", "high": "DNSE_OHLC.high", "low": "DNSE_OHLC.low", "close": "DNSE_OHLC.close", "volume": "DNSE_OHLC.volume"},
            "field_representation": {"open": "DNSE_PROVIDER_NATIVE_RAW", "high": "DNSE_PROVIDER_NATIVE_RAW", "low": "DNSE_PROVIDER_NATIVE_RAW", "close": "DNSE_PROVIDER_NATIVE_RAW"},
            "transformation_identity": "identity_provider_numeric_ohlc/v1",
            "price_unit": "SOURCE_PRICE_UNIT_UNDOCUMENTED",
            "request": dict(query), "retrieved_at": retrieved_at,
            "price_basis": "CURRENT_DESCRIPTIVE_DNSE_REST_ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED",
            "qualification": "CURRENT_MARKET_DESCRIPTIVE_QUALIFIED_ONLY",
        })
    exact = [row for row in rows if row["session"] == requested_session]
    if len(exact) != 1:
        return rows, "EXACT_SESSION_MISSING" if not exact else "EXACT_SESSION_AMBIGUOUS"
    return rows, None


def materialize_snapshot(*, candidates: list[str], requested_at: datetime, api_key: str, api_secret: str,
                         target_session: str | None = None,
                         fetcher: Callable[..., dict[str, Any]] = fetch_capability_raw, workers: int = 8,
                         request_limit: int | None = None,
                         progress_callback: Callable[[Mapping[str, Any]], None] | None = None) -> dict[str, Any]:
    """Fetch each canonical candidate through one generic DNSE path, no fallback."""
    observed_at = requested_at.astimezone(VN_TZ) if requested_at.tzinfo else requested_at.replace(tzinfo=VN_TZ)
    if target_session is None:
        target = resolved_completed_session(observed_at)
        target_mode = "LATEST_COMPLETED_AT_OBSERVED_AT"
    else:
        try:
            target = datetime.fromisoformat(str(target_session)).date().isoformat()
        except ValueError as exc:
            raise ValueError("INVALID_TARGET_SESSION") from exc
        if target > observed_at.date().isoformat():
            raise ValueError("TARGET_SESSION_AFTER_OBSERVED_AT")
        target_mode = "EXPLICIT_TARGET_SESSION"
    start = datetime.combine(datetime.fromisoformat(target).date() - timedelta(days=EXACT_SESSION_OHLC_LOOKBACK_CALENDAR_DAYS), datetime.min.time(), VN_TZ)
    end = datetime.combine(datetime.fromisoformat(target).date() + timedelta(days=1), datetime.min.time(), VN_TZ) - timedelta(seconds=1)
    query_base = {"resolution": "1D", "from": int(start.timestamp()), "to": int(end.timestamp()), "type": "STOCK"}
    retrieved_at = observed_at.isoformat()

    def one(ticker: str) -> tuple[str, dict[str, Any], int]:
        query = {"symbol": ticker, **query_base}
        retries = 0
        response = fetcher("ohlc", api_key=api_key, api_secret=api_secret, symbol=None, query=query)
        if not response.get("ok"):
            err = str(response.get("error_code", "FETCH_FAILED"))
            if err == "rate_limited" or err.startswith("request_failed_"):
                import time
                time.sleep(0.2)
                retries = 1
                response = fetcher("ohlc", api_key=api_key, api_secret=api_secret, symbol=None, query=query)
        if not response.get("ok"):
            err = str(response.get("error_code", "FETCH_FAILED"))
            disp = "TRANSPORT_FAILED" if (err == "rate_limited" or err.startswith("request_failed_")) else "PROVIDER_REJECTED"
            return ticker, {"status": "FETCH_FAILED", "reason": err, "disposition": disp, "observations": [], "request": query}, retries
        body = response.get("body")
        if not isinstance(body, Mapping):
            return ticker, {"status": "MALFORMED_RESPONSE", "reason": "BODY_NOT_OBJECT", "disposition": "MALFORMED", "observations": [], "request": query}, retries
        rows, problem = _observation_rows(body, requested_session=target, query=query, retrieved_at=retrieved_at)
        payload_hash = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        if problem is None:
            disp = "EXACT_SESSION_RETAINED"
            status = "OBSERVED"
        elif problem == "EXACT_SESSION_MISSING":
            disp = "SESSION_MISSING"
            status = problem
        else:
            disp = "MALFORMED"
            status = problem
        return ticker, {"status": status, "reason": problem, "disposition": disp, "observations": rows,
                        "payload_hash": payload_hash, "request": query, "provider_endpoint": response.get("endpoint")}, retries

    attempted = candidates if request_limit is None else candidates[:max(0, request_limit)]
    records: dict[str, Any] = {}
    completed = observed = retries = failed = malformed = missing = rejected = transport_failed = 0
    if progress_callback is not None:
        try:
            progress_callback({
                "component": "DNSE exact-session",
                "subtask": "futures_completed",
                "progress_kind": "REQUESTS",
                "completed": 0,
                "total": len(attempted),
                "success_count": 0,
                "retry_count": 0,
                "failure_count": 0,
                "qualified_count": 0,
                "coverage_denominator": len(candidates),
                "status": "BEGIN",
                "downloaded_bytes": None,
                "downloaded_bytes_reason": "PAYLOAD_BYTES_NOT_OBSERVABLE",
                "disposition_counts": {"NOT_ATTEMPTED": len(candidates)},
            })
        except Exception:
            # The callback is operational only; a broken sink cannot affect acquisition.
            pass
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(one, ticker): ticker for ticker in attempted}
        for future in as_completed(futures):
            ticker, result, retry_count = future.result()
            records[ticker] = result
            completed += 1
            retries += retry_count
            disposition = result.get("disposition")
            if result.get("status") == "OBSERVED":
                observed += 1
            elif disposition == "SESSION_MISSING":
                missing += 1
            elif disposition == "MALFORMED":
                malformed += 1
                failed += 1
            elif disposition == "PROVIDER_REJECTED":
                rejected += 1
                failed += 1
            elif disposition == "TRANSPORT_FAILED":
                transport_failed += 1
                failed += 1
            if progress_callback is not None:
                try:
                    progress_callback({
                        "component": "DNSE exact-session",
                        "subtask": "futures_completed",
                        "progress_kind": "REQUESTS",
                        "completed": completed,
                        "total": len(attempted),
                        "current_item": ticker,
                        "success_count": observed,
                        "retry_count": retries,
                        "failure_count": failed,
                        "qualified_count": observed,
                        "coverage_denominator": len(candidates),
                        "status": "IN_PROGRESS" if completed < len(attempted) else "COMPLETED",
                        "downloaded_bytes": None,
                        "downloaded_bytes_reason": "PAYLOAD_BYTES_NOT_OBSERVABLE",
                        "disposition_counts": {
                            "EXACT_SESSION_RETAINED": observed,
                            "SESSION_MISSING": missing,
                            "MALFORMED": malformed,
                            "PROVIDER_REJECTED": rejected,
                            "TRANSPORT_FAILED": transport_failed,
                            "NOT_ATTEMPTED": len(candidates) - len(attempted),
                        },
                    })
                except Exception:
                    # The callback is operational only; a broken sink cannot affect acquisition.
                    pass
    for ticker in candidates:
        records.setdefault(ticker, {"status": "NOT_ATTEMPTED_BOUNDED_PROVIDER_WINDOW", "reason": "EXPLICIT_PARTIAL_MATERIALIZATION", "disposition": "NOT_ATTEMPTED", "observations": [], "request": None})
    records = {ticker: records[ticker] for ticker in sorted(records)}
    observed = sum(record["status"] == "OBSERVED" for record in records.values())
    session_counts: dict[str, int] = {}
    for record in records.values():
        for row in record["observations"]:
            if row["session"] <= target:
                session_counts[row["session"]] = session_counts.get(row["session"], 0) + 1
    sessions = sorted(session_counts, reverse=True)[:LOOKBACK_SESSIONS]
    sessions = list(reversed(sessions))
    complete = sum(record["status"] == "OBSERVED" and all(any(row["session"] == session for row in record["observations"]) for session in sessions) for record in records.values()) if len(sessions) == LOOKBACK_SESSIONS else 0
    disposition_counts = {
        "EXACT_SESSION_RETAINED": sum(r.get("disposition") == "EXACT_SESSION_RETAINED" for r in records.values()),
        "SESSION_MISSING": sum(r.get("disposition") == "SESSION_MISSING" for r in records.values()),
        "MALFORMED": sum(r.get("disposition") == "MALFORMED" for r in records.values()),
        "PROVIDER_REJECTED": sum(r.get("disposition") == "PROVIDER_REJECTED" for r in records.values()),
        "TRANSPORT_FAILED": sum(r.get("disposition") == "TRANSPORT_FAILED" for r in records.values()),
        "INSTRUMENT_UNRESOLVED": 0,
        "NOT_APPLICABLE": 0,
        "NOT_ATTEMPTED": sum(r.get("disposition") == "NOT_ATTEMPTED" for r in records.values()),
    }
    snapshot: dict[str, Any] = {
        "schema_version": "1.0.0", "contract_version": CONTRACT_VERSION, "artifact_type": "P3F9_MVA_EXACT_SESSION_SNAPSHOT",
        **REQUIRED_ENVELOPE,
        "resolved_completed_session": target, "retained_snapshot_session": target,
        "requested_at": retrieved_at, "observed_at": retrieved_at,
        "target_session": target, "target_session_mode": target_mode,
        "canonical_identity": "runtime_metadata_ticker_sorted_v1", "candidate_count": len(candidates),
        "candidate_pre_classification": {"ATTEMPT_ELIGIBLE": len(candidates), "NOT_APPLICABLE": 0, "INSTRUMENT_UNRESOLVED": 0, "EXPLICITLY_EXCLUDED_BY_EXISTING_CONTRACT": 0},
        "materialization_scope": "FULL_CANONICAL_CANDIDATE_SET" if request_limit is None else "EXPLICIT_PARTIAL_PROVIDER_WINDOW",
        "attempted_candidate_count": len(attempted), "exact_session_observed_count": observed, "empirical_20_session_complete_count": complete,
        "missing_current_session_count": len(candidates) - observed,
        "disposition_counts": disposition_counts,
        "unattempted_without_explicit_disposition": 0,
        "sessions": sessions,
        "source": {"provider": "DNSE", "endpoint": "/price/ohlc", "dataset": "DNSE_OHLC_1D", "request_contract": query_base,
                   "target_session": target, "observed_at": retrieved_at,
                   "no_older_session_substitution": True, "intraday_observations_used": False},
        "records": records,
        "authority_boundary": {"CURRENT_MARKET": "DESCRIPTIVE_QUALIFIED_ONLY", "RAW_AS_TRADED": "NOT_PROMOTED", "HISTORICAL_PIT": "BLOCKED",
                               "runtime_database_mutated": False},
    }
    snapshot["snapshot_sha256"] = stable_id(snapshot)
    snapshot["snapshot_identity"] = f"p3f9_exact_session_snapshot:{snapshot['snapshot_sha256']}"
    return snapshot


def write_snapshot(snapshot: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError("IMMUTABLE_SNAPSHOT_PATH_ALREADY_EXISTS")
    from stocklookup_core.acquisition.artifact_io import retain_immutable_bytes
    body = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    # Preserve the former text writer's platform newline bytes, publishing only
    # a complete fsynced sibling file. Never expose a partial snapshot on kill.
    if retain_immutable_bytes(path, body.replace("\n", os.linesep).encode("utf-8")):
        raise FileExistsError("IMMUTABLE_SNAPSHOT_PATH_ALREADY_EXISTS")
