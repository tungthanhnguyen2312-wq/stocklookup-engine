"""LOCAL-only per-metric valuation index for the private Owner Dashboard (L1_PRIVATE_LOCAL_VALUATION_20261208).

Root cause fixed here: the private surface used to read valuation numbers only from the runtime
``investment_decision_workspace.json``, which ``investment_decision_workspace_projection`` already
projects to ``PUBLIC_DASHBOARD`` at build time, so every provider-research value arrived stripped.

This module instead streams the retained, pre-redaction evaluated valuation context
(``financial-analysis-product-v2-<session>/current_research_valuation_context_artifact.json``)
with the bounded ``ObjectStream`` reader, applies
``project_surface(..., surface="LOCAL", rights=...)`` per method (fail-closed rights), and keeps
only engine-computed values whose status is ``RESEARCH_USABLE``. No metric is recomputed, no
score/rank/composite is produced, and the public surface is untouched.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any, Mapping

from stocklookup_core.acquisition.artifact_io import atomic_write_file
from stocklookup_core.evidence.artifact_stream import ObjectStream
from stocklookup_core.valuation.provider_research_valuation import load_rights, project_surface

CONTRACT_VERSION = "private_local_valuation_index/v1"
SURFACE = "LOCAL"
SOURCE_CONTRACT = "current_research_valuation_context/v1"
SOURCE_DIR_TEMPLATE = "financial-analysis-product-v2-{nodash}"
SOURCE_FILE = "current_research_valuation_context_artifact.json"
USABLE = "RESEARCH_USABLE"
PERIOD_TOO_OLD = "REPORTING_PERIOD_OLDER_THAN_TWO_QUARTERS"
MAX_PERIOD_AGE_DAYS = 200

# Display column -> engine method ids in preference order (first RESEARCH_USABLE wins).
COLUMNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pe_ttm", ("P/E_TTM",)),
    ("pb", ("P/B", "P/B_CURRENT_RESEARCH")),
    ("eps_ttm", ("EPS_TTM_PROXY_CURRENT_SHARES",)),
    ("bvps", ("BVPS",)),
    ("roe_ttm", ("ROE_TTM",)),
    ("roa_ttm", ("ROA_TTM",)),
    ("ev_sales", ("EV/Sales",)),
)
COLUMN_KEYS = tuple(name for name, _ in COLUMNS)

PB_METHODS = frozenset({"P/B", "P/B_CURRENT_RESEARCH"})
PB_BASIS_PARENT = "PARENT_EQUITY_EXCLUDES_NCI"
PB_BASIS_TOTAL = "TOTAL_EQUITY_INCLUDES_NCI"
PB_BASIS_UNLABELED = "EQUITY_BASIS_UNLABELED"

PE_EPS_BASIS_INCONSISTENT = "PE_EPS_TTM_BASIS_INCONSISTENT_DO_NOT_PAIR"
SHARE_COUNT_CONFLICT_UNRESOLVED = "SHARE_COUNT_CONFLICT_UNRESOLVED_OBSERVE_ONLY"
# Columns whose value depends on the share count (price x shares or per-share figures).
SHARE_BASED_COLUMNS = frozenset({"pe_ttm", "pb", "eps_ttm", "bvps", "ev_sales"})
# Explicit review holds for share-count conflicts the engine does not yet flag. Values stay
# visible for observation but are never screen-eligible. Remove an entry only when the share
# count is resolved (L2); never add one to hide an inconvenient value.
#
# L2 2026-12-08 resolved PNJ (hold removed): 511,721,959 shares equals the HOSE 2026-12-08
# outstanding volume; VSDC 2026-05-26 and HOSE list 511,891,518 registered after the 1:2 bonus
# issue (+170,572,852). The ~275M figure came from summing quarterly basic EPS printed on
# different bases (Q4/2025-Q1/2026 before the bonus issue), not from a share count.
UNRESOLVED_SHARE_COUNT_REVIEW: dict[str, str] = {}

PRICE_BASIS_UNPROVEN = "PRICE_BASIS_UNPROVEN_OBSERVE_ONLY"
# Columns whose value uses the session price (EPS/BVPS/ROE/ROA do not).
PRICE_BASED_COLUMNS = frozenset({"pe_ttm", "pb", "ev_sales"})
# Explicit price-basis review, separate from share counts: resolving a share-count conflict
# never resolves the price. Values stay visible; price-based columns are never screen-eligible.
# Remove an entry only when independent price correctness is proven.
UNRESOLVED_PRICE_BASIS_REVIEW: dict[str, str] = {
    "PNJ": ("Session price 11,100 VND is arithmetically coherent on retained inputs, but independent "
            "price correctness remains unproven (DAILY_PIT_RELIABILITY_CLOSEOUT_20261202); the L2 "
            "share-count resolution does not prove the price basis."),
}


def source_path(retained_evidence_root: Path, session: str) -> Path:
    nodash = session.replace("-", "")
    return (Path(retained_evidence_root) / "operations-review"
            / SOURCE_DIR_TEMPLATE.format(nodash=nodash) / SOURCE_FILE)


def _skip(parser: ObjectStream) -> None:
    """Skip one JSON value without materializing large objects (nested member walk)."""
    if parser.peek() == "{":
        for _ in parser.members():
            _skip(parser)
    else:
        parser.value()


def _codes(items: Any) -> list[str]:
    out: list[str] = []
    for item in items or []:
        code = item.get("code") if isinstance(item, Mapping) else item
        if isinstance(code, str) and code and code not in out:
            out.append(code)
    return out


_ANNUAL = re.compile(r"^\d{4}$")


def _period_key(cell: Mapping[str, Any]) -> str:
    """Sortable fiscal period end: explicit period_end, else a bare fiscal year as YYYY-12-31."""
    end = cell.get("period_end")
    if isinstance(end, str) and end:
        return end
    reported = cell.get("reporting_period")
    if isinstance(reported, str) and _ANNUAL.match(reported):
        return f"{reported}-12-31"
    return ""


def _cell(method_id: str, item: Mapping[str, Any]) -> dict[str, Any]:
    consistency = item.get("valuation_consistency") if isinstance(item.get("valuation_consistency"), Mapping) else {}
    value = item.get("value")
    usable = item.get("status") == USABLE and isinstance(value, (int, float)) and not isinstance(value, bool)
    period_basis = item.get("period_basis")
    cell: dict[str, Any] = {
        "value": float(value) if usable else None,
        "status": item.get("status"),
        "method": method_id,
        # Engine records carry provenance under different keys by method family; read, never infer.
        "tier": item.get("tier") or item.get("evidence_tier"),
        "provider": item.get("provider") or item.get("ttm_provider"),
        "label": item.get("display_label"),
        "calculation_basis": item.get("calculation_basis") or item.get("formula"),
        "statement_scope": item.get("statement_scope"),
        "earnings_attribution": item.get("earnings_attribution"),
        "period_end": item.get("period_end"),
        "reporting_period": item.get("reporting_period")
        or (period_basis if isinstance(period_basis, str) and _ANNUAL.match(period_basis) else None),
        "period_basis": period_basis,
        "share_basis_date": item.get("share_basis_date") or item.get("share_observation_date"),
        "warnings": _codes(item.get("warnings")),
    }
    if usable and cell.get("provider") == "AlgolabOwner":
        identities = {ref.get("snapshot_identity") for ref in item.get("source_fact_refs") or ()
                      if isinstance(ref, Mapping) and ref.get("provider") == "AlgolabOwner"}
        if len(identities) == 1:
            cell["algolab_snapshot_identity"] = next(iter(identities))
    if item.get("price_basis") == "LAST_TRADE_AS_OF":
        cell.update({key: item[key] for key in ("price_basis", "last_trade_session", "price_age_sessions", "price_freshness") if key in item})
        cell["warnings"] = list(dict.fromkeys([*cell["warnings"], "PRICE_LAST_TRADE_NOT_SESSION"]))
    if consistency.get("status"):
        cell["consistency_status"] = consistency.get("status")
        cell["consistency_reasons"] = _codes(consistency.get("reason_codes"))
    if method_id in PB_METHODS or method_id == "BVPS":
        cell["equity_basis"] = _equity_basis(item)
    if method_id == "BVPS" and _finite_positive(item.get("share_count_used")):
        cell["share_count_used"] = item["share_count_used"]
    if not usable:
        # Compact unavailable cell: why it is missing, never a value (missing != 0).
        cell = {"value": None, "status": item.get("status"), "method": method_id,
                "blocker_reason_codes": _codes(item.get("blocker_reason_codes"))[:6]}
        if item.get("distribution_reason"):
            cell["distribution_reason"] = item.get("distribution_reason")
    if usable and cell.get("provider") == "AlgolabOwner":
        identities = {ref.get("snapshot_identity") for ref in item.get("source_fact_refs") or ()
                      if isinstance(ref, Mapping) and ref.get("provider") == "AlgolabOwner"}
        if len(identities) == 1:
            cell["algolab_snapshot_identity"] = next(iter(identities))
    if item.get("price_basis") == "LAST_TRADE_AS_OF" or item.get("screen_eligible") is False:
        cell.update(screen_eligible=False, is_actionable=False)
    return cell


def _equity_basis(item: Mapping[str, Any]) -> str:
    """Book-equity basis of a P/B cell, read from the engine labels (never inferred from values)."""
    definition = item.get("equity_definition")
    if definition == "PARENT_EQUITY_EXCLUDES_NCI":
        return PB_BASIS_PARENT
    if definition == "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT":
        return PB_BASIS_TOTAL
    return PB_BASIS_UNLABELED


def _pb_alternatives(item: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Engine-computed parent-equity P/B basis alternatives attached to a kept headline P/B (L7)."""
    out = []
    for alt in item.get("basis_alternatives") or ():
        if (isinstance(alt, Mapping) and alt.get("equity_definition") == "PARENT_EQUITY_EXCLUDES_NCI"
                and str(alt.get("method_id") or "") == "P/B"):
            out.append({**dict(alt), "status": USABLE})
    return out


def index_record(ticker: str, record: Mapping[str, Any], *, rights: Mapping[str, Any]) -> dict[str, Any]:
    """LOCAL-project one evaluated record into display cells (pure; never recomputes values)."""
    methods = record.get("methods") if isinstance(record.get("methods"), Mapping) else {}
    wanted = {mid for _, ids in COLUMNS for mid in ids}
    local = project_surface({mid: methods[mid] for mid in wanted if isinstance(methods.get(mid), Mapping)},
                            surface=SURFACE, rights=rights)
    cells: dict[str, Any] = {}
    for name, ids in COLUMNS:
        candidates = [_cell(mid, local[mid]) for mid in ids if isinstance(local.get(mid), Mapping)]
        if name == "pb":
            for mid in ids:
                if isinstance(local.get(mid), Mapping):
                    candidates.extend(_cell(mid, alt) for alt in _pb_alternatives(local[mid]))
        usable = [cell for cell in candidates if cell["value"] is not None]
        if name == "pb" and any(cell.get("equity_basis") == PB_BASIS_PARENT for cell in usable):
            # L7: P/B pairs with parent-attributable BVPS/ROE/P/E; a parent-equity P/B wins over a
            # newer total (NCI-inclusive) or unlabeled equity P/B.
            usable = [cell for cell in usable if cell.get("equity_basis") == PB_BASIS_PARENT]
        if usable:
            # Most recent fiscal period wins; ties keep the declared method order (stable max).
            best = usable[0]
            for cell in usable[1:]:
                if _period_key(cell) > _period_key(best):
                    best = cell
            cells[name] = best
        else:
            cells[name] = candidates[0] if candidates else None
    row_warnings: list[str] = []
    pe = cells.get("pe_ttm")
    if pe and pe.get("value") is not None and pe.get("consistency_status") == "INCONSISTENT":
        row_warnings.append(PE_EPS_BASIS_INCONSISTENT)
        eps = cells.get("eps_ttm")
        if eps is not None:
            eps["warnings"] = list(eps.get("warnings") or []) + [PE_EPS_BASIS_INCONSISTENT]
    hold = UNRESOLVED_SHARE_COUNT_REVIEW.get(ticker)
    if hold:
        row_warnings.append(SHARE_COUNT_CONFLICT_UNRESOLVED)
    share_observe_reasons = _codes(record.get("share_observe_only_reasons"))
    for code in share_observe_reasons:
        if code not in row_warnings:
            row_warnings.append(code)
    price_hold = UNRESOLVED_PRICE_BASIS_REVIEW.get(ticker)
    if price_hold:
        row_warnings.append(PRICE_BASIS_UNPROVEN)
    presentation = _presentation_flags(record)
    for name, cell in cells.items():
        if not cell or cell.get("value") is None:
            continue
        reasons: list[str] = []
        if cell.get("consistency_status") == "INCONSISTENT" or PE_EPS_BASIS_INCONSISTENT in (cell.get("warnings") or []):
            reasons.append(PE_EPS_BASIS_INCONSISTENT)
        reasons.extend(f"WARNING:{code}" for code in cell.get("warnings") or [] if code != PE_EPS_BASIS_INCONSISTENT)
        if presentation.get(cell.get("method")) is False:
            reasons.append("RESEARCH_PRESENTATION_NOT_ALLOWED")
        if hold and name in SHARE_BASED_COLUMNS:
            reasons.append(SHARE_COUNT_CONFLICT_UNRESOLVED)
        if share_observe_reasons and name in SHARE_BASED_COLUMNS:
            for code in share_observe_reasons:
                if code not in reasons and f"WARNING:{code}" not in reasons:
                    reasons.append(code)
        if price_hold and name in PRICE_BASED_COLUMNS:
            reasons.append(PRICE_BASIS_UNPROVEN)
        cell["screen_eligible"] = cell.get("screen_eligible", True) and not reasons
        cell["screen_ineligible_reasons"] = reasons
    share_status = record.get("share_status")
    return {
        "ticker": ticker,
        "entity_class": record.get("entity_class"),
        "share_status": share_status if isinstance(share_status, str) else None,
        "row_warnings": row_warnings,
        "review_hold": hold,
        "price_basis_review": price_hold,
        **_market_values(methods),
        "metrics": cells,
    }


def _market_values(methods: Mapping[str, Any]) -> dict[str, float | str]:
    """Qualified market cap and close in VND, for overlays that bring their own denominator."""
    item = methods.get("market_cap")
    if not isinstance(item, Mapping) or item.get("status") != USABLE or not _finite_positive(item.get("value")):
        return {}
    if _mapping(item.get("monetary_basis")).get("normalized_unit") != "VND":
        return {}
    out: dict[str, float | str] = {"market_cap_vnd": float(item["value"])}
    if isinstance(item.get("share_basis_date"), str):
        out["market_cap_share_basis_date"] = item["share_basis_date"]
    price = _mapping(item.get("price_representation"))
    try:
        close = float(price.get("canonical_value"))
    except (TypeError, ValueError):
        return out
    if price.get("canonical_unit") == "vnd_per_share" and _finite_positive(close):
        out["price_vnd"] = close
    return out


def _presentation_flags(record: Mapping[str, Any]) -> dict[str, bool]:
    """Existing denominator-integrity ``research_presentation_allowed`` per method (read only)."""
    integrity = record.get("denominator_integrity")
    multiples = integrity.get("multiples") if isinstance(integrity, Mapping) else None
    flags: dict[str, bool] = {}
    for item in multiples or []:
        if isinstance(item, Mapping) and isinstance(item.get("research_presentation_allowed"), bool):
            flags[str(item.get("method_id"))] = item["research_presentation_allowed"]
    return flags


def _unavailable(reason: str, path: Path | None, session: str) -> dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": SURFACE,
        "session": session,
        "status": "UNAVAILABLE",
        "reason": reason,
        "source_path": str(path) if path is not None else None,
        "ticker_count": 0,
        "coverage": {key: 0 for key in COLUMN_KEYS},
        "rows": [],
    }


def build_local_valuation_index(
    retained_evidence_root: Path | None,
    session: str,
    *,
    rights: Mapping[str, Any] | None = None,
    path: Path | None = None,
    reviewed_tickers: frozenset[str] = frozenset(),
    reviewed_shares: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Stream the evaluated valuation context into a LOCAL index. Fail-soft: UNAVAILABLE + reason.

    ``reviewed_tickers`` keeps valueless rows for a later reviewed overlay. ``reviewed_shares`` gives a market cap to
    a company that traded in the session but whose retained share count is stale."""
    if path is None:
        if retained_evidence_root is None:
            return _unavailable("NO_RETAINED_EVIDENCE_ROOT", None, session)
        path = source_path(retained_evidence_root, session)
    if not path.is_file():
        return _unavailable("VALUATION_CONTEXT_MISSING", path, session)
    rights = load_rights() if rights is None else rights
    header: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8-sig") as handle:
            parser = ObjectStream(handle, sorted_required=False)
            for key in parser.members():
                if key == "records" and parser.peek() == "{":
                    for ticker in parser.members():
                        record = parser.value()
                        if isinstance(record, Mapping):
                            row = index_record(str(ticker), record, rights=rights)
                            if reviewed_shares and ticker in reviewed_shares:
                                from stocklookup_core.decision import reviewed_share_counts
                                if row.get("market_cap_vnd"):
                                    reviewed_share_counts.replace_lagged_count(row, reviewed_shares[ticker])
                                else:
                                    row.update(reviewed_share_counts.market_values(record, reviewed_shares[ticker], session))
                            rows.append(row)
                elif key in {"contract_version", "artifact_identity", "artifact_sha256", "requested_at", "vietstock_owner_snapshot", "algolab_owner_snapshot",
                             "algolab_knowledge_cutoff"}:
                    header[key] = parser.value()
                else:
                    _skip(parser)
    except (OSError, ValueError) as exc:
        return _unavailable(f"VALUATION_CONTEXT_UNREADABLE:{type(exc).__name__}:{str(exc)[:80]}", path, session)
    if header.get("contract_version") != SOURCE_CONTRACT:
        return _unavailable(f"VALUATION_CONTEXT_CONTRACT_MISMATCH:{header.get('contract_version')}", path, session)
    requested = str(header.get("requested_at") or "")
    if requested[:10] != session:
        return _unavailable(f"VALUATION_CONTEXT_SESSION_MISMATCH:{requested[:10] or 'NONE'}", path, session)
    rows.sort(key=lambda row: row["ticker"])
    evaluated = len(rows)
    rows = [row for row in rows if any((cell or {}).get("value") is not None for cell in row["metrics"].values())
            or row["ticker"] in reviewed_tickers]
    coverage = {key: sum(1 for row in rows if (row["metrics"].get(key) or {}).get("value") is not None)
                for key in COLUMN_KEYS}
    eligible = {key: sum(1 for row in rows if (row["metrics"].get(key) or {}).get("screen_eligible") is True)
                for key in COLUMN_KEYS}
    by_method: dict[str, int] = {}
    for row in rows:
        for key in COLUMN_KEYS:
            cell = row["metrics"].get(key) or {}
            if cell.get("value") is not None:
                label = f"{key}:{cell.get('method')}"
                by_method[label] = by_method.get(label, 0) + 1
    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": SURFACE,
        "distribution_boundary": "LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH",
        "session": session,
        "status": "AVAILABLE" if any(coverage.values()) else "UNAVAILABLE",
        "reason": None if any(coverage.values()) else "NO_RESEARCH_USABLE_LOCAL_VALUES",
        "source": {
            "contract_version": header.get("contract_version"),
            "artifact_identity": header.get("artifact_identity"),
            "artifact_sha256": header.get("artifact_sha256"),
            "requested_at": header.get("requested_at"),
            "file": f"{SOURCE_DIR_TEMPLATE.format(nodash=session.replace('-', ''))}/{SOURCE_FILE}",
            **({"vietstock_owner_snapshot": dict(header["vietstock_owner_snapshot"])}
               if isinstance(header.get("vietstock_owner_snapshot"), Mapping) else {}),
            **({"algolab_owner_snapshot": dict(header["algolab_owner_snapshot"])}
               if isinstance(header.get("algolab_owner_snapshot"), Mapping) else {}),
            **({"algolab_knowledge_cutoff": header["algolab_knowledge_cutoff"]}
               if header.get("algolab_knowledge_cutoff") else {}),
        },
        "columns": [{"key": name, "methods": list(ids)} for name, ids in COLUMNS],
        "authority": "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION",
        "evaluated_ticker_count": evaluated,
        "ticker_count": len(rows),
        "tickers_without_any_value": evaluated - len(rows),
        "coverage": coverage,
        "screen_eligible_coverage": eligible,
        "screen_eligibility_rule": ("value present AND valuation_consistency not INCONSISTENT AND no existing "
                                    "method warning AND denominator research_presentation_allowed not false AND "
                                    "no unresolved share-count review hold for share-based columns AND no unresolved "
                                    "price-basis review for price-based columns"),
        "review_holds": dict(UNRESOLVED_SHARE_COUNT_REVIEW),
        "price_basis_reviews": dict(UNRESOLVED_PRICE_BASIS_REVIEW),
        "coverage_by_method": dict(sorted(by_method.items())),
        "rows": rows,
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8")).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload


EQ_SPIKE = "EARNINGS_QUALITY:SINGLE_QUARTER_PROFIT_SPIKE"
EQ_NOT_EVALUATED = "EARNINGS_QUALITY:NOT_EVALUATED"
EQ_CASH = "EARNINGS_QUALITY:EARNINGS_NOT_BACKED_BY_CASH"
# Columns whose value is the TTM parent profit (or a ratio of it).
TTM_EARNINGS_COLUMNS = ("pe_ttm", "eps_ttm", "roe_ttm", "roa_ttm")


def _identity(payload: dict[str, Any]) -> dict[str, Any]:
    payload.pop("artifact_identity", None)
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8")).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _finite_positive(value: Any) -> bool:
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0
    except OverflowError:
        return False


def apply_earnings_quality(payload: Mapping[str, Any], trends: Mapping[str, Any] | None,
                           *, retained_root: Path | None = None, repo_root: Path | None = None,
                           rights: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """L7: gate TTM-earnings columns on the existing L4 earnings-quality checks (LOCAL only).

    A headline P/E/EPS/ROE/ROA TTM built on a detected single-quarter profit spike, or a P/E whose
    earnings are not backed by cash (EARNINGS_NOT_BACKED_BY_CASH, including the one-quarter OCF
    case), stays visible but is observe-only, so a value trap cannot sort as the cheapest name.
    The normalized P/E (spike quarter replaced by the median of the other TTM quarters) is shown
    alongside, never in place of the headline. Applied only when L4 is AVAILABLE for the same
    session and V-OWNER snapshot, and only to cells whose TTM window equals the L4 window.
    Algolab cells use the same checks against their own pinned quarterly history.
    """
    out = copy.deepcopy(dict(payload))
    if out.get("status") != "AVAILABLE":
        return out
    pin = _mapping(_mapping(out.get("source")).get("vietstock_owner_snapshot"))
    trend_payload = _mapping(trends)
    trend_pin = _mapping(_mapping(trend_payload.get("source")).get("vietstock_owner_snapshot"))
    reason = None
    if not isinstance(trends, Mapping) or trends.get("status") != "AVAILABLE":
        reason = "VOWNER_TRENDS_UNAVAILABLE"
    elif trends.get("session") != out.get("session"):
        reason = "VOWNER_TRENDS_SESSION_MISMATCH"
    elif (not isinstance(pin.get("rows_sha256"), str)
          or re.fullmatch(r"[0-9a-fA-F]{64}", pin["rows_sha256"]) is None
          or pin.get("rows_sha256") != trend_pin.get("rows_sha256")):
        reason = "VOWNER_SNAPSHOT_MISMATCH"
    elif not isinstance(trends.get("rows"), (list, tuple)):
        reason = "VOWNER_TRENDS_ROWS_INVALID"
    overlay: dict[str, Any] = {"status": "UNAVAILABLE" if reason else "APPLIED", "reason": reason,
                               "source_artifact_identity": trend_payload.get("artifact_identity"),
                               "rule": ("TTM-earnings columns observe-only when L4 NON_RECURRING_RESEARCH_LEAD "
                                        "detects a single-quarter profit spike in the same TTM window; P/E TTM "
                                        "also observe-only when L4 EARNINGS_NOT_BACKED_BY_CASH is TRIGGERED"),
                               "spike_flagged": 0, "cash_flagged": 0, "window_mismatch": 0}
    if reason is None:
        by_ticker = {str(r.get("ticker")): r for r in trends.get("rows") or () if isinstance(r, Mapping)}
        for row in out.get("rows") or ():
            if not isinstance(row, Mapping):
                continue
            trend = by_ticker.get(row.get("ticker"))
            if not trend:
                continue
            checks = _mapping(trend.get("warning_checks"))
            spike = _mapping(_mapping(checks.get("NON_RECURRING_RESEARCH_LEAD")).get("detected_profit_spike"))
            cash = _mapping(checks.get("EARNINGS_NOT_BACKED_BY_CASH")).get("status") == "TRIGGERED"
            if not spike and not cash:
                continue
            window = trend.get("latest_period")
            valid_window = isinstance(window, str) and re.fullmatch(r"\d{4}-Q[1-4]", window) is not None
            flags: dict[str, Any] = {"ttm_window": window}
            spike_applied, cash_applied = False, False
            for name in TTM_EARNINGS_COLUMNS:
                cell = _mapping(row.get("metrics")).get(name)
                if (not isinstance(cell, dict) or cell.get("provider") == "AlgolabOwner"
                        or not _finite_positive(cell.get("value"))):
                    continue
                if not valid_window or cell.get("reporting_period") != window:
                    overlay["window_mismatch"] += 1 if name == "pe_ttm" else 0
                    continue
                added = []
                if spike:
                    added.append(EQ_SPIKE)
                    spike_applied = True
                if cash and name == "pe_ttm":
                    added.append(EQ_CASH)
                    cash_applied = True
                if not added:
                    continue
                cell["screen_ineligible_reasons"] = list(dict.fromkeys(list(cell.get("screen_ineligible_reasons") or []) + added))
                cell["screen_eligible"] = False
                if name == "pe_ttm" and spike:
                    ttm, normalized = spike.get("parent_pat_ttm"), spike.get("parent_pat_ttm_normalized")
                    cell.pop("normalized_value", None)
                    cell.pop("normalized_basis", None)
                    compatible = (cell.get("provider") == "VietstockOwner"
                                  and cell.get("earnings_attribution") == "PARENT_ATTRIBUTABLE"
                                  and cell.get("calculation_basis") == "current_market_cap / retained_TTM_parent_profit"
                                  and bool(cell.get("statement_scope"))
                                  and cell.get("statement_scope") == trend.get("statement_scope"))
                    if compatible and _finite_positive(ttm) and _finite_positive(normalized):
                        normalized_value = cell["value"] * (ttm / normalized)
                        if _finite_positive(normalized_value):
                            cell["normalized_value"] = normalized_value
                            cell["normalized_basis"] = "SPIKE_QUARTER_REPLACED_BY_MEDIAN_OF_OTHER_TTM_QUARTERS"
            if spike_applied:
                flags["single_quarter_profit_spike"] = dict(spike)
                overlay["spike_flagged"] += 1
            if cash_applied:
                flags["earnings_not_backed_by_cash"] = (checks.get("EARNINGS_NOT_BACKED_BY_CASH") or {}).get("reason")
                overlay["cash_flagged"] += 1
            if spike_applied or cash_applied:
                row["earnings_quality"] = flags
        out["screen_eligible_coverage"] = {
            key: sum(1 for row in out.get("rows") or () if isinstance(row, Mapping)
                     and _mapping(_mapping(row.get("metrics")).get(key)).get("screen_eligible") is True)
            for key in COLUMN_KEYS}
    _apply_algolab_earnings_quality(out, overlay, retained_root=retained_root,
                                   repo_root=repo_root, rights=rights)
    out["earnings_quality_overlay"] = overlay
    return _identity(out)



EQ_REVIEWED_ONE_OFF = "EARNINGS_QUALITY:REVIEWED_ONE_OFF_ITEMS"


def apply_reviewed_one_off_earnings(payload, *, repo_root=None):
    from stocklookup_core.decision import reviewed_one_off_earnings as reviewed

    out = copy.deepcopy(dict(payload))
    overlay = out.setdefault("earnings_quality_overlay", {})
    counts = {"status": "NOT_APPLIED", "reason": None, "tickers_with_items": 0,
              "tickers_flagged": 0, "cells_flagged": 0}
    overlay["reviewed_one_off_items"] = counts
    try:
        root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
        items = reviewed.load_reviewed_one_off_items(root / "config" / reviewed.CONFIG)
        reviewed.iso_date(out.get("session"))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        counts["reason"] = f"REVIEWED_ONE_OFF_CONFIG_INVALID:{type(exc).__name__}"
        return _identity(out)
    if out.get("status") != "AVAILABLE":
        counts["reason"] = "VALUATION_INDEX_UNAVAILABLE"
        return _identity(out)

    counts["status"] = "APPLIED"
    for row in out.get("rows") or ():
        summaries = reviewed.one_off_summary(items, row.get("ticker"), out["session"])
        if not summaries:
            continue
        counts["tickers_with_items"] += 1
        row.setdefault("earnings_quality", {})["reviewed_one_off_items"] = summaries
        flagged = False
        for name in TTM_EARNINGS_COLUMNS:
            cell = _mapping(row.get("metrics")).get(name)
            if (not isinstance(cell, dict) or cell.get("value") is None
                    or cell.get("provider") not in {"VietstockOwner", "AlgolabOwner"}):
                continue
            if any(group["pbt_period_vnd"] > 0
                   and group["gains_total_vnd"] * 4 >= group["pbt_period_vnd"]
                   and reviewed.inside_ttm(group, cell.get("reporting_period"))
                   for group in summaries):
                reasons = list(cell.get("screen_ineligible_reasons") or [])
                cell["screen_ineligible_reasons"] = list(dict.fromkeys(reasons + [EQ_REVIEWED_ONE_OFF]))
                cell["screen_eligible"] = False
                counts["cells_flagged"] += 1
                flagged = True
        if flagged:
            counts["tickers_flagged"] += 1
            row["earnings_quality"]["reviewed_one_off_flagged"] = True
    out["screen_eligible_coverage"] = {
        key: sum(1 for row in out.get("rows") or ()
                 if _mapping(_mapping(row.get("metrics")).get(key)).get("screen_eligible") is True)
        for key in COLUMN_KEYS}
    if isinstance(overlay.get("algolab"), dict):
        overlay["algolab"]["eligible"] = sum(
            1 for row in out.get("rows") or ()
            if _mapping(_mapping(row.get("metrics")).get("pe_ttm")).get("provider") == "AlgolabOwner"
            and _mapping(_mapping(row.get("metrics")).get("pe_ttm")).get("screen_eligible") is True)
    return _identity(out)


def apply_period_age(payload: dict[str, Any]) -> dict[str, Any]:
    """Keep a value from an old report visible but out of the screens. Runs after every overlay that can renew it."""
    if payload.get("status") != "AVAILABLE":
        return payload
    session, rows, flagged = date.fromisoformat(str(payload["session"])[:10]), payload.get("rows") or (), 0
    for row in rows:
        for cell in (row.get("metrics") or {}).values():
            if not cell or cell.get("value") is None:
                continue
            try:
                age = (session - date.fromisoformat(_period_key(cell)[:10])).days
            except ValueError:
                continue
            if age > MAX_PERIOD_AGE_DAYS:
                cell.update(screen_eligible=False, screen_ineligible_reasons=list(dict.fromkeys(
                    [*(cell.get("screen_ineligible_reasons") or ()), PERIOD_TOO_OLD])))
                flagged += 1
    payload["period_age_gate"] = {"max_age_days": MAX_PERIOD_AGE_DAYS, "cells_flagged": flagged}
    if "coverage" in payload:
        payload["coverage"] = {
            key: sum(1 for row in rows
                     if _mapping(_mapping(row.get("metrics")).get(key)).get("value") is not None)
            for key in COLUMN_KEYS}
    if "coverage_by_method" in payload:
        by_method: dict[str, int] = {}
        for row in rows:
            metrics = _mapping(row.get("metrics"))
            for key in COLUMN_KEYS:
                cell = _mapping(metrics.get(key))
                if cell.get("value") is not None:
                    label = f"{key}:{cell.get('method')}"
                    by_method[label] = by_method.get(label, 0) + 1
        payload["coverage_by_method"] = dict(sorted(by_method.items()))
    payload["screen_eligible_coverage"] = {
        key: sum(1 for row in rows
                 if _mapping(_mapping(row.get("metrics")).get(key)).get("screen_eligible") is True)
        for key in COLUMN_KEYS}
    return payload


def _algolab_checks(rows, window, scope, entity, config):
    from stocklookup_core.decision import vowner_fundamental_trends as vft
    from stocklookup_core.financial.algolab_owner_snapshot import quarter_index

    latest = quarter_index(window)
    fields = {"attributable_net_income": "parent_profit_after_tax",
              "revenue": "net_revenue", "operating_cash_flow": "operating_cash_flow"}
    series = {name: {"periods": {}, "ttm": {}} for name in fields.values()}
    for row in rows:
        if row["statement_scope"] != scope:
            continue
        entry = series[fields[row["metric"]]]["periods"]
        period = row["reporting_period"]
        value = row["value"]
        if period in entry and entry[period]["value"] != value:
            entry[period] = {"value": None}
        else:
            entry[period] = {"value": value}
    for entry in series.values():
        quarters = vft._ttm_window_quarters(entry, latest)
        total = sum(quarters) if all(v is not None for v in quarters) else None
        entry["ttm"]["current"] = {"value": total, "reason": None}
    thresholds = config["thresholds"]
    spike = vft._profit_spike_metric(series, latest, thresholds)
    financial = entity in config["entity_classes_not_applicable_corporate_working_capital"]
    unknown = entity != "corporate" and not financial
    cash = vft._cash_backing_check(
        series, latest, thresholds, entity, financial, unknown,
        series["parent_profit_after_tax"]["ttm"]["current"],
        series["operating_cash_flow"]["ttm"]["current"])
    evaluated = (not unknown and spike["status"] == "AVAILABLE"
                 and spike["max_quarter_revenue_to_median_other_quarters"] is not None
                 and cash["status"] in {"CLEAR", "TRIGGERED", vft.NOT_APPLICABLE_ENTITY_CLASS})
    return spike, cash, evaluated


def _apply_algolab_earnings_quality(out, overlay, *, retained_root, repo_root, rights):
    from stocklookup_core.decision import vowner_fundamental_trends as vft
    from stocklookup_core.financial import algolab_owner_snapshot as algo
    from stocklookup_core.valuation.provider_research_valuation import qualify, observed_by_cutoff

    snapshots = {}
    rights = load_rights() if rights is None else rights
    counts = {"spike_flagged": 0, "cash_flagged": 0, "not_evaluated": 0, "eligible": 0}
    found = False
    for row in out.get("rows") or ():
        metrics = _mapping(row.get("metrics"))
        results = {}
        ticker_flags = set()
        for name in TTM_EARNINGS_COLUMNS:
            cell = metrics.get(name)
            if not isinstance(cell, dict) or cell.get("provider") != algo.PROVIDER or cell.get("value") is None:
                continue
            found = True
            identity = cell.get("algolab_snapshot_identity")
            window = cell.get("reporting_period")
            scope = cell.get("statement_scope")
            key = (identity, window, scope)
            if key not in results:
                try:
                    if identity not in snapshots:
                        grouped = {}
                        snapshots[identity] = grouped
                        if retained_root is not None and isinstance(identity, str):
                            history, _ = algo.load(retained_root, repo_root=vft._repo_root(repo_root),
                                                   pin={"schema": algo.SCHEMA, "snapshot_identity": identity},
                                                   quality_history=True)
                            for fact in history:
                                source = out.get("source") or {}
                                if not observed_by_cutoff(fact, source.get("algolab_knowledge_cutoff") or source.get("requested_at")):
                                    continue
                                grouped.setdefault(fact["ticker"], []).append(fact)
                    facts = snapshots[identity].get(row.get("ticker"), [])
                    if algo.entity_form_conflict(facts, row.get("entity_class")):
                        results[key] = ({"reason": "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT"}, {}, False)
                    else:
                        qualified_rows = []
                        for fact in facts:
                            field = fact.get("canonical_metric")
                            if field not in {"attributable_net_income", "revenue", "operating_cash_flow"}:
                                continue
                            qualified, _ = qualify(fact, session=out.get("session"), rights=rights,
                                                   maximum_quarter_lag=12)
                            if qualified is not None:
                                qualified_rows.append({**qualified, "metric": field})
                        results[key] = _algolab_checks(qualified_rows, window, scope, row.get("entity_class"),
                                                       vft.load_trends_config(repo_root))
                except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
                    results[key] = ({}, {}, False)
            spike, cash, evaluated = results[key]
            added = []
            if spike.get("spike_detected"):
                added.append(EQ_SPIKE)
                ticker_flags.add("spike_flagged")
                if (name == "pe_ttm" and cell.get("earnings_attribution") == "PARENT_ATTRIBUTABLE"
                        and cell.get("calculation_basis") == "current_market_cap / retained_TTM_parent_profit"
                        and _finite_positive(spike.get("parent_pat_ttm_normalized"))):
                    normalized = cell["value"] * spike["parent_pat_ttm"] / spike["parent_pat_ttm_normalized"]
                    if _finite_positive(normalized):
                        cell["normalized_value"] = normalized
                        cell["normalized_basis"] = spike["normalization"]
            if cash.get("status") == "TRIGGERED":
                added.append(EQ_CASH)
                ticker_flags.add("cash_flagged")
            if not evaluated:
                added.append(EQ_NOT_EVALUATED)
                ticker_flags.add("not_evaluated")
            if added:
                cell["screen_ineligible_reasons"] = list(dict.fromkeys(
                    list(cell.get("screen_ineligible_reasons") or []) + added))
                cell["screen_eligible"] = False
            cell["earnings_quality"] = {"profit_spike": spike, "cash_backing": cash,
                                        "evaluated": evaluated}
            if name == "pe_ttm" and cell.get("screen_eligible") is True:
                ticker_flags.add("eligible")
        for flag in ticker_flags:
            counts[flag] += 1
    if found:
        overlay["algolab"] = {"status": "APPLIED", **counts}
        overlay["algolab"]["count_basis"] = "distinct tickers flagged in any populated TTM earnings cell; eligible counts P/E only"
        out["screen_eligible_coverage"] = {
            key: sum(1 for row in out.get("rows") or ()
                     if _mapping(_mapping(row.get("metrics")).get(key)).get("screen_eligible") is True)
            for key in COLUMN_KEYS}


def js_fallback(payload: Mapping[str, Any]) -> str:
    return ("window.LOCAL_VALUATION_INDEX = "
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n")




MOUNT_MARKER = "<!-- L1_PRIVATE_LOCAL_VALUATION_MOUNT -->"
MOUNT_PAGE = "investment-workspace.html"  # canonical discovery page (screener.html redirects to ?view=explore)
MOUNT_ANCHOR = '<div id="ws-view-explore" data-ws-view role="tabpanel" aria-labelledby="ws-tab-explore" hidden>'

# The shared phone rule fits every compact table into the screen, which breaks these wide tables into one
# letter per line. Let the three private Explore tables scroll inside their own box instead.
PHONE_TABLE_STYLE = (
    "<style>@media (max-width:768px){#tblLocalValuation,#tblVownerTrends,#tblVownerScreen{table-layout:auto}"
    "#tblLocalValuation{min-width:920px}#tblVownerTrends{min-width:1500px}#tblVownerScreen{min-width:1150px}}</style>"
)

SECTION_HTML = (
    f"\n      {MOUNT_MARKER}\n"
    f'      {PHONE_TABLE_STYLE}\n'
    '      <section class="cockpit-section card mb-4" id="local-valuation-section" aria-labelledby="local-valuation-heading" hidden>'
    '<div class="card-header d-flex justify-content-between align-items-center">'
    '<h5 class="mb-0" id="local-valuation-heading">Định giá &amp; hiệu quả theo từng chỉ tiêu (LOCAL)</h5>'
    '<span id="local-valuation-badge" class="badge-soft bs-blue">Đang tải…</span></div><div class="card-body">\n'
    '        <p class="cockpit-note" id="local-valuation-meta"></p>\n'
    '        <div class="mb-2" id="local-valuation-summary" aria-label="Tóm tắt độ phủ định giá"></div>\n'
    '        <div class="d-flex flex-wrap gap-2 mb-2" id="local-valuation-toolbar" aria-label="Lọc theo chỉ tiêu"></div>\n'
    '        <div class="table-responsive ws-list-scroll"><table class="cockpit-table ws-compact-table" id="tblLocalValuation">'
    '<thead></thead><tbody></tbody></table></div>\n'
    '        <p class="cockpit-note mt-2">Chỉ hiển thị giá trị do engine tính (trạng thái RESEARCH_USABLE) sau phép chiếu quyền LOCAL. '
    'Không chấm điểm, không xếp hạng tổng hợp, không phải khuyến nghị giao dịch. “—” = chưa có dữ liệu (không phải 0). '
    'Mặc định mã có nhiều chỉ tiêu nhất đứng trước. Bấm “Lý do” để xem vì sao ô trống hoặc chỉ để quan sát. Bấm tiêu đề cột để sắp xếp; rê chuột lên ô để xem nguồn, kỳ, cơ sở tính, ngày số cổ phiếu và đầy đủ lý do/cảnh báo.</p>\n'
    '      </div></section>\n'
)

SCRIPTS_HTML = (
    f"{MOUNT_MARKER}\n"
    '<script src="assets/js/private-local-valuation.js" defer></script>\n'
)

LOCAL_VALUATION_JS = r"""/* LOCAL-only per-metric valuation table (L1_PRIVATE_LOCAL_VALUATION_20261208).
 * Renders ONLY when build_info.publication_surface === "LOCAL". Plain DOM table using the
 * page's existing cockpit-table styles. Display/filter/sort only: no score, no composite rank,
 * no trade instruction. Missing values are never 0 and always sort last.
 */
(function () {
  "use strict";
  var COLS = [
    { key: "pe_ttm", label: "P/E TTM", digits: 2 },
    { key: "pb", label: "P/B", digits: 2 },
    { key: "eps_ttm", label: "EPS TTM (đ)", digits: 0 },
    { key: "bvps", label: "BVPS (đ)", digits: 0 },
    { key: "roe_ttm", label: "ROE TTM % (vốn CSH cuối kỳ)", digits: 1, pct: true },
    { key: "roa_ttm", label: "ROA TTM %", digits: 1, pct: true },
    { key: "ev_sales", label: "EV/Sales", digits: 2 }
  ];
  var MAX_ROWS = 300;

  // Blocker, ineligibility, warning, consistency and rights codes -> plain Vietnamese
  // investor explanation ("viSao": what is missing; "canGi": evidence that unlocks it).
  // Grounded in D3-COV-20261222b and engine gate semantics; unknown codes fall back to raw code.
  var REASON_EXPLANATIONS = {
    "PROVIDER_STATEMENT_SCOPE_UNRESOLVED": {
      viSao: "Chưa xác định BCTC là hợp nhất hay công ty mẹ (nhiều dòng VCI/KBS để trống phạm vi khi lợi ích CĐTS bằng 0 hoặc vắng mặt).",
      canGi: "Bằng chứng phạm vi BCTC (hợp nhất/riêng) đúng kỳ và cùng nguồn báo cáo."
    },
    "PROVIDER_FIELD_SEMANTIC_BLOCKED": {
      viSao: "Chỉ tiêu tài chính giữ lại đang bị chặn ở lớp ngữ nghĩa do còn mã chặn đầu vào chưa gỡ.",
      canGi: "Dữ liệu BCTC từ nguồn đã đạt chuẩn ngữ nghĩa và không còn mã chặn."
    },
    "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED": {
      viSao: "Thiếu chuỗi nguồn đầy đủ, có xung đột nguồn hoặc giá trị chỉ tiêu chưa đạt chuẩn kiểm chứng.",
      canGi: "Dòng số liệu hợp lệ có đủ định danh nguồn (provider, tệp, mã băm, fact_id) và không xung đột."
    },
    "PROVIDER_MONETARY_BASIS_UNRESOLVED": {
      viSao: "Chưa xác nhận được đơn vị tiền tệ gốc hoặc hệ số quy đổi về VND của chỉ tiêu BCTC.",
      canGi: "Bằng chứng đơn vị tiền tệ gốc (VND) và hệ số quy đổi chuẩn từ nguồn dữ liệu."
    },
    "PROVIDER_FINANCIAL_PERIOD_STALE": {
      viSao: "Kỳ báo cáo tài chính giữ lại đã quá cũ so với phiên định giá hiện tại.",
      canGi: "BCTC của quý hoặc năm gần hơn trong ngưỡng độ trễ cho phép."
    },
    "PROVIDER_REPORTING_PERIOD_UNRESOLVED": {
      viSao: "Không xác định được kỳ báo cáo chuẩn (năm/quý) khớp với ngày kết thúc kỳ.",
      canGi: "Nhãn kỳ báo cáo và ngày kết thúc kỳ khớp chuẩn YYYY-Qn hoặc năm tài chính."
    },
    "PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED": {
      viSao: "Tổng nợ vay chịu lãi chưa nối đủ chuỗi nguồn của hai thành phần vay ngắn hạn và dài hạn.",
      canGi: "Dữ liệu vay ngắn hạn và vay dài hạn cùng nguồn, cùng kỳ, khớp tổng và đủ chuỗi nguồn."
    },
    "FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION": {
      viSao: "Thang đơn vị giá trị tài chính chưa được chuẩn hóa về đơn vị VND chuẩn cho định giá hiện tại.",
      canGi: "Bằng chứng thang đơn vị chuẩn (VND gốc) đã kiểm chứng cho kỳ báo cáo."
    },
    "OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE": {
      viSao: "Chưa có dữ liệu BCTC chính thức đạt chuẩn cho phương pháp định giá này.",
      canGi: "Dữ liệu BCTC chính thức (hoặc nguồn nghiên cứu đủ điều kiện) cho cùng kỳ và chỉ tiêu."
    },
    "MARKET_CAP_MONETARY_BASIS_UNAVAILABLE": {
      viSao: "Chưa tính được vốn hóa hợp lệ bằng VND (thường do thiếu giá phiên, nguồn giá bị từ chối, hoặc số CP cũ/xung đột/ảnh hưởng sự kiện quyền).",
      canGi: "Giá đóng cửa đạt chuẩn đúng phiên và số cổ phiếu lưu hành đã cập nhật/đối chiếu khớp."
    },
    "PRICE_SESSION_MISSING": {
      viSao: "Thiếu giá giao dịch đạt chuẩn cho đúng phiên định giá.",
      canGi: "Dữ liệu giá khớp phiên từ nguồn giá đạt chuẩn (ví dụ DNSE) cho phiên hiện tại."
    },
    "PROVIDER_SHARE_BASIS_UNAVAILABLE": {
      viSao: "Chưa có cơ sở số lượng cổ phiếu đạt chuẩn (đơn vị cổ phiếu hợp lệ và đủ điều kiện nghiên cứu).",
      canGi: "Số cổ phiếu lưu hành đạt chuẩn từ Sở giao dịch/VSDC hoặc nguồn được chấp nhận."
    },
    "PROVIDER_SHARE_BASIS_DATE_UNRESOLVED": {
      viSao: "Thiếu ngày quan sát hợp lệ của số lượng cổ phiếu hoặc ngày quan sát muộn hơn phiên định giá.",
      canGi: "Ngày quan sát số cổ phiếu hợp lệ, không muộn hơn phiên định giá."
    },
    "WEIGHTED_AVERAGE_SHARES_UNAVAILABLE": {
      viSao: "Thiếu chuỗi số cổ phiếu bình quân gia quyền theo ngày của đủ 4 quý trên cùng cơ sở điều chỉnh.",
      canGi: "Số cổ phiếu bình quân cơ bản từng quý (4 quý liên tiếp) khớp cơ sở điều chỉnh và lợi nhuận."
    },
    "CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION": {
      viSao: "Chưa chứng minh được số cổ phiếu phổ thông lưu hành còn hiệu lực đến đúng phiên giá.",
      canGi: "Bằng chứng cập nhật số cổ phiếu lưu hành tới đúng ngày phiên giá từ Sở giao dịch/VSDC."
    },
    "STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS": {
      viSao: "Số cổ phiếu đã cũ trong khi có sự kiện quyền hoặc chưa xác minh được độ mới, nên hệ thống chặn an toàn.",
      canGi: "Số cổ phiếu lưu hành cập nhật mới sau sự kiện quyền/phát hành từ Sở giao dịch hoặc VSDC."
    },
    "contradicted_by_official_exchange_share_observation": {
      viSao: "Số cổ phiếu từ nhà cung cấp mâu thuẫn với quan sát số cổ phiếu chính thức của Sở giao dịch.",
      canGi: "Đối chiếu và cập nhật số cổ phiếu khớp với dữ liệu chính thức của Sở giao dịch/VSDC."
    },
    "invalidated_by_share_changing_event_after_observation": {
      viSao: "Có sự kiện làm thay đổi số lượng cổ phiếu xảy ra sau ngày ghi nhận số cổ phiếu gần nhất.",
      canGi: "Số cổ phiếu lưu hành mới sau ngày hoàn tất sự kiện phát hành/chia tách/thưởng."
    },
    "vsdc_entitlement_notice_after_provider_observation": {
      viSao: "Có thông báo thực hiện quyền trên VSDC phát sinh sau ngày ghi nhận số cổ phiếu hiện có.",
      canGi: "Số cổ phiếu lưu hành cập nhật sau ngày thực hiện quyền theo thông báo VSDC/Sở giao dịch."
    },
    "PARENT_PROFIT_NOT_QUALIFIED": {
      viSao: "Lợi nhuận sau thuế cổ đông công ty mẹ chưa đạt chuẩn để dùng cho định giá.",
      canGi: "Dữ liệu lợi nhuận công ty mẹ đủ nguồn, đúng phạm vi BCTC, rõ đơn vị VND và còn hạn."
    },
    "TTM_INPUT_UNAVAILABLE": {
      viSao: "Chưa tổng hợp được dữ liệu lũy kế 4 quý gần nhất (TTM) đạt chuẩn.",
      canGi: "Đủ 4 quý liên tiếp đạt chuẩn (hoặc nguồn TTM đã kiểm chứng như V-OWNER) cùng phạm vi."
    },
    "PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED": {
      viSao: "Chưa đủ 4 quý độc lập đạt chuẩn liên tiếp để cộng ra TTM (hệ thống không tự quy đổi năm hóa).",
      canGi: "Đủ 4 quý liên tiếp đạt chuẩn nguồn, đơn vị, phạm vi và không bị chặn ngữ nghĩa."
    },
    "PROVIDER_TTM_QUARTER_GAP": {
      viSao: "Chuỗi báo cáo quý bị đứt quãng, thiếu ít nhất một quý trong cửa sổ 4 quý liên tiếp.",
      canGi: "Bổ sung đủ BCTC các quý còn thiếu để nối liền chuỗi 4 quý liên tiếp."
    },
    "PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL": {
      viSao: "Không có dữ liệu BCTC kỳ cả năm (ANNUAL) đạt chuẩn cho chỉ tiêu yêu cầu.",
      canGi: "BCTC năm đạt chuẩn nguồn, phạm vi và đơn vị VND cho chỉ tiêu này."
    },
    "PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:TTM": {
      viSao: "Không có dữ liệu kỳ lũy kế 4 quý (TTM) đạt chuẩn cho chỉ tiêu yêu cầu.",
      canGi: "Dữ liệu TTM đã kiểm chứng (hoặc đủ 4 quý độc lập đạt chuẩn) cho chỉ tiêu này."
    },
    "PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET": {
      viSao: "Không có số liệu bảng cân đối kế toán tại thời điểm cuối kỳ đạt chuẩn.",
      canGi: "Bảng cân đối kế toán kỳ gần nhất đạt chuẩn nguồn, phạm vi và đơn vị VND."
    },
    "PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE": {
      viSao: "Không có số liệu kỳ KQKD (năm, quý, lũy kế hoặc TTM) đạt chuẩn cho chỉ tiêu này.",
      canGi: "Báo cáo KQKD kỳ hợp lệ (năm/quý/YTD/TTM) đạt chuẩn nguồn, phạm vi và đơn vị VND."
    },
    "VALUATION_INPUT_BLOCKED": {
      viSao: "Thiếu bản ghi đầu vào định giá hợp lệ ở tầng dữ liệu thượng nguồn cho mã này.",
      canGi: "Đủ dữ liệu giá phiên, số cổ phiếu và BCTC đạt chuẩn từ quy trình thu thập hằng ngày."
    },
    "NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL": {
      viSao: "Mẫu số bằng 0 hoặc âm (ví dụ lợi nhuận TTM âm), nên hệ số P/E không có ý nghĩa định giá.",
      canGi: "Doanh nghiệp có lợi nhuận/mẫu số dương ở kỳ báo cáo tiếp theo."
    },
    "EV_NCI_UNRESOLVED": {
      viSao: "Thiếu dòng lợi ích CĐ không kiểm soát (NCI) hoặc cặp tổng vốn CSH + vốn CSH công ty mẹ cùng nguồn/kỳ để tính EV (vắng mặt không được coi là 0).",
      canGi: "Dữ liệu NCI riêng biệt hoặc đồng thời tổng vốn CSH và vốn CSH công ty mẹ cùng nguồn, phạm vi, ngày chốt (kèm quyền sử dụng trường)."
    },
    "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED": {
      viSao: "Chưa giữ lại đủ cấu phần chuẩn hóa (lợi nhuận hoạt động và khấu hao cùng chuẩn so sánh) để tính EBITDA.",
      canGi: "Dữ liệu lợi nhuận hoạt động và khấu hao tách biệt, đồng nhất chuẩn so sánh từ nguồn đạt chuẩn."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent": {
      viSao: "Nguồn dữ liệu không có trường lợi nhuận sau thuế cổ đông công ty mẹ.",
      canGi: "BCTC có tách riêng dòng lợi nhuận sau thuế của cổ đông công ty mẹ."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:borrowings_and_finance_leases/total_interest_bearing_debt": {
      viSao: "Nguồn dữ liệu không có trường tổng nợ vay chịu lãi (gồm nợ thuê tài chính).",
      canGi: "Bảng cân đối kế toán có đủ chỉ tiêu vay ngắn hạn và vay dài hạn/thuê tài chính."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents": {
      viSao: "Nguồn dữ liệu không có trường tiền và các khoản tương đương tiền.",
      canGi: "Bảng cân đối kế toán có chỉ tiêu tiền và tương đương tiền đạt chuẩn."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization": {
      viSao: "Nguồn dữ liệu không có trường chi phí khấu hao tài sản cố định.",
      canGi: "Báo cáo lưu chuyển tiền tệ hoặc thuyết minh có tách riêng chi phí khấu hao."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:operating_profit": {
      viSao: "Nguồn dữ liệu không có trường lợi nhuận hoạt động.",
      canGi: "Báo cáo KQKD có chỉ tiêu lợi nhuận hoạt động đạt chuẩn."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:revenue": {
      viSao: "Nguồn dữ liệu không có trường doanh thu thuần cho mã này.",
      canGi: "Báo cáo KQKD có chỉ tiêu doanh thu thuần đạt chuẩn."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity": {
      viSao: "Nguồn dữ liệu không có trường vốn chủ sở hữu trên bảng cân đối kế toán.",
      canGi: "Bảng cân đối kế toán có chỉ tiêu vốn chủ sở hữu (ưu tiên vốn CSH công ty mẹ)."
    },
    "PROVIDER_FIELD_NOT_AVAILABLE:total_assets": {
      viSao: "Nguồn dữ liệu không có trường tổng tài sản trên bảng cân đối kế toán.",
      canGi: "Bảng cân đối kế toán có chỉ tiêu tổng tài sản đạt chuẩn."
    },
    "ENTITY_CLASS_UNRESOLVED": {
      viSao: "Chưa xác định được phân loại doanh nghiệp (phi tài chính, ngân hàng, chứng khoán, bảo hiểm...).",
      canGi: "Bổ sung phân loại nhóm doanh nghiệp đã xác minh để áp dụng đúng mẫu BCTC và công thức."
    },
    "SECTOR_ENTITY_METHOD_NOT_SUPPORTED": {
      viSao: "Phương pháp này (như EV/Sales, P/S, EBITDA) không áp dụng cho định chế tài chính (ngân hàng, chứng khoán, bảo hiểm).",
      canGi: "Không cần mở khóa; hãy dùng các chỉ tiêu phù hợp ngành như P/B, P/E, ROE."
    },
    "PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance": {
      viSao: "Chưa ánh xạ dòng lợi nhuận cổ đông công ty mẹ riêng cho mẫu BCTC ngành bảo hiểm.",
      canGi: "Ánh xạ chính xác mã dòng lợi nhuận công ty mẹ trên mẫu BCTC doanh nghiệp bảo hiểm."
    },
    "EARNINGS_QUALITY:SINGLE_QUARTER_PROFIT_SPIKE": {
      viSao: "Lợi nhuận TTM có một quý tăng đột biến bất thường nên chỉ hiển thị để quan sát, không đưa vào sàng lọc.",
      canGi: "Đọc thuyết minh BCTC quý đột biến để tách lợi nhuận bất thường, hoặc tham khảo P/E chuẩn hóa bên cạnh."
    },
    "EARNINGS_QUALITY:EARNINGS_NOT_BACKED_BY_CASH": {
      viSao: "Lợi nhuận TTM chưa được hậu thuẫn tương xứng bởi dòng tiền hoạt động kinh doanh (chỉ quan sát).",
      canGi: "Kiểm tra dòng tiền hoạt động (OCF), phải thu và tồn kho trong các kỳ BCTC tiếp theo."
    },
    "EARNINGS_QUALITY:REVIEWED_ONE_OFF_ITEMS": {
      viSao: "BCTC gốc ghi nhận lãi một lần ít nhất 25% lợi nhuận trước thuế của một kỳ nằm trong TTM; chỉ tiêu chỉ dùng để quan sát.",
      canGi: "Đọc khoản mục và trang BCTC gốc để đánh giá khả năng lặp lại của lợi nhuận."
    },
    "EARNINGS_QUALITY:LAST_YEAR_Q4_OVER_HALF": {
      viSao: "Riêng quý 4 năm trước chiếm hơn một nửa lợi nhuận 4 quý gần nhất, nên P/E có thể thấp hơn mức bình thường.",
      canGi: "Đọc BCTC quý 4 năm trước để biết lợi nhuận đó do mùa vụ hay do khoản lãi một lần."
    },
    "EARNINGS_QUALITY:REVIEWED_TTM_BRIDGE_ONLY": {
      viSao: "Lợi nhuận 4 quý tính từ BCTC gốc: cả năm trước cộng 9 tháng năm nay trừ 9 tháng năm trước. Cách này không tách được từng quý để kiểm tra lợi nhuận đột biến, nên chỉ hiển thị để quan sát.",
      canGi: "Bổ sung đủ bốn quý riêng lẻ để kiểm tra chất lượng lợi nhuận."
    },
    "REVIEWED_TTM_LOSS": {
      viSao: "Bốn quý gần nhất lỗ ròng theo BCTC gốc nên P/E không có ý nghĩa.",
      canGi: "Công ty có lãi trở lại; trong lúc này có thể xem P/B."
    },
    "EARNINGS_QUALITY:NOT_EVALUATED": {
      viSao: "Thiếu dữ liệu để kiểm tra chất lượng lợi nhuận TTM, chỉ hiển thị để quan sát.",
      canGi: "Bổ sung dữ liệu lợi nhuận, doanh thu, dòng tiền hoặc phân loại doanh nghiệp cần thiết."
    },
    "WARNING:non_recurring_research_candidate": {
      viSao: "Có dấu hiệu lợi nhuận có thể chứa khoản mục bất thường, tạm giữ ở mức chỉ quan sát.",
      canGi: "Kiểm tra thu nhập khác/tài chính trong BCTC để xác nhận phần lợi nhuận cốt lõi."
    },
    "non_recurring_research_candidate": {
      viSao: "Có dấu hiệu lợi nhuận có thể chứa khoản mục bất thường, tạm giữ ở mức chỉ quan sát.",
      canGi: "Kiểm tra thu nhập khác/tài chính trong BCTC để xác nhận phần lợi nhuận cốt lõi."
    },
    "WARNING:LATEST_BALANCE_SHEET_PERIOD_UNUSABLE_EARLIER_PERIOD_USED": {
      viSao: "Kỳ bảng cân đối kế toán mới nhất chưa đạt chuẩn nên tạm dùng kỳ gần nhất trước đó (chỉ quan sát).",
      canGi: "Dữ liệu bảng cân đối kế toán kỳ mới nhất đạt chuẩn phạm vi, nguồn và đơn vị."
    },
    "LATEST_BALANCE_SHEET_PERIOD_UNUSABLE_EARLIER_PERIOD_USED": {
      viSao: "Kỳ bảng cân đối kế toán mới nhất chưa đạt chuẩn nên tạm dùng kỳ gần nhất trước đó (chỉ quan sát).",
      canGi: "Dữ liệu bảng cân đối kế toán kỳ mới nhất đạt chuẩn phạm vi, nguồn và đơn vị."
    },
    "PE_EPS_TTM_BASIS_INCONSISTENT_DO_NOT_PAIR": {
      viSao: "P/E TTM và EPS TTM không đồng nhất cửa sổ kỳ hoặc cơ sở tính, không được ghép cặp sàng lọc.",
      canGi: "Đồng bộ cùng cửa sổ TTM và cùng cơ sở số cổ phiếu giữa P/E TTM và EPS TTM."
    },
    "HEADLINE_TTM_WINDOW_OLDER_THAN_PROVIDER_CANDIDATE": {
      viSao: "Cửa sổ TTM chính đang cũ hơn một ứng viên kỳ mới hơn từ nhà cung cấp.",
      canGi: "Hoàn tất chuẩn hóa kỳ TTM mới hơn để đồng bộ cửa sổ hiển thị."
    },
    "PE_EPS_TTM_WINDOW_MISMATCH": {
      viSao: "Cửa sổ 4 quý (TTM) của P/E và EPS không khớp nhau.",
      canGi: "Dữ liệu P/E TTM và EPS TTM cùng dùng một cửa sổ 4 quý."
    },
    "PE_TIMES_EPS_PRICE_MISMATCH": {
      viSao: "Tích P/E × EPS không khớp với giá phiên hiện tại do khác cơ sở tính.",
      canGi: "Đồng bộ cơ sở số cổ phiếu và lợi nhuận giữa P/E và EPS trên cùng phiên giá."
    },
    "SHARES_ISSUED_AFTER_REPORT": {
      viSao: "Công ty phát hành thêm cổ phiếu sau kỳ báo cáo. Vốn hóa đã tính số cổ phiếu mới, vốn chủ thì chưa.",
      canGi: "Chờ báo cáo tài chính có số vốn chủ sau đợt phát hành."
    },
    "SHARES_REDUCED_AFTER_REPORT": {
      viSao: "Số cổ phiếu lưu hành đã giảm sau kỳ báo cáo. Vốn hóa dùng số cổ phiếu mới.",
      canGi: "Chờ báo cáo tài chính phản ánh thay đổi này."
    },
    "TREASURY_SHARES_EXCLUDED": {
      viSao: "Vốn hóa đã trừ cổ phiếu quỹ. Chưa đủ dữ liệu để tính lại EV/Doanh thu.",
      canGi: "Cần số liệu nợ, tiền và doanh thu cùng kỳ."
    },
    "SHARES_HELD_INSIDE_GROUP": {
      viSao: "Công ty con đang giữ cổ phiếu của công ty mẹ. Vốn hóa đã bỏ phần này ra, còn chỉ tiêu này chưa tính lại.",
      canGi: "Tính lại giá trị doanh nghiệp theo số cổ phiếu do bên ngoài nắm giữ."
    },
    "REVIEWED_SHARE_COUNT_MISMATCH": {
      viSao: "Số cổ phiếu từ nguồn dữ liệu không khớp với số đã đối chiếu từ công bố của công ty, nên chỉ tiêu này tạm chỉ để quan sát.",
      canGi: "Kiểm tra lại số cổ phiếu lưu hành mới nhất và cập nhật bản đối chiếu."
    },
    "PB_BVPS_BASIS_MISMATCH": {
      viSao: "Giá trị sổ sách trên cổ phiếu (BVPS) không cùng kỳ, cơ sở vốn chủ hoặc số cổ phiếu với P/B, nên tạm ẩn để tránh ghép sai.",
      canGi: "Đồng bộ kỳ báo cáo, vốn chủ sở hữu công ty mẹ và số cổ phiếu giữa P/B và BVPS."
    },
    "REVIEWED_REVENUE_WITHOUT_QUALIFIED_PRICE_BASIS": {
      viSao: "Doanh thu đọc từ báo cáo gốc, nhưng giá hoặc số cổ phiếu của mã chưa đủ chắc nên chỉ để quan sát.",
      canGi: "Cần P/B cùng kỳ đã đủ điều kiện."
    },
    "PRICE_IS_HOSE_REFERENCE_NOT_A_TRADE": {
      viSao: "Nguồn dữ liệu chưa có giá khớp lệnh. Chỉ tiêu tạm dùng giá tham chiếu do HOSE công bố và chỉ để quan sát.",
      canGi: "Chờ mã có giá giao dịch tại HOSE."
    },
    "REPORTING_PERIOD_OLDER_THAN_TWO_QUARTERS": {
      viSao: "Số liệu lấy từ báo cáo đã cũ hơn hai quý so với phiên này, nên chỉ để quan sát.",
      canGi: "Đọc báo cáo tài chính mới hơn của công ty."
    },
    "PRICE_BASIS_UNPROVEN_OBSERVE_ONLY": {
      viSao: "Chưa có bằng chứng độc lập xác thực mức giá phiên của mã này, nên chỉ tiêu dùng giá chỉ để quan sát.",
      canGi: "Đối chiếu giá giao dịch phiên độc lập từ nguồn Sở giao dịch để gỡ trạng thái rà soát giá."
    },
    "SHARE_COUNT_CONFLICT_UNRESOLVED_OBSERVE_ONLY": {
      viSao: "Còn xung đột số lượng cổ phiếu chưa giải quyết, nên chỉ tiêu dùng số CP chỉ để quan sát.",
      canGi: "Đối chiếu xác nhận số cổ phiếu lưu hành chính thức giữa Sở giao dịch và VSDC."
    },
    "REGISTERED_SHARES_EXCEED_LISTED_VOLUME_UNLISTED_CLASS_OBSERVE_ONLY": {
      viSao: "Tổng số cổ phiếu đăng ký tại VSDC vượt khối lượng niêm yết trên Sở giao dịch từ 1% trở lên trong khi nguồn dữ liệu khớp đúng khối lượng niêm yết (dấu hiệu có lớp cổ phiếu chưa niêm yết/ưu đãi); chỉ tiêu theo số CP chỉ để quan sát, không đưa vào sàng lọc.",
      canGi: "Xác nhận chính thức tách bạch cổ phiếu phổ thông lưu hành và cổ phiếu ưu đãi/chưa niêm yết từ Sở giao dịch hoặc BCTC kiểm toán."
    },
    "OFFICIAL_REGISTRATION_EXCLUDES_PENDING_RIGHTS": {
      viSao: "Thông báo đăng ký cổ phiếu mới chưa bao gồm cổ phiếu quyền mua đang chờ hoàn tất, nên vốn hóa và các chỉ tiêu theo số cổ phiếu chỉ để quan sát.",
      canGi: "Thông báo điều chỉnh số lượng chứng khoán đăng ký từ VSDC xác nhận cổ phiếu quyền mua đã được đăng ký."
    },
    "PENDING_RIGHTS_SHARES_NOT_REGISTERED_OBSERVE_ONLY": {
      viSao: "Giá đã điều chỉnh theo quyền mua nhưng cổ phiếu mới chưa phát hành xong, nên vốn hóa và P/E, P/B có thể thấp hơn thực tế.",
      canGi: "Thông báo điều chỉnh số lượng chứng khoán đăng ký mới từ VSDC sau khi hoàn tất phát hành cổ phiếu quyền mua."
    },
    "REGISTRATION_INVALIDATED_BY_SHARE_EVENT": {
      viSao: "Số cổ phiếu đăng ký tại VSDC đã cũ vì có sự kiện thay đổi số cổ phiếu giao dịch không hưởng quyền sau ngày công bố đăng ký.",
      canGi: "Thông báo điều chỉnh số lượng chứng khoán đăng ký mới từ VSDC sau ngày thực hiện quyền."
    },
    "SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP": {
      viSao: "Giá đóng cửa chưa điều chỉnh biến động vượt biên độ sàn trong một phiên sau ngày ghi nhận số cổ phiếu mà không có sự kiện cổ tức tiền mặt giải thích (dấu hiệu điều chỉnh giá không hưởng quyền chưa cập nhật số CP).",
      canGi: "Xác nhận sự kiện quyền chính thức (cổ tức tiền mặt nếu không đổi số CP, hoặc thông báo điều chỉnh số CP mới từ VSDC/Sở giao dịch)."
    },
    "RESEARCH_PRESENTATION_NOT_ALLOWED": {
      viSao: "Kiểm tra tính toàn vẹn mẫu số không cho phép đưa chỉ tiêu này vào sàng lọc (chỉ quan sát).",
      canGi: "Mẫu số tài chính đạt chuẩn toàn vẹn và đồng bộ kỳ/phạm vi."
    },
    "PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED": {
      viSao: "Chưa có quyền phân phối LOCAL được phê duyệt cho trường dữ liệu từ nguồn này.",
      canGi: "Phê duyệt quyền sử dụng LOCAL cho nguồn và trường dữ liệu tương ứng."
    },
    "PUBLIC_PROVIDER_DERIVED_NUMBERS_STATUS_ONLY": {
      viSao: "Nguồn này chỉ được phép hiển thị trạng thái, không cấp quyền hiển thị số liệu trên bề mặt này.",
      canGi: "Quyền phân phối ở mức ALLOWED trên bề mặt LOCAL."
    },
    "V_OWNER_SURFACE_RIGHTS_DENIED": {
      viSao: "Quyền hiển thị dữ liệu V-OWNER không được cấp cho bề mặt hiện tại.",
      canGi: "Xác nhận cấu hình quyền bề mặt LOCAL cho nguồn V-OWNER."
    },
    "V_OWNER_RIGHTS_UNAUTHORIZED": {
      viSao: "Không xác thực được chứng nhận quyền sử dụng snapshot V-OWNER.",
      canGi: "Tệp cấu hình quyền V-OWNER hợp lệ và khớp chữ ký."
    }
  };

  // Lower rank = more specific root cause shown first inside a compact table cell.
  var BLOCKER_PRIORITY = {
    "CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION": 1,
    "STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS": 1,
    "MARKET_CAP_MONETARY_BASIS_UNAVAILABLE": 2,
    "PROVIDER_FIELD_SEMANTIC_BLOCKED": 2,
    "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED": 2,
    "PARENT_PROFIT_NOT_QUALIFIED": 3,
    "TTM_INPUT_UNAVAILABLE": 3,
    "VALUATION_INPUT_BLOCKED": 3
  };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmtInt(n) {
    return Number(n || 0).toLocaleString("vi-VN");
  }
  function explainCode(rawCode) {
    var code = String(rawCode == null ? "" : rawCode).trim();
    if (!code) return { code: "", viSao: "Chưa có dữ liệu.", canGi: "", known: false };
    if (Object.prototype.hasOwnProperty.call(REASON_EXPLANATIONS, code)) {
      var hit = REASON_EXPLANATIONS[code];
      return { code: code, viSao: hit.viSao, canGi: hit.canGi, known: true };
    }
    if (code.indexOf("WARNING:") === 0) {
      var inner = code.slice("WARNING:".length);
      if (Object.prototype.hasOwnProperty.call(REASON_EXPLANATIONS, inner)) {
        var warnHit = REASON_EXPLANATIONS[inner];
        return { code: code, viSao: warnHit.viSao, canGi: warnHit.canGi, known: true };
      }
    }
    if (code.indexOf("vsdc_entitlement_notice_after_provider_observation:") === 0) {
      var vsdc = REASON_EXPLANATIONS["vsdc_entitlement_notice_after_provider_observation"];
      var ref = code.slice("vsdc_entitlement_notice_after_provider_observation:".length);
      return { code: code, viSao: vsdc.viSao + (ref ? " (" + ref + ")" : ""), canGi: vsdc.canGi, known: true };
    }
    if (code.indexOf("REGISTRATION_INVALIDATED_BY_SHARE_EVENT:") === 0) {
      var regEv = REASON_EXPLANATIONS["REGISTRATION_INVALIDATED_BY_SHARE_EVENT"];
      var detail = code.slice("REGISTRATION_INVALIDATED_BY_SHARE_EVENT:".length);
      return { code: code, viSao: regEv.viSao + (detail ? " (" + detail + ")" : ""), canGi: regEv.canGi, known: true };
    }
    if (code.indexOf("SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP:") === 0) {
      var gapEv = REASON_EXPLANATIONS["SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP"];
      var gapDetail = code.slice("SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP:".length);
      return { code: code, viSao: gapEv.viSao + (gapDetail ? " (" + gapDetail + ")" : ""), canGi: gapEv.canGi, known: true };
    }
    if (code.indexOf("PROVIDER_FIELD_NOT_AVAILABLE:") === 0) {
      var field = code.slice("PROVIDER_FIELD_NOT_AVAILABLE:".length);
      return {
        code: code,
        viSao: "Nguồn dữ liệu không có trường tài chính bắt buộc (" + field + ").",
        canGi: "BCTC từ nguồn có đầy đủ trường " + field + " đạt chuẩn.",
        known: true
      };
    }
    if (code.indexOf("PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:") === 0) {
      var per = code.slice("PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:".length);
      return {
        code: code,
        viSao: "Không có dữ liệu BCTC thuộc kỳ yêu cầu (" + per + ") đạt chuẩn.",
        canGi: "BCTC kỳ " + per + " đạt chuẩn nguồn, phạm vi và đơn vị VND.",
        known: true
      };
    }
    if (code.indexOf("PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:") === 0) {
      var sector = code.slice("PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:".length);
      return {
        code: code,
        viSao: "Chưa ánh xạ dòng lợi nhuận cổ đông công ty mẹ cho mẫu BCTC ngành " + sector + ".",
        canGi: "Ánh xạ chính xác dòng lợi nhuận công ty mẹ trên mẫu BCTC ngành " + sector + ".",
        known: true
      };
    }
    return { code: code, viSao: code, canGi: "", known: false };
  }
  function codeRank(c) {
    if (c && (c.indexOf("REGISTRATION_INVALIDATED_BY_SHARE_EVENT:") === 0
        || c.indexOf("SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP:") === 0)) {
      return -1;
    }
    return Object.prototype.hasOwnProperty.call(BLOCKER_PRIORITY, c) ? BLOCKER_PRIORITY[c] : 0;
  }
  function pickPrimaryCode(codes) {
    if (!codes || !codes.length) return "";
    var best = codes[0];
    var bestRank = codeRank(best);
    for (var i = 1; i < codes.length; i++) {
      var c = codes[i];
      var r = codeRank(c);
      if (r < bestRank) {
        best = c;
        bestRank = r;
      }
    }
    return best;
  }
  function formatReasonTooltipLine(code) {
    var ex = explainCode(code);
    if (!ex.known) return "- " + ex.code;
    return "- Vì sao: " + ex.viSao + (ex.canGi ? " | Cần gì: " + ex.canGi : "") + " [" + ex.code + "]";
  }
  function formatReasonInline(code, extraCount) {
    var ex = explainCode(code);
    var suffix = extraCount > 0 ? " (+" + extraCount + " lý do khác)" : "";
    var open = '<details class="lv-reason text-muted" style="font-size:0.72rem;line-height:1.25;text-align:left;white-space:normal">'
      + '<summary style="text-align:right;cursor:pointer">Lý do</summary>';
    if (!ex.known) {
      return open + '<span class="lv-raw-code">' + esc(ex.code) + "</span>" + esc(suffix) + "</details>";
    }
    return open
      + "<div><b>Vì sao:</b> " + esc(ex.viSao) + esc(suffix) + "</div>"
      + (ex.canGi ? "<div><b>Cần gì:</b> " + esc(ex.canGi) + "</div>" : "")
      + '<div class="lv-raw-code" style="font-size:0.64rem;opacity:0.75">' + esc(ex.code) + "</div>"
      + "</details>";
  }
  function isLocalSurface() {
    if (window.VSSessionCoherence && typeof window.VSSessionCoherence.isLocalSurface === "function") {
      return window.VSSessionCoherence.isLocalSurface();
    }
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO;
    return Boolean(info && String(info.publication_surface || "").trim().toUpperCase() === "LOCAL");
  }
  function displayValue(col, cell) {
    if (!cell || typeof cell.value !== "number" || !isFinite(cell.value)) return null;
    return col.pct ? cell.value * 100 : cell.value;
  }
  function hasWarning(cell) {
    return Boolean(cell && ((cell.warnings && cell.warnings.length) || cell.consistency_status === "INCONSISTENT"));
  }

  var PROVIDER_LABELS = { VietstockOwner: "Vietstock (tài khoản Owner)", AlgolabOwner: "Algolab (tài khoản Owner)" };
  function providerLabel(provider) {
    return provider ? (Object.prototype.hasOwnProperty.call(PROVIDER_LABELS, provider) ? PROVIDER_LABELS[provider] : provider) : "";
  }
  function tooltip(cell, hint) {
    if (!cell) return "Chưa có dữ liệu";
    var parts = ["Phương pháp: " + (cell.method || "?")];
    if (cell.value == null) {
      parts.push("Trạng thái: " + (cell.status || "UNAVAILABLE"));
      if (cell.blocker_reason_codes && cell.blocker_reason_codes.length) {
        parts.push("Lý do chặn:");
        cell.blocker_reason_codes.forEach(function (code) { parts.push(formatReasonTooltipLine(code)); });
      }
      if (cell.distribution_reason) {
        parts.push("Quyền phân phối:");
        parts.push(formatReasonTooltipLine(cell.distribution_reason));
      }
      return parts.join("\n");
    }
    if (cell.provider || cell.tier) parts.push("Nguồn: " + (providerLabel(cell.provider) || "?") + " / " + (cell.tier || "?"));
    if (cell.label) parts.push(cell.label);
    if (cell.reporting_period || cell.period_end) parts.push("Kỳ: " + (cell.reporting_period || "?") + " (đến " + (cell.period_end || "?") + ")");
    if (cell.calculation_basis) parts.push("Cơ sở: " + cell.calculation_basis);
    if (cell.share_basis_date) parts.push("Số CP tại: " + cell.share_basis_date);
    if (cell.equity_basis) parts.push("Cơ sở vốn chủ sở hữu: " + cell.equity_basis);
    if (typeof cell.normalized_value === "number") parts.push("P/E chuẩn hóa (quý lợi nhuận đột biến thay bằng trung vị 3 quý còn lại): " + cell.normalized_value.toFixed(2));
    if (cell.consistency_status) {
      parts.push("Nhất quán: " + cell.consistency_status);
      if (cell.consistency_reasons && cell.consistency_reasons.length) {
        cell.consistency_reasons.forEach(function (code) { parts.push(formatReasonTooltipLine(code)); });
      }
    }
    if (cell.warnings && cell.warnings.length) {
      parts.push("Cảnh báo:");
      cell.warnings.forEach(function (code) { parts.push(formatReasonTooltipLine(code)); });
    }
    if (cell.screen_eligible === false) {
      parts.push("CHỈ QUAN SÁT — không đủ điều kiện sàng lọc:");
      (cell.screen_ineligible_reasons || []).forEach(function (code) { parts.push(formatReasonTooltipLine(code)); });
    }
    if (hint && hint.ttm_window === cell.reporting_period && Array.isArray(hint.flags)) {
      hint.flags.forEach(function (flag) {
        var quarter = flag.quarter.split("-Q");
        var label = flag.kind === "FINANCIAL" ? "doanh thu tài chính cao hơn mức thường lệ, phần vượt bằng"
          : (flag.printed_amount < 0 ? "lỗ khác bằng" : "lãi khác bằng");
        parts.push("Gợi ý tự động — quý " + quarter[1] + "/" + quarter[0] + ": " + label + " "
          + (flag.ratio * 100).toLocaleString("vi-VN", {maximumFractionDigits: 0}) + "% lợi nhuận trước thuế 4 quý. "
          + (flag.filing_read ? "Đã đọc báo cáo gốc." : "Chưa đọc báo cáo gốc."));
      });
    }
    return parts.join("\n");
  }
  function eligible(cell) { return Boolean(cell && cell.screen_eligible === true); }
  function sourceText(cell) {
    return ((providerLabel(cell.provider).replace(" (tài khoản Owner)", "") || cell.tier || cell.method || "") + " " + (cell.reporting_period || "")).trim();
  }
  // The source most figures of a row share is printed once, under the ticker.
  function rowSource(row) {
    var counts = {}, best = "";
    COLS.forEach(function (c) {
      var cell = row.metrics && row.metrics[c.key];
      if (displayValue(c, cell) == null) return;
      var text = sourceText(cell);
      counts[text] = (counts[text] || 0) + 1;
      if (!best || counts[text] > counts[best]) best = text;
    });
    return best;
  }
  function cellHtml(col, cell, hint, shared) {
    var v = displayValue(col, cell);
    if (v == null) {
      var codes = (cell && cell.blocker_reason_codes && cell.blocker_reason_codes.length)
        ? cell.blocker_reason_codes
        : (cell && cell.distribution_reason ? [cell.distribution_reason] : []);
      var reasonHtml = "";
      if (codes.length) {
        reasonHtml = formatReasonInline(pickPrimaryCode(codes), codes.length - 1);
      } else {
        reasonHtml = '<div class="lv-reason text-muted" style="font-size:0.72rem;text-align:left">Chưa có dữ liệu'
          + (cell && cell.status ? ' <span class="lv-raw-code" style="font-size:0.64rem;opacity:0.75">' + esc(cell.status) + "</span>" : "") + "</div>";
      }
      return '<td class="text-end" data-lv-key="' + col.key + '" data-lv-eligible="" title="' + esc(tooltip(cell)) + '">'
        + '<span class="text-muted">—</span>' + reasonHtml + "</td>";
    }
    var observe = !eligible(cell);
    var text = esc(v.toLocaleString("vi-VN", { minimumFractionDigits: col.digits, maximumFractionDigits: col.digits }));
    if (observe) text = '<span class="text-muted" style="text-decoration:underline dotted">' + text + "</span>";
    var own = sourceText(cell);
    var src = own === shared ? "" : '<div class="text-muted" style="font-size:0.7rem">' + esc(own) + "</div>";
    if (typeof cell.normalized_value === "number") src += '<div class="text-muted" style="font-size:0.7rem">chuẩn hóa ' + esc(cell.normalized_value.toLocaleString("vi-VN", { minimumFractionDigits: col.digits, maximumFractionDigits: col.digits })) + "</div>";
    var obsReason = "";
    if (observe && cell.screen_ineligible_reasons && cell.screen_ineligible_reasons.length) {
      obsReason = formatReasonInline(cell.screen_ineligible_reasons[0], cell.screen_ineligible_reasons.length - 1);
    }
    return '<td class="text-end" data-lv-key="' + col.key + '" data-lv-eligible="' + String(!observe) + '" title="' + esc(tooltip(cell, hint)) + '">' + text
      + (observe ? ' <span class="badge-soft bs-amber" aria-label="chỉ quan sát">quan sát</span>' : "") + src + obsReason + "</td>";
  }
  var SHARE_STATUS_LABEL = {
    OFFICIAL_REGISTERED_SHARES: "Chính thức",
    PROVIDER_REPORTED_LAGGED: "Nhà cung cấp, có độ trễ",
    REVIEWED_ISSUER_SHARES: "Thông báo của công ty, đã đối chiếu",
    PROVIDER_REPORTED_STALE: "Nhà cung cấp, đã cũ"
  };
  function shareStatusHtml(code) {
    var known = Object.prototype.hasOwnProperty.call(SHARE_STATUS_LABEL, code);
    return '<td class="text-end" title="' + esc(code) + '">' + esc(known ? SHARE_STATUS_LABEL[code] : code) + "</td>";
  }
  function rowWarningsHtml(warnings) {
    if (!warnings || !warnings.length) return '<td class="text-end"></td>';
    var tip = warnings.map(formatReasonTooltipLine).join("\n");
    return '<td class="text-end" title="' + esc(tip) + '">' + formatReasonInline(warnings[0], warnings.length - 1) + "</td>";
  }
  function summarizeCoverage(payload) {
    var rows = Array.isArray(payload && payload.rows) ? payload.rows : [];
    var total = (payload && typeof payload.evaluated_ticker_count === "number" && payload.evaluated_ticker_count > 0)
      ? payload.evaluated_ticker_count : rows.length;
    var cov = (payload && payload.coverage) || {};
    var ok = (payload && payload.screen_eligible_coverage) || {};
    var methods = COLS.map(function (c) {
      var usable = 0;
      if (typeof cov[c.key] === "number") {
        usable = cov[c.key];
      } else {
        rows.forEach(function (r) {
          if (displayValue(c, r && r.metrics && r.metrics[c.key]) != null) usable += 1;
        });
      }
      var eligCount = typeof ok[c.key] === "number" ? ok[c.key] : null;
      return { key: c.key, label: c.label, usable: usable, total: total, eligible: eligCount };
    });
    var codeCells = {};
    var codeTickers = {};
    var blockedCells = 0;
    rows.forEach(function (r) {
      var seenInRow = {};
      COLS.forEach(function (c) {
        var cell = r && r.metrics && r.metrics[c.key];
        if (!cell || displayValue(c, cell) != null) return;
        blockedCells += 1;
        var list = (cell.blocker_reason_codes && cell.blocker_reason_codes.length)
          ? cell.blocker_reason_codes
          : (cell.distribution_reason ? [cell.distribution_reason] : []);
        list.forEach(function (code) {
          codeCells[code] = (codeCells[code] || 0) + 1;
          if (!seenInRow[code]) {
            seenInRow[code] = true;
            codeTickers[code] = (codeTickers[code] || 0) + 1;
          }
        });
      });
    });
    var topCauses = Object.keys(codeCells).map(function (code) {
      return {
        code: code,
        count: codeCells[code],
        tickerCount: codeTickers[code] || 0,
        explanation: explainCode(code)
      };
    }).sort(function (a, b) {
      return (b.count - a.count) || a.code.localeCompare(b.code);
    }).slice(0, 3);
    return {
      total: total,
      loadedRows: rows.length,
      withoutAnyValue: Math.max(0, total - rows.length),
      blockedCells: blockedCells,
      methods: methods,
      topCauses: topCauses
    };
  }
  function renderSummaryHtml(summary) {
    var methodChips = summary.methods.map(function (m) {
      var eligNote = (m.eligible != null && m.eligible !== m.usable)
        ? ' <span class="text-muted">(' + esc(fmtInt(m.eligible)) + " đủ lọc)</span>" : "";
      return '<span class="badge-soft bs-blue" style="font-weight:normal">'
        + "<b>" + esc(m.label) + ":</b> " + esc(fmtInt(m.usable)) + "/" + esc(fmtInt(m.total)) + eligNote + "</span>";
    }).join(" ");
    var causesHtml = "";
    if (summary.topCauses.length) {
      causesHtml = '<details class="cockpit-note mt-1"><summary style="cursor:pointer"><b>Top 3 nguyên nhân chặn phổ biến</b> (trên '
        + esc(fmtInt(summary.loadedRows)) + " mã trong bảng, " + esc(fmtInt(summary.blockedCells)) + " ô bị chặn"
        + (summary.withoutAnyValue > 0 ? "; còn " + esc(fmtInt(summary.withoutAnyValue)) + " mã chưa có chỉ tiêu nào" : "")
        + ')</summary><ol class="mb-0 ps-3 mt-1">'
        + summary.topCauses.map(function (item) {
          var ex = item.explanation;
          var desc = ex.known
            ? esc(ex.viSao) + (ex.canGi ? " <b>Cần gì:</b> " + esc(ex.canGi) : "")
            : esc(item.code);
          return '<li title="' + esc(formatReasonTooltipLine(item.code)) + '">'
            + desc + " — <b>" + esc(fmtInt(item.count)) + " ô</b> (" + esc(fmtInt(item.tickerCount)) + " mã) "
            + '<span class="lv-raw-code text-muted" style="font-size:0.7rem">[' + esc(item.code) + "]</span></li>";
        }).join("")
        + "</ol></details>";
    } else {
      causesHtml = '<div class="cockpit-note mt-1">Không có ô chỉ tiêu nào bị chặn trong bảng đã tải.</div>';
    }
    return '<div class="d-flex flex-wrap gap-1 align-items-center"><span class="cockpit-note me-1"><b>Độ phủ (dùng được / tổng):</b></span>'
      + methodChips + "</div>" + causesHtml;
  }

  function render(payload) {
    var section = document.getElementById("local-valuation-section");
    if (!section) return;
    section.hidden = false;
    var badge = document.getElementById("local-valuation-badge");
    var meta = document.getElementById("local-valuation-meta");
    var summaryEl = document.getElementById("local-valuation-summary");
    if (!summaryEl && meta && meta.parentNode) {
      summaryEl = document.createElement("div");
      summaryEl.id = "local-valuation-summary";
      summaryEl.className = "mb-2";
      meta.parentNode.insertBefore(summaryEl, meta.nextSibling);
    }
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {};
    if (!payload || payload.status !== "AVAILABLE") {
      badge.textContent = "Chưa có dữ liệu";
      meta.textContent = "Chỉ mục định giá LOCAL chưa sẵn sàng: " + ((payload && payload.reason) || "UNAVAILABLE");
      if (summaryEl) summaryEl.innerHTML = "";
      return;
    }
    if (info.market_session && payload.session !== info.market_session) {
      badge.textContent = "Lệch phiên";
      meta.textContent = "Chỉ mục định giá thuộc phiên " + payload.session + " khác phiên dashboard " + info.market_session + "; không hiển thị.";
      if (summaryEl) summaryEl.innerHTML = "";
      return;
    }
    badge.textContent = "Phiên " + payload.session;
    var ownerSnap = (payload.source || {}).vietstock_owner_snapshot;
    var ownerTag = ownerSnap && ownerSnap.rows_sha256 ? " · V-OWNER " + esc(String(ownerSnap.rows_sha256).slice(0, 12)) : "";
    meta.innerHTML = "Nguồn: " + esc((payload.source || {}).file) + ownerTag + " · " + esc(fmtInt(payload.ticker_count))
      + " mã có ít nhất một chỉ tiêu (trên " + esc(fmtInt(payload.evaluated_ticker_count)) + " mã được đánh giá). "
      + "Giá trị “quan sát” (bất nhất kỳ, có cảnh báo, chất lượng lợi nhuận hoặc xung đột giá/số cổ phiếu chưa giải quyết) không được dùng để lọc trừ khi bật tùy chọn.";
    var summary = summarizeCoverage(payload);
    if (summaryEl) summaryEl.innerHTML = renderSummaryHtml(summary);

    var toolbar = document.getElementById("local-valuation-toolbar");
    toolbar.innerHTML = '<label class="cockpit-note">Tìm mã <input id="lv-query" type="search" placeholder="Mã" style="width:6em"></label>'
      + '<label class="cockpit-note">Chỉ mã có <select id="lv-has"><option value="">Tất cả</option>'
      + COLS.map(function (c) { return '<option value="' + c.key + '">' + esc(c.label) + "</option>"; }).join("") + "</select></label>"
      + COLS.map(function (c) {
        return '<label class="cockpit-note">' + esc(c.label) + ' <input type="number" step="any" placeholder="từ" data-lv-min="' + c.key + '" style="width:5em">'
          + ' <input type="number" step="any" placeholder="đến" data-lv-max="' + c.key + '" style="width:5em"></label>';
      }).join("")
      + '<label class="cockpit-note"><input type="checkbox" id="lv-include-observe"> Lọc cả giá trị chỉ quan sát</label>'
      + '<label class="cockpit-note"><input type="checkbox" id="lv-no-warn"> Ẩn mã có cảnh báo</label>'
      + '<span class="badge-soft bs-blue" id="lv-count"></span>';

    var rows = (payload.rows || []).map(function (row) {
      var out = { ticker: row.ticker, share_status: row.share_status || "", warn: (row.row_warnings || []).join(", "), row: row, filled: 0, anyWarn: (row.row_warnings || []).length > 0 };
      COLS.forEach(function (c) {
        var cell = row.metrics && row.metrics[c.key];
        out[c.key] = displayValue(c, cell);
        out[c.key + "__ok"] = out[c.key] != null && eligible(cell);
        if (out[c.key] != null) out.filled += 1;
        if (out[c.key] != null && (hasWarning(cell) || !eligible(cell))) out.anyWarn = true;
      });
      return out;
    });
    var sortKey = "filled", sortDir = -1;  // the rows with the most figures first
    var table = document.getElementById("tblLocalValuation");
    var head = [{ key: "ticker", label: "Mã" }].concat(COLS).concat([{ key: "share_status", label: "Trạng thái số CP" }, { key: "warn", label: "Cảnh báo dòng" }]);
    table.tHead.innerHTML = "<tr>" + head.map(function (h) {
      return '<th role="button" tabindex="0" data-lv-sort="' + h.key + '" class="' + (h.key === "ticker" ? "sticky-col" : "text-end") + '" style="cursor:pointer">' + esc(h.label) + '<span data-lv-arrow></span></th>';
    }).join("") + "</tr>";

    function num(el) { var v = el && el.value !== "" ? Number(el.value) : null; return v == null || isNaN(v) ? null : v; }
    function visible(r) {
      var q = (document.getElementById("lv-query").value || "").trim().toUpperCase();
      if (q && r.ticker.indexOf(q) !== 0) return false;
      var includeObserve = document.getElementById("lv-include-observe").checked;
      function usable(key) { return r[key] != null && (includeObserve || r[key + "__ok"]); }
      var has = document.getElementById("lv-has").value;
      if (has && !usable(has)) return false;
      if (document.getElementById("lv-no-warn").checked && r.anyWarn) return false;
      for (var j = 0; j < COLS.length; j++) {
        var key = COLS[j].key;
        var lo = num(toolbar.querySelector('[data-lv-min="' + key + '"]'));
        var hi = num(toolbar.querySelector('[data-lv-max="' + key + '"]'));
        if (lo == null && hi == null) continue;
        if (!usable(key)) return false;
        if (lo != null && r[key] < lo) return false;
        if (hi != null && r[key] > hi) return false;
      }
      return true;
    }
    function compare(a, b) {
      var x = a[sortKey], y = b[sortKey];
      if (x == null || x === "") return (y == null || y === "") ? a.ticker.localeCompare(b.ticker) : 1;
      if (y == null || y === "") return -1;
      if (typeof x === "number" && typeof y === "number") return (x - y) * sortDir || a.ticker.localeCompare(b.ticker);
      return String(x).localeCompare(String(y)) * sortDir;
    }
    function draw() {
      var shown = rows.filter(visible).sort(compare);
      document.getElementById("lv-count").textContent = shown.length + " mã" + (shown.length > MAX_ROWS ? " (hiển thị " + MAX_ROWS + " đầu)" : "");
      table.tBodies[0].innerHTML = shown.slice(0, MAX_ROWS).map(function (r) {
        var shared = rowSource(r.row);
        return '<tr data-lv-ticker="' + esc(r.ticker) + '"><td class="sticky-col"><a href="investment-workspace.html?ticker=' + encodeURIComponent(r.ticker) + '&view=dossier">' + esc(r.ticker) + "</a>"
          + (shared ? '<div class="text-muted" style="font-size:0.7rem">' + esc(shared) + "</div>" : "") + "</td>"
          + COLS.map(function (c) { return cellHtml(c, r.row.metrics && r.row.metrics[c.key], c.key === "pe_ttm" ? r.row.profit_mix_hint : null, shared); }).join("")
          + shareStatusHtml(r.share_status)
          + rowWarningsHtml(r.row.row_warnings) + "</tr>";
      }).join("");
      table.tHead.querySelectorAll("[data-lv-sort]").forEach(function (th) {
        th.querySelector("[data-lv-arrow]").textContent = th.getAttribute("data-lv-sort") === sortKey ? (sortDir > 0 ? " ▲" : " ▼") : "";
        th.setAttribute("aria-sort", th.getAttribute("data-lv-sort") === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
      });
    }
    table.tHead.querySelectorAll("[data-lv-sort]").forEach(function (th) {
      function activate() {
        var key = th.getAttribute("data-lv-sort");
        if (key === sortKey) sortDir = -sortDir; else { sortKey = key; sortDir = 1; }
        draw();
      }
      th.addEventListener("click", activate);
      th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); activate(); } });
    });
    toolbar.querySelectorAll("input, select").forEach(function (el) {
      el.addEventListener("input", draw);
      el.addEventListener("change", draw);
    });
    draw();
    window.LOCAL_VALUATION_VIEW = {
      rows: rows,
      draw: draw,
      visibleCount: function () { return rows.filter(visible).length; },
      summary: summary,
      summarizeCoverage: summarizeCoverage,
      explainCode: explainCode,
      REASON_EXPLANATIONS: REASON_EXPLANATIONS
    };
  }

  function boot() {
    if (!isLocalSurface()) return;
    // The page itself reads the same file: share its request when the shared loader is there.
    var shared = window.VSValueFormat && window.VSValueFormat.loadSharedJson;
    (typeof shared === "function"
      ? shared("data/local_valuation_index.json")
      : fetch("data/local_valuation_index.json", { cache: "no-cache" })
        .then(function (res) { if (!res.ok) throw new Error("HTTP_" + res.status); return res.json(); }))
      .then(render)
      .catch(function () {
        // file:// fallback: load the JS copy only when fetch is unavailable.
        var tag = document.createElement("script");
        tag.src = "data/local_valuation_index.js";
        tag.onload = function () { render(window.LOCAL_VALUATION_INDEX || null); };
        tag.onerror = function () { render(null); };
        document.head.appendChild(tag);
      });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
"""


def mount_local_valuation_view(output_dir: Path) -> bool:
    """Mount the LOCAL-only section into the private copy of the discovery page (never web_dir).

    Idempotent; writes the JS asset. Returns True when the HTML was changed.
    """
    js_target = Path(output_dir) / "assets" / "js" / "private-local-valuation.js"
    raw = LOCAL_VALUATION_JS.encode("utf-8")
    js_target.parent.mkdir(parents=True, exist_ok=True)
    if not js_target.is_file() or js_target.read_bytes() != raw:
        atomic_write_file(js_target, raw)
    page = Path(output_dir) / MOUNT_PAGE
    if not page.is_file():
        return False
    original = page.read_text(encoding="utf-8")
    if MOUNT_MARKER in original or MOUNT_ANCHOR not in original or "</body>" not in original:
        return False
    updated = original.replace(MOUNT_ANCHOR, MOUNT_ANCHOR + SECTION_HTML, 1)
    updated = updated.replace("</body>", SCRIPTS_HTML + "</body>", 1)
    page.write_text(updated, encoding="utf-8", newline="\n")
    return True
