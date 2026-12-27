"""LOCAL-only V-OWNER multi-period fundamental trends and value-trap warnings (L4).

Reads the exact session-frozen V-OWNER snapshot (never re-resolving ACTIVE_SNAPSHOT
when a session pin is supplied), derives multi-period fundamental series with exact
``observation_id`` provenance, computes deterministic growth/cash-conversion/balance-sheet
metrics, and emits descriptive value-trap warning flags.

No score, no rank, no buy/sell or trade instruction. PUBLIC surfaces never receive
V-OWNER numeric values.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from stocklookup_core.acquisition.artifact_io import atomic_write_file
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT, unavailable_source
from stocklookup_core.evidence.entity_classification_contract import load_layered_entity_profiles
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
from stocklookup_core.financial.vietstock_owner_export_import import (
    _SCOPE_TOKENS,
    _fold,
    _label,
    _metric,
    _quarter,
    _structured_unit,
)
from stocklookup_core.valuation.provider_research_valuation import (
    check_owner_surface_rights as _check_surface_rights,
    PUBLIC_SURFACE,
    load_owner_snapshot,
    load_rights,
)

CONTRACT_VERSION = "vowner_fundamental_trends/v1"
CONFIG_RELATIVE_PATH = "config/vowner_fundamental_trends_config.json"
DEFAULT_LEADS_RELATIVE_PATH = "config/non_recurring_research_leads.json"

TIER = "PROVIDER_RESEARCH"
SOURCE_CLASS = "V-OWNER"
ATTRIBUTION = "Vietstock Finance (Owner personal account)"
KNOWLEDGE_CLOCK = "VENDOR_DATES_ONLY_NOT_PIT"
AUTHORITY = "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION"
SURFACE = "LOCAL"
DISTRIBUTION_BOUNDARY = "LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH"

NOT_APPLICABLE_ENTITY_CLASS = "NOT_APPLICABLE_ENTITY_CLASS"
INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"

WARNING_CODES = (
    "PROFIT_DECLINE_TTM",
    "EARNINGS_NOT_BACKED_BY_CASH",
    "RECEIVABLES_OUTGROW_REVENUE",
    "INVENTORY_OUTGROW_REVENUE",
    "DEBT_UP_WHILE_OCF_DOWN",
    "DILUTION",
    "DIVIDEND_NOT_COVERED_BY_OCF",
    "NON_RECURRING_RESEARCH_LEAD",
)

# PRIVATE_DASHBOARD_INDEPENDENCE_20261212 (B1): coverage of the existing checks, so that zero
# warnings is never read as "safe". Display-only: no check semantics change, no new warning.
EVALUATED_STATUSES = frozenset({"CLEAR", "TRIGGERED"})
NOT_APPLICABLE_STATUSES = frozenset({NOT_APPLICABLE_ENTITY_CLASS, "NOT_APPLICABLE"})
ZERO_WARNINGS_NOTE = "ZERO_TRIGGERED_WARNINGS_IS_NOT_A_SAFETY_CLAIM"
ROE_TTM_METHOD = "TTM_PARENT_PAT / AVERAGE(parent_equity latest quarter, same quarter prior year)"
# Used when the export has no separate parent-equity line in either quarter (total owners' equity as reported).
ROE_TTM_METHOD_TOTAL_EQUITY = (
    "TTM_PARENT_PAT / AVERAGE(total_owners_equity_as_reported incl. NCI where present, latest quarter, same quarter prior year)"
)
DIVIDEND_COVERAGE_LIMITATIONS = (
    "TTM_OCF_COVERAGE_ONLY_NOT_MULTI_YEAR_DIVIDEND_DURABILITY",
    "VOWNER_HISTORY_STARTS_2024_SEASONALITY_NOT_ESTABLISHED",
)


def row_warning_coverage(warning_checks: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Classify one ticker's existing checks into evaluated / inconclusive / not applicable."""
    evaluated, triggered, inconclusive, not_applicable = [], [], [], []
    for code in WARNING_CODES:
        status = str((warning_checks.get(code) or {}).get("status") or INSUFFICIENT_HISTORY)
        if status in EVALUATED_STATUSES:
            evaluated.append(code)
            if status == "TRIGGERED":
                triggered.append(code)
        elif status in NOT_APPLICABLE_STATUSES:
            not_applicable.append(code)
        else:
            inconclusive.append(code)
    if triggered:
        state = "TRIGGERED"
    elif not evaluated:
        state = "NOT_EVALUABLE"
    elif inconclusive:
        state = "NO_TRIGGER_PARTIAL_COVERAGE"
    else:
        state = "NO_TRIGGER_FULL_COVERAGE"
    return {
        "state": state,
        "applicable_count": len(evaluated) + len(inconclusive),
        "evaluated_count": len(evaluated),
        "triggered": triggered,
        "inconclusive": inconclusive,
        "not_applicable": not_applicable,
    }


def summarize_warning_coverage(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Per-check status counts with explicit denominators, plus per-ticker coverage states."""
    per_check: dict[str, Any] = {}
    for code in WARNING_CODES:
        counts: dict[str, int] = {}
        for row in rows:
            status = str(((row.get("warning_checks") or {}).get(code) or {}).get("status") or INSUFFICIENT_HISTORY)
            counts[status] = counts.get(status, 0) + 1
        not_applicable = sum(v for k, v in counts.items() if k in NOT_APPLICABLE_STATUSES)
        evaluated = counts.get("CLEAR", 0) + counts.get("TRIGGERED", 0)
        per_check[code] = {
            "status_counts": dict(sorted(counts.items())),
            "ticker_count": len(rows),
            "applicable": len(rows) - not_applicable,
            "evaluated": evaluated,
            "clear": counts.get("CLEAR", 0),
            "triggered": counts.get("TRIGGERED", 0),
            "inconclusive": len(rows) - not_applicable - evaluated,
            "not_applicable": not_applicable,
        }
    states: dict[str, int] = {}
    for row in rows:
        state = (row.get("warning_coverage") or row_warning_coverage(row.get("warning_checks") or {}))["state"]
        states[state] = states.get(state, 0) + 1
    return {
        "note": ZERO_WARNINGS_NOTE,
        "ticker_count": len(rows),
        "per_check": per_check,
        "ticker_states": {key: states.get(key, 0) for key in (
            "TRIGGERED", "NO_TRIGGER_FULL_COVERAGE", "NO_TRIGGER_PARTIAL_COVERAGE", "NOT_EVALUABLE")},
    }

_PIN_REQUIRED_FIELDS = (
    "rows_sha256",
    "facts_sha256",
    "extractor_version",
    "source_class",
    "knowledge_clock",
    "rights_grant_id",
    "relative_path",
)

_DEFAULT_THRESHOLDS: dict[str, float] = {
    "profit_decline_ttm_min_growth": 0.0,
    "ocf_to_parent_pat_min_ratio": 0.5,
    "receivables_vs_revenue_max_spread": 0.15,
    "inventory_vs_revenue_max_spread": 0.15,
    "debt_up_min_growth": 0.10,
    "ocf_down_max_growth": -0.10,
    "dilution_max_share_growth_yoy": 0.05,
    "dividend_to_ocf_max_ratio": 1.0,
    # L7 earnings quality (generic, not fitted): one TTM quarter is a profit spike when its parent PAT
    # is >= 2x the median of the other three TTM quarters (or that median is <= 0), >= 2x the same
    # quarter a year earlier (or that quarter was <= 0), and its revenue is <= 1.5x the median revenue
    # of the other three quarters (the profit jump is not explained by sales).
    "profit_spike_quarter_to_median_min_ratio": 2.0,
    "profit_spike_quarter_yoy_min_ratio": 2.0,
    "profit_spike_revenue_max_ratio": 1.5,
}
# Thresholds added after the first config schema; an older config without them keeps the defaults.
_OPTIONAL_THRESHOLDS = frozenset({
    "profit_spike_quarter_to_median_min_ratio",
    "profit_spike_quarter_yoy_min_ratio",
    "profit_spike_revenue_max_ratio",
})

_DEFAULT_NON_CORPORATE_CLASSES = frozenset({"bank", "securities", "insurance", "finance_company"})

_TRACKED_BASE_METRICS = frozenset({
    "net_revenue",
    "securities_net_revenue",
    "net_interest_income",
    "parent_profit_after_tax",
    "group_profit_after_tax",
    "noncontrolling_profit",
    "operating_cash_flow",
    "borrowings_and_finance_leases_short",
    "borrowings_and_finance_leases_long",
    "parent_equity",
    "total_equity",
    "noncontrolling_equity",
    "receivables_short_term_trade",
    "inventory",
    "cash_dividends_paid",
    "qualified_share_count",
})


def _repo_root(repo_root: Path | None = None) -> Path:
    return Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]


def load_trends_config(
    repo_root: Path | None = None,
    *,
    config_path: Path | None = None,
) -> dict[str, Any]:
    if config_path is not None:
        path = Path(config_path)
    else:
        candidate = _repo_root(repo_root) / CONFIG_RELATIVE_PATH
        path = candidate if candidate.is_file() else Path(__file__).resolve().parents[2] / CONFIG_RELATIVE_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != "vowner_fundamental_trends_config/v1":
        raise ValueError("V_OWNER_TRENDS_CONFIG_INVALID")
    thresholds = dict(_DEFAULT_THRESHOLDS)
    raw_thresholds = data.get("thresholds")
    if not isinstance(raw_thresholds, Mapping):
        raise ValueError("V_OWNER_TRENDS_CONFIG_THRESHOLDS_INVALID")
    for key in _DEFAULT_THRESHOLDS:
        if key in _OPTIONAL_THRESHOLDS and key not in raw_thresholds:
            continue
        val = raw_thresholds.get(key)
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
            raise ValueError(f"V_OWNER_TRENDS_CONFIG_THRESHOLD_INVALID:{key}")
        thresholds[key] = float(val)
    na_classes = data.get("entity_classes_not_applicable_corporate_working_capital")
    if not isinstance(na_classes, list) or not all(isinstance(c, str) and c for c in na_classes):
        raise ValueError("V_OWNER_TRENDS_CONFIG_ENTITY_CLASSES_INVALID")
    return {
        **data,
        "thresholds": thresholds,
        "entity_classes_not_applicable_corporate_working_capital": sorted({c.lower().strip() for c in na_classes}),
    }


def load_non_recurring_leads(
    repo_root: Path | None = None,
    *,
    leads_path: Path | None = None,
    session: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    path = Path(leads_path) if leads_path is not None else _repo_root(repo_root) / DEFAULT_LEADS_RELATIVE_PATH
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(payload, Mapping) or payload.get("schema") != "non_recurring_research_leads/v1":
        return {}
    by_ticker: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in payload.get("leads") or ():
        if not isinstance(entry, Mapping):
            continue
        ticker = str(entry.get("ticker") or "").strip().upper()
        if not ticker:
            continue
        avail = str(entry.get("available_from_session") or "").strip()
        if session and avail and avail > session:
            continue
        by_ticker[ticker].append({
            "available_from_session": avail or None,
            "source_pointer": str(entry.get("source_pointer") or "").strip() or None,
        })
    return {t: entries for t, entries in sorted(by_ticker.items())}


def _classify_observation_metric(row: Mapping[str, Any]) -> str | None:
    """Classify one normalized V-OWNER observation into a tracked metric key."""
    base = _metric(row)  # type: ignore[arg-type]
    if base in _TRACKED_BASE_METRICS:
        return base
    statement = row.get("statement")
    family = row.get("statement_family")
    item = row.get("item") or ""
    folded = _fold(item)
    lbl = _label(item)
    ms = row.get("printed_ms_code")
    if statement == "BS" and family == "corporate":
        if lbl == "phai thu ngan han cua khach hang" and ms in ("131", None):
            return "receivables_short_term_trade"
        if folded == "iv. hang ton kho" or (ms == "140" and lbl == "hang ton kho"):
            return "inventory"
    if statement == "CF":
        if family in ("corporate", "securities") and lbl == "co tuc, loi nhuan da tra cho chu so huu":
            return "cash_dividends_paid"
        if family == "bank" and lbl == "co tuc tra cho co dong, loi nhuan da chia":
            return "cash_dividends_paid"
    # Qualified share count ONLY when explicitly provided with shares unit & qualified basis
    # (never inferred by dividing charter capital by par value).
    if (
        row.get("unit") == "shares"
        and row.get("canonical_metric") in {"share_count", "common_shares_outstanding", "weighted_average_shares"}
        and row.get("share_basis_qualified") is True
    ):
        return "qualified_share_count"
    # B1 data-quality diagnostics (raw-preserving; never modifies or blocks metrics).
    if statement == "IS" and ("lai co ban tren co phieu" in lbl or "thu nhap tren moi co phieu" in lbl):
        return "basic_eps_as_reported"
    if statement == "CF" and ("khau hao tscd" in lbl or "khau hao tai san co dinh" in lbl):
        return "depreciation_and_amortization_cf"
    if statement == "BS":
        p_fold = _fold(row.get("parent_label") or "")
        is_tangible_or_top_fa = (not p_fold) or ("tai san co dinh huu hinh" in p_fold) or p_fold.endswith("tai san co dinh")
        if lbl in {"- gia tri hao mon luy ke", "gia tri hao mon luy ke", "- gia tri khau hao luy ke (*)", "gia tri khau hao luy ke (*)", "b. hao mon tscd", "hao mon tscd"}:
            if ms == "223" or (ms is None and is_tangible_or_top_fa):
                return "accumulated_depreciation_bs"
    # B2 bank-only statement line mapping (strictly gated on family == "bank").
    if family == "bank":
        if statement == "BS":
            if folded.startswith("1. cho vay va cho thue tai chinh khach hang"):
                return "bank_gross_customer_loans"
            if folded.startswith("2. du phong rui ro cho vay va cho thue tai chinh khach hang"):
                return "bank_loan_loss_allowance"
            if folded.startswith("iii. tien gui cua khach hang"):
                return "bank_customer_deposits"
            if folded == "tong cong tai san":
                return "bank_total_assets"
        elif statement == "IS":
            if folded.startswith("viii. chi phi hoat dong"):
                return "bank_operating_expenses"
            if folded.startswith("ix. loi nhuan thuan tu hoat dong kinh doanh truoc chi phi du phong"):
                return "bank_ppop"
            if folded.startswith("x. chi phi du phong rui ro tin dung"):
                return "bank_credit_provision_expense"
    return None


def _build_session_pin(session_pin: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(session_pin, Mapping):
        raise ValueError("V_OWNER_SESSION_SNAPSHOT_PIN_INVALID")
    missing = [key for key in _PIN_REQUIRED_FIELDS if not session_pin.get(key)]
    if missing:
        raise ValueError("V_OWNER_SESSION_SNAPSHOT_PIN_INVALID:" + ",".join(missing))
    pin = {key: session_pin[key] for key in _PIN_REQUIRED_FIELDS}
    pin["enabled"] = True
    if "resource_limits" in session_pin and isinstance(session_pin["resource_limits"], Mapping):
        pin["resource_limits"] = dict(session_pin["resource_limits"])
    return pin


def _parse_iso_date(text: str | None) -> date | None:
    if not text or not isinstance(text, str):
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _parse_vendor_date(text: str | None) -> date | None:
    if not text or not isinstance(text, str):
        return None
    try:
        return datetime.strptime(text.strip(), "%d-%m-%Y").date()
    except ValueError:
        return _parse_iso_date(text)


def _unavailable_payload(
    *,
    session: str,
    reason: str,
    surface: str = SURFACE,
    status: str = "UNAVAILABLE",
    snapshot_meta: Mapping[str, Any] | None = None,
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": surface,
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "distribution_status": "DENY" if status == "DENY" else "STATUS_ONLY",
        "session": session,
        "status": status,
        "reason": reason,
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "authority": AUTHORITY,
        "rights_grant_ids": [OWNER_GRANT],
        "source": {
            **({"vietstock_owner_snapshot": dict(snapshot_meta)} if isinstance(snapshot_meta, Mapping) else {}),
        },
        "thresholds": dict((config or {}).get("thresholds") or _DEFAULT_THRESHOLDS),
        "ticker_count": 0,
        "warning_summary": {code: 0 for code in WARNING_CODES},
        "warning_coverage": summarize_warning_coverage([]),
        "rows": [],
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload


def project_trends_surface(
    payload: Mapping[str, Any],
    *,
    surface: str = PUBLIC_SURFACE,
    rights: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed surface projection for V-OWNER trends. PUBLIC_DASHBOARD gets zero values."""
    if surface == PUBLIC_SURFACE:
        return {
            **unavailable_source(),
            "contract_version": CONTRACT_VERSION,
            "publication_surface": PUBLIC_SURFACE,
            "distribution_surface": PUBLIC_SURFACE,
            "distribution_status": "DENY",
            "session": payload.get("session"),
            "status": "DENY",
            "reason": "PUBLIC_V_OWNER_VALUES_DENIED",
            "tier": TIER,
            "source_class": SOURCE_CLASS,
            "authority": AUTHORITY,
            "ticker_count": 0,
            "rows": [],
        }
    root = _repo_root(repo_root)
    rights_obj = load_rights() if rights is None else rights
    allowed, reason = _check_surface_rights(rights_obj, surface=surface, repo_root=root)
    if not allowed:
        return _unavailable_payload(
            session=str(payload.get("session") or ""),
            reason=reason or "V_OWNER_RIGHTS_UNAUTHORIZED",
            surface=surface,
            status="DENY",
        )
    projected = copy.deepcopy(dict(payload))
    projected["publication_surface"] = surface
    projected["distribution_surface"] = surface
    projected["distribution_status"] = "ALLOWED"
    return projected


def _stream_verified_observations(
    obs_path: Path,
    *,
    expected_rows_sha256: str,
    limits: Mapping[str, int],
    session_date: date | None,
) -> tuple[dict[str, dict[str, list[dict[str, Any]]]], dict[str, int]]:
    """Stream observations.jsonl in one bounded pass while verifying exact SHA-256 and limits.

    Returns ``by_ticker_scope[ticker][scope]`` holding only compact tracked-metric entries
    so peak RSS stays far below 300 MB even at 200 tickers / 600,000 observations.
    """
    by_ticker_scope: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    all_tickers: set[str] = set()
    digest = hashlib.sha256()
    obs_count = 0
    kept_count = 0
    future_skipped = 0
    max_obs = limits["max_observation_count"]
    max_tickers = limits["max_ticker_count"]
    metric_cache: dict[tuple[Any, ...], str | None] = {}

    with obs_path.open("rb") as stream:
        for raw_line in stream:
            obs_count += 1
            if obs_count > max_obs:
                raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:observation_count")
            digest.update(raw_line)
            # Fast byte-level skip for blank/null-value cells while still hashing every byte.
            if b'"value":null' in raw_line and b'"is_blank":true' in raw_line:
                continue
            row = json.loads(raw_line)
            ticker = str(row.get("ticker") or "").strip().upper()
            if ticker:
                all_tickers.add(ticker)
                if len(all_tickers) > max_tickers:
                    raise ValueError("V_OWNER_SNAPSHOT_OVERSIZED:ticker_count")
            if row.get("value") is None:
                continue
            cache_key = (
                row.get("statement_family"),
                row.get("statement"),
                row.get("printed_ms_code"),
                row.get("parent_label"),
                row.get("item"),
                row.get("unit"),
                row.get("canonical_metric"),
                row.get("share_basis_qualified"),
            )
            if cache_key in metric_cache:
                metric = metric_cache[cache_key]
            else:
                metric = _classify_observation_metric(row)
                metric_cache[cache_key] = metric
            if metric is None:
                continue
            scope = _SCOPE_TOKENS.get(str(row.get("consolidation") or ""))
            if not scope:
                continue
            if session_date is not None:
                vdate = _parse_vendor_date(row.get("vendor_disclosure_date"))
                if vdate is not None and vdate > session_date:
                    future_skipped += 1
                    continue
            kept_count += 1
            by_ticker_scope[ticker][scope].append({
                "metric": metric,
                "statement_family": row.get("statement_family"),
                "unit": row.get("unit"),
                "period_year": row.get("period_year"),
                "period_kind": row.get("period_kind"),
                "period_basis": row.get("period_basis"),
                "value": row.get("value"),
                "is_blank": bool(row.get("is_blank")),
                "audit_status": row.get("audit_status"),
                "vendor_disclosure_date": row.get("vendor_disclosure_date"),
                "observation_id": row.get("observation_id"),
                "reason_codes": list(row.get("reason_codes") or ()),
                "share_basis": row.get("share_basis"),
            })

    if digest.hexdigest() != expected_rows_sha256:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH:observations.jsonl")
    stats = {
        "observation_count": obs_count,
        "tracked_observation_count": kept_count,
        "future_dated_skipped": future_skipped,
        "ticker_count_in_observations": len(all_tickers),
    }
    return by_ticker_scope, stats


def _quarter_label(qidx: int) -> str:
    year, rem = divmod(qidx, 4)
    return f"{year}-Q{rem + 1}"


def _make_cell(
    value: int | float | None,
    *,
    observation_ids: Sequence[str] = (),
    method: str | None = None,
    status: str | None = None,
    reason: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    cell: dict[str, Any] = {
        "value": value,
        "status": status or ("AVAILABLE" if value is not None else INSUFFICIENT_HISTORY),
        "method": method,
        "observation_ids": sorted({str(oid) for oid in observation_ids if oid}),
        "reason": reason,
    }
    if extra:
        cell.update(extra)
    return cell


def _ratio_or_growth(
    numerator: int | float | None,
    denominator: int | float | None,
    *,
    is_growth: bool = False,
    require_positive_denom: bool = True,
    period_label: str | None = None,
    observation_ids: Sequence[str] = (),
    missing_reason: str = INSUFFICIENT_HISTORY,
    nonpositive_reason: str = "NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL",
) -> dict[str, Any]:
    if numerator is None or denominator is None:
        return {
            "value": None,
            "status": INSUFFICIENT_HISTORY,
            "reason": missing_reason,
            "period_label": period_label,
            "observation_ids": sorted({str(o) for o in observation_ids if o}),
        }
    if require_positive_denom and denominator <= 0:
        return {
            "value": None,
            "status": "NOT_MEANINGFUL",
            "reason": nonpositive_reason,
            "period_label": period_label,
            "observation_ids": sorted({str(o) for o in observation_ids if o}),
        }
    if denominator == 0:
        return {
            "value": None,
            "status": "NOT_MEANINGFUL",
            "reason": nonpositive_reason,
            "period_label": period_label,
            "observation_ids": sorted({str(o) for o in observation_ids if o}),
        }
    val = ((numerator - denominator) / denominator) if is_growth else (numerator / denominator)
    if not math.isfinite(val):
        return {
            "value": None,
            "status": "NOT_MEANINGFUL",
            "reason": "NONFINITE_RESULT",
            "period_label": period_label,
            "observation_ids": sorted({str(o) for o in observation_ids if o}),
        }
    return {
        "value": round(float(val), 6),
        "status": "AVAILABLE",
        "reason": None,
        "period_label": period_label,
        "observation_ids": sorted({str(o) for o in observation_ids if o}),
    }


def _na_metric(reason: str = NOT_APPLICABLE_ENTITY_CLASS) -> dict[str, Any]:
    return {
        "value": None,
        "status": NOT_APPLICABLE_ENTITY_CLASS,
        "reason": reason,
        "period_label": None,
        "observation_ids": [],
    }


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return float(ordered[mid]) if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0


def _ttm_window_quarters(series_entry: Mapping[str, Any], latest_qidx: int | None) -> list[int | float | None]:
    if latest_qidx is None:
        return [None] * 4
    periods = series_entry.get("periods") or {}
    return [(periods.get(_quarter_label(q)) or {}).get("value") for q in range(latest_qidx - 3, latest_qidx + 1)]


def _profit_spike_metric(
    series: Mapping[str, Any],
    latest_qidx: int | None,
    thresholds: Mapping[str, float],
) -> dict[str, Any]:
    """L7: single-quarter parent-PAT spike inside the TTM window, plus a normalized TTM.

    Generic and deterministic: it never claims the spike is non-recurring (that needs filings);
    it only says the headline TTM is dominated by one quarter that sales do not explain. The
    normalized TTM replaces the spike quarter with the median of the other three TTM quarters.
    """
    pat = _ttm_window_quarters(series["parent_profit_after_tax"], latest_qidx)
    rev = _ttm_window_quarters(series["net_revenue"], latest_qidx)
    ttm = (series["parent_profit_after_tax"]["ttm"]["current"] or {}).get("value")
    label = f"TTM {_quarter_label(latest_qidx)}" if latest_qidx is not None else None
    base = {"value": None, "status": INSUFFICIENT_HISTORY, "reason": None, "period_label": label,
            "observation_ids": [], "spike_detected": False}
    if any(v is None for v in pat) or ttm is None:
        return {**base, "reason": "TTM_STANDALONE_QUARTERS_INCOMPLETE"}
    if ttm <= 0:
        return {**base, "status": "NOT_MEANINGFUL", "reason": "NONPOSITIVE_PAT_TTM"}
    idx = max(range(4), key=lambda k: pat[k])
    spike_q = latest_qidx - 3 + idx
    others = [pat[k] for k in range(4) if k != idx]
    median_others = _median(others)
    prior_same_q = ((series["parent_profit_after_tax"].get("periods") or {}).get(_quarter_label(spike_q - 4)) or {}).get("value")
    if prior_same_q is None:
        return {**base, "reason": "SAME_QUARTER_PRIOR_YEAR_PAT_UNAVAILABLE"}
    vs_median = median_others <= 0 or pat[idx] >= thresholds["profit_spike_quarter_to_median_min_ratio"] * median_others
    vs_prior = (prior_same_q <= 0
                or pat[idx] >= thresholds["profit_spike_quarter_yoy_min_ratio"] * prior_same_q)
    revenue_ratio = None
    if all(v is not None for v in rev):
        rev_median = _median([rev[k] for k in range(4) if k != idx])
        revenue_ratio = (rev[idx] / rev_median) if rev_median > 0 else None
    sales_unexplained = revenue_ratio is not None and revenue_ratio <= thresholds["profit_spike_revenue_max_ratio"]
    detected = bool(pat[idx] > 0 and vs_median and vs_prior and sales_unexplained)
    normalized = ttm - pat[idx] + median_others
    return {
        **base,
        "value": round(pat[idx] / ttm, 6),
        "status": "AVAILABLE",
        "reason": "SINGLE_QUARTER_PROFIT_SPIKE_NOT_EXPLAINED_BY_REVENUE" if detected else None,
        "spike_detected": detected,
        "max_quarter": _quarter_label(spike_q),
        "max_quarter_parent_pat": pat[idx],
        "median_other_quarters_parent_pat": median_others,
        "same_quarter_prior_year_parent_pat": prior_same_q,
        "max_quarter_revenue_to_median_other_quarters": round(revenue_ratio, 6) if revenue_ratio is not None else None,
        "parent_pat_ttm": ttm,
        "parent_pat_ttm_normalized": normalized if detected else ttm,
        "normalization": "SPIKE_QUARTER_REPLACED_BY_MEDIAN_OF_OTHER_TTM_QUARTERS" if detected else "NONE",
    }


def _cash_backing_check(series, latest_qidx, thresholds, entity_class, is_financial_na, is_unknown_entity, pat_ttm_curr, ocf_ttm_curr):
    if is_financial_na:
        return {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "reason": f"ENTITY_CLASS:{entity_class}",
            "threshold": thresholds["ocf_to_parent_pat_min_ratio"],
            "observed": None,
        }
    elif is_unknown_entity:
        return {
            "status": INSUFFICIENT_HISTORY,
            "reason": "ENTITY_CLASS_UNRESOLVED",
            "threshold": thresholds["ocf_to_parent_pat_min_ratio"],
            "observed": None,
        }
    elif pat_ttm_curr["value"] is None or ocf_ttm_curr["value"] is None:
        return {
            "status": INSUFFICIENT_HISTORY,
            "reason": ocf_ttm_curr["reason"] or pat_ttm_curr["reason"] or INSUFFICIENT_HISTORY,
            "threshold": thresholds["ocf_to_parent_pat_min_ratio"],
            "observed": None,
        }
    elif pat_ttm_curr["value"] <= 0:
        return {
            "status": "CLEAR",
            "reason": "PAT_TTM_NONPOSITIVE_CHECK_NOT_APPLICABLE",
            "threshold": thresholds["ocf_to_parent_pat_min_ratio"],
            "observed": None,
        }
    else:
        ratio = ocf_ttm_curr["value"] / pat_ttm_curr["value"]
        triggered = ocf_ttm_curr["value"] <= 0 or ratio < thresholds["ocf_to_parent_pat_min_ratio"]
        # L7: a TTM ratio that passes only because of one quarter is not cash backing. When the
        # other three TTM quarters' OCF sum to <= 0, the single best quarter carries all of it.
        ocf_q = _ttm_window_quarters(series["operating_cash_flow"], latest_qidx)
        ocf_ex_best = None
        single_quarter = False
        if not triggered and all(v is not None for v in ocf_q):
            best = max(range(4), key=lambda k: ocf_q[k])
            ocf_ex_best = sum(ocf_q) - ocf_q[best]
            single_quarter = ocf_ex_best <= 0
        return {
            "status": "TRIGGERED" if triggered or single_quarter else "CLEAR",
            "reason": (
                "NEGATIVE_OR_ZERO_OCF_WITH_POSITIVE_PAT"
                if ocf_ttm_curr["value"] <= 0
                else "OCF_TO_PAT_BELOW_THRESHOLD"
                if triggered
                else "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER"
                if single_quarter
                else None
            ),
            "threshold": thresholds["ocf_to_parent_pat_min_ratio"],
            "observed": round(ratio, 6),
            **({"ocf_ttm_ex_best_quarter": ocf_ex_best} if ocf_ex_best is not None else {}),
        }


def _evaluate_data_quality_diagnostics(
    *,
    metric_rows: Mapping[tuple[str, int, str], list[dict[str, Any]]],
    raw_rows: Sequence[Mapping[str, Any]],
    fy_years: set[int],
    ordered_q_indices: Sequence[int],
    latest_qidx: int | None,
    get_raw: Any,
    resolve_discrete_quarter: Any,
    resolve_stock: Any,
    share_obs_rows: Mapping[tuple[int, str], list[dict[str, Any]]],
    resolve_share_count: Any,
) -> dict[str, Any]:
    """B1 DLCK-VN data-quality diagnostics (N24 Q4-copies-FY EPS, G21 zero-D&A vs rising accum depr).

    Diagnostic-only: preserves all raw values and provenance, never subtracts Q1..Q3 to invent Q4,
    never equates missing/blank to 0, and never blocks valuation solely on a heuristic flag.
    """
    # --- 1. N24: EPS Q4 near EPS FY while parent PAT Q4 diverges significantly from FY ---
    eps_by_yr_kind: dict[tuple[int, str], list[Mapping[str, Any]]] = defaultdict(list)
    for r in raw_rows:
        if r.get("metric") == "basic_eps_as_reported" and not r.get("is_blank") and r.get("value") is not None:
            yr, kind = r.get("period_year"), r.get("period_kind")
            if isinstance(yr, int) and kind in {"Q4", "FY"} and not r.get("reason_codes"):
                eps_by_yr_kind[(yr, kind)].append(r)

    comparable_years = 0
    flagged_years: list[dict[str, Any]] = []
    share_explained_years: list[dict[str, Any]] = []
    for yr in sorted(fy_years):
        q4_eps_list = eps_by_yr_kind.get((yr, "Q4"), [])
        fy_eps_list = eps_by_yr_kind.get((yr, "FY"), [])
        if not q4_eps_list or not fy_eps_list:
            continue
        q4_vals = {float(r["value"]) for r in q4_eps_list}
        fy_vals = {float(r["value"]) for r in fy_eps_list}
        q4_units = {str(r.get("unit") or "") for r in q4_eps_list}
        fy_units = {str(r.get("unit") or "") for r in fy_eps_list}
        if len(q4_vals) != 1 or len(fy_vals) != 1 or q4_units != fy_units:
            continue
        eps_q4 = next(iter(q4_vals))
        eps_fy = next(iter(fy_vals))
        if eps_fy == 0:
            continue
        pat_q4 = get_raw("parent_profit_after_tax", yr, "Q4")
        pat_fy = get_raw("parent_profit_after_tax", yr, "FY")
        if pat_q4["value"] is None or pat_fy["value"] is None or pat_fy["value"] == 0:
            continue
        comparable_years += 1
        eps_rel_diff = abs(eps_q4 - eps_fy) / abs(eps_fy)
        pat_rel_diff = abs(pat_q4["value"] - pat_fy["value"]) / abs(pat_fy["value"])
        if eps_rel_diff <= 0.005 and pat_rel_diff > 0.10:
            obs_ids = sorted(
                {str(r["observation_id"]) for r in (*q4_eps_list, *fy_eps_list) if r.get("observation_id")}
                | set(pat_q4["operands"])
                | set(pat_fy["operands"])
            )
            # False-positive control: check if qualified share count jumped > 10% between prior FY and Q4/FY.
            sh_q4_cell = resolve_share_count(yr * 4 + 3)
            sh_prev_cell = resolve_share_count((yr - 1) * 4 + 3)
            sh_q4_obs = [r for r in share_obs_rows.get((yr, "Q4"), []) if isinstance(r.get("value"), (int, float)) and r["value"] > 0]
            sh_fy_obs = [r for r in share_obs_rows.get((yr, "FY"), []) if isinstance(r.get("value"), (int, float)) and r["value"] > 0]
            share_change_ratio = None
            if sh_q4_obs and sh_fy_obs:
                v_q4, v_fy = float(sh_q4_obs[0]["value"]), float(sh_fy_obs[0]["value"])
                if v_fy > 0:
                    share_change_ratio = abs(v_q4 - v_fy) / v_fy
            elif sh_q4_cell.get("value") and sh_prev_cell.get("value") and sh_prev_cell["value"] > 0:
                share_change_ratio = abs(sh_q4_cell["value"] - sh_prev_cell["value"]) / float(sh_prev_cell["value"])
            entry = {
                "year": yr,
                "eps_q4": eps_q4,
                "eps_fy": eps_fy,
                "eps_rel_diff": round(eps_rel_diff, 6),
                "pat_q4": pat_q4["value"],
                "pat_fy": pat_fy["value"],
                "pat_rel_diff": round(pat_rel_diff, 6),
                "observation_ids": obs_ids,
            }
            if share_change_ratio is not None and share_change_ratio > 0.10:
                entry["qualified_share_change_ratio"] = round(share_change_ratio, 6)
                share_explained_years.append(entry)
            else:
                flagged_years.append(entry)

    if comparable_years == 0:
        n24 = {
            "status": "INSUFFICIENT_DATA",
            "reason": "NO_COMPARABLE_Q4_AND_FY_EPS_AND_PARENT_PAT",
            "comparable_years_checked": 0,
            "flagged_years": [],
            "share_explained_years": [],
        }
    elif flagged_years:
        n24 = {
            "status": "FLAGGED",
            "reason": "EPS_Q4_WITHIN_0_5PCT_OF_FY_WHILE_PARENT_PAT_DIFFERS_GT_10PCT",
            "comparable_years_checked": comparable_years,
            "flagged_years": flagged_years,
            "share_explained_years": share_explained_years,
            "caveat": "DIAGNOSTIC_ONLY_RAW_VALUES_PRESERVED_VERIFY_WEIGHTED_SHARES_NO_AUTO_CORRECTION",
        }
    elif share_explained_years:
        n24 = {
            "status": "CLEAR",
            "reason": "WEIGHTED_SHARE_CHANGE_EXPLAINS_DIVERGENCE",
            "comparable_years_checked": comparable_years,
            "flagged_years": [],
            "share_explained_years": share_explained_years,
        }
    else:
        n24 = {
            "status": "CLEAR",
            "reason": "NO_Q4_COPIES_FY_EPS_DIVERGENCE_DETECTED",
            "comparable_years_checked": comparable_years,
            "flagged_years": [],
            "share_explained_years": [],
        }

    # --- 2. G21: 4 quarters real-zero CF D&A while BS accumulated depreciation magnitude rises ---
    if latest_qidx is None or len(ordered_q_indices) < 4:
        g21 = {
            "status": "INSUFFICIENT_DATA",
            "reason": "LESS_THAN_FOUR_QUARTERS_AVAILABLE",
        }
    else:
        window_q = [latest_qidx - 3, latest_qidx - 2, latest_qidx - 1, latest_qidx]
        q_cells: list[tuple[str, dict[str, Any]]] = []
        missing_or_blank = False
        for qidx in window_q:
            yr, rem = divmod(qidx, 4)
            kind = f"Q{rem + 1}"
            direct_rows = [
                r for r in metric_rows.get(("depreciation_and_amortization_cf", yr, kind), [])
                if not r.get("is_blank") and r.get("value") is not None and not r.get("reason_codes")
            ]
            if direct_rows:
                cell = resolve_discrete_quarter("depreciation_and_amortization_cf", qidx)
            else:
                # Only allow YTD difference when both YTD operands are explicit non-blank observations.
                cell = resolve_discrete_quarter("depreciation_and_amortization_cf", qidx)
                if cell.get("value") is not None and str(cell.get("method") or "").startswith("YTD_DIFF_"):
                    # Verify non-blank operands explicitly
                    cur_kind, prev_kind = cell["method"].replace("YTD_DIFF_", "").split("_MINUS_")
                    cur_ok = any(not r.get("is_blank") and r.get("value") is not None for r in metric_rows.get(("depreciation_and_amortization_cf", yr, cur_kind), []))
                    prev_ok = any(not r.get("is_blank") and r.get("value") is not None for r in metric_rows.get(("depreciation_and_amortization_cf", yr, prev_kind), []))
                    if not (cur_ok and prev_ok):
                        cell = _make_cell(None, reason="MISSING_OR_BLANK_QUARTERLY_DA_NOT_EQUATED_TO_ZERO")
                else:
                    cell = _make_cell(None, reason="MISSING_OR_BLANK_QUARTERLY_DA_NOT_EQUATED_TO_ZERO")
            if cell.get("value") is None:
                missing_or_blank = True
            q_cells.append((_quarter_label(qidx), cell))

        if missing_or_blank:
            g21 = {
                "status": "INSUFFICIENT_DATA",
                "reason": "MISSING_OR_BLANK_QUARTERLY_DA_NOT_EQUATED_TO_ZERO",
                "window": f"{_quarter_label(window_q[0])}..{_quarter_label(window_q[-1])}",
            }
        elif any(c["value"] != 0 for _, c in q_cells):
            g21 = {
                "status": "CLEAR",
                "reason": "NONZERO_QUARTERLY_DA_PRESENT",
                "window": f"{_quarter_label(window_q[0])}..{_quarter_label(window_q[-1])}",
            }
        else:
            start_qidx = latest_qidx - 4
            start_acc = resolve_stock("accumulated_depreciation_bs", start_qidx)
            if start_acc["value"] is None:
                start_qidx = window_q[0]
                start_acc = resolve_stock("accumulated_depreciation_bs", start_qidx)
            end_acc = resolve_stock("accumulated_depreciation_bs", latest_qidx)
            if start_acc["value"] is None or end_acc["value"] is None:
                g21 = {
                    "status": "INSUFFICIENT_DATA",
                    "reason": "MISSING_COMPARABLE_ACCUMULATED_DEPRECIATION_WINDOW",
                    "window": f"{_quarter_label(window_q[0])}..{_quarter_label(window_q[-1])}",
                }
            elif abs(end_acc["value"]) > abs(start_acc["value"]):
                g21 = {
                    "status": "FLAGGED",
                    "reason": "FOUR_QUARTERS_REAL_ZERO_DA_WITH_RISING_ACCUMULATED_DEPRECIATION",
                    "window": f"{_quarter_label(window_q[0])}..{_quarter_label(window_q[-1])}",
                    "accumulated_depreciation_start": {"period": _quarter_label(start_qidx), "value": start_acc["value"]},
                    "accumulated_depreciation_end": {"period": _quarter_label(latest_qidx), "value": end_acc["value"]},
                    "observation_ids": sorted(
                        {oid for _, c in q_cells for oid in c["observation_ids"]}
                        | set(start_acc["observation_ids"])
                        | set(end_acc["observation_ids"])
                    ),
                    "caveat": "DIAGNOSTIC_ONLY_VERIFY_ANNUAL_DA_ACCUMULATED_DEPR_MAY_CHANGE_FROM_DISPOSALS_FX_OR_RECLASSIFICATION",
                }
            else:
                g21 = {
                    "status": "CLEAR",
                    "reason": "ACCUMULATED_DEPRECIATION_NOT_RISING_CONSISTENT_WITH_ZERO_DA",
                    "window": f"{_quarter_label(window_q[0])}..{_quarter_label(window_q[-1])}",
                }

    return {
        "eps_q4_copies_fy": n24,
        "da_zero_vs_accumulated_depreciation": g21,
    }


def _evaluate_bank_sector_diagnostics(
    *,
    entity_class: str,
    statement_family: str,
    latest_qidx: int | None,
    latest_period_label: str | None,
    resolve_stock: Any,
    resolve_ttm: Any,
) -> dict[str, Any]:
    """B2 bank-only diagnostics (LDR, allowance/loans, credit cost, CIR, leverage) + explicit NOTE blockers.

    Strictly scoped to ``entity_class == "bank" and statement_family == "bank"`` so finance companies
    (EVF), securities firms (SSI), insurance, and corporates always receive NOT_APPLICABLE_ENTITY_CLASS.
    Never converts missing loan groups to 0 and never computes CAR without RWA.
    """
    if entity_class != "bank" or statement_family != "bank":
        return {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "entity_class": entity_class,
            "statement_family": statement_family,
            "reason": "BANK_DIAGNOSTICS_SCOPED_TO_BANK_ONLY",
        }
    if latest_qidx is None:
        return {
            "status": INSUFFICIENT_HISTORY,
            "entity_class": entity_class,
            "statement_family": statement_family,
            "reason": INSUFFICIENT_HISTORY,
        }

    loans = resolve_stock("bank_gross_customer_loans", latest_qidx)
    allowance = resolve_stock("bank_loan_loss_allowance", latest_qidx)
    deposits = resolve_stock("bank_customer_deposits", latest_qidx)
    assets = resolve_stock("bank_total_assets", latest_qidx)
    total_eq = resolve_stock("total_equity", latest_qidx)
    opex_ttm = resolve_ttm("bank_operating_expenses", latest_qidx)
    ppop_ttm = resolve_ttm("bank_ppop", latest_qidx)
    prov_ttm = resolve_ttm("bank_credit_provision_expense", latest_qidx)

    ldr = _ratio_or_growth(
        loans["value"],
        deposits["value"],
        is_growth=False,
        period_label=latest_period_label,
        observation_ids=loans["observation_ids"] + deposits["observation_ids"],
        missing_reason=loans["reason"] or deposits["reason"] or INSUFFICIENT_HISTORY,
        nonpositive_reason="NONPOSITIVE_CUSTOMER_DEPOSITS",
    )
    if loans["value"] is not None and loans["value"] < 0:
        ldr = {"value": None, "status": "NOT_MEANINGFUL", "reason": "NEGATIVE_GROSS_LOANS", "period_label": latest_period_label, "observation_ids": loans["observation_ids"]}

    if allowance["value"] is not None and loans["value"] is not None:
        # Bank BS allowance is stored negative (e.g. -2,701B); expose magnitude / gross loans.
        prov_to_loans = _ratio_or_growth(
            abs(allowance["value"]),
            loans["value"],
            is_growth=False,
            period_label=latest_period_label,
            observation_ids=allowance["observation_ids"] + loans["observation_ids"],
            nonpositive_reason="NONPOSITIVE_GROSS_LOANS",
        )
        prov_to_loans["basis"] = "ABS_LOAN_LOSS_ALLOWANCE_OVER_GROSS_CUSTOMER_LOANS"
    else:
        prov_to_loans = _ratio_or_growth(
            None,
            None,
            is_growth=False,
            period_label=latest_period_label,
            missing_reason=allowance["reason"] or loans["reason"] or INSUFFICIENT_HISTORY,
        )

    credit_cost = _ratio_or_growth(
        prov_ttm["value"],
        loans["value"],
        is_growth=False,
        period_label=f"TTM {latest_period_label}" if latest_period_label else None,
        observation_ids=prov_ttm["observation_ids"] + loans["observation_ids"],
        missing_reason=prov_ttm["reason"] or loans["reason"] or INSUFFICIENT_HISTORY,
        nonpositive_reason="NONPOSITIVE_GROSS_LOANS",
    )
    credit_cost["basis"] = "SIGNED_TTM_PROVISION_OVER_ENDING_GROSS_LOANS"

    if opex_ttm["value"] is not None and ppop_ttm["value"] is not None:
        if opex_ttm["value"] < 0:
            cir = {
                "value": None,
                "status": "NOT_MEANINGFUL",
                "reason": "NEGATIVE_OPERATING_EXPENSES_SIGN_AMBIGUOUS",
                "period_label": f"TTM {latest_period_label}",
                "observation_ids": opex_ttm["observation_ids"] + ppop_ttm["observation_ids"],
            }
        else:
            toi_ttm = ppop_ttm["value"] + opex_ttm["value"]
            cir = _ratio_or_growth(
                opex_ttm["value"],
                toi_ttm,
                is_growth=False,
                period_label=f"TTM {latest_period_label}",
                observation_ids=opex_ttm["observation_ids"] + ppop_ttm["observation_ids"],
                nonpositive_reason="NONPOSITIVE_TOTAL_OPERATING_INCOME",
            )
            cir["basis"] = "OPEX_TTM_OVER_TOI_TTM_WHERE_TOI_EQUALS_PPOP_PLUS_OPEX"
    else:
        cir = _ratio_or_growth(
            None,
            None,
            is_growth=False,
            period_label=f"TTM {latest_period_label}" if latest_period_label else None,
            missing_reason=opex_ttm["reason"] or ppop_ttm["reason"] or INSUFFICIENT_HISTORY,
        )

    leverage = _ratio_or_growth(
        assets["value"],
        total_eq["value"],
        is_growth=False,
        period_label=latest_period_label,
        observation_ids=assets["observation_ids"] + total_eq["observation_ids"],
        missing_reason=assets["reason"] or total_eq["reason"] or INSUFFICIENT_HISTORY,
        nonpositive_reason="NONPOSITIVE_TOTAL_EQUITY",
    )
    leverage["basis"] = "BANK_TOTAL_ASSETS_OVER_TOTAL_EQUITY"

    note_dependent_metrics = {
        "casa_ratio": {"value": None, "status": "UNAVAILABLE", "reason": "MISSING_NOTE_DEMAND_DEPOSITS_BREAKDOWN_IN_VOWNER"},
        "npl_ratio": {"value": None, "status": "UNAVAILABLE", "reason": "MISSING_NOTE_LOAN_GROUPS_3_4_5_IN_VOWNER"},
        "llcr_ratio": {"value": None, "status": "UNAVAILABLE", "reason": "MISSING_NOTE_LOAN_GROUPS_3_4_5_IN_VOWNER"},
        "car_reported": {"value": None, "status": "UNAVAILABLE", "reason": "MISSING_NOTE_REPORTED_CAR_IN_VOWNER"},
        "car_computed": {"value": None, "status": "UNAVAILABLE", "reason": "MISSING_RISK_WEIGHTED_ASSETS_AND_REGULATORY_CAPITAL_COMPONENTS"},
    }
    return {
        "status": "AVAILABLE",
        "entity_class": entity_class,
        "statement_family": statement_family,
        "period": latest_period_label,
        "metrics": {
            "loan_to_deposit_ratio": ldr,
            "provision_to_loans_ratio": prov_to_loans,
            "credit_cost_ttm_ratio": credit_cost,
            "cost_to_income_ttm_ratio": cir,
            "financial_leverage_assets_to_equity": leverage,
        },
        "note_dependent_metrics": note_dependent_metrics,
    }


def _evaluate_ticker(
    ticker: str,
    scope_map: Mapping[str, list[dict[str, Any]]],
    *,
    entity_class: str,
    non_corporate_classes: frozenset[str],
    thresholds: Mapping[str, float],
    non_recurring_leads: Sequence[Mapping[str, Any]],
    external_share_series: Mapping[str, Any] | None = None,
    algolab: bool = False,
) -> dict[str, Any]:
    """Compute multi-period series, metrics, and value-trap warnings for one ticker."""
    # Consolidated first; separate only when no consolidated statements exist.
    if scope_map.get("consolidated"):
        scope = "consolidated"
        scope_note = "CONSOLIDATED_PRIMARY"
        raw_rows = scope_map["consolidated"]
    elif scope_map.get("separate"):
        scope = "separate"
        scope_note = "SEPARATE_FALLBACK_NO_CONSOLIDATED_STATEMENTS"
        raw_rows = scope_map["separate"]
    else:
        scope = "unknown"
        scope_note = "NO_VALID_STATEMENT_SCOPE"
        raw_rows = []

    # Group by (statement_family, unit) and pick primary VND unit without mixing units/families.
    group_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in raw_rows:
        u_info = _structured_unit(str(r.get("unit") or ""))
        if r.get("metric") == "qualified_share_count":
            continue
        if not u_info or u_info[2] != "VND":
            continue
        group_buckets[(str(r.get("statement_family") or "UNKNOWN"), str(r.get("unit") or ""))].append(r)

    if group_buckets:
        primary_key = max(sorted(group_buckets), key=lambda k: len(group_buckets[k]))
        statement_family, unit_text = primary_key
        rows = group_buckets[primary_key]
        unit_info = _structured_unit(unit_text)
        multiplier = unit_info[1] if unit_info else 1
    else:
        statement_family, unit_text, multiplier = "UNKNOWN", "UNKNOWN", 1
        rows = []

    is_financial_na = entity_class in non_corporate_classes
    is_unknown_entity = entity_class not in {"corporate", *non_corporate_classes}

    # Index observations by (metric, period_year, period_kind).
    metric_rows: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
    quarter_indices: set[int] = set()
    fy_years: set[int] = set()
    for r in rows:
        yr = r.get("period_year")
        kind = r.get("period_kind")
        if isinstance(yr, int) and isinstance(kind, str):
            metric_rows[(r["metric"], yr, kind)].append(r)
            qidx = _quarter({"period_year": yr, "period_kind": kind})
            if qidx is not None:
                quarter_indices.add(qidx)
            if kind == "FY":
                fy_years.add(yr)

    # Also capture any explicit qualified share_count observations in raw_rows.
    share_obs_rows: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    for r in raw_rows:
        if r.get("metric") == "qualified_share_count":
            yr, kind = r.get("period_year"), r.get("period_kind")
            if isinstance(yr, int) and isinstance(kind, str):
                share_obs_rows[(yr, kind)].append(r)

    ordered_q_indices = sorted(quarter_indices)
    latest_qidx = ordered_q_indices[-1] if ordered_q_indices else None
    prior_yoy_qidx = (latest_qidx - 4) if latest_qidx is not None else None
    latest_period_label = _quarter_label(latest_qidx) if latest_qidx is not None else None
    prior_yoy_label = _quarter_label(prior_yoy_qidx) if prior_yoy_qidx is not None else None

    def get_raw(metric: str, year: int, kind: str) -> dict[str, Any]:
        """Exact single-period lookup with restatement conflict detection and VND normalization."""
        if metric == "parent_profit_after_tax" and statement_family == "securities" and not algolab:
            g = get_raw("group_profit_after_tax", year, kind)
            nci = get_raw("noncontrolling_profit", year, kind)
            return combine_parts("B02_CTCK_200_MINUS_203_NOT_201", [g, nci], [1, -1])
        found = metric_rows.get((metric, year, kind), [])
        valid = [r for r in found if r["value"] is not None and not r["reason_codes"]]
        values = {int(r["value"]) * multiplier for r in valid}
        errors = sorted({c for r in found for c in r["reason_codes"]})
        if len(values) > 1:
            errors.append("CONFLICTING_RESTATEMENT")
        if not values:
            errors.append("MISSING_PERIOD_VALUE")
        return {
            "value": next(iter(values)) if len(values) == 1 and not errors else None,
            "reason_codes": errors,
            "operands": sorted({str(r["observation_id"]) for r in valid if r.get("observation_id")}),
            "audited": bool(valid) and all(_fold(r.get("audit_status")) == "kiem toan" for r in valid),
        }

    def combine_parts(method: str, parts: Sequence[dict[str, Any]], signs: Sequence[int]) -> dict[str, Any]:
        reasons = sorted({c for p in parts for c in p["reason_codes"]})
        value = sum(p["value"] * s for p, s in zip(parts, signs)) if not reasons else None
        return {
            "method": method,
            "value": int(value) if value is not None else None,
            "reason_codes": reasons,
            "operands": sorted({oid for p in parts for oid in p["operands"]}),
            "audited": all(p.get("audited", False) for p in parts),
        }

    def resolve_discrete_quarter(metric: str, qidx: int) -> dict[str, Any]:
        """Standalone reported quarter first; exact YTD difference only when standalone absent."""
        year, rem = divmod(qidx, 4)
        q = rem + 1
        kind = f"Q{q}"
        direct = get_raw(metric, year, kind)
        if direct["value"] is not None:
            return _make_cell(
                direct["value"],
                observation_ids=direct["operands"],
                method="REPORTED_STANDALONE_QUARTER",
                status="AVAILABLE",
            )
        if "CONFLICTING_RESTATEMENT" in direct["reason_codes"]:
            return _make_cell(
                None,
                observation_ids=direct["operands"],
                method="REPORTED_STANDALONE_QUARTER",
                status="CONFLICT",
                reason="CONFLICTING_RESTATEMENT",
            )
        # Q1 has no predecessor YTD difference.
        if q == 1:
            return _make_cell(None, method="REPORTED_STANDALONE_QUARTER", reason="MISSING_Q1_VALUE")
        bridge_map = {
            2: ("YTD_DIFF_6M_MINUS_Q1", "6M", "Q1"),
            3: ("YTD_DIFF_9M_MINUS_6M", "9M", "6M"),
            4: ("YTD_DIFF_FY_MINUS_9M", "FY", "9M"),
        }
        method_name, cur_kind, prev_kind = bridge_map[q]
        cur = get_raw(metric, year, cur_kind)
        prev = get_raw(metric, year, prev_kind)
        combined = combine_parts(method_name, [cur, prev], [1, -1])
        if combined["value"] is not None:
            return _make_cell(
                combined["value"],
                observation_ids=combined["operands"],
                method=method_name,
                status="AVAILABLE",
            )
        reason = (
            "CONFLICTING_RESTATEMENT"
            if "CONFLICTING_RESTATEMENT" in combined["reason_codes"]
            else f"MISSING_YTD_OPERAND:{cur_kind}_MINUS_{prev_kind}"
        )
        return _make_cell(None, observation_ids=combined["operands"], method=method_name, reason=reason)

    def resolve_ttm(metric: str, target_qidx: int | None) -> dict[str, Any]:
        """Exact R3b / standalone-quarter TTM rule matching vietstock_owner_export_import."""
        if target_qidx is None:
            return _make_cell(None, method="TTM_UNAVAILABLE", reason=INSUFFICIENT_HISTORY)
        year, rem = divmod(target_qidx, 4)
        q = rem + 1
        period_lbl = _quarter_label(target_qidx)
        window_start_lbl = _quarter_label(target_qidx - 3)
        if q == 4:
            annual = get_raw(metric, year, "FY")
            bridge = combine_parts("FY", [annual], [1])
        else:
            suffix = {1: "Q1", 2: "6M", 3: "9M"}[q]
            annual = get_raw(metric, year - 1, "FY")
            ytd_cur = get_raw(metric, year, suffix)
            ytd_prev = get_raw(metric, year - 1, suffix)
            bridge = combine_parts(
                "R3b_FY_PREV_PLUS_YTD_CUR_MINUS_YTD_PREV",
                [annual, ytd_cur, ytd_prev],
                [1, 1, -1],
            )
            bridge["operand_values"] = [annual["value"], ytd_cur["value"], ytd_prev["value"]]
        quarters = []
        for idx in range(target_qidx - 3, target_qidx + 1):
            qy, qr = divmod(idx, 4)
            quarters.append(get_raw(metric, qy, f"Q{qr + 1}"))
        standalone = combine_parts("SUM_FOUR_REPORTED_STANDALONE_QUARTERS", quarters, [1, 1, 1, 1])

        conflict = any(
            "CONFLICTING_RESTATEMENT" in res["reason_codes"] for res in (bridge, standalone)
        )
        if conflict:
            return _make_cell(
                None,
                observation_ids=sorted(set(bridge["operands"] + standalone["operands"])),
                method="UNRESOLVED_RESTATEMENT",
                status="CONFLICT",
                reason="CONFLICTING_RESTATEMENT",
                extra={"period": period_lbl, "window": f"{window_start_lbl}..{period_lbl}"},
            )
        selected = (
            bridge
            if bridge["value"] is not None and (annual["audited"] or standalone["value"] is None)
            else standalone
        )
        if selected["value"] is None:
            return _make_cell(
                None,
                observation_ids=selected["operands"],
                method=selected["method"],
                status=INSUFFICIENT_HISTORY,
                reason=selected["reason_codes"][0] if selected["reason_codes"] else INSUFFICIENT_HISTORY,
                extra={"period": period_lbl, "window": f"{window_start_lbl}..{period_lbl}"},
            )
        extra_meta: dict[str, Any] = {
            "period": period_lbl,
            "window": f"{window_start_lbl}..{period_lbl}",
            "bridge_fy_audited": annual["audited"],
        }
        if selected is bridge and "operand_values" in bridge:
            extra_meta["operand_values"] = bridge["operand_values"]
        elif selected is bridge and q == 4:
            extra_meta["operand_values"] = [annual["value"]]
        return _make_cell(
            selected["value"],
            observation_ids=selected["operands"],
            method=selected["method"],
            status="AVAILABLE",
            extra=extra_meta,
        )

    def resolve_stock(metric: str, qidx: int) -> dict[str, Any]:
        """Same-end balance sheet stock lookup (matches vietstock_owner_export_import.stock)."""
        year, rem = divmod(qidx, 4)
        q = rem + 1
        kinds = [k for k, qn in ((f"Q{q}", q), ("6M", 2), ("9M", 3), ("FY", 4)) if qn == q]
        candidates = [get_raw(metric, year, kind) for kind in dict.fromkeys(kinds) if (metric, year, kind) in metric_rows]
        valid = [p for p in candidates if p["value"] is not None]
        values = {p["value"] for p in valid}
        errors = sorted({c for p in candidates for c in p["reason_codes"] if c != "MISSING_PERIOD_VALUE"})
        if len(values) > 1:
            errors.append("CONFLICTING_SAME_END_BALANCES")
        if not valid and not errors:
            errors.append("MISSING_STOCK_BALANCE")
        if len(values) == 1 and not errors:
            return _make_cell(
                next(iter(values)),
                observation_ids=sorted({oid for p in valid for oid in p["operands"]}),
                method="REPORTED_BALANCE_SHEET",
                status="AVAILABLE",
            )
        return _make_cell(
            None,
            observation_ids=sorted({oid for p in valid for oid in p["operands"]}),
            method="REPORTED_BALANCE_SHEET",
            status="CONFLICT" if any("CONFLICT" in e for e in errors) else INSUFFICIENT_HISTORY,
            reason=errors[0] if errors else "MISSING_STOCK_BALANCE",
        )

    def resolve_parent_equity(qidx: int) -> dict[str, Any]:
        direct = resolve_stock("parent_equity", qidx)
        if direct["value"] is not None:
            return {**direct, "equity_definition": "PARENT_EQUITY_EXCLUDES_NCI"}
        total = resolve_stock("total_equity", qidx)
        nci = resolve_stock("noncontrolling_equity", qidx)
        if total["value"] is not None and nci["value"] is not None:
            return _make_cell(
                total["value"] - nci["value"],
                observation_ids=sorted(set(total["observation_ids"] + nci["observation_ids"])),
                method="TOTAL_EQUITY_MINUS_NONCONTROLLING_EQUITY",
                status="AVAILABLE",
                extra={"equity_definition": "PARENT_EQUITY_EXCLUDES_NCI"},
            )
        if total["value"] is not None and nci["status"] != "CONFLICT":
            # Matches provider_research_valuation.py lines 756-759 / 841-844:
            # explicit total_equity fallback labeled NCI_NOT_DEDUCTED when NCI line is blank.
            return _make_cell(
                total["value"],
                observation_ids=total["observation_ids"],
                method="TOTAL_EQUITY_FALLBACK_NCI_BLANK",
                status="AVAILABLE",
                extra={
                    "equity_definition": "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT",
                    "limitation": "NCI_NOT_DEDUCTED",
                },
            )
        return _make_cell(
            None,
            observation_ids=sorted(set(total["observation_ids"] + nci["observation_ids"])),
            method="PARENT_EQUITY_UNAVAILABLE",
            reason=total["reason"] or nci["reason"] or "MISSING_PARENT_EQUITY",
        )

    def resolve_debt(qidx: int) -> dict[str, Any]:
        if is_financial_na:
            return _make_cell(None, method=None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
        if is_unknown_entity:
            return _make_cell(None, method=None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
        if algolab:
            return resolve_stock("borrowings_and_finance_leases", qidx)
        short = resolve_stock("borrowings_and_finance_leases_short", qidx)
        long_ = resolve_stock("borrowings_and_finance_leases_long", qidx)
        if short["value"] is not None and long_["value"] is not None:
            return _make_cell(
                short["value"] + long_["value"],
                observation_ids=sorted(set(short["observation_ids"] + long_["observation_ids"])),
                method="SHORT_PLUS_LONG_BORROWINGS_AND_FINANCE_LEASES",
                status="AVAILABLE",
                extra={"limitation": "INCLUDES_FINANCE_LEASES_SPLIT_UNRESOLVED"},
            )
        reason = (
            "CONFLICTING_SAME_END_BALANCES"
            if "CONFLICT" in (short["status"], long_["status"])
            else "LONG_TERM_BORROWINGS_LINE_339_BLANK_NOT_ASSUMED_ZERO"
            if short["value"] is not None and long_["value"] is None
            else "SHORT_TERM_BORROWINGS_LINE_321_BLANK_NOT_ASSUMED_ZERO"
            if long_["value"] is not None and short["value"] is None
            else "MISSING_BORROWINGS_LINES_321_AND_339"
        )
        return _make_cell(
            None,
            observation_ids=sorted(set(short["observation_ids"] + long_["observation_ids"])),
            method="SHORT_PLUS_LONG_BORROWINGS_AND_FINANCE_LEASES",
            status="CONFLICT" if "CONFLICT" in reason else INSUFFICIENT_HISTORY,
            reason=reason,
        )

    def resolve_share_count(qidx: int) -> dict[str, Any]:
        """Qualified share count ONLY when explicitly provided (never charter capital / par)."""
        lbl = _quarter_label(qidx)
        year, rem = divmod(qidx, 4)
        q = rem + 1
        if isinstance(external_share_series, Mapping) and lbl in external_share_series:
            entry = external_share_series[lbl]
            if (
                isinstance(entry, Mapping)
                and entry.get("basis_qualified") is True
                and isinstance(entry.get("value"), (int, float))
                and not isinstance(entry.get("value"), bool)
                and entry["value"] > 0
            ):
                return _make_cell(
                    int(entry["value"]),
                    observation_ids=list(entry.get("observation_ids") or ()),
                    method=str(entry.get("share_basis") or "QUALIFIED_EXTERNAL_SHARE_SERIES"),
                    status="AVAILABLE",
                )
        kinds = [k for k, qn in ((f"Q{q}", q), ("6M", 2), ("9M", 3), ("FY", 4)) if qn == q]
        found = [r for k in dict.fromkeys(kinds) for r in share_obs_rows.get((year, k), ())]
        valid = [r for r in found if isinstance(r.get("value"), (int, float)) and r["value"] > 0 and not r["reason_codes"]]
        vals = {int(r["value"]) for r in valid}
        if len(vals) == 1:
            return _make_cell(
                next(iter(vals)),
                observation_ids=[str(r["observation_id"]) for r in valid if r.get("observation_id")],
                method=str(valid[0].get("share_basis") or "QUALIFIED_OBSERVATION_SHARE_COUNT"),
                status="AVAILABLE",
            )
        if len(vals) > 1:
            return _make_cell(None, status="CONFLICT", reason="CONFLICTING_QUALIFIED_SHARE_COUNTS")
        return _make_cell(
            None,
            method=None,
            status=INSUFFICIENT_HISTORY,
            reason="NO_QUALIFIED_SHARE_COUNT_BASIS_IN_VOWNER_EXPORT",
        )

    # Determine revenue metric key by statement family.
    if statement_family == "corporate":
        rev_key = "net_revenue"
        rev_basis = "CORPORATE_NET_REVENUE_MS10"
    elif statement_family == "securities":
        rev_key = "securities_net_revenue"
        rev_basis = "SECURITIES_NET_REVENUE"
    elif statement_family == "bank":
        rev_key = "net_interest_income"
        rev_basis = "BANK_NET_INTEREST_INCOME"
    else:
        rev_key = "net_revenue"
        rev_basis = "UNKNOWN_STATEMENT_FAMILY"

    def build_flow_series(metric_key: str, *, basis_label: str, corporate_only: bool = False) -> dict[str, Any]:
        periods: dict[str, Any] = {}
        for qidx in ordered_q_indices:
            lbl = _quarter_label(qidx)
            if corporate_only and is_financial_na:
                periods[lbl] = _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
            elif corporate_only and is_unknown_entity:
                periods[lbl] = _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
            else:
                periods[lbl] = resolve_discrete_quarter(metric_key, qidx)
        for yr in sorted(fy_years):
            lbl = f"FY{yr}"
            if corporate_only and is_financial_na:
                periods[lbl] = _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
            elif corporate_only and is_unknown_entity:
                periods[lbl] = _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
            else:
                fy = get_raw(metric_key, yr, "FY")
                periods[lbl] = _make_cell(
                    fy["value"],
                    observation_ids=fy["operands"],
                    method="REPORTED_FY",
                    status="AVAILABLE" if fy["value"] is not None else (
                        "CONFLICT" if "CONFLICTING_RESTATEMENT" in fy["reason_codes"] else INSUFFICIENT_HISTORY
                    ),
                    reason=None if fy["value"] is not None else (fy["reason_codes"][0] if fy["reason_codes"] else INSUFFICIENT_HISTORY),
                )
        ttm_curr = (
            _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
            if (corporate_only and is_financial_na)
            else _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
            if (corporate_only and is_unknown_entity)
            else resolve_ttm(metric_key, latest_qidx)
        )
        ttm_prev = (
            _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
            if (corporate_only and is_financial_na)
            else _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
            if (corporate_only and is_unknown_entity)
            else resolve_ttm(metric_key, prior_yoy_qidx)
        )
        return {
            "basis": basis_label,
            "periods": periods,
            "ttm": {"current": ttm_curr, "prior": ttm_prev},
        }

    def build_stock_series(resolver, *, basis_label: str, limitation: str | None = None) -> dict[str, Any]:
        periods = {_quarter_label(qidx): resolver(qidx) for qidx in ordered_q_indices}
        out: dict[str, Any] = {"basis": basis_label, "periods": periods}
        if limitation:
            out["limitation"] = limitation
        return out

    def resolve_receivables(qidx: int) -> dict[str, Any]:
        if is_financial_na:
            return _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
        if is_unknown_entity:
            return _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
        return resolve_stock("receivables_short_term_trade", qidx)

    def resolve_inventory(qidx: int) -> dict[str, Any]:
        if is_financial_na:
            return _make_cell(None, status=NOT_APPLICABLE_ENTITY_CLASS, reason=NOT_APPLICABLE_ENTITY_CLASS)
        if is_unknown_entity:
            return _make_cell(None, status=INSUFFICIENT_HISTORY, reason="ENTITY_CLASS_UNRESOLVED")
        return resolve_stock("inventory", qidx)

    series = {
        "net_revenue": build_flow_series(rev_key, basis_label=rev_basis),
        "parent_profit_after_tax": build_flow_series(
            "parent_profit_after_tax",
            basis_label="B02_CTCK_200_MINUS_203_NOT_201" if statement_family == "securities" and not algolab else "REPORTED_PARENT_PAT",
        ),
        "operating_cash_flow": build_flow_series(
            "operating_cash_flow",
            basis_label="REPORTED_CF_OCF_YTD_BRIDGE",
            corporate_only=True,
        ),
        "interest_bearing_debt": build_stock_series(
            resolve_debt,
            basis_label="BORROWINGS_AND_FINANCE_LEASES_SHORT_PLUS_LONG",
            limitation="INCLUDES_FINANCE_LEASES_SPLIT_UNRESOLVED",
        ),
        "receivables_short_term_trade": build_stock_series(
            resolve_receivables,
            basis_label="SHORT_TERM_TRADE_RECEIVABLES_MS131",
        ),
        "inventory": build_stock_series(
            resolve_inventory,
            basis_label="NET_INVENTORY_MS140",
        ),
        "parent_equity": build_stock_series(
            resolve_parent_equity,
            basis_label="PARENT_EQUITY_OR_LABELED_TOTAL_EQUITY_FALLBACK",
        ),
        "share_count": build_stock_series(
            resolve_share_count,
            basis_label="QUALIFIED_SHARE_COUNT_ONLY_NEVER_PAR_DIVIDED",
        ),
        "cash_dividends_paid": build_flow_series(
            "cash_dividends_paid",
            basis_label="REPORTED_CF_CASH_DIVIDENDS_PAID_SIGNED",
            corporate_only=True,
        ),
    }

    # --- Metrics (Scope 3) ---
    rev_ttm_curr = series["net_revenue"]["ttm"]["current"]
    rev_ttm_prev = series["net_revenue"]["ttm"]["prior"]
    pat_ttm_curr = series["parent_profit_after_tax"]["ttm"]["current"]
    pat_ttm_prev = series["parent_profit_after_tax"]["ttm"]["prior"]
    ocf_ttm_curr = series["operating_cash_flow"]["ttm"]["current"]
    ocf_ttm_prev = series["operating_cash_flow"]["ttm"]["prior"]
    div_ttm_curr = series["cash_dividends_paid"]["ttm"]["current"]

    ttm_cmp_label = (
        f"TTM {latest_period_label} vs {prior_yoy_label}"
        if latest_period_label and prior_yoy_label
        else None
    )
    q_cmp_label = (
        f"{latest_period_label} vs {prior_yoy_label}"
        if latest_period_label and prior_yoy_label
        else None
    )

    revenue_ttm_yoy = _ratio_or_growth(
        rev_ttm_curr["value"],
        rev_ttm_prev["value"],
        is_growth=True,
        period_label=ttm_cmp_label,
        observation_ids=rev_ttm_curr["observation_ids"] + rev_ttm_prev["observation_ids"],
    )
    parent_pat_ttm_yoy = _ratio_or_growth(
        pat_ttm_curr["value"],
        pat_ttm_prev["value"],
        is_growth=True,
        period_label=ttm_cmp_label,
        observation_ids=pat_ttm_curr["observation_ids"] + pat_ttm_prev["observation_ids"],
        nonpositive_reason="NONPOSITIVE_PRIOR_PAT_DENOMINATOR",
    )

    # FY comparison: latest completed FY vs prior FY (FY2025 vs FY2024 on 2024-2026 snapshots).
    sorted_fys = sorted(fy_years)
    cur_fy, prev_fy = (sorted_fys[-1], sorted_fys[-2]) if len(sorted_fys) >= 2 else (None, None)
    fy_cmp_label = f"FY{cur_fy} vs FY{prev_fy}" if cur_fy is not None and prev_fy is not None else None
    if cur_fy is not None and prev_fy is not None:
        rev_fy_cur = series["net_revenue"]["periods"].get(f"FY{cur_fy}") or {}
        rev_fy_prev = series["net_revenue"]["periods"].get(f"FY{prev_fy}") or {}
        pat_fy_cur = series["parent_profit_after_tax"]["periods"].get(f"FY{cur_fy}") or {}
        pat_fy_prev = series["parent_profit_after_tax"]["periods"].get(f"FY{prev_fy}") or {}
        revenue_fy_yoy = _ratio_or_growth(
            rev_fy_cur.get("value"),
            rev_fy_prev.get("value"),
            is_growth=True,
            period_label=fy_cmp_label,
            observation_ids=(rev_fy_cur.get("observation_ids") or []) + (rev_fy_prev.get("observation_ids") or []),
        )
        parent_pat_fy_yoy = _ratio_or_growth(
            pat_fy_cur.get("value"),
            pat_fy_prev.get("value"),
            is_growth=True,
            period_label=fy_cmp_label,
            observation_ids=(pat_fy_cur.get("observation_ids") or []) + (pat_fy_prev.get("observation_ids") or []),
            nonpositive_reason="NONPOSITIVE_PRIOR_PAT_DENOMINATOR",
        )
    else:
        revenue_fy_yoy = _ratio_or_growth(None, None, is_growth=True, period_label=None)
        parent_pat_fy_yoy = _ratio_or_growth(None, None, is_growth=True, period_label=None)

    # Latest quarter YoY (e.g. 2026-Q3 vs 2025-Q3).
    rev_q_cur = series["net_revenue"]["periods"].get(latest_period_label or "") or {}
    rev_q_prev = series["net_revenue"]["periods"].get(prior_yoy_label or "") or {}
    pat_q_cur = series["parent_profit_after_tax"]["periods"].get(latest_period_label or "") or {}
    pat_q_prev = series["parent_profit_after_tax"]["periods"].get(prior_yoy_label or "") or {}
    revenue_latest_q_yoy = _ratio_or_growth(
        rev_q_cur.get("value"),
        rev_q_prev.get("value"),
        is_growth=True,
        period_label=q_cmp_label,
        observation_ids=(rev_q_cur.get("observation_ids") or []) + (rev_q_prev.get("observation_ids") or []),
    )
    parent_pat_latest_q_yoy = _ratio_or_growth(
        pat_q_cur.get("value"),
        pat_q_prev.get("value"),
        is_growth=True,
        period_label=q_cmp_label,
        observation_ids=(pat_q_cur.get("observation_ids") or []) + (pat_q_prev.get("observation_ids") or []),
        nonpositive_reason="NONPOSITIVE_PRIOR_PAT_DENOMINATOR",
    )

    # Corporate working-capital & OCF metrics (N/A for financial entities).
    if is_financial_na:
        ocf_to_parent_pat_ttm = _na_metric()
        ocf_ttm_yoy = _na_metric()
        debt_yoy = _na_metric()
        receivables_yoy = _na_metric()
        receivables_vs_revenue_spread = _na_metric()
        inventory_yoy = _na_metric()
        inventory_vs_revenue_spread = _na_metric()
        cash_dividends_paid_to_ocf_ttm = _na_metric()
    elif is_unknown_entity:
        ocf_to_parent_pat_ttm = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        ocf_ttm_yoy = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        debt_yoy = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        receivables_yoy = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        receivables_vs_revenue_spread = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        inventory_yoy = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        inventory_vs_revenue_spread = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
        cash_dividends_paid_to_ocf_ttm = _ratio_or_growth(None, None, missing_reason="ENTITY_CLASS_UNRESOLVED")
    else:
        ocf_to_parent_pat_ttm = _ratio_or_growth(
            ocf_ttm_curr["value"],
            pat_ttm_curr["value"],
            is_growth=False,
            period_label=f"TTM {latest_period_label}" if latest_period_label else None,
            observation_ids=ocf_ttm_curr["observation_ids"] + pat_ttm_curr["observation_ids"],
            nonpositive_reason="NONPOSITIVE_PAT_DENOMINATOR",
        )
        ocf_ttm_yoy = _ratio_or_growth(
            ocf_ttm_curr["value"],
            ocf_ttm_prev["value"],
            is_growth=True,
            period_label=ttm_cmp_label,
            observation_ids=ocf_ttm_curr["observation_ids"] + ocf_ttm_prev["observation_ids"],
            nonpositive_reason="NONPOSITIVE_PRIOR_OCF_DENOMINATOR",
        )
        if ocf_ttm_curr["value"] is not None and ocf_ttm_prev["value"] is not None:
            ocf_ttm_yoy["change_abs"] = int(ocf_ttm_curr["value"] - ocf_ttm_prev["value"])

        debt_cur = series["interest_bearing_debt"]["periods"].get(latest_period_label or "") or {}
        debt_prev = series["interest_bearing_debt"]["periods"].get(prior_yoy_label or "") or {}
        debt_yoy = _ratio_or_growth(
            debt_cur.get("value"),
            debt_prev.get("value"),
            is_growth=True,
            period_label=q_cmp_label,
            observation_ids=(debt_cur.get("observation_ids") or []) + (debt_prev.get("observation_ids") or []),
            missing_reason=debt_cur.get("reason") or debt_prev.get("reason") or INSUFFICIENT_HISTORY,
        )
        if debt_cur.get("value") is not None and debt_prev.get("value") is not None:
            debt_yoy["change_abs"] = int(debt_cur["value"] - debt_prev["value"])

        recv_cur = series["receivables_short_term_trade"]["periods"].get(latest_period_label or "") or {}
        recv_prev = series["receivables_short_term_trade"]["periods"].get(prior_yoy_label or "") or {}
        receivables_yoy = _ratio_or_growth(
            recv_cur.get("value"),
            recv_prev.get("value"),
            is_growth=True,
            period_label=q_cmp_label,
            observation_ids=(recv_cur.get("observation_ids") or []) + (recv_prev.get("observation_ids") or []),
        )
        if receivables_yoy["value"] is not None and revenue_ttm_yoy["value"] is not None:
            receivables_vs_revenue_spread = {
                "value": round(receivables_yoy["value"] - revenue_ttm_yoy["value"], 6),
                "status": "AVAILABLE",
                "reason": None,
                "period_label": q_cmp_label,
                "observation_ids": sorted(set(receivables_yoy["observation_ids"] + revenue_ttm_yoy["observation_ids"])),
            }
        else:
            receivables_vs_revenue_spread = {
                "value": None,
                "status": INSUFFICIENT_HISTORY,
                "reason": receivables_yoy["reason"] or revenue_ttm_yoy["reason"] or INSUFFICIENT_HISTORY,
                "period_label": q_cmp_label,
                "observation_ids": [],
            }

        inv_cur = series["inventory"]["periods"].get(latest_period_label or "") or {}
        inv_prev = series["inventory"]["periods"].get(prior_yoy_label or "") or {}
        inventory_yoy = _ratio_or_growth(
            inv_cur.get("value"),
            inv_prev.get("value"),
            is_growth=True,
            period_label=q_cmp_label,
            observation_ids=(inv_cur.get("observation_ids") or []) + (inv_prev.get("observation_ids") or []),
        )
        if inventory_yoy["value"] is not None and revenue_ttm_yoy["value"] is not None:
            inventory_vs_revenue_spread = {
                "value": round(inventory_yoy["value"] - revenue_ttm_yoy["value"], 6),
                "status": "AVAILABLE",
                "reason": None,
                "period_label": q_cmp_label,
                "observation_ids": sorted(set(inventory_yoy["observation_ids"] + revenue_ttm_yoy["observation_ids"])),
            }
        else:
            inventory_vs_revenue_spread = {
                "value": None,
                "status": INSUFFICIENT_HISTORY,
                "reason": inventory_yoy["reason"] or revenue_ttm_yoy["reason"] or INSUFFICIENT_HISTORY,
                "period_label": q_cmp_label,
                "observation_ids": [],
            }

        # Cash dividends paid / OCF (outflow must be unambiguously <= 0 across R3b operands).
        div_operands = div_ttm_curr.get("operand_values")
        div_sign_ok = (
            div_ttm_curr["value"] is not None
            and div_ttm_curr["value"] <= 0
            and (div_operands is None or all(v is not None and v <= 0 for v in div_operands))
        )
        if div_ttm_curr["value"] is None:
            cash_dividends_paid_to_ocf_ttm = _ratio_or_growth(
                None,
                ocf_ttm_curr["value"],
                period_label=f"TTM {latest_period_label}" if latest_period_label else None,
                missing_reason=div_ttm_curr["reason"] or INSUFFICIENT_HISTORY,
            )
        elif not div_sign_ok:
            cash_dividends_paid_to_ocf_ttm = {
                "value": None,
                "status": "NOT_MEANINGFUL",
                "reason": "DIVIDEND_CASH_OUTFLOW_SIGN_AMBIGUOUS",
                "period_label": f"TTM {latest_period_label}" if latest_period_label else None,
                "observation_ids": div_ttm_curr["observation_ids"],
            }
        else:
            div_outflow = -int(div_ttm_curr["value"])
            cash_dividends_paid_to_ocf_ttm = _ratio_or_growth(
                div_outflow,
                ocf_ttm_curr["value"],
                is_growth=False,
                period_label=f"TTM {latest_period_label}" if latest_period_label else None,
                observation_ids=div_ttm_curr["observation_ids"] + ocf_ttm_curr["observation_ids"],
                nonpositive_reason="NONPOSITIVE_OCF_DENOMINATOR",
            )
            cash_dividends_paid_to_ocf_ttm["cash_dividends_paid_outflow_ttm"] = div_outflow

    # Share count change YoY (applicable to all entity classes ONLY when qualified basis exists).
    sh_cur = series["share_count"]["periods"].get(latest_period_label or "") or {}
    sh_prev = series["share_count"]["periods"].get(prior_yoy_label or "") or {}
    share_count_change_yoy = _ratio_or_growth(
        sh_cur.get("value"),
        sh_prev.get("value"),
        is_growth=True,
        period_label=q_cmp_label,
        observation_ids=(sh_cur.get("observation_ids") or []) + (sh_prev.get("observation_ids") or []),
        missing_reason=sh_cur.get("reason") or sh_prev.get("reason") or "NO_QUALIFIED_SHARE_COUNT_BASIS_IN_VOWNER_EXPORT",
    )

    # ROE (TTM parent PAT / average parent equity across latest & prior-year same quarter).
    eq_cur = series["parent_equity"]["periods"].get(latest_period_label or "") or {}
    eq_prev = series["parent_equity"]["periods"].get(prior_yoy_label or "") or {}
    if eq_cur.get("value") is not None and eq_prev.get("value") is not None:
        avg_equity = (eq_cur["value"] + eq_prev["value"]) / 2.0
        eq_def = (
            "PARENT_EQUITY_EXCLUDES_NCI"
            if eq_cur.get("equity_definition") == "PARENT_EQUITY_EXCLUDES_NCI"
            and eq_prev.get("equity_definition") == "PARENT_EQUITY_EXCLUDES_NCI"
            else "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT"
        )
        roe_ttm = _ratio_or_growth(
            pat_ttm_curr["value"],
            avg_equity,
            is_growth=False,
            period_label=f"TTM {latest_period_label} / avg({prior_yoy_label},{latest_period_label})",
            observation_ids=(
                pat_ttm_curr["observation_ids"]
                + (eq_cur.get("observation_ids") or [])
                + (eq_prev.get("observation_ids") or [])
            ),
            nonpositive_reason="NONPOSITIVE_AVERAGE_EQUITY_DENOMINATOR",
        )
        roe_ttm["equity_definition"] = eq_def
        roe_ttm["average_parent_equity"] = avg_equity
        roe_ttm["method"] = ROE_TTM_METHOD if eq_def == "PARENT_EQUITY_EXCLUDES_NCI" else ROE_TTM_METHOD_TOTAL_EQUITY
    else:
        roe_ttm = _ratio_or_growth(
            None,
            None,
            is_growth=False,
            period_label=f"TTM {latest_period_label}" if latest_period_label else None,
            missing_reason=eq_cur.get("reason") or eq_prev.get("reason") or INSUFFICIENT_HISTORY,
        )
        roe_ttm["equity_definition"] = None
        roe_ttm["method"] = ROE_TTM_METHOD

    metrics = {
        "revenue_ttm_yoy": revenue_ttm_yoy,
        "parent_pat_ttm_yoy": parent_pat_ttm_yoy,
        "revenue_fy_yoy": revenue_fy_yoy,
        "parent_pat_fy_yoy": parent_pat_fy_yoy,
        "fy_comparison_periods": {"current_fy": cur_fy, "prior_fy": prev_fy},
        "revenue_latest_q_yoy": revenue_latest_q_yoy,
        "parent_pat_latest_q_yoy": parent_pat_latest_q_yoy,
        "ocf_to_parent_pat_ttm": ocf_to_parent_pat_ttm,
        "debt_yoy": debt_yoy,
        "ocf_ttm_yoy": ocf_ttm_yoy,
        "receivables_yoy": receivables_yoy,
        "receivables_vs_revenue_spread": receivables_vs_revenue_spread,
        "inventory_yoy": inventory_yoy,
        "inventory_vs_revenue_spread": inventory_vs_revenue_spread,
        "share_count_change_yoy": share_count_change_yoy,
        "cash_dividends_paid_to_ocf_ttm": cash_dividends_paid_to_ocf_ttm,
        "roe_ttm": roe_ttm,
        "parent_pat_ttm_max_quarter_share": _profit_spike_metric(series, latest_qidx, thresholds),
    }

    # --- Deterministic Value-Trap Warning Checks (Scope 4) ---
    warning_checks: dict[str, dict[str, Any]] = {}

    # 1. PROFIT_DECLINE_TTM
    if pat_ttm_curr["value"] is None or pat_ttm_prev["value"] is None:
        warning_checks["PROFIT_DECLINE_TTM"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": pat_ttm_curr["reason"] or pat_ttm_prev["reason"] or INSUFFICIENT_HISTORY,
            "threshold": thresholds["profit_decline_ttm_min_growth"],
            "observed": None,
        }
    elif pat_ttm_prev["value"] > 0:
        g = (pat_ttm_curr["value"] - pat_ttm_prev["value"]) / pat_ttm_prev["value"]
        triggered = g < thresholds["profit_decline_ttm_min_growth"]
        warning_checks["PROFIT_DECLINE_TTM"] = {
            "status": "TRIGGERED" if triggered else "CLEAR",
            "reason": "PARENT_PAT_TTM_DECLINED_YOY" if triggered else None,
            "threshold": thresholds["profit_decline_ttm_min_growth"],
            "observed": round(g, 6),
        }
    else:
        # Prior TTM PAT <= 0: triggered if current PAT is still worse (more negative).
        worse = pat_ttm_curr["value"] < pat_ttm_prev["value"]
        warning_checks["PROFIT_DECLINE_TTM"] = {
            "status": "TRIGGERED" if worse else "CLEAR",
            "reason": "PARENT_PAT_TTM_LOSS_WIDENED" if worse else "PRIOR_PAT_NONPOSITIVE_IMPROVED",
            "threshold": thresholds["profit_decline_ttm_min_growth"],
            "observed": None,
        }

    # 2. EARNINGS_NOT_BACKED_BY_CASH
    warning_checks["EARNINGS_NOT_BACKED_BY_CASH"] = _cash_backing_check(
        series, latest_qidx, thresholds, entity_class, is_financial_na, is_unknown_entity,
        pat_ttm_curr, ocf_ttm_curr)

    # 3. RECEIVABLES_OUTGROW_REVENUE
    if is_financial_na:
        warning_checks["RECEIVABLES_OUTGROW_REVENUE"] = {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "reason": f"ENTITY_CLASS:{entity_class}",
            "threshold": thresholds["receivables_vs_revenue_max_spread"],
            "observed": None,
        }
    elif is_unknown_entity:
        warning_checks["RECEIVABLES_OUTGROW_REVENUE"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": "ENTITY_CLASS_UNRESOLVED",
            "threshold": thresholds["receivables_vs_revenue_max_spread"],
            "observed": None,
        }
    elif receivables_vs_revenue_spread["value"] is None or receivables_yoy["value"] is None:
        warning_checks["RECEIVABLES_OUTGROW_REVENUE"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": receivables_vs_revenue_spread["reason"] or INSUFFICIENT_HISTORY,
            "threshold": thresholds["receivables_vs_revenue_max_spread"],
            "observed": None,
        }
    else:
        spread = receivables_vs_revenue_spread["value"]
        triggered = receivables_yoy["value"] > 0 and spread > thresholds["receivables_vs_revenue_max_spread"]
        warning_checks["RECEIVABLES_OUTGROW_REVENUE"] = {
            "status": "TRIGGERED" if triggered else "CLEAR",
            "reason": "RECEIVABLES_YOY_EXCEEDS_REVENUE_TTM_YOY" if triggered else None,
            "threshold": thresholds["receivables_vs_revenue_max_spread"],
            "observed": spread,
        }

    # 4. INVENTORY_OUTGROW_REVENUE
    if is_financial_na:
        warning_checks["INVENTORY_OUTGROW_REVENUE"] = {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "reason": f"ENTITY_CLASS:{entity_class}",
            "threshold": thresholds["inventory_vs_revenue_max_spread"],
            "observed": None,
        }
    elif is_unknown_entity:
        warning_checks["INVENTORY_OUTGROW_REVENUE"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": "ENTITY_CLASS_UNRESOLVED",
            "threshold": thresholds["inventory_vs_revenue_max_spread"],
            "observed": None,
        }
    elif inventory_vs_revenue_spread["value"] is None or inventory_yoy["value"] is None:
        warning_checks["INVENTORY_OUTGROW_REVENUE"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": inventory_vs_revenue_spread["reason"] or INSUFFICIENT_HISTORY,
            "threshold": thresholds["inventory_vs_revenue_max_spread"],
            "observed": None,
        }
    else:
        spread = inventory_vs_revenue_spread["value"]
        triggered = inventory_yoy["value"] > 0 and spread > thresholds["inventory_vs_revenue_max_spread"]
        warning_checks["INVENTORY_OUTGROW_REVENUE"] = {
            "status": "TRIGGERED" if triggered else "CLEAR",
            "reason": "INVENTORY_YOY_EXCEEDS_REVENUE_TTM_YOY" if triggered else None,
            "threshold": thresholds["inventory_vs_revenue_max_spread"],
            "observed": spread,
        }

    # 5. DEBT_UP_WHILE_OCF_DOWN
    if is_financial_na:
        warning_checks["DEBT_UP_WHILE_OCF_DOWN"] = {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "reason": f"ENTITY_CLASS:{entity_class}",
            "threshold": {
                "debt_up_min_growth": thresholds["debt_up_min_growth"],
                "ocf_down_max_growth": thresholds["ocf_down_max_growth"],
            },
            "observed": None,
        }
    elif is_unknown_entity:
        warning_checks["DEBT_UP_WHILE_OCF_DOWN"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": "ENTITY_CLASS_UNRESOLVED",
            "threshold": {
                "debt_up_min_growth": thresholds["debt_up_min_growth"],
                "ocf_down_max_growth": thresholds["ocf_down_max_growth"],
            },
            "observed": None,
        }
    elif debt_yoy["value"] is None or ocf_ttm_curr["value"] is None or ocf_ttm_prev["value"] is None:
        warning_checks["DEBT_UP_WHILE_OCF_DOWN"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": debt_yoy["reason"] or ocf_ttm_curr["reason"] or ocf_ttm_prev["reason"] or INSUFFICIENT_HISTORY,
            "threshold": {
                "debt_up_min_growth": thresholds["debt_up_min_growth"],
                "ocf_down_max_growth": thresholds["ocf_down_max_growth"],
            },
            "observed": None,
        }
    else:
        debt_up = debt_yoy["value"] > thresholds["debt_up_min_growth"]
        ocf_curr_v, ocf_prev_v = ocf_ttm_curr["value"], ocf_ttm_prev["value"]
        if ocf_prev_v > 0:
            ocf_rel_change = (ocf_curr_v - ocf_prev_v) / ocf_prev_v
            ocf_down = ocf_rel_change < thresholds["ocf_down_max_growth"]
        elif ocf_prev_v < 0:
            ocf_rel_change = (ocf_curr_v - ocf_prev_v) / abs(ocf_prev_v)
            ocf_down = ocf_rel_change < thresholds["ocf_down_max_growth"]
        else:
            ocf_rel_change = None
            ocf_down = ocf_curr_v < 0
        triggered = debt_up and ocf_down
        warning_checks["DEBT_UP_WHILE_OCF_DOWN"] = {
            "status": "TRIGGERED" if triggered else "CLEAR",
            "reason": "DEBT_INCREASED_WHILE_OCF_TTM_DECLINED" if triggered else None,
            "threshold": {
                "debt_up_min_growth": thresholds["debt_up_min_growth"],
                "ocf_down_max_growth": thresholds["ocf_down_max_growth"],
            },
            "observed": {
                "debt_yoy": debt_yoy["value"],
                "ocf_rel_change": round(ocf_rel_change, 6) if ocf_rel_change is not None else None,
            },
        }

    # 6. DILUTION
    if share_count_change_yoy["value"] is None:
        warning_checks["DILUTION"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": share_count_change_yoy["reason"] or "NO_QUALIFIED_SHARE_COUNT_BASIS_IN_VOWNER_EXPORT",
            "threshold": thresholds["dilution_max_share_growth_yoy"],
            "observed": None,
        }
    else:
        triggered = share_count_change_yoy["value"] > thresholds["dilution_max_share_growth_yoy"]
        warning_checks["DILUTION"] = {
            "status": "TRIGGERED" if triggered else "CLEAR",
            "reason": "QUALIFIED_SHARE_COUNT_GREW_ABOVE_THRESHOLD" if triggered else None,
            "threshold": thresholds["dilution_max_share_growth_yoy"],
            "observed": share_count_change_yoy["value"],
        }

    # 7. DIVIDEND_NOT_COVERED_BY_OCF
    if is_financial_na:
        warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
            "status": NOT_APPLICABLE_ENTITY_CLASS,
            "reason": f"ENTITY_CLASS:{entity_class}",
            "threshold": thresholds["dividend_to_ocf_max_ratio"],
            "observed": None,
        }
    elif is_unknown_entity:
        warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": "ENTITY_CLASS_UNRESOLVED",
            "threshold": thresholds["dividend_to_ocf_max_ratio"],
            "observed": None,
        }
    elif (
        cash_dividends_paid_to_ocf_ttm.get("cash_dividends_paid_outflow_ttm") is None
        or ocf_ttm_curr["value"] is None
    ):
        warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
            "status": INSUFFICIENT_HISTORY,
            "reason": cash_dividends_paid_to_ocf_ttm["reason"] or ocf_ttm_curr["reason"] or INSUFFICIENT_HISTORY,
            "threshold": thresholds["dividend_to_ocf_max_ratio"],
            "observed": None,
        }
    else:
        outflow = cash_dividends_paid_to_ocf_ttm["cash_dividends_paid_outflow_ttm"]
        if outflow <= 0:
            warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
                "status": "CLEAR",
                "reason": "NO_CASH_DIVIDEND_OUTFLOW_TTM",
                "threshold": thresholds["dividend_to_ocf_max_ratio"],
                "observed": 0.0,
            }
        elif ocf_ttm_curr["value"] <= 0:
            warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
                "status": "TRIGGERED",
                "reason": "CASH_DIVIDEND_PAID_WITH_NONPOSITIVE_OCF",
                "threshold": thresholds["dividend_to_ocf_max_ratio"],
                "observed": None,
            }
        else:
            ratio = cash_dividends_paid_to_ocf_ttm["value"]
            triggered = ratio is not None and ratio > thresholds["dividend_to_ocf_max_ratio"]
            warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"] = {
                "status": "TRIGGERED" if triggered else "CLEAR",
                "reason": "CASH_DIVIDEND_EXCEEDS_OCF_TTM" if triggered else None,
                "threshold": thresholds["dividend_to_ocf_max_ratio"],
                "observed": ratio,
            }

    # 8. NON_RECURRING_RESEARCH_LEAD (from config/non_recurring_research_leads.json)
    #    L7: also TRIGGERED by a detected single-quarter profit spike (a research lead to verify in
    #    filings, never proof of a non-recurring item and never a multiple adjustment).
    spike = metrics["parent_pat_ttm_max_quarter_share"]
    detection = {k: spike.get(k) for k in ("max_quarter", "value", "parent_pat_ttm", "parent_pat_ttm_normalized")} \
        if spike.get("spike_detected") else None
    if non_recurring_leads or detection:
        warning_checks["NON_RECURRING_RESEARCH_LEAD"] = {
            "status": "TRIGGERED",
            "reason": (
                "EXISTING_NON_RECURRING_RESEARCH_LEAD" if non_recurring_leads and not detection
                else "DETECTED_SINGLE_QUARTER_PROFIT_SPIKE" if not non_recurring_leads
                else "EXISTING_NON_RECURRING_RESEARCH_LEAD_AND_DETECTED_SINGLE_QUARTER_PROFIT_SPIKE"
            ),
            "leads": [dict(entry) for entry in non_recurring_leads],
            "detected_profit_spike": detection,
        }
    else:
        warning_checks["NON_RECURRING_RESEARCH_LEAD"] = {
            "status": "CLEAR",
            "reason": None,
            "leads": [],
            "detected_profit_spike": None,
        }

    dividend_check = warning_checks["DIVIDEND_NOT_COVERED_BY_OCF"]
    if dividend_check["status"] in EVALUATED_STATUSES:
        limitations = list(DIVIDEND_COVERAGE_LIMITATIONS)
        if warning_checks["EARNINGS_NOT_BACKED_BY_CASH"].get("reason") == "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER":
            limitations.append("OCF_TTM_DEPENDS_ON_SINGLE_QUARTER")
        dividend_check["limitations"] = limitations

    triggered_warnings = [code for code in WARNING_CODES if warning_checks[code]["status"] == "TRIGGERED"]
    data_quality_diagnostics = _evaluate_data_quality_diagnostics(
        metric_rows=metric_rows,
        raw_rows=raw_rows,
        fy_years=fy_years,
        ordered_q_indices=ordered_q_indices,
        latest_qidx=latest_qidx,
        get_raw=get_raw,
        resolve_discrete_quarter=resolve_discrete_quarter,
        resolve_stock=resolve_stock,
        share_obs_rows=share_obs_rows,
        resolve_share_count=resolve_share_count,
    )
    bank_sector_diagnostics = _evaluate_bank_sector_diagnostics(
        entity_class=entity_class,
        statement_family=statement_family,
        latest_qidx=latest_qidx,
        latest_period_label=latest_period_label,
        resolve_stock=resolve_stock,
        resolve_ttm=resolve_ttm,
    )

    return {
        "ticker": ticker,
        "entity_class": entity_class,
        "statement_family": statement_family,
        "statement_scope": scope,
        "statement_scope_note": scope_note,
        "unit": unit_text,
        "multiplier_to_vnd": multiplier,
        "latest_period": latest_period_label,
        "prior_yoy_period": prior_yoy_label,
        "latest_ttm_window": pat_ttm_curr.get("window") or rev_ttm_curr.get("window"),
        "prior_ttm_window": pat_ttm_prev.get("window") or rev_ttm_prev.get("window"),
        "periods_available": [_quarter_label(q) for q in ordered_q_indices] + [f"FY{y}" for y in sorted_fys],
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "authority": AUTHORITY,
        "rights_grant_ids": [OWNER_GRANT],
        "warnings": triggered_warnings,
        "warning_count": len(triggered_warnings),
        "non_recurring_leads": [dict(entry) for entry in non_recurring_leads],
        "warning_checks": warning_checks,
        "warning_coverage": row_warning_coverage(warning_checks),
        "data_quality_diagnostics": data_quality_diagnostics,
        "bank_sector_diagnostics": bank_sector_diagnostics,
        "metrics": metrics,
        "series": series,
    }


def build_vowner_fundamental_trends(
    retained_evidence_root: Path | None,
    session: str,
    *,
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
    session_pin: Mapping[str, Any] | None = None,
    snapshot_dir: Path | None = None,
    entity_profiles: Mapping[str, str] | None = None,
    share_count_series: Mapping[str, Mapping[str, Any]] | None = None,
    non_recurring_leads_path: Path | None = None,
    config_path: Path | None = None,
    surface: str = SURFACE,
) -> dict[str, Any]:
    """Build multi-period V-OWNER fundamental trends and value-trap warnings (LOCAL only).

    Fail-closed on rights, surface, pin drift, hash mismatch, or oversized snapshot.
    Fail-soft to UNAVAILABLE with reason when no V-OWNER snapshot is present.
    """
    root = _repo_root(repo_root)
    config = load_trends_config(root, config_path=config_path)
    rights_obj = load_rights() if rights is None else rights
    allowed, deny_reason = _check_surface_rights(rights_obj, surface=surface, repo_root=root)
    if not allowed:
        return _unavailable_payload(
            session=session,
            reason=deny_reason or "V_OWNER_RIGHTS_UNAUTHORIZED",
            surface=surface,
            status="DENY",
            config=config,
        )

    if retained_evidence_root is None and snapshot_dir is None:
        return _unavailable_payload(
            session=session,
            reason="NO_RETAINED_EVIDENCE_ROOT",
            surface=surface,
            config=config,
        )

    # Respect session-frozen pin exclusively when provided; do NOT re-resolve ACTIVE_SNAPSHOT.
    explicit_pin: dict[str, Any] | None = None
    expected_identity: str | None = None
    if session_pin is not None:
        try:
            explicit_pin = _build_session_pin(session_pin)
            expected_identity = str(session_pin.get("snapshot_identity") or "") or None
        except ValueError as exc:
            return _unavailable_payload(
                session=session,
                reason=str(exc),
                surface=surface,
                config=config,
            )

    try:
        resolved = owner_store.resolve_active_snapshot(
            retained_root=retained_evidence_root,
            repo_root=root,
            snapshot_dir=snapshot_dir,
            pin=explicit_pin,
        )
        if resolved is None:
            return _unavailable_payload(
                session=session,
                reason="V_OWNER_SNAPSHOT_DISABLED",
                surface=surface,
                config=config,
            )
        folder = Path(resolved["folder"])
        if not folder.is_dir():
            return _unavailable_payload(
                session=session,
                reason="V_OWNER_SNAPSHOT_MISSING",
                surface=surface,
                config=config,
            )
        # Reuse provider_research_valuation.load_owner_snapshot with the exact pin to validate
        # manifest, facts_sha256, rows_sha256, conflicts, resource bounds, and snapshot summary.
        _owner_rows, snapshot_meta = load_owner_snapshot(
            retained_root=retained_evidence_root,
            repo_root=root,
            snapshot_dir=folder,
            pin=explicit_pin if explicit_pin is not None else resolved,
        )
        if snapshot_meta is None:
            return _unavailable_payload(
                session=session,
                reason="V_OWNER_SNAPSHOT_VERIFICATION_FAILED",
                surface=surface,
                config=config,
            )
        if expected_identity and snapshot_meta.get("snapshot_identity") != expected_identity:
            return _unavailable_payload(
                session=session,
                reason="V_OWNER_SESSION_SNAPSHOT_DRIFT",
                surface=surface,
                config=config,
            )
        if session_pin is not None:
            snapshot_meta = {
                **snapshot_meta,
                "selection_source": session_pin.get("selection_source") or snapshot_meta.get("selection_source"),
                "session_frozen": True,
            }
        limits = owner_store.resolve_limits(resolved)
        obs_path = folder / "observations.jsonl"
        by_ticker_scope, stream_stats = _stream_verified_observations(
            obs_path,
            expected_rows_sha256=resolved["rows_sha256"],
            limits=limits,
            session_date=_parse_iso_date(session),
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _unavailable_payload(
            session=session,
            reason=f"V_OWNER_SNAPSHOT_UNREADABLE:{type(exc).__name__}:{str(exc)[:120]}",
            surface=surface,
            config=config,
        )

    profiles = (
        {str(k).upper().strip(): str(v).lower().strip() for k, v in entity_profiles.items()}
        if entity_profiles is not None
        else load_layered_entity_profiles()
    )
    leads_path = (
        non_recurring_leads_path
        if non_recurring_leads_path is not None
        else root / str(config.get("non_recurring_leads_path") or DEFAULT_LEADS_RELATIVE_PATH)
    )
    leads_by_ticker = load_non_recurring_leads(root, leads_path=leads_path, session=session)
    non_corporate = frozenset(config["entity_classes_not_applicable_corporate_working_capital"])
    thresholds = config["thresholds"]

    rows: list[dict[str, Any]] = []
    for ticker in sorted(by_ticker_scope):
        entity_cls = profiles.get(ticker, "unknown")
        ext_shares = (share_count_series or {}).get(ticker) if isinstance(share_count_series, Mapping) else None
        row = _evaluate_ticker(
            ticker,
            by_ticker_scope[ticker],
            entity_class=entity_cls,
            non_corporate_classes=non_corporate,
            thresholds=thresholds,
            non_recurring_leads=leads_by_ticker.get(ticker, ()),
            external_share_series=ext_shares,
        )
        rows.append(row)

    warning_summary = {
        code: sum(1 for row in rows if code in row["warnings"])
        for code in WARNING_CODES
    }
    entity_class_counts: dict[str, int] = {}
    scope_counts: dict[str, int] = {}
    for row in rows:
        ec = row["entity_class"]
        sc = row["statement_scope"]
        entity_class_counts[ec] = entity_class_counts.get(ec, 0) + 1
        scope_counts[sc] = scope_counts.get(sc, 0) + 1

    data_quality_diagnostic_summary = {
        "eps_q4_copies_fy_flagged": sum(
            1 for row in rows
            if ((row.get("data_quality_diagnostics") or {}).get("eps_q4_copies_fy") or {}).get("status") == "FLAGGED"
        ),
        "da_zero_vs_accumulated_depreciation_flagged": sum(
            1 for row in rows
            if ((row.get("data_quality_diagnostics") or {}).get("da_zero_vs_accumulated_depreciation") or {}).get("status") == "FLAGGED"
        ),
    }
    bank_sector_diagnostics_count = sum(
        1 for row in rows
        if (row.get("bank_sector_diagnostics") or {}).get("status") == "AVAILABLE"
    )

    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": surface,
        "distribution_surface": surface,
        "distribution_status": "ALLOWED",
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "session": session,
        "status": "AVAILABLE" if rows else "UNAVAILABLE",
        "reason": None if rows else "NO_V_OWNER_TREND_ROWS",
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "authority": AUTHORITY,
        "rights_grant_ids": [OWNER_GRANT],
        "source": {
            "vietstock_owner_snapshot": snapshot_meta,
            "observation_count_scanned": stream_stats["observation_count"],
            "tracked_observation_count": stream_stats["tracked_observation_count"],
            "future_dated_skipped": stream_stats["future_dated_skipped"],
        },
        "config_schema": config["schema"],
        "thresholds": thresholds,
        "entity_classes_not_applicable_corporate_working_capital": sorted(non_corporate),
        "ticker_count": len(rows),
        "entity_class_counts": dict(sorted(entity_class_counts.items())),
        "statement_scope_counts": dict(sorted(scope_counts.items())),
        "warning_summary": warning_summary,
        "tickers_with_warnings": sum(1 for row in rows if row["warning_count"] > 0),
        "warning_coverage": summarize_warning_coverage(rows),
        "data_quality_diagnostic_summary": data_quality_diagnostic_summary,
        "bank_sector_diagnostics_count": bank_sector_diagnostics_count,
        "rows": rows,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload



def extend_algolab_trends(payload, retained_root, local_valuation, *, repo_root=None, rights=None):
    """Append verified quarters from the valuation session's exact Algolab pin for LOCAL display."""
    from stocklookup_core.financial import algolab_owner_snapshot as algo
    from stocklookup_core.valuation.provider_research_valuation import qualify

    if retained_root is None or payload.get("publication_surface") != SURFACE or payload.get("status") == "DENY":
        return payload
    if local_valuation.get("session") != payload.get("session"):
        return payload
    identities = {cell["algolab_snapshot_identity"]
                  for row in local_valuation.get("rows", [])
                  for cell in row.get("metrics", {}).values()
                  if cell and cell.get("provider") == algo.PROVIDER and cell.get("algolab_snapshot_identity")}
    pin = (local_valuation.get("source") or {}).get("algolab_owner_snapshot")
    if pin is None and len(identities) == 1:
        pin = {"schema": algo.SCHEMA, "snapshot_identity": next(iter(identities))}
    if not pin or pin.get("status") == "UNAVAILABLE" or (identities and identities != {pin.get("snapshot_identity")}):
        return payload
    root = _repo_root(repo_root)
    history, verified = algo.load(retained_root, repo_root=root, pin=pin, quality_history=True)
    if verified is None:
        return payload
    rights = load_rights() if rights is None else rights
    profiles = load_layered_entity_profiles()
    profiles.update({r["ticker"]: r["entity_class"] for r in local_valuation.get("rows", [])
                     if r.get("entity_class") and r["entity_class"] != "unknown"})
    config = load_trends_config(root)
    existing = {row["ticker"] for row in payload.get("rows", [])}
    grouped = defaultdict(list)
    families = {}
    fields = {"attributable_net_income": "parent_profit_after_tax",
              "operating_cash_flow": "operating_cash_flow",
              "parent_equity": "parent_equity",
              "borrowings_and_finance_leases": "borrowings_and_finance_leases"}
    from stocklookup_core.valuation.provider_research_valuation import observed_by_cutoff
    source = local_valuation.get("source") or {}
    cutoff = source.get("algolab_knowledge_cutoff") or source.get("requested_at")
    history = [fact for fact in history if observed_by_cutoff(fact, cutoff)]
    history_by_ticker = defaultdict(list)
    for fact in history:
        history_by_ticker[fact["ticker"]].append(fact)
    conflicts = {ticker for ticker, facts in history_by_ticker.items()
                 if algo.entity_form_conflict(facts, profiles.get(ticker, "unknown"))}
    for fact in history:
        ticker = fact["ticker"]
        if ticker in conflicts:
            continue
        if ticker in existing:
            continue
        qualified, _ = qualify(fact, session=payload["session"], rights=rights, maximum_quarter_lag=12)
        if qualified is None:
            continue
        entity = profiles.get(ticker, "unknown")
        family = {"BANK": "bank", "SECURITIES": "securities", "NON_FINANCE": "corporate"}.get(
            fact.get("statement_form"), entity)
        if family not in {"bank", "securities", "corporate"}:
            continue
        if ticker in families and families[ticker] != family:
            families[ticker] = None
            continue
        families[ticker] = family
        metric = fact["canonical_metric"]
        key = fields.get(metric)
        if metric == "revenue":
            key = {"bank": "net_interest_income", "securities": "securities_net_revenue",
                   "corporate": "net_revenue"}[family]
        if key is None:
            continue
        year, quarter = divmod(algo.quarter_index(fact["native_period_label"]), 4)
        grouped[ticker].append({"metric": key, "period_year": year, "period_kind": f"Q{quarter + 1}",
                                "value": round(qualified["value"]), "unit": "1 VND",
                                "statement_family": family, "reason_codes": [],
                                "observation_id": fact["source_lineage"]["fact_id"]})
    appended = []
    for ticker, observations in sorted(grouped.items()):
        if not families[ticker]:
            continue
        family = families[ticker]
        entity = profiles.get(ticker, "unknown")
        if entity == "unknown" and family in {"bank", "securities"}:
            entity = family
        if entity == "insurance":
            continue
        row = _evaluate_ticker(ticker, {"consolidated": observations}, entity_class=entity,
                               non_corporate_classes=frozenset(config["entity_classes_not_applicable_corporate_working_capital"]),
                               thresholds=config["thresholds"], non_recurring_leads=[], algolab=True)
        row.update(provider=algo.PROVIDER, source_class="ALGOLAB-OWNER",
                   attribution="Algolab (tài khoản Owner)", snapshot_identity=verified["snapshot_identity"],
                   rights_grant_ids=[algo.GRANT], statement_scope_note=algo.SCOPE_EVIDENCE)
        row["series"]["net_revenue"]["basis"] = {"bank": "ALGOLAB_NET_INTEREST_INCOME",
            "securities": "ALGOLAB_SECURITIES_REVENUE", "corporate": "ALGOLAB_NET_REVENUE"}[family]
        row["series"]["operating_cash_flow"]["basis"] = "ALGOLAB_REPORTED_STANDALONE_QUARTER"
        row["series"]["interest_bearing_debt"]["basis"] = "ALGOLAB_MAPPED_BORROWINGS_AND_FINANCE_LEASES"
        row["series"]["parent_equity"]["basis"] = "ALGOLAB_TOTAL_EQUITY_MINUS_NCI"
        row["data_quality_diagnostics"] = {
            k: {"status": "NOT_AVAILABLE", "reason": "ALGOLAB_REQUIRED_LINES_NOT_MAPPED"}
            for k in row["data_quality_diagnostics"]}
        if entity == "bank":
            row["bank_sector_diagnostics"] = {"status": "NOT_AVAILABLE", "reason": "ALGOLAB_REQUIRED_LINES_NOT_MAPPED"}
        # A missing spike comparison is inconclusive, including when revenue is missing.
        spike = row["metrics"]["parent_pat_ttm_max_quarter_share"]
        if not spike.get("spike_detected") and (spike.get("status") != "AVAILABLE" or
                                                spike.get("max_quarter_revenue_to_median_other_quarters") is None):
            row["warning_checks"]["NON_RECURRING_RESEARCH_LEAD"] = {
                "status": INSUFFICIENT_HISTORY, "reason": "ALGOLAB_SPIKE_COMPARISON_INCOMPLETE"}
        row["warning_coverage"] = row_warning_coverage(row["warning_checks"])
        # Parent PAT margin is comparable within the same form; bank revenue is net interest income.
        for suffix, pat, rev, label in (
            ("latest_q", row["series"]["parent_profit_after_tax"]["periods"].get(row["latest_period"], {}),
             row["series"]["net_revenue"]["periods"].get(row["latest_period"], {}), row["latest_period"]),
            ("ttm", row["series"]["parent_profit_after_tax"]["ttm"]["current"],
             row["series"]["net_revenue"]["ttm"]["current"], row["latest_ttm_window"]),
        ):
            row["metrics"]["parent_pat_margin_" + suffix] = _ratio_or_growth(
                pat.get("value"), rev.get("value"), period_label=label,
                observation_ids=pat.get("observation_ids", []) + rev.get("observation_ids", [])) if family == "corporate" else _na_metric()
        # Keep explicit reasons for unavailable cells and avoid V-OWNER-specific labels.
        def mark_missing(node):
            if isinstance(node, dict):
                if node.get("status") == INSUFFICIENT_HISTORY:
                    node["status"] = "NOT_AVAILABLE"
                    node["reason"] = node.get("reason") or "ALGOLAB_INSUFFICIENT_HISTORY"
                if isinstance(node.get("reason"), str) and "VOWNER_EXPORT" in node["reason"]:
                    node["reason"] = "ALGOLAB_QUALIFIED_SHARE_COUNT_UNAVAILABLE"
                for value in node.values():
                    mark_missing(value)
        mark_missing(row)
        appended.append(row)
    if not appended:
        if not conflicts:
            return payload
        result = {**payload, "algolab_form_conflicts": {ticker: "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT"
                                                       for ticker in sorted(conflicts)}}
        result.pop("artifact_identity", None)
        result["artifact_identity"] = f"{CONTRACT_VERSION}:" + hashlib.sha256(
            json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        return result
    rows = list(payload.get("rows", [])) + appended
    result = {**payload, "rows": rows, "status": "AVAILABLE", "reason": None,
              "distribution_status": "ALLOWED", "ticker_count": len(rows),
              "attribution": "Vietstock Finance / Algolab (tài khoản Owner)" if existing else "Algolab (tài khoản Owner)",
              "source_class": "V-OWNER / ALGOLAB-OWNER" if existing else "ALGOLAB-OWNER",
              "rights_grant_ids": [OWNER_GRANT, algo.GRANT] if existing else [algo.GRANT],
              "source": {**payload.get("source", {}), "algolab_owner_snapshot": verified},
              "warning_summary": {code: sum(code in r["warnings"] for r in rows) for code in WARNING_CODES},
              "tickers_with_warnings": sum(bool(r["warnings"]) for r in rows),
              "warning_coverage": summarize_warning_coverage(rows)}
    for field, key in (("entity_class_counts", "entity_class"), ("statement_scope_counts", "statement_scope")):
        result[field] = dict(sorted((value, sum(r.get(key) == value for r in rows))
                                    for value in {r.get(key) for r in rows}))
    if conflicts:
        result["algolab_form_conflicts"] = {ticker: "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT"
                                            for ticker in sorted(conflicts)}
    result.pop("artifact_identity", None)
    result["artifact_identity"] = f"{CONTRACT_VERSION}:" + hashlib.sha256(
        json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return result


def js_fallback(payload: Mapping[str, Any]) -> str:
    return (
        "window.VOWNER_FUNDAMENTAL_TRENDS = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )


# --- Private Explore View LOCAL-only table mount (Scope 6) ---

MOUNT_MARKER = "<!-- L4_VOWNER_FUNDAMENTAL_TRENDS_MOUNT -->"
MOUNT_PAGE = "investment-workspace.html"
L1_SECTION_END_ANCHOR = '<section class="cockpit-section card mb-4" id="local-valuation-section"'
EXPLORE_ANCHOR = '<div id="ws-view-explore" data-ws-view role="tabpanel" aria-labelledby="ws-tab-explore" hidden>'

SECTION_HTML = (
    f"\n      {MOUNT_MARKER}\n"
    '      <section class="cockpit-section card mb-4" id="vowner-trends-section" aria-labelledby="vowner-trends-heading" hidden>'
    '<div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">'
    '<h5 class="mb-0" id="vowner-trends-heading">Xu hướng cơ bản đa kỳ &amp; Cảnh báo bẫy giá trị — V-OWNER (LOCAL)</h5>'
    '<span id="vowner-trends-badge" class="badge-soft bs-blue">Đang tải…</span></div><div class="card-body">\n'
    '        <p class="cockpit-note" id="vowner-trends-meta"></p>\n'
    '        <div class="d-flex flex-wrap gap-2 mb-2" id="vowner-trends-toolbar" aria-label="Lọc xu hướng V-OWNER"></div>\n'
    '        <div class="table-responsive ws-list-scroll"><table class="cockpit-table ws-compact-table" id="tblVownerTrends">'
    '<thead></thead><tbody></tbody></table></div>\n'
    '        <p class="cockpit-note mt-2">Nguồn: Vietstock Finance (Owner personal account) · PROVIDER_RESEARCH · V-OWNER · '
    'VENDOR_DATES_ONLY_NOT_PIT · Chỉ hiển thị (không chấm điểm, không xếp hạng, không khuyến nghị mua/bán). '
    '“—” = thiếu dữ liệu (không phải 0); “N/A” = không áp dụng cho nhóm ngành tài chính (ngân hàng/chứng khoán/bảo hiểm/công ty tài chính). '
    'ROE ở bảng này = LNST mẹ TTM / bình quân vốn CSH mẹ (cuối kỳ và cùng kỳ năm trước); ROE ở bảng định giá L1 dùng vốn CSH cuối kỳ, nên hai số có thể khác nhau một cách hợp lệ. '
    '“Không phát hiện” chỉ áp dụng cho các kiểm tra đủ dữ liệu; không phải kết luận an toàn. '
    'Rê chuột lên ô hoặc cảnh báo để xem kỳ so sánh, ngưỡng và chi tiết kiểm tra.</p>\n'
    '      </div></section>\n'
)

SCRIPTS_HTML = (
    f"{MOUNT_MARKER}\n"
    '<script src="assets/js/private-vowner-fundamental-trends.js" defer></script>\n'
)

# Loads a table's data once, when its section comes near the screen. Shared by the two V-OWNER tables.
LAZY_SECTION_JS = r"""  function boot() {
    if (!isLocalSurface()) return;
    var section = document.getElementById("@ID@-section");
    if (!section) return;
    var badge = document.getElementById("@ID@-badge");
    var body = section.querySelector(".card-body");
    section.hidden = false;
    body.hidden = true;

    function ready(payload) {
      if (!payload) return failed();
      var rect = section.getBoundingClientRect();
      body.hidden = false;
      render(payload);
      // Keep the next section in place if the reader has scrolled past this one.
      if (rect.height && rect.bottom <= 0) window.scrollBy(0, section.getBoundingClientRect().bottom - rect.bottom);
    }

    function failed() {
      badge.textContent = "Không tải được dữ liệu. ";
      var retry = document.createElement("button");
      retry.type = "button";
      retry.textContent = "Thử lại";
      retry.addEventListener("click", load);
      badge.appendChild(retry);
    }

    function load() {
      badge.textContent = "Đang tải…";
      fetch("data/@FILE@.json", { cache: "no-cache" })
        .then(function (res) { if (!res.ok) throw new Error("HTTP_" + res.status); return res.json(); })
        .catch(function () {
          return new Promise(function (resolve, reject) {
            var tag = document.createElement("script");
            tag.src = "data/@FILE@.js";
            tag.onload = function () { resolve(window.@GLOBAL@); };
            tag.onerror = reject;
            document.head.appendChild(tag);
          });
        })
        .then(ready, failed);
    }

    badge.textContent = "Đang tải…";
    if (!window.IntersectionObserver) return load();
    var observer = new IntersectionObserver(function (entries) {
      if (!entries.some(function (entry) { return entry.isIntersecting; })) return;
      observer.disconnect();
      load();
    }, { rootMargin: "240px 0px" });
    observer.observe(section);
  }
"""


def lazy_section_js(element_id, file_name):
    return (LAZY_SECTION_JS.replace("@ID@", element_id).replace("@FILE@", file_name)
            .replace("@GLOBAL@", file_name.upper()))


VOWNER_TRENDS_JS = r"""/* LOCAL-only V-OWNER multi-period fundamental trends & value-trap warnings (L4).
 * Renders ONLY when build_info.publication_surface === "LOCAL". Display/filter/sort only:
 * no score, no rank, no trade instruction. Missing values are never 0 and always sort last.
 */
(function () {
  "use strict";
  var COLS = [
    { key: "revenue_latest_q_yoy", label: "DT quý YoY %", digits: 1, pct: true },
    { key: "parent_pat_margin_latest_q", label: "Biên LNST mẹ quý % (Algolab)", digits: 1, pct: true },
    { key: "revenue_ttm_yoy", label: "DT TTM YoY %", digits: 1, pct: true },
    { key: "parent_pat_ttm_yoy", label: "LNST mẹ TTM YoY %", digits: 1, pct: true },
    { key: "parent_pat_fy_yoy", label: "LNST mẹ FY YoY %", digits: 1, pct: true },
    { key: "parent_pat_latest_q_yoy", label: "LNST mẹ Quý YoY %", digits: 1, pct: true },
    { key: "ocf_to_parent_pat_ttm", label: "OCF/LNST TTM", digits: 2, pct: false },
    { key: "debt_yoy", label: "Nợ vay YoY %", digits: 1, pct: true },
    { key: "receivables_vs_revenue_spread", label: "Phải thu−DT (đpt)", digits: 1, pct: true },
    { key: "inventory_vs_revenue_spread", label: "Tồn kho−DT (đpt)", digits: 1, pct: true },
    { key: "cash_dividends_paid_to_ocf_ttm", label: "Cổ tức/OCF", digits: 2, pct: false },
    { key: "roe_ttm", label: "ROE TTM % (vốn CSH BQ)", digits: 1, pct: true }
  ];
  var CHECK_LABELS = {
    PROFIT_DECLINE_TTM: "LNST giảm (TTM)",
    EARNINGS_NOT_BACKED_BY_CASH: "Lợi nhuận chưa có tiền",
    RECEIVABLES_OUTGROW_REVENUE: "Phải thu tăng nhanh hơn DT",
    INVENTORY_OUTGROW_REVENUE: "Tồn kho tăng nhanh hơn DT",
    DEBT_UP_WHILE_OCF_DOWN: "Nợ tăng khi OCF giảm",
    DILUTION: "Pha loãng cổ phần",
    DIVIDEND_NOT_COVERED_BY_OCF: "Cổ tức vượt OCF",
    NON_RECURRING_RESEARCH_LEAD: "Lợi nhuận bất thường (tham khảo)"
  };
  var LIMITATION_TEXT = {
    TTM_OCF_COVERAGE_ONLY_NOT_MULTI_YEAR_DIVIDEND_DURABILITY: "Chỉ là độ phủ OCF 4 quý, không chứng minh khả năng duy trì cổ tức nhiều năm",
    VOWNER_HISTORY_STARTS_2024_SEASONALITY_NOT_ESTABLISHED: "Dữ liệu V-OWNER từ 2024: chưa đủ để xác định tính mùa vụ",
    OCF_TTM_DEPENDS_ON_SINGLE_QUARTER: "OCF TTM phụ thuộc một quý"
  };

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
  function metricTooltip(cell) {
    if (!cell) return "Thiếu dữ liệu";
    var parts = ["Trạng thái: " + (cell.status || "INSUFFICIENT_HISTORY")];
    if (cell.period_label) parts.push("Kỳ: " + cell.period_label);
    if (cell.reason) parts.push("Lý do: " + cell.reason);
    if (cell.equity_definition) parts.push("Vốn CSH: " + cell.equity_definition);
    if (cell.method) parts.push("Phương pháp: " + cell.method + " (L1 dùng vốn CSH cuối kỳ nên có thể khác)");
    if (cell.observation_ids && cell.observation_ids.length) parts.push("Nguồn obs: " + cell.observation_ids.length + " ô");
    return parts.join("\n");
  }
  function cellHtml(col, cell) {
    var v = displayValue(col, cell);
    if (v == null) {
      var label = (cell && cell.status === "NOT_APPLICABLE_ENTITY_CLASS") ? "N/A" : "—";
      return '<td class="text-end text-muted" title="' + esc(metricTooltip(cell)) + '">' + label + "</td>";
    }
    var formatted = v.toLocaleString("vi-VN", { minimumFractionDigits: col.digits, maximumFractionDigits: col.digits });
    return '<td class="text-end" title="' + esc(metricTooltip(cell)) + '">' + esc(formatted) + "</td>";
  }
  function warnBadges(row) {
    var warns = row.warnings || [];
    var cov = row.warning_coverage || {};
    var covTip = "Đủ dữ liệu: " + (cov.evaluated_count || 0) + "/" + (cov.applicable_count || 0) + " kiểm tra áp dụng"
      + ((cov.inconclusive || []).length ? "\nChưa kết luận: " + cov.inconclusive.map(function (c) { return CHECK_LABELS[c] || c; }).join(", ") : "")
      + ((cov.not_applicable || []).length ? "\nKhông áp dụng: " + cov.not_applicable.map(function (c) { return CHECK_LABELS[c] || c; }).join(", ") : "")
      + "\nKhông có cảnh báo không có nghĩa là an toàn.";
    if (!warns.length) {
      if (cov.state === "NO_TRIGGER_FULL_COVERAGE") {
        return '<span class="badge-soft bs-green" title="' + esc(covTip) + '">Không phát hiện · ' + esc(cov.evaluated_count) + "/" + esc(cov.applicable_count) + "</span>";
      }
      if (cov.state === "NOT_EVALUABLE") {
        return '<span class="badge-soft bs-amber" title="' + esc(covTip) + '">Chưa kiểm tra được</span>';
      }
      return '<span class="badge-soft bs-blue" title="' + esc(covTip) + '">Không phát hiện · chỉ ' + esc(cov.evaluated_count || 0) + "/" + esc(cov.applicable_count || 0) + " đủ dữ liệu</span>";
    }
    var head = '<span class="text-muted me-1" style="font-size:0.7rem" title="' + esc(covTip) + '">' + esc(cov.evaluated_count || 0) + "/" + esc(cov.applicable_count || 0) + "</span>";
    return head + warns.map(function (code) {
      var chk = (row.warning_checks && row.warning_checks[code]) || {};
      var tip = code + (chk.reason ? ": " + chk.reason : "");
      if (code === "NON_RECURRING_RESEARCH_LEAD" && chk.leads && chk.leads.length) {
        tip += "\n" + chk.leads.map(function (l) { return l.source_pointer || ""; }).join("\n");
      }
      if (code === "NON_RECURRING_RESEARCH_LEAD" && chk.detected_profit_spike) {
        var sp = chk.detected_profit_spike;
        tip += "\nQuý lợi nhuận đột biến " + (sp.max_quarter || "?") + ": " + Math.round((sp.value || 0) * 100)
          + "% LNST cổ đông mẹ TTM; TTM chuẩn hóa ≈ " + Math.round((sp.parent_pat_ttm_normalized || 0) / 1e9).toLocaleString("vi-VN") + " tỷ (cần kiểm chứng trên BCTC)";
      }
      if (code === "EARNINGS_NOT_BACKED_BY_CASH" && chk.reason === "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER") {
        tip += "\nOCF TTM chỉ dương nhờ một quý; ba quý còn lại cộng ≤ 0 (cần đọc thêm, không phải điều kiện loại)";
      }
      if (chk.limitations && chk.limitations.length) {
        tip += "\n" + chk.limitations.map(function (l) { return LIMITATION_TEXT[l] || l; }).join("\n");
      }
      var cls = code === "NON_RECURRING_RESEARCH_LEAD" ? "bs-blue" : "bs-amber";
      return '<span class="badge-soft ' + cls + ' me-1 mb-1" title="' + esc(tip) + '">' + esc(code) + "</span>";
    }).join(" ");
  }

  function render(payload) {
    var section = document.getElementById("vowner-trends-section");
    if (!section) return;
    section.hidden = false;
    var badge = document.getElementById("vowner-trends-badge");
    var meta = document.getElementById("vowner-trends-meta");
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {};
    if (!payload || payload.status !== "AVAILABLE") {
      badge.textContent = "Chưa có dữ liệu";
      meta.textContent = "Bảng xu hướng V-OWNER chưa sẵn sàng: " + ((payload && payload.reason) || "UNAVAILABLE");
      return;
    }
    if (info.market_session && payload.session !== info.market_session) {
      badge.textContent = "Lệch phiên";
      meta.textContent = "Dữ liệu xu hướng thuộc phiên " + payload.session + " khác phiên dashboard " + info.market_session + "; không hiển thị.";
      return;
    }
    var snap = (payload.source || {}).vietstock_owner_snapshot || {};
    var snapTag = snap.rows_sha256 ? " · Snapshot " + esc(String(snap.rows_sha256).slice(0, 12)) : "";
    badge.textContent = "Phiên " + payload.session + " · " + payload.ticker_count + " mã";
    meta.innerHTML = esc(payload.attribution || "Vietstock Finance (Owner personal account)")
      + " · <code>" + esc(payload.tier) + "</code> / <code>" + esc(payload.source_class) + "</code>"
      + " · <code>" + esc(payload.knowledge_clock) + "</code>" + snapTag
      + " · Có cảnh báo: <b>" + esc(payload.tickers_with_warnings || 0) + "/" + esc(payload.ticker_count || 0) + "</b> mã.";
    var wc = payload.warning_coverage || {};
    var ts = wc.ticker_states || {};
    if (wc.per_check) {
      meta.innerHTML += "<br>Không phát hiện, đủ dữ liệu mọi kiểm tra áp dụng: <b>" + esc(ts.NO_TRIGGER_FULL_COVERAGE || 0)
        + "</b> · Không phát hiện nhưng có kiểm tra chưa kết luận: <b>" + esc(ts.NO_TRIGGER_PARTIAL_COVERAGE || 0)
        + "</b> · Chưa kiểm tra được: <b>" + esc(ts.NOT_EVALUABLE || 0) + "</b>. <i>Không có cảnh báo ≠ an toàn.</i>"
        + ' <details class="mt-1"><summary>Độ phủ từng kiểm tra (mẫu số)</summary><table class="cockpit-table ws-compact-table" id="tblVownerCoverage"><thead><tr>'
        + "<th>Kiểm tra</th><th class=\"text-end\">Áp dụng</th><th class=\"text-end\">Đủ dữ liệu</th><th class=\"text-end\">Không phát hiện</th>"
        + "<th class=\"text-end\">Có cảnh báo</th><th class=\"text-end\">Chưa kết luận</th><th class=\"text-end\">Không áp dụng</th></tr></thead><tbody>"
        + Object.keys(wc.per_check).map(function (code) {
          var c = wc.per_check[code];
          return "<tr><td title=\"" + esc(code) + "\">" + esc(CHECK_LABELS[code] || code) + "</td><td class=\"text-end\">" + esc(c.applicable) + "/" + esc(c.ticker_count)
            + "</td><td class=\"text-end\">" + esc(c.evaluated) + "</td><td class=\"text-end\">" + esc(c.clear)
            + "</td><td class=\"text-end\">" + esc(c.triggered) + "</td><td class=\"text-end\">" + esc(c.inconclusive)
            + "</td><td class=\"text-end\">" + esc(c.not_applicable) + "</td></tr>";
        }).join("") + "</tbody></table></details>";
    }

    var toolbar = document.getElementById("vowner-trends-toolbar");
    var warnOpts = Object.keys(payload.warning_summary || {}).map(function (code) {
      return '<option value="' + esc(code) + '">' + esc(code) + " (" + esc(payload.warning_summary[code]) + ")</option>";
    }).join("");
    toolbar.innerHTML = '<label class="cockpit-note">Tìm mã <input id="vt-query" type="search" placeholder="Mã" style="width:6em"></label>'
      + '<label class="cockpit-note">Nhóm <select id="vt-entity"><option value="">Tất cả</option>'
      + Object.keys(payload.entity_class_counts || {}).map(function (ec) {
        return '<option value="' + esc(ec) + '">' + esc(ec) + " (" + esc(payload.entity_class_counts[ec]) + ")</option>";
      }).join("") + "</select></label>"
      + '<label class="cockpit-note">Cảnh báo <select id="vt-warn"><option value="">Tất cả</option>'
      + '<option value="__ANY__">Có bất kỳ cảnh báo</option><option value="__NONE__">Không phát hiện cảnh báo (≠ an toàn)</option>'
      + warnOpts + "</select></label>"
      + '<span class="badge-soft bs-blue" id="vt-count"></span>';

    var rows = (payload.rows || []).map(function (row) {
      var out = {
        ticker: row.ticker,
        entity_class: row.entity_class || "",
        latest_period: row.latest_period || "",
        warning_count: row.warning_count || 0,
        row: row
      };
      COLS.forEach(function (c) {
        out[c.key] = displayValue(c, row.metrics && row.metrics[c.key]);
      });
      return out;
    });

    var sortKey = "ticker", sortDir = 1;
    var table = document.getElementById("tblVownerTrends");
    var head = [
      { key: "ticker", label: "Mã" },
      { key: "latest_period", label: "Kỳ / Phạm vi" }
    ].concat(COLS).concat([{ key: "warning_count", label: "Cảnh báo bẫy giá trị" }]);
    table.tHead.innerHTML = "<tr>" + head.map(function (h) {
      return '<th role="button" tabindex="0" data-vt-sort="' + h.key + '" class="' + (h.key === "ticker" ? "sticky-col" : (h.key === "warning_count" ? "" : "text-end")) + '" style="cursor:pointer">' + esc(h.label) + '<span data-vt-arrow></span></th>';
    }).join("") + "</tr>";

    function visible(r) {
      var q = (document.getElementById("vt-query").value || "").trim().toUpperCase();
      if (q && r.ticker.indexOf(q) !== 0) return false;
      var ec = document.getElementById("vt-entity").value;
      if (ec && r.entity_class !== ec) return false;
      var wf = document.getElementById("vt-warn").value;
      if (wf === "__ANY__" && r.warning_count === 0) return false;
      if (wf === "__NONE__" && r.warning_count > 0) return false;
      if (wf && wf !== "__ANY__" && wf !== "__NONE__" && (r.row.warnings || []).indexOf(wf) === -1) return false;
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
      document.getElementById("vt-count").textContent = shown.length + " mã";
      table.tBodies[0].innerHTML = shown.map(function (r) {
        var periodTag = esc(r.row.latest_period || "—")
          + '<div class="text-muted" style="font-size:0.7rem">' + esc(r.row.entity_class)
          + " · " + esc(r.row.statement_scope)
          + (r.row.latest_ttm_window ? " · " + esc(r.row.latest_ttm_window) : "") + "</div>";
        return '<tr data-vt-ticker="' + esc(r.ticker) + '"><td class="sticky-col"><a href="investment-workspace.html?ticker=' + encodeURIComponent(r.ticker) + '&view=dossier">' + esc(r.ticker) + "</a>" + ((r.row && r.row.provider === "AlgolabOwner") ? ' <span class="badge-soft bs-gray" title="Nguồn: Algolab (tài khoản Owner)">Algolab</span>' : "") + "</td>"
          + '<td class="text-end">' + periodTag + "</td>"
          + COLS.map(function (c) { return cellHtml(c, r.row.metrics && r.row.metrics[c.key]); }).join("")
          + "<td>" + warnBadges(r.row) + "</td></tr>";
      }).join("");
      table.tHead.querySelectorAll("[data-vt-sort]").forEach(function (th) {
        th.querySelector("[data-vt-arrow]").textContent = th.getAttribute("data-vt-sort") === sortKey ? (sortDir > 0 ? " ▲" : " ▼") : "";
        th.setAttribute("aria-sort", th.getAttribute("data-vt-sort") === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
      });
    }
    table.tHead.querySelectorAll("[data-vt-sort]").forEach(function (th) {
      function activate() {
        var key = th.getAttribute("data-vt-sort");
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
    window.VOWNER_TRENDS_VIEW = { rows: rows, draw: draw, visibleCount: function () { return rows.filter(visible).length; } };
  }

@BOOT@  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
""".replace("@BOOT@", lazy_section_js("vowner-trends", "vowner_fundamental_trends"))


def mount_vowner_fundamental_trends_view(output_dir: Path) -> bool:
    """Mount the LOCAL-only V-OWNER trends table next to the L1 valuation table in Explore view.

    Idempotent; writes assets/js/private-vowner-fundamental-trends.js. Never mutates web_dir.
    """
    js_target = Path(output_dir) / "assets" / "js" / "private-vowner-fundamental-trends.js"
    raw = VOWNER_TRENDS_JS.encode("utf-8")
    js_target.parent.mkdir(parents=True, exist_ok=True)
    if not js_target.is_file() or js_target.read_bytes() != raw:
        atomic_write_file(js_target, raw)
    page = Path(output_dir) / MOUNT_PAGE
    if not page.is_file():
        return False
    original = page.read_text(encoding="utf-8")
    if MOUNT_MARKER in original or "</body>" not in original:
        return False
    updated = original
    l1_idx = updated.find(L1_SECTION_END_ANCHOR)
    if l1_idx != -1:
        end_idx = updated.find("</section>", l1_idx)
        if end_idx != -1:
            insert_at = end_idx + len("</section>")
            updated = updated[:insert_at] + SECTION_HTML + updated[insert_at:]
        else:
            return False
    elif EXPLORE_ANCHOR in updated:
        updated = updated.replace(EXPLORE_ANCHOR, EXPLORE_ANCHOR + SECTION_HTML, 1)
    else:
        return False
    updated = updated.replace("</body>", SCRIPTS_HTML + "</body>", 1)
    page.write_text(updated, encoding="utf-8", newline="\n")
    return True
