"""Offline materializer for market-wide CURRENT RESEARCH valuation inputs.

Writes a new prospective artifact. It refuses to overwrite the governed
2026-08-21 / 2026-08-24 frozen valuation identities.
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.evidence.field_temporal_contract import stable_id
from stocklookup_core.financial.market_wide_current_fundamental_research import content_identity as fundamental_content_identity
from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import (
    attach_shadow_proxy_valuation,
    build_current_valuation_artifact,
    content_identity,
    official_research_universe_tickers,
)
from stocklookup_core.financial.market_wide_current_shares_resolver import (
    DEFAULT_REVIEWED_EXCHANGE_EVENTS_PATH,
    oldest_relevant_share_anchor_date,
    resolve_market_wide_shares, retained_exchange_share_observations,
    retained_official_cash_dividend_events, retained_official_share_events,
    retained_reviewed_exchange_ex_right_events, retained_unadjusted_daily_closes,
)
from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
from tools.run_p3f6_mva_provider_share_proxy import _metadata

OPS = ROOT / "operations-review"
DEFAULT_OUTPUT = OPS / "market-wide-current-valuation-research-scaleout-v1" / "market_wide_current_valuation_artifact.json"
DEFAULT_REPORT = OPS / "market-wide-current-valuation-research-scaleout-v1" / "market_wide_current_valuation_research_scaleout_report.json"
DEFAULT_FUNDAMENTAL = OPS / "market-wide-current-fundamental-research-v1-20260823" / "market_wide_current_fundamental_research_artifact.json"
DEFAULT_SHARES = OPS / "p3f5-current-share-promotion-review-20260820" / "p3f5_current_share_promotion_review_artifact.json"
DEFAULT_P3E = OPS / "p3e-fundamental-coverage-closeout-20260820" / "p3e_fundamental_coverage_closeout_artifact.json"
DEFAULT_OFFICIAL_UNIVERSE = OPS / "current-official-market-universe-integration-v1-20260824" / "current_official_market_universe_artifact.json"
FROZEN_OUTPUTS = {
    (OPS / "market-wide-current-valuation-v1-20260824" / "market_wide_current_valuation_artifact.json").resolve(),
    (OPS / "market-wide-current-valuation-v1-20260824-session20260824" / "market_wide_current_valuation_artifact.json").resolve(),
    (OPS / "market-wide-current-valuation-v1-20260825-session20260825" / "market_wide_current_valuation_artifact.json").resolve(),
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _verify_sources(price: dict, fundamental: dict, shares: dict, p3e: dict, official: dict | None) -> None:
    for source, hash_key in ((price, "snapshot_sha256"), (shares, "artifact_sha256"), (p3e, "artifact_sha256")):
        payload = dict(source)
        for key in ("artifact_sha256", "artifact_identity", "snapshot_sha256", "snapshot_identity"):
            payload.pop(key, None)
        if stable_id(payload) != source.get(hash_key):
            raise ValueError(f"SOURCE_SELF_VERIFICATION_FAILED:{hash_key}")
    if fundamental_content_identity(fundamental)["artifact_sha256"] != fundamental.get("artifact_sha256"):
        raise ValueError("SOURCE_SELF_VERIFICATION_FAILED:fundamental")
    if official is not None:
        from stocklookup_core.evidence.current_official_market_universe import _identity as official_identity
        expected = official_identity(official)
        if expected["artifact_sha256"] != official.get("artifact_sha256"):
            raise ValueError("SOURCE_SELF_VERIFICATION_FAILED:official_universe")


def _refuse_frozen_output(output: Path) -> None:
    if output.resolve() in FROZEN_OUTPUTS:
        raise ValueError("REFUSING_TO_OVERWRITE_FROZEN_VALUATION_ARTIFACT")


def _report(artifact: dict) -> dict:
    coverage = artifact["coverage"]
    return {
        "artifact_identity": artifact["artifact_identity"],
        "valuation_session": artifact["valuation_session"],
        "universe_denominator": coverage["universe_denominator"],
        "denominator_reconciles": coverage["denominator_reconciles"],
        "unexplained_denominator_drift": coverage["unexplained_denominator_drift"],
        "price_ready": coverage["price_ready"],
        "share_authority_tiers": coverage["share_authority_tiers"],
        "research_share_eligible": coverage["research_share_eligible"],
        "authoritative_share_ready": coverage["share_ready"],
        "financial_authority_tiers": coverage["financial_authority_tiers"],
        "entity_classes": coverage["entity_classes"],
        "metric_ready_counts": coverage["metric_ready_counts"],
        "metric_research_usable_counts": coverage["metric_research_usable_counts"],
        "metric_blocked_counts": coverage["metric_blocked_counts"],
        "metric_not_applicable_counts": coverage["metric_not_applicable_counts"],
        "blocked_reason_counts": coverage["blocked_reason_counts"],
        "sector_archetype_breakdown": coverage["sector_archetype_breakdown"],
        "input_coverage": coverage.get("input_coverage"),
        "first_blocker_counts": coverage.get("first_blocker_counts"),
        "value_strategy_readiness": artifact["value_strategy_readiness"],
        "authority_boundary": artifact["authority_boundary"],
        "shadow_proxy_valuation_coverage": artifact.get("shadow_proxy_valuation_coverage"),
    }


def official_event_windows(official_universe, event_context, session, *, known_by, corporate_intelligence=None):
    """Project the producer's bounded HNX-listed and UPCOM rights-index scope."""
    from datetime import date
    from stocklookup_core.evidence.current_official_event_context import replay, CONTRACT_VERSION
    from stocklookup_core.evidence.corporate_event_temporality import context_known_by
    from stocklookup_core.evidence.scheduled_venue_transfer import (
        load_transfers, normalize_exchange, transfer_for,
    )

    if not event_context or event_context.get("contract_version") != CONTRACT_VERSION:
        return {}
    replay(event_context)
    source_session = event_context.get("research_session")
    try:
        if date.fromisoformat(source_session) > date.fromisoformat(session):
            return {}
    except (ValueError, TypeError):
        return {}
    if not context_known_by(event_context, known_by):
        return {}
    scope = event_context.get("source_coverage_scopes", {}).get("hnx_rights", {})
    if scope.get("scope") != "EX_DATE_WINDOW":
        return {}
    try:
        start, end = map(date.fromisoformat, scope["requested_ex_date_window"])
    except (KeyError, ValueError, TypeError):
        return {}
    if start > end:
        return {}
    events = {}
    for key in ("all_current_universe_event_records", "excluded_noncurrent_or_official_only_event_records"):
        for event in event_context.get(key, []):
            events.setdefault(event["ticker"], []).append(event)
    identities = [event_context["artifact_identity"]]
    if corporate_intelligence and corporate_intelligence.get("session") == session:
        from stocklookup_core.research.market_wide_current_corporate_intelligence import content_identity
        if content_identity(corporate_intelligence)["artifact_sha256"] != corporate_intelligence.get("artifact_sha256"):
            raise ValueError("CORPORATE_INTELLIGENCE_IDENTITY_MISMATCH")
        identities.append(corporate_intelligence["artifact_identity"])
        for event in corporate_intelligence.get("events", []):
            events.setdefault(event["ticker"], []).append(event)
    try:
        transfers = load_transfers()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        transfers = ()
    windows = {}
    for ticker, row in (official_universe or {}).get("records", {}).items():
        if row.get("exchange_or_market") not in {"HNX", "HNX_LISTED", "UPCOM"}:
            continue
        exchange = normalize_exchange(row["exchange_or_market"])
        # An empty schedule cannot establish continued HNX-listed coverage.
        if exchange == "HNX" and not transfers:
            continue
        window = {"source_identity": identities[0], "source_identities": identities,
                  "source_session": source_session, "coverage_start": start.isoformat(),
                  "coverage_end": end.isoformat(), "events": events.get(ticker, [])}
        transfer = transfer_for(ticker, transfers)
        if transfer and transfer.from_exchange == exchange:
            # No ex-date can fall on an announced no-trading day, so the origin venue's schedule
            # still covers those days. From the first destination session it no longer does.
            suspended = session in transfer.scheduled_no_trading_sessions
            last_covered = session if suspended else transfer.last_from_exchange_session
            window.update(
                coverage_end=min(end, date.fromisoformat(last_covered)).isoformat(),
                coverage_end_reason=("VENUE_TRANSFER_SCHEDULED_NO_TRADING_SESSION" if suspended
                                     else "VENUE_TRANSFER_LAST_FROM_EXCHANGE_SESSION"),
                transfer_id=transfer.transfer_id,
            )
        windows[ticker] = window
    return windows


def materialize(output: Path = DEFAULT_OUTPUT, *, price: Path,
                fundamental: Path = DEFAULT_FUNDAMENTAL, shares: Path = DEFAULT_SHARES,
                p3e: Path = DEFAULT_P3E, official_universe: Path | None = DEFAULT_OFFICIAL_UNIVERSE,
                runtime_root: Path | None = None, report: Path = DEFAULT_REPORT,
                expected_session: str | None = None, official_event_roots: list[Path] | None = None,
                known_by=None, event_windows=None, official_event_context: Path | None = None,
                corporate_intelligence: Path | None = None,
                reviewed_events_path: Path | None = DEFAULT_REVIEWED_EXCHANGE_EVENTS_PATH,
                cash_event_roots: list[Path] | None = None) -> dict:
    if known_by is None and (event_windows or official_event_context is not None):
        raise ValueError("KNOWN_BY_REQUIRED_FOR_LAST_TRADE")
    if runtime_root is None:
        raise ValueError("RUNTIME_ROOT_REQUIRED_FOR_RETAINED_PROVIDER_SHARE_INVENTORY")
    _refuse_frozen_output(output)
    price_source, fundamental_source, share_source, p3e_source = _load(price), _load(fundamental), _load(shares), _load(p3e)
    official_source = _load(official_universe) if official_universe is not None else None
    _verify_sources(price_source, fundamental_source, share_source, p3e_source, official_source)
    session = str(price_source["resolved_completed_session"])
    if expected_session is not None and session != expected_session:
        raise ValueError("VALUATION_PRICE_SESSION_MISMATCH:" + session + "!=" + expected_session)
    if str(price_source.get("retained_snapshot_session") or session) != session:
        raise ValueError("VALUATION_PRICE_SNAPSHOT_SESSION_NOT_EXACT:" + session)
    # Retained official share-changing events (known by the session) withhold a provider count
    # observed before their ex-date. The governed roots are the ones Daily binds before any phase.
    from datetime import datetime, timezone
    roots = governed_evidence_roots(ROOT) if official_event_roots is None else official_event_roots
    if known_by is None:
        raise ValueError("VALUATION_KNOWN_BY_REQUIRED_FOR_REPLAY")
    from stocklookup_core.evidence.official_source_registry import load_registry
    vsdc_enabled = load_registry().get("feature_flags", {}).get("vsdc_hose_share_staleness_prototype") is True
    official = retained_official_share_events(
        roots, session, known_by=known_by, vsdc_hose_events_enabled=vsdc_enabled,
        include_cash_events=(cash_event_roots is None),
        retain_context_path=(official_event_context if (event_windows is None and official_event_context is not None) else None),
    )
    # A first-party exchange share observation already retained and known now is a witness only.
    exchange = retained_exchange_share_observations(roots, session, known_by=known_by)
    # Reviewed exchange ex-right notices degrade to NOT_APPLIED on malformed/duplicate config; never stop Daily.
    reviewed = retained_reviewed_exchange_ex_right_events(
        reviewed_events_path, session_date=session, known_by=known_by,
    )
    earliest_anchor = oldest_relevant_share_anchor_date(
        runtime_root, official_events=official["events"], known_by=known_by,
    )
    unadjusted_closes = retained_unadjusted_daily_closes(
        roots, session, known_by=known_by, earliest_relevant_date=earliest_anchor,
    )
    cash_events_data: dict | None = None
    if cash_event_roots is not None:
        cash_events_data = retained_official_cash_dividend_events(cash_event_roots, session, known_by=known_by)
    elif unadjusted_closes["closes"]:
        cash_events_data = {
            "events": official.get("cash_events") or {},
            "tickers_with_cash_events": official.get("tickers_with_cash_events", 0),
            "skipped_unreadable_count": 0,
            "skipped_unreadable_files": [],
        }
    resolver_params = inspect.signature(resolve_market_wide_shares).parameters
    extra_resolver_kwargs: dict = {}
    if unadjusted_closes["closes"]:
        from stocklookup_core.evidence.prospective_pit_capture_retention import calendar_evidence_at_cutoff
        cal_sessions = None
        for receipt_root in reversed(roots):
            cal = calendar_evidence_at_cutoff(
                receipt_root, cutoff=known_by.isoformat(),
                static_path=ROOT / "config/governed_trading_session_calendar_v1.json",
            )
            if cal and cal.get("status") == "SUPPORTED_SEGMENTS":
                cal_sessions = sorted({s for seg in cal.get("segments", ()) for s in seg.get("sessions", ())})
                if cal_sessions:
                    break
        universe_exchanges = {
            str(tk).upper(): str(row["exchange_or_market"])
            for tk, row in ((official_source or {}).get("records") or {}).items()
            if isinstance(row, dict) and row.get("exchange_or_market")
        } or None
        for key, value in (
            ("daily_closes", unadjusted_closes["closes"]),
            ("cash_events", (cash_events_data or {}).get("events")),
            ("calendar_sessions", cal_sessions),
            ("exchanges", universe_exchanges),
        ):
            if key in resolver_params:
                extra_resolver_kwargs[key] = value
    if reviewed.get("status") == "APPLIED" and reviewed.get("events") and "reviewed_events" in resolver_params:
        extra_resolver_kwargs["reviewed_events"] = reviewed["events"]
    safety = resolve_market_wide_shares(
        runtime_root, session, official_events=official["events"],
        exchange_observations=exchange["observations"], known_by=known_by,
        **extra_resolver_kwargs,
    )
    if safety.get("status") != "measured" or not safety.get("counts_reconcile"):
        raise ValueError("RETAINED_SHARE_INVENTORY_UNREADABLE_OR_NONRECONCILING")
    if event_windows is None and official_event_context is not None and official_event_context.exists():
        loaded_event_context = official.get("retained_context_artifact")
        if loaded_event_context is None:
            loaded_event_context = _load(official_event_context)
        event_windows = official_event_windows(official_source, loaded_event_context, session,
            known_by=known_by, corporate_intelligence=_load(corporate_intelligence)
            if corporate_intelligence is not None and corporate_intelligence.exists() else None)
    last_trade_inputs = {}
    if event_windows:
        from stocklookup_core.evidence.prospective_pit_capture_retention import calendar_evidence_at_cutoff
        resolved_price = price.resolve()
        containing_roots = [root for root in governed_evidence_roots(ROOT) if resolved_price.is_relative_to(root.resolve())]
        receipt_root = max(containing_roots, key=lambda root: len(root.parts)) if containing_roots else ROOT
        last_trade_inputs = {"event_windows": event_windows,
                             "calendar_evidence": calendar_evidence_at_cutoff(
                                 receipt_root, cutoff=known_by.isoformat(),
                                 static_path=ROOT / "config/governed_trading_session_calendar_v1.json")}
    artifact = build_current_valuation_artifact(
        price_snapshot=price_source, fundamental_artifact=fundamental_source,
        share_promotion_artifact=share_source, share_resolution=safety,
        official_universe=official_source, p3e_artifact=p3e_source,
        **last_trade_inputs,
    )
    official_tickers = official_research_universe_tickers(official_source)
    if official_tickers is not None and len(official_tickers) != artifact["coverage"]["universe_denominator"]:
        raise ValueError("OFFICIAL_UNIVERSE_DENOMINATOR_DRIFT")
    artifact = attach_shadow_proxy_valuation(
        authoritative_artifact=artifact, price_snapshot=price_source, p3e_artifact=p3e_source,
        provider_observations=_metadata(runtime_root), safety_states=safety["tickers"],
    )
    artifact["retained_provider_share_inventory"] = {
        "runtime_metadata_universe": safety["active_universe_count"],
        "usable_positive_observations": safety["usable_share_value_count"],
        "authority_counts": safety["counts"], "session": session,
        "official_share_event_ledger": {key: official[key] for key in (
            "status", "context_count", "context_sessions", "tickers_with_events", "known_by", "diagnostics")}
        | {"events_applied": safety.get("official_share_events_applied", 0),
           "source_contract": "current_official_event_context/v1",
           "effect": "PROVIDER_COUNT_WITHHELD_AS_STALE_NEVER_ADJUSTED"},
        "exchange_share_witness": {key: exchange.get(key) for key in (
            "status", "artifact_identity", "knowledge_available_at")}
        | {"witnesses": len(exchange["observations"]),
           "tolerance": "RELATIVE_GAP_AT_LEAST_0.01",
           "effect": "CONTRADICTED_PROVIDER_COUNT_WITHHELD_EXCHANGE_VALUE_NEVER_USED"},
        "reviewed_exchange_ex_right_events": {
            "status": reviewed["status"],
            "known_by_vn_date": reviewed["known_by_vn_date"],
            "rows_loaded": reviewed["rows_loaded"],
            "rows_applicable": reviewed["rows_applicable"],
            "tickers_covered": reviewed["tickers_covered"],
            **({"reason": reviewed["reason"]} if reviewed.get("reason") else {}),
            **({"contract_version": reviewed["contract_version"]} if reviewed.get("contract_version") else {}),
            "effect": "REVIEWED_NOTICE_WITHHOLDS_OR_OBSERVE_ONLY_OR_CLEARS_CASH_GAP_NEVER_INFERS_RATIO",
        },
        **({"price_band_witness": {
            "status": unadjusted_closes["status"],
            "unadjusted_proof": unadjusted_closes["unadjusted_proof"],
            "sessions_retained": len(unadjusted_closes["sessions_retained"]),
            "tickers_covered": unadjusted_closes["tickers_covered"],
            "files_read": unadjusted_closes["files_read"],
            "bytes_read": unadjusted_closes["bytes_read"],
            "window_bound": unadjusted_closes["window_bound"],
            "skipped_unreadable_count": unadjusted_closes["skipped_unreadable_count"],
            "skipped_unreadable_files": unadjusted_closes["skipped_unreadable_files"],
            "cash_dividend_tickers_retained": (cash_events_data or {}).get("tickers_with_cash_events", 0),
            "cash_skipped_unreadable_count": (cash_events_data or {}).get("skipped_unreadable_count", 0),
            "cash_skipped_unreadable_files": (cash_events_data or {}).get("skipped_unreadable_files", []),
            "effect": "UNEXPLAINED_EX_RIGHT_PRICE_GAP_WITHHOLDS_SHARE_COUNT_NEVER_INFERS_RATIO",
        }} if (unadjusted_closes["closes"] or unadjusted_closes["skipped_unreadable_count"]
               or (cash_events_data or {}).get("skipped_unreadable_count")) else {}),
    }
    artifact.update(content_identity(artifact))
    if content_identity(artifact)["artifact_sha256"] != artifact["artifact_sha256"]:
        raise ValueError("ARTIFACT_SELF_VERIFICATION_FAILED")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(_report(artifact), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--price", type=Path, required=True,
                        help="Exact-session P3F9B snapshot for the requested valuation session. No silent 2026-08-21 default.")
    parser.add_argument("--expected-session", help="Fail closed unless the price snapshot resolved session matches.")
    parser.add_argument("--fundamental", type=Path, default=DEFAULT_FUNDAMENTAL)
    parser.add_argument("--shares", type=Path, default=DEFAULT_SHARES)
    parser.add_argument("--p3e", type=Path, default=DEFAULT_P3E)
    parser.add_argument("--official-universe", type=Path, default=DEFAULT_OFFICIAL_UNIVERSE)
    parser.add_argument("--official-event-context", type=Path)
    parser.add_argument("--corporate-intelligence", type=Path)
    parser.add_argument("--known-by", help="Aware historical run cutoff; omitted only for a live run.")
    args = parser.parse_args()
    from datetime import datetime, timezone
    cutoff = datetime.fromisoformat(args.known_by.replace("Z", "+00:00")) if args.known_by else datetime.now(timezone.utc)
    artifact = materialize(
        args.output, runtime_root=args.runtime_root, price=args.price, fundamental=args.fundamental,
        shares=args.shares, p3e=args.p3e, official_universe=args.official_universe, report=args.report,
        expected_session=args.expected_session, known_by=cutoff,
        official_event_context=args.official_event_context, corporate_intelligence=args.corporate_intelligence,
    )
    print(json.dumps({
        "artifact_identity": artifact["artifact_identity"],
        "valuation_session": artifact["valuation_session"],
        "universe_denominator": artifact["coverage"]["universe_denominator"],
        "denominator_reconciles": artifact["coverage"]["denominator_reconciles"],
        "price_ready": artifact["coverage"]["price_ready"],
        "valuation_count_basis": "RAW_METRIC_STATUS_ONLY",
        "metric_research_usable_counts": artifact["coverage"]["metric_research_usable_counts"],
        "metric_ready_counts": artifact["coverage"]["metric_ready_counts"],
        "value_strategy_eligible": artifact["value_strategy_readiness"]["eligible"],
        "value_strategy_blocked": artifact["value_strategy_readiness"]["blocked"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
