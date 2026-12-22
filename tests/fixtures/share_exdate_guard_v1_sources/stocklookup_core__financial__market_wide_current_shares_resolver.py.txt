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
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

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


class ShareStoreUnreadable(RuntimeError):
    """The retained store could not be read. Never reported as an absent observation."""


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
        self.events: dict[str, list[dict[str, Any]]] = {}
        self.provider_staleness_events: dict[str, list[dict[str, Any]]] = {}
        self.ledger_coverage: dict[str, str] = {}
        self.exchange_shares: dict[str, dict[str, Any]] = {}

        connection = _connect_ro(self.runtime_root / "vn_stock.db")
        try:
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
                })
                self.ledger_coverage[key] = str(coverage or "unknown")
        except sqlite3.Error as exc:
            raise ShareStoreUnreadable(f"vn_stock.db unreadable: {exc}") from None
        finally:
            connection.close()

    def universe(self) -> list[str]:
        return sorted(self.metadata)


def retained_official_share_events(evidence_roots: Iterable[Path | str], session_date: str, *,
                                   known_by: datetime, vsdc_hose_events_enabled: bool = False) -> dict[str, Any]:
    """Share-changing official events already retained and known by the session.

    Reads every retained ``current_official_event_context/v1`` artifact under the governed
    evidence roots whose research session is on or before ``session_date`` and whose real source
    observation timestamps are available by the explicit ``known_by`` cutoff. Keeps stock
    dividend, bonus and rights events whose ex-date is officially qualified and falls on or before
    the session, plus undated events whose freshness cannot be verified. A later qualified
    ex-date has not changed the count at the session. Nothing is fetched.
    An unreadable context is raised, never skipped: silently resolving without it is the failure
    this exists to close.
    """
    session = _as_date(session_date)
    if session is None:
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")
    if known_by.tzinfo is None or known_by.utcoffset() is None:
        raise ValueError("OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE")
    evidence_roots = tuple(evidence_roots)
    diagnostics = []
    contexts: dict[str, str] = {}
    events: dict[str, dict[str, dict[str, Any]]] = {}
    for root in evidence_roots:
        for path in sorted(Path(root).glob(_OFFICIAL_EVENT_CONTEXT_GLOB)):
            try:
                artifact = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise ShareStoreUnreadable(f"official event context unreadable: {path.parent.name}: {exc}") from None
            if not isinstance(artifact, dict) or artifact.get("contract_version") != _OFFICIAL_EVENT_CONTEXT_CONTRACT:
                continue
            acquired = _as_date(artifact.get("research_session"))
            identity = str(artifact.get("artifact_identity") or "")
            if acquired is None or acquired > session or not identity or identity in contexts:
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
    return {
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


def _event_verdict(events: Iterable[Mapping[str, Any]], observed_on: date) -> dict[str, Any]:
    """Position the retained events against the observation date.

    Only an ex-right date positions a share-changing event; a record, issue, payment or
    listing date never substitutes for one, so an event missing it makes the observation's
    freshness unverifiable rather than either fresh or stale.
    """
    after: list[str] = []
    undated: list[str] = []
    for event in events:
        if event["event_class"] == "not_share_changing":
            continue
        exright = event["exright_date"]
        if exright is None:
            undated.append(event["event_code"])
        elif exright > observed_on:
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

    verdict = _event_verdict(events, observed_on)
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


def resolve_market_wide_shares(runtime_root: Path | str, session_date: str, *,
                               official_events: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
                               exchange_observations: Mapping[str, Mapping[str, Any]] | None = None,
                               known_by: datetime | None = None,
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
    if not _as_date(session):
        raise ValueError(f"session_date must be an ISO date, got {session_date!r}")

    if known_by is not None and (known_by.tzinfo is None or known_by.utcoffset() is None):
        raise ValueError("OFFICIAL_EVENT_KNOWN_BY_REQUIRES_TIMEZONE")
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
            if row.get("source") == "vsdc_retained_registration_prototype/v1":
                if known_by is None:
                    raise ValueError("VSDC_REGISTRATION_KNOWN_BY_REQUIRED")
                published = datetime.fromisoformat(row["published_at"])
                if published.tzinfo is None or published.utcoffset() is None:
                    raise ValueError("VSDC_REGISTRATION_KNOWLEDGE_TIME_UNPROVEN")
                if published <= known_by:
                    registrations.setdefault(str(ticker).upper(), []).append(dict(row))
                continue
            event_store = store.events
            exright = _as_date(row.get("ex_date"))
            if row.get("source") == "vsdc_retained_notice_prototype/v1":
                inference = row.get("withholding_date_inference") or {}
                if inference.get("classification") != "INFERENCE" or inference.get("method") != "RECORD_DATE_ENTITLEMENT_UPPER_BOUND":
                    continue
                exright = _as_date(inference.get("date"))
                if exright is None or exright > _as_date(session):
                    continue
                event_store = store.provider_staleness_events
                prototype_evidence.setdefault(str(ticker).upper(), []).append({
                    "notice_url": row.get("source_url"), "content_sha256": row.get("content_sha256"),
                    "retrieved_at": row.get("retrieved_at"), "withholding_date_inference": inference,
                    "used_as_share_count": False, "effective_share_count_proven": False})
            if exright is not None and exright > _as_date(session):
                continue
            event_store.setdefault(str(ticker).upper(), []).append({
                "event_code": "OFFICIAL_" + str(row.get("event_type") or "SHARE_EVENT").upper(),
                "event_class": "share_changing",
                "exright_date": exright,
            })
            applied += 1

    store.exchange_shares = {str(t).upper(): dict(row) for t, row in (exchange_observations or {}).items()}

    tickers: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    for t in store.universe():
        result = resolve_effective_shares(t, runtime_root, session, store=store)
        if t in prototype_evidence:
            result["official_share_event_evidence"] = prototype_evidence[t]
            observed = _as_date(store.metadata.get(t, (None, None))[1])
            relevant = [e for e in prototype_evidence[t] if observed is not None
                        and _as_date(e["withholding_date_inference"]["date"]) > observed]
            if result["authority"] == "provider_reported_stale" and relevant:
                result["reason"] = "vsdc_entitlement_notice_after_provider_observation:" + relevant[0]["notice_url"]
        observed = _as_date(store.metadata.get(t, (None, None))[1])
        eligible = [r for r in registrations.get(t, []) if observed is not None
                    and datetime.fromisoformat(r["published_at"]).date() > observed]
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
                    and witness_on >= datetime.fromisoformat(latest_all).date()):
                matched = [field for field in ("value", "listing_registration_volume")
                           if witness.get(field) == newest[0]["shares_after"]]
                if matched:
                    eligible = newest
                    corroboration = {"source": witness.get("source"), "known_at": witness.get("known_at"),
                                     "matched_fields": matched, "exact_match": True,
                                     "used_as_share_count": False}
        if eligible and result["authority"] != "qualified_official":
            latest = max(r["published_at"] for r in eligible)
            candidates = [r for r in eligible if r["published_at"] == latest]
            if len({(r["isin"], r["shares_after"]) for r in candidates}) != 1:
                raise ValueError("VSDC_REGISTRATION_CONFLICTING_COUNTS")
            record = candidates[0]
            result = _result(t, session, "official_registered_shares", value=record["shares_after"],
                             status="dated_official_registration", share_concept="ISSUED_SHARES",
                             unit="shares", source="vsdc_retained_registration_prototype/v1",
                             observation_date=record["published_at"],
                             provider_observation_date=observed.isoformat() if observed else None,
                             isin=record["isin"], official_registration_evidence=record,
                             freshness_proof="DATED_REGISTERED_COUNT_NOT_CURRENT_OUTSTANDING_CONTINUITY",
                             **({"exchange_registration_corroboration": corroboration} if corroboration else {}))
            conflict = _registration_conflict(record, store.exchange_shares.get(t) or {},
                                              session=session, known_by=known_by)
            if conflict is not None:
                result.update(value=None, status="share_count_conflict",
                              reason=conflict["reason"], registered_observed_value=record["shares_after"],
                              provider_observed_value=store.metadata.get(t, (None, None))[0],
                              exchange_share_observation=conflict)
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
