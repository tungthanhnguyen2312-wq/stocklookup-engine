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
    if consistency.get("status"):
        cell["consistency_status"] = consistency.get("status")
        cell["consistency_reasons"] = _codes(consistency.get("reason_codes"))
    if method_id in PB_METHODS:
        cell["equity_basis"] = _equity_basis(item)
    if not usable:
        # Compact unavailable cell: why it is missing, never a value (missing != 0).
        cell = {"value": None, "status": item.get("status"), "method": method_id,
                "blocker_reason_codes": _codes(item.get("blocker_reason_codes"))[:6]}
        if item.get("distribution_reason"):
            cell["distribution_reason"] = item.get("distribution_reason")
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
        if price_hold and name in PRICE_BASED_COLUMNS:
            reasons.append(PRICE_BASIS_UNPROVEN)
        cell["screen_eligible"] = not reasons
        cell["screen_ineligible_reasons"] = reasons
    share_status = record.get("share_status")
    return {
        "ticker": ticker,
        "entity_class": record.get("entity_class"),
        "share_status": share_status if isinstance(share_status, str) else None,
        "row_warnings": row_warnings,
        "review_hold": hold,
        "price_basis_review": price_hold,
        "metrics": cells,
    }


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
) -> dict[str, Any]:
    """Stream the evaluated valuation context into a LOCAL index. Fail-soft: UNAVAILABLE + reason."""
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
                            rows.append(index_record(str(ticker), record, rights=rights))
                elif key in {"contract_version", "artifact_identity", "artifact_sha256", "requested_at", "vietstock_owner_snapshot"}:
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
    rows = [row for row in rows if any((cell or {}).get("value") is not None for cell in row["metrics"].values())]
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


def apply_earnings_quality(payload: Mapping[str, Any], trends: Mapping[str, Any] | None) -> dict[str, Any]:
    """L7: gate TTM-earnings columns on the existing L4 earnings-quality checks (LOCAL only).

    A headline P/E/EPS/ROE/ROA TTM built on a detected single-quarter profit spike, or a P/E whose
    earnings are not backed by cash (EARNINGS_NOT_BACKED_BY_CASH, including the one-quarter OCF
    case), stays visible but is observe-only, so a value trap cannot sort as the cheapest name.
    The normalized P/E (spike quarter replaced by the median of the other TTM quarters) is shown
    alongside, never in place of the headline. Applied only when L4 is AVAILABLE for the same
    session and V-OWNER snapshot, and only to cells whose TTM window equals the L4 window.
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
                if not isinstance(cell, dict) or not _finite_positive(cell.get("value")):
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
    out["earnings_quality_overlay"] = overlay
    return _identity(out)


def js_fallback(payload: Mapping[str, Any]) -> str:
    return ("window.LOCAL_VALUATION_INDEX = "
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n")




MOUNT_MARKER = "<!-- L1_PRIVATE_LOCAL_VALUATION_MOUNT -->"
MOUNT_PAGE = "investment-workspace.html"  # canonical discovery page (screener.html redirects to ?view=explore)
MOUNT_ANCHOR = '<div id="ws-view-explore" data-ws-view role="tabpanel" aria-labelledby="ws-tab-explore" hidden>'

SECTION_HTML = (
    f"\n      {MOUNT_MARKER}\n"
    '      <section class="cockpit-section card mb-4" id="local-valuation-section" aria-labelledby="local-valuation-heading" hidden>'
    '<div class="card-header d-flex justify-content-between align-items-center">'
    '<h5 class="mb-0" id="local-valuation-heading">Định giá &amp; hiệu quả theo từng chỉ tiêu (LOCAL)</h5>'
    '<span id="local-valuation-badge" class="badge-soft bs-blue">Đang tải…</span></div><div class="card-body">\n'
    '        <p class="cockpit-note" id="local-valuation-meta"></p>\n'
    '        <div class="d-flex flex-wrap gap-2 mb-2" id="local-valuation-toolbar" aria-label="Lọc theo chỉ tiêu"></div>\n'
    '        <div class="table-responsive ws-list-scroll"><table class="cockpit-table ws-compact-table" id="tblLocalValuation">'
    '<thead></thead><tbody></tbody></table></div>\n'
    '        <p class="cockpit-note mt-2">Chỉ hiển thị giá trị do engine tính (trạng thái RESEARCH_USABLE) sau phép chiếu quyền LOCAL. '
    'Không chấm điểm, không xếp hạng tổng hợp, không phải khuyến nghị giao dịch. “—” = chưa có dữ liệu (không phải 0). '
    'Bấm tiêu đề cột để sắp xếp; rê chuột lên ô để xem nguồn, kỳ, cơ sở tính, ngày số cổ phiếu và cảnh báo.</p>\n'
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

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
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
  function tooltip(cell) {
    if (!cell) return "Chưa có dữ liệu";
    var parts = ["Phương pháp: " + (cell.method || "?")];
    if (cell.value == null) {
      parts.push("Trạng thái: " + (cell.status || "UNAVAILABLE"));
      if (cell.blocker_reason_codes && cell.blocker_reason_codes.length) parts.push("Lý do: " + cell.blocker_reason_codes.join(", "));
      if (cell.distribution_reason) parts.push("Quyền: " + cell.distribution_reason);
      return parts.join("\n");
    }
    if (cell.provider || cell.tier) parts.push("Nguồn: " + (cell.provider || "?") + " / " + (cell.tier || "?"));
    if (cell.label) parts.push(cell.label);
    if (cell.reporting_period || cell.period_end) parts.push("Kỳ: " + (cell.reporting_period || "?") + " (đến " + (cell.period_end || "?") + ")");
    if (cell.calculation_basis) parts.push("Cơ sở: " + cell.calculation_basis);
    if (cell.share_basis_date) parts.push("Số CP tại: " + cell.share_basis_date);
    if (cell.equity_basis) parts.push("Cơ sở vốn chủ sở hữu: " + cell.equity_basis);
    if (typeof cell.normalized_value === "number") parts.push("P/E chuẩn hóa (quý lợi nhuận đột biến thay bằng trung vị 3 quý còn lại): " + cell.normalized_value.toFixed(2));
    if (cell.consistency_status) parts.push("Nhất quán: " + cell.consistency_status + (cell.consistency_reasons && cell.consistency_reasons.length ? " [" + cell.consistency_reasons.join(", ") + "]" : ""));
    if (cell.warnings && cell.warnings.length) parts.push("Cảnh báo: " + cell.warnings.join(", "));
    if (cell.screen_eligible === false) parts.push("CHỈ QUAN SÁT — không đủ điều kiện sàng lọc: " + (cell.screen_ineligible_reasons || []).join(", "));
    return parts.join("\n");
  }
  function eligible(cell) { return Boolean(cell && cell.screen_eligible === true); }
  function cellHtml(col, cell) {
    var v = displayValue(col, cell);
    var observe = v != null && !eligible(cell);
    var text = v == null ? '<span class="text-muted">—</span>'
      : esc(v.toLocaleString("vi-VN", { minimumFractionDigits: col.digits, maximumFractionDigits: col.digits }));
    if (observe) text = '<span class="text-muted" style="text-decoration:underline dotted">' + text + "</span>";
    var src = v == null ? "" : '<div class="text-muted" style="font-size:0.7rem">' + esc((cell.provider || cell.tier || cell.method || "") + " " + (cell.reporting_period || "")) + "</div>";
    if (v != null && typeof cell.normalized_value === "number") src += '<div class="text-muted" style="font-size:0.7rem">chuẩn hóa ' + esc(cell.normalized_value.toFixed(col.digits)) + "</div>";
    return '<td class="text-end" data-lv-key="' + col.key + '" data-lv-eligible="' + (v == null ? "" : String(!observe)) + '" title="' + esc(tooltip(cell)) + '">' + text
      + (observe ? ' <span class="badge-soft bs-amber" aria-label="chỉ quan sát">quan sát</span>' : "") + src + "</td>";
  }

  function render(payload) {
    var section = document.getElementById("local-valuation-section");
    if (!section) return;
    section.hidden = false;
    var badge = document.getElementById("local-valuation-badge");
    var meta = document.getElementById("local-valuation-meta");
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {};
    if (!payload || payload.status !== "AVAILABLE") {
      badge.textContent = "Chưa có dữ liệu";
      meta.textContent = "Chỉ mục định giá LOCAL chưa sẵn sàng: " + ((payload && payload.reason) || "UNAVAILABLE");
      return;
    }
    if (info.market_session && payload.session !== info.market_session) {
      badge.textContent = "Lệch phiên";
      meta.textContent = "Chỉ mục định giá thuộc phiên " + payload.session + " khác phiên dashboard " + info.market_session + "; không hiển thị.";
      return;
    }
    badge.textContent = "Phiên " + payload.session;
    var cov = payload.coverage || {};
    var ok = payload.screen_eligible_coverage || {};
    var ownerSnap = (payload.source || {}).vietstock_owner_snapshot;
    var ownerTag = ownerSnap && ownerSnap.rows_sha256 ? " · V-OWNER " + esc(String(ownerSnap.rows_sha256).slice(0, 12)) : "";
    meta.innerHTML = "Nguồn: " + esc((payload.source || {}).file) + ownerTag + " · " + esc(payload.ticker_count)
      + " mã có ít nhất một chỉ tiêu (trên " + esc(payload.evaluated_ticker_count) + " mã được đánh giá) · Có giá trị / đủ điều kiện sàng lọc: "
      + COLS.map(function (c) { return esc(c.label) + " " + esc(cov[c.key] || 0) + "/" + esc(ok[c.key] || 0); }).join(" · ")
      + ". Giá trị “quan sát” (bất nhất kỳ, có cảnh báo, hoặc xung đột số cổ phiếu chưa giải quyết) không được dùng để lọc trừ khi bật tùy chọn.";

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
      var out = { ticker: row.ticker, share_status: row.share_status || "", warn: (row.row_warnings || []).join(", "), row: row, anyWarn: (row.row_warnings || []).length > 0 };
      COLS.forEach(function (c) {
        var cell = row.metrics && row.metrics[c.key];
        out[c.key] = displayValue(c, cell);
        out[c.key + "__ok"] = out[c.key] != null && eligible(cell);
        if (out[c.key] != null && (hasWarning(cell) || !eligible(cell))) out.anyWarn = true;
      });
      return out;
    });
    var sortKey = "ticker", sortDir = 1;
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
        return '<tr data-lv-ticker="' + esc(r.ticker) + '"><td class="sticky-col"><a href="investment-workspace.html?ticker=' + encodeURIComponent(r.ticker) + '&view=dossier">' + esc(r.ticker) + "</a></td>"
          + COLS.map(function (c) { return cellHtml(c, r.row.metrics && r.row.metrics[c.key]); }).join("")
          + '<td class="text-end">' + esc(r.share_status) + '</td><td class="text-end">' + esc(r.warn) + "</td></tr>";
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
    window.LOCAL_VALUATION_VIEW = { rows: rows, draw: draw, visibleCount: function () { return rows.filter(visible).length; } };
  }

  function boot() {
    if (!isLocalSurface()) return;
    fetch("data/local_valuation_index.json", { cache: "no-store" })
      .then(function (res) { if (!res.ok) throw new Error("HTTP_" + res.status); return res.json(); })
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
