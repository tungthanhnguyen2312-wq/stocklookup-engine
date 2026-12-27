"""Private dossier card for official HOSE average matched traded value.

Display only on the LOCAL private ticker dossier. Reads completed offline HOSE
acquisitions under ``private-official-liquidity-v1/official-exchange-liquidity-acquisition-v1-<T>``
(``T <= dashboard_session`` and at most 10 calendar days older), verifies every raw
response file against its ledger SHA-256, and reuses the existing official parser and
exact-window rule. A shorter display window starts at the first HOSE session
for transfers and never populates ADTV20.

Never touches network, PUBLIC output, AI handoff, Git-published data, screens, scores,
or recommendations. Fails closed per ticker and never breaks the dashboard build.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
from html import escape
import json
from pathlib import Path
import re
from typing import Any, Mapping

from stocklookup_core.evidence import official_exchange_trading_statistics as official
from stocklookup_core.evidence import scheduled_venue_transfer as venue_transfer
from stocklookup_core.evidence.governed_trading_session_calendar import (
    CALENDAR_SOURCE_KIND,
    GovernedTradingSessionCalendar,
)
from stocklookup_core.evidence.prospective_pit_capture_retention import calendar_evidence_at_cutoff
from stocklookup_core.valuation import liquidity_authority_contract as contract

WINDOW_SESSIONS = 20
MAX_AGE_CALENDAR_DAYS = 10
MAX_CARRIED_SESSIONS = 5
# Collected a day late for this card only, so it stays out of ``operations-review`` where a rerun Daily could bind it.
PRIVATE_DIR = "private-official-liquidity-v1"
MAX_RAW_FILE_BYTES = 2 * 1024 * 1024
ACQUISITION_DIR_RE = re.compile(r"^official-exchange-liquidity-acquisition-v1-(\d{8})$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")

STATUS_AVAILABLE = "AVAILABLE"
STATUS_MOVED_PARTIAL = "MOVED_PARTIAL_WINDOW"

ERRORS = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    OverflowError,
    RecursionError,
    InvalidOperation,
)

_VN_NUM_TRANS = str.maketrans(",.", ".,")
_BILLION = Decimal("1000000000")
_ROW_KEYS = ("session", "components", "row_integrity", "symbol_binding")


def _parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _day_vi(iso_date: str) -> str:
    year, month, day = str(iso_date).split("-")
    return f"{day}/{month}/{year}"


def _amount_vi(value_vnd: Decimal) -> str:
    if value_vnd < _BILLION:
        return f"{(value_vnd / 1_000_000):,.0f} triệu".translate(_VN_NUM_TRANS)
    return f"{(value_vnd / _BILLION):,.1f} tỷ".translate(_VN_NUM_TRANS)


def _eligible_acquisitions(ops_dir: Path, dashboard_date: date) -> list[tuple[str, Path]]:
    """Return completed acquisition dirs with ``T <= dashboard_date`` and age <= 10 calendar days."""
    found: list[tuple[date, Path]] = []
    if not ops_dir.is_dir():
        return []
    for entry in ops_dir.iterdir():
        match = ACQUISITION_DIR_RE.fullmatch(entry.name)
        if not match or not entry.is_dir():
            continue
        stamp = match.group(1)
        try:
            acq_date = date(int(stamp[0:4]), int(stamp[4:6]), int(stamp[6:8]))
        except ValueError:
            continue
        age_days = (dashboard_date - acq_date).days
        if age_days < 0 or age_days > MAX_AGE_CALENDAR_DAYS:
            continue
        # Completed probe ledger only; a partial ledger (request_ledger.partial.jsonl) is never used.
        if not (entry / "probe" / "request_ledger.jsonl").is_file():
            continue
        found.append((acq_date, entry))
    found.sort(key=lambda item: (item[0], item[1].name), reverse=True)
    return [(acq_date.isoformat(), path) for acq_date, path in found]


def _load_governed_calendars(
    retained_root: Path,
    session: str,
    *,
    repo_root: Path | None = None,
) -> tuple[list[GovernedTradingSessionCalendar], frozenset[str]]:
    """Build per-segment governed calendars from PIT receipts + static base without gap bridging."""
    root = retained_root.parent if retained_root.name == "operations-review" else retained_root
    base_repo = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    static_path = base_repo / "config" / "governed_trading_session_calendar_v1.json"
    evidence = calendar_evidence_at_cutoff(
        root,
        cutoff=f"{session}T23:59:59+07:00",
        static_path=static_path,
    )
    disputed = frozenset(
        str(d)
        for conflict in (evidence.get("overlap_disagreements") or ())
        for d in (conflict.get("sessions") or ())
    )
    calendars: list[GovernedTradingSessionCalendar] = []
    for segment in evidence.get("segments") or ():
        sessions = list(segment.get("sessions") or ())
        if not sessions:
            continue
        calendars.append(
            GovernedTradingSessionCalendar.from_mapping({
                "contract_version": "governed_trading_session_calendar/v1",
                "source": {
                    "kind": CALENDAR_SOURCE_KIND,
                    "scope": f"PIT-retained exchange working-date receipts, segment {segment['start']}..{segment['end']}",
                    "evidence_identity": evidence["artifact_identity"],
                    "segment_source_identities": list(segment.get("source_identities") or ()),
                    "governance": "One continuous retained segment; no gap bridging, weekday arithmetic or inferred holidays.",
                },
                "sessions": sessions,
            })
        )
    return calendars, disputed


def _calendar_for_session(
    calendars: list[GovernedTradingSessionCalendar],
    target_session: str,
) -> GovernedTradingSessionCalendar | None:
    for cal in calendars:
        if cal.is_valid_target(target_session):
            return cal
    return None


def _read_acquisition_hose_slots(
    acq_dir: Path,
    acq_session: str,
    *,
    skip_tickers: frozenset[str] = frozenset(),
) -> tuple[dict[str, dict[str, Any]], set[str]]:
    """Read and hash-verify completed HOSE responses from one acquisition directory."""
    ledger_path = acq_dir / "probe" / "request_ledger.jsonl"
    raw_dir = acq_dir / "probe" / "raw"
    lines = ledger_path.read_text(encoding="utf-8").splitlines()
    slots: dict[str, dict[str, Any]] = {}
    seen_hose: set[str] = set()
    for line_no, raw_line in enumerate(lines):
        if not raw_line.strip():
            continue
        entry = json.loads(raw_line)
        if not isinstance(entry, Mapping):
            raise ValueError(f"LEDGER_ENTRY_NOT_OBJECT:{line_no}")
        request = entry.get("request")
        if not isinstance(request, Mapping):
            raise ValueError(f"LEDGER_REQUEST_MISSING:{line_no}")
        if (
            request.get("exchange") != official.HOSE
            or request.get("source") != official.SOURCE_HOSE_TRADING_RESULT
        ):
            # Never mix HNX/UPCoM observations into HOSE history.
            continue
        ticker = str(request.get("symbol") or "").strip().upper()
        if not ticker or ticker in skip_tickers:
            continue
        seen_hose.add(ticker)
        slot = slots.setdefault(
            ticker,
            {"rows": {}, "parse_failures": [], "exhausted": False, "oldest": None, "newest": None},
        )
        if entry.get("outcome") != "OK":
            slot["parse_failures"].append(str(entry.get("outcome") or "OUTCOME_NOT_OK"))
            continue
        sha256 = entry.get("sha256")
        if not isinstance(sha256, str) or not SHA256_HEX_RE.fullmatch(sha256.lower()):
            slot["parse_failures"].append("RAW_HASH_INVALID")
            continue
        sha_norm = sha256.lower()
        raw_path = raw_dir / f"{sha_norm}.bin"
        try:
            if not raw_path.is_file() or raw_path.stat().st_size > MAX_RAW_FILE_BYTES:
                slot["parse_failures"].append("RAW_FILE_MISSING_OR_OVERSIZE")
                continue
            body = raw_path.read_bytes()
        except OSError:
            slot["parse_failures"].append("RAW_FILE_UNREADABLE")
            continue
        if hashlib.sha256(body).hexdigest() != sha_norm:
            slot["parse_failures"].append("RAW_HASH_MISMATCH")
            continue
        declared_bytes = entry.get("bytes")
        if isinstance(declared_bytes, int) and not isinstance(declared_bytes, bool) and declared_bytes != len(body):
            slot["parse_failures"].append("RAW_BYTE_LENGTH_MISMATCH")
            continue
        parsed = official.parse_response(request, body)
        if parsed.get("parse_status") != official.PARSED:
            slot["parse_failures"].append(str(parsed.get("parse_status") or "PARSE_FAILED"))
            continue
        parsed_rows = parsed.get("rows") or []
        for row in parsed_rows:
            row_session = row["session"]
            if row_session > acq_session:
                continue  # collected after a later session was published: ignore the row, keep the cut-off
            existing = slot["rows"].get(row_session)
            if existing is not None and existing["components"] != row["components"]:
                slot["parse_failures"].append(f"OFFICIAL_ROW_REVISION_CONFLICT:{row_session}")
                continue
            slot["rows"][row_session] = {key: row[key] for key in _ROW_KEYS}
        rows_requested = request.get("rows_requested")
        expected_rows = int(rows_requested) if isinstance(rows_requested, int) and rows_requested > 0 else official.HOSE_PAGE_ROWS
        if len(parsed_rows) < expected_rows:
            slot["exhausted"] = True
    for slot in slots.values():
        if slot["rows"]:
            slot["oldest"] = min(slot["rows"])
            slot["newest"] = max(slot["rows"])
    return slots, seen_hose


def _evaluate_ticker_slot(
    ticker: str,
    slot: Mapping[str, Any],
    *,
    acq_session: str,
    allow_previous_cutoff: bool,
    calendars: list[GovernedTradingSessionCalendar],
    disputed_dates: frozenset[str],
    transfers: tuple[venue_transfer.VenueTransfer, ...] | None,
) -> dict[str, Any] | None:
    if slot["parse_failures"]:
        return None
    transfer = venue_transfer.transfer_for(ticker, transfers)
    is_hose_transfer = transfer is not None and transfer.to_exchange == official.HOSE
    rows = slot["rows"]
    if is_hose_transfer:
        rows = {d: r for d, r in rows.items() if d >= transfer.first_to_exchange_session}
    if not rows:
        return None

    acq_cal = _calendar_for_session(calendars, acq_session)
    if acq_cal is None:
        return None
    acq_ordinal = acq_cal.sessions.index(acq_session)
    # A resting code keeps its own cut-off, which the card prints; missed runs may leave it a few sessions behind.
    oldest_allowed = max(0, acq_ordinal - MAX_CARRIED_SESSIONS) if allow_previous_cutoff else acq_ordinal
    allowed_cutoffs = set(acq_cal.sessions[oldest_allowed:acq_ordinal + 1])

    cutoff_session = max(rows)
    if cutoff_session not in allowed_cutoffs:
        return None
    oldest_session = min(rows)

    size = WINDOW_SESSIONS
    if is_hose_transfer:
        governed_since_move = [
            d for d in acq_cal.sessions if transfer.first_to_exchange_session <= d <= cutoff_session
        ]
        if any(transfer.first_to_exchange_session <= d <= cutoff_session for d in disputed_dates):
            return None
        if not governed_since_move or governed_since_move[0] != transfer.first_to_exchange_session:
            return None
        size = min(WINDOW_SESSIONS, len(governed_since_move))

    feature = contract.official_trailing_feature(
        ticker=ticker,
        exchange=official.HOSE,
        feature_id=f"ADTV{size}_MATCHED_ALL_VND",
        component=contract.MATCHED_ALL,
        metric="value",
        size=size,
        target_session=cutoff_session,
        calendar=acq_cal,
        rows_by_session=rows,
        series_exhausted=bool(slot["exhausted"]),
        oldest_retained_session=oldest_session,
    )
    if feature.get("status") != contract.EXACT_WINDOW or feature.get("value") is None:
        return None
    window_sessions = feature.get("window_sessions") or []
    if len(window_sessions) != size:
        return None
    if any(window_sessions[0] <= d <= window_sessions[-1] for d in disputed_dates):
        return None
    if is_hose_transfer and window_sessions[0] < transfer.first_to_exchange_session:
        return None

    value_vnd = Decimal(str(feature["value"]))
    if not value_vnd.is_finite() or value_vnd < 0:
        return None
    text = (
        f"Giá trị khớp lệnh bình quân {size} phiên đến {_day_vi(cutoff_session)}: "
        f"{_amount_vi(value_vnd)} đồng/phiên (nguồn: HOSE)."
    )
    if size < WINDOW_SESSIONS:
        return {
            "ticker": ticker,
            "status": STATUS_MOVED_PARTIAL,
            "exchange": official.HOSE,
            "cutoff_session": cutoff_session,
            "sessions_count": size,
            "required_sessions": WINDOW_SESSIONS,
            "adtv20_vnd": None,
            "adtv20_billion_vnd": None,
            "average_vnd": feature["value"],
            "moved_from": transfer.from_exchange,
            "moved_on": transfer.first_to_exchange_session,
            "source": "HOSE",
            "text": text,
        }
    return {
        "ticker": ticker,
        "status": STATUS_AVAILABLE,
        "exchange": official.HOSE,
        "cutoff_session": cutoff_session,
        "sessions_count": int(feature["qualified_sessions"]),
        "required_sessions": WINDOW_SESSIONS,
        "adtv20_vnd": feature["value"],
        "adtv20_billion_vnd": format((value_vnd / _BILLION).quantize(Decimal("0.1")), "f"),
        "source": "HOSE",
        "text": text,
    }


def collect(
    session: Any,
    *,
    retained_root: Path | str | None,
    repo_root: Path | str | None = None,
    calendar: GovernedTradingSessionCalendar | None = None,
    transfers: tuple[venue_transfer.VenueTransfer, ...] | None = None,
    acquisitions_dir: Path | str | None = None,
    observed_transfers: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Collect per-ticker HOSE official ADTV20 card records offline; fail closed on any error."""
    dashboard_date = _parse_iso_date(session)
    if dashboard_date is None:
        return {}
    if acquisitions_dir is not None:
        ops_dir = Path(acquisitions_dir)
    elif retained_root is not None:
        base = Path(retained_root)
        ops_dir = (base.parent if base.name == "operations-review" else base) / PRIVATE_DIR
    else:
        return {}

    try:
        eligible = _eligible_acquisitions(ops_dir, dashboard_date)
    except ERRORS:
        return {}
    if not eligible:
        return {}

    if calendar is not None:
        calendars, disputed_dates = [calendar], frozenset()
    elif retained_root is not None:
        try:
            calendars, disputed_dates = _load_governed_calendars(
                Path(retained_root),
                session,
                repo_root=Path(repo_root) if repo_root is not None else None,
            )
        except ERRORS:
            return {}
    else:
        return {}
    if not calendars:
        return {}

    try:
        active_transfers = venue_transfer.active_transfers() if transfers is None else transfers
    except ERRORS:
        return {}

    cards: dict[str, dict[str, Any]] = {}
    seen_tickers: set[str] = set()
    loaded_acquisitions = 0
    # Read newest completed acquisition plus at most the immediately previous acquisition
    # for resting-shard rows not carried into the newest ledger.
    for acq_session, acq_dir in eligible:
        if loaded_acquisitions >= 2:
            break
        try:
            slots, acq_seen = _read_acquisition_hose_slots(
                acq_dir,
                acq_session,
                skip_tickers=frozenset(seen_tickers),
            )
        except ERRORS:
            continue
        allow_previous = loaded_acquisitions == 0
        loaded_acquisitions += 1
        seen_tickers.update(acq_seen)
        for ticker, slot in slots.items():
            if observed_transfers is not None:
                transfer = venue_transfer.transfer_for(ticker, active_transfers)
                if transfer and transfer.to_exchange == official.HOSE and any(
                    day >= transfer.first_to_exchange_session for day in slot["rows"]
                ):
                    observed_transfers.add(ticker)
            try:
                item = _evaluate_ticker_slot(
                    ticker,
                    slot,
                    acq_session=acq_session,
                    allow_previous_cutoff=allow_previous,
                    calendars=calendars,
                    disputed_dates=disputed_dates,
                    transfers=active_transfers,
                )
            except ERRORS:
                continue
            if item is not None:
                cards[ticker] = item
    return {ticker: cards[ticker] for ticker in sorted(cards)}


def pending_block(transfer: venue_transfer.VenueTransfer, session: str) -> str:
    if transfer.to_exchange != official.HOSE or transfer.state(session) == venue_transfer.PRE_TRANSFER:
        return ""
    return render_block({"text": (
        "Chưa có giá trị khớp lệnh bình quân của HOSE cho mã này. "
        f"HOSE bắt đầu tính từ phiên đầu tiên ngày {_day_vi(transfer.first_to_exchange_session)}."
    )})


def render_block(item: Mapping[str, Any] | None) -> str:
    """Render one private dossier card; returns empty string when there is no evidence."""
    if not isinstance(item, Mapping):
        return ""
    text = item.get("text")
    if not isinstance(text, str) or not text.strip():
        return ""
    return (
        '<section data-official-adtv-card style="overflow-wrap:anywhere;min-width:0;'
        'margin:0 0 16px;padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">'
        '<h3 style="font-size:1.05rem;margin:0 0 8px">Thanh khoản chính thức (HOSE)</h3>'
        f'<p style="margin:0">{escape(text)}</p></section>'
    )
