"""Market-wide current effective shares resolver, evidence-derived (P1J.1).

Every value returned carries the lineage that produced it: the store it was read from, the
date it was observed, and — where the value cannot be trusted — the named reason. Nothing is
promoted to `qualified_official` without an official anchor *and* proof that no share-changing
event fell between that anchor and the session being resolved.

The resolver never invents a share count. The three anchors in
`data/official-evidence/share_basis_citations.jsonl` are read as bytes and used as bytes; the
previous revision of this module carried them as literals and two of the three were wrong
(HPG `7,163,748,865` appears in no citation and contradicts the ledger's own `shares_after`;
VCB `5,589,091,222` is the citation's `5,589,091,262` mistyped by 40 shares).

Authority lanes
---------------
``qualified_official``
    An official anchor that states an absolute count at a date — a qualified executed
    corporate action's `shares_after`, promoted through `evidence_promotion.py` — whose date
    precedes the session, corroborated by an independent observation taken on or after it,
    with no later share-changing event recorded. A `period_end_shares_outstanding` citation
    never clears this on its own: it describes a balance-sheet date, and the interval from
    there to the session is exactly what no retained evidence covers. One ticker clears it
    today (HPG, from its own 2026-07-02 listing-change notice).
``provider_reported_current``
    Retained provider observation dated on or after the session being resolved.
``provider_reported_lagged``
    Retained provider observation dated before the session, with no share-changing event
    recorded after it. Carries the lag in days. Absence of a recorded event is not proof that
    none occurred, and `freshness_proof` says so.
``provider_reported_stale``
    A share-changing official event carries an ex-right date after the observation. Events come
    from ``vn_stock.db -> corporate_event_records`` and, when the caller passes them, from the
    retained official HNX/HOSE event context (``current_official_event_context/v1``): a stock
    dividend, bonus or rights event with an officially qualified ex-date on or before the session,
    from a context acquired on or before the session. The provider count is never adjusted by the
    event ratio; it is withheld. The same lane withholds a provider count that a retained official
    same-day exchange observation (HOSE "Outstanding Volume", HNX "KLLH") contradicts by at least
    ``EXCHANGE_SHARE_DISAGREEMENT_TOLERANCE``. The exchange figure is a witness only: it is listing
    volume, not accounting common shares outstanding, and is never used as the count.
``provider_reported_unverifiable_freshness``
    A share-changing or unclassified event exists that cannot be positioned against the
    observation because it carries no ex-right date.
``unknown_observation_date`` / ``unavailable`` / ``unresolved_error``
    No usable observation date; no positive value; and a store that could not be read. The
    last is never folded into either of the first two — a failed read is not an absent value.

Provider field provenance
-------------------------
Source ``Company(source="VCI", symbol=tk).overview()`` via ``meta_sync.py``, raw field
``issue_share``, stored as ``vn_stock.db -> metadata.shares_outstanding``, semantics
``ISSUED_SHARES``, unit ``shares``. Official anchors carry ``share_class`` ``common_outstanding``
instead, so the two concepts are reported separately and never silently mixed.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import urlsplit

from stocklookup_core.acquisition.vn_time import vn_now_iso

RESOLVER_VERSION = "2.0.0"

#: Provider concept for `metadata.shares_outstanding`, proven in P1J workstream A.
PROVIDER_SHARE_CONCEPT = "ISSUED_SHARES"
PROVIDER_SOURCE = "VCI.overview.issue_share"

#: Event codes that change the outstanding share count.
SHARE_CHANGING_EVENT_CODES = frozenset({"ISS"})

#: Event codes that provably do not change the outstanding share count. Anything outside both
#: sets is `unclassified` and is surfaced rather than silently treated as benign.
NON_SHARE_CHANGING_EVENT_CODES = frozenset({
    "DIV", "DDINS", "DDIND", "DDRP", "AGME", "EGME", "MOVE", "SUSP", "OTHE", "AIS",
})

_OFFICIAL_ANCHOR_RELPATH = Path("data") / "official-evidence" / "share_basis_citations.jsonl"

#: A balance-sheet date. Becomes a *current* count only if something proves nothing changed
#: since, which for 1,678 of 1,683 tickers nothing does.
_PERIOD_END_IDENTITY = "period_end_shares_outstanding"

#: An absolute count a qualified executed event states outright, at a stated date. It needs no
#: proof for the interval before it — the issuer's own notice covers that — only for the
#: interval after, which is what the promotion gate below tests.
_EVENT_IDENTITY = "current_shares_outstanding_after_event"

_ANCHOR_IDENTITY_TYPES = frozenset({_PERIOD_END_IDENTITY, _EVENT_IDENTITY})

#: Share-changing types in the retained official event context, the same set
#: `current_common_shares_authority.SHARE_CHANGING_OFFICIAL_TYPES` treats as share changing.
OFFICIAL_SHARE_CHANGING_EVENT_TYPES = frozenset({"STOCK_DIVIDEND", "BONUS", "RIGHTS"})
_OFFICIAL_EVENT_CONTEXT_CONTRACT = "current_official_event_context/v1"
_OFFICIAL_EX_DATE_QUALIFIED = "EX_DATE_OFFICIAL_QUALIFIED"
_OFFICIAL_EVENT_CONTEXT_GLOB = ("operations-review/current-official-event-context-integration-v1-*/"
                                "current_official_event_context_artifact.json")

#: Retained HNX/HOSE first-party listing observations (prospective_listing_source_observations).
_LISTING_SOURCE_GLOB = "operations-review/prospective-universe-evidence-v1/listing-sources/*.json"
_LISTING_SOURCE_KIND = "prospective_listing_source_observations"
#: Below this relative gap a difference is treated as share-semantic (issued vs listed/treasury),
#: not as evidence that the provider observation predates a share change.
EXCHANGE_SHARE_DISAGREEMENT_TOLERANCE = 0.01
_EXCHANGE_SHARE_FIELDS = (("hnx_kllh_shares", "HNX_KLLH_EXCHANGE_REPORTED_CIRCULATING_SHARES"),
                          ("exchange_outstanding_volume", "HOSE_EXCHANGE_LISTING_OUTSTANDING_VOLUME"))

#: Daily price-band witness on retained exact-session UNADJUSTED closes (same-day retrieval proof).
#: Never yields a share count or ratio; only marks a count unproven after an unexplained band breach.
VENUE_DAILY_PRICE_BAND: Mapping[str, float] = {"HOSE": 0.07, "HNX": 0.10, "UPCOM": 0.15}
PRICE_BAND_WITNESS_TOLERANCE = 0.005
#: A cash dividend known only from an exchange index row (no amount, notice not read) explains a drop
#: up to this size. A deeper drop usually hides a bonus or stock dividend on the same ex-date.
UNREVIEWED_CASH_DIVIDEND_MAX_DROP = 0.30
_MULTI_SOURCE_MARKET_EVIDENCE_GLOB = (
    "operations-review/p3f9b-market-wide-exact-session-scaleout-*/"
    "multi_source_exact_session_market_evidence.json"
)
_VN_TZ = timezone(timedelta(hours=7))

#: Structured reason codes consumed by valuation, index, screening, and projection layers.
REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX = "REGISTRATION_INVALIDATED_BY_SHARE_EVENT"
PRICE_GAP_SHARE_UNPROVEN_PREFIX = "SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP"
UNLISTED_SHARE_CLASS_OBSERVE_ONLY = "REGISTERED_SHARES_EXCEED_LISTED_VOLUME_UNLISTED_CLASS_OBSERVE_ONLY"
PENDING_RIGHTS_OBSERVE_ONLY = "PENDING_RIGHTS_SHARES_NOT_REGISTERED_OBSERVE_ONLY"
REGISTRATION_EXCLUDES_PENDING_RIGHTS = "OFFICIAL_REGISTRATION_EXCLUDES_PENDING_RIGHTS"

#: Reviewed first-party exchange/VSDC ex-right event notices config contract.
REVIEWED_EXCHANGE_EVENTS_CONTRACT = "reviewed_exchange_ex_right_events/v1"
DEFAULT_REVIEWED_EXCHANGE_EVENTS_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "reviewed_exchange_ex_right_events_v1.json"
)
REVIEWED_EVENT_TYPES = frozenset({"CASH_DIVIDEND", "STOCK_DIVIDEND", "BONUS", "RIGHTS_ISSUE"})
REVIEWED_EVENT_ALLOWED_HOSTS = frozenset({"staticfile.hsx.vn", "www.hsx.vn", "hnx.vn", "vsdc.vn"})
REVIEWED_EVENT_REQUIRED_FIELDS = frozenset({
    "ticker",
    "event_type",
    "ex_date",
    "ratio_printed",
    "source_url",
    "page",
    "published_at",
    "shares_registered",
    "not_registered_as_of",
    "reviewed_by",
    "limitation",
})

#: Default upper bound on retained unadjusted daily close session files read per materialization.
DEFAULT_PRICE_WITNESS_MAX_SESSIONS = 60
_DIR_DATE_SUFFIX_RE = re.compile(r"(\d{8})$")


class ShareStoreUnreadable(RuntimeError):
    """The retained store could not be read. Never reported as an absent observation."""


class ReviewedExchangeEventsError(ValueError):
    """Malformed or duplicate row in reviewed_exchange_ex_right_events_v1.json."""


def _connect_ro(db_path: Path) -> sqlite3.Connection:
    """Read-only connection, matching the operating command's probe.

    A plain `sqlite3.connect` opens read-write and can take a write lock on a database in
    rollback-journal mode; this database is, and a concurrent writer is a real hazard here.
    """
    if not db_path.is_file():
        raise ShareStoreUnreadable(f"{db_path.name} not found under the runtime root")
    connection = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    connection.text_factory = lambda raw: raw.decode("utf-8", "replace")
    connection.execute("PRAGMA query_only = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    return connection


def _as_date(raw: Any) -> date | None:
    """Date part of a retained timestamp, or None when it is missing or unparseable."""
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text:
        return None
    head = text.split()[0].split("T")[0]
    try:
        return datetime.strptime(head, "%Y-%m-%d").date()
    except ValueError:
        return None


def _classify_event_code(code: Any) -> str:
    text = str(code or "").strip().upper()
    if text in SHARE_CHANGING_EVENT_CODES:
        return "share_changing"
    if text in NON_SHARE_CHANGING_EVENT_CODES:
        return "not_share_changing"
    return "unclassified"


def load_official_anchors(runtime_root: Path | str) -> dict[str, dict[str, Any]]:
    """Latest official period-end share anchor per ticker, read from the citation store.

    A malformed line is skipped rather than failing the universe, but an unreadable file is
    raised, because silently resolving the whole market without anchors is the failure this
    module exists to prevent.
    """
    path = Path(runtime_root) / _OFFICIAL_ANCHOR_RELPATH
    if not path.is_file():
        raise ShareStoreUnreadable(f"official share anchors not found at {_OFFICIAL_ANCHOR_RELPATH}")

    anchors: dict[str, dict[str, Any]] = {}
    try:
        raw_lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ShareStoreUnreadable(f"official share anchors unreadable: {exc}") from None

    for line in raw_lines:
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        identity = str(record.get("identity_type") or "")
        if identity not in _ANCHOR_IDENTITY_TYPES:
            continue
        ticker = str(record.get("ticker") or "").upper()
        value = record.get("value")
        if not ticker or not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            continue
        candidate = {
            "value": int(value),
            "identity_type": identity,
            "reporting_period": str(record.get("reporting_period") or ""),
            "reporting_frequency": record.get("reporting_frequency"),
            "effective_date": record.get("effective_date"),
            "event_id": record.get("event_id"),
            "event_type": record.get("event_type"),
            "share_class": record.get("share_class"),
            "share_count_identity": record.get("share_count_identity"),
            "coverage_through": record.get("coverage_through"),
            "unit": record.get("unit"),
            "citation_id": record.get("citation_id"),
            "evidence_id": record.get("evidence_id"),
            "source_content_hashes": record.get("source_content_hashes"),
            "corroborated_value": record.get("corroborated_value"),
            "corroborated_source": record.get("corroborated_source"),
            "corroborated_on": record.get("corroborated_on"),
            "verified_at": record.get("verified_at"),
        }
        held = anchors.get(ticker)
        if held is None or _anchor_rank(candidate) > _anchor_rank(held):
            anchors[ticker] = candidate
    return anchors


def _anchor_rank(anchor: Mapping[str, Any]) -> tuple[int, str]:
    """Later evidence wins, and an event-dated count outranks a period-end one at any date.

    A 2024 period-end figure and a 2026 executed event are not two readings of the same thing:
    one describes a balance-sheet date, the other states the count the issuer holds today.
    """
    boundary = _anchor_boundary(anchor)
    return (1 if anchor.get("identity_type") == _EVENT_IDENTITY else 0,
            boundary.isoformat() if boundary else "")


def _anchor_boundary(anchor: Mapping[str, Any]) -> date | None:
    """The date the anchor's count is true as of."""
    stated = _as_date(anchor.get("effective_date"))
    if stated is not None:
        return stated
    period = str(anchor.get("reporting_period") or "")
    if str(anchor.get("reporting_frequency") or "") == "annual" and period.isdigit():
        return date(int(period), 12, 31)
    return None


def _promotion_refusal(anchor: Mapping[str, Any], boundary: date | None,
                       session_on: date | None, observed_on: date | None,
                       provider_value: Any, events: Sequence[Mapping[str, Any]]) -> str | None:
    """Why this anchor is not a current share count, or None when it is one.

    Each refusal names the missing fact rather than the missing feature, because every one of
    them is closed by acquiring a document, not by writing code.
    """
    if anchor.get("identity_type") != _EVENT_IDENTITY:
        return "anchor_is_a_period_end_figure_not_a_dated_current_count"
    if anchor.get("share_count_identity") != "common_shares_outstanding" or anchor.get("share_class") != "common_outstanding":
        return "common_outstanding_share_semantics_not_proven"
    if boundary is None:
        return "official_anchor_carries_no_resolvable_effective_date"
    if session_on is None or boundary > session_on:
        return "official_anchor_takes_effect_after_the_session"

    # The interval the anchor does not cover is [effective_date, session]. An independent
    # observation of the same absolute count closes it up to the date it was taken.
    witness = anchor.get("corroborated_value")
    if witness is None:
        return "no_independent_observation_corroborates_the_stated_count"
    if int(witness) != int(anchor["value"]):
        return "independent_observation_contradicts_the_stated_count"
    if provider_value is None or int(float(provider_value)) != int(anchor["value"]):
        return "retained_provider_observation_no_longer_matches_the_corroborated_count"
    if observed_on is None or observed_on < boundary:
        return "corroborating_observation_predates_the_event"

    # A share-changing event after the anchor would move the count again. The retained ledger
    # cannot prove none exists market-wide, but it can prove one does.
    for event in events:
        if event["event_class"] == "not_share_changing":
            continue
        exright = event["exright_date"]
        if exright is not None and exright > boundary:
            return "a_later_share_changing_event_is_recorded_after_the_anchor"
    # Matching provider snapshots and absence of discovered events do not prove
    # the intervening outstanding-share chain. Explicit coverage is mandatory.
    through = _as_date(anchor.get("coverage_through"))
    if through is None or session_on > through:
        return "explicit_common_share_continuity_does_not_cover_session"
    return None


class _Store:
    """One read of every retained store, shared across a market-wide resolution."""

    def __init__(self, runtime_root: Path | str):
        self.runtime_root = Path(runtime_root)
        self.anchors = load_official_anchors(self.runtime_root)
        self.metadata: dict[str, tuple[float | None, Any]] = {}
        self.metadata_exchanges: dict[str, str | None] = {}
        self.events: dict[str, list[dict[str, Any]]] = {}
        self.provider_staleness_events: dict[str, list[dict[str, Any]]] = {}
        self.ledger_coverage: dict[str, str] = {}
        self.exchange_shares: dict[str, dict[str, Any]] = {}

        connection = _connect_ro(self.runtime_root / "vn_stock.db")
        try:
            meta_cols = {row[1] for row in connection.execute("PRAGMA table_info(metadata)")}
            if "exchange" in meta_cols:
                for ticker, exchange, shares, updated in connection.execute(
                        "SELECT ticker, exchange, shares_outstanding, updated FROM metadata"):
                    if ticker:
                        key = str(ticker).upper()
                        self.metadata[key] = (shares, updated)
                        self.metadata_exchanges[key] = str(exchange) if exchange else None
            else:
                for ticker, shares, updated in connection.execute(
                        "SELECT ticker, shares_outstanding, updated FROM metadata"):
                    if ticker:
                        self.metadata[str(ticker).upper()] = (shares, updated)
            for ticker, code, exright, coverage in connection.execute(
                    "SELECT ticker, event_code, exright_date, coverage_status "
                    "FROM corporate_event_records"):
                if not ticker:
                    continue
                key = str(ticker).upper()
                self.events.setdefault(key, []).append({
                    "event_code": str(code or "").strip().upper(),
                    "event_class": _classify_event_code(code),
                    "exright_date": _as_date(exright),
                    "source": "vn_stock.db:corporate_event_records",
                })
                self.ledger_coverage[key] = str(coverage or "unknown")
        except sqlite3.Error as exc:
            raise ShareStoreUnreadable(f"vn_stock.db unreadable: {exc}") from None
        finally:
            connection.close()

    def universe(self) -> list[str]:
        return sorted(self.metadata)


def retained_official_share_events(evidence_roots: Iterable[Path | str], session_date: str, *,
                                   known_by: datetime, vsdc_hose_events_enabled: bool = False,
                                   include_cash_events: bool = False,
                                   retain_context_path: Path | str | None = None) -> dict[str, Any]:
    """Share-changing official events already retained and known by the session.

    Reads every retained ``current_official_event_context/v1`` artifact under the governed
    evidence roots whose research session is on or before ``session_date`` and whose real source
    observation timestamps are available by the explicit ``known_by`` cutoff. Keeps stock
    dividend, bonus and rights events whose ex-date is officially qualified and falls on or before
    the session, plus undated events whose freshness cannot be verified. A later qualified
    ex-date has not changed the count at the session. Nothing is fetched.
    An unreadable context is raised, never skipped: silently resolving without it is the failure
    this exists to close.

    When ``include_cash_events=True``, extracts qualified ``CASH_DIVIDEND`` events in the same
    single read so callers never parse each context file twice. Default ``False`` preserves
    byte-for-byte legacy output.
    """
    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by.tzinfo is None or known_by.utcoffset() is None:
        raise ValueError("OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE")
    evidence_roots = tuple(evidence_roots)
    retain_resolved = Path(retain_context_path).resolve() if retain_context_path is not None else None
    retained_artifact: dict[str, Any] | None = None
    seen_paths: set[Path] = set()
    diagnostics = []
    contexts: dict[str, str] = {}
    events: dict[str, dict[str, dict[str, Any]]] = {}
    cash_events: dict[str, dict[str, dict[str, Any]]] = {}
    for root in evidence_roots:
        for path in sorted(Path(root).glob(_OFFICIAL_EVENT_CONTEXT_GLOB)):
            resolved_path = path.resolve()
            if resolved_path in seen_paths:
                continue
            seen_paths.add(resolved_path)
            try:
                with path.open("r", encoding="utf-8") as fh:
                    artifact = json.load(fh)
            except (OSError, ValueError) as exc:
                raise ShareStoreUnreadable(f"official event context unreadable: {path.parent.name}: {exc}") from None
            if retain_resolved is not None and resolved_path == retain_resolved and isinstance(artifact, dict):
                retained_artifact = artifact
            if not isinstance(artifact, dict) or artifact.get("contract_version") != _OFFICIAL_EVENT_CONTEXT_CONTRACT:
                del artifact
                continue
            acquired = _as_date(artifact.get("research_session"))
            identity = str(artifact.get("artifact_identity") or "")
            if acquired is None or acquired > session or not identity or identity in contexts:
                del artifact
                continue
            # These events can only WITHHOLD a provider count, so the fail-closed direction is to
            # keep them. A context is excluded only on positive proof it was not known by the
            # cutoff: any row observation/publication time later than ``known_by``. Rows without a
            # usable time (most retained HNX rows carry official_observed_at=None) do not prove
            # lateness; dropping them would publish counts this resolver withholds today.
            # ``corporate_event_temporality.context_known_by`` is the promotion-side check (every
            # row must be proven) and is deliberately not used here.
            rows = ((artifact.get("all_current_universe_event_records") or [])
                    + (artifact.get("excluded_noncurrent_or_official_only_event_records") or []))
            late = unproven = 0
            for row in rows:
                values = ([row.get("official_observed_at"), row.get("published_at")]
                          if isinstance(row, Mapping) else [])
                proven = False
                for value in values:
                    if value in (None, ""):
                        continue
                    try:
                        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                    except ValueError:
                        continue
                    if stamp.tzinfo is None or stamp.utcoffset() is None:
                        continue
                    proven = True
                    if stamp > known_by:
                        late += 1
                        break
                if not proven:
                    unproven += 1
            if late:
                diagnostics.append({"artifact_identity": identity, "reason": "NOT_KNOWN_BY_CUTOFF",
                                    "rows_after_cutoff": late})
                del artifact
                continue
            if unproven:
                diagnostics.append({"artifact_identity": identity,
                                    "reason": "KNOWN_AT_UNPROVEN_ADMITTED_FOR_WITHHOLDING_ONLY",
                                    "rows_without_usable_time": unproven, "rows": len(rows)})
            contexts[identity] = acquired.isoformat()
            for row in artifact.get("all_current_universe_event_records") or []:
                event_type = str(row.get("event_type") or "").upper()
                if event_type not in OFFICIAL_SHARE_CHANGING_EVENT_TYPES:
                    continue
                exright = (_as_date(row.get("ex_date"))
                           if row.get("qualification") == _OFFICIAL_EX_DATE_QUALIFIED else None)
                ticker = str(row.get("ticker") or "").strip().upper()
                if (exright is not None and exright > session) or not ticker:
                    continue
                ex_date = exright.isoformat() if exright else None
                key = str(row.get("event_id") or f"{event_type}:{ex_date}")
                events.setdefault(ticker, {}).setdefault(key, {
                    "event_id": key, "event_type": event_type, "ex_date": ex_date,
                    "source": row.get("source"), "first_retained_in_context": acquired.isoformat()})
            if include_cash_events:
                for row in rows:
                    if not isinstance(row, Mapping):
                        continue
                    if str(row.get("event_type") or "").upper() != "CASH_DIVIDEND":
                        continue
                    if row.get("qualification") != _OFFICIAL_EX_DATE_QUALIFIED:
                        continue
                    exright = _as_date(row.get("ex_date"))
                    ticker = str(row.get("ticker") or "").strip().upper()
                    if exright is None or exright > session or not ticker:
                        continue
                    ex_date = exright.isoformat()
                    key = str(row.get("event_id") or f"CASH_DIVIDEND:{ex_date}")
                    cash_events.setdefault(ticker, {}).setdefault(key, {
                        "event_id": key, "event_type": "CASH_DIVIDEND", "ex_date": ex_date,
                        "source": row.get("source"),
                        "official_observed_at": row.get("official_observed_at"),
                        "published_at": row.get("published_at"),
                        "first_retained_in_context": acquired.isoformat(),
                    })
            del artifact
    if vsdc_hose_events_enabled:
        from stocklookup_core.evidence.corporate_action_events import retained_vsdc_share_events
        try:
            vsdc = retained_vsdc_share_events(evidence_roots, session_date=session_date, known_by=known_by)
        except (OSError, ValueError) as exc:
            raise ShareStoreUnreadable(f"VSDC retained notice unreadable: {exc}") from None
        diagnostics.extend(vsdc["diagnostics"])
        for ticker, rows in vsdc["events"].items():
            for row in rows:
                events.setdefault(ticker, {}).setdefault(row["event_id"], row)
    payload: dict[str, Any] = {
        "status": "APPLIED" if contexts or events else "NO_RETAINED_OFFICIAL_EVENT_CONTEXT",
        "session_date": session.isoformat(),
        "known_by": known_by.isoformat(),
        "diagnostics": diagnostics,
        "context_count": len(contexts),
        "context_sessions": sorted(set(contexts.values())),
        "tickers_with_events": len(events),
        "events": {t: sorted(rows.values(), key=lambda r: (r.get("ex_date") or "", r["event_id"]))
                   for t, rows in sorted(events.items())},
    }
    if include_cash_events:
        payload["cash_events"] = {
            t: sorted(rows.values(), key=lambda r: (r["ex_date"], r["event_id"]))
            for t, rows in sorted(cash_events.items())
        }
        payload["tickers_with_cash_events"] = len(cash_events)
    if retain_context_path is not None:
        payload["retained_context_artifact"] = retained_artifact
    return payload


def _exchange_count(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw > 0 else None
    text = str(raw or "").replace(",", "").strip()
    return int(text) if text.isdigit() and int(text) > 0 else None


def retained_exchange_share_observations(evidence_roots: Iterable[Path | str], session_date: str, *,
                                         known_by: datetime) -> dict[str, Any]:
    """The latest retained first-party exchange share observation known by ``known_by``.

    Selects, among retained listing-source artifacts, the one with the latest knowledge time that
    is no later than ``known_by`` and falls on or before the session's Vietnam date, so a replay of
    an older session never sees a later observation. Nothing is fetched. An unreadable artifact is
    raised, never skipped.
    """
    from datetime import timedelta, timezone

    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by.tzinfo is None:
        raise ValueError("EXCHANGE_SHARE_KNOWN_BY_REQUIRES_TIMEZONE")
    vietnam = timezone(timedelta(hours=7))
    best: tuple[datetime, str, dict] | None = None
    for root in evidence_roots:
        for path in sorted(Path(root).glob(_LISTING_SOURCE_GLOB)):
            try:
                artifact = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise ShareStoreUnreadable(f"listing source observations unreadable: {path.name}: {exc}") from None
            identity = str((artifact or {}).get("artifact_identity") or "")
            if not identity.startswith(_LISTING_SOURCE_KIND + ":"):
                continue
            times = []
            for row in artifact.get("records") or []:
                try:
                    times.append(datetime.fromisoformat(str(row["knowledge_available_at"]).replace("Z", "+00:00")))
                except (KeyError, ValueError):
                    times = []
                    break
            if not times or any(t.tzinfo is None for t in times):
                continue
            known = max(times)
            if known > known_by or known.astimezone(vietnam).date() > session:
                continue
            if best is None or (known, identity) > (best[0], best[1]):
                best = (known, identity, artifact)
    if best is None:
        return {"status": "NO_RETAINED_EXCHANGE_SHARE_OBSERVATION", "session_date": session.isoformat(),
                "observations": {}}
    known, identity, artifact = best
    observations: dict[str, dict[str, Any]] = {}
    for row in artifact.get("records") or []:
        source = row.get("source_observation") or {}
        projection = row.get("current_universe_projection") or {}
        ticker = str(projection.get("ticker") or source.get("ticker") or "").strip().upper()
        for field, semantic in _EXCHANGE_SHARE_FIELDS:
            value = _exchange_count(source.get(field))
            if ticker and value is not None:
                observations[ticker] = {"value": value, "field": field, "semantic": semantic,
                                        "source": projection.get("official_source"),
                                        "known_at": row.get("knowledge_available_at")}
                # Same first-party row: HOSE also prints the registered (listed) volume, which
                # includes treasury shares. A corroboration witness only, never a count.
                registered = _exchange_count(source.get("listing_registration_volume"))
                if registered is not None:
                    observations[ticker]["listing_registration_volume"] = registered
                break
    return {"status": "APPLIED", "session_date": session.isoformat(), "artifact_identity": identity,
            "knowledge_available_at": known.isoformat(), "observations": observations}


def _event_verdict(events: Iterable[Mapping[str, Any]], observed_on: date,
                   session_on: date | None = None) -> dict[str, Any]:
    """Position the retained events against the observation date.

    Only an ex-right date positions a share-changing event; a record, issue, payment or
    listing date never substitutes for one, so an event missing it makes the observation's
    freshness unverifiable rather than either fresh or stale. Events whose ex-right date falls
    strictly after ``session_on`` have not changed the share count on ``session_on``.
    """
    after: list[str] = []
    undated: list[str] = []
    for event in events:
        if event["event_class"] == "not_share_changing":
            continue
        exright = event["exright_date"]
        if exright is None:
            undated.append(event["event_code"])
        elif exright > observed_on and (session_on is None or exright <= session_on):
            after.append(event["event_code"])
    return {"share_changing_after_observation": sorted(set(after)),
            "undated_share_relevant_events": sorted(set(undated))}


def _result(ticker: str, session_date: str, authority: str, *, value: int | None,
            status: str, reason: str | None = None, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "resolver_version": RESOLVER_VERSION,
        "ticker": ticker,
        "session_date": session_date,
        "value": value,
        "authority": authority,
        "status": status,
    }
    if reason:
        payload["reason"] = reason
    payload.update(extra)
    return payload


def resolve_effective_shares(ticker: str, runtime_root: Path | str, session_date: str,
                             *, store: _Store | None = None) -> dict[str, Any]:
    """Resolve one ticker's effective shares for a stated session.

    `session_date` is required. The previous revision defaulted it to a literal
    `"2026-07-30"`, so every caller that omitted it stamped one session's shares onto
    whatever session was actually being exported.
    """
    t = str(ticker).upper()
    session = str(session_date).strip()
    if not _as_date(session):
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")

    try:
        store = store if store is not None else _Store(runtime_root)
    except ShareStoreUnreadable as exc:
        return _result(t, session, "unresolved_error", value=None, status="unresolved_error",
                       reason=str(exc), share_concept="unknown_share_concept")

    session_on = _as_date(session)
    anchor = store.anchors.get(t)
    shares, updated = store.metadata.get(t, (None, None))
    observed_on = _as_date(updated)
    events = store.events.get(t, []) + store.provider_staleness_events.get(t, [])
    coverage = store.ledger_coverage.get(t, "absent")

    official: dict[str, Any] | None = None
    if anchor is not None:
        boundary = _anchor_boundary(anchor)
        official = {
            "official_anchor_value": anchor["value"],
            "official_anchor_period": anchor["reporting_period"],
            "official_anchor_share_class": anchor["share_class"],
            "official_anchor_citation_id": anchor["citation_id"],
            "official_anchor_effective_date": boundary.isoformat() if boundary else None,
        }
        # The promotion gate. An anchor is a current share count only when nothing is known to
        # have changed it between the anchor's date and the session, and only an anchor that
        # states an absolute count at a date can carry that weight at all. A period-end figure
        # cannot: it describes 31 December, and the interval from there to the session is
        # exactly what no retained evidence covers.
        refusal = _promotion_refusal(anchor, boundary, session_on, observed_on, shares,
                                     store.events.get(t, []))
        if refusal is None:
            return _result(t, session, "qualified_official", value=anchor["value"],
                           status="qualified", share_concept="current_common_shares_outstanding",
                           unit="shares", source="official_share_basis_citation",
                           lineage=("official executed corporate action stating shares_after, "
                                    "corroborated by an independent observation"),
                           corroborating_observation_date=observed_on.isoformat() if observed_on else None,
                           ledger_coverage_status=coverage,
                           **official)
        official["official_anchor_not_promoted_because"] = refusal
        official["ledger_coverage_status"] = coverage

    extra: dict[str, Any] = dict(official or {})

    if shares is None or isinstance(shares, bool) or float(shares) <= 0:
        return _result(t, session, "unavailable", value=None, status="unavailable",
                       reason="no positive retained provider share observation",
                       share_concept="unknown_share_concept", **extra)

    value = int(float(shares))
    extra.update({
        "share_concept": PROVIDER_SHARE_CONCEPT,
        "unit": "shares",
        "source": PROVIDER_SOURCE,
        "lineage": "retained_provider_metadata_issue_share",
        "observation_date": observed_on.isoformat() if observed_on else None,
    })

    if observed_on is None:
        return _result(t, session, "unknown_observation_date", value=None,
                       status="unknown_observation_date",
                       reason=f"metadata.updated is missing or unparseable ({updated!r})", **extra)

    verdict = _event_verdict(events, observed_on, session_on=session_on)
    extra["ledger_coverage_status"] = coverage
    extra.update(verdict)

    if verdict["share_changing_after_observation"]:
        return _result(t, session, "provider_reported_stale", value=None,
                       status="provider_reported_stale",
                       reason="invalidated_by_share_changing_event_after_observation", **extra)

    if verdict["undated_share_relevant_events"]:
        return _result(t, session, "provider_reported_unverifiable_freshness", value=None,
                       status="provider_reported_unverifiable_freshness",
                       reason="missing_explicit_official_ex_date_on_share_relevant_event", **extra)

    witness = store.exchange_shares.get(t)
    if witness is not None:
        gap = (witness["value"] - value) / value
        witness_on = _as_date(witness.get("known_at"))
        temporally_relevant = witness_on is not None and witness_on >= observed_on
        extra["exchange_share_observation"] = {**witness, "relative_gap": round(gap, 6),
                                               "temporally_relevant": temporally_relevant,
                                               "used_as_share_count": False}
        if temporally_relevant and abs(gap) >= EXCHANGE_SHARE_DISAGREEMENT_TOLERANCE:
            return _result(t, session, "provider_reported_stale", value=None,
                           status="provider_reported_stale",
                           reason="contradicted_by_official_exchange_share_observation", **extra)

    lag = (session_on - observed_on).days if session_on else None
    if lag is not None and lag > 0:
        return _result(t, session, "provider_reported_lagged", value=value,
                       status="provider_reported", observation_lag_days=lag,
                       freshness_proof=("ledger_covered" if coverage != "absent"
                                        else "absent_no_ledger_coverage"),
                       reason="observation predates the session; no ledger proves the absence "
                              "of a share-changing event in between", **extra)

    return _result(t, session, "provider_reported_current", value=value,
                   status="provider_reported", observation_lag_days=lag,
                   freshness_proof=("ledger_covered" if coverage != "absent"
                                    else "absent_no_ledger_coverage"), **extra)


def _parse_aware_timestamp(raw: Any) -> datetime | None:
    if raw in (None, "") or isinstance(raw, bool):
        return None
    try:
        stamp = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp


def _event_known_by(row: Mapping[str, Any], known_by: datetime | None) -> bool:
    """Reject a withholding/clearing event on positive proof it was known only after ``known_by``."""
    if known_by is None:
        return True
    stamps = [stamp for key in ("known_at", "official_observed_at", "published_at", "retrieved_at")
              if (stamp := _parse_aware_timestamp(row.get(key))) is not None]
    if not stamps:
        return True
    return min(stamps) <= known_by


def _cash_event_known_by(row: Mapping[str, Any], known_by: datetime | None) -> bool:
    """Clearing cash events fail closed on any naive, unparseable, or post-cutoff timestamp."""
    if known_by is None:
        return False
    present_any = False
    stamps: list[datetime] = []
    for key in ("known_at", "official_observed_at", "published_at", "retrieved_at"):
        value = row.get(key)
        if value in (None, ""):
            continue
        present_any = True
        stamp = _parse_aware_timestamp(value)
        if stamp is None:
            return False
        stamps.append(stamp)
    if not present_any:
        return True
    return max(stamps) <= known_by


def _parse_strict_iso_date(raw: Any, field: str) -> date:
    if not isinstance(raw, str) or len(raw) != 10:
        raise ReviewedExchangeEventsError(f"INVALID_DATE:{field}:{raw!r}")
    try:
        parsed = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise ReviewedExchangeEventsError(f"INVALID_DATE:{field}:{raw!r}") from None
    if parsed.isoformat() != raw:
        raise ReviewedExchangeEventsError(f"INVALID_DATE:{field}:{raw!r}")
    return parsed


def _validate_reviewed_source_url(raw: Any) -> str:
    if not isinstance(raw, str) or not raw or raw != raw.strip() or any(ch.isspace() for ch in raw):
        raise ReviewedExchangeEventsError(f"INVALID_SOURCE_URL:{raw!r}")
    parsed = urlsplit(raw)
    if parsed.scheme != "https":
        raise ReviewedExchangeEventsError(f"SOURCE_URL_MUST_BE_HTTPS:{raw!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ReviewedExchangeEventsError(f"SOURCE_URL_USERINFO_FORBIDDEN:{raw!r}")
    host = (parsed.hostname or "").lower()
    if not host or host.endswith("."):
        raise ReviewedExchangeEventsError(f"SOURCE_URL_HOST_INVALID:{raw!r}")
    if not (host in REVIEWED_EVENT_ALLOWED_HOSTS
            or any(host.endswith("." + allowed) for allowed in REVIEWED_EVENT_ALLOWED_HOSTS)):
        raise ReviewedExchangeEventsError(f"SOURCE_URL_HOST_NOT_ALLOWED:{host}")
    if not parsed.path or parsed.path == "/":
        raise ReviewedExchangeEventsError(f"SOURCE_URL_PATH_EMPTY:{raw!r}")
    return raw


def load_reviewed_exchange_ex_right_events(
    path: Path | str = DEFAULT_REVIEWED_EXCHANGE_EVENTS_PATH,
) -> tuple[dict[str, Any], ...]:
    """Strict loader for ``config/reviewed_exchange_ex_right_events_v1.json``.

    Raises ``ReviewedExchangeEventsError`` on unreadable JSON, malformed row, disallowed host,
    or duplicate ``(ticker, event_type, ex_date)`` key. Never computes or stores an adjusted
    share count or price.
    """
    file_path = Path(path)
    try:
        with file_path.open("r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ReviewedExchangeEventsError(f"UNREADABLE_REVIEWED_EVENTS_FILE:{file_path.name}:{exc}") from None
    if not isinstance(doc, Mapping) or doc.get("contract_version") != REVIEWED_EXCHANGE_EVENTS_CONTRACT:
        raise ReviewedExchangeEventsError("CONTRACT_VERSION_MISMATCH")
    raw_rows = doc.get("events")
    if not isinstance(raw_rows, list):
        raise ReviewedExchangeEventsError("EVENTS_MUST_BE_LIST")

    validated: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    for idx, row in enumerate(raw_rows):
        if not isinstance(row, Mapping):
            raise ReviewedExchangeEventsError(f"ROW_NOT_OBJECT:index={idx}")
        keys = set(row.keys())
        if keys != REVIEWED_EVENT_REQUIRED_FIELDS:
            missing = sorted(REVIEWED_EVENT_REQUIRED_FIELDS - keys)
            extra = sorted(keys - REVIEWED_EVENT_REQUIRED_FIELDS)
            raise ReviewedExchangeEventsError(f"ROW_FIELDS_INVALID:index={idx}:missing={missing}:extra={extra}")
        ticker = row["ticker"]
        if (not isinstance(ticker, str) or not ticker or ticker != ticker.strip().upper()
                or not ticker.isascii() or not ticker.isalnum()):
            raise ReviewedExchangeEventsError(f"INVALID_TICKER:index={idx}:{ticker!r}")
        event_type = row["event_type"]
        if not isinstance(event_type, str) or event_type not in REVIEWED_EVENT_TYPES:
            raise ReviewedExchangeEventsError(f"INVALID_EVENT_TYPE:index={idx}:{event_type!r}")
        ex_date = _parse_strict_iso_date(row["ex_date"], "ex_date").isoformat()
        ratio_printed = row["ratio_printed"]
        if not isinstance(ratio_printed, str) or not ratio_printed.strip():
            raise ReviewedExchangeEventsError(f"INVALID_RATIO_PRINTED:index={idx}:{ratio_printed!r}")
        source_url = _validate_reviewed_source_url(row["source_url"])
        page = row["page"]
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ReviewedExchangeEventsError(f"INVALID_PAGE:index={idx}:{page!r}")
        published_at = _parse_strict_iso_date(row["published_at"], "published_at").isoformat()
        shares_registered = row["shares_registered"]
        if shares_registered is not None and not isinstance(shares_registered, bool):
            raise ReviewedExchangeEventsError(f"INVALID_SHARES_REGISTERED:index={idx}:{shares_registered!r}")
        not_reg_raw = row["not_registered_as_of"]
        not_registered_as_of = (
            None if not_reg_raw is None else _parse_strict_iso_date(not_reg_raw, "not_registered_as_of").isoformat()
        )
        reviewed_by = row["reviewed_by"]
        if not isinstance(reviewed_by, str) or not reviewed_by.strip():
            raise ReviewedExchangeEventsError(f"INVALID_REVIEWED_BY:index={idx}:{reviewed_by!r}")
        limitation = row["limitation"]
        if not isinstance(limitation, str) or not limitation.strip():
            raise ReviewedExchangeEventsError(f"INVALID_LIMITATION:index={idx}:{limitation!r}")

        dedup_key = (ticker, event_type, ex_date)
        if dedup_key in seen_keys:
            raise ReviewedExchangeEventsError(f"DUPLICATE_REVIEWED_EVENT_KEY:{ticker}:{event_type}:{ex_date}")
        seen_keys.add(dedup_key)
        validated.append({
            "ticker": ticker,
            "event_type": event_type,
            "ex_date": ex_date,
            "ratio_printed": ratio_printed,
            "source_url": source_url,
            "page": page,
            "published_at": published_at,
            "shares_registered": shares_registered,
            "not_registered_as_of": not_registered_as_of,
            "reviewed_by": reviewed_by,
            "limitation": limitation,
        })
    return tuple(validated)


def retained_reviewed_exchange_ex_right_events(
    path: Path | str | None = DEFAULT_REVIEWED_EXCHANGE_EVENTS_PATH,
    *,
    session_date: str,
    known_by: datetime,
) -> dict[str, Any]:
    """Daily-safe loader for reviewed exchange ex-right events.

    Applies temporal cutoffs (``published_at <= known_by`` VN date and ``ex_date <= session_date``).
    If the config file is missing, unreadable, malformed, or contains duplicate keys, degrades the
    whole file to ``status="NOT_APPLIED"`` with a recorded reason so Daily materialization never stops.
    """
    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by is None or known_by.tzinfo is None or known_by.utcoffset() is None:
        raise ValueError("REVIEWED_EVENTS_KNOWN_BY_REQUIRES_TIMEZONE")
    known_by_vn_date = known_by.astimezone(_VN_TZ).date()
    if path is None:
        return {
            "status": "NOT_APPLIED",
            "reason": "NO_REVIEWED_EVENTS_PATH_CONFIGURED",
            "session_date": session.isoformat(),
            "known_by": known_by.isoformat(),
            "known_by_vn_date": known_by_vn_date.isoformat(),
            "rows_loaded": 0,
            "rows_applicable": 0,
            "tickers_covered": 0,
            "events": {},
        }
    file_path = Path(path)
    try:
        rows = load_reviewed_exchange_ex_right_events(file_path)
    except (ReviewedExchangeEventsError, OSError, ValueError) as exc:
        return {
            "status": "NOT_APPLIED",
            "reason": f"REVIEWED_EVENTS_LOAD_ERROR:{exc}",
            "path": str(file_path),
            "session_date": session.isoformat(),
            "known_by": known_by.isoformat(),
            "known_by_vn_date": known_by_vn_date.isoformat(),
            "rows_loaded": 0,
            "rows_applicable": 0,
            "tickers_covered": 0,
            "events": {},
        }
    by_ticker: dict[str, list[dict[str, Any]]] = {}
    applicable = 0
    for row in rows:
        pub_d = _as_date(row["published_at"])
        ex_d = _as_date(row["ex_date"])
        if pub_d is None or ex_d is None:
            continue
        if pub_d > known_by_vn_date or ex_d > session:
            continue
        by_ticker.setdefault(row["ticker"], []).append(dict(row))
        applicable += 1
    for t_rows in by_ticker.values():
        t_rows.sort(key=lambda r: (r["ex_date"], r["event_type"], r["published_at"]))
    return {
        "status": "APPLIED",
        "contract_version": REVIEWED_EXCHANGE_EVENTS_CONTRACT,
        "path": str(file_path),
        "session_date": session.isoformat(),
        "known_by": known_by.isoformat(),
        "known_by_vn_date": known_by_vn_date.isoformat(),
        "rows_loaded": len(rows),
        "rows_applicable": applicable,
        "tickers_covered": len(by_ticker),
        "events": dict(sorted(by_ticker.items())),
    }


def _reviewed_event_evidence_entry(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "ticker": str(row.get("ticker") or "").upper(),
        "event_type": str(row.get("event_type") or "").upper(),
        "ex_date": row.get("ex_date"),
        "ratio_printed": row.get("ratio_printed"),
        "source_url": row.get("source_url"),
        "page": row.get("page"),
        "published_at": row.get("published_at"),
        "shares_registered": row.get("shares_registered"),
        "not_registered_as_of": row.get("not_registered_as_of"),
        "reviewed_by": row.get("reviewed_by"),
        "limitation": row.get("limitation"),
        "source": REVIEWED_EXCHANGE_EVENTS_CONTRACT,
        "used_as_share_count": False,
        "inferred_share_count": None,
        "inferred_ratio": None,
    }


def _dir_session_date_hint(path: Path) -> date | None:
    match = _DIR_DATE_SUFFIX_RE.search(path.parent.name)
    if not match:
        return None
    token = match.group(1)
    try:
        return datetime.strptime(token, "%Y%m%d").date()
    except ValueError:
        return None


def retained_official_cash_dividend_events(evidence_roots: Iterable[Path | str], session_date: str, *,
                                           known_by: datetime) -> dict[str, Any]:
    """Retained official cash-dividend events with qualified ex-dates on or before ``session_date``.

    Used solely to clear an otherwise unexplained downward ex-right price-band gap on the same
    session when no share-changing event is present on that date. Nothing is fetched.
    Unreadable, truncated, or malformed context files are skipped and recorded rather than stopping
    valuation.
    """
    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by is None or known_by.tzinfo is None or known_by.utcoffset() is None:
        raise ValueError("OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE")
    contexts: dict[str, str] = {}
    events: dict[str, dict[str, dict[str, Any]]] = {}
    seen_paths: set[Path] = set()
    skipped_unreadable: list[dict[str, str]] = []
    files_read = 0
    bytes_read = 0
    for root in evidence_roots:
        for path in sorted(Path(root).glob(_OFFICIAL_EVENT_CONTEXT_GLOB)):
            resolved_path = path.resolve()
            if resolved_path in seen_paths:
                continue
            seen_paths.add(resolved_path)
            try:
                file_size = path.stat().st_size
                with path.open("r", encoding="utf-8") as fh:
                    artifact = json.load(fh)
            except (OSError, ValueError) as exc:
                skipped_unreadable.append({
                    "file": f"{path.parent.name}/{path.name}",
                    "error": f"{type(exc).__name__}: {exc}",
                })
                continue
            files_read += 1
            bytes_read += file_size
            if not isinstance(artifact, dict):
                skipped_unreadable.append({
                    "file": f"{path.parent.name}/{path.name}",
                    "error": "MALFORMED_STRUCTURE:expected JSON object",
                })
                del artifact
                continue
            if artifact.get("contract_version") != _OFFICIAL_EVENT_CONTEXT_CONTRACT:
                del artifact
                continue
            acquired = _as_date(artifact.get("research_session"))
            identity = str(artifact.get("artifact_identity") or "")
            if acquired is None or acquired > session or not identity or identity in contexts:
                del artifact
                continue
            rows = ((artifact.get("all_current_universe_event_records") or [])
                    + (artifact.get("excluded_noncurrent_or_official_only_event_records") or []))
            late = False
            for row in rows:
                if not isinstance(row, Mapping):
                    continue
                for key in ("official_observed_at", "published_at"):
                    stamp = _parse_aware_timestamp(row.get(key))
                    if stamp is not None and stamp > known_by:
                        late = True
                        break
                if late:
                    break
            if late:
                del artifact
                continue
            contexts[identity] = acquired.isoformat()
            for row in rows:
                if not isinstance(row, Mapping):
                    continue
                event_type = str(row.get("event_type") or "").upper()
                if event_type != "CASH_DIVIDEND":
                    continue
                if row.get("qualification") != _OFFICIAL_EX_DATE_QUALIFIED:
                    continue
                exright = _as_date(row.get("ex_date"))
                ticker = str(row.get("ticker") or "").strip().upper()
                if exright is None or exright > session or not ticker:
                    continue
                ex_date = exright.isoformat()
                key = str(row.get("event_id") or f"CASH_DIVIDEND:{ex_date}")
                events.setdefault(ticker, {}).setdefault(key, {
                    "event_id": key, "event_type": "CASH_DIVIDEND", "ex_date": ex_date,
                    "source": row.get("source"),
                    "official_observed_at": row.get("official_observed_at"),
                    "published_at": row.get("published_at"),
                    "first_retained_in_context": acquired.isoformat(),
                })
            del artifact
    return {
        "status": "APPLIED" if contexts or events else "NO_RETAINED_OFFICIAL_CASH_EVENTS",
        "session_date": session.isoformat(),
        "known_by": known_by.isoformat(),
        "context_count": len(contexts),
        "files_read": files_read,
        "bytes_read": bytes_read,
        "skipped_unreadable_count": len(skipped_unreadable),
        "skipped_unreadable_files": skipped_unreadable,
        "tickers_with_cash_events": len(events),
        "events": {t: sorted(rows.values(), key=lambda r: (r["ex_date"], r["event_id"]))
                   for t, rows in sorted(events.items())},
    }


def oldest_relevant_share_anchor_date(
    runtime_root: Path | str,
    *,
    official_events: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
    known_by: datetime | None = None,
) -> date | None:
    """Oldest effective share-observation or registration date across the retained metadata universe.

    Used to bound ``retained_unadjusted_daily_closes`` to sessions after the oldest relevant
    anchor when that bound is tighter than ``DEFAULT_PRICE_WITNESS_MAX_SESSIONS``. Returns
    ``None`` when the metadata store is absent or unreadable so callers fall back to the
    session-count cap without failing.
    """
    try:
        connection = _connect_ro(Path(runtime_root) / "vn_stock.db")
    except (ShareStoreUnreadable, sqlite3.Error):
        return None
    obs_by_ticker: dict[str, date] = {}
    try:
        for ticker, updated in connection.execute("SELECT ticker, updated FROM metadata"):
            if not ticker:
                continue
            d = _as_date(updated)
            if d is not None:
                obs_by_ticker[str(ticker).upper()] = d
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    if not obs_by_ticker:
        return None

    latest_reg: dict[str, date] = {}
    if official_events and known_by is not None:
        for ticker, rows in official_events.items():
            tk = str(ticker).upper()
            for row in rows:
                if row.get("source") != "vsdc_retained_registration_prototype/v1":
                    continue
                pub = _parse_aware_timestamp(row.get("published_at"))
                if pub is None or pub > known_by:
                    continue
                pub_d = pub.astimezone(_VN_TZ).date()
                prev = latest_reg.get(tk)
                if prev is None or pub_d > prev:
                    latest_reg[tk] = pub_d

    anchors: list[date] = []
    for tk, obs_d in obs_by_ticker.items():
        reg_d = latest_reg.get(tk)
        anchors.append(reg_d if (reg_d is not None and reg_d > obs_d) else obs_d)
    return min(anchors) if anchors else None


def retained_unadjusted_daily_closes(
    evidence_roots: Iterable[Path | str],
    session_date: str,
    *,
    known_by: datetime,
    max_sessions: int = DEFAULT_PRICE_WITNESS_MAX_SESSIONS,
    earliest_relevant_date: date | str | None = None,
) -> dict[str, Any]:
    """Retained exact-session UNADJUSTED daily closes proven by same-day capture.

    Reads ``multi_source_exact_session_market_evidence.json`` files under the governed evidence
    roots one file at a time, retaining only the five fields (``close``, ``low``, ``high``,
    ``volume``, ``retrieved_at``) per ``(ticker, session)``. Bounded to sessions after
    ``earliest_relevant_date`` (plus one prior session for consecutive-day pairing) when that is
    tighter than ``max_sessions``, and otherwise capped to the latest ``max_sessions`` retained
    sessions (default 60) on or before ``session_date``. Unreadable, truncated, or malformed files
    are skipped and recorded rather than stopping valuation. Nothing is fetched.
    """
    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by is None or known_by.tzinfo is None or known_by.utcoffset() is None:
        raise ValueError("PRICE_WITNESS_KNOWN_BY_REQUIRES_TIMEZONE")
    if isinstance(max_sessions, bool) or not isinstance(max_sessions, int) or max_sessions < 1:
        raise ValueError(f"max_sessions must be a positive integer, got {max_sessions!r}")
    earliest_d = (
        earliest_relevant_date if isinstance(earliest_relevant_date, date)
        else _as_date(earliest_relevant_date)
    )

    seen_paths: set[Path] = set()
    dated_candidates: list[tuple[date, Path]] = []
    undated_candidates: list[Path] = []
    for root in evidence_roots:
        for path in sorted(Path(root).glob(_MULTI_SOURCE_MARKET_EVIDENCE_GLOB)):
            resolved_path = path.resolve()
            if resolved_path in seen_paths:
                continue
            seen_paths.add(resolved_path)
            hint = _dir_session_date_hint(path)
            if hint is not None:
                if hint > session:
                    continue
                dated_candidates.append((hint, path))
            else:
                undated_candidates.append(path)

    dated_candidates.sort(key=lambda item: (item[0], str(item[1])))
    total_candidates = len(dated_candidates) + len(undated_candidates)

    bound_policy = "LATEST_RETAINED_SESSIONS_CAP"
    selected_dated = dated_candidates
    if earliest_d is not None and dated_candidates:
        pre_idx = max((i for i, (d, _) in enumerate(dated_candidates) if d <= earliest_d), default=None)
        date_bounded = dated_candidates[pre_idx:] if pre_idx is not None else dated_candidates
        if len(date_bounded) < len(dated_candidates) and len(date_bounded) <= max_sessions:
            selected_dated = date_bounded
            bound_policy = "EARLIEST_RELEVANT_DATE_BOUND"
        else:
            selected_dated = date_bounded[-max_sessions:]
    else:
        selected_dated = dated_candidates[-max_sessions:]

    selected_paths: list[Path] = [p for _, p in selected_dated] + undated_candidates
    files_excluded_by_bound = total_candidates - len(selected_paths)

    closes: dict[str, dict[str, dict[str, Any]]] = {}
    sessions_seen: set[str] = set()
    skipped_not_same_day: set[str] = set()
    skipped_unreadable: list[dict[str, str]] = []
    files_read = 0
    bytes_read = 0

    for path in selected_paths:
        try:
            file_size = path.stat().st_size
            with path.open("r", encoding="utf-8") as fh:
                artifact = json.load(fh)
        except (OSError, ValueError) as exc:
            skipped_unreadable.append({
                "file": f"{path.parent.name}/{path.name}",
                "error": f"{type(exc).__name__}: {exc}",
            })
            continue
        files_read += 1
        bytes_read += file_size
        if not isinstance(artifact, Mapping) or not isinstance(artifact.get("records"), Mapping):
            skipped_unreadable.append({
                "file": f"{path.parent.name}/{path.name}",
                "error": "MALFORMED_STRUCTURE:expected mapping with records mapping",
            })
            del artifact
            continue
        for ticker, rec in artifact["records"].items():
            if not ticker or not isinstance(rec, Mapping):
                continue
            t = str(ticker).strip().upper()
            observations = rec.get("observations")
            if not isinstance(observations, (list, tuple)):
                continue
            dnse = next(
                (o for o in observations
                 if isinstance(o, Mapping) and o.get("source") == "DNSE"
                 and o.get("status") == "EXACT_SESSION_OBSERVED"),
                None,
            )
            if dnse is None:
                continue
            obs_date = _as_date(dnse.get("observed_session"))
            if obs_date is None or obs_date > session:
                continue
            retrieved = _parse_aware_timestamp(dnse.get("retrieved_at"))
            if retrieved is None or retrieved > known_by:
                continue
            if retrieved.astimezone(_VN_TZ).date() != obs_date:
                skipped_not_same_day.add(obs_date.isoformat())
                continue
            norm = dnse.get("normalized") or dnse.get("native") or {}
            if not isinstance(norm, Mapping):
                continue
            close = norm.get("close_vnd") if "close_vnd" in norm else norm.get("close")
            low = norm.get("low_vnd") if "low_vnd" in norm else norm.get("low")
            high = norm.get("high_vnd") if "high_vnd" in norm else norm.get("high")
            volume = norm.get("volume")
            if (isinstance(close, bool) or not isinstance(close, (int, float)) or close <= 0
                    or isinstance(volume, bool) or not isinstance(volume, (int, float)) or volume <= 0):
                continue
            obs_iso = obs_date.isoformat()
            sessions_seen.add(obs_iso)
            closes.setdefault(t, {})[obs_iso] = {
                "close": float(close),
                "low": float(low) if (not isinstance(low, bool) and isinstance(low, (int, float)) and low > 0) else None,
                "high": float(high) if (not isinstance(high, bool) and isinstance(high, (int, float)) and high > 0) else None,
                "volume": float(volume),
                "retrieved_at": retrieved.isoformat(),
            }
        del artifact

    return {
        "status": "APPLIED" if closes else "NO_RETAINED_UNADJUSTED_DAILY_CLOSES",
        "session_date": session.isoformat(),
        "known_by": known_by.isoformat(),
        "unadjusted_proof": "SAME_VN_SESSION_DATE_RETRIEVAL_TIMESTAMP",
        "sessions_retained": sorted(sessions_seen),
        "skipped_non_same_day_sessions": sorted(skipped_not_same_day - sessions_seen),
        "files_read": files_read,
        "bytes_read": bytes_read,
        "skipped_unreadable_count": len(skipped_unreadable),
        "skipped_unreadable_files": skipped_unreadable,
        "window_bound": {
            "policy": bound_policy,
            "max_sessions": max_sessions,
            "earliest_relevant_date": earliest_d.isoformat() if earliest_d is not None else None,
            "candidates_found": total_candidates,
            "files_selected": len(selected_paths),
            "files_excluded_by_bound": files_excluded_by_bound,
        },
        "tickers_covered": len(closes),
        "closes": closes,
    }


def _registration_conflict(record: Mapping[str, Any], witness: Mapping[str, Any], *,
                           session: str, known_by: datetime | None) -> dict[str, Any] | None:
    """A dated registered total cannot cover a larger later circulating count.

    Registration above circulating shares can reflect treasury/listing differences;
    that direction never invalidates a registration here. The witness only withholds
    a contradictory denominator, never supplies the replacement share count.
    """
    if witness.get("field") not in {field for field, _semantic in _EXCHANGE_SHARE_FIELDS}:
        return None
    registered, circulating = _exchange_count(record.get("shares_after")), _exchange_count(witness.get("value"))
    if registered is None or circulating is None or circulating <= registered:
        return None
    try:
        published = datetime.fromisoformat(str(record.get("published_at")))
        witnessed = datetime.fromisoformat(str(witness.get("known_at")).replace("Z", "+00:00"))
    except ValueError:
        return None
    if (known_by is None or published.tzinfo is None or witnessed.tzinfo is None
            or witnessed <= published or witnessed > known_by
            or witnessed.astimezone(timezone(timedelta(hours=7))).date() > _as_date(session)):
        return None
    gap = (circulating - registered) / registered
    if gap < EXCHANGE_SHARE_DISAGREEMENT_TOLERANCE:
        return None
    return {**witness, "relative_gap": round(gap, 6), "temporally_relevant": True,
            "used_as_share_count": False,
            "reason": "VSDC_REGISTERED_COUNT_BELOW_LATER_EXCHANGE_CIRCULATING_COUNT"}


_CAPITAL_ISSUE_REASON = re.compile(r"cổ tức bằng cổ phiếu|nguồn vốn chủ sở hữu|cổ phiếu thưởng", re.I)
_RIGHTS_REASON = re.compile(r"chào bán|quyền mua", re.I)


def _registers_only_free_shares(record: Mapping[str, Any]) -> bool:
    """The notice prints a bonus or stock-dividend reason and nothing about an offering."""
    text = str(record.get("reason_text") or "")
    return (record.get("change_direction") == "INCREASE"
            and bool(_CAPITAL_ISSUE_REASON.search(text)) and not _RIGHTS_REASON.search(text))


def _pending_rights_after_registration(
    rows: Sequence[Mapping[str, Any]], record: Mapping[str, Any], *,
    pub_date: date, session_on: date,
) -> list[dict[str, Any]]:
    """Rights gone ex together with a bonus/stock dividend that a registration does not include.

    ABB 2026-12: bonus and rights went ex on 03/12; the 18/12 registration prints only the bonus.
    The price is ex both, so that count must not end the rights event. Proven only when the notice
    itself prints a free-share reason, the official index dates both events on the same day, and no
    other registration was published since then. ``rows`` are already limited to the session's
    ``known_by`` by their retained loaders. Never yields a share count.
    """
    if not _registers_only_free_shares(record):
        return []
    dated: dict[str, set[date]] = {"RIGHTS": set(), "FREE": set()}
    sources: dict[date, list[Any]] = {}
    for row in rows:
        if not isinstance(row, Mapping) or row.get("source") == "vsdc_retained_registration_prototype/v1":
            continue
        notice = row.get("notice")
        ex_date = _as_date(row.get("ex_date"))
        if ex_date is None and isinstance(notice, Mapping):
            ex_date = _as_date(notice.get("record_date"))
        if ex_date is None or ex_date > min(pub_date, session_on):
            continue
        kind = str(row.get("event_type") or "").upper()
        if kind in {"RIGHTS", "RIGHTS_ISSUE"}:
            dated["RIGHTS"].add(ex_date)
        elif kind in {"BONUS", "BONUS_SHARES", "STOCK_DIVIDEND"}:
            dated["FREE"].add(ex_date)
        else:
            continue
        sources.setdefault(ex_date, []).append(row.get("event_id"))
    hits = []
    for day in sorted(dated["RIGHTS"] & dated["FREE"]):
        others = [row for row in rows if isinstance(row, Mapping)
                  and row.get("source") == "vsdc_retained_registration_prototype/v1"
                  and row.get("content_sha256") != record.get("content_sha256")
                  and (_as_date(str(row.get("published_at"))[:10]) or date.min) > day]
        if others:
            continue
        hits.append({"event_date": day.isoformat(), "registration_date": pub_date.isoformat(),
                     "registration_reason": record.get("reason_text"),
                     "registration_url": record.get("source_url"),
                     "event_ids": sorted({str(i) for i in sources[day] if i})[:4],
                     "used_as_share_count": False})
    return hits


def _post_registration_share_events(events: Iterable[Mapping[str, Any]], *,
                                    pub_date: date, session_on: date) -> list[dict[str, Any]]:
    """Share-changing events whose ex-date falls strictly after registration publication and on/before session."""
    matched: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for event in events:
        if event.get("event_class") == "not_share_changing":
            continue
        exright = event.get("exright_date")
        if exright is None or not (pub_date < exright <= session_on):
            continue
        code = str(event.get("event_code") or "SHARE_EVENT")
        event_id = str(event.get("event_id") or "")
        dedup_key = (exright.isoformat(), code, event_id)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        matched.append({
            "event_code": code,
            "event_id": event.get("event_id"),
            "source": event.get("source"),
            "exright_date": exright,
        })
    matched.sort(key=lambda e: (e["exright_date"].isoformat(), e["event_code"], str(e.get("event_id") or "")))
    return matched


def _unlisted_share_class_warning(record: Mapping[str, Any], witness: Mapping[str, Any], *,
                                  provider_value: Any, session: str,
                                  known_by: datetime | None) -> dict[str, Any] | None:
    """Flag registered total > exchange listing volume (>=1%) when provider equals listing volume exactly.

    Example: MSN (74.58M unlisted preferred/CDPS) and VPL (84.15M unlisted private placement).
    Distinguishes MBB (rights shares awaiting listing), where provider count equals the registered
    total rather than the lower listing volume. Keeps value visible; marks share-based metrics
    observe-only and not screen-eligible.
    """
    registered = _exchange_count(record.get("shares_after"))
    listing = _exchange_count(witness.get("listing_registration_volume"))
    if provider_value is None or isinstance(provider_value, bool):
        return None
    try:
        prov_num = float(provider_value)
    except (TypeError, ValueError):
        return None
    provider = _exchange_count(int(prov_num)) if prov_num > 0 and prov_num == int(prov_num) else None
    if (registered is None or listing is None or provider is None
            or registered <= listing or provider != listing):
        return None
    gap = (registered - listing) / listing
    if gap < EXCHANGE_SHARE_DISAGREEMENT_TOLERANCE:
        return None
    if witness.get("known_at") is not None:
        witnessed = _parse_aware_timestamp(witness.get("known_at"))
        session_on = _as_date(session)
        if (witnessed is None or session_on is None
                or (known_by is not None and witnessed > known_by)
                or witnessed.astimezone(_VN_TZ).date() > session_on):
            return None
    return {
        "registered_shares": registered,
        "listing_registration_volume": listing,
        "provider_observed_shares": provider,
        "relative_gap": round(gap, 6),
        "exchange_source": witness.get("source"),
        "known_at": witness.get("known_at"),
        "used_as_share_count": False,
        "reason": UNLISTED_SHARE_CLASS_OBSERVE_ONLY,
    }


def _consecutive_trading_sessions(prev_day: date, curr_day: date,
                                  cal_idx: Mapping[str, int] | None) -> bool:
    if cal_idx is not None:
        p_iso, c_iso = prev_day.isoformat(), curr_day.isoformat()
        return p_iso in cal_idx and c_iso in cal_idx and cal_idx[c_iso] == cal_idx[p_iso] + 1
    delta = (curr_day - prev_day).days
    return delta == 1 or (prev_day.weekday() == 4 and delta == 3)


def _price_gap_witness(
    ticker: str,
    bars: Mapping[str, Mapping[str, Any]] | None,
    *,
    anchor_date: date,
    session_on: date,
    known_by: datetime,
    raw_exchange: str | None,
    cash_ex_dates: set[date],
    share_ex_dates: set[date],
    suspended_dates: set[date],
    cal_idx: Mapping[str, int] | None,
    transfers: tuple[Any, ...] | None = None,
    reviewed_cash_ex_dates: frozenset[date] | set[date] = frozenset(),
) -> dict[str, Any] | None:
    """Detect an unexplained one-session ex-right price move beyond the venue's daily band.

    Only uses retained exact-session UNADJUSTED closes proven by same-day retrieval timestamp
    (``retrieved_vn_date == session`` and ``retrieved_at <= known_by``), on consecutive trading
    sessions with positive volume on both days (excluding first trading days, resumptions, and
    venue-transfer debuts). Respects scheduled venue transfers (HNX->HOSE) per date and UPCoM's
    VWAP reference-price rule via prior-day ``[low, high]``. An explaining cash-dividend event on
    the same session clears a downward gap unless a share-changing event also falls on that date,
    or the notice was not read and the drop exceeds ``UNREVIEWED_CASH_DIVIDEND_MAX_DROP``.
    Never yields a share count or adjustment ratio.
    """
    if not bars:
        return None
    from stocklookup_core.evidence.scheduled_venue_transfer import (
        PRE_TRANSFER, effective_exchange, normalize_exchange, scheduled_no_trading, transfer_for,
    )

    def venue_on(day_iso: str) -> str | None:
        # A master row naming the new venue must not re-label sessions before the transfer.
        transfer = transfer_for(ticker, transfers)
        if transfer is not None and transfer.state(day_iso) == PRE_TRANSFER:
            return transfer.from_exchange
        return effective_exchange(ticker, day_iso, base_exchange, transfers)

    base_exchange = normalize_exchange(raw_exchange)
    valid_bars: list[tuple[date, Mapping[str, Any]]] = []
    for day_str, bar in bars.items():
        day = _as_date(day_str)
        if day is None or day > session_on or not isinstance(bar, Mapping):
            continue
        retrieved = _parse_aware_timestamp(bar.get("retrieved_at"))
        if retrieved is None or retrieved > known_by or retrieved.astimezone(_VN_TZ).date() != day:
            continue
        close = bar.get("close")
        volume = bar.get("volume")
        if (isinstance(close, bool) or not isinstance(close, (int, float)) or close <= 0
                or isinstance(volume, bool) or not isinstance(volume, (int, float)) or volume <= 0):
            continue
        valid_bars.append((day, bar))
    valid_bars.sort(key=lambda item: item[0])
    if len(valid_bars) < 2:
        return None

    for idx in range(1, len(valid_bars)):
        prev_day, prev_bar = valid_bars[idx - 1]
        curr_day, curr_bar = valid_bars[idx]
        if not (anchor_date < curr_day <= session_on):
            continue
        if curr_bar.get("is_first_trading_day") or curr_bar.get("is_resumption"):
            continue
        if not _consecutive_trading_sessions(prev_day, curr_day, cal_idx):
            continue
        if prev_day in suspended_dates or curr_day in suspended_dates:
            continue
        prev_iso, curr_iso = prev_day.isoformat(), curr_day.isoformat()
        if scheduled_no_trading(ticker, prev_iso, transfers) or scheduled_no_trading(ticker, curr_iso, transfers):
            continue
        exch_prev = venue_on(prev_iso)
        exch_curr = venue_on(curr_iso)
        if not exch_prev or not exch_curr or exch_prev != exch_curr:
            continue
        band = VENUE_DAILY_PRICE_BAND.get(exch_curr)
        if band is None:
            continue
        c_prev = float(prev_bar["close"])
        c_curr = float(curr_bar["close"])
        low_prev = prev_bar.get("low")
        high_prev = prev_bar.get("high")
        if exch_curr == "UPCOM":
            # The reference is the previous VWAP: without that day's range the bound is unknown.
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0
                   for v in (low_prev, high_prev)):
                continue
            ref_down = min(c_prev, float(low_prev))
            ref_up = max(c_prev, float(high_prev))
        else:
            ref_down = ref_up = c_prev
        down_move = (c_curr - ref_down) / ref_down
        up_move = (c_curr - ref_up) / ref_up
        threshold = band + PRICE_BAND_WITNESS_TOLERANCE
        if down_move < -threshold:
            if curr_day in cash_ex_dates and curr_day not in share_ex_dates and (
                    curr_day in reviewed_cash_ex_dates
                    or down_move >= -UNREVIEWED_CASH_DIVIDEND_MAX_DROP):
                continue
            move_pct = (c_curr - c_prev) / c_prev * 100.0
            return {
                "prev_session": prev_iso,
                "gap_session": curr_iso,
                "prev_close": c_prev,
                "gap_close": c_curr,
                "reference_bound_price": ref_down,
                "move_pct": round(move_pct, 4),
                "bound_move_pct": round(down_move * 100.0, 4),
                "venue": exch_curr,
                "venue_band_pct": int(round(band * 100)),
                "tolerance_pct": round(PRICE_BAND_WITNESS_TOLERANCE * 100, 4),
                "direction": "DOWN",
                "unadjusted_proof": "SAME_VN_SESSION_DATE_RETRIEVAL_TIMESTAMP",
                "used_as_share_count": False,
                "inferred_share_count": None,
                "inferred_ratio": None,
            }
        if up_move > threshold:
            move_pct = (c_curr - c_prev) / c_prev * 100.0
            return {
                "prev_session": prev_iso,
                "gap_session": curr_iso,
                "prev_close": c_prev,
                "gap_close": c_curr,
                "reference_bound_price": ref_up,
                "move_pct": round(move_pct, 4),
                "bound_move_pct": round(up_move * 100.0, 4),
                "venue": exch_curr,
                "venue_band_pct": int(round(band * 100)),
                "tolerance_pct": round(PRICE_BAND_WITNESS_TOLERANCE * 100, 4),
                "direction": "UP",
                "unadjusted_proof": "SAME_VN_SESSION_DATE_RETRIEVAL_TIMESTAMP",
                "used_as_share_count": False,
                "inferred_share_count": None,
                "inferred_ratio": None,
            }
    return None


def resolve_market_wide_shares(runtime_root: Path | str, session_date: str, *,
                               official_events: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
                               exchange_observations: Mapping[str, Mapping[str, Any]] | None = None,
                               known_by: datetime | None = None,
                               daily_closes: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
                               cash_events: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
                               calendar_sessions: Sequence[str] | None = None,
                               exchanges: Mapping[str, str] | None = None,
                               venue_transfers: tuple[Any, ...] | None = None,
                               reviewed_events: Mapping[str, Sequence[Mapping[str, Any]]] | Sequence[Mapping[str, Any]] | None = None,
                               ) -> dict[str, Any]:
    """Authority counts across the retained active universe, for a stated session.

    Every count here is measured on the call. The lanes partition the universe exactly, and
    `counts_reconcile` states that as a checked fact rather than leaving the reader to add up.
    ``official_events`` (from `retained_official_share_events`) joins the retained ledger, so an
    official ex-date after the provider observation withholds the count as stale, and
    ``exchange_observations`` (from `retained_exchange_share_observations`) withholds one that a
    first-party exchange observation contradicts.
    """
    session = str(session_date).strip()
    session_on = _as_date(session)
    if not session_on:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")

    if known_by is not None and (known_by.tzinfo is None or known_by.utcoffset() is None):
        raise ValueError("OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE")
    if daily_closes is not None and known_by is None:
        raise ValueError("PRICE_WITNESS_KNOWN_BY_REQUIRED")
    if reviewed_events is not None and known_by is None:
        raise ValueError("REVIEWED_EVENTS_KNOWN_BY_REQUIRED")
    measured_at = vn_now_iso()
    try:
        store = _Store(runtime_root)
    except ShareStoreUnreadable as exc:
        return {
            "resolver_version": RESOLVER_VERSION,
            "session_date": session,
            "measured_at": measured_at,
            "status": "unresolved_error",
            "reason": str(exc),
            "active_universe_count": None,
            "counts": None,
            "tickers": {},
        }

    applied = 0
    prototype_evidence: dict[str, list[dict[str, Any]]] = {}
    registrations: dict[str, list[dict[str, Any]]] = {}
    for ticker, rows in (official_events or {}).items():
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            if row.get("source") == "vsdc_retained_registration_prototype/v1":
                if known_by is None:
                    raise ValueError("VSDC_REGISTRATION_KNOWN_BY_REQUIRED")
                published = datetime.fromisoformat(row["published_at"])
                if published.tzinfo is None or published.utcoffset() is None:
                    raise ValueError("VSDC_REGISTRATION_KNOWLEDGE_TIME_UNPROVEN")
                if published <= known_by:
                    registrations.setdefault(str(ticker).upper(), []).append(dict(row))
                continue
            if not _event_known_by(row, known_by):
                continue
            event_store = store.events
            exright = _as_date(row.get("ex_date"))
            if row.get("source") == "vsdc_retained_notice_prototype/v1":
                inference = row.get("withholding_date_inference") or {}
                if not isinstance(inference, Mapping) or inference.get("classification") != "INFERENCE" or inference.get("method") != "RECORD_DATE_ENTITLEMENT_UPPER_BOUND":
                    continue
                exright = _as_date(inference.get("date"))
                if exright is None or exright > session_on:
                    continue
                event_store = store.provider_staleness_events
                prototype_evidence.setdefault(str(ticker).upper(), []).append({
                    "notice_url": row.get("source_url"), "content_sha256": row.get("content_sha256"),
                    "retrieved_at": row.get("retrieved_at"), "withholding_date_inference": inference,
                    "used_as_share_count": False, "effective_share_count_proven": False})
            if exright is not None and exright > session_on:
                continue
            event_store.setdefault(str(ticker).upper(), []).append({
                "event_code": "OFFICIAL_" + str(row.get("event_type") or "SHARE_EVENT").upper(),
                "event_class": "share_changing",
                "exright_date": exright,
                "event_id": row.get("event_id") or row.get("source_url"),
                "source": row.get("source"),
            })
            applied += 1

    store.exchange_shares = {str(t).upper(): dict(row) for t, row in (exchange_observations or {}).items()}
    cal_idx = ({str(d): i for i, d in enumerate(sorted(set(calendar_sessions)))}
               if calendar_sessions is not None else None)
    exchange_override = {str(t).upper(): str(v) for t, v in (exchanges or {}).items() if v}
    daily_close_map = ({str(t).upper(): bars for t, bars in daily_closes.items()}
                       if daily_closes is not None else None)
    cash_by_ticker: dict[str, set[date]] = {}
    for ticker, rows in (cash_events or {}).items():
        key = str(ticker).upper()
        for row in rows:
            if not _cash_event_known_by(row, known_by):
                continue
            exd = _as_date(row.get("ex_date") or row.get("exright_date"))
            if exd is not None and exd <= session_on:
                cash_by_ticker.setdefault(key, set()).add(exd)

    reviewed_share_ex_dates: dict[str, set[date]] = {}
    reviewed_cash_ex_dates: dict[str, set[date]] = {}
    reviewed_withholding: dict[str, list[dict[str, Any]]] = {}
    reviewed_pending_rights: dict[str, list[dict[str, Any]]] = {}
    if reviewed_events is not None and known_by is not None:
        known_by_vn_date = known_by.astimezone(_VN_TZ).date()
        flat_reviewed: list[Mapping[str, Any]] = []
        if isinstance(reviewed_events, Mapping):
            for tk_rows in reviewed_events.values():
                flat_reviewed.extend(tk_rows or ())
        else:
            flat_reviewed.extend(reviewed_events)
        for row in flat_reviewed:
            if not isinstance(row, Mapping):
                continue
            tk = str(row.get("ticker") or "").strip().upper()
            ev_type = str(row.get("event_type") or "").strip().upper()
            pub_d = _as_date(row.get("published_at"))
            ex_d = _as_date(row.get("ex_date"))
            if not tk or ev_type not in REVIEWED_EVENT_TYPES or pub_d is None or ex_d is None:
                continue
            if pub_d > known_by_vn_date or ex_d > session_on:
                continue
            if ev_type == "CASH_DIVIDEND":
                cash_by_ticker.setdefault(tk, set()).add(ex_d)
                reviewed_cash_ex_dates.setdefault(tk, set()).add(ex_d)
            elif ev_type in {"STOCK_DIVIDEND", "BONUS"}:
                reviewed_share_ex_dates.setdefault(tk, set()).add(ex_d)
                reviewed_withholding.setdefault(tk, []).append(dict(row))
            elif ev_type == "RIGHTS_ISSUE":
                reviewed_share_ex_dates.setdefault(tk, set()).add(ex_d)
                status_on = _as_date(row.get("not_registered_as_of"))
                if row.get("shares_registered") is False and status_on is not None and status_on <= known_by_vn_date:
                    reviewed_pending_rights.setdefault(tk, []).append(dict(row))

    tickers: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    for t in store.universe():
        result = resolve_effective_shares(t, runtime_root, session, store=store)
        all_ticker_events = store.events.get(t, []) + store.provider_staleness_events.get(t, [])
        if t in prototype_evidence:
            result["official_share_event_evidence"] = prototype_evidence[t]
            observed = _as_date(store.metadata.get(t, (None, None))[1])
            relevant = [e for e in prototype_evidence[t] if observed is not None
                        and _as_date(e["withholding_date_inference"]["date"]) > observed]
            if result["authority"] == "provider_reported_stale" and relevant:
                result["reason"] = "vsdc_entitlement_notice_after_provider_observation:" + relevant[0]["notice_url"]
        observed = _as_date(store.metadata.get(t, (None, None))[1])
        eligible = [r for r in registrations.get(t, []) if observed is not None
                    and datetime.fromisoformat(r["published_at"]).astimezone(_VN_TZ).date() > observed]
        corroboration = None
        if not eligible and registrations.get(t) and result["value"] is None:
            # L2 2026-12-08: only where the provider count is withheld. A registration published
            # before the provider observation is still the session's registered count when the
            # latest retained registration equals, to the share, the first-party exchange row
            # known by the session (HOSE listed or outstanding volume). The exchange figure stays
            # a witness and is never the count.
            latest_all = max(r["published_at"] for r in registrations[t])
            newest = [r for r in registrations[t] if r["published_at"] == latest_all]
            witness = store.exchange_shares.get(t) or {}
            witness_on = _as_date(witness.get("known_at"))
            if (len({(r["isin"], r["shares_after"]) for r in newest}) == 1 and witness_on is not None
                    and witness_on >= datetime.fromisoformat(latest_all).astimezone(_VN_TZ).date()):
                matched = [field for field in ("value", "listing_registration_volume")
                           if witness.get(field) == newest[0]["shares_after"]]
                if matched:
                    eligible = newest
                    corroboration = {"source": witness.get("source"), "known_at": witness.get("known_at"),
                                     "matched_fields": matched, "exact_match": True,
                                     "used_as_share_count": False}

        def _ticker_price_gap(anchor_day: date | None) -> dict[str, Any] | None:
            if daily_close_map is None or anchor_day is None or known_by is None:
                return None
            bars = daily_close_map.get(t)
            if not bars:
                return None
            cash_dates = set(cash_by_ticker.get(t, ()))
            share_dates = set(reviewed_share_ex_dates.get(t, ()))
            susp_dates: set[date] = set()
            for ev in all_ticker_events:
                exd = ev.get("exright_date")
                if exd is None:
                    continue
                code = str(ev.get("event_code") or "").upper()
                if code == "DIV":
                    cash_dates.add(exd)
                elif code == "SUSP":
                    susp_dates.add(exd)
                elif ev.get("event_class") != "not_share_changing":
                    share_dates.add(exd)
            raw_exch = exchange_override.get(t) or store.metadata_exchanges.get(t)
            return _price_gap_witness(
                t, bars, anchor_date=anchor_day, session_on=session_on, known_by=known_by,
                raw_exchange=raw_exch, cash_ex_dates=cash_dates, share_ex_dates=share_dates,
                suspended_dates=susp_dates, cal_idx=cal_idx, transfers=venue_transfers,
                reviewed_cash_ex_dates=reviewed_cash_ex_dates.get(t, frozenset()),
            )

        def _matching_reviewed_withholding(anchor_day: date | None) -> list[dict[str, Any]]:
            if anchor_day is None:
                return []
            hits: list[dict[str, Any]] = []
            for r in reviewed_withholding.get(t, ()):
                ex_d = _as_date(r.get("ex_date"))
                not_reg_d = _as_date(r.get("not_registered_as_of"))
                if ex_d is None:
                    continue
                after_anchor = ex_d > anchor_day
                unregistered = (
                    r.get("shares_registered") is False
                    and not_reg_d is not None
                    and known_by is not None
                    and not_reg_d <= known_by.astimezone(_VN_TZ).date()
                    and anchor_day <= not_reg_d
                )
                if after_anchor or unregistered:
                    hits.append(r)
            hits.sort(key=lambda r: (str(r.get("ex_date") or ""), str(r.get("event_type") or "")))
            return hits

        def _matching_reviewed_pending_rights(anchor_day: date | None, *,
                                              registration: bool = True) -> list[dict[str, Any]]:
            # Only a newer official registration ends "pending"; a refreshed provider count does not.
            if anchor_day is None:
                return []
            hits: list[dict[str, Any]] = []
            for r in reviewed_pending_rights.get(t, ()):
                not_reg_d = _as_date(r.get("not_registered_as_of"))
                if not_reg_d is not None and (not registration or anchor_day <= not_reg_d):
                    hits.append(r)
            hits.sort(key=lambda r: (str(r.get("ex_date") or ""), str(r.get("published_at") or "")))
            return hits

        if eligible and result["authority"] != "qualified_official":
            latest = max(r["published_at"] for r in eligible)
            candidates = [r for r in eligible if r["published_at"] == latest]
            if len({(r["isin"], r["shares_after"]) for r in candidates}) != 1:
                raise ValueError("VSDC_REGISTRATION_CONFLICTING_COUNTS")
            record = candidates[0]
            pub_date = datetime.fromisoformat(record["published_at"]).astimezone(_VN_TZ).date()
            result = _result(t, session, "official_registered_shares", value=record["shares_after"],
                             status="dated_official_registration", share_concept="ISSUED_SHARES",
                             unit="shares", source="vsdc_retained_registration_prototype/v1",
                             observation_date=record["published_at"],
                             provider_observation_date=observed.isoformat() if observed else None,
                             isin=record["isin"], official_registration_evidence=record,
                             freshness_proof="DATED_REGISTERED_COUNT_NOT_CURRENT_OUTSTANDING_CONTINUITY",
                             **({"exchange_registration_corroboration": corroboration} if corroboration else {}))
            later_events = _post_registration_share_events(
                all_ticker_events, pub_date=pub_date, session_on=session_on,
            )
            reviewed_hits = _matching_reviewed_withholding(pub_date)
            for rh in reviewed_hits:
                later_events.append({
                    "event_code": "REVIEWED_" + str(rh["event_type"]).upper(),
                    "event_id": rh.get("source_url"),
                    "source": REVIEWED_EXCHANGE_EVENTS_CONTRACT,
                    "exright_date": _as_date(rh["ex_date"]),
                })
            later_events.sort(key=lambda e: (e["exright_date"].isoformat(), e["event_code"], str(e.get("event_id") or "")))
            if later_events:
                first = later_events[0]
                event_label = first.get("event_id") or first["event_code"]
                result.update(
                    value=None,
                    status="registration_invalidated_by_share_event",
                    reason=(
                        f"{REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX}:{first['event_code']}"
                        f":event={event_label}:ex_date={first['exright_date'].isoformat()}"
                        f":registration_date={pub_date.isoformat()}"
                    ),
                    registered_observed_value=record["shares_after"],
                    provider_observed_value=store.metadata.get(t, (None, None))[0],
                    post_registration_share_events=[
                        {
                            "event_code": ev["event_code"],
                            "event_id": ev.get("event_id"),
                            "source": ev.get("source"),
                            "ex_date": ev["exright_date"].isoformat(),
                            "registration_date": pub_date.isoformat(),
                        }
                        for ev in later_events
                    ],
                )
                if reviewed_hits:
                    result["reviewed_ex_right_event_evidence"] = [
                        _reviewed_event_evidence_entry(rh) for rh in reviewed_hits
                    ]
            else:
                conflict = _registration_conflict(record, store.exchange_shares.get(t) or {},
                                                  session=session, known_by=known_by)
                if conflict is not None:
                    result.update(value=None, status="share_count_conflict",
                                  reason=conflict["reason"], registered_observed_value=record["shares_after"],
                                  provider_observed_value=store.metadata.get(t, (None, None))[0],
                                  exchange_share_observation=conflict)
                else:
                    gap = _ticker_price_gap(pub_date)
                    if gap is not None:
                        result.update(
                            value=None,
                            status="registration_unproven_after_price_gap",
                            reason=(
                                f"{PRICE_GAP_SHARE_UNPROVEN_PREFIX}:session={gap['gap_session']}"
                                f":registration_date={pub_date.isoformat()}:exchange={gap['venue']}"
                                f":move_pct={gap['move_pct']:.2f}:band_pct={gap['venue_band_pct']}"
                            ),
                            registered_observed_value=record["shares_after"],
                            provider_observed_value=store.metadata.get(t, (None, None))[0],
                            price_witness_evidence=gap,
                        )
                    else:
                        unlisted = _unlisted_share_class_warning(
                            record, store.exchange_shares.get(t) or {},
                            provider_value=store.metadata.get(t, (None, None))[0],
                            session=session, known_by=known_by,
                        )
                        if unlisted is not None:
                            result.update(
                                status="dated_official_registration_unlisted_class_observe_only",
                                reason=UNLISTED_SHARE_CLASS_OBSERVE_ONLY,
                                screen_eligible=False,
                                observe_only_reasons=[UNLISTED_SHARE_CLASS_OBSERVE_ONLY],
                                unlisted_share_class_evidence=unlisted,
                            )
                        pending = _pending_rights_after_registration(
                            (official_events or {}).get(t, ()), record, pub_date=pub_date,
                            session_on=session_on,
                        )
                        if pending:
                            result["screen_eligible"] = False
                            result.setdefault("observe_only_reasons", []).append(REGISTRATION_EXCLUDES_PENDING_RIGHTS)
                            result["pending_rights_registration_evidence"] = pending
                            if result["status"] == "dated_official_registration":
                                result["status"] = "dated_official_registration_pending_rights_observe_only"
                                result["reason"] = REGISTRATION_EXCLUDES_PENDING_RIGHTS
                        rights_hits = _matching_reviewed_pending_rights(pub_date)
                        if rights_hits:
                            existing_observe = list(result.get("observe_only_reasons") or [])
                            if PENDING_RIGHTS_OBSERVE_ONLY not in existing_observe:
                                existing_observe.append(PENDING_RIGHTS_OBSERVE_ONLY)
                            result["screen_eligible"] = False
                            result["observe_only_reasons"] = existing_observe
                            result["reviewed_ex_right_event_evidence"] = [
                                _reviewed_event_evidence_entry(rh) for rh in rights_hits
                            ]
                            if result["status"] == "dated_official_registration":
                                result["status"] = "dated_official_registration_pending_rights_observe_only"
                                result["reason"] = PENDING_RIGHTS_OBSERVE_ONLY
        elif result["value"] is not None and result["authority"] in {"provider_reported_lagged", "provider_reported_current"}:
            reviewed_hits = _matching_reviewed_withholding(observed)
            if reviewed_hits:
                first_rh = reviewed_hits[0]
                ev_code = "REVIEWED_" + str(first_rh["event_type"]).upper()
                event_label = first_rh.get("source_url") or ev_code
                result.update(
                    authority="provider_reported_stale",
                    value=None,
                    status="provider_reported_stale",
                    reason=(
                        f"{REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX}:{ev_code}"
                        f":event={event_label}:ex_date={first_rh['ex_date']}"
                        f":observation_date={observed.isoformat()}"
                    ),
                    reviewed_ex_right_event_evidence=[
                        _reviewed_event_evidence_entry(rh) for rh in reviewed_hits
                    ],
                )
            else:
                gap = _ticker_price_gap(observed)
                if gap is not None:
                    result.update(
                        authority="provider_reported_stale",
                        value=None,
                        status="provider_reported_stale",
                        reason=(
                            f"{PRICE_GAP_SHARE_UNPROVEN_PREFIX}:session={gap['gap_session']}"
                            f":observation_date={observed.isoformat()}:exchange={gap['venue']}"
                            f":move_pct={gap['move_pct']:.2f}:band_pct={gap['venue_band_pct']}"
                        ),
                        price_witness_evidence=gap,
                    )
                else:
                    rights_hits = _matching_reviewed_pending_rights(observed, registration=False)
                    if rights_hits:
                        existing_observe = list(result.get("observe_only_reasons") or [])
                        if PENDING_RIGHTS_OBSERVE_ONLY not in existing_observe:
                            existing_observe.append(PENDING_RIGHTS_OBSERVE_ONLY)
                        result["screen_eligible"] = False
                        result["observe_only_reasons"] = existing_observe
                        result["reviewed_ex_right_event_evidence"] = [
                            _reviewed_event_evidence_entry(rh) for rh in rights_hits
                        ]
        elif result["value"] is not None and result["authority"] == "qualified_official":
            anchor_day = _as_date(result.get("official_anchor_effective_date"))
            reviewed_hits = _matching_reviewed_withholding(anchor_day)
            if reviewed_hits:
                first_rh = reviewed_hits[0]
                ev_code = "REVIEWED_" + str(first_rh["event_type"]).upper()
                event_label = first_rh.get("source_url") or ev_code
                result.update(
                    authority="provider_reported_stale",
                    value=None,
                    status="provider_reported_stale",
                    reason=(
                        f"{REGISTRATION_INVALIDATED_BY_SHARE_EVENT_PREFIX}:{ev_code}"
                        f":event={event_label}:ex_date={first_rh['ex_date']}"
                        f":anchor_date={anchor_day.isoformat()}"
                    ),
                    reviewed_ex_right_event_evidence=[
                        _reviewed_event_evidence_entry(rh) for rh in reviewed_hits
                    ],
                )
            else:
                rights_hits = _matching_reviewed_pending_rights(anchor_day)
                if rights_hits:
                    existing_observe = list(result.get("observe_only_reasons") or [])
                    if PENDING_RIGHTS_OBSERVE_ONLY not in existing_observe:
                        existing_observe.append(PENDING_RIGHTS_OBSERVE_ONLY)
                    result["screen_eligible"] = False
                    result["observe_only_reasons"] = existing_observe
                    result["reviewed_ex_right_event_evidence"] = [
                        _reviewed_event_evidence_entry(rh) for rh in rights_hits
                    ]
        tickers[t] = result
        authority = str(result["authority"])
        counts[authority] = counts.get(authority, 0) + 1

    universe = len(tickers)
    values_present = sum(1 for r in tickers.values() if r["value"] is not None)
    return {
        "resolver_version": RESOLVER_VERSION,
        "session_date": session,
        "measured_at": measured_at,
        "status": "measured",
        "source": "vn_stock.db:metadata + data/official-evidence/share_basis_citations.jsonl",
        "active_universe_count": universe,
        "counts": dict(sorted(counts.items())),
        "usable_share_value_count": values_present,
        "counts_reconcile": sum(counts.values()) == universe,
        "official_anchors_retained": len(store.anchors),
        "ledger_tickers_covered": len(store.events),
        **({"known_by": known_by.isoformat()} if known_by is not None else {}),
        "official_share_events_applied": applied,
        "exchange_share_witnesses": len(store.exchange_shares),
        "tickers": tickers,
    }
