"""Market-wide current-session descriptive DNSE board-composition dataset."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any, Mapping

import dnse_trades_liquidity_basis as basis

CONTRACT_VERSION = "market_wide_current_liquidity_research/v1"
MILESTONE = "MARKET_WIDE_CURRENT_LIQUIDITY_RESEARCH_SCALEOUT_V1"
OFFICIAL_LIQUIDITY_OWNER = "official_exchange_liquidity_research/v1"
DESCRIPTIVE_ONLY = "DESCRIPTIVE_ONLY"
PER_RECORD = "PER_RECORD"
AS_TRADED_NOT_CA_NORMALIZED = "AS_TRADED_NOT_CA_NORMALIZED"


def artifact_authority_boundary(*, eligible_count: int, universe_count: int) -> dict[str, Any]:
    """Artifact summary for this descriptive DNSE board-composition dataset.

    Per-record fitness remains authoritative. This artifact does not emit ADTV/ADV; those uses
    are owned by official_exchange_liquidity_research/v1 and are never a single global boolean.
    """
    return {
        "CURRENT_SESSION_LIQUIDITY_RESEARCH": {
            "state": DESCRIPTIVE_ONLY,
            "scope": "SCOPED",
            "eligible_count": eligible_count,
            "denominator": universe_count,
            "authority": "CURRENT_SESSION_DNSE_BOARD_COMPOSITION_ONLY",
        },
        "ADTV_RESEARCH": {"state": PER_RECORD, "in_this_artifact": False, "owned_by": OFFICIAL_LIQUIDITY_OWNER},
        "ADV_VOLUME_RESEARCH": {
            "state": PER_RECORD, "in_this_artifact": False, "owned_by": OFFICIAL_LIQUIDITY_OWNER,
            "basis": AS_TRADED_NOT_CA_NORMALIZED,
        },
        "QUALIFIED_LIQUIDITY_INPUTS": {"state": PER_RECORD, "owned_by": OFFICIAL_LIQUIDITY_OWNER},
        "POSITION_SIZING": "BLOCKED",
        "EXECUTION_CAPACITY": "BLOCKED",
        "LIVE_POSITION_SIZING": "BLOCKED",
        "PIT_BACKTEST": "BLOCKED",
        "EXECUTION_REPLAY": "BLOCKED",
        "RAW_AS_TRADED": "NOT_PROMOTED",
        "gross_trade_amount": "NON_AUTHORITATIVE_SCALE_BASIS_UNRESOLVED",
        "derived_price_times_shares": "NOT_COMPUTED",
        "per_record_fitness_is_authoritative": True,
        "artifact_summary_cannot_override_per_record_fitness": True,
    }


def _canon(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def content_identity(value: Mapping[str, Any]) -> dict[str, str]:
    """Recompute this artifact's content hash from its own bytes, excluding the identity
    fields it carries itself. Mirrors dnse_fhsc_market_composition_scaleout.content_identity()
    / dnse_fhsc_volume_basis.content_identity() so a downstream consumer (e.g.
    export_ai_bundle.py) can verify a retained artifact reproduces its own recorded
    artifact_sha256 before attaching any of its records to a bundle."""
    payload = {key: item for key, item in value.items() if key not in {"artifact_sha256", "artifact_identity"}}
    digest = hashlib.sha256(_canon(payload).encode("utf-8")).hexdigest()
    return {"artifact_sha256": digest, "artifact_identity": f"market_wide_current_liquidity_research:{digest}"}


def _ohlc_volume(body: Mapping[str, Any], session: str) -> float | None:
    times, volumes = body.get("t"), body.get("v")
    if not isinstance(times, list) or not isinstance(volumes, list) or len(times) != len(volumes):
        return None
    from datetime import datetime, timezone
    from vn_time import VN_TZ
    found: list[float] = []
    for epoch, volume in zip(times, volumes):
        if isinstance(epoch, (int, float)) and not isinstance(epoch, bool) and isinstance(volume, (int, float)) and not isinstance(volume, bool):
            date = datetime.fromtimestamp(epoch, tz=timezone.utc).astimezone(VN_TZ).date().isoformat()
            if date == session:
                found.append(float(volume))
    return found[0] if len(found) == 1 else None


def _record(ticker: str, trade: Mapping[str, Any], ohlc: Mapping[str, Any]) -> dict[str, Any]:
    if not trade.get("ok"):
        return {"ticker": ticker, "disposition": trade.get("disposition", "PROVIDER_REJECTED"), "reason": trade.get("reason", "TRADES_LATEST_UNAVAILABLE")}
    parsed = basis.parse_trades_response(trade["body"], symbol=ticker, endpoint="trades_latest")
    if parsed["parse_status"] != "PARSED":
        return {"ticker": ticker, "disposition": "MALFORMED", "reason": parsed["parse_status"]}
    snapshot = basis.board_latest_snapshot(parsed["records"])
    session = snapshot["target_session_date"]
    active = [item for item in snapshot["boards"].values() if item.get("activity_state") == basis.OBSERVED_ACTIVE_THIS_SESSION]
    if not session or not active:
        return {"ticker": ticker, "disposition": "INCOMPLETE", "reason": "NO_CURRENT_SESSION_ACTIVE_BOARD", "board_snapshot": snapshot}
    if not ohlc.get("ok"):
        return {"ticker": ticker, "disposition": ohlc.get("disposition", "PROVIDER_REJECTED"), "reason": "CURRENT_OHLC_UNAVAILABLE", "board_snapshot": snapshot}
    volume = _ohlc_volume(ohlc["body"], session)
    if volume is None:
        return {"ticker": ticker, "disposition": "MISSING", "reason": "COMPATIBLE_CURRENT_OHLC_V_MISSING", "board_snapshot": snapshot}
    categories = basis.board_category_totals(snapshot)
    raw_total = sum(item["active_volume_raw_total"] for item in categories.values())
    for item in categories.values():
        item["provider_raw_composition_ratio"] = (item["active_volume_raw_total"] / raw_total if raw_total else None)
        item["ratio_basis"] = "CURRENT_SESSION_PROVIDER_RAW_COUNTERS_ONLY_NOT_EXECUTED_SHARE_OR_TURNOVER_RATIO"
    cross = basis.g1_scale_cross_check(snapshot, ohlc_v=volume)
    contract = basis.session_liquidity_research_contract(current_session_boards_active=True, historical_scan_state=None)
    basis.assert_fail_closed(contract)
    return {"ticker": ticker, "disposition": "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE", "session": session,
            "board_snapshot": snapshot, "board_composition": categories, "g1_v_reconciliation": cross,
            "current_ohlc_v": volume, "liquidity_research_contract": contract,
            "value_status": "GROSS_TRADE_AMOUNT_RETAINED_ONLY_NON_AUTHORITATIVE_SCALE_BASIS_UNRESOLVED"}


def build_artifact(*, candidates: list[str], trades: Mapping[str, Mapping[str, Any]], ohlc: Mapping[str, Mapping[str, Any]], requested_at: str) -> dict[str, Any]:
    records = {ticker: _record(ticker, trades.get(ticker, {"ok": False, "disposition": "MISSING"}), ohlc.get(ticker, {"ok": False, "disposition": "MISSING"})) for ticker in sorted(candidates)}
    counts = Counter(row["disposition"] for row in records.values())
    eligible = [row for row in records.values() if row["disposition"] == "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE"]
    artifact: dict[str, Any] = {"schema_version": "1.0.0", "contract_version": CONTRACT_VERSION, "milestone": MILESTONE,
        "requested_at": requested_at, "universe": {"canonical_candidate_count": len(candidates), "authority": "runtime_metadata_ticker_sorted_v1"},
        "coverage": {"disposition_counts": dict(sorted(counts.items())), "reconciled_count": len(records), "eligible_current_session_count": len(eligible), "unattempted_without_disposition": 0},
        "records": records,
        "authority_boundary": artifact_authority_boundary(
            eligible_count=len(eligible), universe_count=len(records),
        )}
    identity = content_identity(artifact)
    artifact["artifact_sha256"] = identity["artifact_sha256"]
    artifact["artifact_identity"] = identity["artifact_identity"]
    return artifact


def _norm_fetch_result(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "ok": bool(result.get("ok")),
        "body": result.get("body"),
        "disposition": "PROVIDER_REJECTED" if not result.get("ok") else None,
        "reason": result.get("error_code"),
    }


def fetch_ticker_liquidity(ticker: str, api_key: str, api_secret: str, session: str) -> tuple[str, dict[str, Any], dict[str, Any]]:
    from datetime import datetime, timedelta
    import vn_time
    from stocklookup_core.acquisition.dnse_bulk_market_data import fetch_capability_raw

    start = datetime.fromisoformat(session).replace(tzinfo=vn_time.VN_TZ)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return (
        ticker,
        _norm_fetch_result(fetch_capability_raw("trades_latest", api_key=api_key, api_secret=api_secret, symbol=ticker, query={})),
        _norm_fetch_result(fetch_capability_raw(
            "ohlc",
            api_key=api_key,
            api_secret=api_secret,
            symbol=None,
            query={"type": "STOCK", "symbol": ticker, "resolution": "1D", "from": int(start.timestamp()), "to": int(end.timestamp())},
        )),
    )


def load_snapshot_meta(path: Any) -> tuple[Any, list[str]]:
    """Stream-extract ``(snapshot_identity, sorted_candidates)`` without retaining record bodies."""
    from pathlib import Path
    from stocklookup_core.evidence.artifact_stream import ObjectStream

    snapshot_identity = None
    candidates: list[str] | None = None
    with Path(path).open("r", encoding="utf-8") as source:
        parser = ObjectStream(source, limit=64 * 1024 * 1024, sorted_required=False)
        for key in parser.members():
            if key == "snapshot_identity":
                snapshot_identity = parser.value()
            elif key == "records":
                if parser.peek() == "{":
                    keys: list[str] = []
                    for ticker in parser.members():
                        keys.append(ticker)
                        row = parser.value()
                        del row
                    candidates = sorted(keys)
                else:
                    candidates = sorted(parser.value())
            else:
                value = parser.value()
                del value
        if parser.peek():
            raise ValueError("ACCEPTANCE_TRAILING_JSON")
    if candidates is None:
        raise KeyError("records")
    return snapshot_identity, candidates


def batch_path(out: Any, index: int):
    from pathlib import Path

    return Path(out) / "batches" / f"batch-{index:03d}.json"


def run_batch_from_meta(
    snapshot_identity: Any,
    candidates: list[str],
    out: Any,
    index: int,
    size: int,
    session: str,
    workers: int,
    *,
    creds: tuple[str, str] | None = None,
    clear_env: bool = True,
    fetcher=None,
) -> None:
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import os
    from pathlib import Path
    import dnse_secrets_env
    from dnse_access import CREDENTIAL_ENV_PAIRS, credentials_for_request

    out_dir = Path(out)
    symbols = candidates[index * size:(index + 1) * size]
    target = batch_path(out_dir, index)
    if not symbols:
        raise ValueError("BATCH_INDEX_OUT_OF_RANGE")
    if target.exists():
        old = json.loads(target.read_text(encoding="utf-8"))
        if old["symbols"] == symbols and old["session"] == session:
            print(f"REUSED {target}")
            return
        raise ValueError("BATCH_PATH_CONFLICT")
    local_creds = creds
    if local_creds is None:
        dnse_secrets_env.ensure_credentials_loaded()
        local_creds = credentials_for_request()
    if not local_creds:
        raise RuntimeError("DNSE_CREDENTIAL_INJECTION_REQUIRED")
    fetch_one = fetcher or fetch_ticker_liquidity
    try:
        trades: dict[str, Any] = {}
        ohlc: dict[str, Any] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(fetch_one, ticker, *local_creds, session) for ticker in symbols]
            for future in as_completed(futures):
                ticker, trade_row, ohlc_row = future.result()
                trades[ticker] = trade_row
                ohlc[ticker] = ohlc_row
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "snapshot_identity": snapshot_identity,
                    "session": session,
                    "symbols": symbols,
                    "trades": trades,
                    "ohlc": ohlc,
                },
                ensure_ascii=False,
                sort_keys=True,
            ) + "\n",
            encoding="utf-8",
        )
        print(target)
        trades.clear()
        ohlc.clear()
    finally:
        if clear_env:
            for key_a, key_b in CREDENTIAL_ENV_PAIRS:
                os.environ.pop(key_a, None)
                os.environ.pop(key_b, None)


def consolidate_from_meta(snapshot_identity: Any, candidates: list[str], out: Any, session: str) -> None:
    from pathlib import Path

    out_dir = Path(out)
    seen: list[str] = []
    trades: dict[str, Any] = {}
    ohlc: dict[str, Any] = {}
    for path in sorted((out_dir / "batches").glob("batch-*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("snapshot_identity") != snapshot_identity or payload.get("session") != session:
            raise ValueError("BATCH_IDENTITY_MISMATCH")
        seen += payload["symbols"]
        trades.update(payload["trades"])
        ohlc.update(payload["ohlc"])
    if sorted(seen) != candidates or len(seen) != len(set(seen)):
        raise ValueError(f"INCOMPLETE_BATCH_SET:{len(set(seen))}/{len(candidates)}")
    artifact = build_artifact(
        candidates=candidates,
        trades=trades,
        ohlc=ohlc,
        requested_at=f"SESSION_BOUND:{session}",
    )
    artifact["resolved_completed_session"] = session
    artifact["universe"]["source_snapshot_identity"] = snapshot_identity
    # build_artifact() stamps artifact_sha256/artifact_identity BEFORE the two lines above add
    # resolved_completed_session and universe.source_snapshot_identity, so that stamp used to
    # cover a strict subset of the persisted payload. Re-stamp over the complete final dict so
    # the recorded hash actually reproduces from 100% of what gets written to disk -- the same
    # contract every content_identity() sibling (dnse_fhsc_market_composition_scaleout.py,
    # dnse_fhsc_volume_basis.py) already guarantees.
    identity = content_identity(artifact)
    artifact["artifact_sha256"] = identity["artifact_sha256"]
    artifact["artifact_identity"] = identity["artifact_identity"]
    (out_dir / "market_wide_current_liquidity_research_artifact.json").write_text(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(artifact["artifact_identity"])
    trades.clear()
    ohlc.clear()


def run_all_batches(
    snapshot: Any,
    out: Any,
    session: str,
    *,
    batch_size: int = 100,
    workers: int = 8,
    consolidate_after: bool = True,
    on_batch_begin=None,
    on_batch_complete=None,
    on_consolidate_begin=None,
    on_consolidate_end=None,
    fetcher=None,
) -> None:
    """Run all liquidity batches (and optional consolidate) in one process, reading snapshot once."""
    import gc
    import math
    import os
    from pathlib import Path
    import dnse_secrets_env
    from dnse_access import CREDENTIAL_ENV_PAIRS, credentials_for_request

    out_dir = Path(out)
    snapshot_identity, candidates = load_snapshot_meta(snapshot)
    num_candidates = len(candidates)
    num_batches = math.ceil(num_candidates / batch_size) if num_candidates else 0
    if on_batch_begin is not None:
        on_batch_begin(num_batches, num_candidates)
    prior_env = {key: os.environ.get(key) for pair in CREDENTIAL_ENV_PAIRS for key in pair}
    loaded_creds: tuple[str, str] | None = None
    try:
        for index in range(num_batches):
            symbols = candidates[index * batch_size:(index + 1) * batch_size]
            target = batch_path(out_dir, index)
            needs_fetch = True
            if target.exists():
                old = json.loads(target.read_text(encoding="utf-8"))
                if old["symbols"] == symbols and old["session"] == session:
                    print(f"REUSED {target}")
                    needs_fetch = False
                else:
                    raise ValueError("BATCH_PATH_CONFLICT")
            if needs_fetch:
                if loaded_creds is None:
                    dnse_secrets_env.ensure_credentials_loaded()
                    loaded_creds = credentials_for_request()
                    if not loaded_creds:
                        raise RuntimeError("DNSE_CREDENTIAL_INJECTION_REQUIRED")
                run_batch_from_meta(
                    snapshot_identity,
                    candidates,
                    out_dir,
                    index,
                    batch_size,
                    session,
                    workers,
                    creds=loaded_creds,
                    clear_env=False,
                    fetcher=fetcher,
                )
            if on_batch_complete is not None:
                on_batch_complete(index, num_batches, num_candidates)
            gc.collect()
    finally:
        for key_a, key_b in CREDENTIAL_ENV_PAIRS:
            if prior_env[key_a] is None:
                os.environ.pop(key_a, None)
            if prior_env[key_b] is None:
                os.environ.pop(key_b, None)
    if consolidate_after:
        if on_consolidate_begin is not None:
            on_consolidate_begin(num_batches, num_candidates)
        consolidate_from_meta(snapshot_identity, candidates, out_dir, session)
        gc.collect()
        if on_consolidate_end is not None:
            on_consolidate_end(num_batches, num_candidates)
