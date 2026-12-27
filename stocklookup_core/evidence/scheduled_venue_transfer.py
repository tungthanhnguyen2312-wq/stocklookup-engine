"""Effective-dated scheduled venue transfers at security/session level.

2026-12: under Circular 139/2025/TT-BTC every share listed on HNX moves to HOSE. The last HNX
session is 2026-12-23; in-scope shares do not trade on 2026-12-24 and 2026-12-25 while HOSE,
UPCoM and the other HNX-organized markets keep trading; the first HOSE session is 2026-12-28.

This module answers two narrow questions for a (ticker, session) pair and nothing else:

* ``scheduled_no_trading`` -- is this security's absence on this market session an announced,
  security-level suspension (not an acquisition failure)?
* ``effective_exchange`` -- which venue does the official schedule put this security on for
  this session, given the exchange its retained evidence names?

Boundary: market sessions are never closed globally, T+N horizons are never shifted, no price,
volume or return is filled, historical observations and exchange evidence are never rewritten,
and no corporate-action adjustment is implied. A missing bar on any other session -- or for a
security outside the cohort -- stays a genuine missing observation.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

CONTRACT_VERSION = "scheduled_venue_transfer/v1"
SCHEDULED_VENUE_TRANSFER_NO_TRADING = "SCHEDULED_VENUE_TRANSFER_NO_TRADING"
# Display-only label code: on/after the first destination session the security is shown on its
# scheduled venue, but the session's own destination master does not list it yet.
PENDING_DESTINATION_CONFIRMATION = "SCHEDULED_VENUE_TRANSFER_PENDING_DESTINATION_CONFIRMATION"

NOT_IN_SCOPE = "NOT_IN_SCOPE"
PRE_TRANSFER = "PRE_TRANSFER"
SCHEDULED_NO_TRADING = "SCHEDULED_NO_TRADING"
TRANSFER_GAP_NON_SESSION = "TRANSFER_GAP_NON_SESSION"
POST_TRANSFER_EXPECTED = "POST_TRANSFER_EXPECTED"

# Exchange spellings used across retained evidence; display codes are kept by each consumer.
_EXCHANGE_ALIASES = {"HOSE": "HOSE", "HSX": "HOSE", "HCM": "HOSE", "HNX": "HNX", "HNX_LISTED": "HNX",
                     "UPCOM": "UPCOM", "UPX": "UPCOM"}

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config" / "scheduled_venue_transfers"


class ScheduledVenueTransferError(ValueError):
    """A malformed or tampered transfer definition; never silently ignored."""


@dataclass(frozen=True)
class VenueTransfer:
    transfer_id: str
    from_exchange: str
    to_exchange: str
    scope_listing_codes: frozenset[str]
    last_from_exchange_session: str
    scheduled_no_trading_sessions: frozenset[str]
    first_to_exchange_session: str
    tickers: frozenset[str]
    membership_status: str

    def in_cohort(self, ticker: object) -> bool:
        return str(ticker or "").strip().upper() in self.tickers

    def state(self, session: str) -> str:
        if session <= self.last_from_exchange_session:
            return PRE_TRANSFER
        if session in self.scheduled_no_trading_sessions:
            return SCHEDULED_NO_TRADING
        if session >= self.first_to_exchange_session:
            return POST_TRANSFER_EXPECTED
        return TRANSFER_GAP_NON_SESSION


def normalize_exchange(value: object) -> str | None:
    return _EXCHANGE_ALIASES.get(str(value or "").strip().upper())


def _parse(document: Mapping[str, Any], label: str) -> VenueTransfer:
    if document.get("contract_version") != CONTRACT_VERSION:
        raise ScheduledVenueTransferError(f"{label}:CONTRACT_MISMATCH")
    membership = document.get("membership") or {}
    tickers = membership.get("tickers")
    if not isinstance(tickers, list) or tickers != sorted(set(tickers)) or not all(isinstance(t, str) and t == t.strip().upper() and t for t in tickers):
        raise ScheduledVenueTransferError(f"{label}:TICKERS_INVALID")
    digest = hashlib.sha256(json.dumps(tickers, separators=(",", ":")).encode("utf-8")).hexdigest()
    if membership.get("tickers_sha256") != digest or membership.get("ticker_count") != len(tickers):
        raise ScheduledVenueTransferError(f"{label}:TICKERS_DIGEST_MISMATCH")
    last_from = document.get("last_from_exchange_session")
    first_to = document.get("first_to_exchange_session")
    no_trading = document.get("scheduled_no_trading_sessions")
    if not (isinstance(last_from, str) and isinstance(first_to, str) and isinstance(no_trading, list) and no_trading
            and all(isinstance(d, str) and last_from < d < first_to for d in no_trading)):
        raise ScheduledVenueTransferError(f"{label}:SCHEDULE_INVALID")
    from_exchange, to_exchange = normalize_exchange(document.get("from_exchange")), normalize_exchange(document.get("to_exchange"))
    scope = frozenset(str(code).upper() for code in document.get("scope_listing_codes") or [])
    if not from_exchange or not to_exchange or from_exchange == to_exchange or not scope or {normalize_exchange(c) for c in scope} != {from_exchange}:
        raise ScheduledVenueTransferError(f"{label}:VENUES_INVALID")
    return VenueTransfer(
        transfer_id=str(document["transfer_id"]), from_exchange=from_exchange, to_exchange=to_exchange,
        scope_listing_codes=scope, last_from_exchange_session=last_from,
        scheduled_no_trading_sessions=frozenset(no_trading), first_to_exchange_session=first_to,
        tickers=frozenset(tickers), membership_status=str(membership.get("status") or "UNKNOWN"),
    )


def load_transfers(config_dir: Path = CONFIG_DIR) -> tuple[VenueTransfer, ...]:
    transfers = []
    for path in sorted(Path(config_dir).glob("*.json")):
        transfers.append(_parse(json.loads(path.read_text(encoding="utf-8")), path.name))
    seen: set[str] = set()
    for transfer in transfers:
        if seen & transfer.tickers:
            # One security may be in at most one active transfer; overlap would be ambiguous.
            raise ScheduledVenueTransferError("TRANSFER_COHORTS_OVERLAP")
        seen |= transfer.tickers
    return tuple(transfers)


@lru_cache(maxsize=1)
def active_transfers() -> tuple[VenueTransfer, ...]:
    return load_transfers()


def transfer_for(ticker: object, transfers: tuple[VenueTransfer, ...] | None = None) -> VenueTransfer | None:
    for transfer in active_transfers() if transfers is None else transfers:
        if transfer.in_cohort(ticker):
            return transfer
    return None


def scheduled_no_trading(ticker: object, session: str, transfers: tuple[VenueTransfer, ...] | None = None) -> str | None:
    """``SCHEDULED_VENUE_TRANSFER_NO_TRADING`` for an announced security-level suspension day."""
    transfer = transfer_for(ticker, transfers)
    if transfer and transfer.state(session) == SCHEDULED_NO_TRADING:
        return SCHEDULED_VENUE_TRANSFER_NO_TRADING
    return None


def _format_day_month(session: str) -> str:
    _year, month, day = session.split("-")
    return f"{int(day)}/{int(month)}"


def _format_session_span(sessions: tuple[str, ...]) -> str:
    if len(sessions) == 1:
        return _format_day_month(sessions[0])
    parsed = [tuple(int(part) for part in item.split("-")) for item in sessions]
    if (all((year, month) == parsed[0][:2] for year, month, _day in parsed)
            and all(curr[2] == prev[2] + 1 for prev, curr in zip(parsed, parsed[1:]))):
        return f"{parsed[0][2]}–{parsed[-1][2]}/{parsed[0][1]}"
    return ", ".join(_format_day_month(item) for item in sessions)


def scheduled_no_trading_note(ticker: object, session: str, transfers: tuple[VenueTransfer, ...] | None = None,
                              *, price_as_of: str | None = None, suspended: bool = False) -> str | None:
    """Plain Vietnamese label from the active schedule.

    ``price_as_of`` is the session of the price shown beside the label. Many cohort stocks had no
    trade in the last HNX session, so the date is never assumed; without a price, none is claimed.
    """
    transfer = transfer_for(ticker, transfers)
    if not transfer or transfer.state(session) != SCHEDULED_NO_TRADING:
        return None
    sessions = tuple(sorted(transfer.scheduled_no_trading_sessions))
    next_session = "phiên đầu trên HOSE dự kiến" if suspended else "giao dịch lại"
    note = (
        f"Tạm nghỉ giao dịch {_format_session_span(sessions)} để chuyển từ "
        f"{transfer.from_exchange} sang {transfer.to_exchange}; {next_session} "
        f"{_format_day_month(transfer.first_to_exchange_session)}."
    )
    if price_as_of and price_as_of < session:
        note += f" Giá hiển thị là giá đóng cửa {_format_day_month(price_as_of)}."
    return note


def render_no_trading_block(ticker: object, session: object,
                            transfers: tuple[VenueTransfer, ...] | None = None, *, suspended: bool = False) -> str:
    """Company-page notice (PRIVATE surface) for an announced suspension day; empty otherwise."""
    if not isinstance(session, str):
        return ""
    note = scheduled_no_trading_note(ticker, session, transfers, suspended=suspended)
    if not note:
        return ""
    last = _format_day_month(transfer_for(ticker, transfers).last_from_exchange_session)
    return ('<section data-venue-transfer style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
            'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
            '<h3 style="font-size:1.05rem;margin:0 0 8px">Đang tạm nghỉ để chuyển sàn</h3>'
            f"<p><strong>{note}</strong></p><p>Không có giao dịch trong những ngày này là theo lịch, "
            f"không phải thiếu dữ liệu. Giá và tín hiệu kỹ thuật dừng ở phiên {last} hoặc lần giao dịch trước đó.</p></section>")


def venue_state(ticker: object, session: str, evidence_exchange: object = None,
                transfers: tuple[VenueTransfer, ...] | None = None) -> dict[str, Any]:
    """Effective venue for ``session``; ``evidence_exchange`` is what retained evidence names.

    Evidence that already names the destination venue (a fresh HOSE master row) or any other
    venue is authoritative as observed: the schedule only re-labels from-venue evidence.
    """
    observed = normalize_exchange(evidence_exchange)
    transfer = transfer_for(ticker, transfers)
    if transfer is None or (observed is not None and observed != transfer.from_exchange):
        return {"transfer_id": None, "state": NOT_IN_SCOPE, "effective_exchange": observed, "evidence_exchange": observed,
                "basis": "RETAINED_EXCHANGE_EVIDENCE"}
    state = transfer.state(session)
    effective = transfer.to_exchange if state == POST_TRANSFER_EXPECTED else transfer.from_exchange
    return {"transfer_id": transfer.transfer_id, "state": state, "effective_exchange": effective, "evidence_exchange": observed,
            "basis": ("OFFICIAL_SCHEDULE_PENDING_DESTINATION_MASTER_CONFIRMATION" if state == POST_TRANSFER_EXPECTED
                      else "RETAINED_EXCHANGE_EVIDENCE_WITHIN_OFFICIAL_SCHEDULE")}


def effective_exchange(ticker: object, session: str, evidence_exchange: object = None,
                       transfers: tuple[VenueTransfer, ...] | None = None) -> str | None:
    return venue_state(ticker, session, evidence_exchange, transfers)["effective_exchange"]


def overlap_preferred_exchange(ticker: object, session: str, exchanges: set[str],
                               transfers: tuple[VenueTransfer, ...] | None = None) -> str | None:
    """During master overlap (a security present on both from- and to-venue lists for one
    session), the venue the official schedule makes effective. ``None`` for any other mix, so a
    genuine conflict stays a conflict; a single observation is never counted twice."""
    transfer = transfer_for(ticker, transfers)
    normalized = {normalize_exchange(e) for e in exchanges}
    if transfer is None or normalized != {transfer.from_exchange, transfer.to_exchange}:
        return None
    state = transfer.state(session)
    if state == POST_TRANSFER_EXPECTED:
        return transfer.to_exchange
    if state == PRE_TRANSFER:
        return transfer.from_exchange
    return None
