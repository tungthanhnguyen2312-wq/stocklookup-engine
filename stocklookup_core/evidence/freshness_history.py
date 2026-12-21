"""Deterministic, fail-closed freshness envelopes for exported data.

This is deliberately independent of artifact mtimes: callers must supply a source
timestamp/date and an injected evaluation time.  It is the only owner of the
freshness vocabulary used by the bundle.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

STATUSES = frozenset({"current", "expiring", "stale", "missing", "historical", "unknown"})
READINESS_STATES = frozenset({"ready", "degraded", "blocked", "unknown"})


@dataclass(frozen=True)
class DomainRule:
    name: str
    cadence_days: int
    grace_days: int
    historical: bool = False
    requires_complete: bool = False
    market_days: bool = False


RULES = {
    "daily_market": DomainRule("daily_market", 1, 1, market_days=True),
    "technical": DomainRule("technical", 1, 1, market_days=True),
    "ai_report": DomainRule("ai_report", 1, 1, market_days=True),
    "macro_daily": DomainRule("macro_daily", 1, 2),
    "macro_weekly": DomainRule("macro_weekly", 7, 7),
    "macro_monthly": DomainRule("macro_monthly", 31, 14),
    "macro_quarterly": DomainRule("macro_quarterly", 92, 35),
    # A dedicated annual cadence (not folded into macro_quarterly): a 300-day-old GDP print
    # is normal for a yearly series and must not misread as stale against a 92-day rule.
    "macro_annual": DomainRule("macro_annual", 366, 185),
    # Same-session research inputs validated by daily_research_session_operations.py's
    # validate_coherence() against the current session (screening, valuation, market-flow
    # positioning, integrated decision): identical daily/market-day cadence to "technical",
    # kept as separate names so each domain's own freshness reads independently in the
    # AI handoff source-freshness matrix rather than sharing one ambiguous label.
    "screening": DomainRule("screening", 1, 1, market_days=True),
    "valuation": DomainRule("valuation", 1, 1, market_days=True),
    "market_flow": DomainRule("market_flow", 1, 1, market_days=True),
    "integrated_decision": DomainRule("integrated_decision", 1, 1, market_days=True),
    "financial_quarterly": DomainRule("financial_quarterly", 92, 45, historical=True),
    # meta_sync.py's own cadence contract: per-ticker fundamentals (pe/pb/roe/market_cap/
    # shares_outstanding/free_float/foreign_room) are documented as "changes slowly -> quarterly
    # rerun is enough". Unlike financial_quarterly this is NOT historical=True: it is a
    # live-current snapshot (point-in-time "today" market data), not reporting-period evidence,
    # so it genuinely should read as stale once a quarter+grace has passed with no resync.
    "vnstock_metadata_snapshot": DomainRule("vnstock_metadata_snapshot", 92, 35),
    "corporate_snapshot": DomainRule("corporate_snapshot", 92, 45, requires_complete=True),
    "corporate_events": DomainRule("corporate_events", 1, 7, requires_complete=True),
}


def parse_timestamp(value: Any) -> datetime | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if len(text) == 10:
            return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def latest_completed_market_day(reference: datetime) -> date:
    """Deterministic weekday calendar; injected holiday sets can override it later."""
    candidate = reference.date()
    # Before the Vietnamese close, the prior completed session is the anchor.
    if reference.hour < 15:
        candidate -= timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate -= timedelta(days=1)
    return candidate


def _strict_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except ValueError:
        return None


def session_age_in_market_days(source_session: Any, reference_session: Any) -> int | None:
    """Count deterministic Mon-Fri market days strictly after ``source_session`` up to ``reference_session``.

    Uses the same weekday calendar as ``latest_completed_market_day`` without inventing a
    holiday schedule. Returns ``0`` when equal, and ``None`` when either date is missing,
    malformed, or ``source_session`` is strictly after ``reference_session`` (future evidence
    never becomes a negative age).
    """
    src = _strict_iso_date(source_session)
    ref = _strict_iso_date(reference_session)
    if src is None or ref is None or src > ref:
        return None
    if src == ref:
        return 0
    days = (ref - src).days
    full_weeks, remainder = divmod(days, 7)
    count = full_weeks * 5
    cursor = src + timedelta(days=full_weeks * 7)
    for _ in range(remainder):
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            count += 1
    return count


def catalyst_staleness_summary(*, as_of_date: Any, reference_session: Any) -> dict[str, Any]:
    """Explicit catalyst staleness metadata: as-of date, age in sessions, and freshness state.

    Never labels stale, missing, malformed, or future catalyst evidence as ``CURRENT``.
    """
    ref = _strict_iso_date(reference_session)
    if as_of_date is None or (isinstance(as_of_date, str) and not as_of_date.strip()):
        return {
            "as_of_date": None,
            "age_in_sessions": None,
            "freshness_state": "UNAVAILABLE",
            "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
        }
    src = _strict_iso_date(as_of_date)
    if src is None or ref is None:
        return {
            "as_of_date": src.isoformat() if src is not None else None,
            "age_in_sessions": None,
            "freshness_state": "UNKNOWN",
            "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
        }
    if src > ref:
        return {
            "as_of_date": src.isoformat(),
            "age_in_sessions": None,
            "freshness_state": "FUTURE_PROHIBITED",
            "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
        }
    if src == ref:
        return {
            "as_of_date": src.isoformat(),
            "age_in_sessions": 0,
            "freshness_state": "CURRENT",
            "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
        }
    return {
        "as_of_date": src.isoformat(),
        "age_in_sessions": session_age_in_market_days(src.isoformat(), ref.isoformat()),
        "freshness_state": "STALE",
        "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
    }


def freshness_envelope(*, domain: str, as_of_date: Any, generated_at: Any,
                       source: str | None, reference_at: datetime,
                       completeness: str | None = None,
                       dependency: dict[str, Any] | None = None) -> dict[str, Any]:
    rule = RULES[domain]
    ref = parse_timestamp(reference_at)
    if ref is None:
        raise ValueError("reference_at must be an ISO timestamp")
    observed = parse_timestamp(as_of_date)
    generated = parse_timestamp(generated_at)
    envelope = {
        "generated_at": generated.isoformat() if generated else None,
        "as_of_date": observed.date().isoformat() if observed else None,
        "source": source or None,
        "freshness_status": "unknown",
        "expected_update_frequency": f"{rule.cadence_days}d",
        "stale_reason": None,
        "is_actionable": False,
    }
    if observed is None:
        envelope.update(freshness_status="missing" if as_of_date is None else "unknown",
                        stale_reason="source_timestamp_missing_or_malformed")
        return envelope
    if generated is None:
        envelope.update(stale_reason="source_generation_timestamp_missing_or_malformed")
        return envelope
    if rule.market_days:
        expected = latest_completed_market_day(ref)
        age = (expected - observed.date()).days
    else:
        age = (ref.date() - observed.date()).days
    # A negative age is future evidence, not an exceptionally fresh observation.
    # Market domains use the completed-session anchor above; other domains use
    # their calendar cadence. Preserve the supplied dates without imputing a value
    # or reclassifying unrelated inputs.
    if age < 0:
        envelope.update(stale_reason="source_date_after_reference_anchor")
        return envelope
    if rule.historical:
        # Reporting periods are evidence, not a promise of continuously current values.
        status = "historical" if age >= 0 else "unknown"
    elif age <= rule.cadence_days:
        status = "current"
    elif age <= rule.cadence_days + rule.grace_days:
        status = "expiring"
    else:
        status = "stale"
    reason = None if status == "current" else (
        "reporting_period_historical" if status == "historical" else f"source_age_{max(age, 0)}d_exceeds_{rule.grace_days}d_grace"
    )
    dependency_status = (dependency or {}).get("freshness_status")
    complete = completeness in {"complete", "available", None} and not (rule.requires_complete and completeness not in {"complete", "available"})
    actionable = status == "current" and complete and dependency_status in {None, "current"}
    if rule.requires_complete and not complete:
        reason = reason or "coverage_or_completeness_not_qualified"
    if dependency_status not in {None, "current"}:
        reason = reason or "underlying_dependency_not_current"
    envelope.update(freshness_status=status, stale_reason=reason, is_actionable=actionable)
    return envelope


def _readiness(state: str, reason: str, required_inputs: list[str]) -> dict[str, Any]:
    return {"state": state, "reason": reason, "required_inputs": required_inputs, "is_actionable": state == "ready"}


def evaluate_analysis_readiness(*, freshness: dict[str, Any] | None, corporate_intelligence: dict[str, Any] | None, reference_at: datetime, price_basis_provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Derive readiness from canonical freshness/CI gates and optional basis proof."""
    if parse_timestamp(reference_at) is None:
        raise ValueError("reference_at must be an ISO timestamp")
    source = freshness if isinstance(freshness, dict) else {}
    def envelope(name: str) -> dict[str, Any] | None:
        value = source.get(name)
        return value if isinstance(value, dict) and value.get("freshness_status") in STATUSES else None
    def required(names: list[str]) -> dict[str, Any]:
        values = [envelope(name) for name in names]
        if any(value is None for value in values): return _readiness("unknown", "required_freshness_envelope_missing_or_malformed", names)
        if all(value.get("is_actionable") is True for value in values): return _readiness("ready", "all_required_inputs_current_and_actionable", names)
        if any(value.get("freshness_status") in {"missing", "unknown"} for value in values): return _readiness("blocked", "required_input_missing_or_unknown", names)
        return _readiness("degraded", "required_input_not_actionable", names)
    market = required(["daily_prices", "technical_signals"])
    if price_basis_provenance is not None and not (
        price_basis_provenance.get("price_basis_verified") is True
        and price_basis_provenance.get("volume_basis_verified") is True
    ):
        market = _readiness(
            "blocked",
            "price_or_volume_basis_unqualified",
            ["daily_prices", "technical_signals", "price_basis", "volume_basis"],
        )
    financial = envelope("financial_statements")
    if financial is None: fundamental = _readiness("unknown", "financial_freshness_missing_or_malformed", ["financial_statements"])
    elif financial.get("is_actionable") is True: fundamental = _readiness("ready", "financial_input_current_and_actionable", ["financial_statements"])
    elif financial.get("freshness_status") == "historical": fundamental = _readiness("degraded", "historical_financial_evidence_not_current_actionable", ["financial_statements"])
    elif financial.get("freshness_status") in {"missing", "unknown"}: fundamental = _readiness("blocked", "financial_input_missing_or_unknown", ["financial_statements"])
    else: fundamental = _readiness("degraded", "financial_input_not_actionable", ["financial_statements"])
    ci = corporate_intelligence if isinstance(corporate_intelligence, dict) else None
    core_names = ["company_profile", "company_subsidiaries", "ownership_structure", "major_shareholders"]
    if ci is None:
        intelligence = _readiness("unknown", "corporate_intelligence_missing_or_malformed", core_names); events = _readiness("unknown", "corporate_events_missing_or_malformed", ["corporate_events"])
    else:
        core = [ci.get(name) for name in core_names]
        if any(not isinstance(section, dict) for section in core): intelligence = _readiness("unknown", "corporate_intelligence_section_missing_or_malformed", core_names)
        elif any(section.get("status") in {"missing", "malformed", "incomparable", "partial"} for section in core): intelligence = _readiness("blocked", "corporate_intelligence_completeness_or_comparability_gate", core_names)
        elif all(isinstance(section.get("freshness"), dict) and section["freshness"].get("is_actionable") is True for section in core): intelligence = _readiness("ready", "complete_comparable_snapshots_current_and_actionable", core_names)
        else: intelligence = _readiness("degraded", "corporate_intelligence_snapshot_not_actionable", core_names)
        event = ci.get("corporate_events")
        if not isinstance(event, dict) or not isinstance(event.get("freshness"), dict): events = _readiness("unknown", "corporate_events_missing_or_malformed", ["corporate_events"])
        elif event.get("coverage_status") == "partial_unqualified_50_row_cap": events = _readiness("degraded", "partial_unqualified_50_row_cap_not_complete_history_or_lifecycle", ["corporate_events"])
        elif event["freshness"].get("is_actionable") is True: events = _readiness("ready", "events_current_and_actionable", ["corporate_events"])
        elif event["freshness"].get("freshness_status") in {"missing", "unknown"}: events = _readiness("blocked", "corporate_events_missing_or_unknown", ["corporate_events"])
        else: events = _readiness("degraded", "corporate_events_not_actionable", ["corporate_events"])
    states = [market["state"], fundamental["state"], intelligence["state"], events["state"]]
    names = ["market_technical", "fundamental", "corporate_intelligence", "corporate_events"]
    if any(state == "unknown" for state in states): combined = _readiness("unknown", "required_readiness_unknown", names)
    elif any(state == "blocked" for state in states): combined = _readiness("blocked", "required_readiness_blocked", names)
    elif all(state == "ready" for state in states): combined = _readiness("ready", "all_analysis_domains_ready", names)
    else: combined = _readiness("degraded", "one_or_more_analysis_domains_degraded", names)
    return {"reference_at": parse_timestamp(reference_at).isoformat(), "domains": {"market_technical": market, "fundamental": fundamental, "corporate_intelligence": intelligence, "corporate_events": events, "combined_ai_analysis": combined}}
