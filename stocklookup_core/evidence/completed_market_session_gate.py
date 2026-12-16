"""Provider-aware completed-market-session gate for capability-first EOD operations.

DESIGN
    Provider/session evidence is primary. 15:30 Asia/Ho_Chi_Minh (DEFAULT_POST_CLOSE_ATTEMPT_FLOOR)
    is a POST-CLOSE ACQUISITION ATTEMPT FLOOR -- an operational trigger window, never market-session
    factual authority and never provider-confirmed completion. It is deliberately 30 minutes after
    the market-wide (HOSE/HNX/UPCoM) ~15:00 final-activity boundary, to allow a short provider
    stabilization interval; it is not derived from HOSE's earlier ATC price-finalization time,
    because Stock Lookup is full-universe first. The legacy name DEFAULT_SAFETY_FLOOR (and the
    serialized `safety_floor` field) is kept only for backward compatibility -- both mean this same
    post-close acquisition attempt floor, not session authority.

    DNSE `/market/working-dates` is retained as a forward calendar window. It can
    prove working-date identity and prior/next dates *inside the observed window*.
    It does not expose a documented "session completed" / "market closed" flag, and
    it has no historical coverage. This module never claims PROVIDER_CONFIRMED_COMPLETED.

    Two distinct phases:

    PHASE A — PRE_ACQUISITION_ATTEMPT (ATTEMPT_ELIGIBLE)
        Answers only: may the operator attempt the bounded post-close acquisition now?
        Eligible when requested_at is at/after the safety floor, the intended session
        is not future, the session has qualified working-date identity under the DNSE
        working_dates contract *or* has sufficient retained DNSE exact-session
        evidence when the forward calendar no longer covers that historical date,
        there is no contradictory session evidence, and the provider/session route
        is operationally available.
        ATTEMPT_ELIGIBLE does not mean market close, completed session, or exact-session
        data is proven. Time alone never produces Phase-B READY.

    PHASE B — POST_ACQUISITION_COMPLETION (READY)
        READY is the lower-strength semantic EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR:
        working-date identity + exact intended session + sufficient retained exact-session
        observations acquired at or after the safety floor. Only an actual retained
        response may establish this. Time alone never produces READY.

All evaluation is a pure function of injected `requested_at` plus injected or
explicitly supplied evidence. Tests must never depend on the host wall clock.
"""
from __future__ import annotations

from datetime import datetime, time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
import json
import hashlib

from stocklookup_core.evidence.field_identity import canonical_json, stable_id
from stocklookup_core.acquisition.vn_time import VN_TZ, vn_now

SCHEMA_VERSION = "completed_market_session_gate/v1"
CONTRACT_VERSION = SCHEMA_VERSION
PROVIDER = "DNSE"
PROVIDER_EVIDENCE_TYPE = "DNSE_WORKING_DATES_CALENDAR_IDENTITY"
PROVIDER_SEMANTIC_STRENGTH = "WORKING_DATE_IDENTITY_AND_NEIGHBOR_SESSIONS"
PROVIDER_SEMANTIC_STRENGTH_UNAVAILABLE = "UNAVAILABLE"
READY_SEMANTIC = "EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR"
ATTEMPT_ELIGIBLE_SEMANTIC = "PRE_ACQUISITION_ATTEMPT_ELIGIBLE"
# A retained exact-session resume bypasses the working_dates dependency entirely: qualified
# retained evidence for the exact requested/resolved session already establishes session
# identity, so an unavailable (never a contradictory) working_dates probe is not a blocker.
RETAINED_EXACT_SESSION_RESUME_REASON = "RETAINED_EXACT_SESSION_IDENTITY_CONFIRMED_WORKING_DATES_UNAVAILABLE"
OPERATING_TIMEZONE = "Asia/Ho_Chi_Minh"
# Owner operational post-close stabilization floor (2026-09-03 rebaseline, was 18:00): the earliest
# local time a bounded post-close acquisition attempt may start. 30 minutes after the market-wide
# (HOSE/HNX/UPCoM) ~15:00 final-activity boundary for provider stabilization. Not market-session
# authority, not provider-confirmed completion, and not a claim that DNSE data is complete at this
# instant -- only that an attempt may now be made. DEFAULT_SAFETY_FLOOR is a compatibility alias for
# the same value; keep both in sync and never introduce a second, competing floor constant.
DEFAULT_POST_CLOSE_ATTEMPT_FLOOR = time(15, 30)
DEFAULT_SAFETY_FLOOR = DEFAULT_POST_CLOSE_ATTEMPT_FLOOR
# Reuse the canonical post-close floor for full-universe snapshots only.
MIN_P3F9B_EXACT_SESSION_COVERAGE_RATIO = 0.20
MIN_PACKET_EXACT_SESSION_OBSERVATIONS = 1

STATUS_READY = "READY"
STATUS_ATTEMPT_ELIGIBLE = "ATTEMPT_ELIGIBLE"
STATUS_TOO_EARLY = "TOO_EARLY"
STATUS_NON_WORKING_DATE = "NON_WORKING_DATE"
STATUS_SESSION_MISMATCH = "SESSION_MISMATCH"
STATUS_PROVIDER_EVIDENCE_UNAVAILABLE = "PROVIDER_EVIDENCE_UNAVAILABLE"
STATUS_EXACT_SESSION_EVIDENCE_INSUFFICIENT = "EXACT_SESSION_EVIDENCE_INSUFFICIENT"
STATUS_AMBIGUOUS = "AMBIGUOUS"
STATUS_BLOCKED = "BLOCKED"

PHASE_A = "PRE_ACQUISITION_ATTEMPT"
PHASE_B = "POST_ACQUISITION_COMPLETION"

AUTHORITY_BOUNDARIES = {
    "authority_effect": "NONE",
    "provider_confirmed_completed": False,
    "raw_as_traded_promoted": False,
    "pit_backtest_eligible": False,
    "liquidity_sizing_authority": "BLOCKED",
    "valuation_authority": False,
    "recommendation_authority": False,
}

_WORKING_DATE_KEYS = ("workingDates", "working_dates", "workingdates")


def build_working_dates_calendar_receipt(raw_bytes: bytes, *, retrieved_at: str,
                                        documentation_sha256: str, documentation_retrieved_at: str) -> dict:
    """Retain the documented DNSE forward window, separately from market completion.

    Neither a later receipt nor this source's unspecified exchange scope repairs
    historical calendar gaps. Raw dates are preserved; no weekday/holiday rule.
    """
    import stocklookup_core.evidence.prospective_market_snapshot_contract as market
    payload = json.loads(raw_bytes)
    dates = payload.get("workingDates") if isinstance(payload, dict) else None
    if not isinstance(dates, list) or not dates or dates != sorted(set(dates)):
        raise ValueError("EXPLICIT_SORTED_WORKING_DATES_REQUIRED")
    from datetime import date
    for day in dates:
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError("EXACT_ISO_SESSION_REQUIRED")
    known = market._utc(retrieved_at, "retrieved_at")
    doc_known = market._utc(documentation_retrieved_at, "documentation_retrieved_at")
    if not isinstance(documentation_sha256, str) or len(documentation_sha256) != 64 or any(c not in "0123456789abcdef" for c in documentation_sha256):
        raise ValueError("DOCUMENTATION_HASH_REQUIRED")
    if dates[0] < known.astimezone(VN_TZ).date().isoformat():
        raise ValueError("FORWARD_CALENDAR_CANNOT_ESTABLISH_HISTORY")
    normalized = normalize_working_dates_evidence(payload, retrieved_at=retrieved_at)
    body = {"contract_version": "dnse_working_dates_calendar_receipt/v1",
            "source": {"provider": "DNSE", "route": "/market/working-dates",
                       "field": "workingDates", "scope": "DNSE_SECURITIES_MARKET_EXCHANGES_UNSPECIFIED"},
            "retrieved_at": retrieved_at, "knowledge_available_at": max(known, doc_known).isoformat(),
            "payload_sha256": hashlib.sha256(raw_bytes).hexdigest(), "payload_bytes": len(raw_bytes),
            "documentation_sha256": documentation_sha256, "documentation_retrieved_at": documentation_retrieved_at,
            "sessions": dates, "window_start": normalized["window_start"], "window_end": normalized["window_end"],
            "non_trading_semantics": "NOT_RETURNED_AS_WORKING_DATE_WITHIN_OBSERVED_FORWARD_WINDOW; HOLIDAY_REASON_UNSPECIFIED",
            "allowed_uses": ["DNSE_FORWARD_WORKING_DATE_IDENTITY"],
            "limitations": ["NO_HISTORICAL_COVERAGE", "NO_EXCHANGE_SPECIFIC_CALENDAR_PROOF", "NO_SESSION_COMPLETION_PROOF",
                            "NO_PRICE_RAW_VOLUME_OR_ACTIVE_MEMBERSHIP_AUTHORITY"]}
    body.update(market.content_identity(body, kind="dnse_working_dates_calendar_receipt"))
    return body


def _legacy_pit_calendar_at_cutoff(base_sessions, receipts, *, session: str, knowledge_cutoff: str):
    """Use one known, exact source window; never stitch across an uncovered interval."""
    import stocklookup_core.evidence.prospective_market_snapshot_contract as market
    cutoff = market._utc(knowledge_cutoff, "knowledge_cutoff")
    available = []
    for receipt in receipts:
        expected = market.content_identity(receipt, kind="dnse_working_dates_calendar_receipt")
        dates = receipt.get("sessions", [])
        if (receipt.get("contract_version") != "dnse_working_dates_calendar_receipt/v1" or
            receipt.get("artifact_identity") != expected["artifact_identity"] or
            receipt.get("artifact_sha256") != expected["artifact_sha256"] or
            receipt.get("source") != {"provider":"DNSE", "route":"/market/working-dates", "field":"workingDates",
                                      "scope":"DNSE_SECURITIES_MARKET_EXCHANGES_UNSPECIFIED"} or
            not dates or dates != sorted(set(dates)) or
            receipt.get("window_start") != dates[0] or receipt.get("window_end") != dates[-1] or
            receipt.get("allowed_uses") != ["DNSE_FORWARD_WORKING_DATE_IDENTITY"] or
            market._utc(receipt.get("knowledge_available_at"), "calendar_known_at") !=
                max(market._utc(receipt.get("retrieved_at"), "retrieved_at"),
                    market._utc(receipt.get("documentation_retrieved_at"), "documentation_retrieved_at"))):
            raise ValueError("CALENDAR_RECEIPT_INTEGRITY_INVALID")
        if (receipt["window_start"] <= session <= receipt["window_end"] and
            market._utc(receipt["knowledge_available_at"], "calendar_known_at") <= cutoff):
            available.append(receipt)
    if not available:
        return list(base_sessions)
    latest = max(market._utc(r["knowledge_available_at"], "calendar_known_at") for r in available)
    candidates = [r for r in available if market._utc(r["knowledge_available_at"], "calendar_known_at") == latest]
    if len({r["artifact_identity"] for r in candidates}) != 1:
        raise ValueError("CALENDAR_RECEIPTS_CONFLICT_AT_KNOWLEDGE_TIME")
    # The whole chosen forward window is independent of the older governed ledger.
    # Returning it alone also prevents an SMA50 window from jumping the September gap.
    return list(candidates[0]["sessions"])


def pit_calendar_at_cutoff(base_sessions, receipts, *, session: str, knowledge_cutoff: str,
                           mode="COHORT_COMPATIBLE"):
    """Future union coverage; explicit legacy chooser for pre-release cohorts."""
    from stocklookup_core.evidence.prospective_pit_capture import CAPTURE_START_NOT_BEFORE
    if mode not in {"COHORT_COMPATIBLE", "LEGACY_RETAINED_SESSION_MODE", "GOVERNED_CAPTURE_CHAIN"}:
        raise ValueError("CALENDAR_RESOLUTION_MODE_INVALID")
    if mode == "LEGACY_RETAINED_SESSION_MODE" or (mode == "COHORT_COMPATIBLE" and session < CAPTURE_START_NOT_BEFORE):
        return _legacy_pit_calendar_at_cutoff(base_sessions, receipts, session=session, knowledge_cutoff=knowledge_cutoff)
    from stocklookup_core.evidence.governed_session_chain import CalendarCoverage
    coverage = CalendarCoverage(receipts, cutoff=knowledge_cutoff, base_sessions=base_sessions)
    component = coverage.component(session)
    if not component or not coverage.supported(session):
        return []
    # This list cannot cross an unsupported source interval. A disagreement
    # truncates the window instead of inventing continuity through an omission.
    barriers = sorted(d for d in coverage.conflicted_sessions if d <= session)
    start = barriers[-1] if barriers else ""
    return [d for d in component["sessions"] if d > start]


class CompletedSessionGateError(ValueError):
    """Fail-closed refusal from the completed-session gate."""


def parse_requested_at(value: datetime | str, *, timezone_name: str = OPERATING_TIMEZONE) -> datetime:
    """Parse an injected ISO-8601 instant and normalize to the operating timezone."""
    if timezone_name != OPERATING_TIMEZONE:
        raise CompletedSessionGateError("UNSUPPORTED_OPERATING_TIMEZONE:" + timezone_name)
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        if not text:
            raise CompletedSessionGateError("REQUESTED_AT_MISSING")
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise CompletedSessionGateError("REQUESTED_AT_UNPARSEABLE") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=VN_TZ)
    return parsed.astimezone(VN_TZ)


def parse_session_date(value: str) -> str:
    text = str(value).strip()
    try:
        return datetime.fromisoformat(text).date().isoformat()
    except ValueError as exc:
        raise CompletedSessionGateError("INVALID_SESSION_FORMAT:" + text) from exc


def _iso_date(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if len(text) < 10:
        return None
    try:
        return datetime.fromisoformat(text[:10]).date().isoformat()
    except ValueError:
        return None


def extract_working_dates(payload: Any) -> list[str]:
    """Extract ISO working dates from a retained DNSE working_dates body.

    Opaque extra fields are ignored. No session-completed semantic is inferred.
    """
    if payload is None:
        return []
    body: Any = payload
    if isinstance(payload, Mapping):
        for wrapper in ("body", "raw_payload", "payload", "data"):
            inner = payload.get(wrapper)
            if isinstance(inner, Mapping) and any(key in inner for key in _WORKING_DATE_KEYS):
                body = inner
                break
            if isinstance(inner, list):
                body = inner
                break
        if isinstance(body, Mapping):
            for key in _WORKING_DATE_KEYS:
                if key in body:
                    body = body[key]
                    break
    dates: list[str] = []
    if isinstance(body, list):
        for item in body:
            if isinstance(item, Mapping):
                candidate = _iso_date(item.get("date") or item.get("workingDate") or item.get("working_date"))
            else:
                candidate = _iso_date(item)
            if candidate:
                dates.append(candidate)
    elif isinstance(body, Mapping):
        candidate = _iso_date(body.get("date"))
        if candidate:
            dates.append(candidate)
    return sorted(set(dates))


def normalize_working_dates_evidence(
    evidence: Mapping[str, Any] | None,
    *,
    retrieved_at: str | None = None,
) -> dict[str, Any]:
    """Normalize injected or probed working_dates evidence without promoting session completion."""
    if not isinstance(evidence, Mapping) or not evidence:
        return {
            "status": "UNAVAILABLE",
            "provider": PROVIDER,
            "provider_evidence_type": PROVIDER_EVIDENCE_TYPE,
            "provider_semantic_strength": PROVIDER_SEMANTIC_STRENGTH_UNAVAILABLE,
            "working_dates": [],
            "window_start": None,
            "window_end": None,
            "provider_evidence_identity": None,
            "retrieved_at": retrieved_at,
            "limitations": [
                "WORKING_DATES_EVIDENCE_ABSENT",
                "FORWARD_CALENDAR_WINDOW_NO_HISTORICAL_COVERAGE",
                "NO_SESSION_COMPLETED_FLAG",
            ],
        }
    dates = extract_working_dates(evidence)
    identity_payload = {"provider": PROVIDER, "dataset": "working_dates", "working_dates": dates}
    digest = stable_id(identity_payload) if dates else None
    return {
        "status": "OBSERVED" if dates else "EMPTY",
        "provider": PROVIDER,
        "provider_evidence_type": PROVIDER_EVIDENCE_TYPE,
        "provider_semantic_strength": PROVIDER_SEMANTIC_STRENGTH if dates else PROVIDER_SEMANTIC_STRENGTH_UNAVAILABLE,
        "working_dates": dates,
        "window_start": dates[0] if dates else None,
        "window_end": dates[-1] if dates else None,
        "provider_evidence_identity": f"dnse_working_dates:{digest}" if digest else None,
        "provider_evidence_hash": digest,
        "retrieved_at": retrieved_at or evidence.get("retrieved_at") or evidence.get("retrievedAt"),
        "limitations": [
            "FORWARD_CALENDAR_WINDOW_NO_HISTORICAL_COVERAGE",
            "NO_SESSION_COMPLETED_FLAG",
            "PRIOR_NEXT_ONLY_WITHIN_OBSERVED_WINDOW",
        ],
    }


def neighbor_sessions(working_dates: Sequence[str], session: str) -> dict[str, Any]:
    dates = list(working_dates)
    if session not in dates:
        return {
            "prior_working_date": None,
            "next_working_date": None,
            "in_observed_window": bool(dates) and dates[0] <= session <= dates[-1],
            "outside_observed_window": bool(dates) and (session < dates[0] or session > dates[-1]),
        }
    index = dates.index(session)
    return {
        "prior_working_date": dates[index - 1] if index > 0 else None,
        "next_working_date": dates[index + 1] if index + 1 < len(dates) else None,
        "in_observed_window": True,
        "outside_observed_window": False,
        "prior_unknown_outside_window": index == 0,
        "next_unknown_outside_window": index + 1 == len(dates),
    }


def _coverage_ratio(observed: int | None, attempted: int | None) -> float:
    if not attempted:
        return 0.0
    return float(observed or 0) / float(attempted)


def normalize_exact_session_evidence(evidence: Mapping[str, Any] | None) -> dict[str, Any]:
    """Project retained EOD packet or P3F9B/canonical envelope into one comparison record."""
    if not isinstance(evidence, Mapping) or not evidence:
        return {
            "status": "ABSENT",
            "source_contract": None,
            "resolved_completed_session": None,
            "retained_snapshot_session": None,
            "requested_at": None,
            "exact_session_observed_count": 0,
            "attempted_candidate_count": 0,
            "identity": None,
            "hash": None,
        }
    if "observations" in evidence or evidence.get("contract_version") == "capability_first_eod_collector/v1":
        session = evidence.get("session_date")
        observations = evidence.get("observations") if isinstance(evidence.get("observations"), list) else []
        acquired = []
        for row in observations:
            if not isinstance(row, Mapping):
                continue
            row_session = row.get("provider_session_date") or row.get("session")
            if row.get("status") == "ACQUIRED" and row_session == session:
                acquired.append(row)
        identity = evidence.get("packet_identity")
        digest = evidence.get("packet_sha256")
        return {
            "status": "OBSERVED" if acquired else "INSUFFICIENT",
            "source_contract": "capability_first_eod_collector/v1",
            "resolved_completed_session": session,
            "retained_snapshot_session": session,
            "requested_at": evidence.get("created_at") or evidence.get("requested_at"),
            "exact_session_observed_count": len(acquired),
            "attempted_candidate_count": len(observations),
            "identity": identity,
            "hash": digest,
        }
    resolved_block = evidence.get("resolved_session") if isinstance(evidence.get("resolved_session"), Mapping) else {}
    coverage = evidence.get("exact_session_coverage") if isinstance(evidence.get("exact_session_coverage"), Mapping) else {}
    dispositions = evidence.get("exact_session_dispositions") if isinstance(evidence.get("exact_session_dispositions"), Mapping) else {}
    acquisition = evidence.get("acquisition_cohort") if isinstance(evidence.get("acquisition_cohort"), Mapping) else {}
    resolved = (
        evidence.get("resolved_completed_session")
        or resolved_block.get("resolved_completed_session")
        or evidence.get("session_date")
        or evidence.get("session")
    )
    retained = (
        evidence.get("retained_snapshot_session")
        or resolved_block.get("retained_snapshot_session")
        or resolved
    )
    requested_at = (
        evidence.get("requested_at")
        or resolved_block.get("execution_timestamp")
        or evidence.get("execution_timestamp")
        or evidence.get("observed_at")
    )
    observed = evidence.get("exact_session_observed_count")
    if observed is None:
        observed = coverage.get("exact_session_observed_count")
    attempted = evidence.get("attempted_candidate_count")
    if attempted is None:
        attempted = coverage.get("attempted_candidate_count")
    identity = evidence.get("snapshot_identity") or evidence.get("artifact_identity") or evidence.get("packet_identity")
    digest = evidence.get("snapshot_sha256") or evidence.get("artifact_sha256") or evidence.get("packet_sha256")
    contract = evidence.get("contract_version") or (
        "p3f9b_market_wide_exact_session_scaleout/v1"
        if resolved_block or coverage
        else "p3f9_exact_session_mva_snapshot/v2"
    )
    return {
        "status": "OBSERVED" if int(observed or 0) > 0 else "INSUFFICIENT",
        "source_contract": contract,
        "resolved_completed_session": resolved,
        "retained_snapshot_session": retained,
        "requested_at": requested_at,
        "exact_session_observed_count": int(observed or 0),
        "attempted_candidate_count": int(attempted or 0),
        "identity": identity,
        "hash": digest,
        "materialization_scope": evidence.get("materialization_scope") or acquisition.get("materialization_scope"),
        "unattempted_without_explicit_disposition": evidence.get("unattempted_without_explicit_disposition")
        if "unattempted_without_explicit_disposition" in evidence
        else dispositions.get("unattempted_without_explicit_disposition"),
    }


def _acquired_after_safety_floor(
    requested_at_raw: Any,
    session: str,
    *,
    safety_floor: time,
) -> tuple[bool, str | None]:
    if not requested_at_raw:
        return False, "EXACT_SESSION_ACQUISITION_TIMESTAMP_MISSING"
    try:
        acquired = parse_requested_at(str(requested_at_raw))
    except CompletedSessionGateError:
        return False, "EXACT_SESSION_ACQUISITION_TIMESTAMP_UNPARSEABLE"
    if acquired.date().isoformat() != session:
        # A later-day replay of a completed session is acceptable as retained evidence.
        if acquired.date().isoformat() > session:
            return True, None
        return False, "EXACT_SESSION_ACQUIRED_BEFORE_SESSION_DATE"
    if acquired.timetz().replace(tzinfo=None) < safety_floor:
        return False, "EXACT_SESSION_ACQUIRED_BEFORE_SAFETY_FLOOR"
    return True, None


def _exact_session_sufficient(normalized: Mapping[str, Any], session: str, *, safety_floor: time) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if normalized.get("status") == "ABSENT":
        return False, ["EXACT_SESSION_EVIDENCE_ABSENT"]
    resolved = normalized.get("resolved_completed_session")
    retained = normalized.get("retained_snapshot_session")
    if resolved != session or retained != session:
        return False, ["EXACT_SESSION_IDENTITY_MISMATCH"]
    observed = int(normalized.get("exact_session_observed_count") or 0)
    attempted = int(normalized.get("attempted_candidate_count") or 0)
    contract = str(normalized.get("source_contract") or "")
    if contract == "capability_first_eod_collector/v1":
        if observed < MIN_PACKET_EXACT_SESSION_OBSERVATIONS:
            reasons.append("PACKET_EXACT_SESSION_OBSERVATIONS_INSUFFICIENT")
    else:
        if observed <= 0 or _coverage_ratio(observed, attempted) < MIN_P3F9B_EXACT_SESSION_COVERAGE_RATIO:
            reasons.append("P3F9B_EXACT_SESSION_COVERAGE_INSUFFICIENT")
    after_floor, floor_reason = _acquired_after_safety_floor(
        normalized.get("requested_at"), session, safety_floor=safety_floor,
    )
    if not after_floor:
        reasons.append(floor_reason or "EXACT_SESSION_NOT_AFTER_SAFETY_FLOOR")
    return not reasons, reasons


def _retained_exact_session_resume(
    *, session: str, exact: Mapping[str, Any], safety_floor: time,
) -> tuple[bool, list[str]]:
    """Whether qualified retained exact-session evidence alone already establishes
    ``session`` well enough that an unavailable DNSE working_dates calendar is not a
    blocker -- e.g. a same-day resume after a working_dates probe timeout when the
    exact-session snapshot for that exact date was already retained and qualified.

    Never synthesizes working_dates evidence and never claims PROVIDER_CONFIRMED_COMPLETED;
    it only judges the *already-retained* exact-session evidence's own sufficiency and
    identity match against ``session``. Future/weekend/before-floor timing checks are the
    caller's responsibility -- this is purely an evidence-sufficiency judgment.
    """
    if exact.get("resolved_completed_session") not in {None, session} and exact.get("status") != "ABSENT":
        return False, ["EXACT_SESSION_IDENTITY_MISMATCH"]
    sufficient, exact_reasons = _exact_session_sufficient(exact, session, safety_floor=safety_floor)
    if not sufficient:
        return False, exact_reasons
    return True, [RETAINED_EXACT_SESSION_RESUME_REASON]


def retained_exact_session_resume_eligible(
    *,
    requested_at: datetime | str,
    session: str,
    timezone_name: str = OPERATING_TIMEZONE,
    safety_floor: time = DEFAULT_SAFETY_FLOOR,
    exact_session_evidence: Mapping[str, Any] | None,
) -> tuple[bool, list[str]]:
    """Orchestration-facing check: may a caller skip a working_dates network probe entirely
    because retained exact-session evidence already qualifies ``session``?

    This mirrors the same identity/sufficiency judgment the gates apply internally when their
    injected working_dates evidence turns out to be unavailable, but is exposed so an orchestrator
    can decide *before* issuing the network call, not merely explain away its failure afterward.
    """
    instant = parse_requested_at(requested_at, timezone_name=timezone_name)
    local_date = instant.date().isoformat()
    session = parse_session_date(session)
    if session > local_date:
        return False, ["FUTURE_SESSION"]
    if session == local_date and instant.timetz().replace(tzinfo=None) < safety_floor:
        return False, ["BEFORE_SAFETY_FLOOR"]
    if _weekend(session):
        return False, ["WEEKEND_SESSION"]
    exact = normalize_exact_session_evidence(exact_session_evidence)
    return _retained_exact_session_resume(session=session, exact=exact, safety_floor=safety_floor)


def _weekend(session: str) -> bool:
    return datetime.fromisoformat(session).weekday() >= 5


def _evidence_acquired_at(payload: Mapping[str, Any]) -> str:
    resolved = payload.get("resolved_session") if isinstance(payload.get("resolved_session"), Mapping) else {}
    value = (
        payload.get("requested_at")
        or resolved.get("execution_timestamp")
        or payload.get("execution_timestamp")
        or payload.get("created_at")
        or payload.get("observed_at")
        or ""
    )
    return str(value)


def load_exact_session_evidence_from_root(root: Path, session: str) -> dict[str, Any] | None:
    """Load a small retained envelope for ``session``.

    When several scaleout envelopes exist for the same session, keep the latest
    acquisition timestamp so a pre-floor artifact cannot hide a later post-floor one.
    A canonical Level-2 MVA exact-session snapshot (daily_session_level2_package.
    session_artifact_paths' "exact_session_snapshot" -- the current in-process
    acquisition's own output) is read only for its top-level identity/coverage
    fields; its full-universe per-ticker ``records`` map is discarded immediately
    and never retained or exposed by this eligibility pre-check.
    """
    nodash = session.replace("-", "")
    packet_candidates = [
        root / "operations-review" / f"capability-first-eod-{session}" / "session_packet.json",
        root / "operations-review" / f"capability-first-real-eod-{session}" / "session_packet.json",
        root / "operations-review" / f"daily-market-evidence-{session}" / "session_packet.json",
        root / "data" / "retained-eod" / session / "session_packet.json",
    ]
    for path in packet_candidates:
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload = dict(payload)
                payload["_evidence_path"] = str(path.as_posix())
                return payload
    scaleout_name = f"p3f9b-market-wide-exact-session-scaleout-{nodash}"
    scaleout_file = "p3f9b_market_wide_exact_session_scaleout_artifact.json"
    mva_snapshot_file = "p3f9b_mva_exact_session_snapshot.json"
    canonical_session = root / "operations-review" / "canonical-post-close-v1" / session
    attempt_dirs = (
        sorted(canonical_session.glob("post-close-attempt-*"), reverse=True)
        if canonical_session.is_dir() else []
    )
    scaleout_candidates = [
        attempt / "operations-review" / scaleout_name / scaleout_file for attempt in attempt_dirs
    ]
    scaleout_candidates.append(root / "operations-review" / scaleout_name / scaleout_file)
    mva_candidates = [
        attempt / "operations-review" / scaleout_name / mva_snapshot_file for attempt in attempt_dirs
    ]
    mva_candidates.append(root / "operations-review" / scaleout_name / mva_snapshot_file)
    found: list[dict[str, Any]] = []
    for path in scaleout_candidates:
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload = dict(payload)
                payload["_evidence_path"] = str(path.as_posix())
                found.append(payload)
    for path in mva_candidates:
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload = {key: value for key, value in payload.items() if key != "records"}
                payload["_evidence_path"] = str(path.as_posix())
                found.append(payload)
    if not found:
        return None
    found.sort(key=_evidence_acquired_at)
    return found[-1]


def resolve_latest_qualified_completed_session(root: Path, before_session: str) -> dict[str, Any] | None:
    """Return the latest governed completed session strictly before ``before_session``.

    This is the non-trading-day owner-flow resolver.  It consumes the existing
    governed completed-session ledger, whose exact-session upstream evidence is
    already the completion contract, and attaches the retained exact envelope
    when it is separately available.  It never derives a session from a
    weekday or calendar-day subtraction.
    """
    registry_path = Path(root) / "config" / "daily_research_session_input_registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    completed = registry.get("completed_sessions") if isinstance(registry, Mapping) else None
    if not isinstance(completed, Mapping):
        return None
    for candidate in sorted((str(key) for key in completed), reverse=True):
        try:
            candidate = parse_session_date(candidate)
        except CompletedSessionGateError:
            continue
        if candidate >= before_session:
            continue
        record = completed.get(candidate)
        if not isinstance(record, Mapping):
            continue
        completion = record.get("completion_evidence") if isinstance(record.get("completion_evidence"), Mapping) else {}
        if record.get("status") != "COMPLETED_RETAINED_EVIDENCE" or record.get("trading_day_valid") is not True:
            continue
        if completion.get("basis") != "EXACT_SESSION_UPSTREAM_ARTIFACT_REGISTRY":
            continue
        evidence = load_exact_session_evidence_from_root(Path(root), candidate)
        return {
            "session": candidate,
            "exact_session_evidence": evidence,
            "selection_basis": "GOVERNED_COMPLETED_SESSION_LEDGER",
        }
    return None


def _gate_record(
    *,
    requested_at: datetime,
    timezone_name: str,
    safety_floor: time,
    safety_floor_pass: bool,
    requested_session: str | None,
    resolved_session: str | None,
    working: Mapping[str, Any],
    exact: Mapping[str, Any],
    resolution_method: str,
    completion_gate_status: str,
    reason_codes: Sequence[str],
) -> dict[str, Any]:
    neighbors = neighbor_sessions(working.get("working_dates") or [], resolved_session) if resolved_session else {}
    payload = {
        "schema_version": SCHEMA_VERSION,
        "contract_version": CONTRACT_VERSION,
        "requested_at": requested_at.isoformat(),
        "timezone": timezone_name,
        "safety_floor": safety_floor.isoformat(timespec="minutes"),
        "safety_floor_pass": safety_floor_pass,
        "requested_session": requested_session,
        "resolved_session": resolved_session,
        "provider": PROVIDER,
        "provider_evidence_type": PROVIDER_EVIDENCE_TYPE,
        "provider_evidence_identity": working.get("provider_evidence_identity"),
        "provider_evidence_hash": working.get("provider_evidence_hash"),
        "provider_semantic_strength": working.get("provider_semantic_strength"),
        "working_dates_window": {
            "start": working.get("window_start"),
            "end": working.get("window_end"),
            "status": working.get("status"),
        },
        "neighbor_sessions": neighbors,
        "exact_session_evidence": {
            "status": exact.get("status"),
            "source_contract": exact.get("source_contract"),
            "resolved_completed_session": exact.get("resolved_completed_session"),
            "retained_snapshot_session": exact.get("retained_snapshot_session"),
            "requested_at": exact.get("requested_at"),
            "exact_session_observed_count": exact.get("exact_session_observed_count"),
            "attempted_candidate_count": exact.get("attempted_candidate_count"),
            "identity": exact.get("identity"),
            "hash": exact.get("hash"),
        },
        "resolution_method": resolution_method,
        "completion_gate_status": completion_gate_status,
        "reason_codes": list(reason_codes),
        "ready_semantic": READY_SEMANTIC if completion_gate_status == STATUS_READY else None,
        "authority_statement": {
            "provider_confirmed_completed": False,
            "safety_floor_is_not_session_authority": True,
            "working_dates_proves": [
                "working_date_identity_within_observed_window",
                "prior_next_working_date_within_observed_window",
            ],
            "working_dates_does_not_prove": [
                "market_session_completed",
                "market_closed",
                "historical_working_dates_outside_observed_window",
            ],
            "ready_means": READY_SEMANTIC,
            "limitations": list(working.get("limitations") or []),
            "authority_effect": "NONE",
        },
        "authority_boundaries": dict(AUTHORITY_BOUNDARIES),
    }
    digest = stable_id({k: v for k, v in payload.items()})
    payload["gate_content_identity"] = digest
    payload["gate_identity"] = f"completed_market_session_gate:{digest}"
    return payload


def evaluate_completed_market_session_gate(
    *,
    requested_at: datetime | str | None = None,
    requested_session: str | None = None,
    timezone_name: str = OPERATING_TIMEZONE,
    safety_floor: time = DEFAULT_SAFETY_FLOOR,
    working_dates_evidence: Mapping[str, Any] | None = None,
    exact_session_evidence: Mapping[str, Any] | None = None,
    working_dates_fetcher: Callable[[], Mapping[str, Any]] | None = None,
    allow_provider_probe: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Phase B: evaluate post-acquisition exact-session completion evidence.

    READY means EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR. Time alone never
    returns READY. Pre-acquisition attempt eligibility is
    ``evaluate_attempt_eligibility`` (Phase A).

    `requested_at` / `now` are the only clocks. Host wall clock is used solely when
    both are omitted (operator CLI). Tests must inject `requested_at`.
    """
    instant = parse_requested_at(requested_at if requested_at is not None else now or vn_now(), timezone_name=timezone_name)
    local_date = instant.date().isoformat()
    safety_floor_pass = instant.timetz().replace(tzinfo=None) >= safety_floor
    explicit_session = parse_session_date(requested_session) if requested_session else None

    working_payload = working_dates_evidence
    if working_payload is None and allow_provider_probe and working_dates_fetcher is not None:
        working_payload = working_dates_fetcher()
    working = normalize_working_dates_evidence(working_payload, retrieved_at=instant.isoformat())
    dates = list(working.get("working_dates") or [])
    exact = normalize_exact_session_evidence(exact_session_evidence)

    def emit(status: str, reasons: Sequence[str], resolved: str | None, method: str) -> dict[str, Any]:
        return _gate_record(
            requested_at=instant,
            timezone_name=timezone_name,
            safety_floor=safety_floor,
            safety_floor_pass=safety_floor_pass,
            requested_session=explicit_session,
            resolved_session=resolved,
            working=working,
            exact=exact,
            resolution_method=method,
            completion_gate_status=status,
            reason_codes=reasons,
        )

    # Explicit future session always fails, independent of working_dates.
    if explicit_session and explicit_session > local_date:
        return emit(STATUS_BLOCKED, ["FUTURE_SESSION"], explicit_session, "EXPLICIT_SESSION")

    # Same-day before the safety floor fails before any collection.
    if explicit_session == local_date and not safety_floor_pass:
        return emit(STATUS_TOO_EARLY, ["BEFORE_SAFETY_FLOOR"], explicit_session, "EXPLICIT_SESSION")

    if working.get("status") not in {"OBSERVED"}:
        resume_reasons: list[str] = []
        if explicit_session is not None:
            if _weekend(explicit_session):
                return emit(STATUS_NON_WORKING_DATE, ["WEEKEND_SESSION"], explicit_session, "EXPLICIT_SESSION")
            eligible, resume_reasons = _retained_exact_session_resume(
                session=explicit_session, exact=exact, safety_floor=safety_floor,
            )
            if eligible:
                return emit(
                    STATUS_READY,
                    ["EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR", *resume_reasons],
                    explicit_session,
                    "EXPLICIT_SESSION",
                )
            if "EXACT_SESSION_IDENTITY_MISMATCH" in resume_reasons:
                return emit(STATUS_SESSION_MISMATCH, resume_reasons, explicit_session, "EXPLICIT_SESSION")
        if not safety_floor_pass and (explicit_session is None or explicit_session == local_date):
            return emit(
                STATUS_TOO_EARLY,
                ["BEFORE_SAFETY_FLOOR", "WORKING_DATES_UNAVAILABLE"],
                explicit_session,
                "EXPLICIT_SESSION" if explicit_session else "OMITTED_SESSION",
            )
        return emit(
            STATUS_PROVIDER_EVIDENCE_UNAVAILABLE,
            ["WORKING_DATES_UNAVAILABLE", *resume_reasons] if explicit_session else ["WORKING_DATES_UNAVAILABLE"],
            explicit_session,
            "EXPLICIT_SESSION" if explicit_session else "OMITTED_SESSION",
        )

    window_start, window_end = working.get("window_start"), working.get("window_end")

    def in_window(session: str) -> bool:
        return bool(window_start and window_end and window_start <= session <= window_end)

    if explicit_session:
        resolved = explicit_session
        method = "EXPLICIT_SESSION"
        if _weekend(resolved):
            return emit(STATUS_NON_WORKING_DATE, ["WEEKEND_SESSION"], resolved, method)
        if resolved not in dates:
            if in_window(resolved) or resolved >= local_date:
                # Inside the observed forward window, or today's civil date not present
                # in a window that starts at/after today: not a working date.
                return emit(STATUS_NON_WORKING_DATE, ["NOT_IN_WORKING_DATES"], resolved, method)
            # Historical date before the forward window: working_dates cannot prove
            # working/non-working identity. Exact-session retained evidence may.
            sufficient, exact_reasons = _exact_session_sufficient(exact, resolved, safety_floor=safety_floor)
            if not sufficient:
                return emit(
                    STATUS_PROVIDER_EVIDENCE_UNAVAILABLE,
                    ["WORKING_DATES_WINDOW_DOES_NOT_COVER_SESSION", *exact_reasons],
                    resolved,
                    method,
                )
    else:
        method = "LATEST_DEFENSIBLE_COMPLETED_WORKING_SESSION"
        candidates: list[str] = []
        for item in dates:
            if item > local_date:
                continue
            if item == local_date and not safety_floor_pass:
                continue
            candidates.append(item)
        exact_session = exact.get("resolved_completed_session")
        if isinstance(exact_session, str) and exact_session <= local_date:
            if not (exact_session == local_date and not safety_floor_pass):
                candidates.append(exact_session)
        defensible: list[str] = []
        for item in sorted(set(candidates)):
            ok, _reasons = _exact_session_sufficient(exact, item, safety_floor=safety_floor)
            if ok:
                defensible.append(item)
        if not defensible:
            if not safety_floor_pass:
                return emit(STATUS_TOO_EARLY, ["BEFORE_SAFETY_FLOOR", "NO_DEFENSIBLE_COMPLETED_SESSION"], None, method)
            if exact.get("status") == "ABSENT":
                return emit(STATUS_EXACT_SESSION_EVIDENCE_INSUFFICIENT, ["EXACT_SESSION_EVIDENCE_ABSENT"], max(candidates) if candidates else None, method)
            if exact.get("resolved_completed_session") not in {None, *candidates}:
                return emit(STATUS_SESSION_MISMATCH, ["EXACT_SESSION_IDENTITY_MISMATCH"], max(candidates) if candidates else None, method)
            return emit(
                STATUS_EXACT_SESSION_EVIDENCE_INSUFFICIENT,
                ["NO_DEFENSIBLE_COMPLETED_SESSION_WITH_EXACT_EVIDENCE"],
                max(candidates) if candidates else None,
                method,
            )
        resolved = max(defensible)

    if explicit_session and exact.get("resolved_completed_session") not in {None, resolved} and exact.get("status") != "ABSENT":
        return emit(STATUS_SESSION_MISMATCH, ["PROVIDER_OR_EXACT_SESSION_MISMATCH"], resolved, method)

    sufficient, exact_reasons = _exact_session_sufficient(exact, resolved, safety_floor=safety_floor)
    if not sufficient:
        if exact.get("resolved_completed_session") not in {None, resolved} and exact.get("status") != "ABSENT":
            return emit(STATUS_SESSION_MISMATCH, exact_reasons, resolved, method)
        return emit(STATUS_EXACT_SESSION_EVIDENCE_INSUFFICIENT, exact_reasons, resolved, method)

    if resolved in dates:
        # Working-date identity agrees with exact-session identity.
        pass
    elif exact.get("resolved_completed_session") == resolved:
        # Historical session proven by retained exact-session evidence only.
        pass
    else:
        return emit(STATUS_AMBIGUOUS, ["WORKING_DATE_AND_EXACT_SESSION_UNALIGNED"], resolved, method)

    return emit(STATUS_READY, ["EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR", "WORKING_DATE_IDENTITY_CONFIRMED_OR_RETAINED"], resolved, method)


def _attempt_record(
    *,
    requested_at: datetime,
    timezone_name: str,
    safety_floor: time,
    safety_floor_pass: bool,
    requested_session: str | None,
    resolved_session: str | None,
    working: Mapping[str, Any],
    exact: Mapping[str, Any],
    resolution_method: str,
    attempt_gate_status: str,
    reason_codes: Sequence[str],
) -> dict[str, Any]:
    neighbors = neighbor_sessions(working.get("working_dates") or [], resolved_session) if resolved_session else {}
    payload = {
        "schema_version": SCHEMA_VERSION,
        "contract_version": CONTRACT_VERSION,
        "phase": PHASE_A,
        "requested_at": requested_at.isoformat(),
        "timezone": timezone_name,
        "safety_floor": safety_floor.isoformat(timespec="minutes"),
        "safety_floor_pass": safety_floor_pass,
        "requested_session": requested_session,
        "resolved_session": resolved_session,
        "provider": PROVIDER,
        "provider_evidence_type": PROVIDER_EVIDENCE_TYPE,
        "provider_evidence_identity": working.get("provider_evidence_identity"),
        "provider_evidence_hash": working.get("provider_evidence_hash"),
        "provider_semantic_strength": working.get("provider_semantic_strength"),
        "working_dates_window": {
            "start": working.get("window_start"),
            "end": working.get("window_end"),
            "status": working.get("status"),
        },
        "working_dates": list(working.get("working_dates") or []),
        "neighbor_sessions": neighbors,
        "exact_session_evidence": {
            "status": exact.get("status"),
            "source_contract": exact.get("source_contract"),
            "resolved_completed_session": exact.get("resolved_completed_session"),
            "retained_snapshot_session": exact.get("retained_snapshot_session"),
            "requested_at": exact.get("requested_at"),
            "exact_session_observed_count": exact.get("exact_session_observed_count"),
            "attempted_candidate_count": exact.get("attempted_candidate_count"),
            "identity": exact.get("identity"),
            "hash": exact.get("hash"),
        },
        "resolution_method": resolution_method,
        "attempt_gate_status": attempt_gate_status,
        "completion_gate_status": None,
        "reason_codes": list(reason_codes),
        "attempt_semantic": ATTEMPT_ELIGIBLE_SEMANTIC if attempt_gate_status == STATUS_ATTEMPT_ELIGIBLE else None,
        "ready_semantic": None,
        "authority_statement": {
            "provider_confirmed_completed": False,
            "safety_floor_is_not_session_authority": True,
            "attempt_eligible_does_not_mean": [
                "market_session_completed",
                "market_closed",
                "exact_session_data_proven",
            ],
            "working_dates_proves": [
                "working_date_identity_within_observed_window",
                "prior_next_working_date_within_observed_window",
            ],
            "working_dates_does_not_prove": [
                "market_session_completed",
                "market_closed",
                "historical_working_dates_outside_observed_window",
            ],
            "ready_means": READY_SEMANTIC,
            "time_alone_never_produces_phase_b_ready": True,
            "limitations": list(working.get("limitations") or []),
            "authority_effect": "NONE",
        },
        "authority_boundaries": dict(AUTHORITY_BOUNDARIES),
    }
    digest = stable_id({k: v for k, v in payload.items()})
    payload["gate_content_identity"] = digest
    payload["gate_identity"] = f"completed_market_session_attempt_gate:{digest}"
    return payload


def evaluate_attempt_eligibility(
    *,
    requested_at: datetime | str | None = None,
    requested_session: str | None = None,
    timezone_name: str = OPERATING_TIMEZONE,
    safety_floor: time = DEFAULT_SAFETY_FLOOR,
    working_dates_evidence: Mapping[str, Any] | None = None,
    exact_session_evidence: Mapping[str, Any] | None = None,
    working_dates_fetcher: Callable[[], Mapping[str, Any]] | None = None,
    allow_provider_probe: bool = False,
    allow_historical_target_session_acquisition: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Phase A: may the operator attempt bounded post-close acquisition now?

    Does not establish market close, completed session, or exact-session data.
    Time alone never yields Phase-B READY.
    """
    instant = parse_requested_at(requested_at if requested_at is not None else now or vn_now(), timezone_name=timezone_name)
    local_date = instant.date().isoformat()
    safety_floor_pass = instant.timetz().replace(tzinfo=None) >= safety_floor
    explicit_session = parse_session_date(requested_session) if requested_session else None

    working_payload = working_dates_evidence
    if working_payload is None and allow_provider_probe and working_dates_fetcher is not None:
        working_payload = working_dates_fetcher()
    working = normalize_working_dates_evidence(working_payload, retrieved_at=instant.isoformat())
    dates = list(working.get("working_dates") or [])
    exact = normalize_exact_session_evidence(exact_session_evidence)

    def emit(status: str, reasons: Sequence[str], resolved: str | None, method: str) -> dict[str, Any]:
        return _attempt_record(
            requested_at=instant,
            timezone_name=timezone_name,
            safety_floor=safety_floor,
            safety_floor_pass=safety_floor_pass,
            requested_session=explicit_session,
            resolved_session=resolved,
            working=working,
            exact=exact,
            resolution_method=method,
            attempt_gate_status=status,
            reason_codes=reasons,
        )

    if explicit_session and explicit_session > local_date:
        return emit(STATUS_BLOCKED, ["FUTURE_SESSION"], explicit_session, "EXPLICIT_SESSION")

    if explicit_session == local_date and not safety_floor_pass:
        return emit(STATUS_TOO_EARLY, ["BEFORE_SAFETY_FLOOR"], explicit_session, "EXPLICIT_SESSION")

    if working.get("status") not in {"OBSERVED"}:
        resume_reasons: list[str] = []
        if explicit_session is not None:
            if _weekend(explicit_session):
                return emit(STATUS_NON_WORKING_DATE, ["WEEKEND_SESSION"], explicit_session, "EXPLICIT_SESSION")
            eligible, resume_reasons = _retained_exact_session_resume(
                session=explicit_session, exact=exact, safety_floor=safety_floor,
            )
            if eligible:
                return emit(
                    STATUS_ATTEMPT_ELIGIBLE,
                    ["ATTEMPT_ELIGIBLE_AFTER_SAFETY_FLOOR", *resume_reasons],
                    explicit_session,
                    "EXPLICIT_SESSION",
                )
            if "EXACT_SESSION_IDENTITY_MISMATCH" in resume_reasons:
                return emit(STATUS_SESSION_MISMATCH, resume_reasons, explicit_session, "EXPLICIT_SESSION")
        if not safety_floor_pass and (explicit_session is None or explicit_session == local_date):
            return emit(
                STATUS_TOO_EARLY,
                ["BEFORE_SAFETY_FLOOR", "WORKING_DATES_UNAVAILABLE"],
                explicit_session,
                "EXPLICIT_SESSION" if explicit_session else "OMITTED_SESSION",
            )
        return emit(
            STATUS_PROVIDER_EVIDENCE_UNAVAILABLE,
            ["WORKING_DATES_UNAVAILABLE", *resume_reasons] if explicit_session else ["WORKING_DATES_UNAVAILABLE"],
            explicit_session,
            "EXPLICIT_SESSION" if explicit_session else "OMITTED_SESSION",
        )

    window_start, window_end = working.get("window_start"), working.get("window_end")

    def in_window(session: str) -> bool:
        return bool(window_start and window_end and window_start <= session <= window_end)

    if explicit_session:
        resolved = explicit_session
        method = "EXPLICIT_SESSION"
        if _weekend(resolved):
            return emit(STATUS_NON_WORKING_DATE, ["WEEKEND_SESSION"], resolved, method)
        if resolved not in dates:
            if in_window(resolved) or resolved >= local_date:
                return emit(STATUS_NON_WORKING_DATE, ["NOT_IN_WORKING_DATES"], resolved, method)
            # A current forward calendar has no authority over a historical date
            # that it no longer covers.  A retained, post-floor DNSE exact-session
            # artifact for that exact date is already qualified trading-session
            # evidence; it is not a civil-time or weekday inference.
            sufficient, exact_reasons = _exact_session_sufficient(exact, resolved, safety_floor=safety_floor)
            if sufficient:
                return emit(
                    STATUS_ATTEMPT_ELIGIBLE,
                    [
                        "ATTEMPT_ELIGIBLE_AFTER_SAFETY_FLOOR",
                        "RETAINED_HISTORICAL_EXACT_SESSION_IDENTITY_CONFIRMED",
                    ],
                    resolved,
                    method,
                )
            if allow_historical_target_session_acquisition:
                return emit(
                    STATUS_ATTEMPT_ELIGIBLE,
                    [
                        "ATTEMPT_ELIGIBLE_HISTORICAL_TARGET_SESSION_ACQUISITION",
                        "HISTORICAL_WORKING_DATE_IDENTITY_PENDING_EXACT_DNSE_RESPONSE",
                    ],
                    resolved,
                    method,
                )
            return emit(
                STATUS_PROVIDER_EVIDENCE_UNAVAILABLE,
                ["WORKING_DATES_WINDOW_DOES_NOT_COVER_SESSION", *exact_reasons],
                resolved,
                method,
            )
    else:
        method = "LATEST_WORKING_DATE_NOT_FUTURE"
        candidates = [
            item for item in dates
            if item < local_date or (item == local_date and safety_floor_pass)
        ]
        if not candidates:
            if local_date not in dates:
                return emit(
                    STATUS_PROVIDER_EVIDENCE_UNAVAILABLE,
                    ["NON_TRADING_DAY_NO_QUALIFIED_COMPLETED_SESSION"],
                    None,
                    method,
                )
            if not safety_floor_pass:
                return emit(STATUS_TOO_EARLY, ["BEFORE_SAFETY_FLOOR", "NO_DEFENSIBLE_INTENDED_SESSION"], None, method)
            return emit(STATUS_BLOCKED, ["NO_DEFENSIBLE_INTENDED_SESSION"], None, method)
        resolved = max(candidates)
        if resolved not in dates:
            return emit(STATUS_NON_WORKING_DATE, ["NOT_IN_WORKING_DATES"], resolved, method)

    if exact.get("status") not in {None, "ABSENT"} and exact.get("resolved_completed_session") not in {None, resolved}:
        return emit(STATUS_SESSION_MISMATCH, ["PROVIDER_OR_EXACT_SESSION_MISMATCH"], resolved, method)

    return emit(
        STATUS_ATTEMPT_ELIGIBLE,
        ["ATTEMPT_ELIGIBLE_AFTER_SAFETY_FLOOR", "WORKING_DATE_IDENTITY_CONFIRMED"],
        resolved,
        method,
    )


def load_json_mapping(path: Path | str | None) -> dict[str, Any] | None:
    if path is None:
        return None
    resolved = Path(path)
    if not resolved.is_file():
        raise CompletedSessionGateError("EVIDENCE_FILE_MISSING:" + str(resolved))
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise CompletedSessionGateError("EVIDENCE_FILE_NOT_OBJECT:" + str(resolved))
    return payload


def canonical_dump(value: Mapping[str, Any]) -> str:
    return canonical_json(value)
